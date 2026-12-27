"""The classification registry and an entity's card key (structured-data Step 2.1).

A `ClassificationValue` of dimension `document_prototype` is a prototype; an entity carries the key of the
one whose card it has (`EntityCard.prototype_key`), resolved by `resolve_prototype_attributes`.

Moved here from `knowledge.py` to keep that module under its line ratchet; `knowledge.py` re-exports every name.
"""

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from fichero_server.core.timeutil import utc_now


def _new_id() -> str:
    return uuid4().hex


class ClassificationDimension(str, Enum):
    """Which classification axis a registry value belongs to (#915).

    ``node_class`` (#1570) is the Tinderbox-style prototype/class axis for
    workspace curated items; values key off ``ClassificationValue.key``.
    """

    epistemic_status = "epistemic_status"
    claim_type = "claim_type"
    entity_type = "entity_type"
    document_prototype = "document_prototype"
    node_class = "node_class"
    thing_category = "thing_category"
    person_category = "person_category"


class ClassificationValue(BaseModel):
    """User-extensible classification taxonomy entry (#915).

    Replaces the hardcoded EpistemicStatus / ClaimType / EntityType
    enums for runtime registry: users add new buckets via
    /api/classifications without code changes. Built-in values are
    seeded on first run and protected from deletion.

    Example custom values a historiographer might add:
    - dimension=epistemic_status, key="contested", label="Contested"
    - dimension=claim_type, key="ethnographic", label="Ethnographic"
    - dimension=entity_type, key="plant_species", label="Plant species"
    """

    model_config = ConfigDict(from_attributes=True, extra="allow")

    id: str = Field(default_factory=_new_id)
    dimension: ClassificationDimension
    key: str = Field(
        description="Machine-readable identifier; lowercase, used in queries.",
    )
    label: str = Field(description="Human-readable display string.")
    description: str | None = None
    parent_key: str | None = Field(
        default=None,
        description="Optional hierarchy: 'binding' parent of 'constitutional'.",
    )
    attributes: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "Prototype definition attributes (node-model P1, #2591). For "
            "dimension=document_prototype these are inheritable defaults a node "
            "of this prototype carries; resolved via node_prototypes.py, where a "
            "child prototype's attributes override its parent_key chain. Other "
            "dimensions leave this empty."
        ),
    )
    color: str | None = Field(
        default=None, description="Hex tint for badge rendering, e.g. '#FF8800'."
    )
    icon: str | None = Field(default=None, description="SF Symbol name for inspector chips.")
    is_builtin: bool = Field(
        default=False,
        description="Built-in values (tentative/confirmed/...) cannot be deleted.",
    )
    sort_order: int = 0
    created_by: str = "human"
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class EntityCard(BaseModel):
    """What an entity carries of a prototype's card (`proto.entity.card-is-the-prototype-on-an-entity`)."""

    #: The document prototype whose card this entity carries. Set and cleared by one audited action (not yet
    #: built); nothing else holds a card for an entity.
    prototype_key: str | None = None
