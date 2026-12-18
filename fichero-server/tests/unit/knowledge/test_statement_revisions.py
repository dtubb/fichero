"""Every change to a statement is a revision that keeps the whole earlier shape (#7972)."""

from __future__ import annotations

import pytest

from fichero_server.knowledge import statement_revisions as sr
from fichero_server.knowledge import triples
from fichero_server.models.knowledge import ClaimCurationState, KnowledgeClaim

from ._shape_helpers import PAGES, claim, span

PROV = "http://www.w3.org/ns/prov#"


def _saved(db, **kw) -> KnowledgeClaim:
    c = claim(**kw)
    db.save(c)
    return c


def _change(db, c: KnowledgeClaim, text: str, **ctx):
    c = c.model_copy(update={"text": text})
    with sr.changing(**ctx):
        db.save(c)
    return c


def test_a_first_write_makes_no_revision(db):
    c = _saved(db)
    assert sr.history(db, c.id) == []


def test_a_review_models_fix_keeps_the_earlier_wording_who_and_why(db):
    c = _saved(db, text="3,501 pesos")
    _change(db, c, "3,051 pesos", kind="review", by="review-model", by_kind="model", model="m-1",
            prompt_version="p-7", verdict="corrected", reason_code="figures_agree",
            reason_text="the figures and the total agree")
    (rev,) = sr.history(db, c.id)
    assert rev.before["text"] == "3,501 pesos"
    assert (rev.kind, rev.changed_by_kind, rev.model, rev.prompt_version) == ("review", "model", "m-1", "p-7")
    assert (rev.verdict, rev.reason_code, rev.reason_text) == ("corrected", "figures_agree", "the figures and the total agree")
    assert rev.revision_of is None and rev.created_at is not None
    assert db.get(KnowledgeClaim, c.id).text == "3,051 pesos"


def test_revisions_chain_to_the_one_before(db):
    c = _saved(db, text="a")
    c = _change(db, c, "b", kind="review", by="m", by_kind="model")
    _change(db, c, "c", kind="edit", by="Ana", by_kind="person")
    first, second = sr.history(db, c.id)
    assert second.revision_of == first.id
    assert [r.before["text"] for r in (first, second)] == ["a", "b"]
    assert second.changed_by == "Ana" and second.changed_by_kind == "person"


def test_a_save_that_changes_nothing_writes_no_revision(db):
    c = _saved(db)
    db.save(c)
    db.save(c.model_copy(update={"corroboration_count": 3}))
    assert sr.history(db, c.id) == []


def test_a_change_made_with_no_context_is_still_a_revision_and_says_nobody_recorded_it(db):
    c = _saved(db, text="a")
    db.save(c.model_copy(update={"text": "b"}))
    (rev,) = sr.history(db, c.id)
    assert rev.changed_by is None and rev.kind == "edit"


def test_going_back_is_a_new_revision_and_is_undoable(db):
    c = _saved(db, text="a")
    c = _change(db, c, "b", kind="edit", by="Ana", by_kind="person")
    first = sr.history(db, c.id)[0]
    sr.revert_statement(db, c.id, first.id, by="Ana")
    assert db.get(KnowledgeClaim, c.id).text == "a"
    revs = sr.history(db, c.id)
    assert [r.kind for r in revs] == ["edit", "revert"] and revs[1].before["text"] == "b"
    sr.revert_statement(db, c.id, revs[1].id, by="Ana")
    assert db.get(KnowledgeClaim, c.id).text == "b"
    assert len(sr.history(db, c.id)) == 3


def test_reverting_to_a_revision_of_another_statement_is_refused(db):
    a, b = _saved(db, text="a"), _saved(db, text="b")
    _change(db, b, "b2", kind="edit", by="Ana", by_kind="person")
    with pytest.raises(LookupError):
        sr.revert_statement(db, a.id, sr.history(db, b.id)[0].id, by="Ana")


def test_a_rejected_statement_keeps_its_whole_history(db):
    c = _saved(db, text="a")
    c = _change(db, c, "b", kind="edit", by="Ana", by_kind="person")
    with sr.changing(kind="review", by="m", by_kind="model", verdict="rejected"):
        db.save(c.model_copy(update={"curation_state": ClaimCurationState.rejected}))
    assert [r.kind for r in sr.history(db, c.id)] == ["edit", "review"]


@pytest.mark.parametrize("lang,page,phrase", PAGES)
def test_the_whole_shape_is_kept_in_every_script(db, lang, page, phrase):
    c = _saved(db, text=page, evidence_spans=[span(page, phrase, "polarity")], polarity="denied")
    _change(db, c, page + " .", kind="edit", by="Ana", by_kind="person")
    (rev,) = sr.history(db, c.id)
    assert rev.before["text"] == page and rev.before["polarity"] == "denied"
    assert rev.before["evidence_spans"][0]["text"] == phrase


def _versions_graph(db, c):
    g = triples.make_graph()
    triples.claim_to_triples(g, db.get(KnowledgeClaim, c.id))
    sr.revisions_to_triples(g, db.get(KnowledgeClaim, c.id), sr.history(db, c.id))
    return g


def test_each_version_is_a_prov_entity_with_its_act_and_the_current_one_alone_is_the_statement(db):
    c = _saved(db, text="3,501")
    c = _change(db, c, "3,051", kind="review", by="m", by_kind="model", reason_code="figures_agree")
    _change(db, c, "3,051 pesos", kind="edit", by="Ana", by_kind="person")
    g = _versions_graph(db, c)
    q = f"""PREFIX prov: <{PROV}> PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
            PREFIX fichero: <https://fichero.app/ns#>
            SELECT ?code WHERE {{
              ?v a prov:Entity ; prov:wasRevisionOf ?before ; prov:wasGeneratedBy ?act .
              ?act fichero:reasonCode ?code }}"""
    assert [str(r.code) for r in g.query(q)] == ["figures_agree"]
    statements = list(g.query("SELECT ?s WHERE { ?s a <http://www.w3.org/1999/02/22-rdf-syntax-ns#Statement> }"))
    assert len(statements) == 1


def test_earlier_versions_are_exported_only_when_asked(db):
    c = _saved(db, text="a")
    _change(db, c, "b", kind="edit", by="Ana", by_kind="person")
    g = triples.make_graph()
    triples.claim_to_triples(g, db.get(KnowledgeClaim, c.id))
    assert not list(g.query(f"SELECT ?v WHERE {{ ?v a <{PROV}Entity> }}"))


def test_the_revert_action_goes_back_and_its_own_undo_is_a_restore(db):
    from fichero_server.actions.registry import ActionContext, registry
    from fichero_server.api.routes.claim import claims as claim_routes  # noqa: F401  (registers the action)

    c = _saved(db, text="3,501 pesos")
    _change(db, c, "3,051 pesos", kind="edit", by="Ana", by_kind="person")
    revision = sr.history(db, c.id)[0]
    ctx = ActionContext(actor="historian", library_path=None, is_bootstrap=True)
    result = registry.invoke(db, "claim.revert", {"claim_id": c.id, "revision_id": revision.id}, ctx)
    assert result.result["text"] == "3,501 pesos"
    assert [r.kind for r in sr.history(db, c.id)] == ["edit", "revert"]
    with pytest.raises(Exception):
        registry.invoke(db, "claim.revert", {"claim_id": c.id, "revision_id": "nope"}, ctx)
