"""Pure-logic tests (no web stack needed)."""
import json
import os
import tempfile
from datetime import datetime, timedelta

from app import campus_config
from app.config import ConfigError, load_settings, parse_admin_tokens
from app.grouping import jaccard, tokens
from app.ratelimit import RateLimiter

GOOD = {"UNISIGNAL_ENV": "production", "ADMIN_TOKENS": "alice=" + "a" * 30 + ",bob=" + "b" * 30, "UNISIGNAL_SALT": "s" * 32,
        "DATABASE_URL": "postgresql://u:p@db/x", "CAMPUS_CONFIG": "/cfg/campus.json", "CORS_ORIGINS": "https://signal.example.edu"}


def _fails(env):
    try:
        load_settings(env)
    except ConfigError as e:
        return str(e)
    return None


def test_dev_defaults_work():
    s = load_settings({})
    assert not s.production and s.admin_token_is_default and s.seed == "full"


def test_production_accepts_good_config():
    s = load_settings(GOOD)
    assert s.production and set(s.admin_tokens) == {"alice", "bob"} and s.seed == "none"


def test_production_rejects_each_unsafe_setting():
    assert "demo default" in _fails({**GOOD, "ADMIN_TOKENS": "", "ADMIN_TOKEN": ""})
    assert "24 characters" in _fails({**GOOD, "ADMIN_TOKENS": "alice=short"})
    assert "same token" in _fails({**GOOD, "ADMIN_TOKENS": "a=" + "x" * 30 + ",b=" + "x" * 30})
    assert "UNISIGNAL_SALT" in _fails({k: v for k, v in GOOD.items() if k != "UNISIGNAL_SALT"})
    assert "DATABASE_URL" in _fails({k: v for k, v in GOOD.items() if k != "DATABASE_URL"})
    assert "CAMPUS_CONFIG" in _fails({k: v for k, v in GOOD.items() if k != "CAMPUS_CONFIG"})
    assert "UNISIGNAL_SEED" in _fails({**GOOD, "UNISIGNAL_SEED": "full"})
    assert "CORS" in _fails({**GOOD, "CORS_ORIGINS": "*"})


def test_token_parsing_errors():
    for bad in ("noequals", "=tok", "a=", "a=1,a=2"):
        try:
            parse_admin_tokens(bad, None)
        except ConfigError:
            continue
        raise AssertionError(bad)


def test_arabic_variants_group_together():
    a = tokens("مفيش واي فاي في الدور التاني")
    b = tokens("الوايفاي واقع في الدور التاني")
    assert "wifi" in a and "wifi" in b
    assert jaccard(a, b) >= 0.4
    assert tokens("الطابعة معطلة في غرفة ١٠٤") >= {"104"}  # Arabic-Indic digits normalised


def test_english_tokens_unchanged():
    assert tokens("Wi-Fi keeps dropping on the second floor") == {"wifi", "dropping", "second", "floor"}
    assert tokens("Room 104 printers") == {"room", "104", "printer"}


def test_campus_config_validation():
    ok = {"name": "X University", "buildings": [{"code": "A1", "name": "A", "x": 0, "y": 0, "w": 100, "h": 100, "services": ["wifi"]}]}
    assert campus_config.parse(ok).buildings[0]["services"] == ["wifi"]
    bad_cases = [{**ok, "buildings": []}, {**ok, "name": ""},
                 {**ok, "buildings": [{**ok["buildings"][0], "x": 950}]},
                 {**ok, "buildings": [ok["buildings"][0], ok["buildings"][0]]},
                 {**ok, "buildings": [{**ok["buildings"][0], "services": ["Wi-Fi!"]}]}]
    for b in bad_cases:
        try:
            campus_config.parse(b)
        except campus_config.CampusConfigError:
            continue
        raise AssertionError(b)


def test_campus_config_file_loading():
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump({"name": "جامعة", "buildings": [{"code": "M", "name": "المكتبة", "x": 1, "y": 1, "w": 50, "h": 50}]}, f, ensure_ascii=False)
    try:
        assert campus_config.load(f.name).buildings[0]["name"] == "المكتبة"
    finally:
        os.unlink(f.name)
    try:
        campus_config.load("/nonexistent.json")
    except campus_config.CampusConfigError:
        pass
    else:
        raise AssertionError


def test_ratelimiter_blocked_is_read_only_and_memory_is_bounded():
    rl, t0 = RateLimiter(), datetime(2026, 1, 1)
    assert rl.blocked("k", 2, 60, t0) == (False, 0)
    rl.check("k", 2, 60, t0)
    rl.check("k", 2, 60, t0)
    assert rl.blocked("k", 2, 60, t0)[0] is True
    assert rl.blocked("k", 2, 60, t0 + timedelta(seconds=61)) == (False, 0)
    for i in range(1200):  # many one-off clients, later than IDLE_SECONDS
        rl.check(f"c{i}", 5, 60, t0)
    rl.check("late", 5, 60, t0 + timedelta(hours=3))
    for _ in range(600):
        rl.check("late", 1000, 60, t0 + timedelta(hours=3))
    assert rl.size() < 50
