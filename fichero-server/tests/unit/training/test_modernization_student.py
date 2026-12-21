"""`training.distil.checked-against-both` (#8125): the student trainer sees training pairs only, and a run returns a
reproducible candidate manifest scored against the checked reading."""
from __future__ import annotations

import json

import pytest

from fichero_server.training.modernization_student import build_student_package, train_student


def _pairs():
    return [
        {"id": "a", "source": "dha cosa", "text": "dicha cosa", "split": "train"},
        {"id": "b", "source": "vn dia", "text": "un día", "split": "train"},
        {"id": "c", "source": "ql cosa", "text": "SECRET-CHECKED-READING", "split": "held_out"},
    ]


def _stub(seen):
    def trainer(data, out, say):
        seen["files"] = sorted(p.name for p in data.iterdir())
        seen["text"] = "".join(p.read_text(encoding="utf-8") for p in data.iterdir())
        say("trained")
        (out / "model.bin").write_bytes(b"stub")
        held = [json.loads(line) for line in (data / "held_out_sources.jsonl").read_text(encoding="utf-8").splitlines()]
        return {"model": "model.bin", "answers": {h["id"]: "SECRET-CHECKED-READING" for h in held}}
    return trainer


def test_trainer_consumes_training_pairs_only(tmp_path):
    seen = {}
    train_student(_pairs(), "modernised", tmp_path, _stub(seen))
    assert seen["files"] == ["held_out_sources.jsonl", "train.jsonl"]
    assert "SECRET-CHECKED-READING" not in seen["text"]
    assert "dicha cosa" in seen["text"]


def test_candidate_manifest_is_reproducible_and_scored(tmp_path):
    one = train_student(_pairs(), "modernised", tmp_path / "1", _stub({}))
    two = train_student(_pairs(), "modernised", tmp_path / "2", _stub({}))
    assert one == two
    assert one["cer_against_checked"] == 0.0 and one["scored_pairs"] == 1
    assert one["train_pairs"] == 2 and one["target"] == "modernised"
    assert json.loads((tmp_path / "1" / "candidate.json").read_text(encoding="utf-8")) == one


def test_refuses_a_set_with_no_training_or_held_out_pair(tmp_path):
    with pytest.raises(ValueError, match="training"):
        build_student_package([p for p in _pairs() if p["split"] != "train"], tmp_path / "a")
    with pytest.raises(ValueError, match="held-out"):
        build_student_package([p for p in _pairs() if p["split"] != "held_out"], tmp_path / "b")


def test_a_trainer_that_writes_no_model_fails(tmp_path):
    def bad(data, out, say):
        return {"model": "missing.bin", "answers": {}}
    with pytest.raises(ValueError, match="did not write"):
        train_student(_pairs(), "modernised", tmp_path, bad)
