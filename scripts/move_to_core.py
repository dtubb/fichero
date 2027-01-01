#!/usr/bin/env python3
"""move_to_core — move Swift files from the app target into the FicheroCore package, and refuse what it cannot prove.

spec: code-organization — `code-org.core.one-import-line`, `code-org.core.move-is-only-a-move`.

    python3 scripts/move_to_core.py [--root DIR] [--check] [--covered-by <Suite>Tests.swift]... <fichero/fichero/Models/...swift>...
    python3 scripts/move_to_core.py [--root DIR] --promote <fichero/fichero/Models/...swift>...   the preparatory commit, see below

A move is only a move: the tool does `git mv` of each source file to `fichero/fichero-core/Sources/FicheroCore/<feature>/`, and of
its same-name `<Name>Tests.swift` suite to `fichero/fichero-core/Tests/FicheroCoreTests/`, and changes one thing in a test: its
`@testable import Fichero` becomes `import FicheroCore`, so the suite proves the public interface. It adds no access word and
writes no initialiser; a file whose interface is not already `public` is REFUSED, and the preparatory commit that makes it so
is written (and tested) by hand. Callers are never touched: the app sees the package through `App/CoreModule.swift`.

A file is refused (nothing moves, every reason printed) when:
  - it is not under `fichero/fichero/Models/` or `fichero/fichero/Services/`;
  - it imports a module outside the guard's ALLOWED_IMPORTS, or has a compile condition the package does not define;
  - a declaration outside a function body, in it, has no access word (`public`, `private`, `fileprivate`), or a struct with a
    stored property has no explicit `init`;
  - its same-name suite is missing, found twice, uses `.tags(`, or imports a module outside ALLOWED_IMPORTS;
  - its same-name suite is missing and no `--covered-by` suite that moves in the same batch names its primary type
    (the first struct, enum, class, actor or protocol it declares): "write its suite first";
  - a destination exists already.
`--covered-by` may repeat. Each named suite must move in the batch: a suite that stays hosted covers nothing, and is refused.
`--promote` is the preparatory step: it adds `public` to every declaration that lacks an access word and writes a `public init` (same
labels, order and defaults as the memberwise one) for each struct that relies on the memberwise init; commit it, and the app's own build
and tests, before the move. A tag a suite uses (`.tags(.x)`) must be declared in `Tests/FicheroCoreTests/CoreTestTags.swift`.
`--check` judges and prints, and moves nothing. Exit 1 is a refusal.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from check_swift_core_boundary import _IF, _IMPORT, _KNOWN_CONDITION, ALLOWED_IMPORTS
from check_swift_one_type_per_file import strip_comments_and_strings

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIRS = ("fichero/fichero/Models/", "fichero/fichero/Services/")
SOURCES = "fichero/fichero-core/Sources/FicheroCore"
TESTS = "fichero/fichero-core/Tests/FicheroCoreTests"
HOSTED = "fichero/Tests/Unit"
_TYPE = re.compile(r"\b(struct|enum|class|actor|protocol|extension)\b")
_MODS = r"(?:(?:public|open|package|internal|private|fileprivate|static|class|final|nonisolated|mutating|nonmutating|override|convenience|required|indirect|lazy|weak|unowned|dynamic)(?:\([^)]*\))?\s+)*"
_MEMBER = re.compile(r"^\s*(?:@\w+(?:\([^)]*\))?\s+)*(" + _MODS + r")(struct|enum|class|actor|protocol|typealias|func|var|let|init|subscript|case)\b")
_ACCESS_WORD = re.compile(r"\b(?:public|open|private|fileprivate)\b")
_TESTABLE = re.compile(r"^([ \t]*)@testable[ \t]+import[ \t]+Fichero[ \t]*$", re.MULTILINE)
_PRIMARY = re.compile(r"^[ \t]*(?:(?:public|open|internal|final|nonisolated|private|fileprivate)[ \t]+)*(?:struct|enum|class|actor|protocol)[ \t]+(\w+)", re.MULTILINE)  # the first type a file declares


_STORED = re.compile(r"^\s*(?:@\w+(?:\([^)]*\))?\s+)*((?:(?:private|fileprivate|internal|public|let|var|nonisolated|lazy|weak)(?:\([^)]*\))?\s+)*?)(let|var)\s+(\w+)\s*(?::\s*([^={]+?))?\s*(?:=\s*(.+?))?\s*$")


def _interface(code: str) -> tuple[list[tuple[int, re.Match]], list[dict]]:
    """(declarations outside any function body with no access word, as (line, match); structs with stored properties and no `init`).
    A type's braces are told from a body's by the line that opens them; a protocol's members take the protocol's access."""
    missing: list[tuple[int, re.Match]] = []
    bare: list[dict] = []
    stack: list[dict] = []  # one per open brace: {"type": bool, "kind": str, "stored": [..], "init": bool, "line": int}
    for n, line in enumerate(code.splitlines(), 1):
        in_types = all(f["type"] for f in stack)
        m = _MEMBER.match(line)
        if m and in_types and m.group(2) != "case":
            in_protocol = bool(stack) and stack[-1]["kind"] == "protocol"
            if not in_protocol and not _ACCESS_WORD.search(m.group(1)):
                missing.append((n, m))
            if stack:
                top = stack[-1]
                if m.group(2) == "init":
                    top["init"] = True
                elif m.group(2) in ("var", "let") and not re.search(r"\b(?:static|class)\b", m.group(1)) and "{" not in line.split("=")[0]:  # a `{` before any `=` opens a computed property
                    top["stored"].append(n)
        for ch in line:
            if ch == "{":
                t = _TYPE.search(line)
                stack.append({"type": bool(t) and in_types, "kind": t.group(1) if t else "", "stored": [], "init": False, "line": n})
            elif ch == "}" and stack:
                f = stack.pop()
                if f["kind"] == "struct" and f["stored"] and not f["init"]:
                    bare.append(f)
    return missing, bare


def interface_problems(code: str) -> list[str]:
    """Declarations of `code` (comments and strings blanked) that sit outside any function body and have no access word, and structs
    whose stored properties have no explicit initialiser."""
    missing, bare = _interface(code)
    out = [(n, f"line {n}: `{code.splitlines()[n - 1].strip()[:70]}` has no access word") for n, _m in missing]
    out += [(f["line"], f"line {f['line']}: a struct with stored properties has no explicit `init` (its memberwise one is internal)") for f in bare]
    return [text for _n, text in sorted(out, key=lambda x: x[0])]


def promote(src: str) -> str:
    """`src` with `public` added to every declaration `interface_problems` flags, and a `public init` written for each struct that
    relies on its memberwise one (same labels, order and defaults, so every call site stays valid). Raises ValueError on a stored
    property it cannot put in an initialiser. Run it in its own preparatory commit, before the move."""
    code = strip_comments_and_strings(src)
    missing, bare = _interface(code)
    lines = src.splitlines(keepends=True)
    edits: list[tuple[int, int, int, str]] = []  # (line index, 1 = column edit / 0 = whole-line insert, column, text), applied bottom-up
    for n, m in missing:
        col = m.start(1)
        edits.append((n - 1, 1, col, "public "))
        clines = code.splitlines()
        depth, j = clines[n - 1].count("(") - clines[n - 1].count(")"), n
        while depth > 0 and j < len(clines) and not clines[n - 1].rstrip().endswith("("):  # a parameter list wrapped over lines stays aligned under its first parameter
            edits.append((j, 1, 0, " " * len("public ")))
            depth += clines[j].count("(") - clines[j].count(")")
            j += 1
    for f in bare:
        params, body = [], []
        for ln in f["stored"]:
            text = lines[ln - 1]
            sm = _STORED.match(text)
            if not sm or "private" in sm.group(1):
                raise ValueError(f"line {ln}: cannot write an init for stored property `{text.strip()[:60]}`")
            kind, name, typ, default = sm.group(2), sm.group(3), (sm.group(4) or "").strip(), sm.group(5)
            if kind == "let" and default:
                continue  # a constant with a value is not in the memberwise init
            if not typ:
                raise ValueError(f"line {ln}: `{name}` has no written type, so an init parameter cannot be typed")
            params.append(f"{name}: {typ}" + (f" = {default}" if default else ""))
            body.append(name)
        pad = re.match(r"[ \t]*", lines[f["line"] - 1]).group(0) + "    "
        init = f"{pad}public init({', '.join(params)}) {{\n" + "".join(f"{pad}    self.{b} = {b}\n" for b in body) + f"{pad}}}\n\n"
        edits.append((f["line"], 0, 0, init))
    for i, kind, col, text in sorted(edits, reverse=True):
        if kind == 0:
            lines.insert(i, text)
        else:
            lines[i] = lines[i][:col] + text + lines[i][col:]
    return "".join(lines)


def _imports_problems(code: str, what: str) -> list[str]:
    return [f"{what} imports {m}" for m in sorted({x.group(1) for x in _IMPORT.finditer(code)} - ALLOWED_IMPORTS - {"Fichero"})]


def plan(root: Path, files: list[str], covered_by: tuple[str, ...] = ()) -> tuple[list[tuple[str, str]], list[str]]:
    """([(old, new) renames], refusals). A file with no same-name suite moves only when a suite named in `covered_by` moves in this
    batch and names the file's primary type; a suite that stays hosted covers nothing."""
    moves: list[tuple[str, str]] = []
    refused: list[str] = []
    checked: list[tuple[str, str, str, list[str], str, list[str]]] = []  # (rel, dest, code, refusals, suite, hosted suites found)
    batch: dict[str, str] = {}  # the suite files this batch moves, by name, to their hosted path
    for rel in files:
        path = root / rel
        if not rel.startswith(SOURCE_DIRS) or not rel.endswith(".swift") or not path.is_file():
            refused.append(f"{rel}: not a Swift file under fichero/fichero/Models/ or Services/")
            continue
        code = strip_comments_and_strings(path.read_text(encoding="utf-8"))
        why = _imports_problems(code, rel)
        why += [f"{rel}: #if {c.strip()} is a condition the package does not define" for c in _IF.findall(code) if not _KNOWN_CONDITION.match(c.strip())]
        why += [f"{rel}: {p}" for p in interface_problems(code)]
        dest = f"{SOURCES}/{'/'.join(Path(rel).parts[3:])}"  # drop fichero/fichero/<Models|Services>
        suite = f"{Path(rel).stem}Tests.swift"
        found = sorted(p.relative_to(root).as_posix() for p in (root / HOSTED).rglob(suite))
        if len(found) == 1:
            batch[suite] = found[0]
        checked.append((rel, dest, code, why, suite, found))
    for name in covered_by:
        if name not in batch:
            refused.append(f"--covered-by {name}: no file in this batch moves with that suite (a suite that stays hosted covers nothing)")
    for rel, dest, code, why, suite, found in checked:
        pair = [(rel, dest)]
        if len(found) == 1:
            tcode = strip_comments_and_strings((root / found[0]).read_text(encoding="utf-8"))
            why += _imports_problems(tcode, found[0])
            tags = set(re.findall(r"\.tags\(([^)]*)\)", tcode))
            declared = (root / TESTS / "CoreTestTags.swift")
            known = set(re.findall(r"@Tag\s+static\s+var\s+(\w+)", declared.read_text(encoding="utf-8"))) if declared.is_file() else set()
            for tag in sorted({t.strip().lstrip(".") for group in tags for t in group.split(",")} - known):
                why.append(f"{found[0]}: uses .tags(.{tag}), declared in the hosted target and not in {TESTS}/CoreTestTags.swift")
            pair.append((found[0], f"{TESTS}/{suite}"))
        elif not found:
            primary = _PRIMARY.search(code)
            covers = [batch[name] for name in covered_by if name in batch]
            named = bool(primary) and any(
                re.search(rf"\b{re.escape(primary.group(1))}\b", strip_comments_and_strings((root / c).read_text(encoding="utf-8")))
                for c in covers
            )
            if not named:
                why.append(f"{rel}: its suite {suite} is missing under {HOSTED}; write its suite first, or name with --covered-by a suite moving in this batch that names {primary.group(1) if primary else 'its primary type'}")
        else:
            why.append(f"{rel}: its suite {suite} is found {len(found)} times under {HOSTED}")
        why += [f"{new}: exists already" for _old, new in pair if (root / new).exists()]
        moves += pair
        refused += why
    return moves, refused


def main(argv: list[str]) -> int:
    root = Path(argv[argv.index("--root") + 1]) if "--root" in argv else ROOT
    covered_by = tuple(argv[i + 1] for i, a in enumerate(argv) if a == "--covered-by" and i + 1 < len(argv))
    skip = ({argv[argv.index("--root") + 1]} if "--root" in argv else set()) | set(covered_by)
    files = [a for a in argv if not a.startswith("--") and a not in skip]
    if not files:
        print(__doc__)
        return 2
    if "--promote" in argv:
        for rel in files:
            path = root / rel
            path.write_text(promote(path.read_text(encoding="utf-8")), encoding="utf-8")
            print(f"promoted {rel}")
        return 0
    moves, refused = plan(root, files, covered_by)
    if refused:
        print("\n".join(f"REFUSED {r}" for r in refused))
        return 1
    for old, new in moves:
        print(f"{old} -> {new}")
        if "--check" in argv:
            continue
        (root / new).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "mv", old, new], cwd=root, check=True)
        if new.startswith(TESTS):
            p = root / new
            p.write_text(_TESTABLE.sub(r"\1import FicheroCore", p.read_text(encoding="utf-8")), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
