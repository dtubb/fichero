"""Builder intake, Step 1.1 (#9351): the finding schema and its readers. A worker writes findings; this module only reads
and validates them. A bad finding is refused by name and the rest of the directory is still read."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

FICHERO_REPO = "fichero"
SEVERITIES = ("P0", "P1", "P2", "P3")
REQUIRED = ("title", "what_happened", "steps_to_reproduce", "expected", "actual", "severity", "source")
OPTIONAL = ("evidence", "files", "behaviour", "test", "stack", "repo")


@dataclass(frozen=True)
class Finding:
    title: str
    what_happened: str
    steps_to_reproduce: tuple
    expected: str
    actual: str
    severity: str
    source: dict
    evidence: tuple = ()
    files: tuple = ()
    behaviour: str = ""
    test: str = ""
    stack: tuple = ()
    repo: str = FICHERO_REPO


@dataclass(frozen=True)
class Refusal:
    name: str
    reason: str


def parse_finding(data, directory: Path) -> Finding:
    """One finding from decoded JSON; ValueError names the field at fault."""
    if not isinstance(data, dict):
        raise ValueError("a finding is a JSON object")
    missing = [k for k in REQUIRED if k not in data]
    if missing:
        raise ValueError("missing required field: " + ", ".join(missing))
    unknown = sorted(set(data) - set(REQUIRED) - set(OPTIONAL))
    if unknown:
        raise ValueError("unknown field: " + ", ".join(unknown))
    if data["severity"] not in SEVERITIES:
        raise ValueError(f"severity {data['severity']!r} is not one of {', '.join(SEVERITIES)}")
    root = directory.resolve()
    for p in data.get("evidence", []):
        if not (root / p).resolve().is_relative_to(root):
            raise ValueError(f"evidence path {p!r} is outside the findings directory")
    lists = {k: tuple(data.get(k, ())) for k in ("steps_to_reproduce", "evidence", "files", "stack")}
    scalars = {k: data[k] for k in data if k not in lists}
    return Finding(**lists, **scalars)


def read_findings(directory: Path):
    """(findings, refusals) for every `*.json` in `directory`, in name order."""
    found, refused = [], []
    for path in sorted(Path(directory).glob("*.json")):
        try:
            found.append(parse_finding(json.loads(path.read_text()), path.parent))
        except ValueError as e:  # json.JSONDecodeError is a ValueError
            refused.append(Refusal(path.name, str(e)))
    return found, refused


_LINES = (("Tool", "tool"), ("What happened", "what_happened"), ("Expected", "expected"))


def read_research_bugs(path: Path):
    """(findings, refusals) for a research worker's `fichero-bugs.md`: one finding per `##` heading. A section missing a
    `Tool:`, `What happened:` or `Expected:` line is refused under its heading."""
    found, refused = [], []
    for block in re.split(r"^## +", Path(path).read_text(), flags=re.M)[1:]:
        title, _, body = block.partition("\n")
        title = title.strip()
        got = {key: m.group(1).strip() for label, key in _LINES if (m := re.search(rf"^{label}:[ \t]*(.+)$", body, re.M))}
        absent = [label for label, key in _LINES if key not in got]
        if absent:
            refused.append(Refusal(title, "missing line: " + ", ".join(a + ":" for a in absent)))
            continue
        found.append(Finding(title=title, what_happened=got["what_happened"], steps_to_reproduce=(f"Tool: {got['tool']}",),
                             expected=got["expected"], actual=got["what_happened"], severity="P2",
                             source={"lane": "research", "commit": ""}))
    return found, refused
