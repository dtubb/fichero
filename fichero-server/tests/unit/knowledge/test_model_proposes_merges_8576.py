"""A model proposes entity merges and a person decides them (#8576 F2, `kg.entity.a-model-proposes-merges`).

Names are grouped by cheap signals (no model); one model call per group answers which names are one entity; each
proposed pair is one review row with `method=model`, the model's reason and the lines each side was read from. Nothing
is merged; a pair a person rejected is not proposed again. Stubbed only at the model and the vector boundary.
Invented names only.
"""
from __future__ import annotations

from fichero_server.knowledge import merge_proposals
from fichero_server.models.knowledge import (
    EntityMatchCandidate,
    EntityType,
    KnowledgeClaim,
    KnowledgeEntity,
    PendingMatchMethod,
)


def _person(db, name, *lines, page="page-1", kind=EntityType.person):
    e = KnowledgeEntity(canonical_name=name, entity_type=kind, source_document_ids=[page])
    db.save(e)
    for i, line in enumerate(lines):
        db.save(KnowledgeClaim(text=line, entity_ids=[e.id], subject_entity_id=e.id, source_document_id=page,
                               source_page_label=str(i + 1), source_excerpt=line))
    return e


class Model:
    """The model's answer for a group, by the names in it; records every group it was asked."""

    def __init__(self, answer):
        self.answer, self.asked = answer, []

    def __call__(self, group):
        self.asked.append(sorted(n["name"] for n in group["names"]))
        return self.answer(group)


def _same(reason="all are the widow named in the ledger", confidence=0.8):
    return lambda g: {"clusters": [{"members": [n["id"] for n in g["names"]], "reason": reason, "quote_ids": [],
                                    "confidence": confidence}]}


def test_one_pair_per_proposed_member_with_evidence_and_nothing_merged(db):
    names = [_person(db, "Ottilie Brandvold", "Ottilie Brandvold paid the miller."),
             _person(db, "O. Brandvold", "Received of O. Brandvold two crowns."),
             _person(db, "Mrs Brandvold", "Mrs Brandvold, widow, signed."),
             _person(db, "Brandvold", "Brandvold's mill stood idle.")]
    model = Model(_same())
    counts = merge_proposals.propose_merges(db, model)
    assert model.asked == [sorted(e.canonical_name for e in names)], "one group, one call"
    rows = db.query(EntityMatchCandidate)
    assert counts["proposed"] == len(rows) == 3, "four names that are one entity: three pairs"
    assert {r.method for r in rows} == {PendingMatchMethod.model}
    assert all(r.score == 0.8 and "widow named in the ledger" in r.reason for r in rows)
    for r in rows:
        sides = {ev["entity_id"] for ev in r.evidence}
        assert sides == {r.survivor_entity_id, r.candidate_entity_id}
        assert all(ev["excerpt"] and ev["page"] == "page-1" for ev in r.evidence)
    assert all(db.get(KnowledgeEntity, e.id).merged_into_id is None for e in names), "a proposal never merges"


def test_the_models_different_answer_queues_nothing(db):
    _person(db, "Maria Garcia Lopez", "Maria Garcia Lopez sold the cart.")
    _person(db, "Maria Garcia Perez", "Maria Garcia Perez bought the cart.")
    model = Model(lambda g: {"clusters": []})
    assert merge_proposals.propose_merges(db, model)["proposed"] == 0
    assert model.asked == [["Maria Garcia Lopez", "Maria Garcia Perez"]], "two names on one page sharing words are asked"
    assert db.query(EntityMatchCandidate) == []


def test_case_forms_and_scripts_are_grouped_without_a_table(db):
    nom = _person(db, "Marcus Tullius", "Marcus Tullius scripsit.", page="p-la")
    gen = _person(db, "Marci Tullii", "liber Marci Tullii.", page="p-la2")
    kanji = _person(db, "山田太郎", "山田太郎が来た。", page="p-ja")
    kana = _person(db, "やまだたろう", "やまだたろうさん。", page="p-ja2")
    other = _person(db, "Lucius Varro", "Lucius Varro abiit.", page="p-x")
    close = {kanji.id: [(kana.id, 0.81, kana.canonical_name), (other.id, 0.74, other.canonical_name)]}  # the vector model's neighbours
    groups = merge_proposals.candidate_groups(db, near=lambda e: close.get(e.id, []))
    as_names = sorted(sorted(e.canonical_name for e in g) for g in groups)
    assert as_names == sorted([sorted([nom.canonical_name, gen.canonical_name]), sorted([kanji.canonical_name, kana.canonical_name])])


def test_a_rejected_pair_is_not_proposed_again(client, db):
    _person(db, "Ottilie Brandvold", "Ottilie Brandvold paid the miller.")
    _person(db, "O. Brandvold", "Received of O. Brandvold two crowns.")
    assert merge_proposals.propose_merges(db, Model(_same()))["proposed"] == 1
    pair = db.query(EntityMatchCandidate)[0]
    listed = client.get("/api/kg/review/pairs").json()["items"]
    assert [(p["id"], p["method"]) for p in listed] == [(pair.id, "model")], "the person sees it in the review queue"
    assert client.post(f"/api/kg/review/pairs/{pair.id}/reject").status_code == 200
    again = Model(_same())
    assert merge_proposals.propose_merges(db, again)["proposed"] == 0
    assert again.asked == [], "a group whose every pair a person decided costs no model call"
    assert len(db.query(EntityMatchCandidate)) == 1


def test_the_models_answer_is_checked_never_trusted(db):
    a = _person(db, "Ottilie Brandvold", "Ottilie Brandvold paid the miller.")
    b = _person(db, "O. Brandvold", "Received of O. Brandvold two crowns.")
    answer = {"clusters": [{"members": [a.id, "someone-else"], "reason": "x", "confidence": 0.9},
                           {"members": [a.id, b.id], "reason": "unsure", "confidence": 0.9},
                           {"members": [a.id, b.id], "reason": "same hand", "confidence": 7}]}
    assert merge_proposals.propose_merges(db, Model(lambda g: answer))["proposed"] == 1
    row = db.query(EntityMatchCandidate)[0]
    assert row.reason == "same hand" and row.score == 1.0, "an id outside the group and an unsure cluster are dropped; the score is clamped"


def test_a_run_asks_at_most_its_cap(db):
    for first, last in (("Ottilie", "Brandvold"), ("Wendel", "Harrow"), ("Ilse", "Marrick")):
        _person(db, f"{first} {last}", f"{first} {last} paid.", page=f"p-{last}")
        _person(db, f"{first[0]}. {last}", f"{first[0]}. {last} paid.", page=f"p-{last}")
    model = Model(_same())
    assert merge_proposals.propose_merges(db, model, max_calls=2)["asked"] == 2 and len(model.asked) == 2


def _propose(client, db, monkeypatch, answer, **body):
    """`review.propose` through `POST /api/actions/invoke` (the door the CLI and MCP use), then its job as the scheduler
    runs it; the model is stubbed at `llm.chat`."""
    import json

    import fichero_server.llm as llm
    from fichero_server.execution import jobs

    asked = []

    async def chat(prompt, config, **kw):
        asked.append({"provider": config.provider, "model": config.model, "prompt": prompt})
        return "Here is my answer: " + json.dumps(answer)

    monkeypatch.setattr(llm, "chat", chat)
    monkeypatch.setattr(jobs._scheduler, "wake", lambda key: None)  # the test runs the job itself
    r = client.post("/api/actions/invoke", json={"name": "review.propose", "params": body})
    assert r.status_code == 200, r.text
    job_id = r.json()["result"]["job_id"]
    subject = db.execute_fetchone("SELECT subject FROM jobs WHERE id = ?", [job_id])[0]
    jobs.load_kinds(again=True)
    jobs.KINDS["propose-merges"].run(db, subject)
    return asked, jobs.read_job(db, job_id)


def test_the_route_runs_the_named_model_and_the_queue_shows_each_sides_lines(client, db, monkeypatch):
    a = _person(db, "Ottilie Brandvold", "Ottilie Brandvold paid the miller.")
    b = _person(db, "O. Brandvold", "Received of O. Brandvold two crowns.")
    answer = {"clusters": [{"members": [a.id, b.id], "reason": "the miller's widow in both", "confidence": 0.7}]}
    asked, job = _propose(client, db, monkeypatch, answer, provider="openrouter", model="vendor/reader", max_calls=5)
    assert [(x["provider"], x["model"]) for x in asked] == [("openrouter", "vendor/reader")], "one group, one call"
    assert "Received of O. Brandvold two crowns." in asked[0]["prompt"], "the model reads the lines each name came from"
    assert "1 proposed" in job["reason"]
    items = client.get("/api/kg/review/pairs").json()["items"]
    assert [(p["method"], p["reason"]) for p in items] == [("model", "the miller's widow in both")]
    assert {(ev["entity_id"], ev["page"], ev["excerpt"]) for ev in items[0]["evidence"]} == {
        (a.id, "page-1", "Ottilie Brandvold paid the miller."), (b.id, "page-1", "Received of O. Brandvold two crowns.")}
    assert all(db.get(KnowledgeEntity, e.id).merged_into_id is None for e in (a, b)), "a run never merges"


def test_a_run_with_no_model_named_uses_the_librarys_text_model(client, db, monkeypatch):
    from fichero_server.db.app import get_app_db

    _person(db, "Ottilie Brandvold", "Ottilie Brandvold paid the miller.")
    _person(db, "O. Brandvold", "Received of O. Brandvold two crowns.")
    defaults = get_app_db().get_ai_defaults()
    asked, _job = _propose(client, db, monkeypatch, {"clusters": []})
    assert [(x["provider"], x["model"]) for x in asked] == [
        (defaults.get("default_text_provider") or "apple", defaults.get("default_text_model") or "apple-intelligence")]
