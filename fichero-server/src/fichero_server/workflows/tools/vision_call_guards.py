"""What a vision call checks before it goes out (#8113)."""
from __future__ import annotations

import logging
from pathlib import Path
from fichero_server.llm import LLMConfig, _resolve_api_key

logger = logging.getLogger(__name__)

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


class EmptyImageRefused(ValueError):
    """An image with no bytes, refused before the call; it fails the whole file, never one silent empty page."""


def refuse_empty_image(image_uri: str | None, config: LLMConfig, file_path: str) -> None:
    """Log what one vision call sends (model, provider, key seen, image bytes) and refuse an empty image before calling.

    An empty image on every page looks like "the model answered with nothing"; the cause is ours, so say it."""
    payload = (image_uri or "").partition(",")[2]
    size = len(payload) * 3 // 4  # the base64 payload's bytes, without decoding it
    # The key the call sends: the config's own, else the one the call resolves (the keychain for a Hugging Face key),
    # so this line agrees with the connection test (#8464).
    logger.info(
        "Vision call for %s: model=%s provider=%s key_found=%s image_bytes=%d",
        Path(file_path).name, config.model, config.provider, bool(_resolve_api_key(config)), size,
    )
    if size == 0:
        raise EmptyImageRefused(
            f"The image for {Path(file_path).name} is empty (0 bytes), so nothing was sent to the model (model {config.model})"
        )
