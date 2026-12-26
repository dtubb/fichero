"""The run's model choice for the steps that take one (#8472)."""

from __future__ import annotations

from typing import Any


def model_for_model_steps(runs: list[dict[str, Any]], provider: str | None, name: str | None) -> list[dict[str, Any]]:
    """The run's model choice on the cards that take a model (workflow steps); a card with none ('Leave out') runs as
    planned, never given one (#8472)."""
    return [{**card, "provider_override": provider, "model_override": name} if card.get("card") == "workflow" else card
            for card in runs]
