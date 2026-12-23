"""The field's baselines on the same pages (#7357, `hands.claim.baselines-run-on-the-same-pages`).

`run_hand` asks every baseline for the same held-out page list of one hand, through a caller-given `run(baseline,
pages)` that returns the readings. A cloud baseline is refused by `ceiling.refuse_unless_open` before `run` is called,
so a private, non-commercial or leave-the-Mac-not-allowed hand gets the row "not run: the pages do not leave this Mac"
and no request is made. A cloud baseline is asked twice, with no example and with the hand's adaptation lines. Each
row says its model id, its prompt's hash, whether the page could have been seen (the hand's track) and the page list.
"""

from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("blind_hands_ceiling", Path(__file__).with_name("ceiling.py"))
ceiling = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ceiling)

KINDS = ("specialist", "open_vlm", "cloud")
NOT_RUN = "not run: the pages do not leave this Mac"


def variants(baseline: dict) -> list[dict]:
    """A cloud baseline is asked once with no example and once with the adaptation lines; the others once."""
    if baseline["kind"] not in KINDS:
        raise ValueError(f"unknown baseline kind {baseline['kind']!r}")
    if baseline["kind"] == "cloud":
        return [dict(baseline, examples=False), dict(baseline, examples=True)]
    return [dict(baseline, examples=False)]


def run_hand(hand: dict, baselines: list[dict], run) -> list[dict]:
    """One row per baseline variant, all on `hand["held_out"]` in the manifest's order."""
    pages = list(hand["held_out"])
    rows = []
    for base in baselines:
        for v in variants(base):
            row = {"hand": hand["id"], "model": v["model"], "kind": v["kind"], "examples": v["examples"],
                   "prompt_sha256": hashlib.sha256(v["prompt"].encode()).hexdigest(), "could_have_seen": hand["track"],
                   "pages": pages}
            if v["kind"] == "cloud":
                try:
                    ceiling.refuse_unless_open(hand)
                except ceiling.CeilingRefused:
                    rows.append(dict(row, status=NOT_RUN, readings=None))
                    continue
            rows.append(dict(row, status="run", readings=run(v, pages)))
    return rows
