import asyncio
import logging
import secrets
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone
from typing import Annotated
from fastapi import Depends, FastAPI, Header, HTTPException, Path, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select, text
from sqlalchemy.orm import Session, sessionmaker
from . import ai_assist, campus_config, exporting, models as m, netutil, seed_data, services
from .config import Settings, load_settings
from .database import Base, init_engine
from .grouping import GROUP_THRESHOLD, WEIGHTS
from .privacy import hash_client, redact
from .ratelimit import RateLimiter
from .schemas import MAX_ID, ConfirmIn, IncidentDetailOut, IncidentOut, ReportIn, ReportResultOut, StatusIn, utc_iso
from .seed_data import seed_campus, seed_demo_reports
from .status_engine import CATEGORIES, CONFIRM_THRESHOLD, EXPIRE_HOURS, RESOLVE_THRESHOLD, RETENTION_DAYS, STATUSES

log = logging.getLogger("unisignal")
NOTICE = "True security begins with design and architecture"
DEFAULT_BOUNDS = {"width": 1000, "height": 700}
# name: (max hits, window in seconds)
LIMITS = {"report_client": (5, 600), "report_ip": (30, 600), "confirm_client": (20, 600), "confirm_ip": (60, 600), "admin_fail": (10, 600)}
PathId = Annotated[int, Path(ge=1, le=MAX_ID)]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def client_ip(request: Request, hops: int) -> str:
    """Real client address (IPv6 reduced to its /64). See netutil.client_ip for the trust rules."""
    return netutil.client_ip(request.client.host if request.client else None, request.headers.get("x-forwarded-for"), hops)


def run_maintenance(app: FastAPI) -> dict:
    """Expire stale reports and purge old resolved incidents. Used by the scheduler and by POST /api/admin/maintenance."""
    now = app.state.clock()
    with app.state.SessionLocal() as db:
        result = services.maintenance(db, now)
        if result["auto_transitions"] or result["purged_incidents"]:
            db.add(m.AuditLog(staff="system", action="maintenance", incident_id=None,
                              detail=f"auto={result['auto_transitions']} purged={result['purged_incidents']}", created_at=now))
            db.commit()
        return result


async def _maintenance_loop(app: FastAPI, minutes: int) -> None:
    """Privacy promise (30-day purge) and the 48 h expiry must not depend on a human clicking a button."""
    while True:
        await asyncio.sleep(minutes * 60)
        try:
            await asyncio.to_thread(run_maintenance, app)
        except Exception:  # noqa: BLE001 - a failed run must never kill the scheduler
            log.exception("scheduled maintenance failed; will retry in %d min", minutes)


def create_app(engine=None, clock=None, seed: str | None = None, settings: Settings | None = None) -> FastAPI:
    cfg = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if engine is not None:
            eng, info = engine, {"backend": engine.dialect.name, "fallback": False}
        else:
            eng, info = init_engine(cfg.database_url, allow_fallback=not cfg.production)
        Base.metadata.create_all(eng)
        app.state.SessionLocal, app.state.db_info = sessionmaker(eng, expire_on_commit=False), info
        mode = (seed if seed is not None else cfg.seed).lower()
        cdef = campus_config.load(cfg.campus_config) if cfg.campus_config else None
        app.state.bounds = {"width": cdef.width, "height": cdef.height} if cdef else DEFAULT_BOUNDS
        with app.state.SessionLocal() as db:
            if cdef:
                report = seed_data.sync_campus_from_def(db, cdef)  # applied on every start, not only on an empty database
                log.info("campus file applied: %s", report)
            elif not db.scalars(select(m.Campus.id)).first() and mode not in ("none", "0"):
                seed_campus(db)
                if mode in ("full", "1"):
                    seed_demo_reports(db, app.state.clock())
        task = asyncio.create_task(_maintenance_loop(app, cfg.maintenance_interval_min)) if cfg.maintenance_interval_min > 0 else None
        try:
            yield
        finally:
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
            if engine is None:
                eng.dispose()

    app = FastAPI(title="UniSignal API", version="1.4.0", description=f"{NOTICE}. Real-time campus service intelligence from anonymous student reports.", lifespan=lifespan,
                  docs_url=None if cfg.production else "/docs", redoc_url=None, openapi_url=None if cfg.production else "/openapi.json")
    app.state.cfg = cfg
    app.state.bounds = DEFAULT_BOUNDS
    app.state.clock = clock or _utcnow
    app.state.limiter = RateLimiter()
    app.add_middleware(CORSMiddleware, allow_origins=list(cfg.cors_origins), allow_methods=["GET", "POST"], allow_headers=["Content-Type", "X-Admin-Token"])

    def get_db(request: Request):
        with request.app.state.SessionLocal() as db:
            yield db

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        resp.headers.setdefault("Permissions-Policy", "geolocation=(), camera=(), microphone=()")
        if request.url.path.startswith("/api"):  # JSON only: nothing in an API response should ever be rendered or framed
            resp.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        if request.url.path.startswith("/api/admin"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    def ip_of(request: Request) -> str:
        return client_ip(request, cfg.proxy_hops)

    def hashed_ip(request: Request) -> str:
        return hash_client(ip_of(request), cfg.salt)

    def admin(request: Request, x_admin_token: str | None = Header(default=None)) -> str:
        """Returns the staff name that owns the token. Repeated failures lock the source address out (429)."""
        now, key = request.app.state.clock(), "af:" + hashed_ip(request)
        n, w = LIMITS["admin_fail"]
        blocked, retry = request.app.state.limiter.blocked(key, n, w, now)
        if blocked:
            raise HTTPException(429, f"Too many failed staff logins. Try again in {retry} s.", headers={"Retry-After": str(retry)})
        if not x_admin_token:
            raise HTTPException(401, "Admin token required (X-Admin-Token header)")
        who = None
        for name, tok in cfg.admin_tokens.items():  # compare against every token (no early exit)
            if secrets.compare_digest(x_admin_token.encode("utf-8"), tok.encode("utf-8")):
                who = name
        if who is None:
            request.app.state.limiter.check(key, n, w, now)  # record the failure
            log.warning("failed staff login")  # no token and no address in the log line
            raise HTTPException(403, "Invalid admin token")
        return who

    def audit(db: Session, staff: str, action: str, incident_id: int | None, detail: str, now: datetime):
        db.add(m.AuditLog(staff=staff, action=action, incident_id=incident_id, detail=detail[:200], created_at=now))
        db.commit()

    def limit(request: Request, key: str, kind: str, now: datetime):
        n, w = LIMITS[kind]
        ok, retry = request.app.state.limiter.check(key, n, w, now)
        if not ok:
            raise HTTPException(429, f"Rate limit reached ({n} per {w // 60} min). Try again in {retry} s.", headers={"Retry-After": str(retry)})

    @app.exception_handler(services.DomainError)
    async def _domain(_: Request, e: services.DomainError):
        return JSONResponse({"detail": e.message}, status_code=e.status_code)

    def _db_info(request: Request):
        return None if cfg.production else request.app.state.db_info  # do not advertise the database engine to the public

    @app.get("/api/health")
    def health(request: Request, db: Session = Depends(get_db)):
        try:
            db.execute(text("SELECT 1"))
        except Exception:  # noqa: BLE001 - report unhealthy instead of a stack trace
            return JSONResponse({"status": "unavailable", "database": _db_info(request)}, status_code=503)
        return {"status": "ok", "environment": cfg.env, "database": _db_info(request)}

    def _campus_row(db: Session):
        c = db.scalars(select(m.Campus)).first()
        if not c:
            raise HTTPException(503, "No campus configured. Set CAMPUS_CONFIG (see docs/DEPLOYMENT.md).")
        return c

    @app.get("/api/meta")
    def meta(request: Request, db: Session = Depends(get_db)):
        c = db.scalars(select(m.Campus)).first()
        fictional = c.fictional if c else True
        return {"notice": NOTICE if fictional else "", "fictional": fictional, "environment": cfg.env,
                "categories": [{"key": k, "label": v["label"], "service": v["service"]} for k, v in CATEGORIES.items()], "statuses": STATUSES,
                "confirm_threshold": CONFIRM_THRESHOLD, "resolve_threshold": RESOLVE_THRESHOLD, "expire_hours": EXPIRE_HOURS, "retention_days": RETENTION_DAYS,
                "grouping": {"threshold": GROUP_THRESHOLD, "weights": WEIGHTS}, "rate_limits": {k: {"max": v[0], "window_s": v[1]} for k, v in LIMITS.items()},
                "admin_token_is_default": cfg.admin_token_is_default, "database": _db_info(request),
                "ai_helper": {"enabled": False, "note": ai_assist.LABEL}}

    @app.get("/api/privacy")
    def privacy_notice():
        """Plain-language data-handling summary shown to students (kept in sync with docs/PRIVACY_AND_THREAT_MODEL.md)."""
        return {"accounts": False, "stores": ["building", "category", "redacted description", "salted hash of a random browser id", "timestamps"],
                "does_not_store": ["name", "email", "student id", "GPS location", "IP address"], "retention_days_after_resolution": RETENTION_DAYS,
                "pii_redaction": "best effort (emails, phones, links, @handles, long numbers); do not type personal details",
                "languages_supported_for_grouping": ["en", "ar"]}

    @app.get("/api/campus")
    def campus(request: Request, db: Session = Depends(get_db)):
        c = _campus_row(db)
        return {"campus": {"name": c.name, "description": c.description, "fictional": c.fictional, "notice": NOTICE if c.fictional else ""},
                "bounds": request.app.state.bounds, "buildings": services.building_states(db)}

    @app.get("/api/incidents", response_model=list[IncidentOut])
    def incidents(status: str | None = None, building_id: int | None = Query(None, ge=1, le=MAX_ID), active: bool = False,
                  limit: int = Query(200, ge=1, le=500), db: Session = Depends(get_db)):
        if status and status not in STATUSES:
            raise HTTPException(422, f"status must be one of {STATUSES}")
        q = select(m.Incident)
        if status:
            q = q.where(m.Incident.status == status)
        if active:
            q = q.where(m.Incident.status != "resolved")
        if building_id:
            q = q.where(m.Incident.building_id == building_id)
        rows = db.scalars(q).all()
        rows.sort(key=lambda i: (i.status == "resolved", -i.severity, -i.confirm_count, -i.last_activity_at.timestamp(), i.id))
        return [services.incident_dict(db, i) for i in rows[:limit]]

    @app.get("/api/incidents/{iid}", response_model=IncidentDetailOut)
    def incident(iid: PathId, db: Session = Depends(get_db)):
        inc = db.get(m.Incident, iid)
        if not inc:
            raise HTTPException(404, "Incident not found")
        return services.incident_detail(db, inc)

    @app.post("/api/reports", response_model=ReportResultOut, status_code=201)
    def create_report(body: ReportIn, request: Request, db: Session = Depends(get_db)):
        now, ch = request.app.state.clock(), hash_client(body.client_id, cfg.salt)
        limit(request, "rc:" + ch, "report_client", now)
        limit(request, "ri:" + hashed_ip(request), "report_ip", now)
        r = services.submit_report(db, building_id=body.building_id, category=body.category, description=body.description, location_detail=body.location_detail, client_hash=ch, now=now)
        msg = "Added to an existing incident as a duplicate report." if r["grouped"] else "New incident created."
        return {"report_id": r["report_id"], "grouped": r["grouped"], "message": msg, "grouping": r["grouping"], "incident": services.incident_dict(db, r["incident"])}

    @app.post("/api/incidents/{iid}/confirm", response_model=IncidentOut)
    def confirm(iid: PathId, body: ConfirmIn, request: Request, db: Session = Depends(get_db)):
        now, ch = request.app.state.clock(), hash_client(body.client_id, cfg.salt)
        limit(request, "cc:" + ch, "confirm_client", now)
        # A client id is free to create, so the per-client limit alone is trivial to dodge: also bound the source address.
        limit(request, "ci:" + hashed_ip(request), "confirm_ip", now)
        return services.incident_dict(db, services.confirm(db, iid, ch, body.kind, now))

    @app.get("/api/buildings/{bid}/alternatives")
    def alts(bid: PathId, service: str = Query(...), db: Session = Depends(get_db)):
        if service not in {c["service"] for c in CATEGORIES.values() if c["service"]}:
            raise HTTPException(422, "Unknown service")
        return {"building_id": bid, "service": service, "alternatives": services.alternatives_for(db, bid, service)}

    @app.post("/api/admin/incidents/{iid}/status", response_model=IncidentOut)
    def set_status(iid: PathId, body: StatusIn, request: Request, db: Session = Depends(get_db), staff: str = Depends(admin)):
        now = request.app.state.clock()
        inc = services.admin_transition(db, iid, body.to, body.reason, now)
        audit(db, staff, "set_status", iid, f"-> {body.to}: {redact(body.reason)}", now)
        return services.incident_dict(db, inc)

    @app.get("/api/admin/incidents/{iid}/draft-update")
    def draft(iid: PathId, db: Session = Depends(get_db), staff: str = Depends(admin)):
        inc = db.get(m.Incident, iid)
        if not inc:
            raise HTTPException(404, "Incident not found")
        d = services.incident_dict(db, inc)
        return ai_assist.draft_status_update(d["label"], d["building_name"], d["status"])

    @app.get("/api/admin/stats")
    def stats(db: Session = Depends(get_db), staff: str = Depends(admin)):
        return services.admin_stats(db)

    @app.post("/api/admin/maintenance")
    def maintenance(request: Request, db: Session = Depends(get_db), staff: str = Depends(admin)):
        now = request.app.state.clock()
        result = services.maintenance(db, now)
        audit(db, staff, "maintenance", None, f"auto={result['auto_transitions']} purged={result['purged_incidents']}", now)
        return result

    @app.get("/api/admin/analytics")
    def analytics(request: Request, days: int = Query(14, ge=1, le=90), db: Session = Depends(get_db), staff: str = Depends(admin)):
        return services.admin_analytics(db, request.app.state.clock(), days)

    @app.get("/api/admin/attention")
    def attention(request: Request, n: int = Query(10, ge=1, le=50, alias="limit"), db: Session = Depends(get_db), staff: str = Depends(admin)):
        """Triage queue: which open incidents staff should handle first, with the reasons behind each score."""
        return services.attention_queue(db, request.app.state.clock(), n)

    @app.get("/api/admin/export/incidents.csv")
    def export_incidents(request: Request, db: Session = Depends(get_db), staff: str = Depends(admin)):
        now = request.app.state.clock()
        header, rows = services.export_rows(db)
        rows = [[utc_iso(c) if isinstance(c, datetime) else c for c in r] for r in rows]
        audit(db, staff, "export", None, f"incidents.csv rows={len(rows)}", now)
        return Response(exporting.to_csv(header, rows), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="unisignal-incidents.csv"'})

    @app.get("/api/admin/audit")
    def audit_log(n: int = Query(50, ge=1, le=200, alias="limit"), db: Session = Depends(get_db), staff: str = Depends(admin)):
        rows = db.scalars(select(m.AuditLog).order_by(m.AuditLog.id.desc()).limit(n)).all()
        return [{"id": r.id, "staff": r.staff, "action": r.action, "incident_id": r.incident_id, "detail": r.detail, "created_at": utc_iso(r.created_at)} for r in rows]

    return app


app = create_app()
