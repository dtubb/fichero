"""A review model judges one page's statements in one call (`etp.extract.a-review-model-judges-each-statement-by-page`, #7824).

The proposer's statements for a page are read by a second model beside that page; each gets **keep**, **fix** or
**reject** with a reason code (from `REASON_CODES`, a list no language owns) and the reason as written. A fix is a
new set of spans and passes the same checks as a proposal; a fix that is not on the page is refused and the
original stands as ``unreviewed``. A verdict is stored on the statement (`metadata`) under a key made of the page
text, the statement and the versions, and is never asked again for the same key.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from typing import Any

from pydantic import BaseModel, Field

from fichero_server.knowledge.relations import relation_of, relation_rejection
from fichero_server.knowledge.svo_quality import claim_rejection
from fichero_server.llm import LLMConfig, chat_structured_with_fallback
from fichero_server.models.knowledge import LibrarySetting

#: Bumped when the review prompt or the checks change, so a changed reviewer asks again.
REVIEW_VERSION = "1"

#: Why a statement was kept, fixed or rejected: codes no language owns; a screen shows each in the reader's language.
REASON_CODES = (
    "supported", "not_supported", "relation_wrong", "wrong_subject", "reported_speech", "agency_not_a_person",
    "short_mention_linked", "relation_implied", "object_not_linked", "other",
)



class _Fix(BaseModel):
    subject: str = ""
    verb: str = ""
    object: str = ""
    relation: str = ""
    source_text: str = Field(default="", description="The exact span of the page the fix is read from.")


class _Verdict(BaseModel):
    index: int
    verdict: str = Field(description="keep | fix | reject")
    reason_code: str = Field(default="other", description="one of: " + ", ".join(REASON_CODES))
    reason: str = ""
    fix: _Fix | None = None


class _Verdicts(BaseModel):
    items: list[_Verdict] = Field(default_factory=list)


def review_requested(inputs: dict[str, Any]) -> bool:
    """The review is a step a recipe turns on; off, no second model is asked."""
    return bool(inputs.get("review"))


def review_key(page_text: str, statement: dict[str, Any], model: str = "") -> str:
    """Page text, statement and versions: the same key is never asked twice."""
    raw = "\x1f".join([REVIEW_VERSION, model, page_text, statement.get("name", ""), statement.get("verb", ""),
                       statement.get("object", ""), statement.get("relation", "")])
    return hashlib.sha256(raw.encode()).hexdigest()


def _instructions(output_language: str) -> str:
    return (
        "You review the statements another model proposed for ONE page, beside that page. For each numbered "
        "statement answer keep, fix or reject, with a reason_code from this list and a one-sentence reason in "
        f"{output_language}: {', '.join(REASON_CODES)}.\n"
        "reject: the page does not say it. fix: give a corrected subject/verb/object/relation, each a span copied "
        "from the page, plus the exact source_text; never translate. Link short or repeated mentions to the entity "
        "they mean; attribute reported speech and agency that is not a person's; add a relation the words imply "
        "(reason_code relation_implied), each as a fix with its span. Where a passage concerns a thing or a place "
        "and no role holds it, fix by adding the role, or keep and use reason_code object_not_linked."
    )


async def _ask_reviewer(page_text: str, statements: list[dict], llm_config: LLMConfig, instructions: str,
                        sem: asyncio.Semaphore) -> list[dict]:
    """ONE call for the page: the verdicts, as dicts."""
    listing = "\n".join(f"{s['index']}. {s['name']} | {s['verb']} | {s['object']} ({s.get('relation') or '-'})"
                        for s in statements)
    async with sem:
        result = await chat_structured_with_fallback(
            prompt=f"PAGE:\n{page_text}\n\nSTATEMENTS:\n{listing}", schema=_Verdicts, config=llm_config,
            system=instructions, include_schema_in_prompt=False, permissive_guardrails=True)
    return [v.model_dump() for v in (getattr(result, "items", None) or [])]


def _setting_id(doc_id: str) -> str:
    return f"statement-review.{doc_id}"


def _known_verdicts(db, doc_id: str) -> dict[str, dict[str, Any]]:
    """The verdicts stored for this page, by review key: keep, fix (with its fix) and reject (which writes no row)."""
    row = db.get(LibrarySetting, _setting_id(doc_id))
    return json.loads(row.value) if row is not None and row.value else {}


def _store_verdicts(db, doc_id: str, known: dict[str, dict[str, Any]], fresh: dict[str, dict[str, Any]]) -> None:
    if fresh:
        db.save(LibrarySetting(id=_setting_id(doc_id), value=json.dumps({**known, **fresh})))


def _fix_problem(fix: _Fix | dict, subject: str, page_text: str) -> str | None:
    """Why a fix may not stand: the same checks a proposal passes."""
    fix = fix if isinstance(fix, dict) else fix.model_dump()
    return (relation_rejection(fix.get("verb", ""), fix.get("object", ""))
            or (None if relation_of(fix.get("verb", ""), fix.get("relation")) else "relation is not in the vocabulary")
            or claim_rejection(subject, fix.get("verb", ""), fix.get("object", ""), page_text))


async def review_page(db, doc_id: str, page_text: str, claims_by_entity: dict[str, list[dict]],
                      llm_config: LLMConfig, sem: asyncio.Semaphore, *, output_language: str = "English",
                      ) -> tuple[dict[str, list[dict]], list[dict[str, str]]]:
    """Judge every statement of the page in one call; returns (statements to write, rejected with reasons)."""
    model = getattr(llm_config, "model", "") or ""
    statements = [dict(c, index=i) for i, c in enumerate(c for cl in claims_by_entity.values() for c in cl)]
    if not statements:
        return claims_by_entity, []
    known = await asyncio.to_thread(_known_verdicts, db, doc_id)
    for s in statements:
        s["review_key"] = review_key(page_text, s, model)
    fresh = [s for s in statements if s["review_key"] not in known]
    verdicts: dict[int, dict] = {}
    if fresh:
        try:
            for v in await _ask_reviewer(page_text, fresh, llm_config, _instructions(output_language), sem):
                verdicts[int(v["index"])] = v
        except Exception:  # noqa: BLE001 — a failed review leaves every statement unreviewed, never lost
            verdicts = {}
    kept: dict[str, list[dict]] = {}
    rejected: list[dict[str, str]] = []
    to_store: dict[str, dict[str, Any]] = {}
    for s in statements:
        name = s["name"]
        v = known.get(s["review_key"]) or verdicts.get(s["index"])
        out = {k: x for k, x in s.items() if k != "index"}
        if v is None or v.get("verdict") not in ("keep", "fix", "reject"):
            out["review_verdict"] = "unreviewed"
        else:
            out.update(review_verdict=v["verdict"], review_reason_code=v.get("reason_code") or "other",
                       review_reason=v.get("reason") or "", review_model=model)
            if v["verdict"] == "reject":
                to_store[s["review_key"]] = v
                rejected.append({"subject": name, "reason": f"review rejected it: {v.get('reason') or v.get('reason_code')}"})
                continue
            if v["verdict"] == "fix":
                fix = v.get("fix")
                if not fix or _fix_problem(fix, name, page_text):
                    out.update(review_verdict="unreviewed", review_reason_code="other",
                               review_reason="a fix the page does not support was refused")
                else:
                    to_store[s["review_key"]] = v
                    out.update(verb=fix["verb"], object=fix["object"], source_text=fix.get("source_text") or s.get("source_text", ""),
                               relation=relation_of(fix["verb"], fix.get("relation")) or "")
            else:
                to_store[s["review_key"]] = v
        kept.setdefault(name, []).append(out)
    await asyncio.to_thread(_store_verdicts, db, doc_id, known, {k: v for k, v in to_store.items() if k not in known})
    return kept, rejected
