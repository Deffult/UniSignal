"""API tests for the production-hardening features. Require the full web stack (fastapi, sqlalchemy, httpx)."""
from .conftest import ADMIN, cid, post_report


def test_meta_reports_fictional_and_environment(client):
    j = client.get("/api/meta").json()
    assert j["fictional"] is True and "FICTIONAL" in j["notice"] and j["environment"] == "development"


def test_health_checks_database(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_security_headers_present(client):
    r = client.get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    assert client.get("/api/admin/stats", headers=ADMIN).headers["cache-control"] == "no-store"


def test_admin_actions_are_audited_with_staff_name(client):
    iid = post_report(client, 1).json()["incident"]["id"]
    client.post(f"/api/admin/incidents/{iid}/status", json={"to": "investigating", "reason": "on it"}, headers=ADMIN)
    log = client.get("/api/admin/audit", headers=ADMIN).json()
    assert log[0]["staff"] == "admin" and log[0]["action"] == "set_status" and log[0]["incident_id"] == iid


def test_audit_requires_token(client):
    assert client.get("/api/admin/audit").status_code == 401


def test_repeated_bad_tokens_lock_out_even_the_right_token(client):
    for _ in range(10):
        assert client.get("/api/admin/stats", headers={"X-Admin-Token": "wrong"}).status_code == 403
    assert client.get("/api/admin/stats", headers=ADMIN).status_code == 429


def test_non_ascii_token_does_not_crash(client):
    assert client.get("/api/admin/stats", headers={"X-Admin-Token": b"\xfc"}).status_code in (401, 403)


def test_forwarded_header_ignored_without_trusted_proxy(client):
    for i in range(30):  # IP limit is 30 per window; spoofed headers must not dodge it
        post_report(client, 100 + i, text=f"printer broken number {i} unique words abc{i}", category="printer")
    r = client.post("/api/reports", json={"client_id": cid(999), "building_id": 1, "category": "wifi", "description": "wifi is down again here"},
                    headers={"X-Forwarded-For": "203.0.113.9"})
    assert r.status_code == 429
