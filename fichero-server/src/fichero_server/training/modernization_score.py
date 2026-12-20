"""The modernization measure (`measure.error.per-step-hand-project`, `training.eval.policies-named`, #8125): the
character error rate of each candidate's modernised text against the checked reading of the modernization set
(`training.modernization_set`), for one target.

Every candidate is scored on the SAME pairs: those of the chosen split that every candidate answered and whose
reference is not empty under the policy. The rate is pooled (total edit distance over total reference characters) and
carries the policy's name. Pairs left out are counted by reason. CER measures closeness to the checked text; it does
not say the text is a correct modernisation or translation.
"""
from __future__ import annotations

from typing import Any

from fichero_server.workflows.transcription_accuracy import RunComparisonError, character_error_rate


def score_candidates(pairs: list[dict], candidates: dict[str, dict[str, str]], *, split: str = "held_out",
                     policy: Any = None) -> dict:
    """`{"policy", "split", "pairs", "left_out", "candidates": {name: {"cer", "distance", "reference_chars"}}}`.

    `candidates` maps a name to `{pair id: its modernised text}`. Raises ValueError when no pair can be scored,
    never a figure over nothing."""
    if not candidates:
        raise ValueError("no candidate to score")
    left = {"other_split": 0, "unanswered": 0, "empty_reference": 0}
    totals = {name: [0, 0] for name in candidates}
    scored = 0
    policy_name = None
    for pair in sorted(pairs, key=lambda p: p["id"]):
        if pair["split"] != split:
            left["other_split"] += 1
        elif any(pair["id"] not in answers for answers in candidates.values()):
            left["unanswered"] += 1
        else:
            try:
                results = {name: character_error_rate(pair["text"], answers[pair["id"]], policy=policy)
                           for name, answers in candidates.items()}
            except RunComparisonError:
                left["empty_reference"] += 1
                continue
            scored += 1
            for name, score in results.items():
                totals[name][0] += score.distance
                totals[name][1] += score.reference_chars
                policy_name = score.policy
    if not scored:
        raise ValueError(f"no {split} pair every candidate answered with a reference to score: {left}")
    return {"policy": policy_name, "split": split, "pairs": scored, "left_out": left,
            "candidates": {name: {"cer": d / n, "distance": d, "reference_chars": n}
                           for name, (d, n) in totals.items()}}
