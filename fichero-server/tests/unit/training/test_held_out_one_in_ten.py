"""`hands.heldout.one-in-ten-silently` (#6969): the first correction on a page draws it held out or not, from a hash
of the page id and the project's salt; the draw is kept, and no answer of a correction route says how it fell."""
from __future__ import annotations

from pathlib import Path

from fichero_server.models import Segment
from fichero_server.recipes.project import write_project_setup
from fichero_server.training import held_out
from fichero_server.training.kraken_set import build_training_set
from fichero_server.training.landing import land_trained_reader
from fichero_server.training.model_nodes import project_of
from tests.unit.training.test_kraken_training_set import _page, notebook  # noqa: F401  (the fixture)


def _line(db, doc, at: int = 0):
    return sorted((s for s in db.query(Segment, document_id=doc.id) if s.kind == "line" and not s.deleted_at),
                  key=lambda s: s.id)[at]


def _correct(client, db, doc, text: str = "escrita por la persona", at: int = 0):
    r = client.post(f"/api/segments/{_line(db, doc, at).id}/correct", json={"text": text})
    assert r.status_code == 200, r.text
    return r


def _land(db, tmp_path, card: dict, job: str = "0f4e2a6c-1111-2222-3333-444455556666") -> str:
    out = tmp_path / f"out-{job[:4]}"
    out.mkdir()
    (out / "reader_best.mlmodel").write_bytes(b"trained weights")
    return land_trained_reader(out, job_id=job, model_name="reader", card={**card, "project": project_of(db)})


def _adopt(db, reader: str) -> None:
    write_project_setup(Path(db.path).parent, None,
                        {"steps": [{"id": "read", "job": "read-a-line", "model": {"trained": reader}}]})


def test_a_thousand_pages_give_a_hundred_within_the_binomial_band():
    """n = 1,000 and p = 0.1 give a standard deviation of 9.5; the band is three of them either side of 100."""
    for salt in ("a", "b", "c"):
        held = sum(held_out.falls_held_out(f"page-{i}", salt) for i in range(1000))
        assert 72 <= held <= 128, (salt, held)


def test_the_salt_changes_which_pages_fall_held_out():
    pages = [f"page-{i}" for i in range(1000)]
    assert [held_out.falls_held_out(p, "a") for p in pages] != [held_out.falls_held_out(p, "b") for p in pages]


def test_a_page_is_not_drawn_until_a_correction_lands_on_it(client, db, tmp_path, notebook, monkeypatch):  # noqa: F811
    monkeypatch.setattr(held_out, "SHARE", 1)  # every page drawn falls held out
    page = _page(db, tmp_path, "SM_NPQ_C09_001", notebook)
    assert held_out.drawn(db) == {}
    _correct(client, db, page)
    assert held_out.drawn(db) == {page.id: True} and held_out.is_held_out(db, page.id)


def test_the_same_page_draws_the_same_way_twice(client, db, tmp_path, notebook, monkeypatch):  # noqa: F811
    pages = [_page(db, tmp_path, f"SM_NPQ_C09_00{i}", notebook) for i in range(1, 5)]
    for page in pages:
        _correct(client, db, page)
    first, salt = held_out.drawn(db), held_out.salt(db)
    assert first == {p.id: held_out.falls_held_out(p.id, salt) for p in pages}
    monkeypatch.setattr(held_out, "SHARE", 1)  # a second draw would now fall held out for every page
    for page in pages:
        _correct(client, db, page, "otra vez", at=1)
    assert held_out.drawn(db) == first and held_out.salt(db) == salt


def test_a_page_an_adopted_model_trained_on_is_never_drawn_held_out(client, db, tmp_path, notebook, monkeypatch):  # noqa: F811
    monkeypatch.setattr(held_out, "SHARE", 1)
    taught, fresh = (_page(db, tmp_path, f"SM_NPQ_C09_00{i}", notebook) for i in (1, 2))
    made = build_training_set(db, scope_ids=[taught.id], teacher="google/gemini-3-flash-preview", held_out_ids=[],
                              out_dir=None)
    assert made.summary()["trained_on"] == [taught.id]
    _adopt(db, _land(db, tmp_path, {"training_set": made.summary(), "held_out": made.held_out}))
    _correct(client, db, taught)
    _correct(client, db, fresh)
    assert held_out.drawn(db) == {taught.id: False, fresh.id: True}


def test_a_trained_model_that_was_not_adopted_does_not_stop_the_draw(client, db, tmp_path, notebook, monkeypatch):  # noqa: F811
    monkeypatch.setattr(held_out, "SHARE", 1)
    page = _page(db, tmp_path, "SM_NPQ_C09_001", notebook)
    _land(db, tmp_path, {"training_set": {"trained_on": [page.id]}, "held_out": []})
    _correct(client, db, page)
    assert held_out.drawn(db) == {page.id: True}


def test_an_adopted_model_whose_card_lists_no_pages_stops_every_draw_but_its_held_out(client, db, tmp_path, notebook,  # noqa: F811
                                                                                     monkeypatch):
    """A card landed before `trained_on` says which pages were held out and not which taught it."""
    monkeypatch.setattr(held_out, "SHARE", 1)
    test, other = (_page(db, tmp_path, f"SM_NPQ_C09_00{i}", notebook) for i in (1, 2))
    _adopt(db, _land(db, tmp_path, {"training_set": {"pages": 1}, "held_out": [{"document_id": test.id, "name": test.name}]}))
    _correct(client, db, test)
    _correct(client, db, other)
    assert held_out.drawn(db) == {test.id: True, other.id: False}


def test_a_page_a_person_named_as_held_out_stays_held_out(client, db, tmp_path, notebook, monkeypatch):  # noqa: F811
    monkeypatch.setattr(held_out, "SHARE", 10**9)  # no page falls held out by the hash
    named, other = (_page(db, tmp_path, f"SM_NPQ_C09_00{i}", notebook) for i in (1, 2))
    _land(db, tmp_path, {"training_set": {"trained_on": []}, "held_out": [{"document_id": named.id, "name": named.name}]})
    _correct(client, db, named)
    _correct(client, db, other)
    assert held_out.drawn(db) == {named.id: True, other.id: False}


def test_no_answer_of_a_correction_route_says_which_way_the_page_fell(client, db, tmp_path, notebook, monkeypatch):  # noqa: F811
    kept, test = (_page(db, tmp_path, f"SM_NPQ_C09_00{i}", notebook) for i in (1, 2))
    monkeypatch.setattr(held_out, "SHARE", 10**9)
    plain = _correct(client, db, kept).json()
    monkeypatch.setattr(held_out, "SHARE", 1)
    held = _correct(client, db, test).json()
    line = _line(db, test, 1)
    direct = client.post("/api/content-representations", json={
        "document_id": test.id, "segment_id": line.id, "kind": "transcription", "content": "otra línea"})
    assert direct.status_code == 200, direct.text
    assert held_out.drawn(db) == {kept.id: False, test.id: True}
    assert set(plain) == set(held) == set(direct.json())
    for answer in (held, direct.json()):
        assert "held" not in str(answer).lower()


def test_a_models_reading_draws_nothing(db, tmp_path, notebook, monkeypatch):  # noqa: F811
    from fichero_server.actions.registry import ActionContext, registry

    monkeypatch.setattr(held_out, "SHARE", 1)
    page = _page(db, tmp_path, "SM_NPQ_C09_001", notebook)
    registry.invoke(db, "representation.create", {
        "document_id": page.id, "segment_id": _line(db, page).id, "kind": "transcription", "content": "leída"},
        ActionContext(actor="reader", library_path=None, is_bootstrap=True, run_id="run-1"))
    assert held_out.drawn(db) == {}

