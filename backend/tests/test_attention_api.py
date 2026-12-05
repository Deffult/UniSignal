from conftest import ADMIN, post_report


def test_attention_queue_orders_and_requires_staff(client, clock):
    for n in (1, 2, 3):
        post_report(client, n)                                                    # wifi, confirmed by 3 supporters
    for n in (4, 5):
        post_report(client, n, building=3, category="printer", text="Printer jam in the corridor of building three")
    assert client.get("/api/admin/attention").status_code == 401
    assert client.get("/api/admin/attention", params={"limit": 0}, headers=ADMIN).status_code == 422
    clock.advance(hours=5)
    q = client.get("/api/admin/attention", headers=ADMIN).json()
    assert q["total"] == len(q["items"]) >= 1
    top = q["items"][0]
    assert top["category"] == "wifi" and top["status"] == "confirmed" and "waiting_staff" in top["reasons"] and top["waiting_hours"] >= 5
    assert [i["score"] for i in q["items"]] == sorted((i["score"] for i in q["items"]), reverse=True)


def test_staff_action_clears_waiting_flag_and_resolved_leaves_queue(client, clock):
    for n in (1, 2, 3):
        post_report(client, n)
    iid = client.get("/api/incidents").json()[0]["id"]
    client.post(f"/api/admin/incidents/{iid}/status", json={"to": "investigating", "reason": "on it"}, headers=ADMIN)
    item = client.get("/api/admin/attention", headers=ADMIN).json()["items"][0]
    assert "waiting_staff" not in item["reasons"] and "stale" not in item["reasons"]
    clock.advance(hours=30)
    assert "stale" in client.get("/api/admin/attention", headers=ADMIN).json()["items"][0]["reasons"]
    client.post(f"/api/admin/incidents/{iid}/status", json={"to": "resolved", "reason": "fixed"}, headers=ADMIN)
    assert client.get("/api/admin/attention", headers=ADMIN).json()["items"] == []
