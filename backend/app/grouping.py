"""Explainable duplicate detection. Hard filters (same building, same category, still open) are applied by the
caller; this module scores the remaining candidates with fixed, documented weights."""
import re
from dataclasses import dataclass
from datetime import datetime

WEIGHTS = {"time": 0.40, "text": 0.35, "location": 0.25}
GROUP_THRESHOLD = 0.55
FULL_TIME_MIN, ZERO_TIME_MIN = 30, 360
LOCATION_VETO_BELOW = 0.5  # both reports name a location and they clearly differ (e.g. "Room 104" vs "Room 301") -> never grouped
STOP = set("a an the is are was were be to of in on at and or for it its this that there with my our i we you not no cant cannot keeps still very really again today now just please".split())
# Arabic stop words, written in normalised form (see normalize_ar)
STOP_AR = set("في من علي الي عن مع هذا هذه ذلك لا ما هل كل او و ان قد لم لن تم هنا هناك جدا مش مفيش".split())
_TASHKEEL = re.compile("[\u064b-\u065f\u0670\u0640]")  # diacritics + tatweel
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_WIFI = re.compile(r"wi[\s-]?fi|واي[\s-]?فاي")


def normalize_ar(text: str) -> str:
    """Light, deterministic Arabic normalisation so spelling variants compare equal."""
    t = _TASHKEEL.sub("", text).translate(_AR_DIGITS)
    for src, dst in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ٱ", "ا"), ("ى", "ي"), ("ة", "ه"), ("ؤ", "و"), ("ئ", "ي")):
        t = t.replace(src, dst)
    return t


def tokens(text: str) -> set[str]:
    t = _WIFI.sub("wifi", normalize_ar((text or "").lower()))
    out = set()
    for w in re.findall(r"[^\W_]+", t):
        ascii_word = w.isascii()
        if w in STOP or w in STOP_AR or len(w) < 2:
            continue
        if ascii_word:
            out.add(w[:-1] if len(w) > 3 and w.endswith("s") else w)
        else:
            out.add(w[2:] if len(w) > 4 and w.startswith("ال") else w)  # drop the definite article
    return out


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b and (a | b) else 0.0


def time_score(delta_min: float) -> float:
    if delta_min <= FULL_TIME_MIN:
        return 1.0
    if delta_min >= ZERO_TIME_MIN:
        return 0.0
    return round(1 - (delta_min - FULL_TIME_MIN) / (ZERO_TIME_MIN - FULL_TIME_MIN), 4)


@dataclass
class Profile:
    incident_id: int
    texts: list[str]
    location_detail: str | None
    last_at: datetime


def score_candidate(desc: str, loc: str | None, now: datetime, p: Profile) -> dict:
    delta = max(0.0, (now - p.last_at).total_seconds() / 60)
    t_sc = time_score(delta)
    new_t = tokens(desc)
    old_t = set().union(*[tokens(x) for x in p.texts]) if p.texts else set()
    x_sc = 0.5 if not new_t or not old_t else round(jaccard(new_t, old_t), 4)
    if loc and p.location_detail:
        a, b = tokens(loc), tokens(p.location_detail)
        l_sc = 1.0 if loc.strip().lower() == p.location_detail.strip().lower() else round(jaccard(a, b), 4)
        l_note = "both reports name a location"
        vetoed = l_sc < LOCATION_VETO_BELOW
    else:
        l_sc, l_note, vetoed = 0.5, "location missing on one side (neutral 0.5)", False
    parts = {"time": t_sc, "text": x_sc, "location": l_sc}
    total = round(sum(WEIGHTS[k] * v for k, v in parts.items()), 4)
    expl = (f"time {t_sc:.2f} ({delta:.0f} min since last report) × {WEIGHTS['time']} + text overlap {x_sc:.2f} × {WEIGHTS['text']} "
            f"+ location {l_sc:.2f} ({l_note}) × {WEIGHTS['location']} = {total:.2f} (threshold {GROUP_THRESHOLD})"
            + (f"; VETO: location detail differs (< {LOCATION_VETO_BELOW})" if vetoed else ""))
    return {"incident_id": p.incident_id, "total": total, "parts": parts, "weights": WEIGHTS, "vetoed": vetoed, "explanation": expl}


def best_match(desc: str, loc: str | None, now: datetime, profiles: list[Profile]) -> dict:
    scored = sorted((score_candidate(desc, loc, now, p) for p in profiles), key=lambda s: (-s["total"], s["incident_id"]))
    base = {"threshold": GROUP_THRESHOLD, "candidates": [{"incident_id": s["incident_id"], "total": s["total"]} for s in scored]}
    ok = [s for s in scored if not s["vetoed"]]
    if ok and ok[0]["total"] >= GROUP_THRESHOLD:
        return {**base, "decision": "grouped", "incident_id": ok[0]["incident_id"], "score": ok[0]["total"], "best": ok[0]}
    return {**base, "decision": "new_incident", "incident_id": None, "score": scored[0]["total"] if scored else None,
            "best": scored[0] if scored else None,
            "reason": ("closest open incident was vetoed: its location detail clearly differs" if scored and scored[0]["vetoed"] and scored[0]["total"] >= GROUP_THRESHOLD
                       else "no open incident in this building and category scored above the threshold") if scored else "no open incident in this building and category"}
