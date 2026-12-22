"""The modernization text student (`training.distil.checked-against-both`, #8125): a package a text trainer runs on,
and the interface it runs behind.

`build_student_package` writes `train.jsonl` (the training pairs: `id`, `source`, `text`) and `held_out_sources.jsonl`
(the held-out pages' `id` and `source` only) into a directory. A trainer sees that directory and nothing else, so the
checked reading of a held-out page never reaches it. `train_student` calls the trainer
`trainer(data, out, say) -> {"model": <file in out>, "answers": {pair id: modernised text}}`, scores the answers on the
held-out pairs with `modernization_score` against the checked reading, and returns a candidate manifest. The same pairs
and the same trainer give the same manifest. The real MLX trainer is a separate job: only this interface exists here.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Callable

from fichero_server.training.line_key import image_digest

StudentTrainer = Callable[[Path, Path, Callable[[str], None]], dict[str, Any]]


def _jsonl(rows: list[dict]) -> bytes:
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode("utf-8")


def build_student_package(pairs: list[dict], directory: Path) -> dict:
    """Write the trainer's files; returns `{"train_sha256", "train_pairs", "held_out_pairs"}`."""
    train = [{"id": p["id"], "source": p["source"], "text": p["text"]} for p in pairs if p["split"] == "train"]
    held = [{"id": p["id"], "source": p["source"]} for p in pairs if p["split"] == "held_out"]
    if not train:
        raise ValueError("no training pair to train a student on")
    if not held:
        raise ValueError("no held-out pair to score a student on")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    body = _jsonl(sorted(train, key=lambda r: r["id"]))
    (directory / "train.jsonl").write_bytes(body)
    (directory / "held_out_sources.jsonl").write_bytes(_jsonl(sorted(held, key=lambda r: r["id"])))
    return {"train_sha256": hashlib.sha256(body).hexdigest(), "train_pairs": len(train), "held_out_pairs": len(held)}


def train_student(pairs: list[dict], target: str, directory: Path, trainer: StudentTrainer, *,
                  name: str = "student") -> dict:
    """Run `trainer` on the package and score it; returns the candidate manifest (also `candidate.json` in `directory`)."""
    from fichero_server.training.modernization_score import score_candidates

    directory = Path(directory)
    data, out = directory / "data", directory / "out"
    package = build_student_package(pairs, data)
    out.mkdir(parents=True, exist_ok=True)
    log: list[str] = []
    made = trainer(data, out, log.append)
    model = out / made["model"]
    if not model.is_file():
        raise ValueError(f"the trainer named a model file it did not write: {made['model']}")
    score = score_candidates(pairs, {name: dict(made["answers"])}, split="held_out")
    manifest = {"version": 1, "target": target, "name": name, **package, "model": made["model"],
                "model_sha256": image_digest(model),
                "policy": score["policy"], "scored_pairs": score["pairs"], "left_out": score["left_out"],
                "cer_against_checked": score["candidates"][name]["cer"], "log": log}
    (directory / "candidate.json").write_text(json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=1) + "\n",
                                              encoding="utf-8")
    return manifest
