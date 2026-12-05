from datetime import datetime, timedelta
from app.privacy import hash_client, redact
from app.ratelimit import RateLimiter
from app.status_engine import (CONFIRM_THRESHOLD, EXPIRE_HOURS, RESOLVE_THRESHOLD, affected_services, alternatives, auto_transition, building_health,
                               can_admin_transition, severity_for)

NOW = datetime(2026, 3, 2, 12, 0)


def test_confirmation_threshold():
    assert auto_transition("reported", CONFIRM_THRESHOLD - 1, 0, NOW, NOW) is None
    assert auto_transition("reported", CONFIRM_THRESHOLD, 0, NOW, NOW)[:2] == ("confirmed", "community")


def test_community_resolution_needs_confirmed_state():
    assert auto_transition("reported", 1, RESOLVE_THRESHOLD, NOW, NOW) is None
    assert auto_transition("confirmed", 3, RESOLVE_THRESHOLD, NOW, NOW)[0] == "resolved"
    assert auto_transition("investigating", 3, RESOLVE_THRESHOLD, NOW, NOW)[0] == "resolved"


def test_expiry_only_for_unconfirmed():
    old = NOW - timedelta(hours=EXPIRE_HOURS + 1)
    assert auto_transition("reported", 1, 0, old, NOW)[:2] == ("resolved", "system")
    assert auto_transition("confirmed", 3, 0, old, NOW) is None


def test_admin_transition_rules():
    assert can_admin_transition("reported", "investigating") and can_admin_transition("resolved", "investigating")
    assert not can_admin_transition("resolved", "confirmed") and not can_admin_transition("confirmed", "reported")


def test_severity_escalates_with_support():
    assert severity_for("printer", 1) == 1 and severity_for("printer", 5) == 2 and severity_for("power", 9) == 3


def test_health_scoring_and_labels():
    assert building_health([])["score"] == 100
    h = building_health([{"category": "wifi", "status": "confirmed", "confirm_count": 3}])
    assert h["score"] == 70 and h["label"] == "degraded"
    assert building_health([{"category": "power", "status": "confirmed", "confirm_count": 1}, {"category": "water", "status": "confirmed", "confirm_count": 1}])["label"] == "disrupted"
    assert building_health([{"category": "wifi", "status": "resolved", "confirm_count": 5}])["score"] == 100


def test_affected_services_building_wide_vs_specific():
    assert affected_services(["wifi", "study"], [{"category": "wifi", "status": "reported"}]) == ["wifi"]
    assert affected_services(["wifi", "study"], [{"category": "power", "status": "confirmed"}]) == ["study", "wifi"]


def test_alternatives_exclude_affected_and_sort_by_health_then_distance():
    def b(i, x, score, aff=(), svc=("study",)):
        return {"id": i, "name": f"B{i}", "x": x, "y": 0, "w": 10, "h": 10, "services": list(svc), "affected": list(aff), "health": {"score": score, "label": "x"}}
    origin = b(1, 0, 40, aff=["study"])
    out = alternatives(origin, "study", [origin, b(2, 100, 90), b(3, 500, 95), b(4, 50, 60), b(5, 60, 90, aff=["study"]), b(6, 10, 30), b(7, 20, 90, svc=("lab",))])
    assert [a["building_id"] for a in out] == [2, 3, 4]


def test_redaction_removes_pii():
    t = redact("Email me at jane.doe@uni.example or call +1 (555) 123-4567, id 20241234, see https://x.example/p \x07ok")
    for leak in ("jane", "555", "20241234", "https://"):
        assert leak not in t
    assert "[email removed]" in t and "\x07" not in t


def test_client_hash_is_salted_and_deterministic():
    assert hash_client("abc", "s1") == hash_client("abc", "s1") != hash_client("abc", "s2")
    assert "abc" not in hash_client("abc", "s1")


def test_rate_limiter_sliding_window_with_injected_clock():
    r, t = RateLimiter(), NOW
    assert all(r.check("k", 3, 60, t + timedelta(seconds=i))[0] for i in range(3))
    ok, retry = r.check("k", 3, 60, t + timedelta(seconds=10))
    assert not ok and retry == 50
    assert r.check("k", 3, 60, t + timedelta(seconds=61))[0]
    assert r.check("other", 3, 60, t)[0]
