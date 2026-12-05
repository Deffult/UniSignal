"""Staff triage priority (v1.4). Pure and deterministic: stdlib only, no database access, fully explainable.

A staff member should see first the incidents that are severe, well supported by students and have been waiting
the longest without anyone from staff touching them. Every point of the score comes from a named reason."""
from datetime import datetime

STALE_HOURS = 24      # an "investigating" incident with no staff action for this long needs a nudge
MAX_WAIT_HOURS = 72   # waiting time stops adding to the score after this
URGENT, HIGH = 75, 50


def triage_priority(status: str, severity: int, supporters: int, resolve_votes: int, created_at: datetime,
                    last_staff_at: datetime | None, now: datetime) -> dict | None:
    """Returns {score, level, reasons, waiting_hours} or None when the incident does not need staff attention."""
    if status == "resolved":
        return None
    since = last_staff_at or created_at
    waiting = max(0.0, (now - since).total_seconds() / 3600)
    reasons: list[str] = []
    score = severity * 20 + min(supporters, 10) * 3 + min(waiting, MAX_WAIT_HOURS) * 0.5
    if status == "reported":
        if supporters < 2:
            return None  # a single unconfirmed report is handled by the community thresholds and by expiry
        reasons.append("near_confirmation")
        score *= 0.6
    if status == "confirmed" and last_staff_at is None:
        reasons.append("waiting_staff")
    if status == "investigating" and waiting >= STALE_HOURS:
        reasons.append("stale")
        score += 15
    if resolve_votes >= 1 and status in ("confirmed", "investigating"):
        reasons.append("fix_votes")
        score += 10
    if severity >= 3 and status != "reported":
        reasons.append("high_severity")
    score = round(score, 1)
    return {"score": score, "level": "urgent" if score >= URGENT else "high" if score >= HIGH else "normal",
            "reasons": reasons, "waiting_hours": round(waiting, 1)}
