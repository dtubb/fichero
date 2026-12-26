"""Stage 1 entity schema shared by the two-stage extractor (see extract_all.py)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class _EntityOnly(BaseModel):
    """Compact entity representation for Stage 1 (NER-only pass)."""
    # The name exactly as the text it was given writes it: it is anchored in that text (#8360).
    name: str
    # The modern spelling of the same name, when the text's spelling is an older one: a second name, never the anchor.
    modernised: str = ""
    aliases: list[str] = Field(default_factory=list)
    # Optional with a sensible default so the Apple grammar stays permissive
    # per element. Making entity_type required (#1272) forced fm-bridge to
    # satisfy a nested all-required grammar on every chunk; on-device
    # FoundationModels can't, so the constrained decoder collapsed to `{}`.
    entity_type: str = "other"  # "person", "place", "organization", etc.
