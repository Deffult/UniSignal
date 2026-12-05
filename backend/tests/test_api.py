from datetime import timedelta
from .conftest import ADMIN, cid, post_report


def test_meta_and_campus_are_labelled_fictional(client):
    assert "FICTIONAL" in client.get("/api/meta").json()["notice"]
    c = client.get("/api/campus").json()
    assert c["campus"]["fictional"] and "FICTIONAL" in c["campus"]["name"] and len(c["buildings"]) == 8
    assert all(b["health"]["score"] == 100 for b in c["buildings"])


def test_report_creates_incident_then_groups_duplicates_then_confirms(client):
    r1 = post_report(client, 1).json()
    assert r1["grouped"] is False and r1["incident"]["status"] == "reported"
    r2 = post_report(client, 2, text="no wifi at library 2nd floor can't connect").json()
    assert r2["grouped"] is True and r2["incident"]["id"] == r1["incident"]["id"] and "threshold" in r2["grouping"]["best"]["explanation"]
    r3 = post_report(client, 3, text="library wifi not working on second floor").json()
    assert r3["incident"]["status"] == "confirmed" and r3["incident"]["confirm_count"] == 3 and r3["incident"]["report_count"] == 3
    d = client.get(f"/api/incidents/{r1['incident']['id']}").json()
    assert [h["to_status"] for h in d["history"]] == ["reported", "confirmed"] and d["history"][1]["actor"] == "community"
    assert len(d["reports"]) == 3 and "client" not in str(d).lower().replace("client_id", "")


def test_same_client_cannot_inflate_confirmations(client):
    post_report(client, 1)
    for _ in range(2):
        post_report(client, 1, text="Wi-Fi is still down in the library second floor")
    inc = client.get("/api/incidents").json()[0]
    assert inc["report_count"] == 3 and inc["confirm_count"] == 1 and inc["status"] == "reported"
    assert client.post(f"/api/incidents/{inc['id']}/confirm", json={"client_id": cid(1), "kind": "confirm"}).status_code == 409


def test_different_category_or_building_makes_new_incident(client):
    a = post_report(client, 1).json()["incident"]["id"]
    assert post_report(client, 2, category="printer", text="Wi-Fi is down in the library second floor").json()["incident"]["id"] != a
    assert post_report(client, 3, building=2, text="Wi-Fi is down in the library second floor").json()["incident"]["id"] != a


def test_community_confirm_and_resolve_votes(client):
    iid = post_report(client, 1).json()["incident"]["id"]
    assert client.post(f"/api/incidents/{iid}/confirm", json={"client_id": cid(9), "kind": "resolved"}).status_code == 409  # not yet confirmed
    for n in (2, 3):
        r = client.post(f"/api/incidents/{iid}/confirm", json={"client_id": cid(n), "kind": "confirm"}).json()
    assert r["status"] == "confirmed"
    for n in (4, 5, 6):
        r = client.post(f"/api/incidents/{iid}/confirm", json={"client_id": cid(n), "kind": "resolved"}).json()
    assert r["status"] == "resolved" and r["resolution_reason"]
    assert client.post(f"/api/incidents/{iid}/confirm", json={"client_id": cid(7), "kind": "confirm"}).status_code == 409


def test_admin_auth_and_transitions(client):
    iid = post_report(client, 1).json()["incident"]["id"]
    url = f"/api/admin/incidents/{iid}/status"
    assert client.post(url, json={"to": "investigating"}).status_code == 401
    assert client.post(url, json={"to": "investigating"}, headers={"X-Admin-Token": "wrong"}).status_code == 403
    r = client.post(url, json={"to": "investigating", "reason": "tech on it"}, headers=ADMIN)
    assert r.status_code == 200 and r.json()["status"] == "investigating"
    assert client.post(url, json={"to": "reported"}, headers=ADMIN).status_code in (409, 422)
    assert client.post(url, json={"to": "resolved", "reason": "fixed"}, headers=ADMIN).json()["status"] == "resolved"
    assert client.post(url, json={"to": "confirmed"}, headers=ADMIN).status_code == 409
    assert client.get(f"/api/admin/incidents/{iid}/draft-update", headers=ADMIN).json()["generated"] is True
    assert client.get("/api/admin/stats").status_code == 401


def test_validation_errors(client):
    assert client.post("/api/reports", json={"client_id": "short", "building_id": 1, "category": "wifi", "description": "long enough text here"}).status_code == 422
    assert post_report(client, 1, text="too short").status_code == 422
    assert post_report(client, 1, category="nope").status_code == 400
    assert post_report(client, 1, building=999).status_code == 404
    assert client.get("/api/incidents/999").status_code == 404
    assert client.get("/api/incidents?status=bogus").status_code == 422


def test_pii_is_redacted_before_storage(client):
    r = post_report(client, 1, text="Wi-Fi down, email me bob@uni.example or call 555-123-4567", loc="room 12, ID 20241234").json()
    d = client.get(f"/api/incidents/{r['incident']['id']}").json()
    blob = str(d)
    assert "bob@" not in blob and "555-123" not in blob and "20241234" not in blob and "[email removed]" in blob


def test_rate_limit_per_client_and_recovery(client, clock):
    for i in range(5):
        assert post_report(client, 1, category="printer", text=f"printer broken number {i} in hall").status_code == 201
    r = post_report(client, 1, text="one more report that is long enough")
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0
    assert post_report(client, 2).status_code == 201  # other client unaffected
    clock.advance(minutes=11)
    assert post_report(client, 1, text="after the window has passed fine").status_code == 201


def test_health_drops_and_alternatives(client):
    for n in (1, 2, 3):
        post_report(client, n, building=1, category="crowding", text="Study tables completely full everywhere")
    c = client.get("/api/campus").json()["buildings"]
    lib = next(b for b in c if b["code"] == "LIB")
    assert lib["health"]["score"] < 100 and "study" in lib["affected"]
    alts = client.get("/api/buildings/1/alternatives", params={"service": "study"}).json()["alternatives"]
    assert alts and 1 not in [a["building_id"] for a in alts] and alts == sorted(alts, key=lambda a: (a["health"] < 80, a["distance_m"], a["building_id"]))
    assert all("study" in next(b for b in c if b["id"] == a["building_id"])["services"] for a in alts)
    assert client.get("/api/buildings/1/alternatives", params={"service": "bogus"}).status_code == 422
    inc = client.get("/api/incidents").json()[0]
    assert "study" in client.get(f"/api/incidents/{inc['id']}").json()["alternatives"]


def test_maintenance_expires_and_purges(client, clock):
    iid = post_report(client, 1).json()["incident"]["id"]
    clock.advance(hours=49)
    assert client.post("/api/admin/maintenance", headers=ADMIN).json()["auto_transitions"] == 1
    d = client.get(f"/api/incidents/{iid}").json()
    assert d["status"] == "resolved" and d["history"][-1]["actor"] == "system"
    clock.advance(days=31)
    assert client.post("/api/admin/maintenance", headers=ADMIN).json()["purged_incidents"] == 1
    assert client.get(f"/api/incidents/{iid}").status_code == 404


def test_seeded_demo_dataset_runs_through_real_pipeline(make_client):
    c = make_client("full")
    by = {(i["building_id"], i["category"]): i for i in c.get("/api/incidents").json()}
    assert by[(1, "wifi")]["status"] == "confirmed" and by[(1, "wifi")]["report_count"] == 3
    assert by[(3, "printer")]["status"] == "investigating" and by[(2, "elevator")]["status"] == "reported"
    assert by[(7, "lab_equipment")]["status"] == "confirmed" and by[(7, "lab_equipment")]["confirm_count"] == 3 and by[(7, "lab_equipment")]["report_count"] == 2
    assert by[(4, "crowding")]["status"] == "reported" and by[(5, "hvac")]["status"] == "resolved"
    assert len(c.get("/api/incidents?active=true").json()) == 5
    assert "client_hash" not in c.get("/api/incidents/1").text


def test_health_endpoint_reports_database(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["database"]["backend"] == "sqlite"
