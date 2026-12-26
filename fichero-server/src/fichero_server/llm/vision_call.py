"""One vision call to a LangChain model, and what is done when its answer does not arrive (#8297).

`llm.vision` decides WHERE a picture is read (Apple, the mock, the content cache, a provider batch, the page's shared
request); this is the call itself, for every reading step (the line reader, transcribe, review, correct):

* the call is sent with the least reasoning the model allows (`reasoning_policy.reading_config`);
* a cloud call is one response, never client-side chunks: OpenRouter repeats the finish reason in each chunk and LangChain
  joins them (`content_filtercontent_filter`), so streaming is switched off and a joined reason is undone (`one_reason`);
* a 400 that says reasoning is mandatory is retried once with the model's least effort, and named if it fails again;
* an empty answer that used its whole ceiling is retried once with a larger ceiling, and logged;
* an empty answer the provider REFUSED (finish `content_filter`, native `refusal`) is raised as `ModelRefusedError`
  carrying the provider's own words, not returned as "the model answered with nothing".

Names of `fichero_server.llm` are read through the module at call time, so a test that replaces one is honoured.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from fichero_server.llm import reasoning_policy
from fichero_server.llm.failure import KindedFailure
from fichero_server.llm.read_guard import ModelText, is_truncation, provider_diagnostics

logger = logging.getLogger(__name__)

_REFUSED = ("content_filter", "refus")


class ModelRefusedError(KindedFailure):
    """The provider refused the request and gave no answer: `words` is what it said, `finish_reason` its reason."""

    def __init__(self, provider: str, model: str, finish_reason: str, words: str = "") -> None:
        said = f": {words}" if words else ""
        super().__init__(f"{provider}/{model} refused this request (finish reason {finish_reason}){said}", "model-error")
        self.provider, self.model, self.finish_reason, self.words = provider, model, finish_reason, words


class ReasoningMandatoryError(KindedFailure):
    """The provider will not answer without reasoning, and refused the least effort Fichero could ask it for."""

    def __init__(self, provider: str, model: str, detail: str) -> None:
        super().__init__(f"{provider}/{model} requires reasoning and refused the request even with its least effort: "
                         f"{detail}", "model-error")
        self.provider, self.model = provider, model


def one_reason(reason: Any) -> str:
    """A finish reason said once: `lengthlength` (the same value joined by a chunk merge) is `length`."""
    text = str(reason or "")
    half = len(text) // 2
    return text[:half] if half and len(text) % 2 == 0 and text[:half] == text[half:] else text


def finish_reason_from(response: Any) -> str:
    """The model's own reason for stopping (`finish_reason`, else `stop_reason`), said once."""
    meta = getattr(response, "response_metadata", None)
    if not isinstance(meta, dict):
        return ""
    return one_reason(meta.get("finish_reason") or meta.get("stop_reason") or "")


def refusal_words(response: Any) -> str:
    """What the provider said when it refused (OpenAI's `refusal` field, which OpenRouter fills for every maker)."""
    extra = getattr(response, "additional_kwargs", None)
    said = extra.get("refusal") if isinstance(extra, dict) else None
    return " ".join(str(said).split()) if said else ""


def _one_response(model: Any, config: Any, llm: Any) -> Any:
    """`model` pinned to the non-streaming request path for a cloud call (a local model keeps its stream: it is how a slow
    answer is told from a stopped one, #5537). A test double that is not a LangChain model passes through."""
    from pydantic import BaseModel

    if isinstance(model, BaseModel) and not llm._streams_locally(config) and getattr(model, "disable_streaming", None) is not True:
        return model.model_copy(update={"disable_streaming": True})
    return model


async def _ask(config: Any, message: Any, llm: Any) -> Any:
    model = _one_response(llm.get_langchain_model(config), config, llm)
    # Hard wall-clock timeout (#2228, mirrors chat() #844 robustness). Some
    # vision providers ignore the LangChain `timeout` kwarg under keepalive.
    budget = llm._call_budget(config)
    try:
        async def _once():
            async with llm._remote_llm_call_slot(config):
                answer = await asyncio.wait_for(model.ainvoke([message]), timeout=budget)
                llm.record_call_usage(config, answer, "vision")  # inside the slot: booked at its cost, not its worst case
                return answer

        return await llm._resilient(_once, config)
    except asyncio.TimeoutError as exc:
        if budget is None:
            raise  # no wall clock for a local model: its read timeout, said by the local slot (#5537)
        raise RuntimeError(f"LangChain {config.provider}/{config.model} vision exceeded {budget}s — provider hang") from exc
    except Exception as exc:
        if reasoning_policy.says_reasoning_is_mandatory(exc):
            raise
        llm._raise_provider_quota_error(config, exc)
        raise


async def _ask_with_least_reasoning(config: Any, message: Any, llm: Any) -> tuple[Any, Any]:
    """The answer and the config it was sent with. A 400 that says reasoning is mandatory teaches the policy and is retried
    once; a second one is `ReasoningMandatoryError`."""
    sent = reasoning_policy.reading_config(config)
    try:
        return await _ask(sent, message, llm), sent
    except Exception as exc:
        if not reasoning_policy.says_reasoning_is_mandatory(exc):
            raise
        logger.warning("%s/%s: the provider says reasoning is mandatory (%s); asked once more with its least effort",
                       config.provider, config.model, " ".join(str(exc).split())[:160])
        reasoning_policy.learn_required(config)
        sent = reasoning_policy.reading_config(config)
        try:
            return await _ask(sent, message, llm), sent
        except Exception as again:
            if reasoning_policy.says_reasoning_is_mandatory(again):
                raise ReasoningMandatoryError(config.provider, config.model, " ".join(str(again).split())[:200]) from again
            raise


def _answer(response: Any, sent: Any, llm: Any) -> tuple[Any, str, bool]:
    """(the answer, its finish reason, whether it used its whole ceiling)."""
    usage = llm.usage_from_message(response)
    result = llm._strip_outer_code_fences(response.content)
    finish = finish_reason_from(response)
    ceiling = sent.max_tokens if isinstance(getattr(sent, "max_tokens", None), int) else 0
    # Some servers (a local MLX one) report no reason; an answer that used exactly its ceiling is the same signal (#5522).
    at_ceiling = bool(usage and ceiling > 0 and usage["output_tokens"] >= ceiling)
    if not finish and at_ceiling:
        finish = "length"
    return result, finish, at_ceiling or is_truncation(finish)


#: The `detail` an image part carries, by provider (#8395). OpenAI's API (and OpenRouter, which passes it on to OpenAI models)
#: reads an image at "auto" detail unless told: a handwriting line then comes back downscaled to a 512px tile. Every other
#: provider gets no key, because one that does not know it may refuse the request.
IMAGE_DETAIL: dict[str, str] = {"openai": "high", "openrouter": "high"}


def _is_gemini(provider: str | None, model: str | None) -> bool:
    return (provider or "").strip().lower() in ("google", "openrouter") and "gemini" in (model or "").lower()


def image_part(url: str, provider: str | None, model: str | None = None) -> dict[str, Any]:
    """One image content part for `provider`, with its image detail when the provider takes one. A Gemini model reads an
    image at a low default media resolution (a page arrives as a ~1,250-token thumbnail) unless the part asks for `high`."""
    detail = IMAGE_DETAIL.get((provider or "").strip().lower())
    image = {"url": url, **({"detail": detail} if detail else {}), **({"media_resolution": "high"} if _is_gemini(provider, model) else {})}
    return {"type": "image_url", "image_url": image}


#: The tallest band, in pixels, one image of a page is read at: a page taller than this is cut into bands and each is read
#: by its own call, instead of one shrunken page (#8395).
TILE_EDGE = 2048
#: What a Gemini image costs at `media_resolution: high`: ~1,120 input tokens, before the prompt's own. A Gemini call that
#: asked for high and took in fewer than this (prompt included) was not given the resolution; with a short answer on a page
#: of more than `MIN_PAGE_PIXELS`, the model saw a thumbnail. Only Gemini is judged: other providers count tokens otherwise.
GEMINI_HIGH_IMAGE_TOKENS = 1120
MIN_PAGE_PIXELS = 1_000_000
TINY_ANSWER = 8


class PageUnreadError(KindedFailure):
    """The model answered a page with almost nothing and its input shows it saw too few pixels to read the text."""

    def __init__(self, provider: str, model: str, size: tuple[int, int], tokens_in: int) -> None:
        super().__init__(f"{provider}/{model} did not read this page: it was sent at {size[0]}x{size[1]} px but the model "
                         f"took in only {tokens_in} tokens, so it saw a thumbnail and the text was too small to read", "model-error")
        self.provider, self.model = provider, model


def _decode(uri: str):
    import base64
    import io

    from PIL import Image

    if not uri.startswith("data:") or "," not in uri:
        return None
    try:
        return Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1], validate=False)))
    except (OSError, ValueError):
        return None


def tile_image(uri: str) -> list[str]:
    """`uri` as bands no taller than `TILE_EDGE`, top to bottom; the image itself when it fits (or is not a data URI)."""
    import base64
    import io

    shown = _decode(uri)
    if shown is None or shown.height <= TILE_EDGE:
        return [uri]
    count = -(-shown.height // TILE_EDGE)
    step = -(-shown.height // count)
    bands = []
    for top in range(0, shown.height, step):
        buf = io.BytesIO()
        shown.crop((0, top, shown.width, min(top + step, shown.height))).save(buf, "PNG")
        bands.append("data:image/png;base64," + base64.b64encode(buf.getvalue()).decode())
    return bands


def _image_size(images: list[str]) -> tuple[int, int] | None:
    shown = _decode(images[0]) if len(images) == 1 else None
    return (shown.width, shown.height) if shown is not None else None


async def call_vision_model(config: Any, prompt: str, images: list[str], cache_key: Any) -> Any:
    """`_read` for one image; a single image taller than `TILE_EDGE` is read in bands and the answers joined (#8395)."""
    bands = tile_image(images[0]) if len(images) == 1 else images
    if len(bands) == 1 or bands is images:
        return await _read(config, prompt, images, cache_key)
    parts = [await _read(config, prompt, [band], (cache_key, "band", i)) for i, band in enumerate(bands)]
    first = parts[0]
    joined = ModelText("\n".join(str(p) for p in parts), getattr(parts[-1], "finish_reason", None),
                       getattr(first, "diagnostics", None), sum(getattr(p, "input_tokens", None) or 0 for p in parts) or None,
                       _image_size(images))
    _remember(cache_key, joined)  # under the page's own key, which `vision()` looks up: a re-run makes no band call
    return joined


async def _read(config: Any, prompt: str, images: list[str], cache_key: Any) -> Any:
    """Ask `config`'s model about `images` and return its answer as `ModelText` (carrying the finish reason, so the read
    checker can tell a page the model stopped short on from one it finished, #5522). A non-empty answer is cached."""
    from langchain_core.messages import HumanMessage

    from fichero_server import llm
    from fichero_server.llm.cloud_pages import text_blocks

    await llm._ensure_managed_local_provider_ready(config, capability="vision")
    await reasoning_policy.ensure_catalogue(config)

    content = text_blocks(prompt, config.provider)  # the step's shared instructions first, marked for the providers that cache by marker (#7336)
    for img in images:
        content.append(image_part(img, config.provider, config.model))
    message = HumanMessage(content=content)

    response, sent = await _ask_with_least_reasoning(config, message, llm)
    result, finish, out_of_room = _answer(response, sent, llm)
    if isinstance(result, str) and not result.strip() and out_of_room:
        larger = reasoning_policy.larger_ceiling(sent)
        if larger is not None:
            logger.warning("%s/%s: an empty answer used its whole ceiling of %d output tokens (finish reason %r): the "
                           "reasoning took the room; asked once more with a ceiling of %d",
                           config.provider, config.model, sent.max_tokens, finish, larger.max_tokens)
            response = await _ask(larger, message, llm)
            result, finish, _ = _answer(response, larger, llm)
    if isinstance(result, str):
        if not result.strip() and any(mark in finish.lower() for mark in _REFUSED):
            raise ModelRefusedError(config.provider, config.model, finish, refusal_words(response))
        usage = llm.usage_from_message(response)
        tokens_in = usage["input_tokens"] if usage else None
        size = _image_size(images)
        if size and tokens_in and _is_gemini(config.provider, config.model) and len(result.split()) <= TINY_ANSWER \
                and tokens_in < GEMINI_HIGH_IMAGE_TOKENS and size[0] * size[1] > MIN_PAGE_PIXELS:
            raise PageUnreadError(config.provider, config.model, size, tokens_in)
        result = ModelText(result, finish or None, provider_diagnostics(getattr(response, "response_metadata", None)),
                           tokens_in, size)

    # NEVER cache an empty answer: it is a failure shape (reasoning burn,
    # safety refusal, truncation), and caching it poisons every later retry
    # AND every later RUN with an instant replay of the failure — Ann's
    # ensemble re-runs were failing from cache in 1s without a single
    # provider call (2026-08-24).
    _remember(cache_key, result)
    return result


def _remember(cache_key: Any, result: Any) -> None:
    """Cache a non-empty answer under `cache_key`, dropping the oldest entry when full."""
    from fichero_server import llm

    if isinstance(result, str) and result.strip():
        with llm._LLM_RESULT_CACHE_LOCK:
            if len(llm._LLM_RESULT_CACHE) >= llm._LLM_RESULT_CACHE_MAX:
                oldest = next(iter(llm._LLM_RESULT_CACHE))
                del llm._LLM_RESULT_CACHE[oldest]
            llm._LLM_RESULT_CACHE[cache_key] = result


__all__ = ["ModelRefusedError", "PageUnreadError", "ReasoningMandatoryError", "call_vision_model", "finish_reason_from", "one_reason",
           "refusal_words"]
