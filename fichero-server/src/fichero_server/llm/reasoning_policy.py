"""Whether a hosted model reasons before it answers is decided here, once, for every reading step (#8297).

A reading (a line, a page, a review of a page, a correction) is the plain text on the page. Long hidden reasoning costs
time and money on it and invites a model to "correct" what is written, so a reading step asks for the LEAST reasoning a
model allows:

* ``optional`` -- the model can answer without reasoning: it is switched off (``{"enabled": false}``).
* ``required`` -- the provider refuses a request with reasoning off (400 "Reasoning is mandatory for this endpoint"):
  the lowest effort the model lists is sent, and the output ceiling is raised by ``REQUIRED_HEADROOM`` so the answer
  still arrives after the reasoning is paid for (reasoning bills, and counts, as output).
* ``none`` -- the model has no reasoning to switch: nothing is sent.
* ``unknown`` -- the catalogue could not be read: reasoning is asked off, and a 400 that says it is mandatory teaches
  this module the model is ``required`` (``learn_required``) for the one retry ``vision_call`` makes.

The facts come from OpenRouter's public model catalogue (``/api/v1/models``: each model's ``reasoning`` object and
``supported_parameters``), read once and kept in memory for ``CATALOGUE_TTL_SECONDS``; a refresh that fails keeps the
facts it had. Measured 2026-12-20: google/gemini-4-hydrogen and anthropic/claude-sonnet-5.5 are ``required`` (lowest
effort ``low``), anthropic/claude-haiku-5.5 is ``optional``.

A step that asks for reasoning by name (``reasoning_effort`` of ``low``/``medium``/``high``) keeps what it asked.
"""
from __future__ import annotations

import asyncio
import dataclasses
import json
import logging
import os
import time
from typing import Any

logger = logging.getLogger(__name__)

REQUIRED = "required"
OPTIONAL = "optional"
NONE = "none"
UNKNOWN = "unknown"

#: `LLMConfig.reasoning_effort` of a reading call: the least reasoning the model allows (off, or its lowest effort).
LEAST = "least"
#: Efforts from least to most, as OpenRouter names them. "none" is off, not an effort.
EFFORT_ORDER = ("minimal", "low", "medium", "high", "xhigh", "max")
#: Efforts a step may ask for by name; such a step is left as it asked.
ASKED_EFFORTS = frozenset({"low", "medium", "high"})
#: The levels a recipe pass may state (`agent-setup.recipe.reasoning-per-pass`); "none" asks for the least the model allows.
PASS_LEVELS = ("none", "low", "medium", "high")
#: Output tokens added to a reading call's ceiling when the model must reason. Measured 2026-12-20: gemini-4-hydrogen at
#: its lowest effort spent 150-270 reasoning tokens on a five-word answer, and all 224 of a one-line ceiling (192 + 32).
REQUIRED_HEADROOM = 4096
#: A ceiling an empty answer filled is raised to at least this much more, once (`larger_ceiling`).
CEILING_STEP = 8192
#: No retry raises a ceiling that is already this large: the model is not short of room.
CEILING_RETRY_BELOW = 32768
CATALOGUE_URL = "https://openrouter.ai/api/v1/models"
CATALOGUE_TTL_SECONDS = 6 * 3600.0
CATALOGUE_RETRY_SECONDS = 300.0
CATALOGUE_TIMEOUT_SECONDS = 8.0


@dataclasses.dataclass(frozen=True)
class Reasoning:
    """What a model does about reasoning: its ``mode`` and the efforts it lists (empty when it lists none)."""

    mode: str = UNKNOWN
    efforts: tuple[str, ...] = ()

    def least_effort(self) -> str | None:
        """The lowest effort the model lists, or None when it lists none (the provider's default is then left alone)."""
        return next((e for e in EFFORT_ORDER if e in self.efforts), None)


_catalogue: dict[str, Reasoning] | None = None
_catalogue_at = 0.0
_tried_at = 0.0
_learned: dict[str, Reasoning] = {}
_inflight: Any = None


def from_row(row: dict[str, Any]) -> Reasoning:
    """One catalogue row's reasoning facts. A model with a ``reasoning`` object is ``required`` or ``optional`` by its
    ``mandatory``; one that only lists the ``reasoning`` parameter is ``optional``; one with neither has ``none``."""
    info = row.get("reasoning")
    if isinstance(info, dict):
        efforts = tuple(str(e) for e in info.get("supported_efforts") or () if isinstance(e, str))
        return Reasoning(REQUIRED if info.get("mandatory") else OPTIONAL, efforts)
    listed = row.get("supported_parameters") or ()
    return Reasoning(OPTIONAL if "reasoning" in listed else NONE)


def set_catalogue(rows: list[dict[str, Any]] | None) -> None:
    """Take the catalogue's rows (the fetch, and a test's fake provider); None forgets it and everything learned."""
    global _catalogue, _catalogue_at, _tried_at
    if rows is None:
        _catalogue, _catalogue_at, _tried_at = None, 0.0, 0.0
        _learned.clear()
        return
    _catalogue = {str(r["id"]): from_row(r) for r in rows if isinstance(r, dict) and r.get("id")}
    _catalogue_at = time.monotonic()


def _is_openrouter(config: Any) -> bool:
    provider = str(getattr(config, "provider", "") or "").lower()
    return provider == "openrouter" or "openrouter" in str(getattr(config, "api_base", "") or "").lower()


def _model_id(model: str) -> str:
    return str(model or "").removeprefix("openrouter/")


async def _fetch() -> None:
    import httpx

    async with httpx.AsyncClient() as client:
        response = await client.get(CATALOGUE_URL, timeout=CATALOGUE_TIMEOUT_SECONDS)
        response.raise_for_status()
        rows = response.json().get("data") or []
    if rows:
        set_catalogue(rows)
        logger.info("reasoning policy: OpenRouter's catalogue read, %d models", len(rows))


async def ensure_catalogue(config: Any) -> None:
    """Read the catalogue when a call to OpenRouter is about to be made and the facts are missing or old. Raises nothing for a network, HTTP or
    parse failure: a catalogue that cannot be read leaves the facts as they were (``unknown`` for a model never seen). Not under pytest:
    a test hands its catalogue to ``set_catalogue``."""
    global _inflight, _tried_at
    if not _is_openrouter(config) or os.environ.get("PYTEST_CURRENT_TEST"):
        return
    now = time.monotonic()
    if _catalogue is not None and now - _catalogue_at < CATALOGUE_TTL_SECONDS:
        return
    loop = asyncio.get_running_loop()
    task = _inflight
    if task is None or task.done() or task.get_loop() is not loop:
        if _tried_at and now - _tried_at < CATALOGUE_RETRY_SECONDS:
            return
        _tried_at = now
        task = _inflight = loop.create_task(_fetch())
    import httpx

    try:
        await asyncio.shield(task)
    except (httpx.HTTPError, ValueError, OSError) as exc:  # the catalogue is a help, never a reason a read fails
        logger.warning("reasoning policy: OpenRouter's catalogue could not be read (%s); reasoning is asked off and a "
                       "refusal that says it is mandatory is retried with the least effort", type(exc).__name__)


def reasoning_of(config: Any) -> Reasoning:
    """The model's reasoning facts: what a refusal taught first, then the catalogue, else ``unknown``."""
    model = _model_id(getattr(config, "model", ""))
    if model in _learned:
        return _learned[model]
    if _catalogue is not None and model in _catalogue:
        return _catalogue[model]
    return Reasoning(UNKNOWN)


def learn_required(config: Any) -> None:
    """A provider said reasoning is mandatory for this model: remember it, keeping the efforts the catalogue listed."""
    model = _model_id(getattr(config, "model", ""))
    known = _catalogue.get(model) if _catalogue else None
    _learned[model] = Reasoning(REQUIRED, known.efforts if known and known.efforts else ("low",))


def says_reasoning_is_mandatory(exc: BaseException) -> bool:
    """Whether a provider's error is its refusal to answer with reasoning off (OpenRouter: 400 "Reasoning is mandatory for
    this endpoint and cannot be disabled.")."""
    low = str(exc).lower()
    return "reasoning" in low and any(w in low for w in ("mandatory", "cannot be disabled", "is required", "must be enabled"))


def request_body(config: Any) -> dict[str, Any] | None:
    """OpenRouter's ``reasoning`` field for this call, or None to send none.

    A named effort is sent as asked. ``least`` (a reading call) and ``disabled`` (a retry that wants the answer channel)
    get the least the model allows. Unset or ``off`` sends nothing, as before: the provider's default stands."""
    effort = str(getattr(config, "reasoning_effort", "") or "").strip().lower()
    if effort not in ASKED_EFFORTS and effort not in (LEAST, "disabled"):
        return None
    facts = reasoning_of(config)
    if facts.mode == NONE and _is_openrouter(config):
        return None  # the catalogue lists no reasoning for the model: nothing to send, and the record says so (`sent_record`)
    if effort in ASKED_EFFORTS:
        return {"effort": effort}
    if facts.mode == REQUIRED:
        least = facts.least_effort()
        return {"effort": least, "exclude": True} if least else None
    return {"enabled": False}


def effort_for_level(level: str) -> str:
    """The `LLMConfig.reasoning_effort` a pass's stated level is sent as: ``none`` is ``disabled`` (off where the model allows
    it, else its lowest effort); the others are sent as named."""
    if level not in PASS_LEVELS:
        raise ValueError(f"reasoning level {level!r} is not one of {', '.join(PASS_LEVELS)}")
    return "disabled" if level == "none" else level


def sent_record(config: Any) -> dict[str, Any]:
    """What a run keeps of the reasoning it asked for: the level asked (``none`` for off), the request body sent for it, and a
    sentence when the model could not do as asked (it takes no reasoning setting, or cannot answer without reasoning)."""
    effort = str(getattr(config, "reasoning_effort", "") or "").strip().lower()
    asked = "none" if effort == "disabled" else (effort or None)
    body = request_body(config)
    note = None
    if asked is not None and _is_openrouter(config):
        facts = reasoning_of(config)
        if facts.mode == NONE:
            note = "this model takes no reasoning setting; none was sent"
        elif asked == "none" and facts.mode == REQUIRED:
            note = f"this model cannot answer without reasoning; its lowest effort, {(body or {}).get('effort')}, was sent"
    return {"asked": asked, "sent": body, "note": note}


def cache_identity(config: Any) -> str:
    """What of the reasoning request makes a built model a different model: the effort asked, and what is sent for it
    (a model learned to be ``required`` is built again)."""
    effort = str(getattr(config, "reasoning_effort", "") or "").strip().lower()
    if not _is_openrouter(config):
        return effort
    return f"{effort}:{json.dumps(request_body(config), sort_keys=True)}"


def reading_config(config: Any) -> Any:
    """The config a reading call is sent with: the least reasoning the model allows, and, when the model must reason, a
    ceiling raised by ``REQUIRED_HEADROOM``. A step that asked for an effort by name, and a model that is not
    OpenRouter's, are returned as they are."""
    if not dataclasses.is_dataclass(config) or isinstance(config, type) or not _is_openrouter(config):
        return config
    effort = str(getattr(config, "reasoning_effort", "") or "").strip().lower()
    if effort in ASKED_EFFORTS:
        return config
    changes: dict[str, Any] = {"reasoning_effort": LEAST}
    ceiling = getattr(config, "max_tokens", None)
    if reasoning_of(config).mode == REQUIRED and isinstance(ceiling, int) and ceiling > 0:
        changes["max_tokens"] = ceiling + REQUIRED_HEADROOM
    return dataclasses.replace(config, **changes)


def larger_ceiling(config: Any) -> Any | None:
    """The config for the one retry of an answer that came back empty at its ceiling: twice the room, and at least
    ``CEILING_STEP`` more. None when the ceiling is already ``CEILING_RETRY_BELOW`` or more, or is not set."""
    ceiling = getattr(config, "max_tokens", None)
    if not dataclasses.is_dataclass(config) or not isinstance(ceiling, int) or not 0 < ceiling < CEILING_RETRY_BELOW:
        return None
    return dataclasses.replace(config, max_tokens=max(ceiling * 2, ceiling + CEILING_STEP))


def refuses_written_reasoning(config: Any) -> bool:
    """Whether the model's maker refuses a request that tells the model to write its reasoning out.

    Anthropic's models do. Measured 2026-12-20 (claude-haiku-5.5 and claude-sonnet-5.5 through OpenRouter): the review
    step's prompt with the thinking preamble ("Put ALL of that reasoning inside <think>...</think> tags") came back in 2 s
    with no output and the native stop reason ``refusal`` ("blocked as it seems to violate Anthropic's Terms of Service
    restrictions on reverse engineering or duplicating model outputs"); the same request without the preamble was
    answered. Such a model is not asked for written reasoning; its reading is its answer."""
    model = str(getattr(config, "model", "") or "").lower()
    provider = str(getattr(config, "provider", "") or "").lower()
    return provider == "anthropic" or "claude" in model or model.removeprefix("openrouter/").startswith("anthropic/")


def written_reasoning_mode(config: Any, thinking_mode: str) -> str:
    """A step's ``thinking_mode`` as this model is asked it: ``off`` for a model whose maker refuses the request."""
    return "off" if thinking_mode and thinking_mode != "off" and refuses_written_reasoning(config) else thinking_mode


__all__ = [
    "ASKED_EFFORTS", "CEILING_RETRY_BELOW", "CEILING_STEP", "LEAST", "NONE", "OPTIONAL", "REQUIRED", "REQUIRED_HEADROOM",
    "UNKNOWN", "Reasoning", "cache_identity", "ensure_catalogue", "from_row", "larger_ceiling", "learn_required",
    "reading_config", "reasoning_of", "refuses_written_reasoning", "request_body", "says_reasoning_is_mandatory",
    "set_catalogue", "written_reasoning_mode",
]
