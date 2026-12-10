from __future__ import annotations

from fichero_server.knowledge.events_scorer import score_events


def test_exact_groups_score_one():
    r = score_events({"e1": {"s1", "s2"}, "e2": {"s3"}}, [{"s1", "s2"}, {"s3"}], "m", "1")
    assert r["events"]["e1"] == {"statements": 2, "grouped_share": 1.0, "group_share": 1.0}
    assert r["events"]["e2"]["group_share"] == 1.0
    assert (r["method"], r["version"]) == ("m", "1")


def test_one_giant_group_full_grouped_low_group_share():
    r = score_events({"e1": {"s1", "s2"}}, [{"s1", "s2", "s3", "s4"}], "m", "1")
    assert (r["events"]["e1"]["grouped_share"], r["events"]["e1"]["group_share"]) == (1.0, 0.5)


def test_split_event_takes_largest_group_and_untouched_event_scores_zero():
    r = score_events({"e1": {"s1", "s2", "s3"}, "e2": {"s9"}}, [{"s1", "s2"}, {"s3"}], "m", "1")
    assert (r["events"]["e1"]["grouped_share"], r["events"]["e1"]["group_share"]) == (2 / 3, 1.0)
    assert (r["events"]["e2"]["grouped_share"], r["events"]["e2"]["group_share"]) == (0.0, None)
