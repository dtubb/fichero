"""The characters of a reading and the ones outside its script (#8597, the engine half of the Reader's Characters and
Out of script views).

The character data is the Unicode Consortium's own files, kept as guide data in the seed folder: `unicode-data.txt.gz`
(UnicodeData.txt: names, categories, compatibility decompositions) and `unicode-scripts.txt.gz` (Scripts.txt: the Script
property as code-point ranges). Nothing here lists a script's characters by hand; a script's table is what Scripts.txt
says it holds.

The out-of-script verdict on a whole reading is `script_guard`'s (`check_script`, `script_share`): this module adds the
per-character findings and the inventory around it, and reuses its family reading so the two agree on what a script is.
"""
from __future__ import annotations

import bisect
import gzip
import re
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from fichero_server.llm.script_guard import _family

KIND_ANOTHER_SCRIPT = "another_script"
KIND_PRIVATE_USE = "private_use"
KIND_COMPATIBILITY = "compatibility"
KIND_COMBINING_STACK = "combining_stack"
KIND_CONTROL = "control"

#: Marks in a row before the stack is unexpected. A Vietnamese or Indic stack is two or three marks; a fourth is a
#: keying or encoding fault. Ponytail: a per-script ceiling would need the script's own stacking data, which is not
#: in the Unicode files this module reads.
MAX_MARK_STACK = 3

#: Script codes that are not a script of their own: punctuation, digits and spacing shared by every script.
_NEUTRAL = frozenset({"Zyyy", "Zinh", "Zzzz"})

_SEED = Path(__file__).parents[1] / "recipes" / "seed"


@dataclass(frozen=True)
class CharInfo:
    code_point: int
    name: str
    category: str
    script: str | None
    compatibility: str | None

    @property
    def cp(self) -> str:
        return f"U+{self.code_point:04X}"


@dataclass
class Finding:
    kind: str
    char: CharInfo
    line: int
    column: int


@dataclass
class TableRow:
    char: CharInfo
    count: int

    @property
    def used(self) -> bool:
        return self.count > 0

    @property
    def code_point(self) -> str:
        return self.char.cp

    @property
    def name(self) -> str:
        return self.char.name


@dataclass
class Characters:
    script: str | None
    total_letters: int
    inventory: list[TableRow] = field(default_factory=list)
    table: list[TableRow] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)

    @property
    def counts(self) -> dict[str, int]:
        return dict(Counter(f.kind for f in self.findings))


@lru_cache(maxsize=1)
def _unicode_names() -> tuple[list[int], list[tuple[int, int, str, str, str | None]]]:
    """UnicodeData.txt as sorted ranges `(first, last, name, category, compatibility tag)`. A `<..., First>` ... `<..., Last>`
    pair is one range, named `BASE-XXXX` per code point as Unicode names them."""
    rows: list[tuple[int, int, str, str, str | None]] = []
    pending: int | None = None
    pending_name = ""
    with gzip.open(_SEED / "unicode-data.txt.gz", "rt", encoding="utf-8") as handle:
        for line in handle:
            fields = line.rstrip("\n").split(";")
            if len(fields) < 6:
                continue
            cp = int(fields[0], 16)
            name, category, decomposition = fields[1], fields[2], fields[5]
            compatibility = decomposition.split(" ", 1)[0] if decomposition.startswith("<") else None
            if name.endswith(", First>"):
                pending, pending_name = cp, name[1:-len(", First>")]
                continue
            if name.endswith(", Last>") and pending is not None:
                rows.append((pending, cp, pending_name, category, compatibility))
                pending = None
                continue
            rows.append((cp, cp, name, category, compatibility))
    rows.sort()
    starts = [row[0] for row in rows]
    return starts, rows


def _unicode_name(cp: int) -> tuple[str, str, str | None]:
    """`(name, category, compatibility tag)` of one code point; an unassigned one is `<unassigned>`."""
    starts, rows = _unicode_names()
    i = bisect.bisect_right(starts, cp) - 1
    if i < 0 or cp > rows[i][1]:
        return "<unassigned>", "Cn", None
    first, _last, name, category, compatibility = rows[i]
    if first != _last:
        name = f"{name}-{cp:04X}"
    return name, category, compatibility


@lru_cache(maxsize=1)
def _script_names() -> dict[str, str]:
    """ISO 15924 code by the English name Scripts.txt uses. The names are matched whole first, then by their first word,
    as `script_guard` reads them, so `Old Italic` and `Syriac` both land on their code."""
    from fichero_server.formats.pagexml import _schema_vocabularies
    from fichero_server.llm.language_policy import _script_codes_by_first_word

    whole: dict[str, str] = {}
    for code, value in _schema_vocabularies()[1].items():
        whole.setdefault(value.split(" - ", 1)[-1].strip().lower(), code)
    first_word = _script_codes_by_first_word()
    names: dict[str, str] = {}
    with gzip.open(_SEED / "unicode-scripts.txt.gz", "rt", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip() or line.startswith("#"):
                continue
            name = line.split("#", 1)[0].split(";", 1)[1].strip().replace("_", " ")
            if name.lower() not in names:
                names[name.lower()] = whole.get(name.lower()) or first_word.get(name.lower().split(" ", 1)[0]) or ""
    return names


@lru_cache(maxsize=1)
def _script_ranges() -> tuple[list[int], list[tuple[int, int, str]]]:
    """Scripts.txt as sorted ranges `(first, last, ISO 15924 code)`; a code point Scripts.txt does not list is unknown."""
    names = _script_names()
    rows: list[tuple[int, int, str]] = []
    pattern = re.compile(r"^([0-9A-F]{4,6})(?:\.\.([0-9A-F]{4,6}))?\s*;\s*([A-Za-z_ ]+?)\s*#")
    with gzip.open(_SEED / "unicode-scripts.txt.gz", "rt", encoding="utf-8") as handle:
        for line in handle:
            match = pattern.match(line)
            if not match:
                continue
            first = int(match.group(1), 16)
            last = int(match.group(2), 16) if match.group(2) else first
            raw = match.group(3).strip().replace("_", " ")
            # A name the ISO list does not know keeps its own name as its code: its letters are still a script.
            rows.append((first, last, names.get(raw.lower()) or raw))
    rows.sort()
    return [row[0] for row in rows], rows


def script_of(cp: int) -> str | None:
    """The ISO 15924 code Scripts.txt gives a code point (`Zyyy` for common characters); None when it lists none."""
    starts, rows = _script_ranges()
    i = bisect.bisect_right(starts, cp) - 1
    if i < 0 or cp > rows[i][1]:
        return None
    return rows[i][2]


def char_info(ch: str) -> CharInfo:
    cp = ord(ch)
    name, category, compatibility = _unicode_name(cp)
    return CharInfo(cp, name, category, script_of(cp), compatibility)


def script_table(code: str) -> list[CharInfo]:
    """The characters of one script, from Scripts.txt: its letters, marks and numbers, including the positional
    (initial, medial, final, isolated) presentation forms Unicode files in the same script. Ponytail: a Han table is
    some ninety thousand rows; the view pages it when that matters."""
    starts, rows = _script_ranges()
    table: list[CharInfo] = []
    for first, last, owner in rows:
        if owner != code:
            continue
        for cp in range(first, last + 1):
            name, category, compatibility = _unicode_name(cp)
            if category[:1] in ("L", "M", "N"):
                table.append(CharInfo(cp, name, category, code, compatibility))
    return table


def _is_letter(info: CharInfo) -> bool:
    return info.category[:1] == "L"


def _finding_kind(info: CharInfo, declared_family: str | None) -> str | None:
    if info.category in ("Cc", "Cf") and info.code_point not in (0x09, 0x0A, 0x0D):
        return KIND_CONTROL
    if info.category == "Co":
        return KIND_PRIVATE_USE
    if info.compatibility and info.compatibility != "<noBreak>":
        return KIND_COMPATIBILITY
    if declared_family and _is_letter(info) and info.script and info.script not in _NEUTRAL \
            and _family(info.script) != declared_family:
        return KIND_ANOTHER_SCRIPT
    return None


def characterise(text: str | None, declared: str | None) -> Characters:
    """The inventory of a reading's characters and the findings against its declared script (`declared`, an ISO 15924
    code; None when nothing states one, which leaves the script findings off and the rest on)."""
    text = text or ""
    declared_family = _family(declared) if declared else None
    counts: Counter[int] = Counter()
    infos: dict[int, CharInfo] = {}
    findings: list[Finding] = []
    total_letters = 0
    for line_no, line in enumerate(text.split("\n"), start=1):
        run = 0
        for column, ch in enumerate(line, start=1):
            if ch.isspace():
                run = 0
                continue
            info = infos.get(ord(ch)) or char_info(ch)
            infos[ord(ch)] = info
            counts[info.code_point] += 1
            if _is_letter(info):
                total_letters += 1
            if info.category.startswith("M"):
                run += 1
                if run > MAX_MARK_STACK:
                    findings.append(Finding(KIND_COMBINING_STACK, info, line_no, column))
                    continue
            else:
                run = 0
            kind = _finding_kind(info, declared_family)
            if kind:
                findings.append(Finding(kind, info, line_no, column))
    inventory = [TableRow(infos[cp], n) for cp, n in sorted(counts.items())]
    table: list[TableRow] = []
    if declared:
        for info in script_table(declared_family):
            table.append(TableRow(info, counts.get(info.code_point, 0)))
    return Characters(script=declared, total_letters=total_letters, inventory=inventory, table=table,
                      findings=findings)
