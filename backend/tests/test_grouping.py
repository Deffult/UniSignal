from datetime import datetime, timedelta
from app.grouping import GROUP_THRESHOLD, WEIGHTS, Profile, best_match, jaccard, score_candidate, time_score, tokens

NOW = datetime(2026, 3, 2, 12, 0)


def prof(i=1, texts=("Wi-Fi down on second floor",), loc=None, mins=10):
    return Profile(i, list(texts), loc, NOW - timedelta(minutes=mins))


def test_weights_sum_to_one():
    assert round(sum(WEIGHTS.values()), 6) == 1.0


def test_tokens_normalise_wifi_and_drop_stopwords():
    assert tokens("Wi-Fi is down") == tokens("wifi down") == {"wifi", "down"}
    assert tokens("Printers are jammed") == {"printer", "jammed"}


def test_jaccard_and_time_score():
    assert jaccard({"a", "b"}, {"b", "c"}) == 1 / 3 and jaccard(set(), {"a"}) == 0.0
    assert time_score(10) == 1.0 and time_score(400) == 0.0 and 0 < time_score(200) < 1


def test_similar_report_is_grouped_with_explanation():
    r = best_match("No wifi on the 2nd floor", None, NOW, [prof()])
    assert r["decision"] == "grouped" and r["incident_id"] == 1
    assert "threshold" in r["best"]["explanation"] and set(r["best"]["parts"]) == {"time", "text", "location"}


def test_conflicting_locations_prevent_grouping():
    r = best_match("Printer jam error", "Room 104", NOW, [prof(texts=("Printer jam",), loc="Room 301")])
    assert r["decision"] == "new_incident" and r["best"]["vetoed"] and "VETO" in r["best"]["explanation"] and "vetoed" in r["reason"]


def test_stale_incident_is_not_grouped():
    assert best_match("wifi down second floor", None, NOW, [prof(mins=400)])["decision"] == "new_incident"


def test_no_candidates():
    r = best_match("anything long enough", None, NOW, [])
    assert r["decision"] == "new_incident" and r["score"] is None


def test_best_candidate_wins_and_ties_break_by_id():
    r = best_match("wifi down second floor", None, NOW, [prof(2), prof(1)])
    assert r["incident_id"] == 1


def test_score_is_deterministic():
    a = score_candidate("wifi down", "lab 2", NOW, prof(loc="Lab 2"))
    assert a == score_candidate("wifi down", "lab 2", NOW, prof(loc="Lab 2")) and a["parts"]["location"] == 1.0
