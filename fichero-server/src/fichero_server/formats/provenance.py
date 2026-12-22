"""What an interchange file says about HOW its text was made (#8394), read the same way for every format.

A file that describes its making (ALTO `<Description>`, PAGE `<Metadata>`, hOCR `ocr-system`, TEI
`<revisionDesc>`/`<encodingDesc>`) files its pass as a machine reading or as corrected by a person.
A file that says nothing returns `None`: never a guess either way.
"""

from __future__ import annotations

import re

#: Words a file uses when a person checked or wrote the text.
_PERSON = re.compile(
    r"ground[\s_-]?truth|\bGT\b|corrected|proofread|manual(?:ly)?|hand[\s-]?(?:checked|corrected|transcri\w*)|"
    r"transcribed by|verified|validated|checked by|contentModification|postOperation",
    re.I,
)
#: Words that name software, for a PAGE `Creator` that could equally be a person's name.
_SOFTWARE = re.compile(
    r"\d+\.\d+|ocr|htr|kraken|tesseract|abbyy|transkribus|escriptorium|calamari|pylaia|loghi|ocropus|"
    r"finereader|read-?coop|software|engine|model|fichero|\bv\d",
    re.I,
)


def says_a_person(text: str) -> bool:
    return bool(_PERSON.search(text or ""))


def looks_like_software(text: str) -> bool:
    return bool(_SOFTWARE.search(text or ""))


def judge(*, software: str | None, words: str, person: str | None = None) -> str | None:
    """"corrected" when the file's words, or a named person, say a person checked it; "machine" when software is
    named and nothing says a person; None when the file says nothing."""
    if says_a_person(words) or (person and not looks_like_software(person)):
        return "corrected"
    return "machine" if software else None


def describe(parts: list[str]) -> str | None:
    """The file's own description, as written: its non-empty parts, joined."""
    return "; ".join(p.strip() for p in parts if p and p.strip()) or None
