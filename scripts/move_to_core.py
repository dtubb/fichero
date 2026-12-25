#!/usr/bin/env python3
"""move_to_core — move Swift files from the app target into the FicheroCore package, and refuse what it cannot prove.

spec: code-organization — `code-org.core.one-import-line`, `code-org.core.move-is-only-a-move`.

    python3 scripts/move_to_core.py [--root DIR] [--check] <fichero/fichero/Models/...swift>...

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
  - a destination exists already.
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


def interface_problems(code: str) -> list[str]:
    """Declarations of `code` (comments and strings blanked) that sit outside any function body and have no access word, and structs
    whose stored properties have no explicit initialiser. A type's braces are told from a body's by the line that opens them."""
    problems: list[str] = []
    stack: list[dict] = []  # one per open brace: {"type": bool, "kind": str, "stored": bool, "init": bool, "line": int}
    for n, line in enumerate(code.splitlines(), 1):
        in_types = all(f["type"] for f in stack)
        m = _MEMBER.match(line)
        if m and in_types and m.group(2) != "case":
            if not _ACCESS_WORD.search(m.group(1)):
                problems.append(f"line {n}: `{line.strip()[:70]}` has no access word")
            if stack:
                top = stack[-1]
                if m.group(2) == "init":
                    top["init"] = True
                elif m.group(2) in ("var", "let") and not re.search(r"\b(?:static|class)\b", m.group(1)) and not line.rstrip().endswith("{"):
                    top["stored"] = True
        for ch in line:
            if ch == "{":
                t = _TYPE.search(line)
                stack.append({"type": bool(t) and in_types, "kind": t.group(1) if t else "", "stored": False, "init": False, "line": n})
            elif ch == "}" and stack:
                f = stack.pop()
                if f["kind"] == "struct" and f["stored"] and not f["init"]:
                    problems.append(f"line {f['line']}: a struct with stored properties has no explicit `init` (its memberwise one is internal)")
    return problems


def _imports_problems(code: str, what: str) -> list[str]:
    return [f"{what} imports {m}" for m in sorted({x.group(1) for x in _IMPORT.finditer(code)} - ALLOWED_IMPORTS - {"Fichero"})]


def plan(root: Path, files: list[str]) -> tuple[list[tuple[str, str]], list[str]]:
    """([(old, new) renames], refusals)."""
    moves: list[tuple[str, str]] = []
    refused: list[str] = []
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
        pair = [(rel, dest)]
        if len(found) != 1:
            why.append(f"{rel}: its suite {suite} is {'missing' if not found else 'found ' + str(len(found)) + ' times'} under {HOSTED}")
        else:
            tcode = strip_comments_and_strings((root / found[0]).read_text(encoding="utf-8"))
            why += _imports_problems(tcode, found[0])
            if ".tags(" in tcode:
                why.append(f"{found[0]}: uses .tags(, declared in the hosted target")
            pair.append((found[0], f"{TESTS}/{suite}"))
        why += [f"{new}: exists already" for _old, new in pair if (root / new).exists()]
        moves += pair
        refused += why
    return moves, refused


def main(argv: list[str]) -> int:
    root = Path(argv[argv.index("--root") + 1]) if "--root" in argv else ROOT
    skip = {argv[argv.index("--root") + 1]} if "--root" in argv else set()
    files = [a for a in argv if not a.startswith("--") and a not in skip]
    if not files:
        print(__doc__)
        return 2
    moves, refused = plan(root, files)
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
