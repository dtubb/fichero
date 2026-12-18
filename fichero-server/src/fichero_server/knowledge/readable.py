"""Deterministic readable rendering of the KG (biography / regest / gazetteer).

spec: docs/contributor_manual/specs/kg-readable-representation.md

The Reiter & Dale NLG pipeline, built as small pure functions over KnowledgeClaim so the
whole thing is testable without a GUI, an engine, or an LLM. NOTHING here calls a model:
the prose is a pure function of stored claims (the `narrative_v1` LLM prompt is what this
replaces). Sentence-level composition already lives in `knowledge/paragraph.py`; this module
adds the entry/biography-scale stages around it (Reiter & Dale). Built so far:

  1. content determination — `select_entry_claims`: which claims belong in an entry.
  2. document structuring   — `order_claims`: chronological (time_start / date_values)
     or by source (document → page → offset).
  3. aggregation            — `aggregate_claims`: collapse claims sharing a subject
     IDENTITY, verb, AND language into distinct objects + place distribution, keeping
     every claim_id for citation. Wired into `render_entry` (#4839/#4649).
  5. referring expressions  — `_short_name`, and the name policy of `render_entry_with_mentions`: the page
     name in full once, then a recorded short name or, where the table allows, no subject.
  6. realisation            — `render_aggregation` / `_render_group_sentence`: phrase an
     Aggregation per language (the verb + objects stay the claim's own words; only the
     conjunction between objects and the place glue are language-table lookups).

Not yet built: stage 4 (lexicalisation — per-language verb lexicon) beyond the count/place
glue; deferred until the corpus's languages + real verb vocab are grounded (spec open Q).
See docs/contributor_manual/specs/kg-readable-representation.md for the pipeline + behaviors.
"""
from __future__ import annotations

import json
import re
import unicodedata

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Sequence

from fichero_server.knowledge._common import STATEMENT_ROLE_ORDER, order_statement_parts
from fichero_server.knowledge.paragraph import (
    _claim_object,
    _claim_sentence,
    _claim_subject,
    _claim_verb,
    _normalize,
    _sentence_end,
)
from fichero_server.models.knowledge import (
    AttributionRole,
    EntityType,
    ClaimCurationState,
    ClaimRelationType,
    EpistemicStatus,
    EvidenceBasis,
    KnowledgeClaim,
    KnowledgeClaimLink,
    KnowledgeEntity,
)


class Ordering(str, Enum):
    """How an entry's claims are sequenced (Reiter & Dale stage 2)."""

    chronological = "chronological"
    by_source = "by_source"


def select_entry_claims(
    claims: Sequence[KnowledgeClaim], entity_id: str
) -> list[KnowledgeClaim]:
    """Stage 1 — content determination.

    The claims that belong in ``entity_id``'s entry: those it is the subject of, plus those
    that mention it (``entity_ids``). Input order is preserved (structuring is stage 2's job).
    """
    return [
        claim
        for claim in claims
        if claim.subject_entity_id == entity_id or entity_id in (claim.entity_ids or [])
    ]


def _chronological_key(claim: KnowledgeClaim) -> tuple[bool, str]:
    # Undated claims sort last (True > False); dated claims sort by their start.
    # time_start is an ISO-ish string, so a lexical sort is date order. Ties keep
    # input order because Python's sort is stable. The spec dates a claim by its
    # event/attestation date, so when time_start is absent fall back to the
    # earliest `date_values` start (evidential dates) before treating it as undated.
    start = claim.time_start
    if not start and claim.date_values:
        starts = [dv.start for dv in claim.date_values if dv.start]
        if starts:
            start = min(starts, key=_sortable)
    start = _sortable(start or "")
    return (start == "", start)


def _by_source_key(claim: KnowledgeClaim) -> tuple[bool, str, str, int]:
    # Group by source document, then by position within it (page, then char offset),
    # so a reader can follow one record at a time. Sourceless (manually-asserted)
    # claims sort last.
    doc = claim.source_document_id or ""
    return (
        doc == "",
        doc,
        claim.source_page_label or "",
        claim.source_char_start if claim.source_char_start is not None else 0,
    )


def order_claims(
    claims: Sequence[KnowledgeClaim], ordering: Ordering
) -> list[KnowledgeClaim]:
    """Stage 2 — document structuring. Deterministic; never drops a claim."""
    if ordering == Ordering.chronological:
        return sorted(claims, key=_chronological_key)
    return sorted(claims, key=_by_source_key)


@dataclass
class Aggregation:
    """Stage 3 output — one (subject, verb, language) collapsed across its claims.

    Repetition becomes a count plus the distinct objects/places, so "witnessed the
    will, witnessed the sale, …" renders as one sentence. `claim_ids` keeps every
    contributing claim for citation (provenance is never lost by aggregating).
    `language` and `subject_entity_id` are the group's shared values (every member
    was grouped BECAUSE they match) — kept on the dataclass so a caller never has
    to re-derive what already gated the merge.
    """

    subject: str | None
    verb: str | None
    objects: list[str]
    places: list[str]
    count: int
    claim_ids: list[str]
    language: str | None = None
    subject_entity_id: str | None = None


def _claim_language(claim: KnowledgeClaim) -> str | None:
    return claim.source_languages[0] if claim.source_languages else None


def _fold(text: str) -> str:
    """Case- and accent-fold, the same normalization `svo_quality.py`/
    `spacy_svo.py` already use for closed-list matching in this codebase."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).casefold()


def _is_prepositional_object(obj: str | None, language: str | None) -> bool:
    """True when `obj`'s first word is a leading preposition in ITS OWN
    declared language (#4836).

    An object slot carries no ROLE today (`kg.read.object-slot-has-no-role`
    is an open, named GAP) -- a claim's object could be the recipient or the
    patient, distinguished today only by whichever preposition survived in
    the extracted text. Coordinating a prepositional object with a plain one
    under a conjunction reads as if both were the same kind of thing.
    Spanish makes this the gravest case: "a" marks a PERSON direct object, so
    "vendió la mina y a Pedro Mosquera" ("sold the mine and Pedro Mosquera")
    reads as Pedro being sold alongside the mine -- exactly the false
    sentence #4836 removed from EXTRACTION itself (7c6f1aae5); aggregation
    must not bring it back by a different route.

    Deliberately checks ONLY the claim's own language's table, never every
    table at once: Spanish "a" and the English indefinite article "a" are
    the same folded string, so checking both tables for an unlabelled claim
    would flag ordinary English objects ("a will", "a mine") as
    prepositional by accident. A claim with no declared language is not
    classified as prepositional by this check -- it can still be forced
    solo by ruling A (no resolved subject entity) or simply never collide
    with anything sharing its (subject, verb, language) key.
    """
    if not obj or not language:
        return False
    table = _TABLES.get(language)
    if table is None:
        return False
    first_word = obj.strip().split(" ", 1)[0]
    if not first_word:
        return False
    return _fold(first_word) in table["prepositions"]


def _is_solo_claim(claim: KnowledgeClaim) -> bool:
    """True when `claim` must never merge with any other claim.

    Three independent rulings (#4836), all "narrower and always true beats
    smoother and sometimes false": (A) a claim with no RESOLVED subject
    entity never merges -- text-only identity risks attributing one
    person's act to a namesake (a father and son sharing a written name);
    (B) a claim whose object is a prepositional phrase never merges with
    ANYTHING, including another prepositional-object claim -- see
    `_is_prepositional_object`.
    """
    if not claim.subject_entity_id:
        return True
    # (C) a claim that declares NO language never merges. Without a language
    # the prepositional check below cannot run (it reads only the claim's own
    # language's table, because Spanish "a" and the English article "a" fold
    # alike), so a recipient would merge after all, and the conjunction would
    # fall back to English glue inside a sentence in another language:
    # "vendió la mina and a Pedro Mosquera".
    # The same holds for a DECLARED language with no glue table ("fr"): it
    # would merge and take English "and" inside a French sentence. A language
    # this module cannot join in, it does not join. One test covers both.
    if _claim_language(claim) not in _TABLES:
        return True
    if _is_prepositional_object(_claim_object(claim), _claim_language(claim)):
        # a table that repeats the preposition before each object joins objects of one preposition
        # (`_subject_identity_key` keeps them apart from every other object)
        return not _TABLES[_claim_language(claim)].get("repeats_preposition", False)
    return False


def _subject_identity_key(claim: KnowledgeClaim) -> str:
    """A merge-safe identity for the claim's subject (#4839, #4836).

    A resolved subject entity id IS the identity -- namespaced ("id:") so
    it can never collide with anything else. A claim `_is_solo_claim` marks
    gets a key unique to ITSELF (its own id), which guarantees it groups
    alone: no other claim can ever share a randomly-generated claim id.
    """
    if _is_solo_claim(claim):
        return f"solo:{claim.id}"
    language = _claim_language(claim)
    if _is_prepositional_object(_claim_object(claim), language):
        return f"id:{claim.subject_entity_id}|{_fold(_claim_object(claim).split()[0])}"
    return f"id:{claim.subject_entity_id}"


def aggregate_claims(claims: Sequence[KnowledgeClaim]) -> list[Aggregation]:
    """Stage 3 — aggregation. Group claims by (subject IDENTITY, verb, language);
    within a group keep the count of claims and the DISTINCT objects. First-seen
    group order is preserved (ordering is stage 2's job; this doesn't re-sort). No
    claim is dropped — every id is retained for citation.

    Fixes folded in here, all against real corpus shapes, not just unwired
    (#4839, #4649, #4836): the key is subject-IDENTITY-aware, not text-only
    (see `_subject_identity_key`), so a same-named different entity never
    merges; the key includes the claim's own language, so a Spanish and an
    English claim that happen to normalize to the same subject/verb text
    never merge into one sentence with one glue language; a claim with no
    RESOLVED subject entity never merges with anything (`_is_solo_claim`
    ruling A — text-only identity is not safe enough to found a merge on);
    and a claim whose object is a prepositional phrase never merges with
    anything either (ruling B — `_is_prepositional_object`), because the
    real extraction shape stores a recipient as its own claim
    ("sold" / "to Pedro Mosquera") and coordinating that under "y"/"and"
    beside a plain patient reads as if they were the same kind of thing —
    in Spanish specifically, marking a PERSON as a coordinated direct
    object is the exact false sentence #4836 removed from extraction.
    """
    groups: dict[tuple[str, str, str | None], Aggregation] = {}
    order: list[tuple[str, str, str | None]] = []
    for claim in claims:
        subject = _claim_subject(claim)
        verb = _claim_verb(claim)
        obj = _claim_object(claim)
        language = _claim_language(claim)
        key = (_subject_identity_key(claim), _normalize(verb or ""), language)
        agg = groups.get(key)
        if agg is None:
            agg = Aggregation(
                subject=subject,
                verb=verb,
                objects=[],
                places=[],
                count=0,
                claim_ids=[],
                language=language,
                subject_entity_id=claim.subject_entity_id,
            )
            groups[key] = agg
            order.append(key)
        agg.count += 1
        agg.claim_ids.append(claim.id)
        if obj is not None and obj not in agg.objects:
            agg.objects.append(obj)
        place = claim.claim_location
        if place and place not in agg.places:
            agg.places.append(place)
    return [groups[key] for key in order]


# Stage 6 — realisation. A language's words are one JSON file in `resources/language_tables/`
# (`<language>.json`), read once at import and validated: joining word, place word, count word,
# leading prepositions and contractions. The verb + objects come from the claim's own SVO (already
# in the source's language — we never translate). Add a language by adding a file; a language with
# no file is never joined (`_is_solo_claim`) and takes no word from another language.
LANGUAGE_TABLES_DIR = Path(__file__).resolve().parent.parent / "resources" / "language_tables"
_TABLE_STRINGS = ("and", "at", "times")


_DATE_PATTERNS = ("day", "month", "year", "span", "about", "after", "before")


def _check_date_words(name: str, dates: object) -> None:
    """A table's `dates` is the seven level patterns, `inferred` (holding `{date}`), `undated` and twelve month names."""
    if not isinstance(dates, dict):
        raise ValueError(f"{name}: dates must be an object")
    for key in (*_DATE_PATTERNS, "inferred", "undated"):
        if not isinstance(dates.get(key), str) or not dates[key]:
            raise ValueError(f"{name}: dates.{key} must be a non-empty string")
    if "as_of" in dates and (not isinstance(dates["as_of"], str) or "{year}" not in dates["as_of"]):
        raise ValueError(f"{name}: dates.as_of must hold {{year}}")
    if "{date}" not in dates["inferred"]:
        raise ValueError(f"{name}: dates.inferred must hold {{date}}")
    if "before_year_one" in dates and (not isinstance(dates["before_year_one"], str) or "{year}" not in dates["before_year_one"]):
        raise ValueError(f"{name}: dates.before_year_one must hold {{year}}")
    months = dates.get("months")
    if not isinstance(months, list) or len(months) != 12 or not all(isinstance(m, str) and m for m in months):
        raise ValueError(f"{name}: dates.months must be twelve names")


_PLACE_WORDS = ("at", "document", "inferred", "relative")


def _check_place_words(name: str, places: object) -> None:
    """A table's `places` is four patterns, each holding `{place}`."""
    if not isinstance(places, dict):
        raise ValueError(f"{name}: places must be an object")
    for key in _PLACE_WORDS:
        if not isinstance(places.get(key), str) or "{place}" not in places[key]:
            raise ValueError(f"{name}: places.{key} must be a string holding {{place}}")


def _check_doubt_words(name: str, doubt: object) -> None:
    """A table's `doubt` is the hedge, the one-source words, `sources` holding `{count}`, twelve number words and
    the two attributions of a dispute."""
    if not isinstance(doubt, dict):
        raise ValueError(f"{name}: doubt must be an object")
    for key in ("hedge", "one_source", "sources", "according_one", "according_other", "according", "a_source"):
        if not isinstance(doubt.get(key), str) or not doubt[key]:
            raise ValueError(f"{name}: doubt.{key} must be a non-empty string")
    if doubt["according"].count("{source}") != 1:
        raise ValueError(f"{name}: doubt.according must hold {{source}} once")
    if "{count}" not in doubt["sources"]:
        raise ValueError(f"{name}: doubt.sources must hold {{count}}")
    numbers = doubt.get("numbers")
    if not isinstance(numbers, list) or len(numbers) != 12 or not all(isinstance(n, str) and n for n in numbers):
        raise ValueError(f"{name}: doubt.numbers must be twelve words")


_FRAME_GENDERS = ("any", "f", "m")


def _check_frames(name: str, frames: object) -> dict[str, dict]:
    """A table's `frames` maps a verb to `{"rest": bool, "forms": {"any"|"f"|"m": {"verb": words, "by": word}}}`;
    returned with the verbs folded."""
    if not isinstance(frames, dict):
        raise ValueError(f"{name}: frames must be an object")
    folded: dict[str, dict] = {}
    for verb, frame in frames.items():
        forms = frame.get("forms") if isinstance(frame, dict) else None
        if not isinstance(forms, dict) or not forms or not set(forms) <= set(_FRAME_GENDERS):
            raise ValueError(f"{name}: frames.{verb}.forms must have forms for any, f or m")
        if not isinstance(frame.get("rest", False), bool):
            raise ValueError(f"{name}: frames.{verb}.rest must be true or false")
        for key, form in forms.items():
            if not isinstance(form, dict) or not all(isinstance(form.get(k), str) and form[k] for k in ("verb", "by")):
                raise ValueError(f"{name}: frames.{verb}.forms.{key} must hold `verb` and `by` words")
        folded[_fold(verb)] = frame
    return folded


def load_language_tables(directory: Path) -> dict[str, dict]:
    """Every `<language>.json` in `directory`, keyed by language; a file with a missing or mistyped
    key, or named for a language other than its own `language` field, raises ValueError."""
    tables: dict[str, dict] = {}
    for path in sorted(Path(directory).glob("*.json")):
        table = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(table, dict) or table.get("language") != path.stem:
            raise ValueError(f"{path.name}: `language` must be {path.stem!r}")
        if not all(isinstance(table.get(k), str) and table[k] for k in _TABLE_STRINGS):
            raise ValueError(f"{path.name}: {', '.join(_TABLE_STRINGS)} must be non-empty strings")
        prepositions = table.get("prepositions")
        if not isinstance(prepositions, list) or not all(isinstance(w, str) and w for w in prepositions):
            raise ValueError(f"{path.name}: prepositions must be a list of words")
        contractions = table.get("contractions")
        if not isinstance(contractions, dict) or not all(
            isinstance(k, str) and len(k.split()) == 2 and isinstance(v, str) and v for k, v in contractions.items()
        ):
            raise ValueError(f"{path.name}: contractions must map two words to one")
        if not isinstance(table.get("subject_may_drop", False), bool):
            raise ValueError(f"{path.name}: subject_may_drop must be true or false")
        if not isinstance(table.get("repeats_preposition", False), bool):
            raise ValueError(f"{path.name}: repeats_preposition must be true or false")
        articles = table.get("articles", {})
        if not isinstance(articles, dict) or not all(k in ("any", "f", "m") and isinstance(v, str) and v for k, v in articles.items()):
            raise ValueError(f"{path.name}: articles must map any, f or m to a word")
        dating = table.get("dating_verbs", [])
        if not isinstance(dating, list) or not all(isinstance(w, str) and w for w in dating):
            raise ValueError(f"{path.name}: dating_verbs must be a list of verbs")
        places = table.get("places")
        if places is not None:
            _check_place_words(path.name, places)
        dates = table.get("dates")
        if dates is not None:
            _check_date_words(path.name, dates)
        doubt = table.get("doubt")
        if doubt is not None:
            _check_doubt_words(path.name, doubt)
        frames = _check_frames(path.name, table["frames"]) if "frames" in table else {}
        tables[path.stem] = {
            **table,
            "frames": frames,
            "articles": articles,
            "dating_verbs": {_fold(v) for v in dating},
            "prepositions": {_fold(w) for w in prepositions},
            "contractions": {_fold(k): v for k, v in contractions.items()},
        }
    return tables


_TABLES = load_language_tables(LANGUAGE_TABLES_DIR)

_DATE_PARTS = re.compile(r"^(-?\d{1,4})(?:-(\d{2}))?(?:-(\d{2}))?")


def _sortable(start: str) -> str:
    """`start` with its year padded to four digits, so that 875 sorts before 1200 as text; a year
    before year 1 (`-43`) sorts before every later year, the more negative first."""
    parts = _DATE_PARTS.match(start)
    if not parts:
        return start
    year = int(parts.group(1))
    rest = start[len(parts.group(1)):]
    return f"-{9999 + year:04d}{rest}" if year < 0 else f"{year:04d}{rest}"


def _year_text(year: str, words: dict) -> str | None:
    """`year` as printed: its number, or for a year before year 1 the table's `before_year_one` pattern
    holding `{year}`; None when the table has no such pattern."""
    number = int(year)
    if number >= 0:
        return str(number)
    pattern = words.get("before_year_one")
    return pattern.format(year=-number) if pattern else None


def _claim_date(claim: KnowledgeClaim, language: str | None) -> dict | None:
    """The date of `claim` in `language`'s table as {text, level, basis, as_written}; None when the
    claim has no readable date or the language's table holds no date words.

    The point is `time_start` (with `time_end`, `time_precision`), else the first date value. The
    level is the one held, never finer: a start with no stored level is a year; `circa`, `open_end`
    and `open_start` of that date value are read as the table's about / after / before rows (said at
    the year); a start and end in different years is a span. A date value whose basis is inferred is
    followed by the table's inferred words. `as_written` is that date value's label.
    """
    words = (_TABLES.get(language or "") or {}).get("dates")
    if not words:
        return None
    value = claim.date_values[0] if claim.date_values else None
    if claim.time_start:
        start, end, precision = claim.time_start, claim.time_end, claim.time_precision
        if value is not None and value.start != claim.time_start:
            value = None
    elif value is not None and value.start:
        start, end, precision = value.start, value.end, value.precision
    elif claim.claim_recorded_at and "as_of" in words and _DATE_PARTS.match(claim.claim_recorded_at):
        # the document's own date: said as of that year, never as the date of the event
        year = _year_text(_DATE_PARTS.match(claim.claim_recorded_at).group(1), words)
        if year is None:
            return None
        return {"text": words["as_of"].format(year=year), "level": "as_of", "basis": None, "as_written": None}
    else:
        return None
    parts = _DATE_PARTS.match(start)
    if not parts:
        return None
    year, month, day = parts.group(1), parts.group(2), parts.group(3)
    end_year = (_DATE_PARTS.match(end).group(1) if end and _DATE_PARTS.match(end) else year)
    if value is not None and value.circa:
        level = "about"
    elif value is not None and value.open_end:
        level = "after"
    elif value is not None and value.open_start:
        level = "before"
    elif end_year != year:
        level = "span"
    elif precision == "day" and month and day:
        level = "day"
    elif precision == "month" and month:
        level = "month"
    else:
        level = "year"
    printed_year, printed_end = _year_text(year, words), _year_text(end_year, words)
    if printed_year is None or printed_end is None:
        return None
    month_name = words["months"][int(month) - 1] if month and 1 <= int(month) <= 12 else ""
    if level in ("day", "month") and not month_name:
        level = "year"
    text = words[level].format(year=printed_year, end_year=printed_end, month=month_name, day=str(int(day or 0)))
    inferred = value is not None and value.basis == EvidenceBasis.inferred
    if inferred:
        text = words["inferred"].format(date=text)
    return {
        "text": text,
        "level": level,
        "basis": value.basis.value if value is not None else None,
        "as_written": value.label if value is not None else None,
    }


def _claim_place(claim: KnowledgeClaim, language: str | None) -> dict | None:
    """The place of `claim` in `language`'s table as {text, label, basis, entity_id, origin}; None when
    the claim has no place, the table holds no place words, or the object already says the place.

    The place is `claim_location`, else the first place value's label. The basis is that place value's
    when it is the one read (its label is the location, or there is no location). A place value
    that is relative to another is said as written after the table's relative word; a basis
    source-anchored is said as the document's place, an inferred one with the inferred words,
    anything else plainly. `entity_id` is filled by the caller.
    """
    words = (_TABLES.get(language or "") or {}).get("places")
    if not words:
        return None
    value = claim.place_values[0] if claim.place_values else None
    label = " ".join((claim.claim_location or (value.label if value else "")).split())
    if not label:
        return None
    read = value if value is not None and (not claim.claim_location or value.label == claim.claim_location) else None
    if _fold(label) in _fold(_claim_object(claim) or ""):
        return None
    if read is not None and read.relative is not None:
        kind = "relative"
    elif read is not None and read.basis == EvidenceBasis.source_anchored:
        kind = "document"
    elif read is not None and read.basis == EvidenceBasis.inferred:
        kind = "inferred"
    else:
        kind = "at"
    return {
        "text": words[kind].format(place=label),
        "label": label,
        "basis": read.basis.value if read is not None else None,
        "entity_id": None,
        "origin": f"claim:{claim.id}:{'claim_location' if claim.claim_location else 'place_values'}",
    }


# ponytail: the engine has no confidence band of its own; this is the low edge of the app's
# `ConfidenceBand` (below 0.4). One band for both when the engine gets one (#4751).
LOW_BAND = 0.4


def _person_decided(claim: KnowledgeClaim) -> bool:
    return claim.curation_state == ClaimCurationState.curated or claim.epistemic_status == EpistemicStatus.confirmed


def _unsure(claim: KnowledgeClaim) -> bool:
    """Tentative, or a confidence whose source is `measured` below `LOW_BAND`; an unmeasured figure is no doubt."""
    measured_low = claim.confidence_source == "measured" and claim.confidence < LOW_BAND
    return claim.epistemic_status == EpistemicStatus.tentative or measured_low


def _doubt(claims: list[KnowledgeClaim]) -> str:
    """The doubt of one clause's statements by rules 2, 4, 5 and 6 of the spec's table: `one_source_unsure`
    when no person decided any of them, they rest on exactly one document and every one is `_unsure`;
    else `none`."""
    if any(_person_decided(c) for c in claims) or _sources(claims) != 1:
        return "none"
    return "one_source_unsure" if all(_unsure(c) for c in claims) else "none"


def _doubt_words(language: str | None) -> dict | None:
    return (_TABLES.get(language or "") or {}).get("doubt")


def _doubt_pieces(claims: list[KnowledgeClaim], language: str | None, ids: list[str]) -> list[tuple[str, str, list[str]]]:
    """The words that follow a clause's object: the table's one-source words for a `one_source_unsure`
    clause; the count of its documents, in the table's number words up to twelve and digits after, for
    two or more when no person decided; else none."""
    words = _doubt_words(language)
    if not words or any(_person_decided(c) for c in claims):
        return []
    if _doubt(claims) == "one_source_unsure":
        return [(words["one_source"], f"table:{language}:one_source", ids)]
    count = _sources(claims)
    if count < 2:
        return []
    number = words["numbers"][count - 1] if count <= len(words["numbers"]) else str(count)
    return [(words["sources"].format(count=number), f"table:{language}:sources", ids)]


_NAMING_ROLES = (AttributionRole.asserter, AttributionRole.reporter, AttributionRole.source_document)
#: Kinds whose agency is the source's proposition, never Fichero's (`ontology.agency.recorded-as-stated-never-asserted`):
#: every kind but a person and the unclassified `other`, whose kind is not known.
_UNATTRIBUTED_KINDS = (EntityType.person, EntityType.other)


def _voice(claim: KnowledgeClaim) -> tuple[str, str] | None:
    """The short form the statement names its source or speaker by, and the field it is read from:
    `claim_speaker`, else `speaker_name`, else the label (or name) of the first asserter, reporter or
    source-document step of its attribution chain; None when it names none."""
    for field in ("claim_speaker", "speaker_name"):
        value = " ".join((getattr(claim, field) or "").split())
        if value:
            return value, field
    for step in sorted(claim.attribution_chain, key=lambda s: s.order):
        value = " ".join((step.label or step.name or "").split())
        if step.role in _NAMING_ROLES and value:
            return value, "attribution_chain"
    return None


def _reported(claim: KnowledgeClaim) -> bool:
    """A source reports the statement (a reporter in its attribution chain): it is the source's, never asserted."""
    return any(step.role == AttributionRole.reporter for step in claim.attribution_chain)


def _according_pieces(language: str, claim_id: str, voice: tuple[str, str] | None, ids: list[str]) -> list[tuple[str, str, list[str]]]:
    """The table's "according to {source}" as pieces: its words, then the voice (a claim field) or the
    table's generic source."""
    before, after = _TABLES[language]["doubt"]["according"].split("{source}")
    text, origin = (voice[0], f"claim:{claim_id}:{voice[1]}") if voice else (
        _TABLES[language]["doubt"]["a_source"], f"table:{language}:a_source")
    pieces = [(before.strip(), f"table:{language}:according", ids), (text, origin, ids)]
    if after.strip():
        pieces.append((after.strip(), f"table:{language}:according", ids))
    return [p for p in pieces if p[0]]


def _attribution(db, claims: list[KnowledgeClaim], language: str | None, cache: dict) -> tuple[list[tuple[str, str, list[str]]], str] | None:
    """The pieces that open an attributed sentence, or None. A sentence is attributed when a statement of
    it names its source, is reported by one, or has an agent that is not a person (its subject entity's
    kind is neither person nor unclassified). A language with no doubt words says nothing. A group
    that holds one such statement is attributed whole, never asserted."""
    if language not in _TABLES or not _doubt_words(language):
        return None
    voice = next((v for v in map(_voice, claims) if v), None)
    owner = next((c for c in claims if _voice(c) == voice), claims[0])

    def non_person(claim: KnowledgeClaim) -> bool:
        key = claim.subject_entity_id
        if key and key not in cache:
            cache[key] = db.get(KnowledgeEntity, key)
        entity = cache.get(key)
        return entity is not None and entity.entity_type not in _UNATTRIBUTED_KINDS

    if not (voice or any(_reported(c) or non_person(c) for c in claims)):
        return None
    ids = [c.id for c in claims]
    return _according_pieces(language, owner.id, voice, ids) + [(",", "punctuation", ids)], owner.id


def _attribute_sentence(
    text: str, clauses: list[dict], segments: list[dict], pieces: list[tuple[str, str, list[str]]],
    group_claims: list[KnowledgeClaim], capital: bool,
) -> tuple[str, list[dict], list[dict]]:
    """`text` opened with the attribution `pieces` (offsets within the sentence moved on). The sentence's own
    first word keeps its case only when it is a name (the subject's or an entity's)."""
    head, head_segments = _join_pieces(pieces)
    names = {f"claim:{c.id}:{_role_field(c, 'subject')}" for c in group_claims}
    if segments and not (segments[0]["origin"] in names or segments[0]["origin"].split(":")[0] in ("name", "entity")):
        text = text[:1].lower() + text[1:]
    head = head[:1].upper() + head[1:] if capital else head[:1].lower() + head[1:]
    shift = len(head) + 1
    return (
        f"{head} {text}",
        [{**c, "start": c["start"] + shift, "end": c["end"] + shift} for c in clauses],
        [*head_segments, *({**g, "start": g["start"] + shift, "end": g["end"] + shift} for g in segments)],
    )


def _date_origin(claim: KnowledgeClaim) -> str:
    return f"claim:{claim.id}:{'time_start' if claim.time_start else 'date_values'}"


def _join_list(items: list[str], conjunction: str) -> str:
    """"A, B y C" / "A, B and C" — the last item joined by the language's conjunction."""
    parts = [p for p in items if p]
    if not parts:
        return ""
    if len(parts) == 1:
        return parts[0]
    return f"{', '.join(parts[:-1])} {conjunction} {parts[-1]}"


def _without_repeated_preposition(verb: str | None, obj: str, language: str | None) -> str:
    """"arrived at" + "at Andagoya" reads "arrived at at Andagoya" (#5008): extraction left the
    preposition on BOTH sides. When the verb's last word and the object's first word are the same
    preposition in this language's own table, say it once. Only ever drops the object's copy of a
    word that is a preposition, never any other text (an English "a" is not in `en`'s table)."""
    if not verb or not obj:
        return obj
    table = _TABLES.get(language or "", {}).get("prepositions", set())
    last = _fold(verb.split()[-1]) if verb.split() else ""
    first, _, rest = obj.strip().partition(" ")
    if rest and last in table and _fold(first) == last:
        return rest.strip()
    return obj


def _seam(verb: str, obj: str, language: str | None, *, contract: bool) -> tuple[str, str | None, str, str]:
    """The seam of a verb and its object in `language`'s table: (verb, contraction, object, contraction
    key). A preposition ending the verb and starting the object is said once (the object's copy is
    dropped); with `contract`, a verb ending in a table's first word and an object starting with its
    second ("de" + "el") become the table's contraction ("del") with both words dropped from their
    pieces. Each returned piece is a part of the stored text, left whole when the table has no say."""
    table = _TABLES.get(language or "")
    verb_words, obj_words = verb.split(), obj.split()
    if table is None or not verb_words or len(obj_words) < 2:
        return verb, None, obj, ""
    last, first = _fold(verb_words[-1]), _fold(obj_words[0])
    if contract and len(verb_words) > 1 and f"{last} {first}" in table["contractions"]:
        return " ".join(verb_words[:-1]), table["contractions"][f"{last} {first}"], " ".join(obj_words[1:]), f"{last} {first}"
    if last in table["prepositions"] and first == last:
        return verb, None, " ".join(obj_words[1:]), ""
    return verb, None, obj, ""


def _own_contraction(obj: str, language: str | None) -> tuple[str, str] | None:
    """(contraction, key) when `obj` opens with a preposition and an article the table contracts and the table
    repeats the preposition before each object ("de el rey" -> "del"); None otherwise."""
    table = _TABLES.get(language or "")
    words = obj.split()
    if table is None or not table.get("repeats_preposition", False) or len(words) < 3:
        return None
    key = f"{_fold(words[0])} {_fold(words[1])}"
    return (table["contractions"][key], key) if key in table["contractions"] else None


def render_aggregation(agg: "Aggregation", language: str) -> str:
    """Stage 6 — realise one Aggregation into a sentence in `language`.

    `language` is REQUIRED. It defaulted to "es" until 2026-09-26, which meant a
    caller who simply forgot it got Spanish glue around English words and no
    error — the exact silent-wrong-default that `kg.read.source-language-only`
    forbids. Nothing in the engine called it without a language (every caller
    passes `agg.language`), so requiring it broke nothing and closed the trap
    before the first caller fell into it.

    Deterministic, no LLM. The subject/verb are the claim's own words (source
    language); this only phrases the conjunction between objects and the
    place distribution.

    #4649 fix: this used to print a bare COUNT ("witnessed 2 times") instead
    of the objects whenever count > 1 -- accurate but useless, since "2
    times" says nothing about WHAT. The objects are always listed now,
    joined by the language's own conjunction (`_TABLES`); the count
    itself is redundant once every distinct object is named (the reader can
    count the list), so it is dropped rather than kept as decoration that
    could drift from the list beside it.
    """
    glue = _TABLES.get(language, _TABLES["en"])
    head = " ".join(part for part in (agg.subject, agg.verb) if part).strip()
    if agg.objects:
        objects = [_without_repeated_preposition(agg.verb, agg.objects[0], language), *agg.objects[1:]]
        body = f"{head} {_join_list(objects, glue['and'])}".strip()
    else:
        body = head
    if not body:
        return ""
    if agg.places:
        body = f"{body} ({glue['at']} {_join_list(agg.places, glue['and'])})"
    return body if body.endswith(".") else body + "."


# --- the entry composer (kg.read.biography, #4832; aggregation wired in #4839/#4649) --
#
# render_entry(db, entity_id) is the FIRST caller of stages 1/2/3/5/6 above, and the
# seam `kg.read.one-renderer` names as the target: the app is meant to draw sentences[]
# from this, replacing its own bespoke loops. Claims sharing a subject IDENTITY and a
# verb (and language -- see `aggregate_claims`) now merge into ONE sentence listing
# every distinct object; `claim_ids` grows to every contributing claim rather than
# staying trivially one-per-sentence.


def _entry_sort_key(claim: KnowledgeClaim) -> tuple[bool, str, object, str]:
    """claim date, then created_at, then id (team instruction) -- fully deterministic
    regardless of DB scan order, unlike `order_claims`'s stable-sort-preserves-input
    behavior for same-date claims."""
    start = claim.time_start
    if not start and claim.date_values:
        starts = [dv.start for dv in claim.date_values if dv.start]
        if starts:
            start = min(starts, key=_sortable)
    return (not bool(start), _sortable(start or ""), claim.created_at, claim.id)


def _entity_role(claim: KnowledgeClaim, entity_id: str, entity_names: list[str]) -> str:
    """subject | object | mention -- which part the PAGE entity plays in `claim`.

    No object-entity link is stored at extraction time yet
    (`kg.read.object-slot-has-no-role` is an open, named GAP), so "object" is inferred
    here by checking whether the page entity's own canonical name or an alias appears
    in the claim's object phrase -- a pragmatic stand-in, not the eventual stored role.
    """
    if claim.subject_entity_id == entity_id:
        return "subject"
    obj = _claim_object(claim)
    if obj:
        obj_norm = _normalize(obj)
        # Whole-word match: a page for "Ana" is not the object of a claim
        # about "Anastasia".
        if any(
            name and re.search(rf"(?<!\w){re.escape(_normalize(name))}(?!\w)", obj_norm)
            for name in entity_names
        ):
            return "object"
    return "mention"


def _group_role(
    group_claims: list[KnowledgeClaim], entity_id: str, entity_names: list[str]
) -> str:
    """The page entity's role across every claim a merged sentence draws from.

    A merge groups on subject IDENTITY, so if the page entity IS that subject
    every member already says "subject" -- but when the page entity is not
    the subject, its role can still vary claim-to-claim (one merged object
    phrase may literally name it, another may not). "subject" wins over
    "object" wins over "mention", so a real involvement is never demoted to
    a generic mention just because one merged claim's object text didn't
    happen to repeat the page entity's name.
    """
    roles = {_entity_role(c, entity_id, entity_names) for c in group_claims}
    if "subject" in roles:
        return "subject"
    if "object" in roles:
        return "object"
    return "mention"


def _render_group_sentence(agg: "Aggregation", representative: KnowledgeClaim) -> str:
    """Realise one aggregation group into a sentence for `render_entry`.

    A group of one claim renders exactly as `_claim_sentence` always has --
    no behavior change for the common, unmerged case, and the fallback to
    the claim's own stored `text` when it has no complete S-V-O triple
    still applies. A group of MORE than one lists every distinct object,
    joined by the group's own language's conjunction (`_TABLES`;
    unknown language falls back to the English glue table, same fallback
    `render_aggregation` already uses) -- never a bare count (#4649: a count
    is exactly what used to replace the objects), and never reworded: each
    object string is the claim's own extracted phrase, untouched.
    """
    if agg.count == 1:
        return _claim_sentence(representative)

    glue = _TABLES.get(agg.language or "", _TABLES["en"])
    joined_objects = _join_list(agg.objects, glue["and"])
    parts = order_statement_parts(agg.subject, agg.verb, joined_objects)
    if len(parts) >= 2:
        return _sentence_end(" ".join(parts))
    # No complete statement even after merging (e.g. no verb recognized at
    # all) -- fall back to the first contributing claim's own sentence
    # rather than silently dropping the whole group.
    return _claim_sentence(representative)


_ROLE_FIELDS = {
    "subject": ("subject_canonical", "svo_subject"),
    "verb": ("predicate_verb", "svo_verb"),
    "object": ("object_phrase", "svo_object"),
}


def _role_field(claim: KnowledgeClaim, role: str) -> str:
    """The stored field the claim's `role` text comes from (the first one set, as `_claim_subject` etc. read)."""
    return next(name for name in _ROLE_FIELDS[role] if getattr(claim, name))


def _claim_pieces(claim: KnowledgeClaim) -> list[tuple[str, str]]:
    """`_claim_sentence` as (text, origin) pieces joined by single spaces, a "." piece last when added.

    A piece's text is the stored field with whitespace collapsed, or a part of it where the language's
    table fixes the seam of verb and object (`_seam`). A statement in a language with no table keeps
    the year of its start date, in digits and brackets, after the object.
    """
    values = {
        "subject": _claim_subject(claim),
        "verb": _claim_verb(claim),
        "object": _claim_object(claim),
    }
    lang = _claim_language(claim)
    pieces: list[tuple[str, str]] = []
    if values["verb"] and values["object"]:
        verb, contraction, obj, key = _seam(values["verb"], values["object"], lang, contract=True)
        values = {**values, "verb": verb, "object": obj}
        contraction_piece = [(contraction, f"table:{lang}:{key}")] if contraction else []
    else:
        contraction_piece = []
    for role in STATEMENT_ROLE_ORDER:
        if values[role]:
            pieces.append((values[role], f"claim:{claim.id}:{_role_field(claim, role)}"))
            if role == "verb":
                pieces.extend(contraction_piece)
    hedge = (_doubt_words(lang) or {}).get("hedge") if _doubt([claim]) == "one_source_unsure" else None
    if len(pieces) < 2:
        text = " ".join(claim.text.split())
        if text:
            pieces = [(text, f"claim:{claim.id}:text")]
            if hedge:  # no subject to follow: the hedge closes the stored text
                pieces.append((hedge.rstrip(","), f"table:{lang}:hedge"))
    elif hedge and values["subject"]:
        pieces.insert(1, (hedge, f"table:{lang}:hedge"))
    date = _claim_date(claim, lang)
    dates_the_thing = _fold(values["verb"] or "") in (_TABLES.get(lang or "") or {}).get("dating_verbs", ())
    if pieces and date and dates_the_thing and values["object"]:
        # a statement that dates the thing: its dates follow the object, they do not open the sentence
        at = next(i for i, (_, o) in enumerate(pieces) if o == f"claim:{claim.id}:{_role_field(claim, 'object')}")
        pieces.insert(at + 1, (f"({date['text']})", _date_origin(claim)))
    elif pieces and date:
        pieces.insert(0, (f"{date['text'][0].upper()}{date['text'][1:]},", _date_origin(claim)))
    place = _claim_place(claim, lang)
    if pieces and place:
        pieces.append((place["text"], place["origin"]))
    year = (claim.time_start or "")[:4]
    if pieces and lang not in _TABLES and year.isdigit():
        pieces.append((f"({year})", f"claim:{claim.id}:time_start"))
    if pieces:
        pieces.extend((text, origin) for text, origin, _ in _doubt_pieces([claim], lang, []))
    if pieces and not pieces[-1][0].endswith((".", "!", "?")):
        pieces.append((".", "punctuation"))
    return pieces


def _join_pieces(pieces: list[tuple[str, str, list[str]]]) -> tuple[str, list[dict]]:
    """Text and segments (offsets within the text) from the same pieces. A piece starting with "." or ","
    is attached without a space."""
    text = ""
    segments: list[dict] = []
    for piece, origin, ids in pieces:
        if text and not piece.startswith((".", ",")):
            text += " "
        start = len(text)
        text += piece
        segments.append({"start": start, "end": len(text), "origin": origin, "claim_ids": list(ids)})
    return text, segments


def _group_state(claims: list[KnowledgeClaim]) -> str:
    return "reviewed" if all(_person_decided(c) for c in claims) else "proposed"


def _sources(claims: list[KnowledgeClaim]) -> int:
    return len({d for c in claims for d in (c.source_document_id, *c.source_ids) if d})


def _units(group_claims: list[KnowledgeClaim], language: str | None) -> list[tuple[str, list[KnowledgeClaim]]]:
    """The units of one group as (object, statements), first seen first: statements with the same object
    and the same date as `language`'s table says it are one unit. A statement with no object joins the first."""
    units: dict[tuple[str, str | None], list[KnowledgeClaim]] = {}
    for claim in group_claims:
        obj = _claim_object(claim)
        if obj:
            units.setdefault((obj, (_claim_date(claim, language) or {}).get("text")), []).append(claim)
    result = [(obj, members) for (obj, _), members in units.items()]
    if result:
        result[0][1].extend(c for c in group_claims if not _claim_object(c))
    return result


def _same_object_units(
    objects: list[tuple[str, list[KnowledgeClaim]]], lang: str
) -> list[tuple[str, list[list[KnowledgeClaim]]]]:
    """`objects` (`_units`) with the units of one object said twice, each with its own date, gathered as one entry
    (object, its units in order); a unit with no date stays an entry of its own."""
    found: list[tuple[str, list[list[KnowledgeClaim]]]] = []
    for obj, members in objects:
        dated = _claim_date(members[0], lang) is not None
        same = next((e for e in found if dated and e[0] == obj and _claim_date(e[1][0][0], lang)), None)
        if same:
            same[1].append(members)
        else:
            found.append((obj, [members]))
    return found


def _repeated_object_pieces(
    pieces: list[tuple[str, str, list[str]]], at: int, units: list[list[KnowledgeClaim]], lang: str
) -> list[tuple[int, list[KnowledgeClaim], int]]:
    """The pieces after an object said once for several dated units, appended to `pieces`: "(dos veces, en 1724 y
    1726)", the count in the table's number words, a first word every date shares said once. Returns one mark
    per unit: the object and the first date for the first unit, a joining word and its date for each next."""
    table = _TABLES[lang]
    count = len(units)
    numbers = (table.get("doubt") or {}).get("numbers") or []
    number = numbers[count - 1] if count <= len(numbers) else str(count)
    dates = [_claim_date(u[0], lang)["text"] for u in units]
    lead = dates[0].split()[0]
    shared = all(d.split()[0] == lead and len(d.split()) > 1 for d in dates)
    all_ids = [m.id for u in units for m in u]
    pieces.append((f"({number} {table['times']},", f"table:{lang}:times", all_ids))
    marks = []
    for k, (unit, text) in enumerate(zip(units, dates)):
        first = len(pieces)
        if k and k == count - 1:
            pieces.append((table["and"], f"table:{lang}:and", all_ids))
        elif k:
            pieces.append((",", "punctuation", all_ids))
        shown = text.split(" ", 1)[1] if k and shared else text
        pieces.append((shown + (")" if k == count - 1 else ""), _date_origin(unit[0]), [m.id for m in unit]))
        marks.append((at if k == 0 else first, unit, len(pieces) - 1))
    return marks


def _merged_pieces(
    agg: "Aggregation", group_claims: list[KnowledgeClaim]
) -> tuple[list[tuple[str, str, list[str]]], list[tuple[int, list[KnowledgeClaim], int]]] | None:
    """The pieces of a merged sentence as `_render_group_sentence` joins them, and (index of the object
    piece, claims, index of the last piece of the object) per unit (`_units`), whose date, when it has
    one, follows it in brackets; None when the group has no complete statement. A place every statement
    has is said once at the end; otherwise each object's own places follow it, before its date."""
    ids = list(agg.claim_ids)
    first = group_claims[0]
    lang = agg.language if agg.language in _TABLES else "en"
    objects = _units(group_claims, lang)
    head = [
        (agg.subject, f"claim:{first.id}:{_role_field(first, 'subject')}", ids) if agg.subject else None,
        (agg.verb, f"claim:{first.id}:{_role_field(first, 'verb')}", ids) if agg.verb else None,
    ]
    pieces = [p for p in head if p]
    if len(pieces) + bool(objects) < 2:
        return None
    hedge = (_doubt_words(lang) or {}).get("hedge")
    if hedge and agg.subject and any(_doubt(members) == "one_source_unsure" for _, members in objects):
        pieces.insert(1, (hedge, f"table:{lang}:hedge", ids))
    marks: list[tuple[int, list[KnowledgeClaim], int]] = []
    # a place every statement shares is said once at the end; otherwise each object is followed by its own
    texts = {(_claim_place(c, lang) or {}).get("text") for c in group_claims}
    one_place = len(texts) == 1 and None not in texts
    entries = _same_object_units(objects, lang)
    for i, (obj, units) in enumerate(entries):
        members = [m for unit in units for m in unit]
        if agg.verb:
            verb, contraction, shown, key = _seam(agg.verb, obj, lang, contract=i == 0)
            if i == 0 and contraction:
                pieces[-1] = (verb, pieces[-1][1], ids)
                pieces.append((contraction, f"table:{lang}:{key}", ids))
        else:
            shown = obj
        own = _own_contraction(obj, lang) if _is_prepositional_object(obj, lang) else None
        if own:
            shown = " ".join(obj.split()[2:])
        if i == len(entries) - 1 and i:
            pieces.append((_TABLES[lang]["and"], f"table:{lang}:and", ids))
        elif i:
            pieces.append((",", "punctuation", ids))
        if own:
            pieces.append((own[0], f"table:{lang}:{own[1]}", ids))
        pieces.append((shown, f"claim:{members[0].id}:{_role_field(members[0], 'object')}", [m.id for m in members]))
        at = len(pieces) - 1
        if not one_place:
            pieces.extend(_place_pieces(members, lang, ids))
        if len(units) > 1:
            marks.extend(_repeated_object_pieces(pieces, at, units, lang))
        else:
            date = _claim_date(members[0], lang)
            if date:
                pieces.append((f"({date['text']})", _date_origin(members[0]), [m.id for m in members]))
            marks.append((at, members, len(pieces) - 1))
        pieces.extend(_doubt_pieces(members, lang, [m.id for m in members]))
        marks[-1] = (marks[-1][0], marks[-1][1], len(pieces) - 1)
    if one_place:
        pieces.extend(_place_pieces(group_claims, lang, ids))
    if not pieces[-1][0].endswith((".", "!", "?")):
        pieces.append((".", "punctuation", ids))
    return pieces, marks


def _place_pieces(claims: list[KnowledgeClaim], lang: str, ids: list[str]) -> list[tuple[str, str, list[str]]]:
    """Each distinct place of `claims`, once, joined by the table's list words; its piece names every claim that has it."""
    shared: dict[str, tuple[str, list[KnowledgeClaim]]] = {}
    for c in claims:
        place = _claim_place(c, lang)
        if place:
            shared.setdefault(place["text"], (place["origin"], []))[1].append(c)
    pieces: list[tuple[str, str, list[str]]] = []
    for i, (text, (origin, members)) in enumerate(shared.items()):
        if i and i == len(shared) - 1:
            pieces.append((_TABLES[lang]["and"], f"table:{lang}:and", ids))
        elif i:
            pieces.append((",", "punctuation", ids))
        pieces.append((text, origin, [m.id for m in members]))
    return pieces


def _common_noun_pieces(
    pieces: list[tuple[str, str, list[str]]], marks: list[tuple[int, list[KnowledgeClaim], int]],
    claim: KnowledgeClaim, name: str, article: str,
) -> tuple[list[tuple[str, str, list[str]]], list[tuple[int, list[KnowledgeClaim], int]]]:
    """`pieces` with the page name, where it stands as the subject in full, preceded by `article` (the table's word
    for the held gender, none when no gender is held) and, when it opens the sentence, a capital."""
    origin = f"claim:{claim.id}:{_role_field(claim, 'subject')}"
    at = next((i for i, p in enumerate(pieces) if p[1] == origin and p[0] == name), None)
    if at is None:
        return pieces, marks
    lang = _claim_language(claim)
    out = list(pieces)
    if article:
        out.insert(at, (article, f"table:{lang}:article", out[at][2]))
        marks = [(i + (i >= at), m, j + (j >= at)) for i, m, j in marks]
    if at == 0:
        out[0] = (out[0][0][:1].upper() + out[0][0][1:], *out[0][1:])
    return out, marks


def _trace_group_sentence(
    agg: "Aggregation", group_claims: list[KnowledgeClaim], entity_id: str, entity_names: list[str],
    subject_words: tuple[str, str] | None = None, frame: dict | None = None, page_name: str = "",
    common_noun: str | None = None,
) -> tuple[str, list[dict], list[dict]]:
    """The sentence of `_render_group_sentence`, with its clauses and segments (offsets within the sentence).

    A single claim, or a group with no complete statement, is one clause with all the group's claim ids.
    A merged group has one clause per unit (`_units`). `subject_words` is (words, origin) standing in for the
    subject piece; empty words leave the subject out and the sentence's next word opens with a capital.
    A `frame` (`_frame_for`) says a single claim with the page name (`page_name`) as subject (`_recentre_pieces`);
    its clause is `revoiced`. `common_noun` is the article word of the page name (empty for none) when the name is a
    common noun (`_common_noun_pieces`); None otherwise.
    """
    ids = list(agg.claim_ids)
    merged = _merged_pieces(agg, group_claims) if agg.count > 1 else None
    if merged is None:
        pieces = [(t, o, ids) for t, o in _claim_pieces(group_claims[0])]
        marks: list[tuple[int, list[KnowledgeClaim], int]] = []
    else:
        pieces, marks = merged
    name_at = None
    if frame is not None and merged is None:
        pieces, name_at = _recentre_pieces(group_claims[0], pieces, frame, page_name)
    if subject_words is not None:
        at = name_at if name_at is not None else next(
            (i for i, p in enumerate(pieces) if p[1] == f"claim:{group_claims[0].id}:{_role_field(group_claims[0], 'subject')}"), None)
        if at is not None and subject_words[0]:
            pieces[at] = (subject_words[0], subject_words[1], pieces[at][2])
        elif at is not None:
            del pieces[at]
            marks = [(i - (i > at), m, j - (j > at)) for i, m, j in marks]
            if at == 0:
                pieces[0] = (pieces[0][0][:1].upper() + pieces[0][0][1:], *pieces[0][1:])
    if common_noun is not None:
        pieces, marks = _common_noun_pieces(pieces, marks, group_claims[0], page_name, common_noun)
    text, segments = _join_pieces(pieces)
    spans = [(segments[i]["start"], segments[j]["end"], m) for i, m, j in marks] if len(marks) > 1 else [
        (0, len(text), group_claims)
    ]
    clauses = [
        _clause(start, end, members, agg.language, entity_id, entity_names, _doubt(members), name_at is not None)
        for start, end, members in spans
    ]
    return text, clauses, segments


def _clause(
    start: int, end: int, members: list[KnowledgeClaim], language: str | None, entity_id: str,
    entity_names: list[str], doubt: str, revoiced: bool = False,
) -> dict:
    return {
        "start": start,
        "end": end,
        "claim_ids": [c.id for c in members],
        "role": _group_role(members, entity_id, entity_names),
        "revoiced": revoiced,
        "state": _group_state(members),
        "doubt": doubt,
        "sources": _sources(members),
        "date": _claim_date(members[0], language),
        "place": {k: v for k, v in (_claim_place(members[0], language) or {}).items() if k != "origin"} or None,
    }


def _disputes(db, claims: list[KnowledgeClaim]) -> list[tuple[KnowledgeClaim, KnowledgeClaim]]:
    """Each stored `contradicts` link between two of `claims`, as the pair in source order (`_by_source_key`,
    then id). No pair is made of a statement a person decided, one already in a pair, one with no subject,
    verb or object, or two statements whose shared language has no doubt words in its table."""
    order = {c.id: i for i, c in enumerate(claims)}
    by_id = {c.id: c for c in claims}
    # both ends of a pair are among `claims`, so the links that start at one of them are all that can match
    links = [
        (by_id[link.claim_id], by_id[link.related_claim_id])
        for link in db.query_in(KnowledgeClaimLink, "claim_id", list(by_id))
        if link.relation_type == ClaimRelationType.contradicts
        and link.related_claim_id in by_id and link.claim_id != link.related_claim_id
    ]
    pairs: list[tuple[KnowledgeClaim, KnowledgeClaim]] = []
    taken: set[str] = set()
    for a, b in sorted(links, key=lambda ab: sorted((order[ab[0].id], order[ab[1].id]))):
        language = _claim_language(a)
        if (
            a.id in taken or b.id in taken or language != _claim_language(b) or not _doubt_words(language)
            or any(_person_decided(c) or not (_claim_subject(c) and _claim_verb(c) and _claim_object(c)) for c in (a, b))
        ):
            continue
        taken.update((a.id, b.id))
        first, second = sorted((a, b), key=lambda c: (_by_source_key(c), c.id))
        pairs.append((first, second))
    return pairs


def _reading(claim: KnowledgeClaim, language: str) -> list[tuple[str, str]]:
    """One reading of a dispute as (text, origin) pieces: subject, verb, object (with the table's seam), place, date."""
    verb, contraction, obj, key = _seam(_claim_verb(claim), _claim_object(claim), language, contract=True)
    pieces = [(_claim_subject(claim), f"claim:{claim.id}:{_role_field(claim, 'subject')}"),
              (verb, f"claim:{claim.id}:{_role_field(claim, 'verb')}")]
    if contraction:
        pieces.append((contraction, f"table:{language}:{key}"))
    pieces.append((obj, f"claim:{claim.id}:{_role_field(claim, 'object')}"))
    place = _claim_place(claim, language)
    if place:
        pieces.append((place["text"], place["origin"]))
    date = _claim_date(claim, language)
    if date:
        pieces.append((date["text"], _date_origin(claim)))
    return pieces


def _dispute_sentence(
    pair: tuple[KnowledgeClaim, KnowledgeClaim], entity_id: str, entity_names: list[str]
) -> tuple[str, list[dict], list[dict]]:
    """Rule 3: two disputed statements as one sentence. The pieces both readings open with are said once;
    the rest of each follows, each with the table's attribution, joined by the table's "and". One clause
    per statement, each `disputed`: the first from the sentence's start to its attribution, the second
    from the rest of its reading to its own."""
    first, second = pair
    language = _claim_language(first)
    words = _TABLES[language]["doubt"]
    one, other = _reading(first, language), _reading(second, language)
    shared = 0
    while shared < min(len(one), len(other)) and one[shared][0] == other[shared][0]:
        shared += 1
    ids = [first.id, second.id]
    # a statement that names its source says it; else the table's "one source" / "another"
    named_one, named_other = _voice(first), _voice(second)
    pieces = [
        *((t, o, ids) for t, o in one[:shared]),
        *((t, o, [first.id]) for t, o in one[shared:]),
        *(_according_pieces(language, first.id, named_one, [first.id]) if named_one else
          [(words["according_one"], f"table:{language}:according_one", [first.id])]),
        (_TABLES[language]["and"], f"table:{language}:and", ids),
    ]
    second_at = len(pieces)
    pieces += [
        *((t, o, [second.id]) for t, o in other[shared:]),
        *(_according_pieces(language, second.id, named_other, [second.id]) if named_other else
          [(words["according_other"], f"table:{language}:according_other", [second.id])]),
        (".", "punctuation", ids),
    ]
    text, segments = _join_pieces(pieces)
    clauses = [
        _clause(0, segments[second_at - 2]["end"], [first], language, entity_id, entity_names, "disputed"),
        _clause(segments[second_at]["start"], segments[-2]["end"], [second], language, entity_id, entity_names, "disputed"),
    ]
    return text, clauses, segments


def _passage_pairs(claims: list[KnowledgeClaim]) -> list[tuple[KnowledgeClaim, KnowledgeClaim]]:
    """The two halves of one passage among `claims`, each as (plain object, prepositional object).

    A pair is exactly two statements with the same subject entity, verb, language (one with a table),
    document, page label and character range, each with a subject, verb and object, one object opening
    with a preposition of the table and the other not, and the same said date, said place and doubt.
    Three or more statements on one stretch make no pair."""
    stretches: dict[tuple, list[KnowledgeClaim]] = {}
    for claim in claims:
        language = _claim_language(claim)
        if (
            claim.subject_entity_id and language in _TABLES and claim.source_document_id
            and claim.source_char_start is not None and claim.source_char_end is not None
            and _claim_subject(claim) and _claim_verb(claim) and _claim_object(claim)
        ):
            key = (claim.subject_entity_id, _normalize(_claim_verb(claim)), language, claim.source_document_id,
                   claim.source_page_label, claim.source_char_start, claim.source_char_end)
            stretches.setdefault(key, []).append(claim)
    pairs: list[tuple[KnowledgeClaim, KnowledgeClaim]] = []
    for (*_, language, _doc, _page, _start, _end), members in stretches.items():
        if len(members) != 2:
            continue
        plain, other = sorted(members, key=lambda c: _is_prepositional_object(_claim_object(c), language))
        if _is_prepositional_object(_claim_object(plain), language) or not _is_prepositional_object(_claim_object(other), language):
            continue
        said = [((_claim_date(c, language) or {}).get("text"), (_claim_place(c, language) or {}).get("text"), _doubt([c]))
                for c in (plain, other)]
        if said[0] == said[1]:
            pairs.append((plain, other))
    return pairs


def _passage_sentence(
    pair: tuple[KnowledgeClaim, KnowledgeClaim], entity_id: str, entity_names: list[str]
) -> tuple[str, list[dict], list[dict]]:
    """The two halves of one passage (`_passage_pairs`) as one sentence: the plain statement's own sentence
    (`_claim_pieces`) with the other statement's object after its object and no word between them. Two
    clauses: the first from the sentence's start to the end of the plain object, the second the other object."""
    plain, other = pair
    language = _claim_language(plain)
    ids = [plain.id, other.id]
    object_origin = f"claim:{plain.id}:{_role_field(plain, 'object')}"
    pieces: list[tuple[str, str, list[str]]] = []
    for text, origin in _claim_pieces(plain):
        pieces.append((text, origin, [plain.id] if origin == object_origin else ids))
        if origin == object_origin:
            at = len(pieces)
            pieces.append((_claim_object(other), f"claim:{other.id}:{_role_field(other, 'object')}", [other.id]))
    text, segments = _join_pieces(pieces)
    clauses = [
        _clause(0, segments[at - 1]["end"], [plain], language, entity_id, entity_names, _doubt([plain])),
        _clause(segments[at]["start"], segments[at]["end"], [other], language, entity_id, entity_names, _doubt([other])),
    ]
    return text, clauses, segments


# the most units one sentence joins
MAX_RUN = 4


def _units_in_order(claims: list[KnowledgeClaim], order: dict[str, int]) -> list[tuple[int, list[KnowledgeClaim]]]:
    """The units of `claims` as (place in `order`, statements): statements with the same subject identity
    (`_subject_identity_key`), verb and language are grouped wherever they stand, and `_units` makes the units
    of each group; a unit stands at the place of its earliest statement. A group with no statement that has
    an object is one unit."""
    groups: dict[tuple, list[KnowledgeClaim]] = {}
    for claim in sorted(claims, key=lambda c: order[c.id]):
        key = (_subject_identity_key(claim), _normalize(_claim_verb(claim) or ""), _claim_language(claim))
        groups.setdefault(key, []).append(claim)
    result: list[tuple[int, list[KnowledgeClaim]]] = []
    for (_, _, language), group in groups.items():
        units = [members for _, members in _units(group, language if language in _TABLES else "en")] or [group]
        result += [(min(order[c.id] for c in members), members) for members in units]
    return result


def _run_key(members: list[KnowledgeClaim]) -> tuple:
    """What two neighbouring units share to be one sentence: subject identity, verb, language and doubt."""
    first = members[0]
    return (_subject_identity_key(first), _normalize(_claim_verb(first) or ""), _claim_language(first), _doubt(members))


def _page_gender(entity: KnowledgeEntity | None) -> str | None:
    """The grammatical gender ("f" or "m") held on the entity's `metadata["gender"]` as
    `{value, basis, source}`, for agreement only: basis `set` (a person set it), or basis `read` with a `source`
    (the page that uses an agreeing word of them). Any other record, and no record, is no gender; it is never
    read from the name."""
    held = (entity.metadata or {}).get("gender") if entity else None
    if not isinstance(held, dict) or held.get("value") not in ("f", "m"):
        return None
    if held.get("basis") == "set" or (held.get("basis") == "read" and held.get("source")):
        return held["value"]
    return None


def _frame_for(claim: KnowledgeClaim, entity_names: list[str], gender: str | None) -> dict | None:
    """How `claim`, whose object holds the page's name, is said with the page name as subject, or None.

    Needs: the verb's frame in the claim's language table; nothing, or one of the table's prepositions, before the
    name in the object; nothing after it, or a frame with a `rest` slot; and a form for the held gender (the form
    `any` needs none). Returns the frame's `verb` and `by` words, the `rest` text and the folded verb."""
    language = _claim_language(claim)
    table = _TABLES.get(language or "")
    verb, obj = _claim_verb(claim), _claim_object(claim)
    if not table or not verb or not obj:
        return None
    folded = _fold(verb)
    frame = table["frames"].get(folded)
    form = frame and (frame["forms"].get(gender) if gender else None) or frame and frame["forms"].get("any")
    if not form:
        return None
    for name in sorted((n for n in entity_names if n), key=len, reverse=True):
        found = re.search(rf"(?<!\w){re.escape(name)}(?!\w)", obj, flags=re.IGNORECASE)
        if found:
            break
    else:
        return None
    before, rest = obj[: found.start()].strip(), obj[found.end():].strip()
    if (before and _fold(before) not in table["prepositions"]) or (rest and not frame.get("rest")):
        return None
    return {"verb": form["verb"], "by": form["by"], "rest": rest, "key": folded, "language": language}


def _recentre_pieces(claim: KnowledgeClaim, pieces: list[tuple[str, str, list[str]]], frame: dict, name: str) -> tuple[list[tuple[str, str, list[str]]], int]:
    """`pieces` of the statement with the page name as subject: the name, the frame's words, the rest of the
    object, the frame's `by` word and the true subject. Returns them and the place of the name piece."""
    def origin(role: str) -> str:
        return f"claim:{claim.id}:{_role_field(claim, role)}"

    table_origin = f"table:{frame['language']}:frame:{frame['key']}"
    out: list[tuple[str, str, list[str]]] = []
    at = 0
    for text, o, ids in pieces:
        if o == origin("subject"):
            at = len(out)
            out.append((name, f"claim:{claim.id}:{_role_field(claim, 'object')}", ids))
        elif o == origin("verb"):
            out.append((frame["verb"], table_origin, ids))
        elif o == origin("object"):
            if frame["rest"]:
                out.append((frame["rest"], o, ids))
            out.append((frame["by"], table_origin, ids))
            out.append((_claim_subject(claim) or "", origin("subject"), ids))
        else:
            out.append((text, o, ids))
    return out, at


def _short_name(db, entity: KnowledgeEntity) -> str:
    """The shortest of the entity's own recorded names (`aliases`) that is made of words of its canonical
    name, has two words or more and is no other entity's canonical name; the canonical name when none is.
    Never computed from a token of the name."""
    full = " ".join(entity.canonical_name.split())
    words = {_fold(w) for w in full.split()}
    found = sorted(
        {" ".join(a.split()) for a in entity.aliases if len(a.split()) >= 2 and {_fold(w) for w in a.split()} <= words},
        key=lambda a: (len(a), a),
    )
    held = db.entity_ids_by_canonical_name(found) if found else {}
    for name in found:
        if len(name) < len(full) and all(i == entity.id for i in held.get(name, [])):
            return name
    return _without_label(full)


def _without_label(name: str) -> str:
    """`name` without a closing parenthetical label ("Inés Valcárcel (la de Quito)"), which the first mention
    says; the name itself when nothing else is left."""
    bare = re.sub(r"\s*\([^()]*\)\s*$", "", name)
    return bare or name


def _is_withdrawn(claim: KnowledgeClaim) -> bool:
    """A statement a person rejected, or one merged into another: said nowhere."""
    return (
        claim.curation_state == ClaimCurationState.rejected
        or claim.epistemic_status == EpistemicStatus.rejected
        or bool(claim.merged_into_id)
    )


def render_entry(db, entity_id: str) -> list[dict]:
    """The sentences of `render_entry_with_mentions`; see it."""
    return render_entry_with_mentions(db, entity_id)[0]


def render_entry_with_mentions(db, entity_id: str) -> tuple[list[dict], list[dict]]:
    """The entry composer -- ONE paragraph of `entity_id`'s claims, sentence-by-sentence,
    each carrying enough to make it clickable to its claim(s) and, later, to open its
    highlighted source (kg.read.sentence-opens-source-highlighted).

    Deterministic; calls no model. Each sentence states its OWN claim's true subject via
    the SAME subject/verb/object resolver `paragraph.py`'s renderer already uses
    (`_claim_sentence`, which reads `subject_canonical`/`svo_subject` -- the same fields
    the app's svoTriple reads) -- it never substitutes the page entity for a claim's real
    subject. Re-centring on the page's entity (ruling 2, #4837) is OUT of scope here:
    `revoiced` is always False, the seam that later work flips per-sentence once an
    inverse-phrasing table exists. A sentence renders in ITS OWN claim's source language
    (`source_languages[0]`; ``None`` when a claim carries none), never translated
    (ruling 4).

    Aggregation (stage 3, #4839/#4649): after ordering, the statements are units (`_runs`),
    and units next to each other with the same subject IDENTITY (entity id when known,
    never mere name-text), verb, language and doubt (`_run_key`) are one sentence,
    `MAX_RUN` units at most (#6841). `claim_ids` on a merged sentence lists every contributing claim, in the
    order they were merged, so a click can still reach each one; no object is ever
    dropped (`_render_group_sentence`) or reworded (each is the claim's own extracted
    phrase); a merged sentence never claims an order or a causal link between its
    objects beyond what the language's plain conjunction ("y"/"and") states.

    A statement a person rejected (`curation_state` or `epistemic_status`), or one merged into
    another (`merged_into_id`), is in neither result. A statement in which the page entity is
    neither subject nor object (role ``mention``) is not narrated: it is the second result, a
    list of ``{claim_id, text, document_id}`` in the paragraph's order.

    Returns ``([], [])`` for an entity with no claims. `start`/`end` are character offsets into
    the paragraph these sentences join into (`" ".join(s["text"] for s in sentences)`),
    so a caller can always verify ``paragraph[s["start"]:s["end"]] == s["text"]``.
    """
    entity = db.get(KnowledgeEntity, entity_id)
    entity_names = [entity.canonical_name, *entity.aliases] if entity else []

    # Narrow at the query, same primitive `_claims_referencing_entity_ids`
    # (entity/entities.py) uses for "this entity's claims" elsewhere, then
    # apply the exact same subject-or-mention test as before -- no scan.
    # BOTH ways a claim belongs to an entity, matching `select_entry_claims`: it
    # is linked in `entity_ids`, OR it is the claim's subject. The two fields
    # drift in real libraries, so fetching by one alone silently drops claims.
    by_id = {
        c.id: c
        for c in (
            *db.query_json_list_intersects(KnowledgeClaim, "entity_ids", [entity_id]),
            *db.query(KnowledgeClaim, subject_entity_id=entity_id),
        )
    }
    candidates = list(by_id.values())
    claims = [c for c in select_entry_claims(candidates, entity_id) if not _is_withdrawn(c)]
    claims = sorted(claims, key=_entry_sort_key)  # stage 2, before stage 3 aggregates
    mention_claims = [c for c in claims if _entity_role(c, entity_id, entity_names) == "mention"]
    mentioned = {c.id for c in mention_claims}
    mentions = [
        {"claim_id": c.id, "text": _claim_sentence(c), "document_id": c.source_document_id}
        for c in mention_claims
    ]
    claims = [c for c in claims if c.id not in mentioned]

    sentences: list[dict] = []
    cursor = 0
    said_a_date = False
    said_undated = False
    named = False  # the page name has been said in full
    after_page = False  # the sentence before had the page name for its subject
    short = _short_name(db, entity) if entity else ""
    gender = _page_gender(entity)
    places: list[dict] = []
    subjects: dict = {}  # subject entities read for `_attribution`
    # a dispute, or the two halves of one passage, is one sentence at the place of its earlier statement;
    # the other statements are grouped
    order = {c.id: i for i, c in enumerate(claims)}
    pairs = _disputes(db, claims)
    paired = {c.id for pair in pairs for c in pair}
    halves = _passage_pairs([c for c in claims if c.id not in paired])
    paired |= {c.id for pair in halves for c in pair}
    units: list[tuple[tuple[int, int], list[KnowledgeClaim], str]] = [
        ((min(order[c.id] for c in pair), 0), list(pair), kind)
        for kind, found in (("dispute", pairs), ("passage", halves)) for pair in found
    ]
    units += [((at, 0), members, "group") for at, members in _units_in_order([c for c in claims if c.id not in paired], order)]
    # only units next to each other in this order join, `MAX_RUN` at most; a pair's sentence ends a run
    said: list[tuple[list[KnowledgeClaim], str, int, tuple | None]] = []  # statements, kind, units, run key
    for _, members, kind in sorted(units, key=lambda u: u[0]):
        key = _run_key(members) if kind == "group" else None
        if said and key is not None and said[-1][3] == key and said[-1][2] < MAX_RUN:
            said[-1] = (said[-1][0] + members, kind, said[-1][2] + 1, key)
        else:
            said.append((list(members), kind, 1, key))
    for group_claims, kind, _, _ in said:
        language = _claim_language(group_claims[0])
        claim_ids = [c.id for c in group_claims]
        if kind != "group":
            after_page = False
        words = None
        if kind == "dispute":
            text, clauses, segments = _dispute_sentence((group_claims[0], group_claims[1]), entity_id, entity_names)
        elif kind == "passage":
            text, clauses, segments = _passage_sentence((group_claims[0], group_claims[1]), entity_id, entity_names)
        else:
            group = aggregate_claims(group_claims)[0]
            frame = None
            if entity and len(group_claims) == 1 and _entity_role(group_claims[0], entity_id, entity_names) == "object":
                frame = _frame_for(group_claims[0], entity_names, gender)
            if frame or (
                entity and group_claims[0].subject_entity_id == entity_id
                and _normalize(_claim_subject(group_claims[0])) == _normalize(entity.canonical_name)
            ):
                if named:
                    hedged = any(_doubt([c]) == "one_source_unsure" for c in group_claims)
                    drops = after_page and not hedged and (_TABLES.get(language or "") or {}).get("subject_may_drop")
                    words = ("", "") if drops else (short, f"name:{entity_id}") if short != _claim_subject(group_claims[0]) else None
                named = True
            common = None
            if entity and words is None and entity.canonical_name[:1].islower():
                articles = (_TABLES.get(language or "") or {}).get("articles", {})
                common = articles.get(gender) or articles.get("any") or ""
            text, clauses, segments = _trace_group_sentence(
                group, group_claims, entity_id, entity_names, words, frame, entity.canonical_name if entity else "", common)
            after_page = bool(frame) or group_claims[0].subject_entity_id == entity_id
        if not text:
            continue
        attributed = None
        if kind != "dispute":  # a dispute names each source itself
            attributed = _attribution(db, group_claims, language, subjects)
            if attributed:
                text, clauses, segments = _attribute_sentence(text, clauses, segments, attributed[0], group_claims, capital=True)
        places.extend(c["place"] for c in clauses if c["place"])
        dated = any(c["date"] for c in clauses)
        undated_words = ((_TABLES.get(language or "") or {}).get("dates") or {}).get("undated")
        if said_a_date and not said_undated and not dated and undated_words:
            # the first undated sentence after dated ones opens with the table's undated words
            shift = len(undated_words) + 1
            if attributed or segments[0]["origin"].endswith(":article") or (kind == "group" and words == ("", "")):  # a capital follows the prefix only as a name's
                text = text[:1].lower() + text[1:]
            text = f"{undated_words} {text}"
            clauses = [{**c, "start": c["start"] + shift, "end": c["end"] + shift} for c in clauses]
            segments = [
                {"start": 0, "end": len(undated_words), "origin": f"table:{language}:undated", "claim_ids": list(claim_ids)},
                *({**g, "start": g["start"] + shift, "end": g["end"] + shift} for g in segments),
            ]
            said_undated = True
        said_a_date = said_a_date or dated
        start = cursor if not sentences else cursor + 1  # +1 for the joining space
        end = start + len(text)
        sentences.append(
            {
                "text": text,
                "start": start,
                "end": end,
                # None when the group's claims record no language: unknown
                # stays unknown, never a guessed label a later step would
                # trust. All members share this value -- it is IN the
                # aggregation key, so a mixed-language group cannot exist.
                "language": language,
                "claim_ids": claim_ids,
                "role": _group_role(group_claims, entity_id, entity_names),
                "revoiced": any(c["revoiced"] for c in clauses),
                "clauses": [{**c, "start": start + c["start"], "end": start + c["end"]} for c in clauses],
                "segments": [{**g, "start": start + g["start"], "end": start + g["end"]} for g in segments],
            }
        )
        cursor = end
    if places:
        # one lookup for every place of the entry; a name held by exactly one entity links to it
        known = db.entity_ids_by_canonical_name([p["label"] for p in places])
        for place in places:
            found = known.get(place["label"], [])
            place["entity_id"] = found[0] if len(found) == 1 else None
    return sentences, mentions
