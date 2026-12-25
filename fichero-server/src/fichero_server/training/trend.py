"""A step's trend (`training-window.trend.from-kept-evaluations`, #7713): the evaluations kept on the cards of the models the
step has read with, in time order, each with its model, date, the pages it was measured on and its range, and the places
where the step's model was switched. Evaluations on one held-out set make one line; an evaluation on a different set starts
a new line and says so, so two figures that were not measured on the same pages are never drawn as one trend.

The error is the project's counting policy's CER, the evaluation's own (`evaluation.judged`); the range is the noise band
measured from that evaluation's pages, or None where there were too few to measure one. ponytail: Kraken readers, as
`evaluation.adopt_trained`; a vision model's card is read the same way once a step trains one.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from fichero_server.training import switches


class NoSuchStep(LookupError):
    """The project's recipe has no step with this id."""


def held_out_set(pages: list[str]) -> str:
    """The identity of a held-out set: the same pages are the same set, in any order."""
    return hashlib.sha1("\n".join(sorted(pages)).encode(), usedforsecurity=False).hexdigest()[:12]


def _models(step: dict[str, Any], history: list[dict[str, Any]]) -> list[str]:
    from fichero_server.recipes.cards import kraken_reader_for

    pins = [step.get("model"), *[p for e in history for p in (e["from"], e["to"])]]
    return list(dict.fromkeys(m for m in (kraken_reader_for(p) for p in pins if isinstance(p, dict) and p) if m))


def _point(model: str, entry: dict[str, Any], policy: str) -> dict[str, Any] | None:
    from fichero_server.training.evaluation import noise_band

    cer = ((entry.get("scores") or {}).get(policy) or {}).get("cer")
    if not entry.get("measured") or cer is None:
        return None
    pages = [p for p in entry.get("pages") or [] if isinstance(p, str)]
    band = noise_band(entry.get("per_page") or [])
    return {"model": model, "at": entry.get("measured_at"), "job_id": entry.get("job_id"), "error_per_step": cer,
            "range": None if band is None else [round(cer - band, 6), round(cer + band, 6)],
            "pages": len(pages), "lines": entry.get("lines"), "held_out_set": held_out_set(pages), "policy": policy}


def step_trend(library: Path, step_id: str) -> dict[str, Any]:
    from fichero_server.recipes.project import read_project_setup
    from fichero_server.training.evaluation import model_evaluations
    from fichero_server.workflows.transcription_accuracy import DEFAULT_POLICY_NAME

    step = next((s for s in (read_project_setup(library).get("recipe") or {}).get("steps") or [] if s.get("id") == step_id),
                None)
    if step is None:
        raise NoSuchStep(f"the project's recipe has no step {step_id}")
    history = list(reversed(switches.switch_history(library, step_id)))  # oldest first
    points = sorted((p for m in _models(step, history) for e in model_evaluations(m, "kraken")
                     if (p := _point(m, e, DEFAULT_POLICY_NAME)) is not None), key=lambda p: p["at"] or "")
    lines: list[dict[str, Any]] = []
    for point in points:
        line = next((ln for ln in lines if ln["held_out_set"] == point["held_out_set"]), None)
        if line is None:
            before = lines[-1] if lines else None
            line = {"held_out_set": point["held_out_set"], "pages": point["pages"], "points": [],
                    "new_because": None if before is None else
                    f"measured on a different held-out set ({point['pages']} pages, not the {before['pages']} of the line before)"}
            lines.append(line)
        line["points"].append(point)
    return {"step": step_id, "policy": DEFAULT_POLICY_NAME, "lines": lines, "points": len(points),
            "switches": [{k: e[k] for k in ("at", "kind", "by", "from", "to", "from_cer", "to_cer", "because")}
                         for e in history]}
