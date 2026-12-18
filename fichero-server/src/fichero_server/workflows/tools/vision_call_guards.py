"""What a vision call checks before it goes out and how a refused key reads (#8113)."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_KEY_REFUSED_MARKERS = ("invalid api key", "unauthorized", "authentication", "401", "403")


#: Python's own wording for "you called this function wrong". Narrow on
#: purpose: a TypeError raised INSIDE a provider call (bad payload, wrong type
#: in a response) is a data problem that should still degrade to an empty page,
#: exactly as before. Only a mismatch in how WE invoked the callable is a bug
#: worth failing the file for — there is no fallback that makes a wrong call
#: right, and swallowing it produces a green run over zero transcriptions.
_CALL_SIGNATURE_ERROR_MARKERS = (
    "unexpected keyword argument",
    "required positional argument",
    "positional arguments but",
    "missing 1 required",
    "takes no arguments",
)


def _is_call_signature_error(message: str) -> bool:
    """True when a TypeError says the CALL was malformed, not the data."""
    lowered = (message or "").lower()
    return any(marker in lowered for marker in _CALL_SIGNATURE_ERROR_MARKERS)


def _is_non_retriable_provider_error(message: str) -> bool:
    """Provider errors that should fail immediately without retries."""
    msg = (message or "").lower()
    return any(
        token in msg
        for token in (
            "key limit exceeded",
            "insufficient_quota",
            "insufficient quota",
            "quota",
            "invalid api key",
            "unauthorized",
            "authentication",
            "401",
            "402",
            "403",
        )
    )


def is_key_refusal(err: str) -> bool:
    """True when a provider error says the API key was refused (401/403)."""
    msg = (err or "").lower()
    return any(marker in msg for marker in _KEY_REFUSED_MARKERS)


def refuse_empty_image(image_uri: str | None, config: Any, file_path: str) -> None:
    """Log what one vision call sends (model, provider, key seen, image bytes) and refuse an empty image before calling.

    An empty image on every page looks like "the model answered with nothing"; the cause is ours, so say it."""
    payload = (image_uri or "").partition(",")[2]
    size = len(payload) * 3 // 4  # the base64 payload's bytes, without decoding it
    logger.info(
        "Vision call for %s: model=%s provider=%s key_found=%s image_bytes=%d",
        Path(file_path).name, config.model, config.provider, bool(config.api_key), size,
    )
    if size == 0:
        raise ValueError(
            f"The image for {Path(file_path).name} is empty (0 bytes), so nothing was sent to the model (model {config.model})"
        )
