"""What an entity carries of the taxonomy (`models/entity_taxonomy.py`): kinds, the sources' word, memberships."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from fichero_server.core.timeutil import utc_now


#: The closed list of kinds. `person` is the only kind a person-tree may hold.
Kind = Literal["person", "place", "organisation", "event", "document", "object", "building", "land", "image", "nature",
               "spiritual being"]
State = Literal["proposed", "accepted", "rejected"]
Maker = Literal["person", "model", "rule"]
Basis = Literal["source", "researcher"]


class CategoryMembership(BaseModel):
    """One entity in one category, with its state, maker and basis."""

    category_key: str
    state: State = "proposed"
    maker: Maker = "person"
    #: A person's membership says whose grouping it is: the source's word ("source") or the researcher's.
    basis: Basis | None = None
    #: The word the sources use, kept beside the category.
    source_word: str | None = None
    method: str | None = None
    decided_by: str | None = None
    created_at: datetime = Field(default_factory=utc_now)


class EntityTaxonomyFields(BaseModel):
    #: What sort of thing it is: a subset of `entity_taxonomy.KINDS`; empty is "no kind".
    kinds: list[str] = Field(default_factory=list)
    #: The sources' word for it, kept when it fits no category.
    source_word: str | None = None
    memberships: list[CategoryMembership] = Field(default_factory=list)
