"""Builder intake, Step 1.1 (#9351): the finding schema and its readers. A worker writes findings; this module only reads
and validates them. A bad finding is refused by name and the rest of the directory is still read."""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

from .waves import REPO as FICHERO_REPO

SEVERITIES = ("P0", "P1", "P2", "P3")
REQUIRED = ("title", "what_happened", "steps_to_reproduce", "expected", "actual", "severity", "source")
OPTIONAL = ("evidence", "files", "behaviour", "test", "stack", "repo")


@dataclass(frozen=True)
class Finding:
    title: str
    what_happened: str
    steps_to_reproduce: tuple[str, ...]
    expected: str
    actual: str
    severity: str
    source: dict[str, str]
    evidence: tuple[str, ...] = ()
    files: tuple[str, ...] = ()
    behaviour: str = ""
    test: str = ""
    stack: tuple[str, ...] = ()
    repo: str = FICHERO_REPO


@dataclass(frozen=True)
class Refusal:
    name: str
    reason: str


def parse_finding(data: object, directory: Path) -> Finding:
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
    for k in ("steps_to_reproduce", "evidence", "files", "stack"):
        if k in data and not (isinstance(data[k], list) and all(isinstance(i, str) for i in data[k])):
            raise ValueError(f"{k} must be a list of strings")
    for k in ("title", "what_happened", "expected", "actual", "behaviour", "test", "repo"):
        if k in data and not isinstance(data[k], str):
            raise ValueError(f"{k} must be a string")
    src = data["source"]
    if not (isinstance(src, dict) and isinstance(src.get("lane"), str) and isinstance(src.get("commit"), str)):
        raise ValueError("source must be an object with string lane and commit")
    root = directory.resolve()
    for p in data.get("evidence", []):
        if not (root / p).resolve().is_relative_to(root):
            raise ValueError(f"evidence path {p!r} is outside the findings directory")
    lists = {k: tuple(data.get(k, ())) for k in ("steps_to_reproduce", "evidence", "files", "stack")}
    scalars = {k: data[k] for k in data if k not in lists}
    return Finding(**lists, **scalars)


def read_findings(directory: Path) -> tuple[list[Finding], list[Refusal]]:
    """(findings, refusals) for every `*.json` in `directory`, in name order."""
    found, refused = [], []
    for path in sorted(Path(directory).glob("*.json")):
        try:
            found.append(parse_finding(json.loads(path.read_text()), path.parent))
        except (ValueError, OSError) as e:  # json.JSONDecodeError is a ValueError
            refused.append(Refusal(path.name, str(e)))
    return found, refused


_LINES = (("Tool", "tool"), ("What happened", "what_happened"), ("Expected", "expected"))


def read_research_bugs(path: Path) -> tuple[list[Finding], list[Refusal]]:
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


# --- Dedup (#9351, Step 1.2) ---


def normalise_title(title: str) -> str:
    """Lower case, a leading `fix:` or `bug:` dropped, runs of spaces and punctuation collapsed."""
    t = re.sub(r"^\s*(?:fix|bug)\s*:", "", title.strip(), flags=re.I)
    return re.sub(r"[\W_]+", " ", t.lower()).strip()


def signature(f: Finding) -> str:
    """The `test` id, else a hash of the first five `stack` frames with line numbers dropped and paths cut to their last two
    components (ponytail: a repository-root-relative path needs the root, which a finding does not carry); "" with neither."""
    if f.test:
        return f.test
    if not f.stack:
        return ""
    frames = []
    for frame in f.stack[:5]:
        path, _, rest = re.sub(r":\d+(?::\d+)?", "", frame).strip().partition(" ")
        frames.append("/".join(path.split("/")[-2:]) + " " + rest.strip())
    return hashlib.sha256("\n".join(frames).encode()).hexdigest()[:16]


def finding_id(f: Finding) -> str:
    """A hash of the finding's content: the same finding read twice has the same id."""
    return hashlib.sha256(json.dumps(asdict(f), sort_keys=True).encode()).hexdigest()[:12]


@dataclass(frozen=True)
class Known:
    """An issue already in the repository, open or closed, as the filer reads it."""
    number: int
    title: str
    state: str  # "open" or "closed"
    signature: str = ""
    sightings: int = 1
    seen_ids: frozenset[str] = frozenset()
    closed_commit: str = ""


@dataclass(frozen=True)
class Action:
    kind: str  # "file", "comment" or "reopen"
    finding: Finding
    number: int | None  # None for a new issue
    count: int
    comment: str = ""


def _comment(f: Finding, count: int) -> str:
    ev = ", ".join(f.evidence) or "none"
    return (f"Seen {count} times. Latest source: {f.source['lane']} at {f.source['commit']}. Evidence: {ev}.\n"
            f"<!-- finding:{finding_id(f)} -->")


def plan(findings: list[Finding], known: list[Known], newer: Callable[[str, str], bool]) -> list[Action]:
    """One action per matched issue or new defect, in input order. Two findings are one when their normalised titles or their
    non-empty signatures are equal, against `known` (open and closed) and earlier findings of the run. A match on an open issue is
    a comment; on a closed one a reopen when `newer(commit, closed_commit)`, else a comment; never a second issue. A finding whose
    id an issue already carries is skipped. Later findings of a run that match a new defect fold into its `file` action's count."""
    acts: list[Action] = []
    pending: dict[int, Known] = {}  # index in acts -> the issue (real or to be filed) that action stands for
    for f in findings:
        t, sig = normalise_title(f.title), signature(f)
        hit = next((i for i, k in pending.items() if normalise_title(k.title) == t or (sig and k.signature == sig)), None)
        if hit is None:
            match = next((k for k in known if normalise_title(k.title) == t or (sig and k.signature == sig)), None)
            if match is None:
                pending[len(acts)] = Known(number=0, title=f.title, state="new", signature=sig)
                acts.append(Action("file", f, None, 1))
                continue
            if finding_id(f) in match.seen_ids:
                continue
            count = match.sightings + 1
            kind = "reopen" if match.state == "closed" and newer(f.source["commit"], match.closed_commit) else "comment"
            pending[len(acts)] = Known(match.number, match.title, match.state, match.signature, count, match.seen_ids)
            acts.append(Action(kind, f, match.number, count, _comment(f, count)))
            continue
        a, k = acts[hit], pending[hit]
        count = a.count + 1
        pending[hit] = Known(k.number, k.title, k.state, k.signature or sig, count, k.seen_ids)
        acts[hit] = Action(a.kind, a.finding if a.kind == "file" else f, a.number, count, _comment(f, count) if a.kind != "file" else "")
    return acts
