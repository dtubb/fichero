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


def _family(code: str) -> str:
    return _FAMILY.get(code, code)


def check_script(text: str, expected: str | None, *, model: str | None = None) -> ReadFlag | None:
    """A flag when at least `CONFIDENCE` of the text's letters (and at least `MIN_LETTERS` of them) are in one script
    that is not `expected`'s; None for a read in the expected script, a mix, no letters, or no expected script."""
    if not expected:
        return None
    from fichero_server.llm.language_policy import _script_codes_by_first_word

    table = _script_codes_by_first_word()
    counts: Counter[str] = Counter()
    for ch in text or "":
        if ch.isalpha() and (code := table.get(unicodedata.name(ch, "").split(" ", 1)[0].lower())):
            counts[_family(code)] += 1
    total = sum(counts.values())
    if total < MIN_LETTERS:
        return None
    found, n = counts.most_common(1)[0]
    if found == _family(expected) or n / total < CONFIDENCE:
        return None
    who = model or "the model"
    return ReadFlag(WRONG_SCRIPT, f"{who} wrote in the {found} script where the {expected} script was expected",
                    {"expected": expected, "found": found, "share": round(n / total, 2)})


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
