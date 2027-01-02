"""The evaluation job (#5441, `distill.eval.*`), tested to the spec through the public routes.

A trained reader is only worth keeping if it beats what can be downloaded. The job reads the held-out
pages (checked, never trained on) with the trained reader and the out-of-the-box readers on this Mac,
scores each with Fichero's one CER under every normalisation policy, and writes the scores on each
model's card.

Everything goes through `GET /api/training/set`, `POST /api/evaluation/runs`, the job as the scheduler
runs it (`jobs.KINDS["evaluate-models"].run`), `GET /api/evaluation/runs/{id}` and
`GET /api/evaluation/scores`. Kraken is faked at its seam (`kraken_runtime.read_given_lines`): no torch,
no model, no training, nothing downloaded.
"""
from __future__ import annotations

import json

import pytest

from fichero_server.execution import jobs
from fichero_server.llm import kraken_runtime
from fichero_server.models import DocType, Document
from fichero_server.models.knowledge import ProvenanceKind
from fichero_server.models.segments import SegmentPass
from fichero_server.training import evaluation
from fichero_server.training.landing import land_trained_reader
from fichero_server.workflows import transcription_accuracy
from tests.unit.training.test_kraken_training_set import BOOT, PAGE, TEACHER, _page

CHECKED = "anthropic/fable-checked"
BASE = "kraken-mccatmus"


@pytest.fixture(autouse=True)
def homes(tmp_path, monkeypatch):
    """Kraken's readers and the MLX store in the test's own folders, never this Mac's."""
    from fichero_server.llm import mlx_model_store

    monkeypatch.setenv("FICHERO_KRAKEN_DATA_DIR", str(tmp_path / "kraken-data"))
    store = mlx_model_store.MLXModelStore(tmp_path / "mlx")
    monkeypatch.setattr(mlx_model_store, "get_mlx_model_store", lambda: store)
    monkeypatch.setattr(jobs._scheduler, "wake", lambda key: None)  # the test runs the job itself


class Readers:
    """Kraken's reader, faked at the seam. The trained reader reads every line as checked; the base
    reader drops each line's last character. Records which photograph each reader was given."""

    def __init__(self, trained_path: str):
        self.trained_path = trained_path
        self.read: dict[str, list[str]] = {}

    def __call__(self, image_path, model_path, lines, **kw):
        self.read.setdefault(str(model_path), []).append(str(image_path))
        if model_path == self.trained_path:
            return [ln["text"] for ln in lines]
        return [ln["text"][:-1] for ln in lines]


def _checked(db, tmp_path, doc: Document, *, by_a_person: bool, fold: bool = False) -> SegmentPass:
    """A second pass on the page, checked: Fable's (a model) or a person's. (The same lines in a file of its
    own: one file is imported onto a page once.)"""
    from fichero_server.actions.registry import registry

    checked_file = tmp_path / "checked.page.xml"
    body = PAGE.read_bytes()
    if fold:  # a convention that writes no capitals and no punctuation
        import re

        body = re.sub(rb"<Unicode>([^<]*)", lambda m: b"<Unicode>" + re.sub(rb"[^a-z \n]", b"", m[1].lower()), body)
    checked_file.write_bytes(body + b"\n<!-- checked -->\n")
    before = {p.id for p in db.query(SegmentPass, document_id=doc.id)}
    # A model's page is imported as a machine's reading: since #8394 an import takes the file's word for it otherwise.
    params = {"document_id": doc.id, "path": str(checked_file), **({} if by_a_person else {"ground_truth": False})}
    registry.invoke(db, "format.import", params, BOOT)
    (made,) = [p for p in db.query(SegmentPass, document_id=doc.id) if p.id not in before]
    made.model = CHECKED
    if by_a_person:
        made.provenance_kind = ProvenanceKind.human
    db.save(made)
    return made


@pytest.fixture
def project(db, tmp_path):
    folder = Document(name="SM_NPQ_C01", doc_type=DocType.folder)
    db.save(folder)
    taught = _page(db, tmp_path, "SM_NPQ_C01_001", folder)
    held = [_page(db, tmp_path, f"SM_NPQ_C01_00{i}", folder) for i in (2, 3)]
    _checked(db, tmp_path, held[0], by_a_person=True)
    _checked(db, tmp_path, held[1], by_a_person=False)
    return {"folder": folder, "taught": taught, "held": held}


def _base_installed(tmp_path) -> str:
    weights = tmp_path / "mccatmus.mlmodel"
    weights.write_bytes(b"stock weights")
    marker = kraken_runtime._marker_path(BASE)
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps({"model_path": str(weights)}), encoding="utf-8")
    return str(weights)


def _trained(client, tmp_path, project, *, held_out: list[str], job: str = "0f4e2a6c-1111-2222-3333-444455556666") -> str:
    """A reader landed from training: its card's held-out pages are the set's, as the training job writes them."""
    preview = client.get("/api/training/set", params={"teacher": TEACHER, "scope_ids": [project["folder"].id],
                                                      "held_out_ids": held_out})
    assert preview.status_code == 200, preview.text
    ts = preview.json()
    out = tmp_path / f"out-{job[:4]}"
    out.mkdir()
    (out / "reader_best.mlmodel").write_bytes(b"trained weights")
    return land_trained_reader(out, job_id=job, model_name="reader", card={
        "teacher": TEACHER, "base": BASE, "training_set": ts, "held_out": ts["held_out"]})


def _run(client, db, **body):
    r = client.post("/api/evaluation/runs", json={"checked": CHECKED, **body})
    assert r.status_code == 200, r.text
    job_id = r.json()["job_id"]
    kind, subject = db.execute_fetchone("SELECT kind, subject FROM jobs WHERE id = ?", [job_id])
    assert kind == "evaluate-models"
    evaluation.register_job_kinds()
    jobs.KINDS[kind].run(db, subject)
    status = client.get(f"/api/evaluation/runs/{job_id}")
    assert status.status_code == 200, status.text
    return job_id, status.json()


@pytest.fixture
def readers(monkeypatch, tmp_path):
    fake = Readers(trained_path="")
    monkeypatch.setattr(kraken_runtime, "read_given_lines", fake)
    return fake


def test_held_out_pages_are_never_in_the_training_set(client, project):
    """distill.eval.held-out-checked-pages: scores come "never from a page any candidate trained on".
    WHY: the held-out pages carry the teacher's pass too; only the request's hold-out keeps them out of the
    set. A held-out page that taught the reader would make its score on that page meaningless."""
    scope = {"teacher": TEACHER, "scope_ids": [project["folder"].id]}
    everything = client.get("/api/training/set", params=scope).json()
    held_ids = [d.id for d in project["held"]]
    kept_back = client.get("/api/training/set", params={**scope, "held_out_ids": held_ids}).json()

    assert everything["pages"] == 3 and everything["held_out"] == []
    assert kept_back["pages"] == 1
    assert {h["document_id"] for h in kept_back["held_out"]} == set(held_ids)
    assert kept_back["lines"] == everything["lines"] // 3


def test_each_candidate_is_scored_on_exactly_the_held_out_pages_with_the_one_cer(client, db, tmp_path, project,
                                                                                 readers, monkeypatch):
    """distill.eval.job, distill.eval.candidates-out-of-the-box, distill.eval.cer-variants.
    WHY: a bake-off is only fair when every model reads the same pages, none of which it trained on, and
    is scored by the one CER (its definition and every named policy), not a second one that drifts. The
    trained reader's base is the out-of-the-box reader on this Mac; one not downloaded is named, not
    fetched."""
    base_path = _base_installed(tmp_path)
    trained = _trained(client, tmp_path, project, held_out=[d.id for d in project["held"]])
    readers.trained_path = kraken_runtime.recognition_model_path(trained)
    policies_scored = []
    real = transcription_accuracy.character_error_rate

    def one_cer(reference, hypothesis, *, policy=None):
        policies_scored.append(policy)
        return real(reference, hypothesis, policy=policy)

    monkeypatch.setattr(transcription_accuracy, "character_error_rate", one_cer)

    job_id, status = _run(client, db, candidates=[{"model": trained}])

    plan = status["plan"]
    assert [c["model"] for c in plan["candidates"]] == [trained, BASE]
    assert {"model": "kraken-catmus-medieval", "reader": "kraken",
            "why": "not on this Mac: download it to score it"} in plan["not_on_this_mac"]
    held_photos = sorted(d.path for d in project["held"])
    assert sorted(readers.read[readers.trained_path]) == held_photos
    assert sorted(readers.read[base_path]) == held_photos
    assert project["taught"].path not in sum(readers.read.values(), [])

    result = status["result"]
    by_model = {m["model"]: m for m in result["models"]}
    assert by_model[trained]["role"] == "trained" and by_model[BASE]["role"] == "out of the box"
    assert set(policies_scored) == set(transcription_accuracy.POLICIES)
    assert len(policies_scored) == 2 * 2 * len(transcription_accuracy.POLICIES)  # 2 models x 2 pages
    for policy in transcription_accuracy.POLICIES:
        assert by_model[trained]["scores"][policy]["cer"] == 0.0
        assert by_model[BASE]["scores"][policy]["cer"] > 0.0
        assert by_model[BASE]["scores"][policy]["pages"] == 2
    assert {p["document_id"] for p in by_model[BASE]["per_page"]} == {d.id for d in project["held"]}
    assert result["best"] == trained and result["definition"] == transcription_accuracy.CER_DEFINITION
    assert result["trust"] == {"model": 1, "person": 1}
    assert "best " + trained in status["reason"]


def test_scores_land_on_the_model_and_are_read_back(client, db, tmp_path, project, readers):
    """distill.eval.stored-on-the-model-node: "stored on each model's card ... A later evaluation adds to them
    and never overwrites one."
    WHY: the model node (#5439) reads its scores from the card; a score kept only in the job row is lost
    when finished jobs are cleared, and a re-run that overwrote the first would hide a regression."""
    _base_installed(tmp_path)
    trained = _trained(client, tmp_path, project, held_out=[d.id for d in project["held"]])
    readers.trained_path = kraken_runtime.recognition_model_path(trained)

    first, status = _run(client, db, candidates=[{"model": trained}])
    second, _ = _run(client, db, candidates=[{"model": trained}], add_out_of_the_box=False)

    read = client.get("/api/evaluation/scores", params={"model": trained, "reader": "kraken"})
    assert read.status_code == 200, read.text
    kept = read.json()["evaluations"]
    assert [e["job_id"] for e in kept] == [first, second]
    by_model = {m["model"]: m for m in status["result"]["models"]}
    assert kept[0]["scores"] == by_model[trained]["scores"] and kept[0]["compared_with"] == [BASE]
    assert set(kept[0]["pages"]) == {d.id for d in project["held"]}
    assert kept[0]["checked"] == CHECKED and kept[0]["trust"] == {"model": 1, "person": 1}
    base = client.get("/api/evaluation/scores", params={"model": BASE}).json()["evaluations"]
    assert [e["job_id"] for e in base] == [first]
    # The card is still the reader's: it resolves and keeps its training card.
    assert kraken_runtime.trained_reader_card(trained)["teacher"] == TEACHER
    assert str(tmp_path) not in json.dumps(status["result"])  # no path from this Mac in the answer


def test_a_model_with_no_held_out_pages_is_refused_in_words(client, db, tmp_path, project, readers):
    """distill.eval.held-out-checked-pages.
    WHY: a reader trained with nothing kept back may have learnt every checked page; any score on them
    would flatter it. The refusal must say why in words, before anything is queued."""
    trained = _trained(client, tmp_path, project, held_out=[])
    r = client.post("/api/evaluation/runs", json={"checked": CHECKED, "candidates": [{"model": trained}]})
    assert r.status_code == 422
    assert f"{trained} has no held-out pages" in r.json()["detail"]

    kept = _trained(client, tmp_path, project, held_out=[project["held"][0].id], job="1a2b3c4d-1111-2222-3333-444455556666")
    named = client.post("/api/evaluation/runs", json={"checked": CHECKED, "candidates": [{"model": kept}],
                                                      "held_out_ids": [d.id for d in project["held"]]})
    assert named.status_code == 422 and f"not held out from {kept}" in named.json()["detail"]

    remote = client.post("/api/evaluation/runs", json={"checked": CHECKED, "held_out_ids": [project["held"][0].id],
                                                       "candidates": [{"model": "qwen/qwen3-vl-4b", "reader": "vision",
                                                                       "provider": "openrouter"}]})
    assert remote.status_code == 422 and "lines off this Mac, and this evaluation keeps them here" in remote.json()["detail"]
    assert db.execute_fetchone("SELECT COUNT(*) FROM jobs WHERE kind = 'evaluate-models'")[0] == 0


def test_a_readers_confidences_are_fitted_on_the_fit_half_and_kept_on_its_evaluation(client, db, tmp_path, project,
                                                                                     readers, monkeypatch):
    """hands.calib.fitted-per-hand-and-shown: the row is written on the evaluation entry of the reader's card, with the
    pages of each half named by the held-out hash; the pairs it was made from are not written on the card."""
    from fichero_server.training import calibration, held_out

    _base_installed(tmp_path)
    trained = _trained(client, tmp_path, project, held_out=[d.id for d in project["held"]])
    readers.trained_path = kraken_runtime.recognition_model_path(trained)
    for page in project["held"]:
        held_out.draw_on_correction(db, page.id)
    monkeypatch.setattr(calibration, "MIN_LINES", 1)
    sure = lambda text: kraken_runtime.ReadLine(text, char_confidences=[0.9] * len(text))  # noqa: E731
    monkeypatch.setattr(kraken_runtime, "read_given_lines",
                        lambda image, model, lines, **kw: [sure(ln["text"]) for ln in lines])

    _run(client, db, candidates=[{"model": trained}], add_out_of_the_box=False)

    (entry,) = client.get("/api/evaluation/scores", params={"model": trained, "reader": "kraken"}).json()["evaluations"]
    row = entry["calibration"]
    halves = [held_out.half_of(d.id, held_out.salt(db)) for d in project["held"]]
    assert row["fit_pages"] == halves.count("fit") and row["report_pages"] == halves.count("report")
    assert row["fitted_at"] == entry["measured_at"] and row["fit_lines"] + row["report_lines"] > 0
    assert all("calibration_pairs" not in p for p in entry["per_page"])


def test_ranking_follows_how_the_checked_text_is_written(client, db, tmp_path, project, readers):
    """readers.bakeoff.policy-follows-the-convention: checked text with capitals and punctuation ranks under the
    default policy; every policy's figure stays on the row either way."""
    _base_installed(tmp_path)
    trained = _trained(client, tmp_path, project, held_out=[d.id for d in project["held"]])
    readers.trained_path = kraken_runtime.recognition_model_path(trained)

    _, status = _run(client, db, candidates=[{"model": trained}])

    assert status["result"]["ranked_by"] == transcription_accuracy.DEFAULT_POLICY_NAME
    assert set(status["result"]["models"][0]["scores"]) == set(transcription_accuracy.POLICIES)


def test_checked_text_without_case_or_punctuation_ranks_without_them(client, db, tmp_path, readers):
    """readers.bakeoff.policy-follows-the-convention: a project whose checked lines are all lower case and
    unpointed is ranked by `lenient`, and the winner is named under that policy."""
    folder = Document(name="SM_NPQ_C02", doc_type=DocType.folder)
    db.save(folder)
    held = [_page(db, tmp_path, f"SM_NPQ_C02_00{i}", folder) for i in (2, 3)]
    for d in held:
        _checked(db, tmp_path, d, by_a_person=True, fold=True)
    project = {"folder": folder, "held": held}
    _base_installed(tmp_path)
    trained = _trained(client, tmp_path, project, held_out=[d.id for d in held])
    readers.trained_path = kraken_runtime.recognition_model_path(trained)

    _, status = _run(client, db, candidates=[{"model": trained}])

    result = status["result"]
    assert result["ranked_by"] == "lenient"
    assert result["best"] == trained
    assert "lenient" in status["reason"]


def test_the_row_names_the_batch_and_where_the_line_shapes_came_from(client, db, tmp_path, project, readers,
                                                                     monkeypatch):
    """readers.bakeoff.batch-does-not-change-the-answer, readers.bakeoff.imported-line-shapes-are-said: a Kraken
    row says the batch the reader was run at and that the checked lines' shapes were imported."""
    _base_installed(tmp_path)
    trained = _trained(client, tmp_path, project, held_out=[d.id for d in project["held"]])
    readers.trained_path = kraken_runtime.recognition_model_path(trained)
    monkeypatch.setattr(kraken_runtime, "reader_batch_size", lambda: 8)

    _, status = _run(client, db, candidates=[{"model": trained}])

    for row in status["result"]["models"]:
        assert row["batch_size"] == 8
        assert row["line_shapes"] == {"imported": 2}


def test_the_job_has_a_child_row_per_model_and_a_grandchild_per_page(client, db, tmp_path, project, readers):
    """distill.eval.job: "one job, with a row per model and per page, on the lanes (`activity.jobs-are-a-tree`)".
    WHY: Activity shows a long evaluation as its models and pages, and a page that failed shows its reason
    where it happened, not only in the job's result."""
    _base_installed(tmp_path)
    trained = _trained(client, tmp_path, project, held_out=[d.id for d in project["held"]])
    readers.trained_path = kraken_runtime.recognition_model_path(trained)

    job_id, _ = _run(client, db, candidates=[{"model": trained}])

    tree = client.get(f"/api/activity/jobs/{job_id}")
    assert tree.status_code == 200, tree.text
    models = [c for c in tree.json()["children"] if c["kind"] == "evaluate-model"]
    assert sorted(m["display_name"] for m in models) == sorted([trained, BASE])
    for model in models:
        assert model["state"] == "done"
        pages = [c for c in model["children"] if c["kind"] == "evaluate-page"]
        assert len(pages) == 2 and {p["state"] for p in pages} == {"done"}
