"""A statement keeps its versions (#7972).

`Database.save` of a `KnowledgeClaim` that already exists and differs calls `record_change`: the whole earlier shape is
written as a `StatementRevision` in the same transaction as the new one. That is the one path, so a review model's fix,
a person's edit, a merge, a re-extraction and a re-anchoring all leave a revision. The caller says who and why with
`changing(...)`; a save made without it is still a revision and says nobody recorded who made it.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

from fichero_server.models.knowledge import KnowledgeClaim
from fichero_server.models.statement_shape import StatementRevision

#: Fields that move without the statement changing: counts, scores, clocks, embeddings.
VOLATILE_FIELDS = frozenset({
    "updated_at", "created_at", "mention_count", "corroboration_count", "weighted_corroboration_count",
    "corroborating_source_ids", "evidential_confidence", "evidential_confidence_source",
    "predicted_confidence", "predicted_by", "prediction",
})


@dataclass(frozen=True)
class Change:
    kind: str = "edit"
    by: str | None = None
    by_kind: str | None = None
    model: str | None = None
    prompt_version: str | None = None
    verdict: str | None = None
    reason_code: str | None = None
    reason_text: str | None = None


_current: ContextVar[Change] = ContextVar("statement_change", default=Change())


@contextmanager
def changing(**fields: Any) -> Iterator[Change]:
    """Who or what is changing statements inside this block, and why."""
    change = Change(**fields)
    token = _current.set(change)
    try:
        yield change
    finally:
        _current.reset(token)


def save_changing(db: Any, claim: KnowledgeClaim, *, save: Any = None, **fields: Any) -> None:
    """`db.save(claim)`, or `save(db, claim)` where a caller keeps an index, as a change made by `fields` (see `changing`)."""
    with changing(**fields):
        (save or (lambda d, c: d.save(c)))(db, claim)


def shape_of(claim: KnowledgeClaim) -> dict:
    return {k: v for k, v in claim.model_dump(mode="json").items() if k not in VOLATILE_FIELDS}


def record_change(db: Any, previous: KnowledgeClaim, new: KnowledgeClaim) -> StatementRevision | None:
    """Write the revision for `previous` -> `new`; none when only counts and clocks moved."""
    if shape_of(previous) == shape_of(new):
        return None
    change = _current.get()
    latest = db._execute(
        f"SELECT id FROM {db._table_name(StatementRevision)} WHERE claim_id = $c "
        "ORDER BY created_at DESC, (revision_of IS NOT NULL) DESC, id DESC LIMIT 1",
        {"c": previous.id}, fetch="one",
    )
    revision = StatementRevision(
        claim_id=previous.id,
        revision_of=latest[0] if latest else None,
        kind=change.kind,
        before=previous.model_dump(mode="json"),
        changed_by=change.by,
        changed_by_kind=change.by_kind,
        model=change.model,
        prompt_version=change.prompt_version,
        verdict=change.verdict,
        reason_code=change.reason_code,
        reason_text=change.reason_text,
    )
    db.save(revision)
    return revision


def history(db: Any, claim_id: str) -> list[StatementRevision]:
    """The statement's revisions, oldest first."""
    return sorted(db.query(StatementRevision, claim_id=claim_id), key=lambda r: (r.created_at, r.revision_of is not None, r.id))


def history_page(db: Any, claim_id: str, limit: int, offset: int) -> list[StatementRevision]:
    """`history(db, claim_id)[offset:offset + limit]`, read as one windowed query in `history`'s order."""
    rows, columns = db._execute_fetch_with_columns(
        f"SELECT * FROM {db._table_name(StatementRevision)} WHERE claim_id = $c "
        "ORDER BY created_at, (revision_of IS NOT NULL), id LIMIT $limit OFFSET $offset",
        {"c": claim_id, "limit": limit, "offset": offset},
    )
    return [r for row in rows if (r := db._hydrate_row(StatementRevision, columns, row)) is not None]


def revert_statement(db: Any, claim_id: str, revision_id: str, *, by: str, by_kind: str = "person") -> KnowledgeClaim:
    """Make the statement what it was before `revision_id`. A new revision, so the revert can itself be undone."""
    revision = db.get(StatementRevision, revision_id)
    if revision is None or revision.claim_id != claim_id:
        raise LookupError(f"no revision {revision_id} of statement {claim_id}")
    restored = KnowledgeClaim.model_validate(revision.before)
    with changing(kind="revert", by=by, by_kind=by_kind, reason_code="reverted",
                  reason_text=f"went back to the version before revision {revision_id}"):
        db.save(restored)
    return restored


def revisions_to_triples(graph: Any, claim: KnowledgeClaim, revisions: list[StatementRevision]) -> None:
    """The earlier versions, for an export that asks for them: each a prov:Entity, `prov:wasRevisionOf` the one before.

    Revision k holds the version it replaced and the act that replaced it, so a version is generated by the act of the
    revision before it; the current statement is generated by the act of the last one."""
    from rdflib import Literal, URIRef
    from rdflib.namespace import RDF

    from fichero_server.knowledge.triples import FICHERO, PROV, _claim_uri

    c_uri = _claim_uri(claim.id)

    def version(rev_id: str) -> URIRef:
        return URIRef(f"{c_uri}/version/{rev_id}")

    def act(rev: StatementRevision) -> URIRef:
        a = URIRef(f"{c_uri}/act/{rev.id}")
        graph.add((a, RDF.type, PROV.Activity))
        graph.add((a, FICHERO.changeKind, Literal(rev.kind)))
        graph.add((a, PROV.atTime, Literal(rev.created_at.isoformat())))
        if rev.changed_by:
            graph.add((a, PROV.wasAssociatedWith, Literal(rev.changed_by)))
        for key, pred in (("verdict", FICHERO.reviewVerdict), ("reason_code", FICHERO.reasonCode),
                          ("reason_text", FICHERO.reasonText), ("model", FICHERO.model),
                          ("prompt_version", FICHERO.promptVersion)):
            if getattr(rev, key):
                graph.add((a, pred, Literal(getattr(rev, key))))
        return a

    for i, rev in enumerate(revisions):
        v = version(rev.id)
        graph.add((v, RDF.type, PROV.Entity))
        graph.add((v, FICHERO.statementText, Literal(rev.before.get("text", ""))))
        if i:
            graph.add((v, PROV.wasRevisionOf, version(revisions[i - 1].id)))
            graph.add((v, PROV.wasGeneratedBy, act(revisions[i - 1])))
    if revisions:
        graph.add((c_uri, PROV.wasRevisionOf, version(revisions[-1].id)))
        graph.add((c_uri, PROV.wasGeneratedBy, act(revisions[-1])))
