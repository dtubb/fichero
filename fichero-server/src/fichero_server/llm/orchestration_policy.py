"""Orchestration Policy Engine for Agent Writes.

Defines the rules a model's write is judged by. `registry.invoke` is the one gate: it asks `decide_action`
for a model actor and puts the decision on the `ActionAudit` row (`audit.agent-write-policy-is-one-gate`).

The process-wide engine (`get_policy_engine`) keeps its rules in the app database (`orchestration_rules`):
it reads them when it is built and writes each change through (#4161). `PolicyEngine()` with no store
holds them in memory only.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from fichero_server.db.app import AppDatabase

#: The app setting that says the factory rules were stored once; with it set they are never stored again,
#: so a rule the owner deleted stays deleted.
RULES_SEEDED_SETTING = "orchestration_rules_seeded"
DELETION_RULE_NAME = "Entity Deletion Protection"


class PolicyAction(str, Enum):
    """Actions that can be taken on a policy."""

    auto_approve = "auto_approve"  # No human review needed
    require_approval = "require_approval"  # Human approval required
    deny = "deny"  # Operation blocked


class EntityTypeScope(str, Enum):
    """Scope of entity types for policy rules."""

    all = "all"
    claims = "claims"
    entities = "entities"
    interpretations = "interpretations"


class PolicyRule(BaseModel):
    """Individual policy rule for agent writes."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: str = ""
    entity_type: EntityTypeScope = EntityTypeScope.all
    # Conditions
    operation: str | None = None  # "create" | "update" | "delete"; None matches every operation
    confidence_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    requires_source: bool = False
    min_evidence_count: int = Field(default=0, ge=0)
    # Action
    action: PolicyAction = PolicyAction.require_approval
    # Metadata
    priority: int = Field(default=100, ge=1, le=1000)  # Lower = higher priority
    is_active: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    created_by: str = "system"

    def matches(
        self,
        entity_type: str,
        confidence: float | None,
        has_source: bool,
        evidence_count: int,
        operation: str | None = None,
    ) -> bool:
        """Check if this rule applies to the given operation."""
        if not self.is_active:
            return False
        if self.operation is not None and operation is not None and operation != self.operation:
            return False

        # Entity type matching
        if self.entity_type != EntityTypeScope.all:
            if entity_type != self.entity_type.value:
                return False

        # Confidence threshold
        if self.confidence_threshold is not None:
            if confidence is None or confidence < self.confidence_threshold:
                return False

        # Source requirement
        if self.requires_source and not has_source:
            return False

        # Evidence count
        if evidence_count < self.min_evidence_count:
            return False

        return True


class AgentWriteRequest(BaseModel):
    """Request for an AI agent to perform a write operation."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    agent_id: str
    agent_name: str
    operation: str  # "create", "update", "delete"
    entity_type: str  # "claim", "entity", "interpretation"
    entity_id: str | None = None  # For updates/deletes
    document_id: str | None = None
    artifact_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    sources: list[str] = Field(default_factory=list)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    justification: str = ""
    requested_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PolicyEngine:
    """Engine for evaluating agent write requests against policies."""

    def __init__(self, store: AppDatabase | None = None) -> None:
        self.store = store
        self._rules: list[PolicyRule] = []
        if store is None:
            self._init_default_rules()
            return
        if store.get_setting(RULES_SEEDED_SETTING) is None:
            self._init_default_rules()
            for rule in self._rules:
                self._save_rule(rule)
            store.set_setting(RULES_SEEDED_SETTING, "1")
        else:
            self._rules = [PolicyRule.model_validate_json(d) for d in store.list_orchestration_rule_definitions()]
            # A factory deletion rule stored before `operation` existed holds every write to an entity: narrow it to deletions.
            for i, rule in enumerate(self._rules):
                if rule.name == DELETION_RULE_NAME and rule.operation is None:
                    self._rules[i] = rule.model_copy(update={"operation": "delete"})
                    self._save_rule(self._rules[i])
        self._rules.sort(key=lambda r: r.priority)

    def _save_rule(self, rule: PolicyRule) -> None:
        if self.store is not None:
            self.store.save_orchestration_rule(
                rule.id,
                name=rule.name,
                definition=rule.model_dump_json(),
                enabled=rule.is_active,
                created_at=rule.created_at,
            )

    def _init_default_rules(self) -> None:
        """Initialize default policy rules."""
        # Auto-approve high-confidence claims with sources
        self._rules.append(
            PolicyRule(
                name="High Confidence Auto-Approve",
                description="Auto-approve high-confidence writes with sources",
                entity_type=EntityTypeScope.all,
                confidence_threshold=0.9,
                requires_source=True,
                min_evidence_count=2,
                action=PolicyAction.auto_approve,
                priority=1,
            )
        )

        # Require approval for medium confidence
        self._rules.append(
            PolicyRule(
                name="Medium Confidence Review",
                description="Human review required for medium confidence writes",
                entity_type=EntityTypeScope.all,
                confidence_threshold=0.7,
                requires_source=False,
                min_evidence_count=1,
                action=PolicyAction.require_approval,
                priority=100,
            )
        )

        # Always require approval for entity deletions
        self._rules.append(
            PolicyRule(
                name=DELETION_RULE_NAME,
                description="Always require approval for entity deletions",
                entity_type=EntityTypeScope.entities,
                operation="delete",
                action=PolicyAction.require_approval,
                priority=10,
            )
        )

    def add_rule(self, rule: PolicyRule) -> None:
        """Add a new policy rule."""
        self._save_rule(rule)
        self._rules.append(rule)
        # Sort by priority
        self._rules.sort(key=lambda r: r.priority)

    def get_rules(self, active_only: bool = True) -> list[PolicyRule]:
        """Get all policy rules."""
        if active_only:
            return [r for r in self._rules if r.is_active]
        return list(self._rules)

    def get_rule(self, rule_id: str) -> PolicyRule | None:
        """Get a specific rule by ID."""
        for rule in self._rules:
            if rule.id == rule_id:
                return rule
        return None

    def update_rule(self, rule_id: str, updates: dict[str, Any]) -> PolicyRule | None:
        """Update a policy rule."""
        rule = self.get_rule(rule_id)
        if rule is None:
            return None

        # Create new rule with updates (rules are immutable)
        rule_dict = rule.model_dump()
        rule_dict.update(updates)
        rule_dict["id"] = rule_id  # Preserve ID
        new_rule = PolicyRule(**rule_dict)
        self._save_rule(new_rule)

        # Replace in list
        self._rules = [r for r in self._rules if r.id != rule_id]
        self._rules.append(new_rule)
        self._rules.sort(key=lambda r: r.priority)

        return new_rule

    def delete_rule(self, rule_id: str) -> bool:
        """Delete a policy rule."""
        initial_count = len(self._rules)
        if self.store is not None:
            self.store.delete_orchestration_rule(rule_id)
        self._rules = [r for r in self._rules if r.id != rule_id]
        return len(self._rules) < initial_count

    def evaluate(self, request: AgentWriteRequest) -> tuple[PolicyAction, PolicyRule | None]:
        """Evaluate a write request against policies."""
        # Sort by priority (lower = higher priority)
        sorted_rules = sorted(self._rules, key=lambda r: r.priority)

        for rule in sorted_rules:
            if not rule.is_active:
                continue

            evidence_count = len(request.evidence)
            has_source = len(request.sources) > 0

            if rule.matches(
                entity_type=request.entity_type,
                confidence=request.confidence,
                has_source=has_source,
                evidence_count=evidence_count,
                operation=request.operation,
            ):
                return rule.action, rule

        # Default: require approval
        return PolicyAction.require_approval, None

    def decide_action(self, action_name: str, domains: list[str]) -> tuple[PolicyAction, PolicyRule | None]:
        """What the rules say about a registry action a model asked for. A write carries no confidence or sources, so
        only a rule that names none can match; with no matching rule the write is allowed."""
        verb = action_name.rsplit(".", 1)[-1]
        operation = "delete" if verb in ("delete", "remove", "purge") else "create" if verb in ("create", "add") else "update"
        scopes = {"claim": "claims", "entity": "entities", "interpretation": "interpretations"}
        entity_type = next((scopes[d] for d in domains if d in scopes), "other")
        action, rule = self.evaluate(
            AgentWriteRequest(agent_id="model", agent_name="model", operation=operation, entity_type=entity_type)
        )
        return (PolicyAction.auto_approve, None) if rule is None else (action, rule)


# Global policy engine instance
_policy_engine: PolicyEngine | None = None


def get_policy_engine() -> PolicyEngine:
    """The process-wide policy engine, built over the app database it stores its rules and records in."""
    from fichero_server.db.app import get_app_db

    global _policy_engine
    store = get_app_db()
    if _policy_engine is None or _policy_engine.store is not store:
        _policy_engine = PolicyEngine(store)
    return _policy_engine
