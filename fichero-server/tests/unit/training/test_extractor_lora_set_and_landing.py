"""`kg.teach.extractor-lora-on-this-mac` (#6795): the pages a person checked for names teach a small language model as
a job on this Mac. A recording stand-in replaces `mlx_lm.lora`; the real job, lane and landing run."""
from __future__ import annotations

import json
import time

import pytest

from fichero_server.execution import jobs
from fichero_server.knowledge.names_scorer import score_names
from fichero_server.llm import local_models
from fichero_server.training import job as remote_job
from fichero_server.training import extractor_lora_local as trainer
from tests.unit.jobs.test_training_on_this_mac import mac  # noqa: F401  (fixture)
from tests.unit.knowledge.test_spacy_names_trainer import _twelve_pages

REQUEST = {"name": "mine", "base": "some-org/small-model", "seed": 7}


class RecordingTrainer:
    """Reads what the trainer is given and returns an adapter, as `mlx_lm.lora` does."""

    def __init__(self):
        self.train, self.valid, self.request = [], [], None

    def __call__(self, data, adapter, request, gentle):
        read = lambda f: [json.loads(x) for x in (data / f).read_text().splitlines()]  # noqa: E731
        self.train, self.valid, self.request = read("train.jsonl"), read("valid.jsonl"), request
        adapter.mkdir(parents=True)
        (adapter / "adapters.safetensors").write_bytes(b"adapter")
        (adapter / "0000100_adapters.safetensors").write_bytes(b"checkpoint")
        return {"trainer": "recording"}


def _wait(db, job_id):
    deadline = time.monotonic() + 240
    while jobs.read_job(db, job_id)["state"] not in ("done", "failed") and time.monotonic() < deadline:
        time.sleep(0.1)
    return jobs.read_job(db, job_id)


def test_a_set_with_too_few_pages_is_refused_in_words(db):
    _twelve_pages(db)
    with pytest.raises(ValueError, match=r"has \d+ pages to train on and a language model needs at least 30"):
        trainer.start(db, trainer.TrainExtractorHereRequest(**REQUEST), started_by="test")


def test_a_name_that_is_not_a_folder_name_is_refused(db):
    with pytest.raises(ValueError, match="cannot name an adapter"):
        trainer.start(db, trainer.TrainExtractorHereRequest(**{**REQUEST, "name": "../x"}), started_by="test")


def test_the_trainer_is_given_the_sets_chat_lines_and_the_adapter_lands_with_a_card(db, tmp_path, mac, monkeypatch):  # noqa: F811
    _twelve_pages(db)
    recording = RecordingTrainer()
    monkeypatch.setattr(trainer, "MIN_TRAIN_PAGES", 3)
    monkeypatch.setattr(trainer, "TRAINER", recording)
    monkeypatch.setattr(local_models, "MODELS_BASE", tmp_path / "models")
    row = _wait(db, trainer.start(db, trainer.TrainExtractorHereRequest(**REQUEST), started_by="test")["job_id"])
    assert row["state"] == "done", row["reason"]

    assert recording.request.base == "some-org/small-model" and recording.train and recording.valid
    for line in recording.train + recording.valid:
        page, answer = line["messages"]
        assert page["role"] == "user" and answer["role"] == "assistant"
        for name in json.loads(answer["content"]):
            assert name["text"] in page["content"] and name["kind"] in ("person", "location")

    landed = tmp_path / "models" / "extractor-lora" / "mine"
    assert (landed / "adapters.safetensors").read_bytes() == b"adapter"
    card = json.loads((landed / "card.json").read_text())
    assert card["base"] == "some-org/small-model" and card["seed"] == 7 and len(card["set_sha256"]) == 64
    assert card["set_pages"] == 12
    assert not (landed / "0000100_adapters.safetensors").exists()
    assert not remote_job._work_dir(row["id"]).exists()
    assert card["chat_lines"] == {"train": len(recording.train), "validation": len(recording.valid)}


def test_an_answer_naming_a_string_not_on_the_page_is_dropped_before_scoring():
    text = "Pedro Ruiz vive en Lima."
    answer = json.dumps([{"text": "Pedro Ruiz", "kind": "person"}, {"text": "Lima", "kind": "location"},
                         {"text": "Quito", "kind": "location"}])
    spans, gone = trainer.ground_answer(text, answer)
    assert spans == [(0, 10, "person"), (19, 23, "location")] and gone == ["Quito"]
    result = score_names({"p": [(0, 10, "person"), (19, 23, "location")]}, {"p": spans},
                         texts={"p": text}, not_on_page={"p": gone})
    assert result["overall"]["strict"]["precision"] == 1.0 and {r["error"]: r["count"] for r in result["errors"]["table"]}["not_on_page"] == 1


def test_an_answer_that_is_not_the_names_list_names_nothing():
    assert trainer.ground_answer("Lima", "no names here") == ([], ["no names here"])
    assert trainer.ground_answer("Lima", '[{"text": "Lima"}]') == ([], ['[{"text": "Lima"}]'])


@pytest.mark.parametrize("field,value", [("base", "--help/x"), ("base", "-x"), ("base", "no-slash"),
                                         ("language", "-x"), ("language", "english")])
def test_a_base_or_language_that_could_be_read_as_an_option_is_refused(field, value):
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        trainer.TrainExtractorHereRequest(**{**REQUEST, field: value})


def test_a_child_that_ignores_the_stop_signal_is_killed(tmp_path, monkeypatch):
    import subprocess

    from fichero_server.llm import mlx_runtime

    calls = []

    class Child:
        returncode = None

        def poll(self):
            return None

        def terminate(self):
            calls.append("terminate")

        def kill(self):
            calls.append("kill")

        def wait(self, timeout=None):
            calls.append("wait")
            if timeout is not None:
                raise subprocess.TimeoutExpired("mlx_lm", timeout)

    class Runtime:
        def require_python_path(self):
            return "python"

    class Stop(Exception):
        pass

    class Gentle:
        def on_batch(self):
            raise Stop

    monkeypatch.setattr(mlx_runtime, "get_mlx_runtime", lambda: Runtime())
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: Child())
    (tmp_path / "adapter").mkdir()
    with pytest.raises(Stop):
        trainer.train(tmp_path / "set", tmp_path / "adapter", trainer.TrainExtractorHereRequest(**REQUEST), Gentle())
    assert calls == ["terminate", "wait", "kill", "wait"]
