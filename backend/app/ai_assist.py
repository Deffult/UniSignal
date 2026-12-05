"""Optional helper. Deterministic template text only — NO AI model and NO network call is used.
Every output is explicitly labelled as generated."""
LABEL = "Generated summary (deterministic template — no AI model used)"


def summarize(label: str, building: str, status: str, supporters: int, report_count: int, location: str | None) -> dict:
    loc = f" near {location}" if location else ""
    txt = f"{label} reported at {building}{loc}: {report_count} report(s) from {supporters} distinct anonymous student(s). Current status: {status}."
    return {"text": txt, "generated": True, "label": LABEL}


def draft_status_update(label: str, building: str, status: str) -> dict:
    msg = {"reported": "We have received student reports and are waiting for more confirmations.",
           "confirmed": "Multiple students have confirmed this issue. Facilities has been notified.",
           "investigating": "Facilities is investigating. We will update this notice when there is progress.",
           "resolved": "This issue has been marked resolved. Please report again if it returns."}[status]
    return {"text": f"{label} — {building}: {msg}", "generated": True, "label": "Generated draft (deterministic template — review before publishing)"}
