"""SQLAlchemy setup: PostgreSQL when DATABASE_URL is set and reachable, otherwise automatic SQLite fallback (dev only)."""
import logging
import os
import time
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import StaticPool

log = logging.getLogger("unisignal.db")
STARTUP_RETRIES = 15      # production: the database container may still be starting when the API boots
STARTUP_DELAY_S = 2.0


class Base(DeclarativeBase):
    pass


def _build(url: str):
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    if url.startswith("sqlite"):
        kw = {"connect_args": {"check_same_thread": False}}
        in_memory = ":memory:" in url or url in ("sqlite://", "sqlite:///")
        if in_memory:
            kw["poolclass"] = StaticPool
        eng = create_engine(url, **kw)
        if not in_memory:
            @event.listens_for(eng, "connect")
            def _pragmas(dbapi_conn, _record):  # WAL lets readers and the writer work together; busy_timeout avoids "database is locked"
                cur = dbapi_conn.cursor()
                cur.execute("PRAGMA journal_mode=WAL")
                cur.execute("PRAGMA busy_timeout=5000")
                cur.close()
        return eng
    return create_engine(url, pool_pre_ping=True, pool_recycle=1800)


def init_engine(url: str | None = None, allow_fallback: bool = True, retries: int = STARTUP_RETRIES, delay: float = STARTUP_DELAY_S):
    """Returns (engine, info). info['fallback'] is True if a configured DB was unusable.
    With allow_fallback=False (production) the connection is retried (the DB may still be booting) and a broken
    DATABASE_URL then raises instead of silently using SQLite."""
    url = url or os.environ.get("DATABASE_URL")
    if url:
        attempts = 1 if allow_fallback else max(1, retries)
        last: Exception | None = None
        for i in range(attempts):
            eng = None
            try:
                eng = _build(url)
                with eng.connect():
                    pass
                return eng, {"backend": eng.dialect.name, "fallback": False}
            except Exception as e:  # noqa: BLE001 - any connection problem triggers retry / the documented fallback
                last = e
                if eng is not None:
                    eng.dispose()
                if i + 1 < attempts:
                    log.warning("Database not ready (%s); retry %d/%d in %.0f s", type(e).__name__, i + 1, attempts - 1, delay)
                    time.sleep(delay)
        if not allow_fallback:
            raise RuntimeError(f"Database unavailable ({type(last).__name__}); refusing to fall back to SQLite in production") from last
        log.warning("Configured database unavailable (%s); falling back to SQLite.", type(last).__name__)
        return _build(os.environ.get("SQLITE_URL", "sqlite:///./unisignal.db")), {"backend": "sqlite", "fallback": True}
    return _build(os.environ.get("SQLITE_URL", "sqlite:///./unisignal.db")), {"backend": "sqlite", "fallback": False}
