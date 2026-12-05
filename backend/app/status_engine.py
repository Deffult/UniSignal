"""Status transitions, community thresholds, building health and nearby alternatives. Pure logic + small helpers."""
import math
from datetime import datetime, timedelta

STATUSES = ["reported", "confirmed", "investigating", "resolved"]
CONFIRM_THRESHOLD = 3     # distinct anonymous supporters (reporters + confirmers) -> confirmed
RESOLVE_THRESHOLD = 3     # distinct "it is fixed" votes on confirmed/investigating incidents -> resolved
EXPIRE_HOURS = 48         # unconfirmed reports with no activity expire
RETENTION_DAYS = 30       # resolved incidents (and their reports) are purged after this
ADMIN_ALLOWED = {"reported": {"confirmed", "investigating", "resolved"}, "confirmed": {"investigating", "resolved"},
                 "investigating": {"confirmed", "resolved"}, "resolved": {"investigating"}}

# service=None means building-wide (affects every service in the building)
CATEGORIES = {
    "wifi": {"label": "Wi-Fi outage", "service": "wifi", "severity": 2, "penalty": 25},
    "power": {"label": "Power outage", "service": None, "severity": 3, "penalty": 50},
    "elevator": {"label": "Elevator out of service", "service": "elevator", "severity": 2, "penalty": 20},
    "printer": {"label": "Printer / print station down", "service": "printer", "severity": 1, "penalty": 15},
    "lab_equipment": {"label": "Lab equipment fault", "service": "lab", "severity": 2, "penalty": 25},
    "hvac": {"label": "Heating / cooling problem", "service": None, "severity": 1, "penalty": 20},
    "water": {"label": "Water leak / no water", "service": None, "severity": 3, "penalty": 35},
    "crowding": {"label": "Study space overcrowded", "service": "study", "severity": 1, "penalty": 15},
}
STATUS_FACTOR = {"reported": 0.5, "confirmed": 1.0, "investigating": 0.8, "resolved": 0.0}


def can_admin_transition(frm: str, to: str) -> bool:
    return to in ADMIN_ALLOWED.get(frm, set())


def severity_for(category: str, supporters: int) -> int:
    return min(3, CATEGORIES[category]["severity"] + (1 if supporters >= 5 else 0))


def auto_transition(status: str, supporters: int, resolve_votes: int, last_activity: datetime, now: datetime):
    """Returns (new_status, actor, reason) or None. Order matters: resolution beats confirmation."""
    if status in ("confirmed", "investigating") and resolve_votes >= RESOLVE_THRESHOLD:
        return "resolved", "community", f"{resolve_votes} distinct community votes say it is fixed"
    if status == "reported" and supporters >= CONFIRM_THRESHOLD:
        return "confirmed", "community", f"{supporters} distinct anonymous supporters (threshold {CONFIRM_THRESHOLD})"
    if status == "reported" and now - last_activity > timedelta(hours=EXPIRE_HOURS):
        return "resolved", "system", f"expired: unconfirmed and no activity for {EXPIRE_HOURS} h"
    return None


def building_health(incidents: list[dict]) -> dict:
    """incidents: dicts with category, status, confirm_count. Returns score 0-100 with the itemised penalties."""
    items, total = [], 0.0
    for i in incidents:
        f = STATUS_FACTOR[i["status"]]
        if f == 0:
            continue
        mult = min(1.5, 1 + 0.1 * max(0, i["confirm_count"] - 1))
        pen = round(CATEGORIES[i["category"]]["penalty"] * f * mult, 1)
        total += pen
        items.append({"category": i["category"], "status": i["status"], "penalty": pen})
    score = max(0, round(100 - total))
    return {"score": score, "label": "healthy" if score >= 80 else "degraded" if score >= 50 else "disrupted", "penalties": items}


def affected_services(services: list[str], incidents: list[dict]) -> list[str]:
    hit = set()
    for i in incidents:
        if i["status"] == "resolved":
            continue
        s = CATEGORIES[i["category"]]["service"]
        hit.update(services if s is None else ([s] if s in services else []))
    return sorted(hit)


def alternatives(origin: dict, service: str, others: list[dict]) -> list[dict]:
    """origin/others: dicts with id,name,x,y,w,h,services,health,affected. Nearest buildings offering `service` that are usable."""
    cx, cy = origin["x"] + origin["w"] / 2, origin["y"] + origin["h"] / 2
    out = []
    for b in others:
        if b["id"] == origin["id"] or service not in b["services"] or service in b["affected"] or b["health"]["score"] < 50:
            continue
        d = math.hypot(b["x"] + b["w"] / 2 - cx, b["y"] + b["h"] / 2 - cy)
        out.append({"building_id": b["id"], "name": b["name"], "distance_m": round(d), "walk_min": max(1, math.ceil(d / 80)),
                    "health": b["health"]["score"], "health_label": b["health"]["label"],
                    "reason": f"{service} not reported as affected; building health {b['health']['score']}/100"})
    return sorted(out, key=lambda a: (a["health"] < 80, a["distance_m"], a["building_id"]))
