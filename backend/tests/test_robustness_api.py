"""API tests for the v1.2 fixes. Need the web stack (pip install -r requirements-dev.txt)."""
from datetime import datetime, timedelta

from sqlalchemy import create_engine, select
from sqlalchemy.pool import StaticPool

from app import models as m
from app.seed_data import sync_campus_from_def
from app import campus_config
from .conftest import ADMIN, cid, post_report


def _confirmed_then_community_resolved(client, base=10):
    iid = post_report(client, base).json()["incident"]["id"]
    for n in (base + 1, base + 2):
        client.post(f"/api/incidents/{iid}/confirm", json={"client_id": cid(n), "kind": "confirm"})
    for n in (base + 3, base + 4, base + 5):
        client.post(f"/api/incidents/{iid}/confirm", json={"client_id": cid(n), "kind": "resolved"})
    assert client.get(f"/api/incidents/{iid}").json()["status"] == "resolved"
    return iid


def test_reopened_incident_is_not_instantly_closed_again(client, clock):
    iid = _confirmed_then_community_resolved(client)
    url = f"/api/admin/incidents/{iid}/status"
    assert client.post(url, json={"to": "investigating", "reason": "problem is back"}, headers=ADMIN).json()["resolve_votes"] == 0
    clock.advance(minutes=1)
    client.post("/api/admin/maintenance", headers=ADMIN)  # used to re-close it using the OLD "fixed" votes
    assert client.get(f"/api/incidents/{iid}").json()["status"] == "investigating"
    # the earlier voters may vote again for the new episode
    assert client.post(f"/api/incidents/{iid}/confirm", json={"client_id": cid(13), "kind": "resolved"}).status_code == 200


def test_timestamps_are_explicit_utc(client):
    inc = post_report(client, 1).json()["incident"]
    assert inc["created_at"].endswith("Z") and inc["last_activity_at"].endswith("Z")
    d = client.get(f"/api/incidents/{inc['id']}").json()
    assert d["reports"][0]["created_at"].endswith("Z") and d["history"][0]["created_at"].endswith("Z")
    assert client.get("/api/admin/audit", headers=ADMIN).json() == [] or client.get("/api/admin/audit", headers=ADMIN).json()[0]["created_at"].endswith("Z")


def test_huge_ids_are_a_clean_422_not_a_500(client):
    big = 10**25
    assert client.get(f"/api/incidents/{big}").status_code == 422
    assert client.get(f"/api/buildings/{big}/alternatives", params={"service": "wifi"}).status_code == 422
    assert client.get("/api/incidents", params={"building_id": big}).status_code == 422
    assert post_report(client, 1, building=big).status_code == 422
    assert client.post(f"/api/incidents/{big}/confirm", json={"client_id": cid(1), "kind": "confirm"}).status_code == 422


def test_confirmations_are_limited_per_source_address(client):
    iid = post_report(client, 1).json()["incident"]["id"]
    codes = [client.post(f"/api/incidents/{iid}/confirm", json={"client_id": cid(100 + n), "kind": "confirm"}).status_code for n in range(65)]
    assert codes[:2] == [200, 200] and codes.count(429) >= 1  # fresh client ids from one address cannot flood votes


def test_staff_reason_is_redacted_in_history_and_audit(client):
    iid = post_report(client, 1).json()["incident"]["id"]
    client.post(f"/api/admin/incidents/{iid}/status", json={"to": "investigating", "reason": "call Sam on 555-123-4567"}, headers=ADMIN)
    assert "555-123" not in str(client.get(f"/api/incidents/{iid}").json()) and "555-123" not in str(client.get("/api/admin/audit", headers=ADMIN).json())


def test_incident_list_limit(client):
    for n in range(3):
        post_report(client, n + 1, category=["printer", "elevator", "hvac"][n], text=f"something is broken number {n} here")
    assert len(client.get("/api/incidents", params={"limit": 2}).json()) == 2
    assert client.get("/api/incidents", params={"limit": 0}).status_code == 422


def test_api_responses_carry_csp(client):
    assert "default-src 'none'" in client.get("/api/health").headers["content-security-policy"]


def test_campus_file_is_applied_on_every_start_not_only_when_empty():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    from app.database import Base
    from sqlalchemy.orm import sessionmaker
    Base.metadata.create_all(eng)
    mk = lambda **kw: campus_config.parse({"name": kw.get("name", "U"), "fictional": kw.get("fict", True), "buildings": kw["b"]})  # noqa: E731
    b = lambda code, x=0, svc=("wifi",): {"code": code, "name": code, "x": x, "y": 0, "w": 10, "h": 10, "services": list(svc)}  # noqa: E731
    with sessionmaker(eng)() as db:
        assert sync_campus_from_def(db, mk(b=[b("A"), b("B")]))["created"] is True
        r = sync_campus_from_def(db, mk(name="Real U", fict=False, b=[b("A", x=50), b("C")]))
        assert r == {"created": False, "added": 1, "updated": 1, "removed": 1, "kept_with_incidents": 0}
        c = db.scalars(select(m.Campus)).one()
        assert c.name == "Real U" and c.fictional is False                       # demo banner can really be switched off
        assert {x.code for x in db.scalars(select(m.Building))} == {"A", "C"}
        a = db.scalars(select(m.Building).where(m.Building.code == "A")).one()
        now = datetime(2026, 3, 2)
        db.add(m.Incident(building_id=a.id, category="wifi", title="t", created_at=now, updated_at=now, last_activity_at=now, last_report_at=now))
        db.commit()
        r = sync_campus_from_def(db, mk(b=[b("C")]))                              # A disappears from the file but has history
        assert r["kept_with_incidents"] == 1 and r["removed"] == 0


def test_analytics_and_csv_export(client, clock):
    for n in (1, 2, 3):
        post_report(client, n)
    post_report(client, 4, building=3, category="printer", text="Printer jam =cmd in room 12", loc="=evil")
    a = client.get("/api/admin/analytics", params={"days": 7}, headers=ADMIN).json()
    assert a["total_reports"] == 4 and a["open_now"] == 2 and len(a["days"]) == 7 and a["days"][-1]["count"] == 4
    assert a["by_category"][0] == {"category": "wifi", "count": 3} and a["top_buildings"][0]["count"] == 3
    assert client.get("/api/admin/analytics").status_code == 401 and client.get("/api/admin/analytics", params={"days": 0}, headers=ADMIN).status_code == 422
    r = client.get("/api/admin/export/incidents.csv", headers=ADMIN)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv") and "attachment" in r.headers["content-disposition"]
    assert "'=evil" in r.text and "client" not in r.text.lower() and client.get("/api/admin/export/incidents.csv").status_code == 401
    assert client.get("/api/admin/audit", headers=ADMIN).json()[0]["action"] == "export"
