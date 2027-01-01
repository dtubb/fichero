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
SECTIONS = ("abbreviations", "letter_forms", "orthography", "formulas", "numerals_and_money", "layout", "transcription", "pitfalls")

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
    steps: Annotated[list[Literal["read", "review", "expand", "modernise"]], Field(min_length=1)]
    citations: Annotated[list[Citation], Field(min_length=1)]


class Guide(_Strict):
    id: _Id
    version: Annotated[int, Field(ge=1)]
    title: _Text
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

    @model_validator(mode="after")
    def _references_and_unique_ids(self) -> Guide:
        known = {s.id for s in self.sources}
        if len(known) != len(self.sources):
            raise ValueError("sources: two sources share an id")
        seen: set[str] = set()
        for section in SECTIONS:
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
    """Rules whose every citation is a source nobody read."""
    unread = {s["id"] for s in guide["sources"] if s["read"] == "not-read"}
    return [r for r in rules(guide) if all(c["kind"] == "literature" and c["source"] in unread for c in r["citations"])]


def rules_sent(guide: dict[str, Any]) -> list[dict[str, Any]]:
    """What a step sends: a shipped guide leaves out its unverified rules."""
    if guide["status"] != "shipped":
        return rules(guide)
    skip = {r["id"] for r in unverified_rules(guide)}
    return [r for r in rules(guide) if r["id"] not in skip]
