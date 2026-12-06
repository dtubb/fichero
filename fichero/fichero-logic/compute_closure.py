#!/usr/bin/env python3
"""Compute which app sources and unit-test files can build host-less (see README.md).

Heuristic, token-level: a source file is "logic" if it imports no UI framework, is not under
Views/App/Intents, and (transitively) references no top-level name declared in a non-logic file.
A test file is host-less if it imports no UI framework and references only logic sources and
other host-less test files. Output: sources.txt (relative to fichero/fichero) and tests.txt
(relative to fichero/Tests/Unit). The compiler is the final judge; `excluded.txt` lists files
the compiler rejected and is subtracted afterwards.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FICHERO = os.path.dirname(HERE)  # .../fichero
APP = os.path.join(FICHERO, "fichero")
TESTS = os.path.join(FICHERO, "Tests", "Unit")

TOP = re.compile(
    r"^(?:@\w+(?:\([^)]*\))?\s+)*(?:(?:public|internal|private|fileprivate|final|open|indirect|nonisolated)\s+)*"
    r"(?:class|struct|enum|actor|protocol|typealias|func|let|var)\s+([A-Za-z_]\w*)",
    re.M,
)
EXT = re.compile(
    r"^\s*(?:@\w+\s+)*(?:(?:public|internal|private|fileprivate|nonisolated)\s+)*extension\s+([A-Za-z_][\w.]*)", re.M
)
TOK = re.compile(r"[A-Za-z_]\w*")
UI = re.compile(
    r"^\s*(?:@testable\s+)?import\s+(SwiftUI|AppKit|UIKit|WebKit|PDFKit|RealityKit|Sparkle|AppIntents|Intents|MapKit|"
    r"QuickLook|Vision|SceneKit|AVKit|Charts|ServiceManagement|UserNotifications|XCTest)",
    re.M,
)


def walk(base, subs=("",)):
    out = []
    for sub in subs:
        for dp, _, fn in os.walk(os.path.join(base, sub)):
            out += [os.path.join(dp, f) for f in fn if f.endswith(".swift")]
    return out


def read(files):
    return {f: open(f, errors="ignore").read() for f in files}


def index(src):
    defs = {}
    for f, s in src.items():
        for m in TOP.finditer(s):
            if re.match(r"\s*(?:@\w+(?:\([^)]*\))?\s+)*(?:private|fileprivate)\b", m.group(0)):
                continue  # file-local: cannot be referenced from another file
            defs.setdefault(m.group(1), set()).add(f)
    uses = {f: set(TOK.findall(re.sub(r"//.*", "", s))) for f, s in src.items()}
    return defs, uses


def main():
    excluded = set()
    ex = os.path.join(HERE, "excluded.txt")
    if os.path.exists(ex):
        excluded = {l.strip() for l in open(ex) if l.strip() and not l.startswith("#")}
    files = walk(APP)
    src = read(files)
    defs, uses = index(src)
    bad = set()
    for f, s in src.items():
        rel = os.path.relpath(f, APP)
        if (UI.search(s) or "@main" in s
                or rel in excluded):
            bad.add(f)
    deps = {}
    for f in files:
        d = {g for t in uses[f] for g in defs.get(t, ()) if g != f}
        for m in EXT.finditer(src[f]):
            d |= defs.get(m.group(1).split(".")[0], set())
        deps[f] = d
    changed = True
    while changed:
        changed = False
        for f in files:
            if f not in bad and deps[f] & bad:
                bad.add(f)
                changed = True
    good = {f for f in files if f not in bad}

    tfiles = walk(TESTS, ("general", "mac"))
    tsrc = read(tfiles)
    tdefs, tuses = index(tsrc)
    tbad = set()
    for f, s in tsrc.items():
        rel = os.path.relpath(f, TESTS)
        if (UI.search(s) and not re.search(r"^\s*import\s+XCTest", s, re.M)) or re.search(
            r"^\s*import\s+(SwiftUI|AppKit|UIKit|WebKit|PDFKit|RealityKit)", s, re.M
        ):
            tbad.add(f)
        if "XCUIApplication" in s or "NSApplication" in s or "NSApp." in s or rel in excluded:
            tbad.add(f)
    tdeps = {}
    for f in tfiles:
        d = {g for t in tuses[f] for g in defs.get(t, ())}
        td = {g for t in tuses[f] for g in tdefs.get(t, ()) if g != f}
        tdeps[f] = (d, td)
    changed = True
    while changed:
        changed = False
        for f in tfiles:
            if f in tbad:
                continue
            d, td = tdeps[f]
            if (d & bad) or (td & tbad):
                tbad.add(f)
                changed = True
    tgood = [f for f in tfiles if f not in tbad]

    with open(os.path.join(HERE, "sources.txt"), "w") as o:
        o.write("\n".join(sorted(os.path.relpath(f, APP) for f in good)) + "\n")
    with open(os.path.join(HERE, "tests.txt"), "w") as o:
        o.write("\n".join(sorted(os.path.relpath(f, TESTS) for f in tgood)) + "\n")

    def n(s):
        return len(re.findall(r"^\s*@Test\b", s, re.M)) + len(re.findall(r"func\s+test\w+\(", s))

    print(f"app sources: {len(good)} of {len(files)} are logic-only")
    print(f"test files: {len(tgood)} of {len(tfiles)} host-less candidates")
    print(f"test funcs: {sum(n(tsrc[f]) for f in tgood)} of {sum(n(s) for s in tsrc.values())}")


if __name__ == "__main__":
    sys.exit(main())
