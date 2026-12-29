"""A recipe run on one folder, and in batches at archive scale (#5540), tested to the spec
(docs/contributor_manual/specs/source/models-chains-and-projects.md; rule 9 of compute/jobs-and-fine-tuning.md).

Behaviours: `source.recipe.folder-scoped-start`, `source.recipe.batch-at-archive-scale`,
`source.recipe.batch-checkpoint`, `activity.run.progress-per-folder`, and (provisional, #5540) a failed batch carried
past: a step failing on a batch no longer ends the run there. WHY: a recipe run was project-wide only, and
handed every unfinished page of a step to the workflow at once: 800 folders of 200 pages queued 160,000 page jobs
per step, nothing was readable until every page had been through every step, and there was no "run the whole recipe
on this folder".

Through the public routes (`GET|POST /api/recipes/project/start`, `GET /api/recipes/project/runs/{id}`) and the
real scheduler (a fresh one per test). Stubbed only at the boundary: each step's workflow run
(`runner._run_workflow`), which writes the step's job row as a real run does and records the pages it was handed,
and that run's account (`run_account.run_account`, what the run's own status says it did, page by page).
"""
from __future__ import annotations

import time
import uuid
from pathlib import Path

import pytest

from fichero_server.execution import jobs

CLOUD = {"cloud": "openai", "model": "gpt-5"}
SPACY = {"spacy": "es_core_news_sm", "version": "3.8.0"}
#: Two cards (finding and reading lines, as one; then names). The stubbed runs leave no lines, readings or names on a
#: page, so neither can tell it has done a page (`source.recipe.done-is-not-redone`): a card run again on a page
#: shows here as a second call.
RECIPE = [
    {"id": "lines", "job": "find-lines", "model": {"kraken": "blla", "kraken_version": "bundled"}},
    {"id": "read", "job": "read-a-line", "model": {"zenodo": "10.5281/zenodo.13788177"}},
    {"id": "names", "job": "find-names-tag-words", "model": SPACY},
]


@pytest.fixture(autouse=True)
def engine(monkeypatch, app_db):
    """A fresh scheduler with the pause off; the spaCy pipeline counts as on this Mac; the LLM preflight passes."""
    from fichero_server.llm import local_models
    from fichero_server.workflows import validation

    monkeypatch.setattr(jobs, "_scheduler", jobs._Scheduler())
    jobs.set_paused(False)
    monkeypatch.setattr(local_models, "spacy_pipeline_available", lambda name: True)
    monkeypatch.setattr(validation, "validate_workflow_llm_preflight", lambda *a, **k: [])
    yield
    jobs.set_paused(False)


class Steps:
    """The workflow cards, stubbed: each records (step, pages handed) and the run's reason at that moment, writes its
    own job row under the recipe's, and ends done; `interrupt` makes one call end as the project closing would
    (the row left running, carried on at the next open)."""

    def __init__(self):
        self.ran: list[tuple[str, list[str]]] = []
        self.reasons: list[str] = []
        self.interrupt: tuple[str, int] | None = None  # (step, which call of it)
        #: (step, which call of it) -> "page" (the run fails on the first page handed, doing the rest) or
        #: "outright" (the run fails having done no page: no account, as a run that never started has none).
        self.fail: dict[tuple[str, int], str] = {}
        self.stop_at: tuple[str, int] | None = None  # a person presses Stop on the run as this call runs
        self.accounts: dict[str, object] = {}  # child -> its run account

    def run(self, db, card, documents, parent, adopt=None):
        step = card["steps"][0]
        self.reasons.append(jobs.read_job(db, parent)["reason"])
        calls = sum(1 for s, _ in self.ran if s == step)
        if self.interrupt == (step, calls):
            self.interrupt = None
            raise jobs.JobOutOfReach("Interrupted: the project was closed; carries on when it opens again")
        self.ran.append((step, list(documents)))
        failing = self.fail.get((step, calls))
        if self.stop_at == (step, calls):
            from fichero_server.recipes import runner

            runner.request_cancel(db, parent)
        child = f"thread-{uuid.uuid4().hex[:12]}"
        state, why = ("failed", f"{'1 page' if failing == 'page' else 'the model'} failed") if failing else ("done", None)
        jobs._record(db, child, kind="workflow", subject=child, parent_id=None, state=state, reason=why,
                     name=card["workflow"])
        jobs.set_parent(db, child, parent)
        if failing == "page":
            from fichero_server.workflows.run_account import PageFailure, RunAccount, RunOffer

            self.accounts[child] = RunAccount(
                state="failed", pages_total=len(documents), pages_done=len(documents) - 1, pages_failed=1,
                failures=[PageFailure(page="p.png", document_id=documents[0], reason="unreadable")],
                offer=RunOffer(pages=1, label="Read the 1 page that failed"))
        return child, state, why

    async def account(self, db, thread_id, **_kwargs):
        return self.accounts.get(thread_id)


@pytest.fixture
def steps(monkeypatch):
    from fichero_server.recipes import runner

    from fichero_server.workflows import run_account

    stub = Steps()
    monkeypatch.setattr(runner, "_run_workflow", stub.run)
    monkeypatch.setattr(run_account, "run_account", stub.account)
    return stub


def _png(path: Path) -> Path:
    """A written page (a blank one is left unread wherever it falls, #5676)."""
    from tests.unit.recipes.test_recipe_execution_to_spec import _png as written

    return written(path)


def _folder(db, name, parent=None):
    from fichero_server.models import DocType, Document

    folder = Document(name=name, doc_type=DocType.folder, parent_id=parent)
    db.save(folder)
    return folder.id


def _photos(db, tmp_path, folder, n):
    """`n` photographs in the folder, each already carrying its text."""
    from fichero_server.models import DocType, Document, FileType

    ids = []
    for i in range(n):
        name = f"{i}-{uuid.uuid4().hex[:8]}.png"  # a run reads in Finder order (#5849): the leading number is that order
        doc = Document(name=name, doc_type=DocType.file, file_type=FileType.image, parent_id=folder,
                       path=str(_png(tmp_path / name)), page_content="Don Juan de Mosquera vendió una casa.")
        db.save(doc)
        ids.append(doc.id)
    return ids


@pytest.fixture
def archive(db, tmp_path):
    """Folder A (2 photographs, and folder A1 inside it with 1), folder B (2), and 1 photograph in no folder."""
    from fichero_server.workflows.default_workflows import seed_default_workflows

    seed_default_workflows(db)
    a = _folder(db, "A")
    a1 = _folder(db, "A1", parent=a)
    b = _folder(db, "B")
    return {"A": a, "A1": a1, "B": b, "a": _photos(db, tmp_path, a, 2), "a1": _photos(db, tmp_path, a1, 1),
            "b": _photos(db, tmp_path, b, 2), "loose": _photos(db, tmp_path, None, 1)}


def _save(client):
    recipe = {"fichero_recipe": 1, "id": "t/batches", "version": "0.1.0", "title": "t", "steps": RECIPE}
    r = client.put("/api/recipes/project", json={"answers": {"purpose": "transcribe", "cloud_allowed": True},
                                                 "recipe": recipe})
    assert r.status_code == 200, r.text


def _wait(condition, seconds=60.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.1)
    return False


def _status(client, job_id):
    r = client.get(f"/api/recipes/project/runs/{job_id}")
    assert r.status_code == 200, r.text
    return r.json()


def _finished(client, job_id):
    assert _wait(lambda: _status(client, job_id)["state"] in ("done", "failed", "cancelled")), _status(client, job_id)
    return _status(client, job_id)


def _start(client, **body):
    """Each Start carries its own Idempotency-Key: a Start repeating the last one within 120 s is answered with
    that run and queues nothing (#8505, `source.project.start-is-idempotent`), and these tests start again."""
    import uuid

    r = client.post("/api/recipes/project/start", json=body or None, headers={"Idempotency-Key": str(uuid.uuid4())})
    assert r.status_code == 200, r.text
    return r.json()


def test_a_folder_start_covers_only_that_folders_pages(client, db, archive, steps):
    """source.recipe.folder-scoped-start: the plan, its estimate and the run cover the folder's live pages, those of
    its folders inside it included, and no page outside it. WHY: Start ran the whole project or nothing."""
    _save(client)
    inside = set(archive["a"] + archive["a1"])

    plan = client.get("/api/recipes/project/start", params={"folder_id": archive["A"]}).json()
    assert plan["folder_id"] == archive["A"] and plan["estimate"]["pages"] == 3, plan["estimate"]
    assert all(r["of"] == 3 for r in plan["runs"]), plan["runs"]
    assert client.get("/api/recipes/project/start").json()["estimate"]["pages"] == 6, "the whole project unchanged"

    started = _start(client, folder_id=archive["A"])
    assert started["started"]["folder_id"] == archive["A"] and started["started"]["pages"] == 3
    run = _finished(client, started["started"]["job_id"])
    assert run["state"] == "done" and run["folder_id"] == archive["A"], run
    touched = {page for _step, pages in steps.ran for page in pages}
    assert touched == inside, "the run touched pages outside the folder, or missed one inside it"
    summary = client.get(f"/api/recipes/project/runs/{run['job_id']}/summary").json()
    assert summary["pages"] == 3, "the summary counts the folder's pages, not the project's"


def test_a_folder_not_in_the_project_is_refused(client, db, archive, steps):
    """source.recipe.folder-scoped-start: a folder not in the project is refused (422), plan and Start; a folder
    with no pages refuses Start, and nothing is queued."""
    _save(client)
    assert client.get("/api/recipes/project/start", params={"folder_id": "nope"}).status_code == 422
    assert client.post("/api/recipes/project/start", json={"folder_id": "nope"}).status_code == 422
    empty = _folder(db, "Empty")
    plan = client.get("/api/recipes/project/start", params={"folder_id": empty}).json()
    assert "the folder has no pages to run on" in plan["refusals"]
    r = client.post("/api/recipes/project/start", json={"folder_id": empty})
    assert r.status_code == 422 and "no pages" in r.text
    assert not jobs.find_jobs(db, kinds=["run-a-recipe"])


def test_every_step_finishes_a_batch_before_the_next_batch(client, db, archive, steps, monkeypatch):
    """source.recipe.batch-at-archive-scale and source.onboard.auto.volumes-in-batches: a batch is one folder or at most BATCH_PAGE_LIMIT pages, whichever is
    smaller, and every step finishes on it before the next batch starts. WHY: each step was handed every page of
    the project at once, so no volume was readable until all of them had been through every step."""
    from fichero_server.recipes import runner

    monkeypatch.setattr(runner, "BATCH_PAGE_LIMIT", 1)
    _save(client)
    run = _finished(client, _start(client, folder_id=archive["B"])["started"]["job_id"])

    assert run["state"] == "done", run
    b1, b2 = archive["b"]
    assert steps.ran == [("lines", [b1]), ("names", [b1]), ("lines", [b2]), ("names", [b2])], (
        "step 2 ran on batch 1 before step 1 ran on batch 2")


def test_a_folder_is_one_batch_under_the_limit(client, db, archive, steps):
    """source.recipe.batch-at-archive-scale: under the page limit a batch is the folder: no step is handed two
    folders' pages at once; pages in no folder are a folder of their own."""
    _save(client)
    run = _finished(client, _start(client)["started"]["job_id"])

    assert run["state"] == "done", run
    folders = [set(archive["a"]), set(archive["a1"]), set(archive["b"]), set(archive["loose"])]
    handed = [set(pages) for step, pages in steps.ran if step == "lines"]
    assert sorted(map(sorted, handed)) == sorted(map(sorted, folders)), handed
    assert [s for s, _ in steps.ran] == ["lines", "names"] * 4



def test_each_step_keeps_each_batchs_job_and_is_timed_per_batch(client, db, archive, steps):
    """recipes-run.timing.per-step-recorded (#6215): the run's checkpoint keeps each batch's job on the step
    (`batch_jobs`, by folder), so its timing spans every batch and lists each one; was: the step's last batch only."""
    _save(client)
    run = _finished(client, _start(client)["started"]["job_id"])

    for step in run["steps"]:
        folders = [b["folder"] for b in step["batch_jobs"]]
        assert len(folders) == 4 and len({b["child_id"] for b in step["batch_jobs"]}) == 4, step
        assert [b["folder"] for b in step["timing"]["batches"]] == folders, step["timing"]
        assert [b["job_id"] for b in step["timing"]["batches"]] == [b["child_id"] for b in step["batch_jobs"]]

    # The Activity tree's rows: each batch's job row carries its own timing, the one the run status lists for it.
    tree = client.get(f"/api/activity/jobs/{run['job_id']}").json()
    batch_timing = {b["job_id"]: b for s in run["steps"] for b in s["timing"]["batches"]}
    rows = [c for c in tree["children"] if c["id"] in batch_timing]
    assert len(rows) == len(batch_timing) == 8, [c["id"] for c in tree["children"]]
    assert all(c["timing"] == batch_timing[c["id"]] for c in rows)

def test_the_run_says_how_many_folders_are_done(client, db, archive, steps):
    """activity.run.progress-per-folder: the run's row says "N of M folders done" as it goes and how many folders
    when it ends; its status carries folders_done and folders_total. WHY: one figure for 400,000 pages says
    nothing a person can act on."""
    _save(client)
    run = _finished(client, _start(client)["started"]["job_id"])

    assert (run["folders_done"], run["folders_total"]) == (4, 4), run
    assert steps.reasons[0] == "Running step lines, read: 0 of 4 folders done"
    assert steps.reasons[2] == "Running step lines, read: 1 of 4 folders done", steps.reasons


def test_a_resumed_run_redoes_nothing(client, db, archive, steps, monkeypatch):
    """source.recipe.batch-checkpoint: every finished batch, and every step finished on the batch being run, is a
    checkpoint; an interrupted run carries on at the next unfinished step of the unfinished batch and runs no
    finished one again, even a step that cannot tell what it has done. WHY: a stop, quit or crash at folder 700 of
    800 must not read 700 folders again."""
    from fichero_server.recipes import runner

    monkeypatch.setattr(runner, "BATCH_PAGE_LIMIT", 1)
    _save(client)
    steps.interrupt = ("names", 1)  # the project closes as names starts on batch 2
    job_id = _start(client, folder_id=archive["B"])["started"]["job_id"]
    assert _wait(lambda: _status(client, job_id)["reason"].startswith("Interrupted")), _status(client, job_id)
    assert _status(client, job_id)["folders_done"] == 0
    b1, b2 = archive["b"]
    assert steps.ran == [("lines", [b1]), ("names", [b1]), ("lines", [b2])]

    jobs.resume(db)  # the project opens again
    jobs.continue_after_quit(db, [job_id])  # a resume pauses the run (#6584): Continue on the launch alert
    run = _finished(client, job_id)

    assert run["state"] == "done", run
    assert steps.ran == [("lines", [b1]), ("names", [b1]), ("lines", [b2]), ("names", [b2])], (
        "a finished batch or a step finished on the interrupted batch ran again")
    assert (run["folders_done"], run["folders_total"]) == (1, 1)


def test_a_page_failing_in_one_batch_does_not_stop_the_next(client, db, archive, steps):
    """source.recipe.batch-at-archive-scale (provisional, #5540): a step that fails on some pages of a batch keeps
    them as failed, and the run carries on: every batch runs; the run ends failed, "Done with failures", naming the
    step and the folder; its summary lists the failed page with Read Again for just it. WHY: one bad page ended the
    run at its folder, so an 800-folder run stalled at the same folder on every Start."""
    _save(client)
    steps.fail[("lines", 0)] = "page"  # the first batch: pages in no folder come first in Finder order (#5849)
    run = _finished(client, _start(client)["started"]["job_id"])

    lines = [set(pages) for step, pages in steps.ran if step == "lines"]
    assert len(lines) == 4, f"the batches after the failed one did not run: {steps.ran}"
    assert (run["folders_done"], run["folders_total"]) == (4, 4), run
    assert run["state"] == "failed", run
    assert run["reason"].startswith("Done with failures: step lines, read failed on 1 of 4 folders (pages in no folder: 1 page failed)"), (
        run["reason"])
    assert run["steps"][0]["state"] == "failed", run["steps"]

    summary = client.get(f"/api/recipes/project/runs/{run['job_id']}/summary").json()
    assert summary["pages_failed"] == 1, summary["failed"]
    failed = summary["failed"][0]
    assert failed["steps"] == ["lines", "read"] and failed["offer"] == "Read the 1 page that failed"
    assert failed["failures"][0]["document_id"] in archive["loose"], failed


def test_stop_still_ends_the_run_after_the_current_batch(client, db, archive, steps):
    """source.recipe.batch-checkpoint (provisional, #5540): carrying on past failures does not carry on past a
    person's Stop: the run ends after the batch it was on, cancelled, and no later batch runs, even when a step
    failed on that batch. WHY: Stop must mean stop."""
    _save(client)
    steps.fail[("lines", 0)] = "page"
    steps.stop_at = ("lines", 0)
    run = _finished(client, _start(client)["started"]["job_id"])

    assert run["state"] == "cancelled" and run["reason"].startswith("Stopped by you"), run
    assert [s for s, _ in steps.ran] == ["lines"], f"a step or batch ran after Stop: {steps.ran}"


def test_a_step_failing_outright_three_batches_in_a_row_stops_the_run(client, db, archive, steps):
    """source.recipe.batch-at-archive-scale (provisional, #5540): a step that does none of a batch's pages (a
    missing model, the step crashing) on 3 batches in a row stops the run, saying why; a batch it did a page of
    resets the count. WHY: carrying on past failures must not let a broken model burn through 800 folders."""
    _save(client)
    steps.fail.update({("lines", 0): "outright", ("lines", 1): "outright", ("lines", 2): "outright"})
    run = _finished(client, _start(client)["started"]["job_id"])

    assert [s for s, _ in steps.ran if s == "lines"] == ["lines"] * 3, f"not 3 batches, then stop: {steps.ran}"
    assert run["state"] == "failed", run
    assert run["reason"].startswith("Stopped: step lines, read failed on 3 folders in a row without doing a page "
                                    "(the model failed)"), run["reason"]
    assert "3 of 4 folders done" in run["reason"], run["reason"]

    # Two outright failures, then a batch with a page done, then one more: the count starts again; every batch runs.
    steps.ran, steps.fail = [], {("lines", 0): "outright", ("lines", 1): "outright", ("lines", 3): "outright"}
    run = _finished(client, _start(client)["started"]["job_id"])
    assert len([s for s, _ in steps.ran if s == "lines"]) == 4, steps.ran
    assert run["reason"].startswith("Done with failures: step lines, read failed on 3 of 4 folders"), run["reason"]


def test_a_resumed_run_after_a_failed_batch_redoes_nothing(client, db, archive, steps, monkeypatch):
    """source.recipe.batch-checkpoint (provisional, #5540): a batch a step failed on, carried past, is still a
    checkpoint: interrupted on the next batch, the run carries on there and runs neither the failed step nor any
    finished one again. WHY: carrying on must not turn a resume into a second pass over failed folders."""
    from fichero_server.recipes import runner

    monkeypatch.setattr(runner, "BATCH_PAGE_LIMIT", 1)
    _save(client)
    steps.fail[("lines", 0)] = "page"
    steps.interrupt = ("lines", 1)  # the project closes as lines starts on batch 2
    job_id = _start(client, folder_id=archive["B"])["started"]["job_id"]
    assert _wait(lambda: _status(client, job_id)["reason"].startswith("Interrupted")), _status(client, job_id)
    b1, b2 = archive["b"]
    before = list(steps.ran)
    assert before[0] == ("lines", [b1]) and ("lines", [b2]) not in before, before

    jobs.resume(db)
    jobs.continue_after_quit(db, [job_id])  # a resume pauses the run (#6584): Continue on the launch alert
    run = _finished(client, job_id)

    assert steps.ran[:len(before)] == before and steps.ran[len(before):] == [("lines", [b2]), ("names", [b2])], (
        f"a failed or finished step ran again on batch 1: {steps.ran}")
    assert run["state"] == "failed" and run["reason"].startswith("Done with failures"), run
    assert (run["folders_done"], run["folders_total"]) == (1, 1)
