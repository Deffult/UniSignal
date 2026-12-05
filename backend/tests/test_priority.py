from datetime import datetime, timedelta
from app.priority import triage_priority

NOW = datetime(2026, 3, 2, 12, 0)


def tp(status="confirmed", sev=2, sup=3, votes=0, age_h=1, staff_h=None):
    return triage_priority(status, sev, sup, votes, NOW - timedelta(hours=age_h), None if staff_h is None else NOW - timedelta(hours=staff_h), NOW)


def test_resolved_and_lonely_reports_need_no_attention():
    assert tp("resolved") is None
    assert tp("reported", sup=1) is None


def test_waiting_staff_and_ordering_by_severity_and_wait():
    a, b, c = tp(sev=3, age_h=10), tp(sev=2, age_h=10), tp(sev=2, age_h=1)
    assert "waiting_staff" in a["reasons"] and "high_severity" in a["reasons"]
    assert a["score"] > b["score"] > c["score"]


def test_waiting_time_is_capped():
    assert tp(age_h=72)["score"] == tp(age_h=500)["score"]


def test_stale_investigation_and_fix_votes():
    fresh, stale = tp("investigating", staff_h=2), tp("investigating", staff_h=30)
    assert "stale" not in fresh["reasons"] and "stale" in stale["reasons"] and stale["score"] > fresh["score"]
    assert "fix_votes" in tp(votes=1)["reasons"] and "fix_votes" not in tp("reported", votes=1)["reasons"]


def test_levels_and_near_confirmation_discount():
    assert tp(sev=3, sup=10, age_h=72, votes=1)["level"] == "urgent"
    assert tp("reported", sev=1, sup=2)["level"] == "normal" and "near_confirmation" in tp("reported", sup=2)["reasons"]
