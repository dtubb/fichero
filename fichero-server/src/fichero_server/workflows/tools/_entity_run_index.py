"""The run's index of entities (#8220), split from `_entity_writer` to keep that module's size."""
from __future__ import annotations

import copy
from contextvars import ContextVar, Token
from types import SimpleNamespace
from typing import Any, Optional

from fichero_server.db import Database
from fichero_server.models.knowledge import (
    ClaimSuppressionRule,
    EntityCurationState,
    KnowledgeClaim,
    EntityResolutionRule,
    KnowledgeEntity,
)

# =============================================================================
# The run's index of entities (#8220)
# =============================================================================
# A mention used to read every same-type entity (names, aliases) and every resolution rule from the database and
# derive their normalized names again, so a page of N names cost N whole-table reads. During a run the writers keep one
# index in memory instead: read on first use, then updated by each entity the writers insert, rename or delete, so it
# answers as the scan would. It lasts one run (`begin_run_index` ... `end_run_index`) and is dropped with it; outside a
# run, each mention builds a one-off index, which is the old scan. A resolution rule or an entity another process
# changes during the run is seen from the next run.

_RUN_INDEX: ContextVar["RunIndex | None"] = ContextVar("entity_run_index", default=None)


def begin_run_index() -> Token:
    """Start the run's entity index; hand the token to `end_run_index`, which puts back what was there (a parent run's
    index when this is a child workflow's run)."""
    return _RUN_INDEX.set(RunIndex())


def end_run_index(token: Token | None) -> None:
    if token is not None:
        _RUN_INDEX.reset(token)


def run_index() -> "RunIndex | None":
    return _RUN_INDEX.get()


class _TypeIndex:
    """The live (not merged away) entities of one type, in the order the database gave them, and the first of them
    that answers to each normalized name."""

    def __init__(self, rows: list[SimpleNamespace]) -> None:
        from fichero_server.knowledge.dedupe import normalize_name
        from fichero_server.models.knowledge import derived_aliases

        self._normalize, self._derive = normalize_name, derived_aliases
        self.rows: dict[str, SimpleNamespace] = {}
        self._order: dict[str, int] = {}
        self._owner: dict[str, str] = {}  # normalized name -> id of the first row (in order) that has it
        self._next = 0
        for row in rows:
            if row.merged_into_id is None:
                self.put(row)

    def put(self, row: SimpleNamespace) -> None:
        """Add a row, or replace its names with `row`'s (it keeps its place in the order)."""
        row.raw_aliases = list(row.aliases)  # as stored: what a name is "already one of" (the derived forms are for matching)
        row.aliases = self._derive(row.aliases, row.names, row.canonical_name)
        if row.id not in self.rows:
            self._order[row.id] = self._next
            self._next += 1
        else:
            self._forget_keys(row.id)
        self.rows[row.id] = row
        for name in (row.canonical_name, *row.aliases):
            key = self._normalize(name)
            owner = self._owner.get(key)
            if owner is None or self._order[row.id] < self._order[owner]:
                self._owner[key] = row.id

    def drop(self, entity_id: str) -> None:
        if entity_id in self.rows:
            self._forget_keys(entity_id)
            del self.rows[entity_id]
            del self._order[entity_id]

    def _forget_keys(self, entity_id: str) -> None:
        gone = [key for key, owner in self._owner.items() if owner == entity_id]
        for key in gone:
            del self._owner[key]
        if gone:  # a later row that has the name now owns it
            wanted = set(gone)
            for row in sorted((r for r in self.rows.values() if r.id != entity_id), key=lambda r: self._order[r.id]):
                for name in (row.canonical_name, *row.aliases):
                    key = self._normalize(name)
                    if key in wanted and key not in self._owner:
                        self._owner[key] = row.id

    def first_with(self, key: str) -> SimpleNamespace | None:
        owner = self._owner.get(key)
        return self.rows[owner] if owner is not None else None


_ROW_FIELDS = ["id", "canonical_name", "entity_type", "aliases", "names", "merged_into_id", "source_document_ids",
               "curation_state"]


def _names_row(entity: Any) -> SimpleNamespace:
    return SimpleNamespace(id=entity.id, canonical_name=entity.canonical_name, entity_type=entity.entity_type,
                           aliases=list(entity.aliases or []), names=entity.names, merged_into_id=entity.merged_into_id,
                           source_document_ids=list(entity.source_document_ids or []),
                           curation_state=entity.curation_state)


def is_rejected(row: Any) -> bool:
    return str(getattr(row.curation_state, "value", row.curation_state)) == EntityCurationState.rejected.value


class RunIndex:
    """What the writers read from the database once a run: every entity's names, type, merge pointer, pages and curation
    state (merged-away rows too, so a lookup answers as the query would), and the resolution rules."""

    def __init__(self) -> None:
        self._rows: dict[str, SimpleNamespace] | None = None  # every entity, in the order the database gave them
        self._order: dict[str, int] = {}
        self._by_name: dict[str, list[str]] = {}  # canonical_name -> ids having it, in that order
        self._next = 0
        self._types: dict[str, _TypeIndex] = {}
        self._rules: list | None = None
        self._claim_rules: list | None = None
        self.authority: dict[str, float] = {}  # document id -> source-authority weight
        self._claims: dict[str, list[KnowledgeClaim]] = {}  # document id -> its claims, in the order a query gives them
        self._lowered: dict[str, str] | None = None  # lower-cased canonical name or alias -> entity id

    @staticmethod
    def _type_key(entity_type: Any) -> str:
        return str(getattr(entity_type, "value", entity_type))

    def _load(self, db: Database) -> dict[str, SimpleNamespace]:
        if self._rows is None:
            self._rows = {}
            for row in db.query_fields(KnowledgeEntity, _ROW_FIELDS):
                self._add(row)
        return self._rows

    def _add(self, row: SimpleNamespace) -> None:
        if row.id not in self._rows:
            self._order[row.id] = self._next
            self._next += 1
        self._rows[row.id] = row
        self._by_name.setdefault(row.canonical_name, []).append(row.id)
        self._by_name[row.canonical_name].sort(key=self._order.__getitem__)

    def _unname(self, row: SimpleNamespace) -> None:
        ids = self._by_name.get(row.canonical_name, [])
        if row.id in ids:
            ids.remove(row.id)
            if not ids:
                del self._by_name[row.canonical_name]

    def row(self, db: Database, entity_id: str) -> SimpleNamespace | None:
        """The entity's row, or None when the run has not seen it (the caller reads the database then)."""
        return self._load(db).get(entity_id)

    def first_named(self, db: Database, canonical_name: str, entity_type: Any = None) -> SimpleNamespace | None:
        """What `db.query(KnowledgeEntity, canonical_name=..., [entity_type=...])[0]` answers: the first row, merged-away
        rows included."""
        rows = self._load(db)
        for entity_id in self._by_name.get(canonical_name, ()):
            if entity_type is None or self._type_key(rows[entity_id].entity_type) == self._type_key(entity_type):
                return rows[entity_id]
        return None

    def of_type(self, db: Database, entity_type: Any) -> _TypeIndex:
        key = self._type_key(entity_type)
        if key not in self._types:
            self._types[key] = _TypeIndex([copy.copy(row) for row in self._load(db).values()
                                           if self._type_key(row.entity_type) == key])
        return self._types[key]

    def resolution_rules(self, db: Database) -> list:
        if self._rules is None:
            self._rules = list(db.query(EntityResolutionRule))
        return self._rules

    def claim_suppression_rules(self, db: Database) -> list:
        if self._claim_rules is None:
            self._claim_rules = list(db.all(ClaimSuppressionRule))
        return self._claim_rules

    def claims_of(self, db: Database, document_id: str) -> list[KnowledgeClaim]:
        """What `db.query(KnowledgeClaim, source_document_id=...)` answers: read once a document a run, then kept
        current by `claim_written`."""
        if document_id not in self._claims:
            self._claims[document_id] = list(db.query(KnowledgeClaim, source_document_id=document_id))
        return self._claims[document_id]

    def claim_written(self, claim: Any) -> None:
        held = self._claims.get(claim.source_document_id)
        if held is None:
            return
        for position, prior in enumerate(held):
            if prior.id == claim.id:
                held[position] = claim
                return
        held.append(claim)

    def id_by_lowered_name(self, db: Database, lowered: str) -> str | None:
        """What `db.entity_ids_by_lowered_name([lowered])` answers: an alias of the first row that has it, but a
        canonical name wins over any alias."""
        if self._lowered is None:
            lowered_ids: dict[str, str] = {}
            rows = self._load(db).values()
            for row in rows:
                for alias in row.aliases:
                    lowered_ids.setdefault(alias.lower(), row.id)
            for row in rows:
                lowered_ids[row.canonical_name.lower()] = row.id
            self._lowered = lowered_ids
        return self._lowered.get(lowered)

    def entity_written(self, entity: Any) -> None:
        """An entity the writers inserted or changed: its row, and its names in its type's index, as they are now."""
        self._lowered = None
        if self._rows is not None:
            old = self._rows.get(entity.id)
            if old is not None:
                self._unname(old)
            self._add(_names_row(entity))
        for key, index in self._types.items():
            if key != self._type_key(entity.entity_type):
                index.drop(entity.id)
        index = self._types.get(self._type_key(entity.entity_type))
        if index is not None:
            if entity.merged_into_id is None:
                index.put(_names_row(entity))
            else:
                index.drop(entity.id)

    def entity_removed(self, entity_id: str) -> None:
        self._lowered = None
        if self._rows is not None and entity_id in self._rows:
            self._unname(self._rows.pop(entity_id))
            del self._order[entity_id]
        for index in self._types.values():
            index.drop(entity_id)


def _type_index_from_db(db: Database, entity_type: Any) -> _TypeIndex:
    # Only the names of every same-type row: reading each whole (its mentions and all) cost a page most of its
    # time (#6236).
    return _TypeIndex(db.query_fields(KnowledgeEntity, _ROW_FIELDS, entity_type=entity_type))


def entities_of_type(db: Database, entity_type: Any) -> _TypeIndex:
    held = run_index()
    return held.of_type(db, entity_type) if held is not None else _type_index_from_db(db, entity_type)


def index_entity_written(entity: Any) -> None:
    """For a writer elsewhere in a run that changed an entity (renamed, merged away): the run's index follows."""
    held = run_index()
    if held is not None:
        held.entity_written(entity)


def save_indexed(db: Database, *rows: Any) -> None:
    """Save each entity or claim, and tell the run's index (a merge, split or curation change inside a run)."""
    for row in rows:
        db.save(row)
        if isinstance(row, KnowledgeClaim):
            index_claim_written(row)
        else:
            index_entity_written(row)


def index_claim_written(claim: Any) -> None:
    held = run_index()
    if held is not None:
        held.claim_written(claim)


def claims_of_document(db: Database, document_id: str) -> list:
    """What `db.query(KnowledgeClaim, source_document_id=document_id)` answers; one read a document in a run."""
    held = run_index()
    return held.claims_of(db, document_id) if held is not None else list(db.query(KnowledgeClaim, source_document_id=document_id))


def id_by_lowered_name(db: Database, lowered: str) -> str | None:
    """What `db.entity_ids_by_lowered_name([lowered]).get(lowered)` answers."""
    held = run_index()
    return held.id_by_lowered_name(db, lowered) if held is not None else db.entity_ids_by_lowered_name([lowered]).get(lowered)


def index_entity_removed(entity_id: str) -> None:
    held = run_index()
    if held is not None:
        held.entity_removed(entity_id)


def row_of(db: Database, entity_id: str) -> Any:
    """The entity as the run's index holds it (names, type, merge pointer, pages, curation state), else the row read
    from the database: either answers the attributes a lookup reads."""
    held = run_index()
    row = held.row(db, entity_id) if held is not None else None
    return row if row is not None else db.get(KnowledgeEntity, entity_id)


def first_named(db: Database, canonical_name: str, entity_type: Any = None) -> Any:
    """What `db.query(KnowledgeEntity, canonical_name=..., [entity_type=...])[0]` answers (merged-away rows included),
    or None."""
    held = run_index()
    if held is not None:
        return held.first_named(db, canonical_name, entity_type)
    where = {"canonical_name": canonical_name, **({"entity_type": entity_type} if entity_type is not None else {})}
    found = db.query(KnowledgeEntity, **where)
    return found[0] if found else None


def resolution_rules(db: Database) -> list:
    held = run_index()
    return held.resolution_rules(db) if held is not None else list(db.query(EntityResolutionRule))


def claim_suppression_rules(db: Database) -> list:
    held = run_index()
    return held.claim_suppression_rules(db) if held is not None else list(db.all(ClaimSuppressionRule))


def record_source_page(
    db: Database,
    entity: "KnowledgeEntity",
    source_document_id: Optional[str],
) -> None:
    """Append ``source_document_id`` to the entity's per-page scope (#1562).

    Idempotent: only persists when the id is truthy and not already present,
    so an existing entity accumulates each page it appears on without dupes.
    """
    if not source_document_id:
        return
    existing_ids = list(entity.source_document_ids or [])
    if source_document_id in existing_ids:
        return
    existing_ids.append(source_document_id)
    entity.source_document_ids = existing_ids
    db.save(entity)


def note_source_page(db: Database, row: Any, source_document_id: Optional[str]) -> None:
    """`record_source_page` for an entity known by its row: the entity is read and written only when the page is new
    to it, which is once a page, not once a mention."""
    if not source_document_id or source_document_id in (row.source_document_ids or []):
        return
    entity = row if isinstance(row, KnowledgeEntity) else db.get(KnowledgeEntity, row.id)
    record_source_page(db, entity, source_document_id)
    index_entity_written(entity)
