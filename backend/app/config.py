"""Central configuration (stdlib only, so it is unit-testable without the web stack).

Two modes:
  * development (default): demo-friendly defaults, SQLite fallback, demo seed data.
  * production (UNISIGNAL_ENV=production): refuses to start with demo secrets, requires a real database,
    never silently falls back to SQLite and never seeds fictional reports.
"""
import os
from dataclasses import dataclass, field
from typing import Mapping

DEFAULT_ADMIN_TOKEN = "demo-admin-token"
DEFAULT_SALT = "dev-salt-change-me"
MIN_TOKEN_LEN = 24
MIN_SALT_LEN = 16


class ConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    env: str = "development"
    admin_tokens: Mapping[str, str] = field(default_factory=lambda: {"admin": DEFAULT_ADMIN_TOKEN})  # staff name -> token
    salt: str = DEFAULT_SALT
    database_url: str | None = None
    seed: str = "full"
    cors_origins: tuple = ("http://localhost:5173", "http://localhost:8080")
    proxy_hops: int = 0          # number of trusted reverse proxies in front of the API (0 = use socket peer)
    campus_config: str | None = None
    maintenance_interval_min: int = 30  # background expiry/purge job; 0 disables it (then call POST /api/admin/maintenance from cron)

    @property
    def production(self) -> bool:
        return self.env == "production"

    @property
    def admin_token_is_default(self) -> bool:
        return DEFAULT_ADMIN_TOKEN in self.admin_tokens.values()


def parse_admin_tokens(raw_multi: str | None, raw_single: str | None) -> dict[str, str]:
    """ADMIN_TOKENS="alice=tok1,bob=tok2" gives each staff member an identity for the audit log.
    ADMIN_TOKEN (single shared token) is still accepted and maps to the name 'admin'."""
    out: dict[str, str] = {}
    for part in (raw_multi or "").split(","):
        part = part.strip()
        if not part:
            continue
        name, sep, tok = part.partition("=")
        name, tok = name.strip(), tok.strip()
        if not sep or not name or not tok:
            raise ConfigError(f"ADMIN_TOKENS entry must look like name=token, got {part.split('=')[0]!r}")
        if name in out:
            raise ConfigError(f"Duplicate staff name in ADMIN_TOKENS: {name!r}")
        out[name] = tok
    if not out:
        out["admin"] = (raw_single or DEFAULT_ADMIN_TOKEN).strip() or DEFAULT_ADMIN_TOKEN
    return out


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    e = os.environ if env is None else env
    mode = (e.get("UNISIGNAL_ENV") or "development").strip().lower()
    if mode not in ("development", "production"):
        raise ConfigError("UNISIGNAL_ENV must be 'development' or 'production'")
    default_seed = "none" if mode == "production" else "full"
    try:
        hops = int(e.get("TRUSTED_PROXY_HOPS", "0") or 0)
    except ValueError as ex:
        raise ConfigError("TRUSTED_PROXY_HOPS must be an integer") from ex
    if hops < 0 or hops > 5:
        raise ConfigError("TRUSTED_PROXY_HOPS must be between 0 and 5")
    try:
        interval = int(e.get("MAINTENANCE_INTERVAL_MIN", "30") or 30)
    except ValueError as ex:
        raise ConfigError("MAINTENANCE_INTERVAL_MIN must be an integer (minutes, 0 = off)") from ex
    if interval < 0 or interval > 1440:
        raise ConfigError("MAINTENANCE_INTERVAL_MIN must be between 0 and 1440")
    s = Settings(
        env=mode,
        admin_tokens=parse_admin_tokens(e.get("ADMIN_TOKENS"), e.get("ADMIN_TOKEN")),
        salt=e.get("UNISIGNAL_SALT", DEFAULT_SALT),
        database_url=(e.get("DATABASE_URL") or None),
        seed=(e.get("UNISIGNAL_SEED") or default_seed).lower(),
        cors_origins=tuple(o.strip() for o in e.get("CORS_ORIGINS", "http://localhost:5173,http://localhost:8080").split(",") if o.strip()),
        proxy_hops=hops,
        campus_config=(e.get("CAMPUS_CONFIG") or None),
        maintenance_interval_min=interval,
    )
    validate(s)
    return s


def problems(s: Settings) -> list[str]:
    """Everything that makes these settings unsafe for a real deployment."""
    p = []
    if any(t == DEFAULT_ADMIN_TOKEN for t in s.admin_tokens.values()):
        p.append("staff token is the public demo default")
    if any(len(t) < MIN_TOKEN_LEN for t in s.admin_tokens.values()):
        p.append(f"every staff token must be at least {MIN_TOKEN_LEN} characters")
    if len(set(s.admin_tokens.values())) != len(s.admin_tokens):
        p.append("two staff members share the same token (audit log would be meaningless)")
    if s.salt == DEFAULT_SALT or len(s.salt) < MIN_SALT_LEN:
        p.append(f"UNISIGNAL_SALT must be set to a private random value (>= {MIN_SALT_LEN} chars)")
    if not s.database_url:
        p.append("DATABASE_URL is required (no SQLite fallback in production)")
    if s.seed not in ("none", "0"):
        p.append("UNISIGNAL_SEED must be 'none' (fictional demo data is never loaded in production)")
    if not s.campus_config:
        p.append("CAMPUS_CONFIG is required (path to your real campus JSON, see config/campus.example.json)")
    if any(o == "*" for o in s.cors_origins):
        p.append("CORS_ORIGINS must list explicit origins, not '*'")
    return p


def validate(s: Settings) -> None:
    if s.production and (bad := problems(s)):
        raise ConfigError("Refusing to start in production: " + "; ".join(bad))
