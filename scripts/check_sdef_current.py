#!/usr/bin/env python3
"""AppleScript dictionary freshness guardrail and generator (#5262).

The action registry is the one source. Every registered action not listed in EXCLUDED becomes one
`<command>` in the Fichero Suite of `fichero/fichero/Fichero.sdef` and of `fichero/fichero/FicheroDebug.sdef`
(the Debug dictionary repeats the user suites word for word). `Services/AppleScript/ActionVerbTable.swift` (rows in `ActionVerbRows<N>.swift`) maps each
verb back to its action name. Each command is bound to the one generic class `FicheroActionCommand`, takes
the action's parameters as one JSON object (the direct parameter) and returns the action result as JSON.
The Swift side forwards the verb and the JSON to `POST /api/actions/invoke`.

Only the text between the two marker comments is written; the hand-written window and view verbs stay.

The check regenerates both dictionaries and the verb table in memory and fails when a committed file
differs, so a new, renamed or removed action cannot leave the dictionary behind.

Usage:
    scripts/check_sdef_current.py            # check
    scripts/check_sdef_current.py --write    # rewrite the dictionaries and the verb table
    scripts/check_sdef_current.py --print    # the generated block to stdout
    scripts/check_sdef_current.py --self-test
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path
from xml.sax.saxutils import quoteattr

ROOT = Path(__file__).resolve().parent.parent
ENGINE_SRC = ROOT / "fichero-server" / "src"
APP_DIR = ROOT / "fichero" / "fichero"
VERB_DIR = APP_DIR / "Services" / "AppleScript"
SDEFS = [APP_DIR / "Fichero.sdef", APP_DIR / "FicheroDebug.sdef"]

BEGIN = "<!-- BEGIN GENERATED ACTION VERBS (scripts/check_sdef_current.py) -->"
END = "<!-- END GENERATED ACTION VERBS -->"
COMMAND_CLASS = "FicheroActionCommand"
CODE_PREFIX = "FACT"

#: {action name: reason} -- registered actions that get no AppleScript verb.
EXCLUDED: dict[str, str] = {
    "import.file": "the hand-written `import file` verb already has that name",
    "worker.start": "registered only in the dev feature tier; the shipped app never has it",
    "worker.stop": "registered only in the dev feature tier; the shipped app never has it",
    "worker.tell": "registered only in the dev feature tier; the shipped app never has it",
    "mcp.call_tool": "runs a tool on an external MCP server for the chat loop; not a library action",
    "kg.rebuild": "only records the start of work its own route does and refuses from any other door (`api/routes/kg/long_job.py`)",
    "pykeen.train": "only records the start of work its own route does and refuses from any other door (`api/routes/kg/long_job.py`)",
    "kg.predictions.apply": "only records the start of work its own route does and refuses from any other door (`api/routes/kg/long_job.py`)",
}


def verb_for(action_name: str) -> str:
    """`claim.create` -> `claim create`; every non-alphanumeric run becomes one space."""
    return re.sub(r"[^a-z0-9]+", " ", action_name.lower()).strip()


def registered_actions() -> list[tuple[str, str, bool]]:
    """(name, description, undoable) for every registered action, sorted by name."""
    sys.path.insert(0, str(ENGINE_SRC))
    import fichero_server.api.main  # noqa: F401  (importing the app registers every action)
    from fichero_server.actions.registry import registry

    out = []
    for reg in registry.all():
        doc = (reg.params_model.__doc__ or reg.execute.__doc__ or "").strip()
        first = re.split(r"\n\s*\n", doc)[0] if doc else ""
        out.append((reg.name, " ".join(first.split()), bool(reg.undoable)))
    return sorted(out)


def _codes(verbs: list[str], taken: set[str]) -> dict[str, str]:
    """A stable four-character code per verb; a clash moves the later verb to the next salt."""
    codes: dict[str, str] = {}
    used = set(taken)
    alphabet = "0123456789abcdefghijklmnopqrstuvwxyz"
    for verb in sorted(verbs):
        salt = 0
        while True:
            digest = int(hashlib.sha256(f"{verb}/{salt}".encode()).hexdigest(), 16)
            tail = "".join(alphabet[(digest // 36**i) % 36] for i in range(4))
            if CODE_PREFIX + tail not in used:
                break
            salt += 1
        used.add(CODE_PREFIX + tail)
        codes[verb] = CODE_PREFIX + tail
    return codes


def hand_written(text: str) -> tuple[set[str], set[str]]:
    """The command names and codes already in a dictionary outside the generated block."""
    outside = re.sub(re.escape(BEGIN) + r".*?" + re.escape(END), "", text, flags=re.S)
    return (
        set(re.findall(r'<command name="([^"]+)"', outside)),
        set(re.findall(r'<command name="[^"]+" code="([^"]+)"', outside)),
    )


def render(
    actions: list[tuple[str, str, bool]], hand_names: set[str], hand_codes: set[str]
) -> str:
    kept = [a for a in actions if a[0] not in EXCLUDED]
    verbs = [verb_for(name) for name, _, _ in kept]
    if len(set(verbs)) != len(verbs):
        dupes = sorted({v for v in verbs if verbs.count(v) > 1})
        raise SystemExit(f"two actions share an AppleScript verb: {dupes}")
    clash = sorted(set(verbs) & hand_names)
    if clash:
        raise SystemExit(
            f"an action verb is also a hand-written command (add its action to EXCLUDED): {clash}"
        )
    codes = _codes(verbs, hand_codes)
    lines = [f"        {BEGIN}"]
    for name, doc, undoable in kept:
        verb = verb_for(name)
        text = (
            f"Run the action {name}."
            + (f" {doc}" if doc else "")
            + (" Undoable." if undoable else "")
        )
        lines.append(
            f"        <command name={quoteattr(verb)} code={quoteattr(codes[verb])} description={quoteattr(text)}>"
            f'<cocoa class="{COMMAND_CLASS}"/>'
            '<direct-parameter type="text" optional="yes" description="The action\'s parameters as a JSON object."/>'
            '<result type="text" description="The action result as JSON."/>'
            "</command>"
        )
    lines.append(f"        {END}")
    return "\n".join(lines)


def splice(text: str, block: str) -> str:
    """Replace the marked block; on first run insert it before the end of the Fichero Suite."""
    if BEGIN in text:
        start = text.index(f"        {BEGIN}")
        end = text.index(END) + len(END)
        return text[:start] + block + text[end:]
    marker = text.index('<suite name="Fichero Suite"')
    end = text.index("    </suite>", marker)
    return text[:end] + block + "\n\n" + text[end:]


ROWS_PER_FILE = 150
HEADER = "// Generated by scripts/check_sdef_current.py from the action registry (#5262). Do not edit.\n\n#if os(macOS)\n"


def render_verb_tables(actions: list[tuple[str, str, bool]]) -> dict[Path, str]:
    """The Swift table from an AppleScript verb back to its action name (the verb text loses `_` and `.`).

    The rows are split over `ActionVerbRows<N>` enums of at most ROWS_PER_FILE rows, one file each, so no
    file or type body passes SwiftLint's length limits; `ActionVerbTable` merges them."""
    rows = [f'        "{verb_for(name)}": "{name}"' for name, _, _ in actions if name not in EXCLUDED]
    chunks = [rows[i : i + ROWS_PER_FILE] for i in range(0, len(rows), ROWS_PER_FILE)]
    out: dict[Path, str] = {}
    for n, chunk in enumerate(chunks, 1):
        body = ",\n".join(chunk)
        out[VERB_DIR / f"ActionVerbRows{n}.swift"] = (
            f"{HEADER}enum ActionVerbRows{n} {{\n"
            "    static let rows: [String: String] = [\n"
            f"{body}\n"
            "    ]\n"
            "}\n"
            "#endif\n"
        )
    parts = ",\n        ".join(f"ActionVerbRows{n}.rows" for n in range(1, len(chunks) + 1))
    out[VERB_DIR / "ActionVerbTable.swift"] = (
        f"{HEADER}enum ActionVerbTable {{\n"
        "    /// AppleScript verb -> registered action name.\n"
        "    static let actionForVerb: [String: String] = [\n"
        f"        {parts}\n"
        "    ].reduce(into: [:]) { $0.merge($1) { first, _ in first } }\n"
        "}\n"
        "#endif\n"
    )
    return out


def generate() -> dict[Path, str]:
    actions = registered_actions()
    out = render_verb_tables(actions)
    for path in SDEFS:
        text = path.read_text()
        names, codes = hand_written(text)
        out[path] = splice(text, render(actions, names, codes))
    return out


def self_test() -> None:
    assert verb_for("claim.create") == "claim create"
    assert verb_for("classification:rename") == "classification rename"
    block = render([("a.b", "Doc.", True), ("mcp.call_tool", "", False)], set(), set())
    assert 'name="a b"' in block and "mcp" not in block and "Undoable." in block
    text = '<suite name="Fichero Suite" code="FICH">\n    </suite>\n'
    once = splice(text, block)
    assert splice(once, block) == once
    try:
        render([("a.b", "", False), ("a_b", "", False)], set(), set())
    except SystemExit:
        pass
    else:
        raise AssertionError("a verb clash was not refused")
    print("check_sdef_current self-test passed")


REMEDY = "run scripts/check_sdef_current.py --write and commit its output"


def stale(fresh: dict[Path, str]) -> list[str]:
    bad = [
        str(p.relative_to(ROOT))
        for p, text in fresh.items()
        if not p.exists() or p.read_text() != text
    ]
    return bad


def leftover_rows(fresh: dict[Path, str]) -> list[Path]:
    return [p for p in sorted(VERB_DIR.glob("ActionVerbRows*.swift")) if p not in fresh]


def main(argv: list[str]) -> int:
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    if "--self-test" in argv:
        self_test()
        return 0
    if "--print" in argv:
        path = SDEFS[0]
        names, codes = hand_written(path.read_text())
        print(render(registered_actions(), names, codes))
        return 0
    if "--write" in argv:
        fresh = generate()
        for path in leftover_rows(fresh):
            path.unlink()
            print(f"removed {path.relative_to(ROOT)}")
        for path, text in fresh.items():
            path.write_text(text)
            print(f"wrote {path.relative_to(ROOT)}")
        return 0
    fresh = generate()
    bad = stale(fresh) + [str(p.relative_to(ROOT)) for p in leftover_rows(fresh)]
    if bad:
        print(f"check_sdef_current: out of date with the action registry: {', '.join(bad)}; {REMEDY}")
        return 1
    print("check_sdef_current: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
