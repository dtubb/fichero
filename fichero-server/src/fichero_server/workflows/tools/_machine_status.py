"""Statuses the extractor may write: machine output is proposed, never confirmed (#9432)."""
from __future__ import annotations

from typing import Any

from fichero_server.models.knowledge import EpistemicStatus


def coerce_enum(raw: Any, enum_cls):
    """Map an LLM-emitted string to enum_cls; None for unknowns.

    Grammar-constrained decoding usually keeps values inside the
    valid set, but legacy artifacts and unconstrained providers can
    emit anything. None → save_claim leaves the model default.
    """
    if not raw:
        return None
    try:
        return enum_cls(str(raw).strip().lower())
    except ValueError:
        return None


def machine_epistemic(status):
    """A model's "confirmed" is stored as tentative: only a person's verdict confirms."""
    return EpistemicStatus.tentative if status == EpistemicStatus.confirmed else status
