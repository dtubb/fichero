"""Per checked event, how much of it a method grouped and how pure the group is (`record.measure.events-grouped`).
Pure: takes the checked events (event id -> the ids of the statements a person said are about it) and a method's groups
(sets of statement ids).

For each checked event the method's group is the one sharing most of its statements with the event (ties: the group
with the smaller size, then the first). `grouped_share` is |group ∩ event| / |event|; `group_share` is
|group ∩ event| / |group|. An event no group touches scores 0.0 on `grouped_share` and None on `group_share`.
"""
from __future__ import annotations


def score_events(checked: dict[str, set[str]], groups: list[set[str]], method: str, version: str) -> dict:
    rows = {}
    for event_id, members in checked.items():
        best = max(groups, key=lambda g: (len(g & members), -len(g)), default=set())
        both = len(best & members)
        rows[event_id] = {
            "statements": len(members),
            "grouped_share": both / len(members) if members else None,
            "group_share": both / len(best) if both else None,
        }
    return {"method": method, "version": version, "events": rows}
