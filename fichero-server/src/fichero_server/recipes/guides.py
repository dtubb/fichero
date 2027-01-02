"""Reading guides: one data file per guide, validated on load (#9564).

Spec: `docs/contributor_manual/specs/reading/reading-guides.md` section 1, `guides.data.one-schema` and
`guides.data.every-rule-cites`. Files live in `resources/guides/` as `<id>.v<version>.yaml`.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, model_validator

GUIDES_DIR = Path(__file__).resolve().parent.parent / "resources" / "guides"
KIND_SECTIONS = {
    "reading": ("abbreviations", "letter_forms", "orthography", "formulas", "numerals_and_money", "layout", "transcription", "pitfalls"),
    "extraction": ("kinds", "names_and_titles", "dates_and_calendars", "money_and_measures", "never_inferred", "pitfalls"),
    "review": ("look_for", "may_not_change", "pitfalls"),
}
SECTIONS = tuple(dict.fromkeys(s for names in KIND_SECTIONS.values() for s in names))

_Id = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9._-]*$")]
_Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class GuideError(ValueError):
    """A guide file that does not fit the schema; the message names each field."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Suits(_Strict):
    languoids: list[Annotated[str, StringConstraints(pattern=r"^[a-z]{4}[0-9]{4}$")]] = []  # Glottolog ids
    scripts: list[Annotated[str, StringConstraints(pattern=r"^[A-Z][a-z]{3}$")]] = []  # ISO 15924
    years: Annotated[list[int], Field(min_length=2, max_length=2)] | None = None
    place: _Text | None = None
    material: _Text | None = None
    document_kinds: list[_Id] = []
    hand: _Id | None = None

    @model_validator(mode="after")
    def _one_key_at_least(self) -> Suits:
        if not self.model_fields_set:
            raise ValueError("a guide must say what it suits")
        if self.years and self.years[0] > self.years[1]:
            raise ValueError("years must run from the earlier to the later")
        return self


class Source(_Strict):
    id: _Id
    reference: _Text
    identifier: _Text  # a DOI, ISBN or URL
    read: Literal["pages", "abstract", "not-read"]


class Literature(_Strict):
    kind: Literal["literature"]
    source: _Id
    locator: _Text  # page, plate or section
    passage: str | None = None
    passage_found: bool | None = None  # set by the research check: the passage was (not) found in the text obtained


class Observed(_Strict):
    kind: Literal["observed"]
    lines: Annotated[list[_Text], Field(min_length=1)]  # checked lines of the library


class Measured(_Strict):
    kind: Literal["measured"]
    test: _Text


Citation = Annotated[Literature | Observed | Measured, Field(discriminator="kind")]


class Rule(_Strict):
    id: _Id
    text: _Text
    steps: Annotated[list[Literal["read", "review", "expand", "modernise", "extract-entities", "extract-objects", "extract-statements"]], Field(min_length=1)]
    citations: Annotated[list[Citation], Field(min_length=1)]


class Research(_Strict):
    """What a research run kept with its draft: queries, each source's fate, model, cost, what was not found."""

    queries: list[_Text] = []
    sources_read: list[dict[str, Any]] = []  # per source: id, identifier, resolved, read
    model: _Text
    estimate_usd: Annotated[float, Field(ge=0)]
    cost_usd: Annotated[float, Field(ge=0)]
    not_found: list[_Text] = []
    refused: list[dict[str, str]] = []  # rules the check refused: id, reason


class Review(_Strict):
    """A person's review, rule by rule; the reviewer is a role, never a personal name."""

    reviewer: _Text
    date: _Text
    decisions: dict[str, Literal["accepted", "edited", "rejected"]]


class Guide(_Strict):
    id: _Id
    version: Annotated[int, Field(ge=1)]
    title: _Text
    kind: Literal["reading", "extraction", "review"] = "reading"  # ponytail: guides written before kinds existed are readings
    made: Literal["curated", "researched", "live"] | None = None
    research: Research | None = None
    review: Review | None = None
    status: Literal["draft", "researched", "reviewed", "tested", "shipped", "retired"]
    layer: Literal["tradition", "period", "region", "document-type", "hand", "project"]
    suits: Suits
    sources: list[Source]
    abbreviations: list[Rule] = []
    letter_forms: list[Rule] = []
    orthography: list[Rule] = []
    formulas: list[Rule] = []
    numerals_and_money: list[Rule] = []
    layout: list[Rule] = []
    transcription: list[Rule] = []
    pitfalls: list[Rule] = []
    kinds: list[Rule] = []
    names_and_titles: list[Rule] = []
    dates_and_calendars: list[Rule] = []
    money_and_measures: list[Rule] = []
    never_inferred: list[Rule] = []
    look_for: list[Rule] = []
    may_not_change: list[Rule] = []

    @model_validator(mode="after")
    def _references_and_unique_ids(self) -> Guide:
        known = {s.id for s in self.sources}
        if len(known) != len(self.sources):
            raise ValueError("sources: two sources share an id")
        seen: set[str] = set()
        for section in SECTIONS:
            if section not in KIND_SECTIONS[self.kind] and getattr(self, section):
                raise ValueError(f"{section}: a {self.kind} guide has no such section")
            for rule in getattr(self, section):
                if rule.id in seen:
                    raise ValueError(f"{section}: rule {rule.id}: id used twice in the guide")
                seen.add(rule.id)
                for c in rule.citations:
                    if isinstance(c, Literature) and c.source not in known:
                        raise ValueError(f"{section}: rule {rule.id}: citations: source {c.source} is not in sources")
        return self


def _where(err: dict, data: Any) -> str:
    """`section: rule <id>: field` for an error inside a rule, else the dotted field path."""
    loc = list(err["loc"])
    if len(loc) >= 2 and loc[0] in SECTIONS and isinstance(loc[1], int) and isinstance(data, dict):
        try:
            return f"{loc[0]}: rule {data[loc[0]][loc[1]]['id']}: " + ".".join(str(p) for p in loc[2:])
        except (KeyError, IndexError, TypeError):
            pass
    return ".".join(str(p) for p in loc)


def parse(data: Any) -> dict[str, Any]:
    """The validated guide as plain data; raises GuideError naming every bad field."""
    try:
        return Guide.model_validate(data).model_dump(exclude_none=True)
    except ValidationError as err:
        lines = [f"{_where(e, data)}: {e['msg']}" + (f" (got {e['input']!r})" if isinstance(e["input"], str) else "") for e in err.errors()]
        raise GuideError("; ".join(lines)) from None


def load(path: Path) -> dict[str, Any]:
    guide = parse(yaml.safe_load(Path(path).read_text(encoding="utf-8")))
    expected = f"{guide['id']}.v{guide['version']}.yaml"
    if Path(path).name != expected:
        raise GuideError(f"file name: {Path(path).name} must be {expected}")
    return guide


def load_all(directory: Path = GUIDES_DIR) -> list[dict[str, Any]]:
    return [load(p) for p in sorted(Path(directory).glob("*.yaml"))]


def content_hash(guide: dict[str, Any]) -> str:
    """SHA-256 of the guide's content in one canonical form."""
    return hashlib.sha256(json.dumps(guide, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def rules(guide: dict[str, Any]) -> list[dict[str, Any]]:
    return [r for section in SECTIONS for r in guide.get(section, [])]


def unverified_rules(guide: dict[str, Any]) -> list[dict[str, Any]]:
    """Rules whose every citation is a source nobody read, or a passage the research check did not find."""
    unread = {s["id"] for s in guide["sources"] if s["read"] == "not-read"}
    return [r for r in rules(guide)
            if all(c["kind"] == "literature" and (c["source"] in unread or c.get("passage_found") is False) for c in r["citations"])]


def rules_sent(guide: dict[str, Any]) -> list[dict[str, Any]]:
    """What a step sends: a shipped guide leaves out its unverified rules."""
    if guide["status"] != "shipped":
        return rules(guide)
    skip = {r["id"] for r in unverified_rules(guide)}
    return [r for r in rules(guide) if r["id"] not in skip]


SENDABLE = ("reviewed", "tested", "shipped")


def _fits(guide: dict[str, Any], languoids: set[str], scripts: set[str], year: int | None, document_kind: str | None) -> bool:
    s = guide["suits"]
    return ((not s.get("languoids") or bool(languoids & set(s["languoids"])))
            and (not s.get("scripts") or bool(scripts & set(s["scripts"])))
            and (not s.get("years") or (year is not None and s["years"][0] <= year <= s["years"][1]))
            and (not s.get("document_kinds") or document_kind in s["document_kinds"]))


def choose(available: list[dict[str, Any]], kind: str, *, languoids: tuple[str, ...] = (), scripts: tuple[str, ...] = (),
           year: int | None = None, document_kind: str | None = None) -> dict[str, Any] | None:
    """The one guide of this kind that fits the material, or None (the step then says it has no guide).

    Only a reviewed, tested or shipped guide is chosen: a researched draft waits for a person. Among those that fit,
    the one whose `suits` names most keys, then the higher version, then the id.
    """
    fitting = [g for g in available if g["kind"] == kind and g["status"] in SENDABLE
               and _fits(g, set(languoids), set(scripts), year, document_kind)]
    fitting.sort(key=lambda g: (-sum(bool(v) for v in g["suits"].values()), -g["version"], g["id"]))
    return fitting[0] if fitting else None


def prompt_block(guide: dict[str, Any], step: str) -> str:
    """The rules of the guide that apply to this step, one line each; '' when none does."""
    lines = [f"- {r['text']}" for r in rules_sent(guide) if step in r["steps"]]
    return ("Rules of the guide \u201c" + guide["title"] + "\u201d:\n" + "\n".join(lines)) if lines else ""


def find(guide_id: str, kind: str, directory: Path | None = None) -> dict[str, Any]:
    """The newest reviewed, tested or shipped version of a guide of this kind; raises GuideError naming what is wrong."""
    found = [g for g in load_all(directory or GUIDES_DIR) if g["id"] == guide_id]
    if not found:
        raise GuideError(f"guide {guide_id}: there is no such guide")
    best = max(found, key=lambda g: g["version"])
    if best["kind"] != kind:
        raise GuideError(f"guide {guide_id}: it is a {best['kind']} guide, not {kind}")
    if best["status"] not in SENDABLE:
        raise GuideError(f"guide {guide_id}: it is {best['status']}; a person must review it before a step sends it")
    return best
