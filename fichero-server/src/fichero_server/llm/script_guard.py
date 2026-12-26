"""A read in the wrong script fails its page (`processing.checks.wrong-script-fails-the-page`, #8187).

The read guard's other signs (a loop, too long, truncated) are warnings: the read lands marked. A read whose letters are
confidently in another script than the page's output should be in is not a poor read but the wrong one (a page the model
translated when it was asked to transcribe, or the reverse), so it fails the page and its dependents wait.

What the output should be in is per page and per output: a transcription is in the page's own script (the cascade's
answer); a translation is in the usual script of its target language. Nothing stated, nothing checked.
"""
from __future__ import annotations

import unicodedata
from collections import Counter
from typing import Any

from fichero_server.llm.read_guard import ReadFlag

WRONG_SCRIPT = "wrong-script"
#: Letters a text needs before its script is a confident finding (a word or two proves nothing).
MIN_LETTERS = 12
#: The share of the text's letters that must be in one other script. A page quoting another script stays under it.
CONFIDENCE = 0.8
#: Script codes read as one script: a variant is not a mismatch.
_FAMILY = {"Latf": "Latn", "Latg": "Latn", "Aran": "Arab", "Syre": "Syrc", "Syrj": "Syrc", "Syrn": "Syrc",
           "Hans": "Hani", "Hant": "Hani", "Hira": "Hani", "Kana": "Hani", "Jpan": "Hani"}


#: The page's tagged script's share of a reading's letters below which the reading is marked `wrong_script` (#8430). One
#: scorer with two thresholds: this mark, and `CONFIDENCE` for the page failure above (#8187). Both are named here.
MARK_SHARE = 0.6
#: The mark's flag kind. A flag of this kind shows the reading and keeps it out of agreement; it never fails the page.
WRONG_SCRIPT_MARK = "wrong_script"
#: The key a reading's box carries its share of letters in the page's tagged script under (#8430).
SCRIPT_SHARE_KEY = "script_share"


def _family(code: str) -> str:
    return _FAMILY.get(code, code)


def _letter_counts(text: str) -> Counter[str]:
    """How many of the text's letters are in each script (by family), from Unicode's script of each letter."""
    from fichero_server.llm.language_policy import _script_codes_by_first_word

    table = _script_codes_by_first_word()
    counts: Counter[str] = Counter()
    for ch in text or "":
        if ch.isalpha() and (code := table.get(unicodedata.name(ch, "").split(" ", 1)[0].lower())):
            counts[_family(code)] += 1
    return counts


def _script_name(code: str) -> str:
    """The English name of an ISO 15924 code (`Mymr` is Myanmar), from the same list the table is read from."""
    from fichero_server.formats.pagexml import _schema_vocabularies

    value = _schema_vocabularies()[1].get(code, code)
    return value.split(" - ", 1)[-1].strip()


def check_script(text: str, expected: str | None, *, model: str | None = None) -> ReadFlag | None:
    """A flag when at least `CONFIDENCE` of the text's letters (and at least `MIN_LETTERS` of them) are in one script
    that is not `expected`'s; None for a read in the expected script, a mix, no letters, or no expected script."""
    if not expected:
        return None
    counts = _letter_counts(text)
    total = sum(counts.values())
    if total < MIN_LETTERS:
        return None
    found, n = counts.most_common(1)[0]
    if found == _family(expected) or n / total < CONFIDENCE:
        return None
    who = model or "the model"
    return ReadFlag(WRONG_SCRIPT, f"{who} wrote in the {found} script where the {expected} script was expected",
                    {"expected": expected, "found": found, "share": round(n / total, 2),
                     "script_share": round(counts[_family(expected)] / total, 2)})


def script_share(text: str, expected: str | None) -> float | None:
    """The share of the text's letters in the page's tagged script (#8430); None for an untagged page or a text under
    `MIN_LETTERS` letters, where a share proves nothing."""
    if not expected:
        return None
    counts = _letter_counts(text)
    total = sum(counts.values())
    if total < MIN_LETTERS:
        return None
    return round(counts[_family(expected)] / total, 2)


def script_mark(text: str, expected: str | None, *, model: str | None = None) -> ReadFlag | None:
    """The per-reading mark (#8430): a flag of kind `WRONG_SCRIPT_MARK` when the share of the text's letters in the
    page's tagged script is below `MARK_SHARE` (and there are `MIN_LETTERS` letters). The measure records the share as
    `script_share` and the top other script. None for an untagged page, a short text, or a share at or above the mark."""
    if not expected:
        return None
    counts = _letter_counts(text)
    total = sum(counts.values())
    if total < MIN_LETTERS:
        return None
    want = _family(expected)
    share = counts[want] / total
    if share >= MARK_SHARE:
        return None
    top, n = max(((code, c) for code, c in counts.items() if code != want), key=lambda pair: pair[1])
    who = model or "the model"
    return ReadFlag(WRONG_SCRIPT_MARK,
                    f"{who} wrote {round(share * 100)}% of its letters in the {_script_name(want)} script, where "
                    f"{_script_name(want)} was expected; most are in {_script_name(top)}",
                    {"script": expected, "script_share": round(share, 2), "top_other": top,
                     "top_other_share": round(n / total, 2)})


def expected_script(library_path: str | None, document_id: str | None, *, reading_kind: str | None,
                    target_language: str | None) -> str | None:
    """The script a page's output should be in: a translation's target language's usual script; any other reading, the
    page's own script as the cascade states it (page, folder, project). None when nothing says."""
    if reading_kind == "translation":
        from fichero_server.recipes.names import usual_script

        return usual_script(target_language)
    if not library_path or not document_id:
        return None
    from fichero_server.db import db_manager
    from fichero_server.llm.language_policy import RESOLVED, resolve_script
    from fichero_server.models import Document
    from fichero_server.models.source_declarations import project_facts

    db = db_manager.get_database(library_path)
    document = db.get(Document, document_id)
    if document is None:
        return None
    found = resolve_script(document=document, project=project_facts(db))
    return found.language if found.status == RESOLVED else None


def failure_of(flag: dict[str, Any] | None) -> str | None:
    """The sentence a page fails with when its read's flag is a wrong script; None for any other flag (a warning)."""
    return flag["reason"] if flag and flag.get("kind") == WRONG_SCRIPT else None
