"""Precision per maker from the review decisions that exist (`kg.teach.precision-from-review-decisions`, #5545).

A name's maker is each `extractor` entry on the entity's `attribution_chain` (provider, model, prompt version, run);
a statement's maker is the claim's `provider` and `model` (a claim records no run). A name is right when a person
verified it or merged it into another (a merge says it is a real name, written twice); wrong when a person rejected
it. A statement is right when curated, wrong when rejected; shortlisted is not a ruling. The figure is precision on
what was reviewed, never recall, and never stands in for the check set.
"""
from __future__ import annotations

from collections import defaultdict

from fichero_server.models.knowledge import (
    AttributionRole,
    ClaimCurationState,
    EntityCurationState,
    KnowledgeClaim,
    KnowledgeEntity,
)

OF_THE_REVIEWED = "of the reviewed, not of all"


def _reads(right: int, reviewed: int) -> tuple[float | None, str]:
    if not reviewed:
        return None, "not reviewed"
    precision = right / reviewed
    return precision, f"{precision:.2f} on {reviewed}, {OF_THE_REVIEWED}"


def _maker_dict(key: tuple) -> dict:
    return dict(zip(("provider", "model", "prompt_version", "run_id"), key))


def precision_from_review_decisions(db) -> dict:
    """`{"names": [...], "statements": [...]}`: one row per maker and kind of name, and one per statement maker,
    each with its counts, `reviewed`, `precision` (None when nothing was reviewed) and `reads` in words."""
    names: dict[tuple, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for entity in db.all(KnowledgeEntity):
        state = EntityCurationState(entity.curation_state).value
        for step in entity.attribution_chain:
            if step.role != AttributionRole.extractor:
                continue
            key = ((step.name, step.label, getattr(step, "prompt_version", None), getattr(step, "run_id", None)),
                   getattr(entity.entity_type, "value", entity.entity_type))
            names[key][state] += 1

    statements: dict[tuple, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for claim in db.all(KnowledgeClaim):
        if claim.provider or claim.model:
            statements[(claim.provider, claim.model, None, None)][ClaimCurationState(claim.curation_state).value] += 1

    name_rows = []
    for (maker, kind), counts in sorted(names.items(), key=lambda kv: tuple(map(str, (*kv[0][0], kv[0][1])))):
        verified, rejected, merged = (counts["verified"], counts["rejected"], counts["merged"])
        precision, reads = _reads(verified + merged, verified + rejected + merged)
        name_rows.append({"maker": _maker_dict(maker), "kind": kind, "verified": verified, "rejected": rejected,
                          "merged": merged, "reviewed": verified + rejected + merged, "precision": precision,
                          "reads": reads})

    statement_rows = []
    for maker, counts in sorted(statements.items(), key=lambda kv: tuple(map(str, kv[0]))):
        curated, rejected = counts["curated"], counts["rejected"]
        precision, reads = _reads(curated, curated + rejected)
        statement_rows.append({"maker": _maker_dict(maker), "curated": curated, "rejected": rejected,
                               "reviewed": curated + rejected, "precision": precision, "reads": reads})
    return {"names": name_rows, "statements": statement_rows}
