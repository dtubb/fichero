"""#5398: a recipe step's read sent through the REAL `HfJobsTarget` and the real `huggingface_hub` client to the local Jobs
stand-in. The stand-in runs Fichero's own shard runner (with a fake reader) when a job starts, writing into the bucket
folder; the engine fetches each shard from there, lands the readings as passes, and shows the run under its step."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from fichero_server.execution import jobs
from fichero_server.models import DocType, Document, FileType, SegmentPass
from fichero_server.remote_read import job as read_job
from fichero_server.remote_read import runner
from fichero_server.remote_read.job import ReadAtScaleRequest
from fichero_server.training import hf_jobs
from tests.unit.remote_read.test_read_at_scale_job import fake_iiif, fake_reader
from tests.unit.training.test_hf_jobs_server_stand_in import ACCOUNT, StandIn, StandInApi

pytestmark = pytest.mark.usefixtures("project_says_yes")


@pytest.fixture
def hub(tmp_path, monkeypatch):
    from huggingface_hub import constants

    monkeypatch.setattr(constants, "HF_HUB_OFFLINE", False)
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    standin = StandIn()
    buckets = tmp_path / "buckets"
    root = buckets / ACCOUNT / hf_jobs.BUCKET_NAME

    def hardware(job_id, body):  # the job's own command line says which shard to read and where
        args = body["command"] + list(body.get("arguments") or [])
        value = lambda flag: args[args.index(flag) + 1].replace(hf_jobs.MOUNT, str(root))  # noqa: E731
        try:
            runner.run_shard(Path(value("--package")), int(value("--shard")), Path(value("--out")),
                             reader=fake_reader, get=fake_iiif)
            standin.finish(job_id, "COMPLETED")
        except Exception as exc:  # noqa: BLE001 -- the job fails, as it would there
            standin.finish(job_id, "ERROR", message=str(exc))

    standin.on_start = hardware
    yield standin, hf_jobs.HfJobsTarget(token="hf_test", api=StandInApi(standin.endpoint, buckets))
    standin.close()


def test_a_step_read_on_huggingface_runs_through_the_real_client_and_lands_under_its_step(db, tmp_path, monkeypatch, hub):
    standin, target = hub
    monkeypatch.setattr(read_job, "_work_dir", lambda job_id: tmp_path / "work" / job_id)
    monkeypatch.setattr(jobs._scheduler, "wake", lambda key: None)
    monkeypatch.setattr(read_job, "resolve_step", lambda request, bucket: {
        "reader": "vlm", "card": request.card, "model": "/work/models/student", "prompt": "Read the line.",
        "lines_per_call": 1, "language": "es"})
    folder = Document(name="Folder", doc_type=DocType.folder)
    db.save(folder)
    photos = Path(db.path).parent / "files"  # inside the library, which is always an allowed source root
    photos.mkdir(parents=True, exist_ok=True)
    ids = []
    for i in range(3):
        path = photos / f"p{i}.jpg"
        Image.new("RGB", (300, 400), (200 + i, 200, 190)).save(path)
        doc = Document(name=path.name, doc_type=DocType.file, file_type=FileType.image, path=str(path),
                       parent_id=folder.id, sequence=i)
        db.save(doc)
        ids.append(doc.id)
    step = jobs.enqueue_remote(db, "recipe", "step-1", target="this-mac", detail="{}", reason="r", started_by="owner")
    request = ReadAtScaleRequest(scope_ids=[folder.id], reader="vlm", card="fichero-trained/sergio", shard_size=2,
                                 pages_may_leave=True, parent_job_id=step)
    started = read_job.start(db, request, started_by="owner", target_factory=lambda: target)
    job_id = started["job_id"]
    subject = db.execute_fetchone("SELECT subject FROM jobs WHERE id = ?", [job_id])[0]
    read_job.run(db, subject, target=target, sleep=lambda s: None)

    assert len(standin.started) == 2 and all(b["labels"]["fichero-job"] == job_id for b in standin.started)
    assert db.execute_fetchone("SELECT parent_id FROM jobs WHERE id = ?", [job_id])[0] == step
    assert all(len(list(db.query(SegmentPass, document_id=doc_id))) == 1 for doc_id in ids)
    status = read_job.status(db, job_id)
    row = read_job.remote_row(status)
    assert status["far_state"] == "done" and row["shards"] == "2 of 2 shards" and row["pages_landed"] == 3
    assert json.loads(jobs.read_job(db, job_id)["detail"])["shards"]["0"]["state"] == "landed"


def test_a_dry_run_of_a_read_says_what_would_be_sent_and_sends_and_queues_nothing(db, tmp_path, monkeypatch, hub):
    standin, target = hub
    monkeypatch.setattr(read_job, "resolve_step", lambda request, bucket: {
        "reader": "vlm", "card": request.card, "model": "/work/models/student", "prompt": "Read the line.",
        "lines_per_call": 1, "language": "es"})
    photos = Path(db.path).parent / "files"
    photos.mkdir(parents=True, exist_ok=True)
    folder = Document(name="Folder", doc_type=DocType.folder)
    db.save(folder)
    for i in range(3):
        Image.new("RGB", (300, 400)).save(photos / f"p{i}.jpg")
        db.save(Document(name=f"p{i}.jpg", doc_type=DocType.file, file_type=FileType.image, path=str(photos / f"p{i}.jpg"),
                         parent_id=folder.id, sequence=i))
    request = ReadAtScaleRequest(scope_ids=[folder.id], reader="vlm", card="fichero-trained/sergio", shard_size=2,
                                 pages_may_leave=True, flavor="t4-small", timeout="2h", max_in_flight=1)
    plan = read_job.dry_run(db, request, target_factory=lambda: target)
    assert plan["image"].startswith("ghcr.io/") and plan["script"] == "runner.py" and plan["sent"] is False
    assert plan["inputs"]["pages"] == 3 and plan["inputs"]["shards"] == 2 and plan["inputs"]["package_bytes"] > 0
    assert plan["flavor"] == "t4-small" and plan["price_per_hour_usd"] and plan["longest_hours"] == 4
    assert standin.started == [] and not (tmp_path / "buckets").exists()
    assert db.execute_fetchone("SELECT count(*) FROM jobs")[0] == 0
    with pytest.raises(read_job.PagesMayNotLeave):
        read_job.dry_run(db, request.model_copy(update={"pages_may_leave": False}), target_factory=lambda: target)


@pytest.mark.parametrize("bad", ["", "h", "2x", "abc", "-"])
def test_a_time_limit_that_is_not_a_number_is_refused_before_anything_is_built(bad):
    with pytest.raises(ValueError):
        ReadAtScaleRequest(scope_ids=["a"], card="c", timeout=bad)


def test_the_time_limit_parser_refuses_an_empty_text_in_words_not_an_index_error():
    with pytest.raises(ValueError, match="time limit is empty"):
        read_job._timeout_seconds("")
