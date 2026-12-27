"""A recipe step on a provider's batch API (`compute.recipe.cloud-batch-*`, spec compute/recipe-steps-at-scale.md, #5940).

The providers' batch APIs take many requests at once and answer within a day at half the price. One client per API
shape, each the same four calls over the provider's own SDK (the ones LangChain's plain calls already bring in):
`submit` (the ids to keep on the run's row), `poll` (`open` / `ended` / `gone`), `lines` (one `BatchLine` per request,
matched by its key, never by position) and `cancel`. A request's key is the plain call's result-cache key
(`llm._vision_cache_key`), so a line lands as the pass a plain call would have written, and a page whose key is
already answered is never sent (#6127). The SDK client is passed in: the engine makes it with the provider's key from
the Keychain; tests pass a fake of the same surface.
"""
from __future__ import annotations

import asyncio
import contextlib
import contextvars
import json
import os
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Iterator

from fichero_server.llm.cloud_pages import shared_prefix, text_blocks

#: Pages of one step on one cloud model in one run from which the step goes as a batch (ruling 4, 2026-10-28):
#: below it, plain calls finish sooner and the saving is cents. ponytail: re-set from step 2's real runs.
BATCH_THRESHOLD = 100
#: Anthropic's own limits on a batch (platform.claude.com, checked 2026-10-28).
ANTHROPIC_CAP_BYTES = 256 * 1024 * 1024
ANTHROPIC_MAX_REQUESTS = 100_000
_CUSTOM_ID = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


@dataclass(frozen=True)
class BatchRequest:
    """One page of one step: its key (the result-cache key), the prompt, and the page's images as data URIs."""

    key: str
    prompt: str
    images: tuple[str, ...] = ()
    #: The start of `prompt` every page of the step sends unchanged (`cloud_pages.shared_prefix`); empty when none.
    prefix: str = ""


@dataclass(frozen=True)
class BatchLine:
    """One request's answer: its text, billed usage and the provider's finish reason, or why it failed in its words."""

    key: str
    ok: bool
    text: str | None = None
    why: str | None = None
    usage: dict[str, int] = field(default_factory=dict)
    finish: str | None = None


def goes_as_batch(pages: int, *, waiting: bool, threshold: int = BATCH_THRESHOLD) -> bool:
    """`compute.recipe.cloud-batch-above-threshold`: a step's pages go as a batch from the threshold, never when a person
    is waiting on the answer (a Read Now press, a bake-off sample)."""
    return not waiting and pages >= threshold


def request_bytes(request: BatchRequest) -> int:
    return len(request.prompt.encode()) + sum(len(image) for image in request.images) + len(request.key)


def chunks(requests: Iterable[BatchRequest], *, cap_bytes: int, max_requests: int | None = None) -> Iterator[list[BatchRequest]]:
    """The requests in order, cut into as many batches as the provider's byte cap (and request count) allow, one batch
    at a time: a batch is built only when the caller asks for it."""
    batch: list[BatchRequest] = []
    size = 0
    for request in requests:
        n = request_bytes(request)
        if n > cap_bytes:  # the provider would refuse the whole batch for it
            raise ValueError(f"one page's request is {n:,} bytes, larger than the provider's {cap_bytes:,}-byte batch cap: "
                             "send it as a plain call or make its picture smaller")
        if batch and (size + n > cap_bytes or (max_requests and len(batch) >= max_requests)):
            yield batch
            batch, size = [], 0
        batch.append(request)
        size += n
    if batch:
        yield batch


def _is_gone(exc: Exception) -> bool:
    """The SDKs' answer for an id the provider no longer keeps (past retention): an error carrying HTTP 404."""
    return 404 in (getattr(exc, "status_code", None), getattr(exc, "code", None))


def _split_data_uri(uri: str) -> tuple[str, str]:
    head, data = uri.split(",", 1)
    return head.removeprefix("data:").split(";", 1)[0], data


class AnthropicBatches:
    """Anthropic Message Batches: submitted INLINE, one `messages.batches.create` of `{custom_id, params}`; polled by
    `processing_status` (`in_progress` -> `ended`); answered as typed results (`succeeded`, `errored`, `canceled`,
    `expired`), only `succeeded` billed."""

    name = "Anthropic"
    cap_bytes = ANTHROPIC_CAP_BYTES
    max_requests = ANTHROPIC_MAX_REQUESTS

    def __init__(self, client: Any):
        self.client = client

    def submit(self, model: str, requests: list[BatchRequest], *, max_tokens: int) -> dict[str, str]:
        bad = [r.key for r in requests if not _CUSTOM_ID.match(r.key)]
        if bad:
            raise ValueError(f"Anthropic refuses a custom_id that is not 1-64 letters, digits, _ or -: {bad[0]!r}")
        made = self.client.messages.batches.create(requests=[
            {"custom_id": r.key, "params": {"model": model, "max_tokens": max_tokens, "messages": [{"role": "user", "content": [
                # The shared instructions first and cache-marked, then the page's own text, then its pictures: the
                # order and marker a plain call sends (`llm.vision`), so every page of the batch reads the same prefix.
                *text_blocks(r.prompt, "anthropic", prefix=r.prefix),
                *({"type": "image", "source": {"type": "base64", "media_type": media, "data": data}}
                  for media, data in map(_split_data_uri, r.images))]}]}}
            for r in requests])
        return {"batch_id": made.id}

    def poll(self, ids: dict[str, str]) -> dict[str, Any]:
        try:
            batch = self.client.messages.batches.retrieve(ids["batch_id"])
        except Exception as exc:
            if _is_gone(exc):
                return {"state": "gone"}
            raise
        if batch.processing_status != "ended":
            return {"state": "open"}
        c = batch.request_counts
        return {"state": "ended", "counts": {"succeeded": c.succeeded, "failed": c.errored + c.canceled + c.expired,
                                             "open": c.processing}}

    def lines(self, ids: dict[str, str]) -> list[BatchLine]:
        out = []
        for row in self.client.messages.batches.results(ids["batch_id"]):
            result = row.result
            if result.type == "succeeded":
                text = "".join(b.text for b in result.message.content if b.type == "text")
                usage = result.message.usage
                out.append(BatchLine(row.custom_id, True, text=text,
                                     usage={"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens},
                                     finish=getattr(result.message, "stop_reason", None)))
            elif result.type == "errored":
                error = result.error.error
                out.append(BatchLine(row.custom_id, False, why=f"Anthropic: {error.type}: {error.message}"))
            else:  # canceled, expired
                out.append(BatchLine(row.custom_id, False, why=f"Anthropic: {result.type} before it was answered"))
        return out

    def cancel(self, ids: dict[str, str]) -> None:
        self.client.messages.batches.cancel(ids["batch_id"])



#: OpenAI's limits on one batch file (developers.openai.com, checked 2026-10-28).
OPENAI_CAP_BYTES = 200 * 1024 * 1024
OPENAI_MAX_REQUESTS = 50_000
_OPENAI_OPEN = frozenset({"validating", "in_progress", "finalizing", "cancelling"})


class OpenAIBatches:
    """OpenAI Batch: submitted as a FILE (`files.create(purpose="batch")`, one chat request a line, one model a file),
    then `batches.create` over it with the 24-hour window; answers in `output_file_id`, failures in `error_file_id`,
    matched by `custom_id` (their order differs). An `expired` or `cancelled` batch ends with what it answered."""

    name = "OpenAI"
    cap_bytes = OPENAI_CAP_BYTES
    endpoint = "/v1/chat/completions"

    def __init__(self, client: Any):
        self.client = client

    def submit(self, model: str, requests: list[BatchRequest], *, max_tokens: int) -> dict[str, str]:

        from fichero_server.llm.vision_call import image_part

        lines = [json.dumps({"custom_id": r.key, "method": "POST", "url": self.endpoint, "body": {
            "model": model, "max_completion_tokens": max_tokens, "messages": [{"role": "user", "content": [
                {"type": "text", "text": r.prompt}, *(image_part(i, "openai") for i in r.images)]}]}})
            for r in requests]
        uploaded = self.client.files.create(file=("fichero-batch.jsonl", "\n".join(lines).encode()), purpose="batch")
        made = self.client.batches.create(input_file_id=uploaded.id, endpoint=self.endpoint, completion_window="24h")
        return {"batch_id": made.id, "input_file_id": uploaded.id}

    def _batch(self, ids: dict[str, str]) -> Any | None:
        try:
            return self.client.batches.retrieve(ids["batch_id"])
        except Exception as exc:
            if _is_gone(exc):
                return None
            raise

    def poll(self, ids: dict[str, str]) -> dict[str, Any]:
        batch = self._batch(ids)
        if batch is None:
            return {"state": "gone"}
        if batch.status in _OPENAI_OPEN:
            return {"state": "open"}
        c = batch.request_counts
        out: dict[str, Any] = {"state": "ended", "counts": {"succeeded": c.completed, "failed": c.failed,
                                                            "open": c.total - c.completed - c.failed}}
        if batch.status == "failed":  # the file itself was refused: no line is answered
            out["why"] = "OpenAI refused the batch: " + "; ".join(
                e.message for e in (getattr(batch.errors, "data", None) or [])) if batch.errors else "OpenAI refused the batch"
        return out

    def lines(self, ids: dict[str, str]) -> list[BatchLine]:

        batch = self._batch(ids)
        out = []
        for file_id in (batch.output_file_id, batch.error_file_id) if batch else ():
            if not file_id:
                continue
            for raw in self.client.files.content(file_id).text.splitlines():
                if not raw.strip():
                    continue
                row = json.loads(raw)
                response, error = row.get("response") or {}, row.get("error")
                body = response.get("body") or {}
                if not error and response.get("status_code") == 200:
                    usage = body.get("usage") or {}
                    out.append(BatchLine(row["custom_id"], True, text=body["choices"][0]["message"]["content"] or "",
                                         usage={"input_tokens": usage.get("prompt_tokens", 0),
                                                "output_tokens": usage.get("completion_tokens", 0)},
                                         finish=body["choices"][0].get("finish_reason")))
                elif error:
                    out.append(BatchLine(row["custom_id"], False, why=f"OpenAI: {error.get('code')}: {error.get('message')}"))
                else:
                    message = (body.get("error") or {}).get("message")
                    out.append(BatchLine(row["custom_id"], False, why=f"OpenAI: {response.get('status_code')}: {message}"))
        return out

    def cancel(self, ids: dict[str, str]) -> None:
        self.client.batches.cancel(ids["batch_id"])


#: Gemini's file batches (ai.google.dev, checked 2026-10-28): a `.jsonl` through the Files API, up to 2 GB.
GEMINI_CAP_BYTES = 2 * 1024 * 1024 * 1024
_GEMINI_ENDED = frozenset({"JOB_STATE_SUCCEEDED", "JOB_STATE_FAILED", "JOB_STATE_CANCELLED", "JOB_STATE_EXPIRED"})


class GeminiBatches:
    """Gemini Batch Mode, always by FILE: a `.jsonl` of `{key, request}` uploaded through the Files API, the job made over
    it; the answers come back as a file of `{key, response | error}`. ponytail: its inline mode (under about 20 MB, answers
    by position) is not used; one path keeps every answer under its key."""

    name = "Gemini"
    cap_bytes = GEMINI_CAP_BYTES

    def __init__(self, client: Any):
        self.client = client

    def submit(self, model: str, requests: list[BatchRequest], *, max_tokens: int) -> dict[str, str]:
        import io

        lines = [json.dumps({"key": r.key, "request": {
            "contents": [{"role": "user", "parts": [{"text": r.prompt}, *(
                {"inline_data": {"mime_type": media, "data": data}} for media, data in map(_split_data_uri, r.images))]}],
            "generation_config": {"max_output_tokens": max_tokens}}}) for r in requests]
        uploaded = self.client.files.upload(file=io.BytesIO("\n".join(lines).encode()),
                                            config={"mime_type": "jsonl", "display_name": "fichero-batch"})
        made = self.client.batches.create(model=model, src=uploaded.name)
        return {"batch_id": made.name, "input_file_id": uploaded.name}

    def _job(self, ids: dict[str, str]) -> Any | None:
        try:
            return self.client.batches.get(name=ids["batch_id"])
        except Exception as exc:
            if _is_gone(exc):
                return None
            raise

    def poll(self, ids: dict[str, str]) -> dict[str, Any]:
        job = self._job(ids)
        if job is None:
            return {"state": "gone"}
        state = job.state.name
        if state not in _GEMINI_ENDED:
            return {"state": "open"}
        return {"state": "ended", **({} if state == "JOB_STATE_SUCCEEDED" else {"why": f"Gemini: {state}"})}

    def lines(self, ids: dict[str, str]) -> list[BatchLine]:
        job = self._job(ids)
        name = getattr(getattr(job, "dest", None), "file_name", None)
        if not name:
            return []
        out = []
        for raw in self.client.files.download(file=name).decode().splitlines():
            if not raw.strip():
                continue
            row = json.loads(raw)
            if row.get("response"):
                response = row["response"]
                parts = ((response.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
                usage = response.get("usageMetadata") or {}
                out.append(BatchLine(row["key"], True, text="".join(p.get("text", "") for p in parts),
                                     usage={"input_tokens": usage.get("promptTokenCount", 0),
                                            "output_tokens": usage.get("candidatesTokenCount", 0)},
                                     finish=(response.get("candidates") or [{}])[0].get("finishReason")))
            else:
                error = row.get("error") or row.get("status") or {}
                out.append(BatchLine(row["key"], False, why=f"Gemini: {error.get('code')}: {error.get('message')}"))
        return out

    def cancel(self, ids: dict[str, str]) -> None:
        self.client.batches.cancel(name=ids["batch_id"])


# --- the seam in `llm.vision` -----------------------------------------------------------------------------------
#: Set by the batch step around a run of the step's own workflow: ("capture", calls, answer) records each vision
#: call as a request and answers it with `answer(prompt, images)` without calling anyone; ("answers", book) answers a call
#: from the batch's lines by its key. Unset, `llm.vision` is untouched.
_SEAM: contextvars.ContextVar[tuple | None] = contextvars.ContextVar("provider_batch_seam", default=None)


@contextlib.contextmanager
def capturing(answer: Callable[[str, list[str]], str]) -> Iterator[list[BatchRequest]]:
    """The vision calls made inside, as batch requests under their cache keys; none of them is sent. `answer(prompt,
    images)` stands in for the model so the step goes on to its next call as if answered (no re-ask is captured)."""
    calls: list[BatchRequest] = []
    token = _SEAM.set(("capture", calls, answer))
    try:
        yield calls
    finally:
        _SEAM.reset(token)


@contextlib.contextmanager
def answering(book: dict[str, BatchLine]) -> Iterator[None]:
    """Vision calls inside are answered from the batch's lines by key; a key with no line goes as a plain call."""
    token = _SEAM.set(("answers", book))
    try:
        yield
    finally:
        _SEAM.reset(token)


#: A recorded `AnswerBook` file: every vision call is answered from it, offline, and a call whose key it lacks raises
#: `ReplayMiss` (a prompt, image or setting that drifted) instead of reaching a provider. Set by the benchmark.
REPLAY_BOOK_ENV = "FICHERO_BENCH_REPLAY_BOOK"


class ReplayMiss(RuntimeError):
    """A vision call under the strict replay book has no recorded answer."""


_replay_books: dict[str, tuple[int, dict[str, BatchLine]]] = {}


def _strict_line(path: str, key: str) -> BatchLine:
    mtime = os.stat(path).st_mtime_ns  # a missing book raises: a replay run never goes quietly live
    cached = _replay_books.get(path)
    if cached is None or cached[0] != mtime:
        cached = _replay_books[path] = (mtime, AnswerBook(path).answers())
    line = cached[1].get(key)
    if line is None:
        raise ReplayMiss(f"no recorded answer for vision call {key[:16]} in {path} ({len(cached[1])} recorded)")
    return line


def strict_replay_line(key: str) -> BatchLine | None:
    """The strict replay book's line for this vision call, ahead of every cache; None when no strict book is set and no
    seam is active. A key the book lacks raises `ReplayMiss`."""
    path = os.environ.get(REPLAY_BOOK_ENV)
    return _strict_line(path, key) if path and _SEAM.get() is None else None


def through_the_seam(key: str, prompt: str, images: list[str]) -> str | BatchLine | None:
    """`llm.vision`'s hook, at its cache lookup: a capture's stand-in text, the batch's line for this call, or None to go
    on as a plain call."""
    seam = _SEAM.get()
    if seam is None:
        path = os.environ.get(REPLAY_BOOK_ENV)
        return _strict_line(path, key) if path else None
    if seam[0] == "capture":
        seam[1].append(BatchRequest(key=key, prompt=prompt, images=tuple(images), prefix=shared_prefix.get() or ""))
        return seam[2](prompt, list(images))
    return seam[1].get(key)


def raise_line_fault(line: Any, config: Any, kind: str) -> None:
    """A recorded failure line fails as the provider does: `why` "timeout" or "429", or any other failed line."""
    if line.why == "timeout":
        raise asyncio.TimeoutError()
    if line.why == "429":
        from fichero_server.llm import ProviderQuotaError

        raise ProviderQuotaError(config.provider, status_code=429, detail=line.why, model=config.model)
    if not line.ok:
        raise RuntimeError(f"the recorded {kind} call failed: {line.why}")


def seamed_vision(seamed: Any, config: Any, cache_key: str) -> Any:
    """`llm.vision` answered from the seam: a capture's stand-in as it is, a line's text (or its fault) booked on the run's usage
    (the batch row already booked it against the cap, at its batch price) and kept in the result cache."""
    from fichero_server import llm
    from fichero_server.llm.read_guard import ModelText

    if isinstance(seamed, str):
        return seamed
    raise_line_fault(seamed, config, "vision")
    if tokens := seamed.usage:
        llm._record_usage(config.provider, config.model, "vision", place=llm._place_of(config), method="batch",
                          input_tokens=tokens.get("input_tokens", 0), output_tokens=tokens.get("output_tokens", 0),
                          total_tokens=tokens.get("input_tokens", 0) + tokens.get("output_tokens", 0))
    result = ModelText(llm._strip_outer_code_fences(seamed.text or ""), seamed.finish or None)
    if result.strip():
        with llm._LLM_RESULT_CACHE_LOCK:
            llm._LLM_RESULT_CACHE[cache_key] = result
    return result


def replayed_answer(kind: str, config: Any, prompt: str, images: list[str] | None = None, schema: Any = None) -> Any:
    """The recorded answer for a chat, structured or audio call (vision has its own hook in `llm.vision`), before any egress
    check or client: from the seam's book or the strict replay book, keyed by the call kind plus `_vision_cache_key`. None
    when no replay is on; a call with no recorded line raises `ReplayMiss`; a fault line fails as the provider does."""
    from fichero_server.llm import _vision_cache_key

    line = replayed(f"{kind}|{_vision_cache_key(config, prompt, images or [])}")
    if line is None:
        return None
    raise_line_fault(line, config, kind)
    if kind == "chat":
        from fichero_server.llm.read_guard import ModelText

        return ModelText(line.text or "", line.finish)
    if line.finish == "content_filter":
        raise RuntimeError("the provider stopped the answer: content_filter")
    if kind == "structured":
        return schema.model_validate_json(line.text or "")  # an empty or malformed line raises ValidationError
    return line.text or ""


def replayed(key: str) -> BatchLine | None:
    """The hook of `chat`, `chat_structured` and `audio_transcription` (`replayed_answer`): the
    line the answers seam or the strict replay book holds under the call-kind key. A capture takes only vision (its
    text steps would save stand-ins), so it answers none of these."""
    seam = _SEAM.get()
    if seam is None:
        path = os.environ.get(REPLAY_BOOK_ENV)
        return _strict_line(path, key) if path else None
    return seam[1].get(key) if seam[0] == "answers" else None


class AnswerBook:
    """The run's answered lines, on disk (one JSON line each), so what a provider answered is never asked again: a
    resume, a restart or a rerun reads it back, leaves its keys out of the next batch and answers the step from it
    (#6127). Only answers are kept; a failed line is asked again."""

    def __init__(self, path: Any):
        from pathlib import Path

        self.path = Path(path)

    def answers(self) -> dict[str, BatchLine]:
        if not self.path.exists():
            return {}
        out = {}
        for raw in self.path.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(raw)
            except json.JSONDecodeError:  # a torn line (a crash mid-write, before keep() was atomic): asked again
                continue
            if row.get("why"):  # a recorded failure (a timeout, a 429): the call fails as the provider does
                out[row["key"]] = BatchLine(row["key"], False, why=row["why"])
                continue
            out[row["key"]] = BatchLine(row["key"], True, text=row["text"], usage=row.get("usage") or {},
                                        finish=row.get("finish"))
        return out

    def keep(self, lines: list[BatchLine]) -> None:
        """Add the answered lines, the file replaced whole under a lock (no torn line, no lost write). An empty answer
        is a failure shape (a refusal, a burnt budget) and is never kept, so it is asked again."""
        import fcntl
        import os
        import tempfile

        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path.with_suffix(".lock"), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            known = self.answers()
            new = [line for line in lines if line.ok and (line.text or "").strip() and line.key not in known]
            if not new:
                return
            rows = [*known.values(), *new]
            fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                for line in rows:
                    handle.write(json.dumps({"key": line.key, "text": line.text, "usage": line.usage,
                                             "finish": line.finish}) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, self.path)

    def still_to_send(self, requests: list[BatchRequest]) -> list[BatchRequest]:
        known = self.answers()
        return [r for r in requests if r.key not in known]


def in_a_batch() -> bool:
    """A step sent as a provider batch is under way (its capture or its replay): its calls go through the batch."""
    return _SEAM.get() is not None


def is_capturing() -> bool:
    """A capture run is under way: the step's tools save nothing (its answers are stand-ins)."""
    seam = _SEAM.get()
    return seam is not None and seam[0] == "capture"
