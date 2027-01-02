"""Research a Guide (#9570): a draft from the literature, every rule with a source that code checked.

Spec: `docs/contributor_manual/specs/reading/reading-guides.md` section 6, `guides.research.*`. The model proposes
sources and rules; this module decides what stays. `quote` shows the cost before anything is sent, `run` then
fetches each source, checks each passage against the text obtained (no model), and returns a `researched` guide.
A guide is never `reviewed` here: that is `review`, which only a person's session can reach.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, model_validator

from fichero_server.recipes import guides


class ResearchError(ValueError):
    """A research request that is refused, with the reason."""


class Request(BaseModel):
    """What to research. Any of a languoid, a script, a document kind: a script alone (a sign inventory) is a request."""

    model_config = ConfigDict(extra="forbid")
    guide_id: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]*$")
    title: str = Field(min_length=1)
    kind: Literal["reading", "extraction", "review"]
    languoids: list[str] = []
    scripts: list[str] = []
    years: list[int] | None = None
    document_kind: str | None = None

    @model_validator(mode="after")
    def _names_something(self) -> Request:
        if not (self.languoids or self.scripts or self.document_kind):
            raise ValueError("name a language, a script or a kind of document")
        return self

    def suits(self) -> dict[str, Any]:
        return {k: v for k, v in (("languoids", self.languoids), ("scripts", self.scripts), ("years", self.years),
                                  ("document_kinds", [self.document_kind] if self.document_kind else [])) if v}

    def layer(self) -> str:
        return "document-type" if self.document_kind else "period" if self.years else "tradition"


@dataclass
class Fetched:
    resolves: bool
    text: str | None = None  # what could be read of it
    abstract_only: bool = False


class Model(Protocol):
    name: str
    price_usd: float  # the quoted price of one research run

    def find_sources(self, request: Request) -> dict[str, Any]:
        """{"queries": [...], "sources": [{"id", "reference", "identifier"}], "not_found": [...], "cost_usd": x}"""

    def draft(self, request: Request, texts: dict[str, str], sections: tuple[str, ...]) -> dict[str, Any]:
        """{"rules": [{"section", "id", "text", "steps", "source", "locator", "passage"}], "cost_usd": x}"""


@dataclass(frozen=True)
class Quote:
    model: str
    estimate_usd: float
    cap_usd: float


def quote(request: Request, model: Model, *, cap_usd: float) -> Quote:
    """The cost, shown before a call is made. Sends nothing."""
    return Quote(model=model.name, estimate_usd=model.price_usd, cap_usd=cap_usd)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def run(request: Request, model: Model, fetch, *, shown: Quote, cloud_allowed: bool) -> dict[str, Any]:
    """Research under a quote the person saw. Refuses without cloud permission, or when the quote is over its cap."""
    if not cloud_allowed:
        raise ResearchError("research asks a cloud model: the project does not allow cloud models")
    if shown.estimate_usd > shown.cap_usd:
        raise ResearchError(f"the estimate ${shown.estimate_usd:.2f} is over the cap ${shown.cap_usd:.2f}")
    if shown.model != model.name:
        raise ResearchError("the quote was for another model")
    found = model.find_sources(request)
    cost = float(found.get("cost_usd", 0))
    sources, texts, read_log = [], {}, []
    for s in found["sources"]:
        got: Fetched = fetch(s["identifier"])
        read = "not-read" if not (got.resolves and got.text) else "abstract" if got.abstract_only else "pages"
        if read != "not-read":
            texts[s["id"]] = got.text
        sources.append({"id": s["id"], "reference": s["reference"], "identifier": s["identifier"], "read": read})
        read_log.append({"id": s["id"], "identifier": s["identifier"], "resolved": got.resolves, "read": read})
    allowed = guides.KIND_SECTIONS[request.kind]
    drafted = model.draft(request, texts, allowed) if sources else {"rules": [], "cost_usd": 0}
    cost += float(drafted.get("cost_usd", 0))
    by_section: dict[str, list[dict[str, Any]]] = {}
    refused, ids = [], set()
    known = {s["id"]: s for s in sources}
    for r in drafted["rules"]:
        why = _refusal(r, known, allowed, ids)
        if why:
            refused.append({"id": str(r.get("id") or "?"), "reason": why})
            continue
        ids.add(r["id"])
        cite: dict[str, Any] = {"kind": "literature", "source": r["source"], "locator": r["locator"]}
        if known[r["source"]]["read"] != "not-read":  # a passage is kept only where it could be checked against a text
            cite["passage"] = r["passage"]
            cite["passage_found"] = _norm(r["passage"]) in _norm(texts[r["source"]])
        by_section.setdefault(r["section"], []).append({"id": r["id"], "text": r["text"], "steps": r["steps"], "citations": [cite]})
    guide = {
        "id": request.guide_id, "version": 1, "title": request.title, "kind": request.kind, "status": "researched",
        "made": "researched", "layer": request.layer(), "suits": request.suits(), "sources": sources, **by_section,
        "research": {"queries": found.get("queries", []), "sources_read": read_log, "model": model.name,
                     "estimate_usd": shown.estimate_usd, "cost_usd": cost, "not_found": found.get("not_found", []),
                     "refused": refused},
    }
    return guides.parse(guide)


def _refusal(rule: dict[str, Any], known: dict[str, Any], allowed: tuple[str, ...], ids: set[str]) -> str | None:
    if not rule.get("source") or not str(rule.get("locator") or "").strip() or not str(rule.get("passage") or "").strip():
        return "no source, locator and passage: a rule is not written from memory"
    if rule["source"] not in known:
        return f"source {rule['source']} is not one the research found"
    if rule.get("section") not in allowed:
        return f"section {rule.get('section')} does not belong to a guide of this kind"
    if not rule.get("id") or rule["id"] in ids:
        return "a rule needs an id of its own"
    return None


def review(guide: dict[str, Any], decisions: dict[str, Any], *, device: dict[str, Any] | None, date: str) -> dict[str, Any]:
    """A person's review, rule by rule. `decisions` maps every rule id to "accepted", an edit (`{"text": ...}`) or "rejected".

    Returns the guide `reviewed` with rejected rules removed and the decisions kept. Refuses a decision missing for a rule,
    and any session that names an agent in `device` (the action context's device): an agent proposes, a person confirms
    (`multiuser.agent-proposes-person-confirms`). The reviewer is kept as the role "person".
    """
    if (device or {}).get("agent"):
        raise ResearchError("an agent proposes; a person confirms: a guide is reviewed in a person's session")
    todo = {r["id"] for r in guides.rules(guide)}
    if todo - set(decisions) or set(decisions) - todo:
        raise ResearchError("decide every rule, and only the guide's rules: " + ", ".join(sorted(todo ^ set(decisions))))
    out = {**guide, "status": "reviewed"}
    kept: dict[str, str] = {}
    for section in guides.SECTIONS:
        new = []
        for rule in guide.get(section, []):
            d = decisions[rule["id"]]
            if d == "rejected":
                kept[rule["id"]] = "rejected"
                continue
            if isinstance(d, dict):
                rule, kept[rule["id"]] = {**rule, "text": d["text"]}, "edited"
            elif d == "accepted":
                kept[rule["id"]] = "accepted"
            else:
                raise ResearchError(f"rule {rule['id']}: decision {d!r} is not accepted, an edit or rejected")
            new.append(rule)
        if section in guide:
            out[section] = new
    out["review"] = {"reviewer": "person", "date": date, "decisions": kept}
    return guides.parse(out)
