"""Domain workflows (all deterministic): reporting + grouping, community confirmation, admin transitions, health, maintenance."""
from collections import defaultdict
from datetime import datetime, timedelta
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from . import ai_assist, models as m
from .grouping import Profile, best_match
from .priority import triage_priority
from .privacy import redact
from .status_engine import (ADMIN_ALLOWED, CATEGORIES, CONFIRM_THRESHOLD, RESOLVE_THRESHOLD, RETENTION_DAYS, STATUSES, affected_services,
                            alternatives, auto_transition, building_health, can_admin_transition, severity_for)


class DomainError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message, self.status_code = message, status_code


def _supporters(db: Session, iid: int) -> int:
    a = set(db.scalars(select(m.Report.client_hash).where(m.Report.incident_id == iid)))
    b = set(db.scalars(select(m.Confirmation.client_hash).where(m.Confirmation.incident_id == iid, m.Confirmation.kind == "confirm")))
    return len(a | b)


def _refresh(db: Session, inc: m.Incident):
    db.flush()
    inc.report_count = db.scalar(select(func.count(m.Report.id)).where(m.Report.incident_id == inc.id)) or 0
    inc.confirm_count = _supporters(db, inc.id)
    inc.resolve_votes = db.scalar(select(func.count(m.Confirmation.id)).where(m.Confirmation.incident_id == inc.id, m.Confirmation.kind == "resolved")) or 0
    inc.severity = severity_for(inc.category, inc.confirm_count)


def _set_status(db: Session, inc: m.Incident, to: str, actor: str, reason: str, now: datetime):
    if inc.status == "resolved" and to != "resolved":
        # Re-opening starts a new episode. The "it is fixed" votes that closed the old one must not count again,
        # otherwise the next maintenance run or vote would instantly re-close an incident that staff just re-opened.
        db.execute(delete(m.Confirmation).where(m.Confirmation.incident_id == inc.id, m.Confirmation.kind == "resolved"))
        inc.resolve_votes = 0
    db.add(m.StatusHistory(incident_id=inc.id, from_status=inc.status, to_status=to, actor=actor, reason=reason[:200], created_at=now))
    inc.status, inc.updated_at = to, now
    inc.resolved_at = now if to == "resolved" else None
    inc.resolution_reason = reason[:200] if to == "resolved" else None


def evaluate_auto(db: Session, inc: m.Incident, now: datetime) -> bool:
    t = auto_transition(inc.status, inc.confirm_count, inc.resolve_votes, inc.last_activity_at, now)
    if t:
        _set_status(db, inc, *t[:1], t[1], t[2], now)
    return bool(t)


def submit_report(db: Session, *, building_id: int, category: str, description: str, location_detail: str | None, client_hash: str, now: datetime) -> dict:
    b = db.get(m.Building, building_id)
    if not b:
        raise DomainError("Unknown building", 404)
    if category not in CATEGORIES:
        raise DomainError("Unknown category")
    desc, loc = redact(description), (redact(location_detail or "") or None)
    if len(desc) < 10:
        raise DomainError("Description too short after privacy redaction (min 10 characters)")
    profiles = []
    for inc in db.scalars(select(m.Incident).where(m.Incident.building_id == building_id, m.Incident.category == category, m.Incident.status != "resolved").order_by(m.Incident.id)):
        texts = list(db.scalars(select(m.Report.description).where(m.Report.incident_id == inc.id)))
        profiles.append(Profile(inc.id, texts, inc.location_detail, inc.last_report_at))
    result = best_match(desc, loc, now, profiles)
    if result["decision"] == "grouped":
        inc = db.get(m.Incident, result["incident_id"])
        inc.last_report_at, inc.last_activity_at, inc.updated_at = now, now, now
        if loc:
            inc.location_detail = loc
    else:
        inc = m.Incident(building_id=building_id, category=category, title=f"{CATEGORIES[category]['label']} — {b.name}", status="reported",
                         location_detail=loc, created_at=now, updated_at=now, last_activity_at=now, last_report_at=now)
        db.add(inc)
        db.flush()
        db.add(m.StatusHistory(incident_id=inc.id, from_status=None, to_status="reported", actor="community", reason="first report", created_at=now))
    rep = m.Report(incident_id=inc.id, building_id=building_id, category=category, description=desc, location_detail=loc, client_hash=client_hash,
                   created_at=now, grouping_score=result["score"], grouping_explanation=result)
    db.add(rep)
    _refresh(db, inc)
    evaluate_auto(db, inc, now)
    db.commit()
    return {"incident": inc, "report_id": rep.id, "grouped": result["decision"] == "grouped", "grouping": result}


def confirm(db: Session, incident_id: int, client_hash: str, kind: str, now: datetime) -> m.Incident:
    inc = db.get(m.Incident, incident_id)
    if not inc:
        raise DomainError("Incident not found", 404)
    if inc.status == "resolved":
        raise DomainError("Incident is already resolved", 409)
    if kind not in ("confirm", "resolved"):
        raise DomainError("Invalid kind")
    if kind == "resolved" and inc.status == "reported":
        raise DomainError("Only confirmed or investigating incidents can be voted as resolved", 409)
    if kind == "confirm" and db.scalars(select(m.Report.id).where(m.Report.incident_id == incident_id, m.Report.client_hash == client_hash)).first():
        raise DomainError("You already reported this incident, so your report already counts as support", 409)
    if db.scalars(select(m.Confirmation.id).where(m.Confirmation.incident_id == incident_id, m.Confirmation.client_hash == client_hash, m.Confirmation.kind == kind)).first():
        raise DomainError("You have already submitted this response for this incident", 409)
    db.add(m.Confirmation(incident_id=incident_id, client_hash=client_hash, kind=kind, created_at=now))
    inc.last_activity_at = inc.updated_at = now
    try:
        _refresh(db, inc)  # flushes: two simultaneous identical votes hit the unique constraint here
        evaluate_auto(db, inc, now)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise DomainError("You have already submitted this response for this incident", 409) from None
    return inc


def admin_transition(db: Session, incident_id: int, to: str, reason: str, now: datetime) -> m.Incident:
    inc = db.get(m.Incident, incident_id)
    if not inc:
        raise DomainError("Incident not found", 404)
    if to not in STATUSES or not can_admin_transition(inc.status, to):
        raise DomainError(f"Transition {inc.status} -> {to} is not allowed (allowed: {sorted(ADMIN_ALLOWED[inc.status])})", 409)
    _set_status(db, inc, to, "admin", redact(reason or "") or "set by staff", now)  # shown publicly in the history, so redact it too
    inc.last_activity_at = now
    db.commit()
    return inc


def maintenance(db: Session, now: datetime) -> dict:
    auto = 0
    for inc in db.scalars(select(m.Incident).where(m.Incident.status != "resolved")).all():
        auto += evaluate_auto(db, inc, now)
    cutoff = now - timedelta(days=RETENTION_DAYS)
    old = [i.id for i in db.scalars(select(m.Incident).where(m.Incident.status == "resolved", m.Incident.resolved_at < cutoff))]
    if old:
        for tbl in (m.Report, m.Confirmation, m.StatusHistory):
            db.execute(delete(tbl).where(tbl.incident_id.in_(old)))
        db.execute(delete(m.Incident).where(m.Incident.id.in_(old)))
    db.commit()
    return {"auto_transitions": auto, "purged_incidents": len(old), "retention_days": RETENTION_DAYS}


# ---------- read models ----------
def building_states(db: Session) -> list[dict]:
    by = defaultdict(list)
    for i in db.scalars(select(m.Incident).where(m.Incident.status != "resolved")):
        by[i.building_id].append({"category": i.category, "status": i.status, "confirm_count": i.confirm_count})
    return [{"id": b.id, "code": b.code, "name": b.name, "x": b.x, "y": b.y, "w": b.w, "h": b.h, "services": b.services,
             "health": building_health(by[b.id]), "affected": affected_services(b.services, by[b.id]), "active_incidents": len(by[b.id])}
            for b in db.scalars(select(m.Building).order_by(m.Building.id))]


def incident_dict(db: Session, inc: m.Incident) -> dict:
    b = db.get(m.Building, inc.building_id)
    c = CATEGORIES[inc.category]
    return {"id": inc.id, "building_id": inc.building_id, "building_name": b.name, "category": inc.category, "label": c["label"], "service": c["service"],
            "title": inc.title, "severity": inc.severity, "status": inc.status, "location_detail": inc.location_detail, "report_count": inc.report_count,
            "confirm_count": inc.confirm_count, "resolve_votes": inc.resolve_votes, "created_at": inc.created_at, "updated_at": inc.updated_at,
            "last_activity_at": inc.last_activity_at, "resolved_at": inc.resolved_at, "resolution_reason": inc.resolution_reason,
            "confirm_threshold": CONFIRM_THRESHOLD, "resolve_threshold": RESOLVE_THRESHOLD,
            "summary": ai_assist.summarize(c["label"], b.name, inc.status, inc.confirm_count, inc.report_count, inc.location_detail)}


def alternatives_for(db: Session, building_id: int, service: str) -> list[dict]:
    states = building_states(db)
    origin = next((s for s in states if s["id"] == building_id), None)
    if not origin:
        raise DomainError("Unknown building", 404)
    return alternatives(origin, service, states)


def incident_detail(db: Session, inc: m.Incident) -> dict:
    d = incident_dict(db, inc)
    b = db.get(m.Building, inc.building_id)
    svcs = [d["service"]] if d["service"] else list(b.services)
    d["reports"] = [{"id": r.id, "description": r.description, "location_detail": r.location_detail, "created_at": r.created_at, "grouping_score": r.grouping_score,
                     "grouping_explanation": ((r.grouping_explanation or {}).get("best") or {}).get("explanation") or (r.grouping_explanation or {}).get("reason", "first report of this incident")}
                    for r in db.scalars(select(m.Report).where(m.Report.incident_id == inc.id).order_by(m.Report.created_at, m.Report.id))]
    d["history"] = [{"from_status": h.from_status, "to_status": h.to_status, "actor": h.actor, "reason": h.reason, "created_at": h.created_at}
                    for h in db.scalars(select(m.StatusHistory).where(m.StatusHistory.incident_id == inc.id).order_by(m.StatusHistory.created_at, m.StatusHistory.id))]
    d["alternatives"] = {s: alternatives_for(db, inc.building_id, s) for s in svcs} if inc.status != "resolved" else {}
    return d


def admin_stats(db: Session) -> dict:
    incs = db.scalars(select(m.Incident)).all()
    by_status, by_cat = defaultdict(int), defaultdict(int)
    for i in incs:
        by_status[i.status] += 1
        by_cat[i.category] += 1
    confirmed: dict[int, datetime] = {}
    for h in db.scalars(select(m.StatusHistory).where(m.StatusHistory.to_status == "confirmed").order_by(m.StatusHistory.created_at, m.StatusHistory.id)):
        confirmed.setdefault(h.incident_id, h.created_at)  # first confirmation only (a re-opened incident can be confirmed again)
    mins = [(confirmed[i.id] - i.created_at).total_seconds() / 60 for i in incs if i.id in confirmed]
    return {"total_incidents": len(incs), "by_status": {s: by_status.get(s, 0) for s in STATUSES}, "by_category": dict(by_cat),
            "avg_minutes_to_confirm": round(sum(mins) / len(mins), 1) if mins else None,
            "total_reports": db.scalar(select(func.count(m.Report.id))) or 0, "buildings": building_states(db)}


def admin_analytics(db: Session, now: datetime, days: int = 14) -> dict:
    """Trends for staff: reports per day, hotspots, categories and how long fixes take (staff/community only, not expiry)."""
    days = max(1, min(90, days))
    start = (now - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    per_day = {(start + timedelta(days=i)).date().isoformat(): 0 for i in range(days)}
    by_cat, by_building = defaultdict(int), defaultdict(int)
    total = 0
    for r in db.scalars(select(m.Report).where(m.Report.created_at >= start)):
        key = r.created_at.date().isoformat()
        if key in per_day:
            per_day[key] += 1
        by_cat[r.category] += 1
        by_building[r.building_id] += 1
        total += 1
    names = {b.id: b.name for b in db.scalars(select(m.Building))}
    solved = list(db.scalars(select(m.StatusHistory).where(m.StatusHistory.to_status == "resolved", m.StatusHistory.actor != "system", m.StatusHistory.created_at >= start)))
    created = {i.id: i.created_at for i in db.scalars(select(m.Incident).where(m.Incident.id.in_({h.incident_id for h in solved})))} if solved else {}
    mins = [(h.created_at - created[h.incident_id]).total_seconds() / 60 for h in solved if h.incident_id in created]
    open_now = db.scalar(select(func.count(m.Incident.id)).where(m.Incident.status != "resolved")) or 0
    return {"period_days": days, "total_reports": total, "open_now": open_now, "resolved_in_period": len(solved),
            "avg_minutes_to_resolve": round(sum(mins) / len(mins), 1) if mins else None,
            "days": [{"date": d, "count": c} for d, c in per_day.items()],
            "by_category": sorted(({"category": k, "count": v} for k, v in by_cat.items()), key=lambda x: (-x["count"], x["category"])),
            "top_buildings": sorted(({"building_id": k, "name": names.get(k, "?"), "count": v} for k, v in by_building.items()), key=lambda x: (-x["count"], x["building_id"]))[:5]}


def export_rows(db: Session) -> tuple[list[str], list[list]]:
    """One row per incident. No client hashes, no free-text report bodies (those can contain personal details)."""
    b = {x.id: x.name for x in db.scalars(select(m.Building))}
    header = ["id", "building", "category", "status", "severity", "location_detail", "reports", "supporters", "resolve_votes", "created_at", "resolved_at", "resolution_reason"]
    rows = [[i.id, b.get(i.building_id, ""), i.category, i.status, i.severity, i.location_detail, i.report_count, i.confirm_count, i.resolve_votes,
             i.created_at, i.resolved_at, i.resolution_reason] for i in db.scalars(select(m.Incident).order_by(m.Incident.id))]
    return header, rows


def attention_queue(db: Session, now: datetime, limit: int = 10) -> dict:
    """Incidents staff should look at first, highest priority first (see priority.triage_priority)."""
    last_staff: dict[int, datetime] = {}
    for h in db.scalars(select(m.StatusHistory).where(m.StatusHistory.actor == "admin")):
        if h.incident_id not in last_staff or h.created_at > last_staff[h.incident_id]:
            last_staff[h.incident_id] = h.created_at
    names = {b.id: b.name for b in db.scalars(select(m.Building))}
    items = []
    for i in db.scalars(select(m.Incident).where(m.Incident.status != "resolved")):
        p = triage_priority(i.status, i.severity, i.confirm_count, i.resolve_votes, i.created_at, last_staff.get(i.id), now)
        if p:
            items.append({"id": i.id, "building_name": names.get(i.building_id, "?"), "category": i.category, "label": CATEGORIES[i.category]["label"],
                          "status": i.status, "severity": i.severity, "confirm_count": i.confirm_count, "resolve_votes": i.resolve_votes, **p})
    items.sort(key=lambda x: (-x["score"], x["id"]))
    return {"total": len(items), "items": items[:max(1, min(50, limit))]}
