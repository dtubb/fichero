"""The statement fields the extraction model fills in, and how the writer reads them (#7819).

Kept apart from `workflows/tools/extractors.py`, which is held to a line budget by the file-size ratchet.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from fichero_server.models.statement_shape import Modality

# Epistemic status — drives the curation state of the resulting
# KnowledgeClaim. The LLM tags each item based on how firmly the
# source text asserts the claim. Default "tentative" so an LLM that
# omits the field still produces a safe (reviewable) claim. (#892)
EPISTEMIC_FIELD = Field(
    # REQUIRED — see _SOURCE_TEXT_FIELD comment. (#894 option 2)
    description=(
        "How firmly the source text asserts this claim. "
        "'confirmed' = the text states the fact directly without "
        "hedging ('Pérez signed the deed'). "
        "'tentative' = hedged, reported, speculated, or attributed "
        "('Pérez may have signed', 'is said to have signed'). "
        "'rejected' = a person or the review refused the claim; never "
        "set because the source's sentence is negative. When in doubt, use 'tentative'."
    ),
)

# How the source says the statement (#7819): one value, never mixed into epistemic_status. A proposed value is
# kept only when it is one of the six; the default is 'stated'.
MODALITY_FIELD = Field(
    default="stated",
    description=(
        "How the source says it: 'stated' (it happened or is so), 'reported' (a named or unnamed voice says it), "
        "'hearsay' (a voice says another said it), 'conditional' ('if', 'on condition that'), "
        "'intended' (a wish, an order, a bequest not yet carried out), 'obliged' (a debt, a promise, a duty). "
        "Default 'stated'."
    ),
)


class WithModality(BaseModel):
    """Base for the extraction item schemas that carry a proposed modality."""

    modality: str = MODALITY_FIELD


def modality_shape_of(item: dict[str, Any]) -> dict[str, Modality] | None:
    """The statement shape a proposed modality makes; None leaves the model default (`stated`).

    An unknown or absent value is refused here, not saved as written.
    """
    try:
        return {"modality": Modality(str(item.get("modality") or "").strip().lower())}
    except ValueError:
        return None
