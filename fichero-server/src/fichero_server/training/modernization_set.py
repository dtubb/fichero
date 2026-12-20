"""The modernization set (`correct.truth.one-reader-per-step`, `measure.heldout.unit-is-declared`, #8125): pairs of
a page's source reading and the modernised reading a person marked ground truth, for one target.

A target is a reading level (`modernised`, `regularised`, ...) or a translation (`translation:<code>`). A pair is
`{"id", "page", "target", "source", "reading_id", "source_id", "split", "text"}` where `source` is the text the
modernised reading was derived from and `text` is the checked reading. The unit is the page: a page is drawn whole
(`held_out.drawn`), so no page is on both sides. Left out, and counted on the manifest: readings no person
marked (`unchecked`), readings of another target (`wrong_target`), readings with no source reading to pair with
(`no_source`), readings whose source has since been withdrawn or corrected (`stale`), and withdrawn readings
(`retracted`). The same rows give the same bytes.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from fichero_server.models import ContentRepresentation
from fichero_server.models.readings import BASE_READING_LEVEL, counting_level
from fichero_server.recipes.answers import TRANSLATION_PREFIX

SPLITS = ("train", "held_out")
LEFT_OUT = ("unchecked", "wrong_target", "no_source", "stale", "retracted")


def target_of(row: ContentRepresentation) -> str:
    """The target a reading answers: `translation:<language>` for a translation, else its counting level."""
    if row.kind == "translation":
        return TRANSLATION_PREFIX + (row.language or "").strip().lower()
    return counting_level(row.level)


def build_modernization_set(db: Any, target: str) -> tuple[list[dict], dict]:
    from fichero_server.training.held_out import drawn

    if target == BASE_READING_LEVEL:
        raise ValueError("the as-written reading is the source of a modernization, not a target")
    held = drawn(db)  # read once, not once per pair
    rows = list(db.query(ContentRepresentation))  # ponytail: the whole table; a query by target when libraries outgrow memory
    by_id = {r.id: r for r in rows}
    corrected = {r.corrects_representation_id for r in rows
                 if r.corrects_representation_id and r.retracted_at is None}
    left = dict.fromkeys(LEFT_OUT, 0)
    pairs: list[dict] = []
    for row in sorted(rows, key=lambda r: r.id):
        if row.ground_truth_at is None:
            if target_of(row) == target and row.derived_from_representation_id:
                left["unchecked"] += 1
            continue
        if target_of(row) != target:
            left["wrong_target"] += 1
        elif row.retracted_at is not None:
            left["retracted"] += 1
        elif not row.derived_from_representation_id or row.derived_from_representation_id not in by_id:
            left["no_source"] += 1
        else:
            source = by_id[row.derived_from_representation_id]
            if source.retracted_at is not None or source.id in corrected:
                left["stale"] += 1
            else:
                pairs.append({"id": row.id, "page": row.document_id, "target": target, "source": source.content,
                              "source_id": source.id, "reading_id": row.id, "text": row.content,
                              "split": "held_out" if held.get(row.document_id) is True else "train"})
    manifest = {"version": 1, "target": target, "pairs": len(pairs),
                "per_split": {s: sum(p["split"] == s for p in pairs) for s in SPLITS}, "left_out": left}
    return pairs, manifest


def write_modernization_set(db: Any, target: str, directory: Path) -> dict:
    """Write `modernization.jsonl` and `manifest.json` into `directory`; returns the manifest, with the file's hash."""
    pairs, manifest = build_modernization_set(db, target)
    body = "".join(json.dumps(p, ensure_ascii=False, sort_keys=True) + "\n" for p in pairs).encode("utf-8")
    manifest = {**manifest, "set_sha256": hashlib.sha256(body).hexdigest()}
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "modernization.jsonl").write_bytes(body)
    (directory / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=1) + "\n",
                                             encoding="utf-8")
    return manifest
