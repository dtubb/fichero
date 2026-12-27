"""Who made a source-model write, read from the action context (moved from `api/routes/document/segments.py`)."""

from __future__ import annotations

from fichero_server.actions.registry import ActionContext
from fichero_server.models.knowledge import ProvenanceKind


def provenance_kind_from_ctx(ctx: ActionContext) -> ProvenanceKind:
    """PUBLIC since source-model slice 8 (#4934), which needed the same
    answer for a reading: one function deciding "who made this" for every
    source-model write, because two copies of this rule would be two rules.

    Same posture as `_new_pass_provenance_kind` below, without a
    provider/model (matches/merges have neither): a run behind the call
    means a machine did it; the MCP surface means an agent did it (test-audit
    F15, 2026-09-20: the SAME rule `annotation.promote_to_claim` and
    `claims.py` already apply for `human` vs `agent`, #4868/#4869 --
    `ctx.via_mcp`, never a second copy of it); a real actor with neither
    means a person did; nothing given is honestly unknown -- never a
    trusting default."""
    if ctx.run_id:
        return ProvenanceKind.workflow
    if ctx.via_mcp:
        return ProvenanceKind.agent
    if ctx.actor and ctx.actor not in {"", "system"}:
        return ProvenanceKind.human
    return ProvenanceKind.unknown
