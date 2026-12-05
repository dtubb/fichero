"""Numbers absent from a numbered series, as inferences (`record.gap.implied-records-are-inferences`). Pure: takes
`(claim_id, series, number)` triples, one per claim that gives a number in a series.

For each series, every integer between its lowest and highest number that no claim gives is one inference, listed
once, naming the ids of all the claims that give a number in that series and the rule. It is not a statement.
Other rules (an act cited and not held, a role with no second trace) are not built.
"""
from __future__ import annotations

RULE_SERIES_NUMBER_ABSENT = "series-number-absent"


def implied_series_gaps(numbered: list[tuple[str, str, int]]) -> list[dict]:
    by_series: dict[str, list[tuple[str, int]]] = {}
    for claim_id, series, number in numbered:
        by_series.setdefault(series, []).append((claim_id, number))
    out = []
    for series in sorted(by_series):
        rows = by_series[series]
        have = {n for _, n in rows}
        rests_on = sorted({c for c, _ in rows})
        for missing in range(min(have), max(have) + 1):
            if missing not in have:
                out.append({"kind": "inference", "rule": RULE_SERIES_NUMBER_ABSENT, "series": series,
                            "missing": missing, "rests_on": rests_on})
    return out
