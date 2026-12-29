"""Script sanity: flag the characters a reader drifted out of the page's script (`recipe.check.script-sanity`, #4948).

Readers drift: Latin letters inside Cyrillic, Greek look-alikes, Arabic presentation forms, private-use code points,
controls, U+FFFD. Each line is checked by Unicode script against the scripts the project declares (or `detect_scripts`
finds), and flagged, never corrected. Flags: `outside-script` (a letter of another script), `mixed-script-word` (one word
holding two scripts: a confusable), `private-use` (unless the project allows a named set from `seed/pua-sets.txt`, e.g.
MUFI), `unassigned`, `control`, `replacement` (U+FFFD) and `presentation-form` (a compatibility or presentation form such
as an Arabic isolated form or a fullwidth letter). The scripts and the private-use sets are data (ISO 15924 and the seed
file); nothing here lists a script. `penalty` turns the flags of one model's pages into the share and the reason step 3's
scoring takes.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Callable, Iterable

from fichero_server.recipes.names import SCRIPTS_FILE, script_name

PUA_FILE = Path(__file__).parent / "seed" / "pua-sets.txt"
#: Transcription conventions, the mark sets they allow, and Unicode's confusables reduced to cross-script letter pairs.
CONVENTIONS_FILE = Path(__file__).parent / "seed" / "conventions.txt"
MARK_SETS_FILE = Path(__file__).parent / "seed" / "mark-sets.txt"
CONFUSABLES_FILE = Path(__file__).parent / "seed" / "confusables.txt"
#: More combining marks than this on one base is an unexpected stack (a ponytail: per-script limits when a script needs them).
MAX_COMBINING_STACK = 3
#: Format characters that are ordinary text in Arabic and Indic scripts (zero-width non-joiner and joiner).
JOINERS = frozenset("\u200c\u200d")
#: Compatibility tags that are ordinary text (a no-break space, ª, ², ½): everything else is a presentation form.
ORDINARY_TAGS = frozenset({"noBreak", "super", "sub", "fraction"})
#: A bare `<compat>` form (the long s ſ, ǆ) is ordinary text unless it is a ligature (ﬁ, ﬂ).
#: A Unicode character name's first words that ISO 15924's value alias does not match.
_NAME_ALIASES = {"CJK": "Hani", "CANADIAN SYLLABICS": "Cans", "HANGUL": "Hang", "HIRAGANA": "Hira", "KATAKANA": "Kana"}
#: A script's parent (a variant is judged as its parent) and a composite's parts (ISO 15924 data, as `assemble._PARENT`).
_PARENT = {"Latf": "Latn", "Latg": "Latn", "Hans": "Hani", "Hant": "Hani", "Syre": "Syrc", "Syrj": "Syrc",
           "Syrn": "Syrc", "Aran": "Arab", "Cyrs": "Cyrl"}
_PARTS = {"Jpan": ("Hani", "Hira", "Kana"), "Kore": ("Hang", "Hani"), "Hrkt": ("Hira", "Kana")}


@lru_cache(maxsize=1)
def _prefixes() -> dict[str, str]:
    out: dict[str, str] = {}
    for line in SCRIPTS_FILE.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            code, _n, _english, _fr, pva, *_rest = line.split(";")
            if pva:
                out[pva.upper().replace("_", " ")] = code
    return {**out, **_NAME_ALIASES}


def script_of_char(ch: str) -> str | None:
    """The ISO 15924 code of a letter or mark's script from its Unicode name; None for Common, Inherited and anything
    whose name states no script."""
    if unicodedata.category(ch)[0] not in "LM":
        return None
    words = unicodedata.name(ch, "").split()
    prefixes = _prefixes()
    for n in range(min(3, len(words)), 0, -1):
        code = prefixes.get(" ".join(words[:n]))
        if code:
            return code
    return None


def _group(code: str, declared: frozenset[str]) -> str:
    """A script as the project counts it: a variant is its parent, a part of a declared composite is the composite."""
    code = _PARENT.get(code, code)
    for whole, parts in _PARTS.items():
        if whole in declared and code in parts:
            return whole
    return code


def declared(scripts: Iterable[str]) -> frozenset[str]:
    """The scripts a project declares, as the groups `_group` maps characters to."""
    given = frozenset(scripts)
    return frozenset(_group(s, given) for s in given)


@lru_cache(maxsize=1)
def _pua_sets() -> dict[str, tuple[int, int]]:
    out = {}
    for line in PUA_FILE.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            name, first, last, _what = line.split(";")
            out[name] = (int(first, 16), int(last, 16))
    return out


def _data_lines(path: Path) -> list[list[str]]:
    return [ln.split(";") for ln in path.read_text(encoding="utf-8").splitlines() if ln and not ln.startswith("#")]


@lru_cache(maxsize=1)
def _mark_sets() -> dict[str, tuple[int, int]]:
    return {name: (int(first, 16), int(last, 16)) for name, first, last, _what in _data_lines(MARK_SETS_FILE)}


@lru_cache(maxsize=1)
def _conventions() -> dict[str, tuple[frozenset[str], str]]:
    return {name: (frozenset(filter(None, sets.split(","))), what) for name, sets, what in _data_lines(CONVENTIONS_FILE)}


def convention_names() -> list[str]:
    return sorted(_conventions())


@lru_cache(maxsize=1)
def _confusables() -> dict[str, str]:
    return {chr(int(src, 16)): chr(int(tgt, 16)) for src, tgt in _data_lines(CONFUSABLES_FILE)}


def pua_set_names() -> list[str]:
    return sorted(_pua_sets())


@dataclass(frozen=True)
class Flag:
    kind: str
    index: int
    text: str            # the character, or the word for `mixed-script-word`
    codepoint: str       # "U+0041"; the first one of a word
    scripts: tuple[str, ...] = ()
    detail: str = ""


def detect_scripts(texts: Iterable[str], min_share: float = 0.1) -> frozenset[str]:
    """The scripts a body of text is written in: those holding at least `min_share` of its letters."""
    counts: Counter[str] = Counter()
    for text in texts:
        for ch in text:
            code = script_of_char(ch) if ch.isalpha() else None
            if code:
                counts[_PARENT.get(code, code)] += 1
    total = sum(counts.values())
    return frozenset(c for c, n in counts.items() if total and n / total >= min_share)


def check_line(text: str, scripts: Iterable[str], pua: Iterable[str] = (), convention: str | None = None,
               drawable: Callable[[str], bool] | None = None) -> tuple[Flag, ...]:
    """The flags of one line against the declared scripts (empty: only the script-free checks run), the allowed
    private-use sets (names from `pua_set_names`), the document's transcription `convention` (from `convention_names`;
    None: no mark set is judged) and `drawable`, a font check (None: not asked)."""
    allowed = declared(scripts)
    marks = _conventions()[convention] if convention is not None else None  # an unknown name is an error
    ranges = [_pua_sets()[name] for name in pua]  # an unknown set name is an error, not a silent no
    flags: list[Flag] = []
    for i, ch in enumerate(text):
        cp, cat = f"U+{ord(ch):04X}", unicodedata.category(ch)
        if ch == "�":
            flags.append(Flag("replacement", i, ch, cp, detail="the reader could not decode a character"))
        elif cat == "Co":
            if not any(lo <= ord(ch) <= hi for lo, hi in ranges):
                flags.append(Flag("private-use", i, ch, cp, detail="a private-use code point no allowed set covers"))
        elif cat in ("Cn", "Cs"):
            flags.append(Flag("unassigned", i, ch, cp, detail="not an assigned character"))
        elif cat == "Cc" and ch not in "\t":
            flags.append(Flag("control", i, ch, cp, detail="a control character"))
        elif cat == "Cf" and ch not in JOINERS:
            flags.append(Flag("invisible", i, ch, cp, detail="an invisible format character"))
        else:
            tag = unicodedata.decomposition(ch).split(" ", 1)[0]
            bare_compat = tag == "<compat>" and "LIGATURE" not in unicodedata.name(ch, "")
            if tag.startswith("<") and tag.strip("<>") not in ORDINARY_TAGS and cat[0] != "Z" and not bare_compat:
                flags.append(Flag("presentation-form", i, ch, cp,
                                  detail=f"a {tag.strip('<>')} compatibility form of {unicodedata.normalize('NFKC', ch)!r}"))
            code = script_of_char(ch)
            if code and allowed and _group(code, allowed) not in allowed:
                flags.append(Flag("outside-script", i, ch, cp, (code,), f"{script_name(code)}, not {_names(allowed)}"))
        if marks is not None and cat[0] == "L":
            outside = [n for n, (lo, hi) in _mark_sets().items() if lo <= ord(ch) <= hi and n not in marks[0]]
            if outside:
                flags.append(Flag("outside-convention", i, ch, cp, detail=f"{outside[0]} mark, not in {convention}: {marks[1]}"))
        if drawable is not None and not ch.isspace() and cat[0] != "C" and not drawable(ch):
            flags.append(Flag("undrawable", i, ch, cp, detail="no app font draws this character"))
    flags.extend(_mixed_words(text, allowed))
    flags.extend(_confusables_in_words(text, allowed))
    flags.extend(_normalisation_flags(text))
    return tuple(sorted(flags, key=lambda f: (f.index, f.kind)))


def _normalisation_flags(text: str) -> list[Flag]:
    """Not NFC (flagged at the first character that changes) and combining stacks (a base with too many marks)."""
    out: list[Flag] = []
    nfc = unicodedata.normalize("NFC", text)
    if nfc != text:
        i = next((k for k, (a, b) in enumerate(zip(text, nfc)) if a != b), min(len(text), len(nfc)) - 1)
        out.append(Flag("not-nfc", max(i, 0), text[max(i, 0)], f"U+{ord(text[max(i, 0)]):04X}", detail="not in Unicode NFC"))
    run = 0
    for i, ch in enumerate(text + " "):
        if unicodedata.category(ch) == "Mn":
            run += 1
        else:
            if run > MAX_COMBINING_STACK:
                base = i - run - 1
                out.append(Flag("combining-stack", max(base, 0), text[max(base, 0):i], f"U+{ord(text[max(base, 0)]):04X}",
                                detail=f"{run} combining marks on one character"))
            run = 0
    return out


def _confusables_in_words(text: str, allowed: frozenset[str]) -> list[Flag]:
    """A lookalike of another script inside a word that also holds a declared-script letter (Unicode confusables.txt)."""
    if not allowed:
        return []
    out = []
    for m in re.finditer(r"[^\W\d_]+", text):
        for i in range(m.start(), m.end()):
            ch, like = text[i], _confusables().get(text[i])
            code = script_of_char(ch)
            if like and code and _group(code, allowed) not in allowed and _group(script_of_char(like) or "", allowed) in allowed:
                out.append(Flag("confusable", i, ch, f"U+{ord(ch):04X}", (code,), f"looks like {like!r}"))
    return out


def _names(codes: Iterable[str]) -> str:
    return " or ".join(script_name(c) for c in sorted(codes))


def _mixed_words(text: str, allowed: frozenset[str]) -> list[Flag]:
    out, start = [], None
    for i in range(len(text) + 1):
        inside = i < len(text) and unicodedata.category(text[i])[0] in "LM"
        if inside and start is None:
            start = i
        elif not inside and start is not None:
            word = text[start:i]
            groups = sorted({_group(c, allowed) for c in map(script_of_char, word) if c})
            if len(groups) > 1:
                out.append(Flag("mixed-script-word", start, word, f"U+{ord(word[0]):04X}", tuple(groups),
                                f"one word in {_names(groups)}"))
            start = None
    return out


@dataclass(frozen=True)
class PageReport:
    lines: tuple[tuple[Flag, ...], ...]
    chars: int

    @property
    def counts(self) -> Counter[str]:
        return Counter(f.kind for line in self.lines for f in line)

    @property
    def by_script(self) -> Counter[str]:
        """Flags that name a foreign script (`outside-script`, `confusable`), counted by that script, a character once per script."""
        seen = {(i, f.index, c) for i, line in enumerate(self.lines) for f in line if f.kind in ("outside-script", "confusable") for c in f.scripts}
        return Counter(c for _i, _at, c in seen)

    @property
    def flagged_chars(self) -> int:
        """Characters carrying at least one flag (a word counts its letters once)."""
        return sum(len(self._spans(i)) for i in range(len(self.lines)))

    def _spans(self, i: int) -> set[int]:
        spans: set[int] = set()
        for f in self.lines[i]:
            spans.update(range(f.index, f.index + len(f.text)))
        return spans


def check_page(lines: Iterable[str], scripts: Iterable[str], pua: Iterable[str] = (),
               convention: str | None = None) -> PageReport:
    given = list(lines)
    wanted = frozenset(scripts)
    return PageReport(tuple(check_line(t, wanted, pua, convention) for t in given), sum(len(t) for t in given))


@dataclass(frozen=True)
class Penalty:
    share: float                      # flagged characters over all characters, 0 to 1
    counts: dict[str, int] = field(default_factory=dict)
    reason: str = ""
    by_script: dict[str, int] = field(default_factory=dict)  # the foreign scripts behind `outside-script` and `confusable`


def penalty(pages: Iterable[PageReport]) -> Penalty:
    """One model's flags over its pages as the share and the reason step 3's scoring takes; no flags: share 0."""
    reports = list(pages)
    chars = sum(p.chars for p in reports)
    counts: Counter[str] = Counter()
    for p in reports:
        counts.update(p.counts)
    flagged = sum(p.flagged_chars for p in reports)
    if not flagged:
        return Penalty(0.0)
    said = ", ".join(f"{n} {kind}" for kind, n in sorted(counts.items()))
    by_script: Counter[str] = Counter()
    for p in reports:
        by_script.update(p.by_script)
    return Penalty(flagged / chars if chars else 0.0, dict(counts), f"{flagged} characters flagged ({said})", dict(by_script))
