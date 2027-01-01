"""Builder intake, Step 1.1 (#9351): the finding schema and its readers. A worker writes findings; this module only reads
and validates them. A bad finding is refused by name and the rest of the directory is still read."""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Literal
from pathlib import Path

from .bulk_triage import norm as normalise_title
from .file_tool import FILED_LABEL
from . import roadmap, target_milestones, triage
from .land_tool import DEFAULT_BOUNDARY
from .train_areas import BUILDER_PATHS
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
    state: Literal["open", "closed"]
    signature: str = ""
    sightings: int = 1
    seen_ids: frozenset[str] = frozenset()
    closed_commit: str = ""


@dataclass(frozen=True)
class Action:
    kind: Literal["file", "comment", "reopen"]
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
    a comment; on a closed one a reopen when `newer(commit, closed_commit)`, else a comment; never a second issue. A finding
    whose id an issue, or an earlier finding of the run, already carries is skipped. Later findings of a run that match a new
    defect fold into its `file` action's count."""
    acts: list[Action] = []
    by_title: dict[str, Known] = {}
    by_sig: dict[str, Known] = {}
    for k in sorted(known, key=lambda k: k.state != "open"):  # an open issue wins over a closed one of the same title
        by_title.setdefault(normalise_title(k.title), k)
        if k.signature:
            by_sig.setdefault(k.signature, k)
    # per action index: (normalised title, signature, ids seen) of the issue or new defect that action stands for
    pending: list[tuple[str, str, frozenset[str]]] = []
    for f in findings:
        t, sig, fid = normalise_title(f.title), signature(f), finding_id(f)
        i = next((n for n, (pt, ps, _) in enumerate(pending) if pt == t or (sig and ps == sig)), None)
        if i is not None:
            pt, ps, ids = pending[i]
            if fid in ids:
                continue
            pending[i] = (pt, ps or sig, ids | {fid})
            a = acts[i]
            count = a.count + 1
            if a.kind == "file":
                acts[i] = Action("file", a.finding, None, count)
            else:
                acts[i] = Action(a.kind, f, a.number, count, _comment(f, count))
            continue
        match = by_title.get(t) or (by_sig.get(sig) if sig else None)
        if match is None:
            pending.append((t, sig, frozenset({fid})))
            acts.append(Action("file", f, None, 1))
            continue
        if fid in match.seen_ids:
            continue
        count = match.sightings + 1
        kind = "reopen" if match.state == "closed" and newer(f.source["commit"], match.closed_commit) else "comment"
        pending.append((t, sig or match.signature, match.seen_ids | {fid}))
        acts.append(Action(kind, f, match.number, count, _comment(f, count)))
    return acts


# --- Step 3.1: labels and the public-repository scrub (#9351) ---

PUBLIC_REPOS = (FICHERO_REPO,)  # a finding from any other repository is filed publicly only in its generic form
SCRUB = DEFAULT_BOUNDARY  # the patterns the merge check refuses: a home path, a token, a private key


def issue_labels(f: Finding, area: str) -> list[str]:
    """The labels an issue is filed with: its type, the spec's area label as given, its severity and the filer's mark."""
    return ["type:bug", area, f"severity:{f.severity}", FILED_LABEL]


def issue_body(f: Finding, finding_id: str) -> str:
    """The public issue text: what happened, expected and actual, the steps, the evidence names, then the files and stack when
    present, then the source lane, the commit tested and the finding id."""
    lines = [f.what_happened, "", f"Expected: {f.expected}", f"Actual: {f.actual}"]
    if f.steps_to_reproduce:
        lines += ["Steps:", *(f"  {s}" for s in f.steps_to_reproduce)]
    if f.evidence:
        lines.append("Evidence: " + ", ".join(f.evidence))
    if f.files:
        lines.append("Files: " + ", ".join(f.files))
    if f.stack:
        lines += ["Stack:", *(f"  {s}" for s in f.stack)]
    lines += ["", f"Source lane: {f.source['lane']}", f"Commit tested: {f.source['commit']}", f"Finding id: {finding_id}"]
    return "\n".join(lines)


def public_form(f: Finding) -> Finding:
    """The finding as a public issue may carry it: itself when its repository is public; else the generic form (title, what
    happened, expected and the `Tool:` steps), as the Projects guide requires."""
    if f.repo in PUBLIC_REPOS:
        return f
    tools = tuple(s for s in f.steps_to_reproduce if s.startswith("Tool:"))
    return Finding(title=f.title, what_happened=f.what_happened, steps_to_reproduce=tools, expected=f.expected, actual="",
                   severity=f.severity, source=f.source, repo=f.repo)


def public_refusals(f: Finding) -> list[Refusal]:
    """One Refusal per field of `f` that a public write must not carry: a scrub pattern matches it, or it names a private
    repository. The reason names the field, never the matched text. [] when the finding may be filed publicly."""
    fields = {"title": f.title, "what_happened": f.what_happened, "expected": f.expected, "actual": f.actual,
              "steps_to_reproduce": " ".join(f.steps_to_reproduce), "evidence": " ".join(f.evidence)}
    out = []
    for name, text in fields.items():
        if any(re.search(p, text) for p in SCRUB):
            out.append(Refusal(name, f"{name} holds a home path, a token or a private key: not filed publicly"))
        elif f.repo not in PUBLIC_REPOS and f.repo in text:
            out.append(Refusal(name, f"{name} names a private repository: not filed publicly"))
    return out


# --- Step 2.2: wave and blocked-by (#9351). Pure: the caller passes the milestone's waves and the steps in flight. The feed
# from the resolved spec plan (step 2.1) is not here yet. ---


@dataclass(frozen=True)
class PlanStep:
    number: int  # the step's issue number
    wave: int
    files: tuple[str, ...]  # the step's `Files:`
    done_when: tuple[str, ...]  # the step's `Done when:` test ids


@dataclass(frozen=True)
class Placement:
    wave: int
    blocked_by: int | None


def _blocks(f: Finding, s: PlanStep) -> bool:
    """Exact membership, never a substring: the finding's test id is one of the step's `Done when:` entries, or the file that
    test is in is one of its `Files:`; a finding's file is one of its `Files:` or `Done when:` entries."""
    named = {*s.files, *s.done_when}
    return bool((f.test and (f.test in named or f.test.split("::")[0] in s.files)) or any(p in named for p in f.files if p))


def place_bug(f: Finding, current: int, current_running: bool, in_flight: list[PlanStep]) -> Placement:
    """The wave of a bug and the step it blocks. A step in flight whose `Files:` or `Done when:` names the finding's test or one
    of its files is blocked by the bug, and the bug takes that step's wave (the lowest-numbered one when several match).
    Otherwise the bug joins the current wave, or the next one while the current wave is running."""
    hits = [s for s in in_flight if _blocks(f, s)]
    if hits:
        s = min(hits, key=lambda s: s.number)
        return Placement(wave=s.wave, blocked_by=s.number)
    return Placement(wave=current + 1 if current_running else current, blocked_by=None)


def sort_in_wave(bugs: list[tuple[Finding, int, int | None]]) -> list[tuple[Finding, int, int | None]]:
    """Bugs inside a wave, as (finding, sightings, issue number): most severe first, then most sightings, then lowest issue
    number. A bug with no number yet sorts after the numbered ones."""
    return sorted(bugs, key=lambda b: (SEVERITIES.index(b[0].severity), -b[1], b[2] is None, b[2] or 0))


# --- Step 2.1: the owning spec and milestone (#9351) ---

@dataclass(frozen=True)
class SpecPlacement:
    spec: str  # the owning spec under specs/, "" when absent
    milestone: str
    spec_writer_step: bool  # spec absent: one spec-writer step is filed beside the bug, and blocks it


def _area_specs(root: Path) -> list[tuple[str, str]]:
    """[(area path, spec path)] from code-areas.yaml."""
    doc = roadmap._yaml(root / roadmap.CODE_AREAS) or {}  # the one reader of code-areas.yaml
    return [(a["path"].rstrip("/") + "/", s) for a in doc.get("areas", []) for s in a.get("specs") or []]


def _file_score(spec: str, text: str, files: tuple[str, ...], areas: list[tuple[str, str]]) -> int:
    """How many of `files` the spec owns: under one of its code areas, or ending in a path named in backticks on one of its `Files:` lines
    (a whole path, cut at a `/`, so `a/b.py` does not match `xa/b.py`)."""
    named = [t for ln in text.splitlines() if ln.lstrip("- ").startswith("Files:") for t in re.findall(r"`([^`\s]+)`", ln)]
    return sum(any(f.startswith(a) for a, s in areas if s == spec) or any(f == t or f.endswith("/" + t) for t in named) for f in files)


def place(f: Finding, root: Path) -> SpecPlacement | Refusal:
    """The spec and milestone a finding belongs to, never guessed. Spec: the one that defines `behaviour`; else the one owning
    most of `files` (ties: lower build order, then path); else absent. Milestone: the spec's `> Milestone:`; with no spec, the
    builder's when every file is the builder's; else a Refusal (unplaced). A milestone not on the target list is a Refusal."""
    root = Path(root)
    texts = {p.relative_to(root / triage.SPECS).as_posix(): p.read_text() for p in triage.spec_files(root)}
    order, _ = triage.build_order(root)
    rank = {s: i for i, (_, s) in enumerate(order) if s}
    spec = next((s for s, t in sorted(texts.items()) if f.behaviour and re.search(rf"`{re.escape(f.behaviour)}` \[", t)), "")
    if not spec and f.files:
        areas = _area_specs(root)
        scores = {s: _file_score(s, t, f.files, areas) for s, t in texts.items()}
        best = max(scores.values(), default=0)
        spec = min((s for s, n in scores.items() if n == best and n), key=lambda s: (rank.get(s, len(rank)), s), default="")
    def unplaced(why: str) -> Refusal:
        return Refusal(f.title, f"unplaced: {why}")

    if spec:
        milestone, writer = triage.spec_milestone(texts[spec]), False
    elif f.files and all(x.startswith(BUILDER_PATHS) for x in f.files):  # train_areas.BUILDER_PATHS: the builder area, as the train splits it
        milestone, writer = "Builder", True
    else:
        return unplaced("no spec owns its behaviour or files, and its files are in no known area")
    if not milestone or target_milestones.find(milestone, triage.listed(root)) is None:
        return unplaced(f"milestone {milestone or '(none)'!r} is not on the target list")
    return SpecPlacement(spec, milestone, writer)

VERBS = {"file": "file new issue", "comment": "comment on", "reopen": "reopen"}  # the printed verb of each action kind

# --- Step 4.1: one run of intake (#9351). Planning and printing are shared by a dry run and a real one; only `write` differs.
# The milestone, spec and wave for each action come from step 2.1, which is not here yet. ---


def run_intake(findings: list[Finding], known: list[Known], *, newer: Callable[[str, str], bool], write: Callable[[Action], None],
               dry_run: bool, say: Callable[[str], None]) -> list[Action]:
    """Plan the run, print one line per action, and call `write` for each one unless `dry_run`. The lines are the same in both
    modes, so a dry run shows what a real run does. Returns the planned actions."""
    acts = plan(findings, known, newer)
    for a in acts:
        verb = VERBS[a.kind]
        target = f" #{a.number}" if a.number else ""
        say(f"{verb}{target}: {a.finding.title} (seen {a.count})")
        if not dry_run:
            write(a)
    return acts
