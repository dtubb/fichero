"""Orchestration Policy API Routes.

Endpoints for managing the rules a model's write is judged by; the decision is made inside registry.invoke.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from fichero_server.api.routes.auth.accounts import _require_owner_or_bootstrap  # an app-wide or whole-library act: the owner's (#6320)
from fichero_server.llm.orchestration_policy import (
    AgentWriteRequest,
    EntityTypeScope,
    PolicyAction,
    PolicyRule,
    get_policy_engine,
)

logger = logging.getLogger(__name__)
router = APIRouter()


# =============================================================================
# Request/Response Models
# =============================================================================


class PolicyRuleCreateRequest(BaseModel):
    """Request to create a policy rule."""

    name: str
    description: str = ""
    entity_type: EntityTypeScope = EntityTypeScope.all
    confidence_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    requires_source: bool = False
    min_evidence_count: int = Field(default=0, ge=0)
    action: PolicyAction = PolicyAction.require_approval
    priority: int = Field(default=100, ge=1, le=1000)


class PolicyRuleResponse(BaseModel):
    """Response for a policy rule."""

    id: str
    name: str
    description: str
    entity_type: str
    confidence_threshold: float | None
    requires_source: bool
    min_evidence_count: int
    action: str
    priority: int
    is_active: bool
    created_at: str
    created_by: str


class PolicyRulesListResponse(BaseModel):
    """Response for listing policy rules."""

    rules: list[PolicyRuleResponse]
    total: int








class PolicyEvaluationRequest(BaseModel):
    """Request to evaluate a hypothetical write against policies."""

    entity_type: str
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    has_source: bool = False
    evidence_count: int = Field(default=0, ge=0)


class PolicyEvaluationResponse(BaseModel):
    """Response for policy evaluation."""

    action: str
    rule_id: str | None
    rule_name: str | None
    explanation: str


# =============================================================================
# Helper Functions
# =============================================================================


def _rule_to_response(rule: PolicyRule) -> PolicyRuleResponse:
    """Convert PolicyRule to response model."""
    return PolicyRuleResponse(
        id=rule.id,
        name=rule.name,
        description=rule.description,
        entity_type=rule.entity_type.value,
        confidence_threshold=rule.confidence_threshold,
        requires_source=rule.requires_source,
        min_evidence_count=rule.min_evidence_count,
        action=rule.action.value,
        priority=rule.priority,
        is_active=rule.is_active,
        created_at=rule.created_at.isoformat(),
        created_by=rule.created_by,
    )


# =============================================================================
# Policy Rules Endpoints
# =============================================================================


@router.get(
    "/api/policies/orchestration",
    response_model=PolicyRulesListResponse,
    summary="List orchestration policy rules",
    tags=["orchestration"],
)
async def list_policy_rules(
    active_only: bool = Query(True, description="Only return active rules"),
) -> PolicyRulesListResponse:
    """Get all orchestration policy rules."""
    engine = get_policy_engine()
    rules = engine.get_rules(active_only=active_only)

    return PolicyRulesListResponse(
        rules=[_rule_to_response(r) for r in rules],
        total=len(rules),
    )


@router.post(
    "/api/policies/orchestration", dependencies=[Depends(_require_owner_or_bootstrap)],
    response_model=PolicyRuleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new policy rule",
    tags=["orchestration"],
)
async def create_policy_rule(
    request: PolicyRuleCreateRequest,
) -> PolicyRuleResponse:
    """Create a new orchestration policy rule."""
    engine = get_policy_engine()

    rule = PolicyRule(
        name=request.name,
        description=request.description,
        entity_type=request.entity_type,
        confidence_threshold=request.confidence_threshold,
        requires_source=request.requires_source,
        min_evidence_count=request.min_evidence_count,
        action=request.action,
        priority=request.priority,
    )

    engine.add_rule(rule)
    return _rule_to_response(rule)


@router.get(
    "/api/policies/orchestration/{rule_id}",
    response_model=PolicyRuleResponse,
    summary="Get a specific policy rule",
    tags=["orchestration"],
)
async def get_policy_rule(
    rule_id: str,
) -> PolicyRuleResponse:
    """Get a specific policy rule by ID."""
    engine = get_policy_engine()
    rule = engine.get_rule(rule_id)

    if rule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Policy rule not found: {rule_id}",
        )

    return _rule_to_response(rule)


@router.patch(
    "/api/policies/orchestration/{rule_id}", dependencies=[Depends(_require_owner_or_bootstrap)],
    response_model=PolicyRuleResponse,
    summary="Update a policy rule",
    tags=["orchestration"],
)
async def update_policy_rule(
    rule_id: str,
    updates: dict[str, Any],
) -> PolicyRuleResponse:
    """Update an existing policy rule."""
    engine = get_policy_engine()

    rule = engine.update_rule(rule_id, updates)
    if rule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Policy rule not found: {rule_id}",
        )

    return _rule_to_response(rule)


@router.delete(
    "/api/policies/orchestration/{rule_id}", dependencies=[Depends(_require_owner_or_bootstrap)],
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a policy rule",
    tags=["orchestration"],
)
async def delete_policy_rule(
    rule_id: str,
) -> None:
    """Delete a policy rule."""
    engine = get_policy_engine()

    if not engine.delete_rule(rule_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Policy rule not found: {rule_id}",
        )


# =============================================================================
# Policy Evaluation Endpoint
# =============================================================================


@router.post(
    "/api/policies/orchestration/evaluate",
    response_model=PolicyEvaluationResponse,
    summary="Evaluate a hypothetical write against policies",
    tags=["orchestration"],
)
async def evaluate_policy(
    request: PolicyEvaluationRequest,
) -> PolicyEvaluationResponse:
    """Evaluate what policy would apply to a hypothetical write operation."""
    engine = get_policy_engine()

    # Create a dummy request for evaluation
    dummy_request = AgentWriteRequest(
        agent_id="eval",
        agent_name="evaluator",
        operation="create",
        entity_type=request.entity_type,
        confidence=request.confidence,
        sources=["dummy"] if request.has_source else [],
        evidence=[{}] * request.evidence_count,
    )

    action, rule = engine.evaluate(dummy_request)

    explanation = f"Policy action: {action.value}"
    if rule:
        explanation = f"Matched rule '{rule.name}': {action.value}"

    return PolicyEvaluationResponse(
        action=action.value,
        rule_id=rule.id if rule else None,
        rule_name=rule.name if rule else None,
        explanation=explanation,
    )
