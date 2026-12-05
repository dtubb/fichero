"""The sources' own words: a set's vocabulary and a term's concordance (`terms.vocabulary.table-of-any-set`,
`terms.concordance.every-occurrence-in-its-line`, `counts.open.every-count-opens-to-its-lines`; #7017).

Every figure is counted from the text of the lines of the set, read at ONE stated reading (`explore.corpus.which-reading`):
the reading of `kind` (at `level`) that counts for each line (`counting_answers`). No model writes any field here, and no
list is titled or ranked as important: the rows sort on the columns the caller names.

A term is a word of a line after NFC and lower-casing, with the punctuation round it stripped (marks and signs stay,
#8184); nothing else is normalised: "ſ" is not "s", "ﬀ" is not "ff", "İ" is not "i" and "ß" is not "ss" (lower-casing,
not Unicode case folding, which joins them); joining spellings is a person's proposal, a later step. A word's form is
returned as written, never normalised. A word is counted once for each place
it stands. A term of a script written without spaces (`text_separates_words`, the list in
`recipes/seed/scripts-without-word-spaces.txt`: Chinese, Japanese, Thai, Tibetan...) is a run between spaces, and it
is also found inside every other run, so "東京" stands twice in "東京東京"; a hit never ends before a combining mark (in
Thai "ก" is not inside "กิ"). Its count is those occurrences, the rows its concordance opens to. Each term row carries `lines`: the query that returns the lines it counts (the concordance of that term).
"""

from __future__ import annotations

import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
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


# Signs Unicode files as punctuation that stand for a word in a source: Tironian et (#8184 item 9).
WORD_SIGNS = frozenset("\u204a")


def _edge(char: str) -> bool:
    """True for a character stripped from the edges of a word: punctuation (except WORD_SIGNS), math and modifier
    symbols. Letters, digits, marks (vowel signs, harakat, combining abbreviation marks), currency and other signs and
    private-use characters (MUFI) stay."""
    category = unicodedata.category(char)
    return (category[0] == "P" and char not in WORD_SIGNS) or category in ("Sm", "Sk")


def normalise(word: str) -> str:
    """The key of a word: NFC, lower-cased, edge punctuation off. Empty for a token that is only punctuation."""
    word = unicodedata.normalize("NFC", word).lower()
    start, end = 0, len(word)
    while start < end and _edge(word[start]):
        start += 1
    while end > start and _edge(word[end - 1]):
        end -= 1
    return word[start:end]


def words_of(text: str, unsure: frozenset[int] = frozenset()) -> list[tuple[str, str, bool]]:
    """(as written, key, read with confidence) of each word of the line that has a key, in text order; `unsure` holds the
    places (in the whitespace-split words of `text`) of the words that are not."""
    return [(token, key, i not in unsure) for i, token in enumerate(text.split()) if (key := normalise(token))]


@lru_cache(maxsize=65536)
def _unspaced(key: str) -> bool:
    """True for a key of a script written without spaces: it is looked for inside runs, not only as a whole run."""
    from fichero_server.llm.language_policy import text_separates_words

    return not text_separates_words(key)


def _unspaced_hits(words: list[list[tuple[str, str, bool]]], keys: set[str]) -> dict[str, list[tuple[int, int, int, int]]]:
    """Every occurrence of each unspaced key inside the runs of the tokenised lines `words` (`words_of` of each line):
    `{key: [(line index, run index, written start, written end), ...]}` in text order. One pass over the text: at each
    position of a run, the stretches as long as some key are looked up. A key does not overlap itself, and a stretch
    followed by a combining mark is no hit (it would split a letter from its sign) nor one cutting inside a character
    NFC changed."""
    hits: dict[str, list[tuple[int, int, int, int]]] = defaultdict(list)
    lengths = sorted({len(key) for key in keys})
    for li, line_words in enumerate(words):
        for ri, (written, _key, _sure) in enumerate(line_words):
            folded = unicodedata.normalize("NFC", written).lower()
            cuts = None  # folded offset -> written offset, built only when NFC or lower-casing changed the run
            if folded != written:
                cuts = {len(unicodedata.normalize("NFC", written[:i]).lower()): i for i in range(len(written), -1, -1)}
            free_from: dict[str, int] = {}
            for start in range(len(folded)):
                for length in lengths:
                    end = start + length
                    if end > len(folded):
                        break
                    key = folded[start:end]
                    if key not in keys or start < free_from.get(key, 0):
                        continue
                    if end < len(folded) and unicodedata.category(folded[end])[0] == "M":
                        continue
                    if cuts is None:
                        stretch = (start, end)
                    elif start in cuts and end in cuts:
                        stretch = (cuts[start], cuts[end])
                    else:
                        continue
                    hits[key].append((li, ri, *stretch))
                    free_from[key] = end
    return hits


def _unevenness(used: list[int], dated: int) -> float | None:
    """The Gini coefficient of the term's counts over the `dated` documents of the set (0: even, towards 1: all in
    one), read from `used`, its non-zero counts in the dated documents: the zero documents take the lowest ranks.
    None when fewer than two documents are dated."""
    if dated < 2:
        return None
    total = sum(used)
    if total == 0:
        return None
    zeros = dated - len(used)
    weighted = sum((zeros + i + 1) * value for i, value in enumerate(sorted(used)))
    return round((2 * weighted) / (dated * total) - (dated + 1) / dated, 6)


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
    unspaced: set[str] = set()
    too_unsure = 0
    grouped = grouped or {}
    words = [words_of(line.text, line.unsure) for line in lines]
    for line, line_words in zip(lines, words):
        for written, key, sure in line_words:
            if not sure:
                too_unsure += 1
                continue
            key = grouped.get(key, key)
            total_words += 1
            if _unspaced(key):
                unspaced.add(key)
                continue
            counts[key] += 1
            by_document[key][line.document_id] += 1
            forms[key].add(written)
    for key, key_hits in _unspaced_hits(words, unspaced).items():
        for li, ri, start, end in key_hits:
            if not words[li][ri][2]:
                continue
            counts[key] += 1
            by_document[key][lines[li].document_id] += 1
            forms[key].add(words[li][ri][0][start:end])
    dates = {line.document_id: line.date_jdn for line in lines if line.date_jdn is not None}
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
            "unevenness": _unevenness([c for d, c in used.items() if d in dates], len(dates)),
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
        raise ValueError("term is only punctuation")
    grouped = grouped or {}
    key = grouped.get(key, key)
    tokenised = [words_of(line.text, line.unsure) for line in lines]
    if _unspaced(key):  # (line, run, stretch of the run as written)
        hits = [(li, ri, (start, end)) for li, ri, start, end in _unspaced_hits(tokenised, {key})[key]]
    else:
        hits = [(li, ri, None) for li, line_words in enumerate(tokenised)
                for ri, (_w, word_key, _s) in enumerate(line_words) if grouped.get(word_key, word_key) == key]
    rows = []
    too_unsure = 0
    for li, i, stretch in hits:
        line = lines[li]
        words = tokenised[li]
        if not words[i][2]:
            too_unsure += 1
            continue
        left = [w for w, _, _ in words[max(0, i - window):i]]
        right = [w for w, _, _ in words[i + 1:i + 1 + window]]
        written = words[i][0]
        if stretch:  # the rest of the run stands each side of the term
            start, end = stretch
            left += [written[:start]] if start else []
            right = ([written[end:]] if end < len(written) else []) + right
            written = written[start:end]
        rows.append({
            "segment_id": line.segment_id,
            "document_id": line.document_id,
            "page_id": line.page_id,
            "date_jdn": line.date_jdn,
            "left": left,
            "term": written,
            "right": right,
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


#: The four states of a period: the first two have a rate, the last two have no count at all.
STATES = ("present", "absent_read_with_confidence", "unknown", "no_pages_held")
# ponytail: place and archive wait for those fields on documents; the periods are calendar years of the document date.
WHEN_AND_WHERE_WAITS_FOR = {"place": "a place on documents", "archive": "an archive on documents"}


def when_and_where(
    lines: list[Line], held: list[tuple[str, int | None]], term: str, *, grouped: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Use of `term` by calendar year of the document date (`terms.sheet.when-and-where-in-four-states`,
    `explore.corpus.word-use-over-time`). `held` is every page of the set as (document id, date). A year from the first to
    the last dated page is `present` (the term stands in words read with confidence), `absent_read_with_confidence` (words
    were read with confidence and none is the term), `unknown` (pages are held but no word of them was read with
    confidence) or `no_pages_held`. Only the first two have a count and a rate per thousand words read; the others have
    None, never 0. `words_unsure` is the count of words of that year read unsurely."""
    from fichero_server.histdate import jdn_to_gregorian

    key = normalise(term)
    if not key:
        raise ValueError("term has no letters or digits")
    grouped = grouped or {}
    key = grouped.get(key, key)
    year_of = lambda jdn: jdn_to_gregorian(jdn)[0]  # noqa: E731
    dated = {doc: year_of(jdn) for doc, jdn in held if jdn is not None}
    documents: dict[int, int] = defaultdict(int)
    for year in dated.values():
        documents[year] += 1
    read: dict[int, int] = defaultdict(int)
    unsure: dict[int, int] = defaultdict(int)
    count: dict[int, int] = defaultdict(int)
    for line in lines:
        year = dated.get(line.document_id)
        if year is None:
            continue
        for _written, word_key, sure in words_of(line.text, line.unsure):
            if not sure:
                unsure[year] += 1
                continue
            read[year] += 1
            if grouped.get(word_key, word_key) == key:
                count[year] += 1
    periods = []
    for year in range(min(documents), max(documents) + 1) if documents else []:
        state = ("no_pages_held" if not documents[year] else "unknown" if not read[year]
                 else "present" if count[year] else "absent_read_with_confidence")
        counted = state in ("present", "absent_read_with_confidence")
        periods.append({
            "period": year,
            "state": state,
            "documents": documents[year],
            "words_read": read[year],
            "words_unsure": unsure[year],
            "count": count[year] if counted else None,
            "rate_per_thousand": round(count[year] * 1000 / read[year], 4) if counted else None,
            "lines": {"term": key},
        })
    return {
        "term": key,
        "periods": periods,
        "undated_documents": sum(1 for _doc, jdn in held if jdn is None),
        "waits_for": WHEN_AND_WHERE_WAITS_FOR,
    }


def unsure_places(bands: Any) -> frozenset[int]:
    """The places of the words a reading's calibrated bands put in `unsure` or `not read`. A reading with no calibrated
    bands (a person's, or a reader with no fit) has none: no figure says its words are unsure."""
    if bands is None or not bands.calibrated:
        return frozenset()
    return frozenset(i for i, word in enumerate(bands.words) if word.band in ("unsure", "not read"))

