"""The check set: the decisions a person made, read from the states and audit rows their actions already leave
(`record.check.is-read-from-decisions`). No table of its own.

Built so far: the two pair kinds, `pair_within` (both names in one archive) and `pair_across` (names in two).
Their rows come from `EntityMatchCandidate` (accepted, rejected) and `EntityMergeAudit` (merge, split).
The name, statement, event and document date-and-place kinds have no person-decision rows yet and are refused
by name, never returned empty.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from fichero_server.workflows.curation_guard import MACHINE_ACTORS

PAIR_WITHIN = "pair_within"
PAIR_ACROSS = "pair_across"
BUILT_KINDS = (PAIR_WITHIN, PAIR_ACROSS)
UNBUILT_KINDS = ("name", "statement", "event", "document_date_place")


@dataclass(frozen=True)
class CheckPair:
    kind: str
    left_entity_id: str
    right_entity_id: str
    truth: Literal["same", "different"]
    decided_by: str
    decided_at: datetime | None
    left_archive: str | None
    right_archive: str | None
    source: str  # "match_candidate" or "entity_merge_audit"
    source_id: str

    @property
    def decision_id(self) -> str:
        return f"{self.source}:{self.source_id}:{self.left_entity_id}:{self.right_entity_id}"


def is_a_person(actor: str | None) -> bool:
    """A decision belongs to a person unless its actor is a machine one (`MACHINE_ACTORS`) or empty."""
    # ponytail: a name list; an actor kind on the audit row replaces it.
    return bool(actor) and actor not in MACHINE_ACTORS


def archive_of_entity(db, entity) -> str | None:
    """The top-level document (collection) of the entity's first source document, by sorted id; None when the
    entity has no source document."""
    from fichero_server.models import Document

    for doc_id in sorted(getattr(entity, "source_document_ids", None) or []):
        doc, seen = db.get(Document, doc_id), set()
        while doc is not None and doc.parent_id and doc.id not in seen:
            seen.add(doc.id)
            doc = db.get(Document, doc.parent_id)
        if doc is not None:
            return doc.id
    return None


def check_set(db, kind: str) -> list[CheckPair]:
    """The decisions of `kind` in this project, oldest first. Every scorer and every fit reads the set here."""
    if kind not in BUILT_KINDS:
        raise ValueError(
            f"no check set for kind {kind!r}: "
            + ("its decisions are not read yet" if kind in UNBUILT_KINDS else f"kinds are {BUILT_KINDS + UNBUILT_KINDS}")
        )
    from fichero_server.models.knowledge import (
        EntityMatchCandidate,
        EntityMergeAudit,
        EntityMergeOperationType,
        KnowledgeEntity,
        PendingMatchState,
    )

    archives: dict[str, str | None] = {}

    def archive(entity_id: str) -> str | None:
        if entity_id not in archives:
            entity = db.get(KnowledgeEntity, entity_id)
            archives[entity_id] = archive_of_entity(db, entity) if entity is not None else None
        return archives[entity_id]

    rows: dict[frozenset[str], CheckPair] = {}

    def add(left, right, truth, who, when, source, source_id):
        key = frozenset((left, right, truth))
        if left != right and is_a_person(who) and key not in rows:
            rows[key] = CheckPair(
                kind=PAIR_WITHIN, left_entity_id=left, right_entity_id=right, truth=truth, decided_by=who,
                decided_at=when, left_archive=archive(left), right_archive=archive(right),
                source=source, source_id=source_id,
            )

    for cand in db.query(EntityMatchCandidate):
        if cand.state in (PendingMatchState.accepted, PendingMatchState.rejected):
            truth = "same" if cand.state == PendingMatchState.accepted else "different"
            add(cand.survivor_entity_id, cand.candidate_entity_id, truth, cand.decided_by,
                cand.decided_at or cand.created_at, "match_candidate", cand.id)

    for audit in db.query(EntityMergeAudit):
        if audit.reversal_id != audit.id:  # undone, or an undo's own row
            continue
        if audit.operation_type == EntityMergeOperationType.merge:
            truth = "same"
        elif audit.operation_type == EntityMergeOperationType.split:
            truth = "different"
        else:
            continue
        for source_id in audit.source_entity_ids:
            add(audit.target_entity_id, source_id, truth, audit.created_by, audit.created_at,
                "entity_merge_audit", audit.id)

    out = []
    for pair in rows.values():
        across = bool(pair.left_archive and pair.right_archive and pair.left_archive != pair.right_archive)
        if (kind == PAIR_ACROSS) == across:
            out.append(CheckPair(**{**pair.__dict__, "kind": kind}))
    return sorted(out, key=lambda p: (str(p.decided_at), p.source_id))


#: A figure of a kind is shown only after this many held-out decisions of it.
MIN_HELD_OUT = 100
NOT_ENOUGH = "not enough checked yet"


def split_check_set(db, kind: str) -> dict[str, list[CheckPair]]:
    """The set of `kind` cut by the project's hold-out draw: `train` (what a tagger, extractor, matcher, threshold or
    prompt may use), `fit` (held out, for calibration) and `report` (held out, for every figure shown)."""
    from fichero_server.training.held_out import decision_draw

    out: dict[str, list[CheckPair]] = {"train": [], "fit": [], "report": []}
    for pair in check_set(db, kind):
        out[decision_draw(db, pair.decision_id) or "train"].append(pair)
    return out


def held_out_figure(db, kind: str) -> dict:
    """What the app may show of `kind`: the report half when 100 decisions are held out, else only the line."""
    parts = split_check_set(db, kind)
    held = len(parts["fit"]) + len(parts["report"])
    if held < MIN_HELD_OUT:
        return {"kind": kind, "shown": False, "line": NOT_ENOUGH}
    return {"kind": kind, "shown": True, "held_out": held, "report": parts["report"]}
