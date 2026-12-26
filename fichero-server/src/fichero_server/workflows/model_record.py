"""A saved model record's id as a workflow step's model (#8494).

A recipe step's chosen model reaches its node as the record's id (32 hex characters) in the provider slot. It
resolves to the record's provider and model the way a `$profile:` reference does; a record that no longer exists
fails the step, saying the chosen model is missing.
"""

from __future__ import annotations

import re
from typing import Any

_RECORD_ID = re.compile(r"[0-9a-f]{32}")


def profile_reference(provider: str | None) -> str | None:
    """The profile a provider slot names: a `$profile:`/`profile:` reference, or a bare saved-model record id."""
    from fichero_server.llm import extract_model_profile_reference

    raw = (provider or "").strip()
    return extract_model_profile_reference(raw) or (raw if _RECORD_ID.fullmatch(raw) else None)


def resolve_profile_reference(ref: str, *, base_config: Any, required_capability: str | None) -> Any:
    """The LLM config of a profile reference; a missing record is said as a missing chosen model (#8494)."""
    from fichero_server.llm import resolve_model_profile_for_capability
    from fichero_server.llm.model_profiles import ModelProfileNotFoundError

    try:
        return resolve_model_profile_for_capability(
            str(ref), base_config=base_config, required_capability=required_capability,
        )
    except ModelProfileNotFoundError as exc:
        if not _RECORD_ID.fullmatch(str(ref)):
            raise
        raise ValueError(
            "the model chosen for this step is missing (its saved model no longer exists). "
            "Choose a model for this step again in its settings."
        ) from exc
