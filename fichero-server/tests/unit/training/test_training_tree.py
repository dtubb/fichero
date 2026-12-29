"""`training-window.tree.one-read` and `training-window.tree.row-state-is-the-engines` (#7712): one read returns the project's
recipe steps in run order and the workflows that stand alone, each row with its state and contract; a row that cannot be
trained carries why. Through the route, the way the Recipes window reads it."""
from __future__ import annotations


from fichero_server.models import DocType, Document, Workflow
from fichero_server.models.knowledge import ProvenanceKind
from fichero_server.models.segments import SegmentPass
from tests.unit.recipes.test_bakeoff_readers import _set_up
from tests.unit.training.test_kraken_training_set import _page


def _corrected_pages(db, tmp_path, n: int) -> None:
    folder = Document(name="C01", doc_type=DocType.folder)
    db.save(folder)
    for i in range(n):
        doc = _page(db, tmp_path, f"p{i}", folder)
        (made,) = db.query(SegmentPass, document_id=doc.id)
        made.provenance_kind = ProvenanceKind.human
        db.save(made)


def _tree(client) -> dict:
    r = client.get("/api/training/tree")
    assert r.status_code == 200, r.text
    return r.json()


def test_a_recipe_and_a_lone_workflow_read_back_as_one_tree(client, db, with_material):
    recipe = _set_up(client)
    db.save(Workflow(name="My own flow"))
    tree = _tree(client)
    steps = [r for r in tree["rows"] if r["kind"] == "step"]
    assert [r["job"] for r in steps] == [s["job"] for s in recipe["steps"]]  # the recipe's run order
    assert [r["order"] for r in steps] == list(range(len(steps)))
    lone = [r for r in tree["rows"] if r["kind"] == "workflow"]
    assert [r["name"] for r in lone] == ["My own flow"] and lone[0]["reason"]
    assert all("state" in r and "contract" in r for r in tree["rows"]) and tree["total"] == len(tree["rows"])


def test_a_step_with_no_trainer_says_why_it_cannot_be_trained(client, with_material):
    _set_up(client)
    no_trainer = next(r for r in _tree(client)["rows"] if r["job"] == "find-lines")
    assert no_trainer["state"]["code"] == "cannot-be-trained" and "not built" in no_trainer["reason"]


def test_below_the_minimum_says_the_count_and_the_need(client, db, tmp_path, with_material):
    _set_up(client)
    _corrected_pages(db, tmp_path, 2)  # 2 pages of 44 lines: under the 100 a reader needs
    reader = next(r for r in _tree(client)["rows"] if r["job"] == "read-a-line")
    assert reader["state"]["code"] == "below-minimum"
    assert reader["state"]["lines"] == 88 and reader["state"]["more_lines"] == 12
    assert "Needs 100 corrected lines" in reader["state"]["text"]


def test_enough_corrected_lines_is_enough_to_train(client, db, tmp_path, with_material):
    _set_up(client)
    _corrected_pages(db, tmp_path, 3)
    reader = next(r for r in _tree(client)["rows"] if r["job"] == "read-a-line")
    assert reader["state"]["code"] == "enough" and reader["contract"]["available"]


def test_the_read_is_paged(client, with_material):
    _set_up(client)
    r = client.get("/api/training/tree?limit=2")
    page = r.json()
    assert len(page["rows"]) == 2 and page["next_offset"] == 2
    rest = client.get("/api/training/tree?limit=100&offset=2").json()
    assert rest["rows"][0]["order"] == 2
