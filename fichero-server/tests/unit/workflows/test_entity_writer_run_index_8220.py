"""#8220: during a run the entity and claim writers read the entity table once, not once a mention, and no claim write
reads the whole claim table."""
from __future__ import annotations

import cProfile
import pstats
import random
import time

import pytest

from fichero_server.api.routes.kg.entity_curation import (
    EntityMergeRequest, merge_entities_impl, undo_entity_operation_impl,
)
from fichero_server.models import ActionAudit
from fichero_server.models.knowledge import EntityType, KnowledgeClaim, KnowledgeEntity
from fichero_server.workflows.tools import _entity_run_index as run_index
from fichero_server.workflows.tools import _entity_writer as writer

DISTINCT, MENTIONS, CLAIMS = 200, 2000, 1000


def _name(i: int) -> str:
    return "Persona " + format(random.Random(i).getrandbits(40), "010X")


def _spelling(i: int, round_: int) -> str:
    name = _name(i)
    return [name, name.lower(), name + ".", name.upper()][round_ % 4]


@pytest.fixture
def no_vectors(monkeypatch):
    from fichero_server.knowledge import entity_vectors

    monkeypatch.setattr(entity_vectors, "find_similar", lambda **_k: [])


@pytest.fixture
def no_vector_writes(monkeypatch):
    """Outside an event loop a save embeds its row inline (a LanceDB delete and write each); the writers' reads are what
    these tests time, so the vector writes are left out."""
    from fichero_server.db import Database

    for name in ("schedule_entity_embedding", "schedule_claim_embedding", "schedule_claim_embeddings"):
        monkeypatch.setattr(Database, name, lambda self, *_a, **_k: None)


def _count(monkeypatch, db, model, method):
    calls = {"n": 0}
    real = getattr(type(db), method)

    def counted(self, m, *a, **k):
        if m is model:
            calls["n"] += 1
        return real(self, m, *a, **k)

    monkeypatch.setattr(type(db), method, counted)
    return calls


def test_a_run_reads_the_entity_table_once_and_the_claim_table_never(db, monkeypatch, no_vectors, no_vector_writes):
    entity_reads = _count(monkeypatch, db, KnowledgeEntity, "query_fields")
    claim_scans = _count(monkeypatch, db, KnowledgeClaim, "all")

    token = run_index.begin_run_index()
    profile = cProfile.Profile()
    started = time.perf_counter()
    profile.enable()
    try:
        ids: dict[int, set[str]] = {i: set() for i in range(DISTINCT)}
        for n in range(MENTIONS):
            i = n % DISTINCT
            entity_id = writer.upsert_entity(db, _spelling(i, n // DISTINCT), EntityType.person, source_document_id="doc")
            ids[i].add(entity_id)
        entity_ids = [next(iter(v)) for v in ids.values()]
        entities_done = time.perf_counter()
        for n in range(CLAIMS):
            writer.save_claim(db, text=f"Claim {n} of the record", source_document_id=f"doc-{n % 50}",
                              entity_ids=[entity_ids[n % DISTINCT]], subject_canonical=_name(n % DISTINCT),
                              predicate_verb="signed", object_phrase=f"deed {n}")
    finally:
        profile.disable()
        run_index.end_run_index(token)
    elapsed = time.perf_counter() - started
    split = f"mentions {entities_done - started:.1f}s, claims {elapsed - (entities_done - started):.1f}s"

    stats = pstats.Stats(profile)
    rows = sorted(stats.stats.items(), key=lambda kv: kv[1][2], reverse=True)[:8]
    top = " | ".join(f"{f[0].rsplit('/', 1)[-1]}:{f[1]}({f[2]}) n={v[1]} t={v[2]:.1f}" for f, v in rows)
    assert all(len(v) == 1 for v in ids.values()), "every spelling of a name is the one entity"
    assert len({next(iter(v)) for v in ids.values()}) == DISTINCT
    assert entity_reads["n"] == 1, "the type is read once for the run, not once a mention"
    assert claim_scans["n"] == 0, "no whole-table claim read"
    assert elapsed < 2.0, f"{MENTIONS} mentions and {CLAIMS} claims took {elapsed:.1f}s ({split}); top: {top}"


def test_the_index_follows_what_the_writers_write_within_the_run(db, monkeypatch, no_vectors, no_vector_writes):
    token = run_index.begin_run_index()
    try:
        first = writer.upsert_entity(db, "Maria Lopez", EntityType.person)
        # a name another entity gains mid-run is found by that name, as the scan would have
        again = writer.upsert_entity(db, "MARIA LOPEZ", EntityType.person)
        ent = db.get(KnowledgeEntity, first)
        assert again == first and "MARIA LOPEZ" in ent.aliases
        assert writer.upsert_entity(db, "maria lopez", EntityType.person) == first
        # a merge through the real merge function: the merged-away entity is no longer matched by name
        other = writer.upsert_entity(db, "Pedro Nieto", EntityType.person)
        record, _ids, _claims = merge_entities_impl(
            db, EntityMergeRequest(absorbing_entity_id=first, absorbed_entity_ids=[other]))
        assert writer.follow_merge_chain(db, other) == first
        assert writer.upsert_entity(db, "Pedro Nieto", EntityType.person) == first
        # undoing the merge brings it back as its own entity
        audit = ActionAudit(action_name="entity.merge", after={"record": record})
        db.save(audit)
        undo_entity_operation_impl(db, audit.id)
        assert db.get(KnowledgeEntity, other).merged_into_id is None
        assert writer.upsert_entity(db, "Pedro Nieto", EntityType.person) == other
    finally:
        run_index.end_run_index(token)


def test_two_runs_do_not_share_an_index(db, no_vectors, no_vector_writes):
    token = run_index.begin_run_index()
    try:
        first_run = run_index.run_index()
        writer.upsert_entity(db, "Ana Ruiz", EntityType.person)
    finally:
        run_index.end_run_index(token)
    assert run_index.run_index() is None, "the index is dropped when the run ends"

    token = run_index.begin_run_index()
    try:
        assert run_index.run_index() is not first_run
        # the entity a first run wrote is read from the database by the second, not remembered
        assert writer.upsert_entity(db, "Ana Ruiz", EntityType.person)
    finally:
        run_index.end_run_index(token)


def test_a_child_run_leaves_the_parents_index_in_place():
    parent = run_index.begin_run_index()
    try:
        held = run_index.run_index()
        child = run_index.begin_run_index()
        assert run_index.run_index() is not held
        run_index.end_run_index(child)
        assert run_index.run_index() is held
    finally:
        run_index.end_run_index(parent)
    assert run_index.run_index() is None


def _scenario(db, tag: str, with_index: bool):
    """The same mentions and claims under a name prefix; returns what they wrote with ids as ordinals."""
    token = run_index.begin_run_index() if with_index else None
    ordinal: dict[str, int] = {}

    def num(entity_id):
        return None if entity_id is None else ordinal.setdefault(entity_id, len(ordinal))

    try:
        ana = writer.upsert_entity(db, f"{tag} Ana Ruiz", EntityType.person, source_document_id=f"{tag}-d1")
        out = [num(ana)]
        out.append(num(writer.upsert_entity(db, f"{tag} ana ruiz", EntityType.person, source_document_id=f"{tag}-d2")))
        pedro = writer.upsert_entity(db, f"{tag} Pedro Nieto", EntityType.person)
        out.append(num(pedro))
        merge_entities_impl(db, EntityMergeRequest(absorbing_entity_id=ana, absorbed_entity_ids=[pedro]))
        out.append(num(writer.upsert_entity(db, f"{tag} Pedro Nieto", EntityType.person)))
        out.append(num(writer.upsert_entity(db, f"{tag} Lima", EntityType.concept)))
        out.append(num(writer.upsert_entity(db, f"{tag} Lima", EntityType.location)))
        for n in range(6):  # repeats make mention_count and the claim dedup observable
            out.append(num(writer.save_claim(
                db, text=f"{tag} claim {n % 3}", source_document_id=f"{tag}-d{1 + n % 2}", entity_ids=[ana],
                subject_canonical=f"{tag} Ana Ruiz", predicate_verb="signed", object_phrase=f"{tag} deed {n % 3}")))
            out.append(num(writer.save_claim(db, text=f"{tag} loose {n % 2}", source_document_id=f"{tag}-d1",
                                             entity_ids=[ana])))
    finally:
        if token is not None:
            run_index.end_run_index(token)
    entities = sorted(
        (e.canonical_name.replace(tag, "").strip(), str(e.entity_type), sorted(a.replace(tag, "").strip() for a in e.aliases),
         num(e.merged_into_id), [d.replace(tag, "") for d in sorted(e.source_document_ids or [])])
        for e in db.all(KnowledgeEntity) if e.canonical_name.startswith(tag))
    claims = sorted((c.text.replace(tag, "").strip(), c.mention_count, [num(i) for i in c.entity_ids])
                    for c in db.all(KnowledgeClaim) if c.text.startswith(tag))
    return out, entities, claims


def test_a_run_with_the_index_writes_what_a_run_without_it_writes(db, no_vectors, no_vector_writes):
    with_index = _scenario(db, "idx", with_index=True)
    without = _scenario(db, "raw", with_index=False)
    assert with_index == without
