"""Every reason/level the server can emit must have an Arabic and an English label in the UI (stdlib only: reads i18n.tsx as text)."""
import re
from pathlib import Path
from datetime import datetime, timedelta
from app.priority import triage_priority

SRC = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "i18n.tsx").read_text(encoding="utf-8")
EN, AR = SRC.split("} as const;")[0], SRC.split("} as const;")[1]
NOW = datetime(2026, 3, 2, 12, 0)


def all_reasons():
    seen = set()
    for status in ("reported", "confirmed", "investigating"):
        for sev in (1, 3):
            for votes in (0, 1):
                for staff in (None, 1, 30):
                    p = triage_priority(status, sev, 3, votes, NOW - timedelta(hours=40), None if staff is None else NOW - timedelta(hours=staff), NOW)
                    if p:
                        seen.update(p["reasons"])
    return seen


def test_every_reason_and_level_is_translated_in_both_languages():
    reasons = all_reasons()
    assert reasons == {"near_confirmation", "waiting_staff", "stale", "fix_votes", "high_severity"}
    for key in [f"why.{r}" for r in reasons] + [f"lvl.{x}" for x in ("urgent", "high", "normal")] + ["atTitle", "atNone", "atWait", "atScore"]:
        assert f'"{key}"' in EN or f"{key}:" in EN, f"missing English label {key}"
        assert f'"{key}"' in AR or f"{key}:" in AR, f"missing Arabic label {key}"


def test_placeholders_match_between_languages():
    for key in ("atTitle", "atWait", "atScore"):
        pat = re.compile(rf'{key}: "([^"]*)"')
        assert set(re.findall(r"\{(\w+)\}", pat.search(EN).group(1))) == set(re.findall(r"\{(\w+)\}", pat.search(AR).group(1)))
