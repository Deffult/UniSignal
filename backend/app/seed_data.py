"""True security begins with design and architecture. 'Northfield Demo University' does not exist. Nothing here describes a real campus."""
import logging
from datetime import datetime, timedelta
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as m, services
from .privacy import hash_client

log = logging.getLogger("unisignal.seed")
CAMPUS = {"name": "Northfield Demo University (FICTIONAL)", "description": "Fictional campus used only for demonstration. All buildings, incidents and reports are simulated."}
# code, name, x, y, w, h (metres on a 1000 x 700 plane), services
BUILDINGS = [
    ("LIB", "Library", 120, 100, 160, 110, ["wifi", "study", "printer", "elevator"]),
    ("SCI", "Science Hall", 340, 80, 150, 120, ["wifi", "lab", "elevator", "study"]),
    ("ENG", "Engineering Lab", 560, 90, 170, 110, ["wifi", "lab", "printer"]),
    ("UNI", "Student Union", 400, 300, 180, 120, ["wifi", "study", "food", "printer"]),
    ("ART", "Arts Center", 100, 330, 150, 100, ["wifi", "study"]),
    ("RES", "Residence Hall A", 750, 320, 160, 130, ["wifi", "study", "laundry"]),
    ("MCS", "Math & CS Building", 250, 500, 170, 110, ["wifi", "lab", "printer", "study"]),
    ("HLT", "Health Center", 600, 520, 140, 100, ["wifi"]),
]


def seed_campus(db: Session) -> None:
    c = m.Campus(**CAMPUS, fictional=True)
    db.add(c)
    db.flush()
    for code, name, x, y, w, h, svc in BUILDINGS:
        db.add(m.Building(campus_id=c.id, code=code, name=name, x=x, y=y, w=w, h=h, services=svc))
    db.commit()


def seed_campus_from_def(db: Session, cdef) -> None:
    """Create the campus + buildings from a validated CampusDef (see campus_config.py)."""
    c = m.Campus(name=cdef.name, description=cdef.description, fictional=cdef.fictional)
    db.add(c)
    db.flush()
    for b in cdef.buildings:
        db.add(m.Building(campus_id=c.id, code=b["code"], name=b["name"], x=b["x"], y=b["y"], w=b["w"], h=b["h"], services=b["services"]))
    db.commit()


def sync_campus_from_def(db: Session, cdef) -> dict:
    """Make the database match the campus JSON on EVERY start (buildings are matched by `code`).

    Previously the file was only applied to an empty database, so editing it later (new building, moved rectangle,
    "fictional": false) was silently ignored. Buildings that disappeared from the file are removed only if they have
    no incidents; otherwise they are kept (their history must not be lost) and a warning is logged."""
    c = db.scalars(select(m.Campus)).first()
    if c is None:
        seed_campus_from_def(db, cdef)
        return {"created": True, "added": len(cdef.buildings), "updated": 0, "removed": 0, "kept_with_incidents": 0}
    c.name, c.description, c.fictional = cdef.name, cdef.description, cdef.fictional
    existing = {b.code.upper(): b for b in db.scalars(select(m.Building))}
    added = updated = removed = kept = 0
    wanted = set()
    for b in cdef.buildings:
        key = b["code"].upper()
        wanted.add(key)
        row = existing.get(key)
        if row is None:
            db.add(m.Building(campus_id=c.id, code=b["code"], name=b["name"], x=b["x"], y=b["y"], w=b["w"], h=b["h"], services=b["services"]))
            added += 1
            continue
        new = {"name": b["name"], "x": b["x"], "y": b["y"], "w": b["w"], "h": b["h"], "services": b["services"]}
        if any(getattr(row, k) != v for k, v in new.items()):
            for k, v in new.items():
                setattr(row, k, v)
            updated += 1
    for key, row in existing.items():
        if key in wanted:
            continue
        if db.scalars(select(m.Incident.id).where(m.Incident.building_id == row.id).limit(1)).first():
            kept += 1
            log.warning("Building %s is not in the campus file any more but has incidents, so it was kept.", row.code)
        else:
            db.delete(row)
            removed += 1
    db.commit()
    return {"created": False, "added": added, "updated": updated, "removed": removed, "kept_with_incidents": kept}


def seed_demo_reports(db: Session, now: datetime) -> None:
    """Runs the REAL pipeline (grouping, confirmation thresholds, admin transitions) with fictional reports at past timestamps."""
    cl = lambda n: hash_client(f"fictional-seed-client-{n:02d}")  # noqa: E731
    t = lambda mins: now - timedelta(minutes=mins)  # noqa: E731
    bid = {b.code: b.id for b in db.query(m.Building)}
    def rep(code, cat, text, loc, n, mins):
        return services.submit_report(db, building_id=bid[code], category=cat, description=text, location_detail=loc, client_hash=cl(n), now=t(mins))["incident"]
    rep("LIB", "wifi", "Wi-Fi keeps dropping on the second floor", None, 1, 55)
    rep("LIB", "wifi", "No wifi at the library 2nd floor, cannot connect", None, 2, 40)
    rep("LIB", "wifi", "Library wifi down near the study carrels, second floor", None, 3, 25)
    rep("ENG", "printer", "Printer shows a constant paper jam error", "Room 104", 4, 130)
    i = rep("ENG", "printer", "Room 104 printer jammed error, will not print", "Room 104", 5, 110)
    services.admin_transition(db, i.id, "investigating", "Technician assigned (simulated)", t(60))
    rep("SCI", "elevator", "Elevator B is stuck and not responding", "Elevator B", 6, 20)
    rep("MCS", "lab_equipment", "3D printers in lab 2 will not start, error E12", "Lab 2", 1, 90)
    j = rep("MCS", "lab_equipment", "Lab 2 3D printer error E12, will not power up", "Lab 2", 7, 70)
    services.confirm(db, j.id, cl(8), "confirm", t(45))
    rep("UNI", "crowding", "Study tables completely full on the ground floor", None, 2, 15)
    rep("UNI", "crowding", "No seats left in the ground floor study area", None, 3, 10)
    for n, mins in ((4, 300), (5, 290), (6, 280)):
        k = rep("ART", "hvac", "Arts Center is freezing, heating seems off", None, n, mins)
    services.admin_transition(db, k.id, "investigating", "Facilities notified (simulated)", t(250))
    services.admin_transition(db, k.id, "resolved", "Valve replaced (simulated)", t(180))
