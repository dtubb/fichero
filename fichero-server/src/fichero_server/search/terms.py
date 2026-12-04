"""The sources' own words: a set's vocabulary and a term's concordance (`terms.vocabulary.table-of-any-set`,
`terms.concordance.every-occurrence-in-its-line`, `counts.open.every-count-opens-to-its-lines`; #7017).

Every figure is counted from the text of the lines of the set, read at ONE stated reading (`explore.corpus.which-reading`):
the reading of `kind` (at `level`) that counts for each line (`counting_answers`). No model writes any field here, and no
list is titled or ranked as important: the rows sort on the columns the caller names.

A term is a word of a line after NFC and case folding, with the punctuation round it stripped; nothing else is
normalised ("ſ" is not "s"; joining spellings is a person's proposal, a later step). A word is counted once for each place
it stands. Each term row carries `lines`: the query that returns the lines it counts (the concordance of that term).
"""

from __future__ import annotations

import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

VOCABULARY_SORTS = ("count", "rate", "documents", "first", "last", "unevenness", "term")
CONCORDANCE_SORTS = ("left", "right", "date", "order")
# ponytail: `writers` and `record types` need the writer field and record types of kg/people-and-lives Step 4.2; until
# then a row has no such column and says so in the payload's `waits_for`.
WAITS_FOR = ["the writer field", "record types"]


@dataclass(frozen=True)
class Line:
    segment_id: str
    document_id: str
    page_id: str | None
    text: str
    date_jdn: int | None = None
    order: int = 0
    #: The places (in the whitespace-split words of `text`) of the words the reading's calibrated bands put in `unsure` or
    #: `not read`: they make no term (`terms.forms.only-trusted-readings-make-a-term`).
    unsure: frozenset[int] = frozenset()


def normalise(word: str) -> str:
    """The key of a word: NFC, case folded, edge punctuation off. Empty for a token that is only punctuation."""
    word = unicodedata.normalize("NFC", word).casefold()
    start, end = 0, len(word)
    while start < end and not word[start].isalnum():
        start += 1
    while end > start and not word[end - 1].isalnum():
        end -= 1
    return word[start:end]


def words_of(text: str, unsure: frozenset[int] = frozenset()) -> list[tuple[str, str, bool]]:
    """(as written, key, read with confidence) of each word of the line that has a key, in text order; `unsure` holds the
    places of the words that are not."""
    return [(token, key, i not in unsure) for i, token in enumerate(unicodedata.normalize("NFC", text).split())
            if (key := normalise(token))]


def _unevenness(per_document: list[int]) -> float | None:
    """The Gini coefficient of the term's counts over the dated documents of the set (0: even, towards 1: all in one).
    None when fewer than two documents are dated."""
    n = len(per_document)
    if n < 2:
        return None
    total = sum(per_document)
    if total == 0:
        return None
    ordered = sorted(per_document)
    weighted = sum((i + 1) * value for i, value in enumerate(ordered))
    return round((2 * weighted) / (n * total) - (n + 1) / n, 6)


def vocabulary(
    lines: list[Line], *, sort: str = "count", descending: bool = True, min_count: int = 1, limit: int | None = None,
    grouped: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Every term of `lines`: count, rate per thousand words read, documents using it, first and last attestation
    (document date, as a Julian day number) and unevenness over the dated documents. `grouped` maps the spelling keys of the
    accepted groupings to their term: those spellings are one row. A word read unsurely makes no row and is counted in
    `too_unsure_to_count`."""
    if sort not in VOCABULARY_SORTS:
        raise ValueError(f"sort must be one of {', '.join(VOCABULARY_SORTS)}, not {sort!r}")
    counts: dict[str, int] = defaultdict(int)
    by_document: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    forms: dict[str, set[str]] = defaultdict(set)
    total_words = 0
    too_unsure = 0
    grouped = grouped or {}
    for line in lines:
        for written, key, sure in words_of(line.text, line.unsure):
            if not sure:
                too_unsure += 1
                continue
            key = grouped.get(key, key)
            total_words += 1
            counts[key] += 1
            by_document[key][line.document_id] += 1
            forms[key].add(written)
    dates = {line.document_id: line.date_jdn for line in lines if line.date_jdn is not None}
    dated_documents = sorted(dates)
    rows = []
    for key, count in counts.items():
        if count < min_count:
            continue
        used = by_document[key]
        attested = [dates[d] for d in used if d in dates]
        rows.append({
            "term": key,
            "count": count,
            "rate_per_thousand": round(count * 1000 / total_words, 4),
            "documents": len(used),
            "first_jdn": min(attested) if attested else None,
            "last_jdn": max(attested) if attested else None,
            "unevenness": _unevenness([used.get(d, 0) for d in dated_documents]),
            "forms": sorted(forms[key]),
            "lines": {"term": key},
        })
    column = {"count": "count", "rate": "rate_per_thousand", "documents": "documents", "first": "first_jdn",
              "last": "last_jdn", "unevenness": "unevenness", "term": "term"}[sort]
    present = [row for row in rows if row[column] is not None]
    absent = [row for row in rows if row[column] is None]  # a row with no value for the column sorts last either way
    present.sort(key=lambda row: (row[column], row["term"]), reverse=descending)
    rows = present + sorted(absent, key=lambda row: row["term"])
    return {
        "words_read": total_words,
        "lines_read": len(lines),
        "too_unsure_to_count": too_unsure,
        "term_count": len(rows),
        "terms": rows[:limit] if limit else rows,
        "waits_for": WAITS_FOR,
    }


def concordance(
    lines: list[Line], term: str, *, window: int = 6, sort: str = "order", descending: bool = False,
    grouped: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Every occurrence of `term` in its line: the words `window` to the left, the term as written, the words to the right.
    A row is one occurrence; its `segment_id` and `page_id` open the line and the page. A term of an accepted grouping
    (`grouped`) matches each of its spellings. An occurrence read unsurely is no row: it is counted in `too_unsure_to_count`."""
    if sort not in CONCORDANCE_SORTS:
        raise ValueError(f"sort must be one of {', '.join(CONCORDANCE_SORTS)}, not {sort!r}")
    key = normalise(term)
    if not key:
        raise ValueError("term has no letters or digits")
    grouped = grouped or {}
    key = grouped.get(key, key)
    rows = []
    too_unsure = 0
    for line in lines:
        words = words_of(line.text, line.unsure)
        for i, (written, word_key, sure) in enumerate(words):
            if grouped.get(word_key, word_key) != key:
                continue
            if not sure:
                too_unsure += 1
                continue
            rows.append({
                "segment_id": line.segment_id,
                "document_id": line.document_id,
                "page_id": line.page_id,
                "date_jdn": line.date_jdn,
                "left": [w for w, _, _ in words[max(0, i - window):i]],
                "term": written,
                "right": [w for w, _, _ in words[i + 1:i + 1 + window]],
                "position": i,
                "order": line.order,
            })
    if sort == "left":  # nearest word first
        rows.sort(key=lambda r: ([normalise(w) for w in reversed(r["left"])], r["order"], r["position"]), reverse=descending)
    elif sort == "right":
        rows.sort(key=lambda r: ([normalise(w) for w in r["right"]], r["order"], r["position"]), reverse=descending)
    elif sort == "date":
        dated = sorted((r for r in rows if r["date_jdn"] is not None), key=lambda r: (r["date_jdn"], r["order"], r["position"]),
                       reverse=descending)
        rows = dated + [r for r in rows if r["date_jdn"] is None]
    else:
        rows.sort(key=lambda r: (r["order"], r["position"]), reverse=descending)
    return {
        "term": key,
        "window": window,
        "count": len(rows),
        "too_unsure_to_count": too_unsure,
        "rows": rows,
        "waits_for": ["the writer field (sort by writer)"],
    }


def unsure_places(bands: Any) -> frozenset[int]:
    """The places of the words a reading's calibrated bands put in `unsure` or `not read`. A reading with no calibrated
    bands (a person's, or a reader with no fit) has none: no figure says its words are unsure."""
    if bands is None or not bands.calibrated:
        return frozenset()
    return frozenset(i for i, word in enumerate(bands.words) if word.band in ("unsure", "not read"))


def lines_of(db: Any, document_ids: list[str], *, kind: str = "transcription", level: str | None = None) -> list[Line]:
    """The lines of each document's working pass that have a counting reading of `kind` (at `level`), in document order and
    each page's reading order, with that reading's text. A line with none is not here: it is a page "not read" to the
    count, never an empty string."""
    from fichero_server.api.routes.document.segment_readings import (
        _put_bands, _say_who_read, counting_readings, ordered_lines, working_pass,
    )
    from fichero_server.models import Document

    documents = {d.id: d for d in db.query_in(Document, "id", sorted(document_ids))}
    out: list[Line] = []
    order = 0
    for document_id in sorted(documents, key=lambda i: (documents[i].sequence or 0, documents[i].name, i)):
        pass_id = working_pass(db, document_id).pass_id
        if not pass_id:
            continue
        rows = ordered_lines(db, pass_id)
        texts = counting_readings(db, rows, kind, level)
        _say_who_read(db, list(texts.values()))
        _put_bands(list(texts.values()))
        for row in rows:
            if row.id in texts:
                out.append(Line(row.id, document_id, row.anchor.page_id, texts[row.id].content,
                                documents[document_id].date_jdn, order, unsure_places(texts[row.id].bands)))
                order += 1
    return out
