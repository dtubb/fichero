"""API routes for knowledge migration operations.

Provides endpoints for:
- Running migrations with dry-run support
- Checking migration status
- Rolling back migrations
- Validating migration safety
"""

from __future__ import annotations

import json
from datetime import datetime
from enum import Enum
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from fichero_server.db import Database

from fichero_server.api.library_header import require_library_path
from fichero_server.actions.registry import ActionContext, ChangeSpec, action, registry
from fichero_server.api.auth import action_context
from fichero_server.api.main import get_library_database, get_library_database_for_write, owner_check
from fichero_server.db.migrations.runner import MigrationResult, MigrationRunner, MigrationStatus
from fichero_server.core.off_loop import off_loop
from fichero_server.core.timeutil import utc_now

# No own prefix: main.py already mounts this router at /api/migrations — the
# doubled /api/migrations/migrations segment was a mount+prefix stutter
# (fixed in the 2026-07-27 endpoint cleanup).
router = APIRouter(tags=["migrations"])


# =============================================================================
# Request/Response Models
# =============================================================================


class MigrationCommand(str, Enum):
    """Available migration commands."""

    migrate_claims_to_multi_source = "migrate_claims_to_multi_source"
    backfill_claim_source_metadata = "backfill_claim_source_metadata"
    repair_orphaned_claim_links = "repair_orphaned_claim_links"
    repair_kg_svo_repr_leak = "repair_kg_svo_repr_leak"
    repair_rtf_escapes = "repair_rtf_escapes"
    anchor_page_only_claims = "anchor_page_only_claims"


class MigrationRunRequest(BaseModel):
    """Request to run a migration."""

    command: MigrationCommand
    dry_run: bool = Field(default=False, description="Validate without making changes")
    batch_size: int | None = Field(default=None, ge=1, description="Process in batches")
    limit: int | None = Field(
        default=None, ge=1, description="Maximum items to process"
    )


class MigrationStatusResponse(BaseModel):
    """Status of a migration run."""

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
    duration_ms: int | None = None
    details: dict = Field(default_factory=dict)


class MigrationStatusQuery(BaseModel):
    """Request to query migration status."""

    run_id: str = Field(description="Migration run ID from previous run")


class RollbackRequest(BaseModel):
    """Request to rollback a migration."""

    run_id: str = Field(description="Migration run ID to rollback")


class RollbackResponse(BaseModel):
    """Response from rollback operation."""

    audit_id: str
    status: str
    restored: int = 0
    failed: int = 0
    error_message: str | None = None
    started_at: datetime
    completed_at: datetime | None = None


class MigrationValidationRequest(BaseModel):
    """Request to validate migration safety."""

    command: MigrationCommand
    sample_size: int = Field(default=100, ge=1, le=1000)


class MigrationValidationResponse(BaseModel):
    """Validation result for a migration."""

    migration_name: str
    sample_size: int
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    can_run: bool = True


class MigrationInfo(BaseModel):
    """Information about an available migration."""

    name: str
    description: str
    type: str
    idempotent: bool = True


class MigrationListResponse(BaseModel):
    """Response listing available migrations."""

    migrations: list[MigrationInfo]


class DataIntegrityCheckResponse(BaseModel):
    """Response from data integrity check."""

    entity_count: int
    claim_count: int
    link_count: int
    orphaned_links: int = 0
    orphaned_entities: int = 0
    claims_without_sources: int = 0
    checks_passed: bool


AVAILABLE_MIGRATIONS = [
    MigrationInfo(
        name="migrate_claims_to_multi_source",
        description="Migrate KnowledgeClaim from single-source to multi-source schema",
        type="data",
        idempotent=True,
    ),
    MigrationInfo(
        name="backfill_claim_source_metadata",
        description="Backfill source_metadata for claims from their source documents",
        type="backfill",
        idempotent=True,
    ),
    MigrationInfo(
        name="repair_orphaned_claim_links",
        description="Remove claim links pointing to deleted claims",
        type="repair",
        idempotent=True,
    ),
    MigrationInfo(
        name="repair_kg_svo_repr_leak",
        description=(
            "Repair claims/entities where a leaked kwarg-repr "
            "(verb='X', object='Y') was stored verbatim (#1030)"
        ),
        type="repair",
        idempotent=True,
    ),
    MigrationInfo(
        name="repair_rtf_escapes",
        description=(
            "Decode RTF hex escapes stored verbatim in claims, entities and "
            "artifacts — \\'f1 where the manuscript says ñ (#4666)"
        ),
        type="repair",
        idempotent=True,
    ),
    MigrationInfo(
        name="anchor_page_only_claims",
        description=(
            "Anchor claims that name only a page on their quotation in the page's current text: "
            "found once an anchor, found more than once ambiguous, not found unplaced (#7939)"
        ),
        type="data",
        idempotent=True,
    ),
]


# =============================================================================
# Actions: a migration run and its rollback are each ONE audited action (#7228)
# =============================================================================


class MigrationRunParams(BaseModel):
    """Params of `migration.run`: a route command, or `move_catalogue_narratives_to_descriptions` (run on open)."""

    command: Literal[
        "migrate_claims_to_multi_source",
        "backfill_claim_source_metadata",
        "repair_orphaned_claim_links",
        "repair_kg_svo_repr_leak",
        "repair_rtf_escapes",
        "move_catalogue_narratives_to_descriptions",
        "anchor_page_only_claims",
    ]
    dry_run: bool = False
    batch_size: int | None = Field(default=None, ge=1)
    limit: int | None = Field(default=None, ge=1)


class MigrationRollbackParams(BaseModel):
    """Params of `migration.rollback`."""

    run_id: str = Field(description="Migration run ID to rollback")


def _invert_migration_run(before: dict | None, after: dict | None, ctx: ActionContext) -> tuple[str, dict] | None:
    """A run that changed rows is undone by rolling its run id back; a dry run or a no-op has nothing to undo."""
    if not before or not before.get("mutations"):
        return None
    return "migration.rollback", {"run_id": before["run_id"]}


# `atomic=False`: a run commits in batches of its own (`with db.transaction()` per batch).
@action(
    "migration.run",
    MigrationRunParams,
    domains=["migration"],
    undoable=True,
    invert=_invert_migration_run,
    atomic=False,
    owner_only=True,
)
def _action_migration_run(db: Database, params: MigrationRunParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    runner = MigrationRunner(db)
    try:
        result = runner.run_command(params.command, params.dry_run, params.batch_size, params.limit)
    except Exception as exc:
        # A command that raised after changing rows still records them, so `migration.rollback` can restore them.
        if not runner.mutations:
            raise
        result = MigrationResult(
            migration_name=params.command,
            status=MigrationStatus.failed,
            failed=1,
            dry_run=params.dry_run,
            error_message=f"{type(exc).__name__}: {exc}",
            completed_at=utc_now(),
            details={"run_id": runner.mutations[0]["run_id"]},
        )
    # A run that changed no rows has nothing to roll back and may have no run id (it failed before its first row):
    # it records no run result, and its audit row is the record.
    run_id = runner.save_run_result(result) if runner.mutations else None
    # `before` holds every row's before-state, which is what `migration.rollback` restores from.
    # ponytail: one payload; a run too large for it would keep a content-addressed blob and point to it (#5057).
    # Rollback reads `before_state` only, so `after_state` stays out of the stored payload.
    kept = [{k: v for k, v in m.items() if k != "after_state"} for m in runner.mutations]
    before = json.loads(json.dumps({"run_id": run_id, "mutations": kept}, default=str))
    return result.to_dict(), ChangeSpec(
        domains=["migration"], target_ids=[run_id] if run_id else [], before=before, after=result.to_dict()
    )


@action(
    "migration.rollback",
    MigrationRollbackParams,
    domains=["migration"],
    undoable=False,
    atomic=False,
    owner_only=True,
)
def _action_migration_rollback(
    db: Database, params: MigrationRollbackParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    result = MigrationRunner(db).rollback(params.run_id)
    response = {
        "audit_id": result.audit_id,
        "status": result.status.value,
        "restored": result.restored,
        "failed": result.failed,
        "error_message": result.error_message,
        "started_at": result.started_at.isoformat(),
        "completed_at": result.completed_at.isoformat() if result.completed_at else None,
    }
    return response, ChangeSpec(domains=["migration"], target_ids=[params.run_id], after=response)


# =============================================================================
# API Endpoints
# =============================================================================


def _owner_only(http: Request, library_path: str = Depends(require_library_path)) -> None:
    """A migration rewrites the library's schema and data, and a rollback puts old values back on any page: the owner's (#6320)."""
    owner_check(http, library_path)


@router.get("", response_model=MigrationListResponse)
async def list_migrations(
    db: Database = Depends(get_library_database),
) -> MigrationListResponse:
    """List all available migrations with descriptions."""
    return MigrationListResponse(migrations=AVAILABLE_MIGRATIONS)


@router.post("/run", response_model=MigrationStatusResponse)
async def run_migration(
    request: MigrationRunRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
    _owner: None = Depends(_owner_only),
) -> MigrationStatusResponse:
    """Run a migration with optional dry-run mode, as the `migration.run` action.

    Dry-run mode validates the migration and returns counts without
    making any changes to the database. The run id (`audit_id`) can be
    used to rollback the migration if needed.
    """
    try:
        invoked = registry.invoke(
            db,
            "migration.run",
            {
                "command": request.command.value,
                "dry_run": request.dry_run,
                "batch_size": request.batch_size,
                "limit": request.limit,
            },
            ctx,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Migration failed: {str(e)}")

    # #4983 item 5: two of MigrationRunner's boundary excepts set `result.status = failed`
    # WITHOUT raising; the audit exists either way, and a caller that checks the HTTP
    # status code still sees the failure.
    result = invoked.result
    if result["status"] == MigrationStatus.failed.value:
        raise HTTPException(status_code=500, detail=result["error_message"] or "Migration failed")
    return MigrationStatusResponse(**result)


@router.post("/validate", response_model=MigrationValidationResponse)
async def validate_migration(
    request: MigrationValidationRequest,
    db: Database = Depends(get_library_database_for_write),
    _owner: None = Depends(_owner_only),
) -> MigrationValidationResponse:
    """Validate if a migration can run safely on the current data.

    Performs pre-flight checks on a sample of data and returns
    any warnings or errors that would prevent safe execution.
    """
    runner = MigrationRunner(db)

    validation = runner.validate_migration_safety(
        request.command.value, sample_size=request.sample_size
    )

    return MigrationValidationResponse(
        migration_name=validation["migration_name"],
        sample_size=validation["sample_size"],
        warnings=validation["warnings"],
        errors=validation["errors"],
        can_run=validation["can_run"],
    )


@router.get("/status/{run_id}", response_model=MigrationStatusResponse)
async def get_migration_status(
    run_id: str,
    db: Database = Depends(get_library_database),
) -> MigrationStatusResponse:
    """Get the status of a migration run by its audit ID.

    Returns detailed information about the migration including
    counts, timing, and any errors.
    """
    runner = MigrationRunner(db)
    status = runner.get_migration_status(run_id)

    if status is None:
        raise HTTPException(status_code=404, detail=f"Migration run {run_id} not found")

    return MigrationStatusResponse(
        migration_name=status.get("migration_name", status.get("run_id", "unknown")),
        status=status.get("status", "unknown"),
        migrated=status.get("migrated", status.get("total_mutations", 0)),
        skipped=status.get("skipped", 0),
        failed=status.get("failed", 0),
        dry_run=status.get("dry_run", False),
        audit_id=status.get("audit_id"),
        error_message=status.get("error_message"),
        started_at=datetime.fromisoformat(status["started_at"])
        if isinstance(status.get("started_at"), str)
        else status["started_at"],
        completed_at=datetime.fromisoformat(status["completed_at"])
        if isinstance(status.get("completed_at"), str) and status.get("completed_at")
        else status.get("completed_at"),
        details=status.get("details", status),
    )


@router.post("/rollback", response_model=RollbackResponse)
async def rollback_migration(
    request: RollbackRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
    _owner: None = Depends(_owner_only),
) -> RollbackResponse:
    """Rollback a migration using its run id, as the `migration.rollback` action.

    Restores all rows modified by the migration to their pre-migration
    state, from the `migration.run` audit row that holds them.
    """
    try:
        invoked = registry.invoke(db, "migration.rollback", {"run_id": request.run_id}, ctx)
        return RollbackResponse(**invoked.result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Rollback failed: {str(e)}")


@router.get("/integrity-check", response_model=DataIntegrityCheckResponse)
@off_loop
def data_integrity_check(
    db: Database = Depends(get_library_database),
) -> DataIntegrityCheckResponse:
    """Run data integrity checks on the knowledge graph.

    Returns counts and identifies orphaned links, unreferenced entities,
    and claims without valid sources.
    """
    from fichero_server.models.knowledge import (
        KnowledgeClaim,
        KnowledgeClaimLink,
        KnowledgeEntity,
    )

    # Get counts
    entities = db.all(KnowledgeEntity)
    claims = db.all(KnowledgeClaim)
    links = db.all(KnowledgeClaimLink)

    # Find orphaned links
    claim_ids = {c.id for c in claims}
    orphaned_links = [
        link
        for link in links
        if link.claim_id not in claim_ids or link.related_claim_id not in claim_ids
    ]

    # Find orphaned entities (not referenced by any claim)
    referenced_entity_ids = set()
    for claim in claims:
        referenced_entity_ids.update(claim.entity_ids)

    orphaned_entities = [e for e in entities if e.id not in referenced_entity_ids]

    # Find claims without sources
    claims_without_sources = [
        c for c in claims if not c.source_document_id and not c.source_ids
    ]

    return DataIntegrityCheckResponse(
        entity_count=len(entities),
        claim_count=len(claims),
        link_count=len(links),
        orphaned_links=len(orphaned_links),
        orphaned_entities=len(orphaned_entities),
        claims_without_sources=len(claims_without_sources),
        checks_passed=(len(orphaned_links) == 0 and len(claims_without_sources) == 0),
    )
