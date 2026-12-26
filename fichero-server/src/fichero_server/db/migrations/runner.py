"""Database migrations for schema upgrades with dry-run, rollback, and audit trail.

All migration functions are idempotent — safe to run multiple times.
Run via: PYTHONPATH=fichero-server/src python scripts/migrate_*.py

Migration Framework Features:
- Dry-run mode: Validate migrations without making changes
- Rollback support: Revert migrations with before/after state tracking
- Audit trail: Log all mutations for compliance and debugging
- Batch operations: Process large datasets in chunks
- Progress callbacks: Real-time progress reporting for long operations

Usage:
    from fichero_server.db.migrations.runner import MigrationRunner
    from fichero_server.db import Database

    db = Database(path)
    runner = MigrationRunner(db)

    # Dry-run to validate
    result = runner.migrate_claims_to_multi_source(dry_run=True)
    print(f"Would migrate {result.migrated} claims")

    # Execute with rollback capture
    result = runner.migrate_claims_to_multi_source(dry_run=False)
    print(f"Migrated {result.migrated} claims, audit_id={result.audit_id}")

    # Rollback if needed
    runner.rollback(result.audit_id)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from fichero_server.core.timeutil import utc_now
from enum import Enum
from typing import Callable, TypeVar
from uuid import uuid4

from pydantic import BaseModel, Field

from fichero_server.db import Database
from fichero_server.knowledge._common import parse_kwarg_repr
from fichero_server.loaders.rtf_text import (
    decode_bare_hex_in_word,
    decode_rtf_hex_escapes,
)
from fichero_server.models.anchors import AnchorSpace, SourceAnchor
from fichero_server.models.knowledge import (
    Annotation,
    AnnotationKind,
    KnowledgeClaim,
    KnowledgeEntity,
    KnowledgeClaimLink,
    ProvenanceKind,
    SourceType,
    MutationLog,
    MutationOperationType,
)
from fichero_server.models import Artifact, ContentRepresentation, Document, Rendition

logger = logging.getLogger(__name__)
T = TypeVar("T")


class MigrationRunRecord(BaseModel):
    """Persisted migration run summary for status lookups."""

    id: str = Field(description="Stable record id; matches run_id")
    run_id: str
    migration_name: str
    status: str
    migrated: int = 0
    skipped: int = 0
    failed: int = 0
    dry_run: bool = False
    audit_id: str | None = None
    error_message: str | None = None
    started_at: datetime
    completed_at: datetime | None = None
    details: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class MigrationStatus(str, Enum):
    """Status of a migration operation."""

    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    rolled_back = "rolled_back"


class MigrationType(str, Enum):
    """Type of migration operation."""

    schema = "schema"  # Schema changes
    data = "data"  # Data transformations
    backfill = "backfill"  # Fill missing derived data
    repair = "repair"  # Fix corrupted/incorrect data


@dataclass
class MigrationResult:
    """Result of a migration operation."""

    migration_name: str
    status: MigrationStatus
    migrated: int = 0
    skipped: int = 0
    failed: int = 0
    dry_run: bool = False
    audit_id: str | None = None
    error_message: str | None = None
    started_at: datetime = field(default_factory=utc_now)
    completed_at: datetime | None = None
    details: dict = field(default_factory=dict)

    @property
    def duration_ms(self) -> int | None:
        """Duration in milliseconds."""
        if self.completed_at:
            return int((self.completed_at - self.started_at).total_seconds() * 1000)
        return None

    def to_dict(self) -> dict:
        """Convert to dictionary for logging/serialization."""
        return {
            "migration_name": self.migration_name,
            "status": self.status.value,
            "migrated": self.migrated,
            "skipped": self.skipped,
            "failed": self.failed,
            "dry_run": self.dry_run,
            "audit_id": self.audit_id,
            "error_message": self.error_message,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat()
            if self.completed_at
            else None,
            "duration_ms": self.duration_ms,
            "details": self.details,
        }


@dataclass
class RollbackResult:
    """Result of a rollback operation."""

    audit_id: str
    status: MigrationStatus
    restored: int = 0
    failed: int = 0
    error_message: str | None = None
    started_at: datetime = field(default_factory=utc_now)
    completed_at: datetime | None = None


def _repair_escapes(value: str) -> str:
    """Both shapes of the #4666 corruption, in one pass.

    The backslash form is what RTF writes; the BARE form is what actually
    reached the knowledge graph, the backslash lost somewhere between the
    model's answer and the stored row. A repair that knew only the first
    walked past every real row in Daniel's library.

    AN RTF DOCUMENT IS LEFT ALONE. Caught on the first live run against the
    Caciques library: three artifacts ARE `{\\rtf...}` source, and decoding
    their escapes in place would have rewritten valid cp1252 markup into
    something no RTF reader can decode — repairing a display bug by corrupting
    the document behind it. Extraction converts RTF at READ time now, so the
    stored markup needs no repair and must not get one.
    """
    if value.lstrip().startswith("{\\rtf"):
        return value
    return decode_bare_hex_in_word(decode_rtf_hex_escapes(value))


class MigrationRunner:
    """Runner for database migrations with dry-run, rollback, and audit support."""

    def __init__(self, db: Database, agent_id: str = "migration_runner"):
        self.db = db
        self.agent_id = agent_id
        self._progress_callback: Callable[[str, int, int], None] | None = None
        # What this runner changed, row by row. The `migration.run` action records it as the
        # ActionAudit's `before`; nothing here is saved on its own (#7228).
        self.mutations: list[dict] = []

    def set_progress_callback(
        self, callback: Callable[[str, int, int], None] | None
    ) -> None:
        """Set callback for progress updates: (operation, current, total)."""
        self._progress_callback = callback

    def _report_progress(self, operation: str, current: int, total: int) -> None:
        """Report progress if callback is set."""
        if self._progress_callback:
            self._progress_callback(operation, current, total)

    def save_run_result(self, result: MigrationResult) -> str:
        """Persist a run summary so status lookups round-trip the returned run_id."""
        run_id = result.details.get("run_id") or result.audit_id
        if not run_id:
            raise ValueError("Migration result is missing a run_id")
        self.db.save(
            MigrationRunRecord(
                id=run_id,
                run_id=run_id,
                migration_name=result.migration_name,
                status=result.status.value,
                migrated=result.migrated,
                skipped=result.skipped,
                failed=result.failed,
                dry_run=result.dry_run,
                audit_id=result.audit_id,
                error_message=result.error_message,
                started_at=result.started_at,
                completed_at=result.completed_at,
                details=result.details,
            )
        )
        return run_id

    def _log_mutation(
        self,
        entity_type: str,
        entity_id: str,
        operation: MutationOperationType,
        before_state: dict | None = None,
        after_state: dict | None = None,
        changed_fields: list[str] | None = None,
        run_id: str | None = None,
    ) -> str:
        """Remember one row change in `self.mutations`, for the run's audit and for rollback."""
        mutation = {
            "id": uuid4().hex,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "operation": operation.value,
            "before_state": before_state,
            "after_state": after_state,
            "changed_fields": changed_fields,
            "run_id": run_id or f"migration_{uuid4().hex[:8]}",
            "created_at": utc_now().isoformat(),
        }
        self.mutations.append(mutation)
        return mutation["id"]

    def migrate_claims_to_multi_source(
        self,
        dry_run: bool = False,
        batch_size: int | None = None,
        limit: int | None = None,
    ) -> MigrationResult:
        """Migrate KnowledgeClaim records from single-source to multi-source schema.

        Idempotent: checks source_type to avoid double-migration.
        Only migrates claims where source_type is still the default (document) AND
        source_ids is empty.

        Args:
            dry_run: If True, only count what would be migrated without making changes
            batch_size: Process in batches (None = all at once)
            limit: Maximum number of claims to process (None = no limit)

        Returns:
            MigrationResult with counts and audit trail ID
        """
        result = MigrationResult(
            migration_name="migrate_claims_to_multi_source",
            status=MigrationStatus.running,
            dry_run=dry_run,
        )

        try:
            all_claims = self.db.all(KnowledgeClaim)
            run_id = f"migrate_{uuid4().hex[:8]}"
            processed = 0

            for claim in all_claims:
                if limit and processed >= limit:
                    break

                # Already migrated — skip
                if claim.source_type != SourceType.document or claim.source_ids:
                    result.skipped += 1
                    continue

                # Capture before state for rollback
                before_state = {
                    "source_ids": claim.source_ids.copy() if claim.source_ids else [],
                    "source_page_labels": (
                        claim.source_page_labels.copy()
                        if claim.source_page_labels
                        else []
                    ),
                }

                if not dry_run:
                    # Apply migration
                    claim.source_ids = [claim.source_document_id]
                    if not claim.source_page_labels and claim.source_page_label:
                        claim.source_page_labels = [claim.source_page_label]

                    # Save the claim
                    self.db.save(claim)

                    # Log mutation for rollback support
                    after_state = {
                        "source_ids": claim.source_ids.copy(),
                        "source_page_labels": claim.source_page_labels.copy(),
                    }
                    self._log_mutation(
                        entity_type="KnowledgeClaim",
                        entity_id=claim.id,
                        operation=MutationOperationType.update,
                        before_state=before_state,
                        after_state=after_state,
                        changed_fields=["source_ids", "source_page_labels"],
                        run_id=run_id,
                    )
                    if not result.audit_id:
                        result.audit_id = run_id

                result.migrated += 1
                processed += 1

                if batch_size and processed % batch_size == 0:
                    self._report_progress("migrate_claims", processed, len(all_claims))

            result.status = MigrationStatus.completed
            result.completed_at = utc_now()
            result.details = {"run_id": run_id, "total_claims": len(all_claims)}

            logger.info(
                f"Migration complete: {result.migrated} migrated, "
                f"{result.skipped} skipped"
            )

        except Exception as e:
            result.status = MigrationStatus.failed
            result.error_message = str(e)
            result.completed_at = utc_now()
            logger.error(f"Migration failed: {e}")
            raise

        return result

    def backfill_renditions_from_metadata(
        self,
        dry_run: bool = False,
        limit: int | None = None,
    ) -> MigrationResult:
        """Create Rendition rows for documents imported before the type existed.

        Sources, in order of preference:

        * ``metadata["images"]`` — the manifest importer's list of
          ``{role, source_path}``, which is where every Marshall page's
          renditions have been living as untyped metadata.
        * ``Document.path`` — the fallback for a plain import, which yields a
          single rendition. Its role is deliberately ``unknown`` rather than
          ``original``: nothing recorded what that file actually IS, and
          calling an enhanced scan "original" would be inventing provenance.
          ``unknown`` sorts last in RENDITION_ROLE_PREFERENCE and is visibly
          not a claim.

        Idempotent by ``(document_id, path)``: a document that already has a
        rendition for a path is skipped, so re-running cannot duplicate rows.

        Deliberately does NOT touch ``region_in_parent``. The old
        ``metadata["source_bbox"]`` is in PIXELS against an unrecorded frame,
        and converting it would require pixel dimensions nothing stored. A
        wrong region is worse than an absent one, so those stay absent and are
        counted in ``details["source_bbox_unconvertible"]`` for the
        re-anchoring pass to pick up.
        """
        result = MigrationResult(
            migration_name="backfill_renditions_from_metadata",
            status=MigrationStatus.running,
            dry_run=dry_run,
        )

        try:
            run_id = f"backfill_renditions_{uuid4().hex[:8]}"
            documents = self.db.all(Document)
            processed = 0
            from_images = 0
            from_path = 0
            unconvertible_bbox = 0

            for doc in documents:
                if limit and processed >= limit:
                    break

                metadata = doc.metadata or {}
                # KEEP. The 2026-08-23 dead-route sweep measured this as the
                # ONLY live reader of `metadata["source_bbox"]` — nothing has
                # written that key since the crop/split routes were converted.
                # It looks deletable and is not: it reads what PRE-RENAME
                # libraries already contain, which is exactly the
                # reimport-compat the no-backfill ruling depends on. Deleting
                # it would make an old library silently report zero
                # unconvertible boxes instead of counting them.
                if metadata.get("source_bbox"):
                    unconvertible_bbox += 1

                existing = {
                    r.path for r in self.db.query(Rendition, document_id=doc.id)
                }

                images = metadata.get("images")
                planned: list[tuple[str, str, bool]] = []
                if isinstance(images, list) and images:
                    preferred = metadata.get("preferred_image_role")
                    for image in images:
                        if not isinstance(image, dict):
                            continue
                        path = image.get("source_path") or image.get("path")
                        role = image.get("role")
                        if not path or not role:
                            continue
                        planned.append((str(role), str(path), role == preferred))
                elif doc.path:
                    planned.append(("unknown", str(doc.path), True))

                for role, path, is_primary in planned:
                    if path in existing:
                        result.skipped += 1
                        continue
                    if not dry_run:
                        rendition = Rendition(
                            document_id=doc.id,
                            role=role,
                            path=path,
                            is_primary=is_primary,
                            note="backfilled from pre-Rendition metadata",
                        )
                        self.db.save(rendition)
                        self._log_mutation(
                            entity_type="Rendition",
                            entity_id=rendition.id,
                            operation=MutationOperationType.create,
                            before_state=None,
                            after_state=rendition.model_dump(mode="json"),
                            changed_fields=["*"],
                            run_id=run_id,
                        )
                        if not result.audit_id:
                            result.audit_id = run_id
                    existing.add(path)
                    result.migrated += 1
                    if role == "unknown":
                        from_path += 1
                    else:
                        from_images += 1

                processed += 1

            result.status = MigrationStatus.completed
            result.completed_at = utc_now()
            result.details = {
                "run_id": run_id,
                "documents_scanned": len(documents),
                "from_metadata_images": from_images,
                "from_document_path": from_path,
                # Not converted on purpose — pixels against an unrecorded
                # frame. Counted so the re-anchoring pass knows the size of
                # the job rather than discovering it.
                "source_bbox_unconvertible": unconvertible_bbox,
            }
            logger.info(
                "backfill_renditions: %d created (%d from metadata.images, "
                "%d from path), %d skipped, %d documents carry an "
                "unconvertible pixel source_bbox%s",
                result.migrated, from_images, from_path, result.skipped,
                unconvertible_bbox, " [DRY RUN]" if dry_run else "",
            )

        except Exception as e:
            result.status = MigrationStatus.failed
            result.error_message = str(e)
            result.completed_at = utc_now()
            logger.error(f"backfill_renditions failed: {e}")
            raise

        return result

    def backfill_claim_source_metadata(
        self,
        dry_run: bool = False,
        batch_size: int | None = None,
    ) -> MigrationResult:
        """Backfill source_metadata for claims from their source documents.

        Populates claim.source_metadata from document metadata for claims
        that have a source_document_id but no source_metadata.

        Args:
            dry_run: If True, only count what would be backfilled
            batch_size: Process in batches (None = all at once)

        Returns:
            MigrationResult with counts and audit trail ID
        """
        result = MigrationResult(
            migration_name="backfill_claim_source_metadata",
            status=MigrationStatus.running,
            dry_run=dry_run,
        )

        try:
            all_claims = self.db.all(KnowledgeClaim)
            run_id = f"backfill_{uuid4().hex[:8]}"
            processed = 0

            for claim in all_claims:
                # Skip if already has source_metadata
                if claim.source_metadata is not None:
                    result.skipped += 1
                    continue

                # Get source document
                source_doc = self.db.get(Document, claim.source_document_id)
                if not source_doc or not source_doc.metadata:
                    result.skipped += 1
                    continue

                # Capture before state
                before_state = (
                    {"source_metadata": None}
                    if claim.source_metadata is None
                    else {"source_metadata": claim.source_metadata.model_dump()}
                )

                if not dry_run:
                    # Build source_metadata from document
                    from fichero_server.models.knowledge import SourceMetadata

                    doc_meta = source_doc.metadata
                    source_metadata = SourceMetadata(
                        title=doc_meta.get("title")
                        or (source_doc.name if source_doc else None),
                        date=doc_meta.get("date"),
                        publisher=doc_meta.get("publisher"),
                        rights=doc_meta.get("rights"),
                        language=doc_meta.get("language"),
                    )
                    claim.source_metadata = source_metadata
                    self.db.save(claim)

                    # Log mutation
                    after_state = {"source_metadata": source_metadata.model_dump()}
                    self._log_mutation(
                        entity_type="KnowledgeClaim",
                        entity_id=claim.id,
                        operation=MutationOperationType.update,
                        before_state=before_state,
                        after_state=after_state,
                        changed_fields=["source_metadata"],
                        run_id=run_id,
                    )
                    if not result.audit_id:
                        result.audit_id = run_id

                result.migrated += 1
                processed += 1

                if batch_size and processed % batch_size == 0:
                    self._report_progress(
                        "backfill_source_metadata", processed, len(all_claims)
                    )

            result.status = MigrationStatus.completed
            result.completed_at = utc_now()
            result.details = {"run_id": run_id, "total_claims": len(all_claims)}

            logger.info(
                f"Backfill complete: {result.migrated} updated, "
                f"{result.skipped} skipped"
            )

        except Exception as e:
            result.status = MigrationStatus.failed
            result.error_message = str(e)
            result.completed_at = utc_now()
            logger.error(f"Backfill failed: {e}")
            raise

        return result

    def repair_orphaned_claim_links(
        self,
        dry_run: bool = False,
    ) -> MigrationResult:
        """Repair claim links pointing to deleted claims.

        Identifies KnowledgeClaimLink records where either claim_id or
        related_claim_id points to a non-existent claim, and removes them.

        Args:
            dry_run: If True, only count what would be repaired

        Returns:
            MigrationResult with counts of removed links
        """
        result = MigrationResult(
            migration_name="repair_orphaned_claim_links",
            status=MigrationStatus.running,
            dry_run=dry_run,
        )

        try:
            all_links = self.db.all(KnowledgeClaimLink)
            all_claim_ids = {c.id for c in self.db.all(KnowledgeClaim)}
            run_id = f"repair_{uuid4().hex[:8]}"

            for link in all_links:
                claim_exists = link.claim_id in all_claim_ids
                related_exists = link.related_claim_id in all_claim_ids

                if claim_exists and related_exists:
                    result.skipped += 1
                    continue

                # Orphaned link
                if not dry_run:
                    # Log before deletion
                    self._log_mutation(
                        entity_type="KnowledgeClaimLink",
                        entity_id=link.id,
                        operation=MutationOperationType.delete,
                        before_state=link.model_dump(),
                        after_state=None,
                        changed_fields=["deleted"],
                        run_id=run_id,
                    )
                    self.db.delete(link)

                    if not result.audit_id:
                        result.audit_id = run_id

                result.migrated += 1

            result.status = MigrationStatus.completed
            result.completed_at = utc_now()
            result.details = {
                "run_id": run_id,
                "total_links": len(all_links),
                "orphaned_removed": result.migrated,
            }

            logger.info(f"Repair complete: {result.migrated} orphaned links removed")

        except Exception as e:
            result.status = MigrationStatus.failed
            result.error_message = str(e)
            result.completed_at = utc_now()
            logger.error(f"Repair failed: {e}")
            raise

        return result

    def repair_kg_svo_repr_leak(
        self,
        dry_run: bool = False,
    ) -> MigrationResult:
        """Repair KG rows where a leaked kwarg-repr was stored verbatim.

        Weaker / fallback LLMs sometimes echoed the prompt's kwarg example
        ("verb='X', object='Y'") back into a single field. Before
        ``extractors._normalize_kwarg_repr_fields`` caught it at write
        time (#1030), the literal repr composed into
        ``KnowledgeClaim.text``, ``predicate_verb``/``object_phrase``,
        ``metadata['verb'/'object']``, ``source_excerpt``, and
        ``KnowledgeEntity.description`` — rendering raw
        ``verb='...', object='...'`` in the inspector and KG viewer.

        For each polluted row this re-parses the repr, restores the
        structured SVO fields, recomposes a readable text/description,
        and clears the repr from ``source_excerpt`` (it was never a real
        verbatim quote). Detection uses ``kg._common.parse_kwarg_repr``,
        the same primitive the forward write-time guard uses.

        Idempotent: rows that no longer parse as a repr are skipped.

        Args:
            dry_run: If True, only count what would be repaired.

        Returns:
            MigrationResult with counts and audit trail ID.
        """
        result = MigrationResult(
            migration_name="repair_kg_svo_repr_leak",
            status=MigrationStatus.running,
            dry_run=dry_run,
        )
        try:
            run_id = f"repair_{uuid4().hex[:8]}"
            claims = self.db.all(KnowledgeClaim)
            entities = self.db.all(KnowledgeEntity)

            # Per-row try/except: a single bad row must not abort the
            # whole cleanup — the migration may persist a row mutation
            # *before* its audit-log row writes, so an abort on row N+1
            # would leave N's mutation un-audited and unrecoverable.
            # The failed counter + the logged id give operators what
            # they need to recover.
            claims_repaired = 0
            for claim in claims:
                try:
                    if self._repair_claim_svo_repr(claim, dry_run, run_id):
                        claims_repaired += 1
                        result.migrated += 1
                    else:
                        result.skipped += 1
                except Exception as row_err:
                    logger.error(
                        "SVO repr repair: claim %s failed — mutation may be "
                        "saved without an audit row: %s",
                        claim.id,
                        row_err,
                    )
                    result.failed += 1

            entities_repaired = 0
            for entity in entities:
                try:
                    if self._repair_entity_svo_repr(entity, dry_run, run_id):
                        entities_repaired += 1
                        result.migrated += 1
                    else:
                        result.skipped += 1
                except Exception as row_err:
                    logger.error(
                        "SVO repr repair: entity %s failed — mutation may be "
                        "saved without an audit row: %s",
                        entity.id,
                        row_err,
                    )
                    result.failed += 1

            result.status = MigrationStatus.completed
            result.completed_at = utc_now()
            if result.migrated and not dry_run:
                result.audit_id = run_id
            result.details = {
                "run_id": run_id,
                "total_claims": len(claims),
                "total_entities": len(entities),
                "claims_repaired": claims_repaired,
                "entities_repaired": entities_repaired,
            }

            logger.info(
                f"SVO repr repair complete: {claims_repaired} claims, "
                f"{entities_repaired} entities repaired, "
                f"{result.skipped} skipped"
            )

        except Exception as e:
            result.status = MigrationStatus.failed
            result.error_message = str(e)
            result.completed_at = utc_now()
            logger.error(f"SVO repr repair failed: {e}")
            raise

        return result

    def _repair_claim_svo_repr(
        self,
        claim: KnowledgeClaim,
        dry_run: bool,
        run_id: str,
    ) -> list[str]:
        """Repair leaked SVO repr in a single claim. Returns the list of
        changed field names (empty when nothing needs repair)."""
        meta = claim.metadata or {}
        parsed = (
            parse_kwarg_repr(claim.text)
            or parse_kwarg_repr(claim.predicate_verb or "")
            or parse_kwarg_repr(claim.object_phrase or "")
            or parse_kwarg_repr(str(meta.get("verb") or ""))
            or parse_kwarg_repr(str(meta.get("object") or ""))
            or parse_kwarg_repr(claim.source_excerpt or "")
        )
        if not parsed:
            return []

        verb = (parsed.get("verb") or "").strip()
        obj = (parsed.get("object") or "").strip()
        # A repr that yielded neither verb nor object carries no
        # recoverable SVO — leave the row for manual review rather than
        # blanking it.
        if not verb and not obj:
            return []

        new_predicate_verb = claim.predicate_verb
        if verb and (
            not claim.predicate_verb or parse_kwarg_repr(claim.predicate_verb)
        ):
            new_predicate_verb = verb

        new_object_phrase = claim.object_phrase
        if obj and (
            not claim.object_phrase or parse_kwarg_repr(claim.object_phrase)
        ):
            new_object_phrase = obj

        new_meta = dict(meta)
        if verb and (
            not new_meta.get("verb")
            or parse_kwarg_repr(str(new_meta.get("verb")))
        ):
            new_meta["verb"] = verb
        if obj and (
            not new_meta.get("object")
            or parse_kwarg_repr(str(new_meta.get("object")))
        ):
            new_meta["object"] = obj

        new_excerpt = claim.source_excerpt
        if claim.source_excerpt and parse_kwarg_repr(claim.source_excerpt):
            new_excerpt = None

        new_text = claim.text
        if parse_kwarg_repr(claim.text):
            predicate = f"{verb} {obj}".strip()
            # Date-style claims have no entity_ids and were composed
            # as "{stem}: {verb} {obj}." — mirror that shape on repair.
            is_date_claim = not claim.entity_ids and bool(
                new_meta.get("date_text") or new_meta.get("date_normalized")
            )
            if is_date_claim:
                stem = str(
                    new_meta.get("subject")
                    or new_meta.get("date_normalized")
                    or new_meta.get("date_text")
                    or ""
                ).strip()
                if stem and predicate:
                    new_text = f"{stem}: {predicate}."
                else:
                    new_text = stem or predicate
            else:
                subject = str(
                    claim.subject_canonical or new_meta.get("subject") or ""
                ).strip()
                if subject and predicate:
                    # Deliberately NOT routed through
                    # knowledge._common.render_statement (#4172): a migration
                    # must keep producing byte-identical output forever, so it
                    # cannot follow a helper whose ordering is meant to change
                    # for VSO/SOV languages. Frozen on purpose.
                    new_text = f"{subject} {predicate}."
                else:
                    new_text = subject or predicate

        changed: list[str] = []
        if new_text != claim.text:
            changed.append("text")
        if new_predicate_verb != claim.predicate_verb:
            changed.append("predicate_verb")
        if new_object_phrase != claim.object_phrase:
            changed.append("object_phrase")
        if new_meta != meta:
            changed.append("metadata")
        if new_excerpt != claim.source_excerpt:
            changed.append("source_excerpt")

        if not changed or dry_run:
            return changed

        before_state = {
            "text": claim.text,
            "predicate_verb": claim.predicate_verb,
            "object_phrase": claim.object_phrase,
            "source_excerpt": claim.source_excerpt,
            "metadata": dict(meta),
        }
        claim.text = new_text
        claim.predicate_verb = new_predicate_verb
        claim.object_phrase = new_object_phrase
        claim.metadata = new_meta
        claim.source_excerpt = new_excerpt
        self.db.save(claim)
        logger.info(
            "SVO repr repair: claim %s fields %s rewritten",
            claim.id,
            ",".join(changed),
        )
        self._log_mutation(
            entity_type="KnowledgeClaim",
            entity_id=claim.id,
            operation=MutationOperationType.update,
            before_state=before_state,
            after_state={
                "text": claim.text,
                "predicate_verb": claim.predicate_verb,
                "object_phrase": claim.object_phrase,
                "source_excerpt": claim.source_excerpt,
                "metadata": dict(claim.metadata or {}),
            },
            changed_fields=changed,
            run_id=run_id,
        )
        return changed

    def _repair_entity_svo_repr(
        self,
        entity: KnowledgeEntity,
        dry_run: bool,
        run_id: str,
    ) -> list[str]:
        """Repair leaked SVO repr in a single entity's description."""
        if not entity.description:
            return []
        parsed = parse_kwarg_repr(entity.description)
        if not parsed:
            return []
        verb = (parsed.get("verb") or "").strip()
        obj = (parsed.get("object") or "").strip()
        # Mirror the claim-side guard: a repr that parsed but yielded
        # neither verb nor object has no recoverable SVO. Leave the row
        # for manual review rather than blanking the description.
        if not verb and not obj:
            return []
        new_description = f"{verb} {obj}".strip()
        if not new_description or new_description == entity.description:
            return []
        if dry_run:
            return ["description"]
        before_state = {"description": entity.description}
        entity.description = new_description
        self.db.save(entity)
        self._log_mutation(
            entity_type="KnowledgeEntity",
            entity_id=entity.id,
            operation=MutationOperationType.update,
            before_state=before_state,
            after_state={"description": entity.description},
            changed_fields=["description"],
            run_id=run_id,
        )
        logger.info(
            "SVO repr repair: entity %s description rewritten", entity.id
        )
        return ["description"]

    def run_command(
        self, command: str, dry_run: bool = False,
        batch_size: int | None = None, limit: int | None = None,
    ) -> MigrationResult:
        """Run one named migration; the one place a command name becomes a call."""
        if command == "migrate_claims_to_multi_source":
            return self.migrate_claims_to_multi_source(dry_run=dry_run, batch_size=batch_size, limit=limit)
        if command == "backfill_claim_source_metadata":
            return self.backfill_claim_source_metadata(dry_run=dry_run, batch_size=batch_size)
        if command == "repair_orphaned_claim_links":
            return self.repair_orphaned_claim_links(dry_run=dry_run)
        if command == "repair_kg_svo_repr_leak":
            return self.repair_kg_svo_repr_leak(dry_run=dry_run)
        if command == "repair_rtf_escapes":
            return self.repair_rtf_escapes(dry_run=dry_run, limit=limit)
        if command == "move_catalogue_narratives_to_descriptions":
            return self.move_catalogue_narratives_to_descriptions(dry_run=dry_run, **({"batch_size": batch_size} if batch_size else {}))
        if command == "anchor_page_only_claims":
            from fichero_server.db.migrations.page_only_claims import anchor_page_only_claims
            return anchor_page_only_claims(self, dry_run=dry_run)
        raise ValueError(f"Unknown migration command: {command}")

    def _run_mutations(self, run_id: str) -> list[dict]:
        """The row changes of a run: the `migration.run` audit's `before`, else rows an older build kept in MutationLog."""
        from fichero_server.models import ActionAudit

        for audit in self.db.query_json_list_intersects(ActionAudit, "target_ids", [run_id]):
            if audit.action_name == "migration.run" and audit.before:
                return list(audit.before.get("mutations", []))
        return [m.model_dump(mode="json") for m in self.db.query(MutationLog, run_id=run_id)]

    def _was_rolled_back(self, run_id: str) -> bool:
        from fichero_server.models import ActionAudit

        return any(
            a.action_name == "migration.rollback"
            for a in self.db.query_json_list_intersects(ActionAudit, "target_ids", [run_id])
        )

    def rollback(self, run_id: str) -> RollbackResult:
        """Rollback the mutations of a migration run, newest first, restoring each row to its before_state.

        Does not record that it ran: the `migration.rollback` action's audit is that record.
        """
        result = RollbackResult(audit_id=run_id, status=MigrationStatus.running)

        mutations = self._run_mutations(run_id)
        if not mutations:
            result.status = MigrationStatus.failed
            result.error_message = f"No mutations found for run_id: {run_id}"
            return result

        mutations.sort(key=lambda m: m["created_at"], reverse=True)
        for mutation in mutations:
            try:
                if mutation["operation"] == MutationOperationType.create.value:
                    self._rollback_create(mutation)
                elif mutation["operation"] == MutationOperationType.update.value:
                    self._rollback_update(mutation)
                elif mutation["operation"] == MutationOperationType.delete.value:
                    self._rollback_delete(mutation)
                result.restored += 1
            except Exception as e:
                logger.error(f"Failed to rollback mutation {mutation['id']}: {e}")
                result.failed += 1

        result.status = MigrationStatus.rolled_back
        result.completed_at = utc_now()
        logger.info(f"Rollback complete: {result.restored} restored, {result.failed} failed")
        return result

    def _rollback_create(self, mutation: dict) -> None:
        """Rollback a create operation by deleting the entity."""
        model_cls = self._get_model_class(mutation["entity_type"])
        if model_cls:
            entity = self.db.get(model_cls, mutation["entity_id"])
            if entity:
                self.db.delete(entity)

    def _rollback_update(self, mutation: dict) -> None:
        """Rollback an update operation by restoring before_state."""
        if not mutation["before_state"]:
            return

        model_cls = self._get_model_class(mutation["entity_type"])
        if not model_cls:
            return

        entity = self.db.get(model_cls, mutation["entity_id"])
        if not entity:
            return

        for field_name, value in mutation["before_state"].items():
            if hasattr(entity, field_name):
                setattr(entity, field_name, value)

        self.db.save(entity)

    def _rollback_delete(self, mutation: dict) -> None:
        """Rollback a delete operation by recreating the entity."""
        if not mutation["before_state"]:
            return

        model_cls = self._get_model_class(mutation["entity_type"])
        if not model_cls:
            return

        self.db.save(model_cls(**mutation["before_state"]))

    def _get_model_class(self, entity_type: str) -> type | None:
        """Get model class from entity type name."""
        model_map = {
            "KnowledgeClaim": KnowledgeClaim,
            "KnowledgeEntity": KnowledgeEntity,
            "KnowledgeClaimLink": KnowledgeClaimLink,
            "Document": Document,
            "ContentRepresentation": ContentRepresentation,
        }
        return model_map.get(entity_type)

    def move_catalogue_narratives_to_descriptions(
        self, dry_run: bool = False, batch_size: int = 200
    ) -> MigrationResult:
        """Move a catalogue narrative an earlier run wrote over a document's text into a
        ``description`` reading (#5599, ruled 2026-10-08,
        `source.extract.catalogue-never-overwrites-text`).

        Before #5599 the catalogue wrote its narrative into the target's ``page_content``. The
        rule, per document whose text is EXACTLY (strip-equal) the content of one of its own
        ``catalogue.narrative`` artifacts:

        - a text a person saved (``page_content_user_edited_at``) is never touched -- left, reported;
        - otherwise the narrative becomes a machine ``description`` reading derived from that
          artifact, under the catalogue's run (or this migration's run when the artifact names
          none) -- unless a live description reading already holds that text;
        - a folder or group's text is then cleared (what it held before cannot be recovered: the
          old write kept no copy); a file's or page's text is LEFT and reported, because a file's
          text is its own transcription and a person has to decide what goes back there.

        A text that differs from the artifact at all is a person's and is never read here.
        Idempotent: a cleared folder no longer matches, and a left file already has its reading,
        so a second run changes nothing. One SQL pass over the narrative artifacts (one per
        catalogued target, never the whole document table), written in batches, one transaction
        per batch; every change is in the run's ``migration.run`` audit under one run id, so ``rollback`` reverts it.
        """
        result = MigrationResult(
            migration_name="move_catalogue_narratives_to_descriptions",
            status=MigrationStatus.running,
            dry_run=dry_run,
        )
        run_id = f"catalogue_narrative_{uuid4().hex[:8]}"
        moved: list[str] = []
        files_left: list[str] = []
        edited_left: list[str] = []
        try:
            candidates = self._catalogue_narrative_candidates()
            existing = self._live_description_texts([c["document_id"] for c in candidates])
            for start in range(0, len(candidates), batch_size):
                batch = candidates[start : start + batch_size]
                if dry_run:
                    for c in batch:
                        self._classify_narrative_candidate(c, moved, files_left, edited_left)
                    continue
                with self.db.transaction():
                    for c in batch:
                        self._move_one_catalogue_narrative(
                            c, existing, run_id, result, moved, files_left, edited_left
                        )
            result.migrated = len(moved)
            result.skipped = len(files_left) + len(edited_left)
            result.status = MigrationStatus.completed
            result.completed_at = utc_now()
            result.details.update({
                "run_id": run_id,
                "moved_document_ids": moved,
                "left_file_document_ids": files_left,
                "left_person_edited_document_ids": edited_left,
                "readings_made": result.details.get("readings_made", 0),
            })
            if not dry_run and result.audit_id:
                self.save_run_result(result)
            return result
        except Exception as exc:  # noqa: BLE001 - migration boundary
            result.status = MigrationStatus.failed
            result.error_message = str(exc)
            result.completed_at = utc_now()
            logger.exception("move_catalogue_narratives_to_descriptions failed")
            return result

    def _catalogue_narrative_candidates(self) -> list[dict]:
        """Every document whose text is strip-equal to one of its own catalogue.narrative
        artifacts, newest matching artifact per document. The SQL reads only the narrative
        artifacts and the documents they hang on; the strip-compare is Python's ``str.strip``
        (DuckDB's ``trim`` strips spaces only, and a markdown narrative ends in a newline)."""
        tables = {
            row[0]
            for row in self.db.execute_fetchall(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_name IN ('documents', 'artifacts')"
            )
        }
        if tables != {"documents", "artifacts"}:
            return []
        rows = self.db.execute_fetchall(
            """
            SELECT d.id, d.doc_type, d.page_content,
                   json_extract_string(d.metadata, '$.page_content_user_edited_at'),
                   a.id, a.content, a.run_id
              FROM artifacts a
              JOIN documents d ON d.id = a.document_id
             WHERE a.artifact_type = 'catalogue.narrative'
               AND d.page_content IS NOT NULL
               -- a folder whose content the Catalogue STAGE wrote on purpose is not the old workflow's leftover (#6131)
               AND json_extract_string(d.metadata, '$.catalogue_content_from') IS NULL
             ORDER BY d.id, a.created_at DESC
            """
        )
        found: dict[str, dict] = {}
        for doc_id, doc_type, text, edited_at, art_id, art_content, art_run in rows:
            if doc_id in found:
                continue
            stripped = (text or "").strip()
            if not stripped or stripped != (art_content or "").strip():
                continue
            found[doc_id] = {
                "document_id": doc_id,
                "doc_type": doc_type,
                "text": stripped,
                "person_edited": bool(edited_at),
                "artifact_id": art_id,
                "artifact_run_id": art_run,
            }
        return list(found.values())

    def _live_description_texts(self, document_ids: list[str]) -> dict[str, set[str]]:
        """The stripped text of every live description reading on these documents."""
        if not document_ids:
            return {}
        exists = self.db.execute_fetchone(
            "SELECT COUNT(*) FROM information_schema.tables "
            "WHERE table_name = 'contentrepresentations'"
        )[0]
        if not exists:
            return {}
        texts: dict[str, set[str]] = {}
        for start in range(0, len(document_ids), 1000):
            chunk = document_ids[start : start + 1000]
            rows = self.db.execute_fetchall(
                "SELECT document_id, content FROM contentrepresentations "
                "WHERE kind = 'description' AND retracted_at IS NULL "
                "AND document_id IN (SELECT unnest(?))",
                [chunk],
            )
            for doc_id, content in rows:
                texts.setdefault(doc_id, set()).add((content or "").strip())
        return texts

    @staticmethod
    def _is_container(doc_type: str | None) -> bool:
        return doc_type in ("folder", "group")

    @staticmethod
    def _narrative_needs_reading(c: dict, existing: dict[str, set[str]]) -> bool:
        """A narrative text no live description reading of its document holds yet."""
        return c["text"] not in existing.get(c["document_id"], set())

    def _narrative_needs_work(self, c: dict, existing: dict[str, set[str]]) -> bool:
        """The migration changes something for this candidate: a folder's text moves, or a reading is made."""
        return not c["person_edited"] and (
            self._is_container(c["doc_type"]) or self._narrative_needs_reading(c, existing)
        )

    def _classify_narrative_candidate(
        self, c: dict, moved: list[str], files_left: list[str], edited_left: list[str]
    ) -> str:
        if c["person_edited"]:
            edited_left.append(c["document_id"])
            return "edited"
        if self._is_container(c["doc_type"]):
            moved.append(c["document_id"])
            return "moved"
        files_left.append(c["document_id"])
        return "file"

    def _move_one_catalogue_narrative(
        self,
        c: dict,
        existing: dict[str, set[str]],
        run_id: str,
        result: MigrationResult,
        moved: list[str],
        files_left: list[str],
        edited_left: list[str],
    ) -> None:
        outcome = self._classify_narrative_candidate(c, moved, files_left, edited_left)
        if outcome == "edited":
            return
        doc_id = c["document_id"]
        if self._narrative_needs_reading(c, existing):
            reading = ContentRepresentation(
                document_id=doc_id,
                kind="description",
                content=c["text"],
                source_anchor=SourceAnchor(document_id=doc_id),
                derived_from_artifact_id=c["artifact_id"],
                producer_run_id=c["artifact_run_id"] or run_id,
                provenance_kind=ProvenanceKind.workflow,
                created_by="system",
            )
            self.db.save(reading)
            existing.setdefault(doc_id, set()).add(c["text"])
            self._log_mutation(
                entity_type="ContentRepresentation",
                entity_id=reading.id,
                operation=MutationOperationType.create,
                after_state={
                    "document_id": doc_id,
                    "kind": "description",
                    "derived_from_artifact_id": c["artifact_id"],
                },
                run_id=run_id,
            )
            result.details["readings_made"] = result.details.get("readings_made", 0) + 1
            result.audit_id = run_id
        if outcome != "moved":
            return
        doc = self.db.get(Document, doc_id)
        if doc is None:
            return
        before = doc.page_content
        doc.page_content = None
        doc.updated_at = utc_now()
        self.db.save(doc)
        self._log_mutation(
            entity_type="Document",
            entity_id=doc_id,
            operation=MutationOperationType.update,
            before_state={"page_content": before},
            after_state={"page_content": None},
            changed_fields=["page_content"],
            run_id=run_id,
        )
        result.audit_id = run_id

    def get_migration_status(self, run_id: str) -> dict | None:
        """Get status of a migration run from its audit logs."""
        records = self.db.query(MigrationRunRecord, run_id=run_id)
        run_records = [record for record in records if isinstance(record, MigrationRunRecord)]
        if run_records:
            summary = run_records[0].model_dump()
            if self._was_rolled_back(run_id):
                summary["status"] = MigrationStatus.rolled_back.value
            return summary

        mutations = self._run_mutations(run_id)
        if not mutations:
            return None

        reversed_ = self._was_rolled_back(run_id) or all(m.get("reversal_id") for m in mutations)
        status = MigrationStatus.rolled_back.value if reversed_ else MigrationStatus.completed.value
        created = [m["created_at"] for m in mutations]
        return {
            "run_id": run_id,
            "status": status,
            "total_mutations": len(mutations),
            "entity_types": list({m["entity_type"] for m in mutations}),
            "created_at": min(created),
            "last_mutation": max(created),
        }

    def validate_migration_safety(
        self, migration_name: str, sample_size: int = 100
    ) -> dict:
        """Validate migration safety on a sample of data.

        Returns validation report with warnings and errors.
        """
        validation = {
            "migration_name": migration_name,
            "sample_size": sample_size,
            "warnings": [],
            "errors": [],
            "can_run": True,
        }

        if migration_name == "migrate_claims_to_multi_source":
            claims = self.db.all(KnowledgeClaim)[:sample_size]
            for claim in claims:
                if claim.source_type != SourceType.document:
                    continue
                if not claim.source_document_id:
                    validation["errors"].append(
                        f"Claim {claim.id} has no source_document_id"
                    )
                    validation["can_run"] = False

        return validation

    def migrate_legacy_notes_to_annotations(
        self,
        dry_run: bool = False,
        limit: int | None = None,
    ) -> MigrationResult:
        """Fold the old ``models.Note`` rows into ``Annotation(kind=note)``.

        THE COLLISION THIS ENDS. Two different classes were both named ``Note``
        and the table name is derived as "lowercase + s", so BOTH claimed the
        table ``notes``:

            models.Note            target_type / target_id / content / bbox
            knowledge.Note         title / body / linked_document_ids / ...

        They are not the same object and both were reachable. Measured
        2026-08-23: reading a real note through ``models.Note`` raises a
        ValidationError, because a ``knowledge.Note`` row has no
        ``target_type``. That is not theoretical — ``routes/library/links.py``
        used ``models.Note`` to validate that a note exists before linking to
        it, so linking to a note could not succeed.

        WHAT THIS ACTUALLY MOVES. Nothing constructs ``models.Note`` anywhere
        in the codebase, so a current library has no rows of that shape. Old
        builds could have written some, and the columns survive on the shared
        table, so rows are identified by ``target_type IS NOT NULL`` rather
        than assumed absent. On most libraries this is a no-op that says so.

        Idempotent by construction: a converted row is DELETED from ``notes``
        and its id is reused for the Annotation, so a second run finds nothing
        and an interrupted run resumes cleanly. Re-running cannot duplicate.
        """
        result = MigrationResult(
            migration_name="migrate_legacy_notes_to_annotations",
            status=MigrationStatus.running,
            dry_run=dry_run,
        )

        try:
            # A library that never had a `notes` table at all — PRAGMA raises a
            # CatalogException rather than returning empty, which would report
            # this migration as FAILED when the honest answer is "completed,
            # nothing to do". A no-op must not look like a fault.
            table_exists = self.db.execute_fetchone(
                "SELECT count(*) FROM information_schema.tables "
                "WHERE table_name = 'notes'"
            )[0]
            if not table_exists:
                result.status = MigrationStatus.completed
                result.completed_at = utc_now()
                result.details["reason"] = "no notes table in this library"
                return result

            columns = {
                row[1]
                for row in self.db.execute_fetchall("PRAGMA table_info('notes')")
            }
            if "target_type" not in columns:
                # The legacy columns were never created here, so there is
                # nothing of that shape to find. Reported explicitly rather
                # than as a silent zero.
                result.status = MigrationStatus.completed
                result.completed_at = utc_now()
                result.details["reason"] = "no legacy target_type column on notes"
                return result

            sql = (
                "SELECT id, target_type, target_id, content, note_type, bbox, "
                "created_at, updated_at FROM notes WHERE target_type IS NOT NULL"
            )
            if limit:
                sql += f" LIMIT {int(limit)}"
            rows = self.db.execute_fetchall(sql)

            for row in rows:
                (
                    note_id, target_type, target_id, content,
                    note_type, bbox, created_at, updated_at,
                ) = row
                try:
                    if (target_type or "").lower() != "document":
                        # An Artifact-targeted note has no home on Annotation,
                        # which anchors to documents. Skipped and COUNTED, never
                        # re-pointed at a document it was not about.
                        result.skipped += 1
                        result.details.setdefault("skipped_targets", []).append(
                            f"{note_id}:{target_type}"
                        )
                        continue

                    anchor = None
                    if bbox and len(bbox) == 4:
                        # The old field was documented as PIXEL ints, so it is
                        # recorded as pixel space rather than silently read as
                        # fractions — the defect this program removed.
                        anchor = SourceAnchor(
                            document_id=str(target_id),
                            rect=[float(v) for v in bbox],
                            space=AnchorSpace.pixel,
                        )

                    annotation = Annotation(
                        id=note_id,
                        document_id=str(target_id),
                        kind=AnnotationKind.note,
                        text=content,
                        anchor=anchor,
                        # `note_type` had values AnnotationKind has no member
                        # for (question, flag, correction). Kept verbatim
                        # rather than flattened onto the nearest kind, which
                        # would silently reclassify a correction as a comment.
                        metadata={"legacy_note_type": note_type} if note_type else {},
                    )
                    if created_at:
                        annotation.created_at = created_at
                    if updated_at:
                        annotation.updated_at = updated_at

                    if not dry_run:
                        self.db.execute(
                            "DELETE FROM notes WHERE id = ?", [note_id]
                        )
                        self.db.save(annotation)
                        self._log_mutation(
                            entity_type="notes",
                            entity_id=note_id,
                            operation=MutationOperationType.delete,
                            before_state={
                                "target_type": target_type,
                                "target_id": target_id,
                                "content": content,
                                "note_type": note_type,
                            },
                            after_state={"folded_into_annotation": note_id},
                        )
                    result.migrated += 1
                except Exception as exc:  # noqa: BLE001 - per-row isolation
                    result.failed += 1
                    result.details.setdefault("failures", []).append(
                        f"{note_id}: {exc}"
                    )
                    logger.warning("legacy note %s could not be folded: %s", note_id, exc)

            result.status = MigrationStatus.completed
            result.completed_at = utc_now()
            if not rows:
                result.details["reason"] = "no legacy models.Note rows present"
            return result
        except Exception as exc:  # noqa: BLE001 - migration boundary
            result.status = MigrationStatus.failed
            result.error_message = str(exc)
            result.completed_at = utc_now()
            logger.exception("migrate_legacy_notes_to_annotations failed")
            return result


    def repair_rtf_escapes(
        self,
        dry_run: bool = False,
        limit: int | None = None,
    ) -> MigrationResult:
        """Decode RTF hex escapes left in existing KG rows and artifacts (#4666).

        WHAT WENT WRONG. A transcription edited in the app is stored as inline
        RTF source whenever the user applied any formatting — that is
        ``ArtifactRichTextCodec``'s storage contract, and the reader strips the
        markup at display time so nobody sees it. Extraction did not strip it:
        it read the same field raw and handed ``\\'f1`` to the model, which
        echoed the escape back. The knowledge graph then recorded
        "se\\'f1or" as the archive's own word for "señor", in claim text,
        object phrases, subjects, and quotes alike.

        The extraction boundary now converts to prose, so no NEW row can carry
        an escape. This repairs the rows already written.

        IDEMPOTENT BY CONSTRUCTION: the repair is "decode any ``\\'XX``
        sequence", and decoded text contains none, so a second run finds
        nothing to do and says so. Nothing is deleted; every change is logged
        to the mutation trail with its before-state, so a row can be restored.

        A byte that does not decode is LEFT AS IT IS rather than replaced —
        showing an escape is bad, silently substituting the wrong character
        for a manuscript's word is worse.
        """
        result = MigrationResult(
            migration_name="repair_rtf_escapes",
            status=MigrationStatus.running,
            dry_run=dry_run,
        )

        # Which text fields on which models can hold a transcription's words.
        targets: list[tuple[type, tuple[str, ...]]] = [
            (
                KnowledgeClaim,
                (
                    "text",
                    "subject_canonical",
                    "predicate_verb",
                    "object_phrase",
                    "svo_subject",
                    "svo_object",
                    "source_excerpt",
                ),
            ),
            (KnowledgeEntity, ("canonical_name", "description")),
            (Artifact, ("content",)),
        ]

        try:
            run_id = f"repair_rtf_{uuid4().hex[:8]}"
            processed = 0

            for model, fields in targets:
                for row in self.db.all(model):
                    if limit and processed >= limit:
                        break
                    processed += 1

                    before: dict[str, str | None] = {}
                    after: dict[str, str | None] = {}
                    for field_name in fields:
                        value = getattr(row, field_name, None)
                        if not isinstance(value, str) or "'" not in value:
                            continue
                        repaired = _repair_escapes(value)
                        if repaired != value:
                            before[field_name] = value
                            after[field_name] = repaired

                    # `metadata` holds the verbatim quote (`source_text`) and
                    # the date strings; a dict field needs its own walk.
                    metadata = getattr(row, "metadata", None)
                    if isinstance(metadata, dict):
                        repaired_meta = {
                            key: (
                                _repair_escapes(val) if isinstance(val, str) else val
                            )
                            for key, val in metadata.items()
                        }
                        if repaired_meta != metadata:
                            before["metadata"] = dict(metadata)
                            after["metadata"] = repaired_meta

                    if not after:
                        result.skipped += 1
                        continue

                    if dry_run:
                        result.migrated += 1
                        continue

                    for field_name, value in after.items():
                        setattr(row, field_name, value)
                    self.db.save(row)
                    self._log_mutation(
                        entity_type=model.__name__,
                        entity_id=row.id,
                        operation=MutationOperationType.update,
                        before_state=before,
                        after_state=after,
                        changed_fields=sorted(after),
                        run_id=run_id,
                    )
                    if not result.audit_id:
                        result.audit_id = run_id
                    result.migrated += 1

            result.status = MigrationStatus.completed
            result.completed_at = utc_now()
            result.details["run_id"] = run_id
            if not result.migrated:
                result.details["reason"] = "no RTF escapes found in stored rows"
            return result
        except Exception as exc:  # noqa: BLE001 - migration boundary
            result.status = MigrationStatus.failed
            result.error_message = str(exc)
            result.completed_at = utc_now()
            logger.exception("repair_rtf_escapes failed")
            return result



# Legacy standalone migration function for backward compatibility
def migrate_claims_to_multi_source(
    db: Database, dry_run: bool = False
) -> tuple[int, int]:
    """Migrate KnowledgeClaim records from single-source to multi-source schema.

    Legacy function for backward compatibility.
    Use MigrationRunner for new code.

    Returns (migrated_count, skipped_count).
    """
    runner = MigrationRunner(db)
    result = runner.migrate_claims_to_multi_source(dry_run=dry_run)
    return result.migrated, result.skipped


def move_catalogue_narratives_on_open(db: Database) -> dict | None:
    """Run `move_catalogue_narratives_to_descriptions` when a project opens, as the `migration.run`
    action (one audit row), and say in the engine log what it did: how many texts it moved, and
    how many it left and why. Quiet when there is nothing to report. A failure is logged and the
    project still opens. Returns the run's result dict, or None when no text would be moved or read (no run, no audit)."""
    from pathlib import Path

    from fichero_server.actions.registry import ActionContext, registry
    from fichero_server.api.routes.system import migrations as _registers_migration_actions  # noqa: F401

    runner = MigrationRunner(db)
    candidates = runner._catalogue_narrative_candidates()
    existing = runner._live_description_texts([c["document_id"] for c in candidates])
    # A text a person saved, and a file whose description reading exists, are left: no run.
    if not any(runner._narrative_needs_work(c, existing) for c in candidates):
        return None
    ctx = ActionContext(actor="system", library_path=str(Path(db.path).parent), is_bootstrap=True)
    result = registry.invoke(
        db, "migration.run", {"command": "move_catalogue_narratives_to_descriptions"}, ctx
    ).result
    details = result["details"]
    if result["status"] == MigrationStatus.failed.value:
        logger.error("Catalogue narrative migration failed: %s", result["error_message"])
        return result
    files_left = details.get("left_file_document_ids", [])
    edited_left = details.get("left_person_edited_document_ids", [])
    if result["migrated"] or details.get("readings_made") or files_left or edited_left:
        logger.info(
            "Catalogue narrative migration (#5599, run %s): moved %d folder text(s) into a "
            "description reading and cleared them; made %d description reading(s); left %d "
            "file(s) whose text is the narrative (a file's text is its own transcription and "
            "what it held before cannot be recovered): %s; left %d text(s) a person saved: %s",
            details.get("run_id"), result["migrated"], details.get("readings_made", 0),
            len(files_left), files_left[:20], len(edited_left), edited_left[:20],
        )
    return result
