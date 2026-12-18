"""The review stage of the statements recipe (#7824, `etp.extract.a-review-model-judges-each-statement-by-page`).

After a proposer (a model or the parser tier) has read a page, a second model reads ALL the statements proposed for
that page beside the page, in one call, and says for each: keep, fix or reject, with a reason. A fix is a new set of
spans and passes the same checks as a proposal (the caller's ``check``, which is the grounding check of #4666); a fix
that fails them is refused and the original stands, marked unreviewed. Each surviving statement carries its
provenance in ``review``: who proposed it, who reviewed it, the verdict and the reason.

The model is the caller's choice: this module never picks one. A failed call leaves every statement standing,
unreviewed, with the failure as the reason; it never drops a statement because the reviewer was unreachable.
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Callable
from typing import Any, Literal

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

#: Changes whenever the instruction or the way a verdict is applied changes; part of the cache key.
REVIEW_VERSION = "1"

REVIEW_INSTRUCTIONS = (
    "You check statements that were proposed from one page. Each statement has a number, a subject, a verb, an "
    "object and the sentence it was read from. For EACH statement say keep, fix or reject, and give the reason in "
    "one sentence. Reject a statement the page does not say, one whose subject is not who the page says did it, or "
    "one that reports someone's words as fact. Fix a statement whose parts are wrong: give the corrected subject, "
    "verb, object and source_text, each copied word for word from the page; never reword. Otherwise keep it."
)


class Verdict(BaseModel):
    index: int = Field(description="the statement's number, as given")
    verdict: Literal["keep", "fix", "reject"]
    reason: str = Field(default="", description="one sentence: why")
    subject: str = Field(default="", description="fix only: the corrected subject, from the page")
    verb: str = Field(default="", description="fix only: the corrected verb, from the page")
    object: str = Field(default="", description="fix only: the corrected object, from the page")
    source_text: str = Field(default="", description="fix only: the sentence the fix is read from, from the page")


class Verdicts(BaseModel):
    items: list[Verdict] = Field(default_factory=list)


def _ask_key(text: str, claims: list[dict[str, Any]], model: str) -> str:
    shown = [[c.get("subject", ""), c.get("verb", ""), c.get("object", ""), c.get("source_text", "")] for c in claims]
    return hashlib.sha256(json.dumps([REVIEW_VERSION, model, text, shown], ensure_ascii=False).encode()).hexdigest()


def _prompt(text: str, claims: list[dict[str, Any]]) -> str:
    lines = [
        f"{i}. subject: {c.get('subject', '')} | verb: {c.get('verb', '')} | object: {c.get('object', '')} "
        f"| sentence: {c.get('source_text', '')}"
        for i, c in enumerate(claims)
    ]
    return f"PAGE:\n{text}\n\nSTATEMENTS:\n" + "\n".join(lines)


def apply_verdicts(
    claims: list[dict[str, Any]],
    verdicts: list[dict[str, Any]],
    *,
    proposed_by: str,
    reviewed_by: str,
    check: Callable[[dict[str, Any]], str | None],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(statements that stand, statements rejected). ``check`` returns why a statement may not be written, or None.

    A claim with no verdict, or whose fix fails ``check``, stands unreviewed. The input is not changed."""
    by_index = {v["index"]: v for v in verdicts if isinstance(v.get("index"), int)}
    standing: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for i, claim in enumerate(claims):
        base = {"proposed_by": proposed_by, "reviewed_by": reviewed_by}
        v = by_index.get(i)
        if v is None:
            standing.append({**claim, "review": {**base, "verdict": "unreviewed", "reason": "the reviewer gave no verdict"}})
        elif v["verdict"] == "reject":
            rejected.append({**claim, "review": {**base, "verdict": "reject", "reason": v.get("reason", "")}})
        elif v["verdict"] == "fix":
            fixed = {**claim, **{k: v[k] for k in ("subject", "verb", "object", "source_text") if v.get(k)}}
            problem = check(fixed)
            if problem:
                standing.append({**claim, "review": {**base, "verdict": "unreviewed",
                                                     "reason": f"the reviewer's fix was refused ({problem})"}})
            else:
                before = {k: claim.get(k, "") for k in ("subject", "verb", "object", "source_text")}
                standing.append({**fixed, "review": {**base, "verdict": "fix", "reason": v.get("reason", ""),
                                                     "before": before}})
        else:
            standing.append({**claim, "review": {**base, "verdict": "keep", "reason": v.get("reason", "")}})
    return standing, rejected


async def review_page(
    text: str,
    claims: list[dict[str, Any]],
    config: Any,
    *,
    proposed_by: str,
    check: Callable[[dict[str, Any]], str | None],
    ask: Callable[..., Any] | None = None,
    store: dict[str, dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Review one page's statements in one call; see the module doc. ``ask`` is the model call (tests pass one).

    ``store`` is the page's own saved verdicts (the caller keeps it on the page's document, so it survives a restart and
    has no life of its own): a verdict found there for the same page text, statements, model and version is reused and
    the model is not called; it holds one entry per reviewer model (``{"key", "verdicts"}``), a new verdict replaces
    that model's entry only, and the caller saves it. None asks every time."""
    if not claims or not (text or "").strip():
        return list(claims), []
    reviewed_by = f"{config.provider}:{config.model}"
    key = _ask_key(text, claims, reviewed_by)
    entry = store.get(reviewed_by) if store is not None else None
    verdicts = entry["verdicts"] if isinstance(entry, dict) and entry.get("key") == key else None
    if verdicts is None:
        if ask is None:
            from fichero_server.llm import chat_structured_with_fallback as ask
        try:
            result = await ask(prompt=_prompt(text, claims), schema=Verdicts, config=config,
                               system=REVIEW_INSTRUCTIONS, include_schema_in_prompt=False)
        except Exception as exc:  # a reviewer that cannot be reached leaves every statement standing, unreviewed
            from fichero_server.llm import ProviderQuotaError

            if isinstance(exc, ProviderQuotaError):
                raise
            logger.warning("statement review failed: %s", exc)
            why = f"the review failed: {type(exc).__name__}"
            return [{**c, "review": {"proposed_by": proposed_by, "reviewed_by": reviewed_by,
                                     "verdict": "unreviewed", "reason": why}} for c in claims], []
        verdicts = [v.model_dump() for v in (getattr(result, "items", None) or [])]
        if store is not None:
            store[reviewed_by] = {"key": key, "verdicts": verdicts}  # one entry per model: the row never outgrows the models
    return apply_verdicts(claims, verdicts, proposed_by=proposed_by, reviewed_by=reviewed_by, check=check)
