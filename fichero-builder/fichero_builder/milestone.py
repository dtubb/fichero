"""`builder milestone <name> --spec FILE`: a milestone's open issues placed under the spec's build-order steps, one
cluster brief per step in build order, dependencies respected (dev-workflows.tool.milestone, Step 2.3). An issue under
no step, or a step whose `Depends on` names a step with open issues, is a QUESTION for a person, never a guess.
The step is read from the issue's `step:N.M` label, its title (`... Step 1.3: ...`, the shape `builder steps` files), a `Step: 1.3`
line in the body, or a build-order heading that names the issue (`#### Step 1.3 — title (#N)`, for a spec written before `builder steps`). The build order is parsed by the spec guard's own parser (one parser, never two). Imports nothing from the engine."""
from __future__ import annotations

import functools
import importlib.util
import json
import re
import subprocess
from pathlib import Path

from fichero_builder import brief_tool, client, codemap

STEP_IN_TITLE = r"\b{slug} Step (\d+\.\d+)\b"   # `<spec slug> Step 1.3: ...`, the shape `builder steps` files
STEP_IN_BODY = re.compile(r"^Step:?\s+(\d+\.\d+)\b", re.M)  # a bare line counts only inside the spec's own milestone
MILESTONE_LINE = re.compile(r"^>\s*Milestone:\s*(\S+)", re.M)
GUARD = client.scripts_dir() / "check_spec_build_order_shape.py"


def spec_slug(spec_path) -> str:
    """The spec's milestone name from its `> Milestone:` line: the word an issue title puts before `Step`."""
    m = MILESTONE_LINE.search(Path(spec_path).read_text())
    if not m:
        raise ValueError(f"{spec_path} has no `> Milestone:` line")
    return m.group(1)


def guard_for(root=None) -> Path:
    """The build-order guard in root's [harness].scripts_dir when that folder has one (builder.client.scripts-from-the-root), else GUARD."""
    own = client.script(root, GUARD.name, GUARD)
    return own if own.is_file() else GUARD


def build_order(spec_path, guard=None, root=None) -> list[dict]:
    """The spec's steps in build order: [{number, title, depends_on, behaviours}], via the guard's parser (root's own, see guard_for)."""
    import sys

    guard = guard or guard_for(root)
    spec = importlib.util.spec_from_file_location("build_order_guard", guard)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(Path(guard).parent))  # the guard imports helpers beside it
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(str(Path(guard).parent))
    parsed = mod._parse_build_order(Path(spec_path).read_text())
    if not parsed:
        raise ValueError(f"{spec_path} has no Build order section")
    return [s for stage in parsed["stages"] for s in stage["steps"]]


def step_of(issue: dict, slug: str) -> str | None:
    """The step an issue names for THIS spec: `<slug> Step 1.3` in the title, else a `Step: 1.3` body line (the issue
    is in the spec's milestone already). Another spec's `other Step 1.3` is not this spec's step (first real run 2026-11-01)."""
    for lb in issue.get("labels") or []:  # the labels are the key (`builder steps` applies `step:N.M`); the shapes below are the fallback
        name = lb.get("name", "") if isinstance(lb, dict) else str(lb)
        if name.startswith("step:"):
            return name[5:]
    m = re.search(STEP_IN_TITLE.format(slug=re.escape(slug)), issue.get("title") or "") or STEP_IN_BODY.search(issue.get("body") or "")
    return m.group(1) if m else None


def list_issues(milestone: str, *, gh: str = "gh", cwd=None) -> list[dict]:
    """The milestone's open issues; `cwd` is the repo gh resolves the remote in (#6497: under launchd the cwd is the state dir)."""
    r = subprocess.run([gh, "issue", "list", "--milestone", milestone, "--state", "open", "--limit", "200",
                        "--json", "number,title,body,labels"], capture_output=True, text=True, timeout=60, cwd=cwd)
    if r.returncode:
        raise RuntimeError(f"gh could not list milestone {milestone!r}: {r.stderr.strip()}")
    return json.loads(r.stdout)


MAX_ISSUES = 5  # ponytail: a step names at most this many issues (the owner's bundles run 3-5); a constant until a run shows another figure


MAX_BODY_BYTES = 30000  # ponytail: issue text that long needs about a diff of [check].max_lines; a constant until a run shows the ratio


def split_parts(clusters: list[dict], parts) -> list[dict]:
    """Each cluster cut into `parts(cluster)` parts `<step>.p1`, `.p2`, ... of near-equal size, in issue order; part k waits for part k-1,
    the first part for what the step waited for, and a cluster that waited for the step waits for its last part. One part leaves it whole."""
    out, last = [], {}
    for c in clusters:
        n = len(c["issues"])
        k = min(n, parts(c))
        if k <= 1:
            out.append({**c, "waits": [last.get(w, w) for w in c["waits"]]})
            continue
        size = -(-n // k)
        for j in range(k):
            step = f"{c['step']}.p{j + 1}"
            out.append({**c, "step": step, "title": f"{c['title']} (part {j + 1} of {k})", "issues": c["issues"][j * size:(j + 1) * size], "of": c.get("of", c["step"]),
                        "waits": [last.get(w, w) for w in c["waits"]] if j == 0 else [f"{c['step']}.p{j}"]})
        last[c["step"]] = f"{c['step']}.p{k}"
    return out


def split_big(clusters: list[dict]) -> list[dict]:
    """local.speed.big-steps-are-split-before-they-are-sent: a cluster of more than MAX_ISSUES issues, or of two or more whose text passes
    MAX_BODY_BYTES, becomes near-equal parts (split_parts)."""
    def parts(c):
        n, body = len(c["issues"]), sum(len(i.get("body") or "") for i in c["issues"])
        return 1 if n <= MAX_ISSUES and (n < 2 or body <= MAX_BODY_BYTES) else max(-(-n // MAX_ISSUES), -(-body // MAX_BODY_BYTES))
    return split_parts(clusters, parts)


def plan(issues: list[dict], steps: list[dict], slug: str) -> dict:
    """{'clusters': [{'step', 'title', 'issues', 'waits'}] in build order (waits = the steps with open issues it depends on),
    'questions': [str]} (an issue under no step, a step the spec lacks, and ONE line for all the waits)."""
    by_step: dict[str, list[dict]] = {}
    questions = []
    known = {s["number"] for s in steps}
    named = {}  # a step heading that names issues `(#N, #M)` places them too (specs written before `builder steps`)
    for s in steps:
        for n in re.findall(r"#(\d+)", s.get("title") or "") + ([s["issue"]] if s.get("issue") else []):
            named.setdefault(int(n), s["number"])
    for i in sorted(issues, key=lambda x: x["number"]):
        st = step_of(i, slug) or named.get(i["number"])
        if st is None:
            questions.append(f"#{i['number']} names no build-order step: which step is it, or does it leave the milestone?")
        elif st not in known:
            questions.append(f"#{i['number']} names Step {st}, which the spec's build order does not have")
        else:
            by_step.setdefault(st, []).append(i)
    clusters, waiting = [], []
    for s in steps:
        mine = by_step.get(s["number"])
        if not mine:
            continue
        waits = [d for d in s["depends_on"] if by_step.get(d)]
        clusters.append({"step": s["number"], "title": s["title"], "issues": mine, "waits": waits})
        if waits:
            waiting.append(f"{s['number']} (after {', '.join(waits)})")
    if waiting:  # one line, not one per step: the queue runs them in order, a person only reads it
        questions.append(f"Steps that wait on earlier steps with open issues: {'; '.join(waiting)}: queued after those land, or a person says otherwise")
    return {"clusters": clusters, "questions": questions}


_PATH = re.compile(r"(?<![\w/.-])((?:[\w.-]+/)+[\w.+-]*)")
OUTLINE = re.compile(r"^\s*(?:(?:public|private|internal|final|static|async|override) )*(?:def|class|func|struct|enum|protocol|actor)\s+(\w+)", re.M)


NEVER = re.compile(r"^(agent-work/|LICENSE|COPYING)")  # drafts, experiments and legal text are never a step's starting point


def _outline(repo: str, f: str) -> list[str]:
    text = (Path(repo) / f).read_text(errors="replace")
    return [f"{m.group(1)} ({text.count(chr(10), 0, m.start(1)) + 1})" for m in OUTLINE.finditer(text)][:12]


def outlined(repo: str, files: list[str], binary: str = "") -> dict[str, list[str]]:
    """{file: symbols} for existing files: the code map's outline when it answers, else the regex outline."""
    return (codemap.outlines(binary, repo, files) if binary and files else None) or {f: _outline(repo, f) for f in files}


def _importers(repo: str, files: list[str], limit: int = 5) -> list[str]:
    """Python files that import one of `files` by module name (git grep; Swift has no file imports)."""
    out: list[str] = []
    for f in files:
        stem = Path(f).stem
        if not f.endswith(".py") or stem == "__init__":
            continue
        r = subprocess.run(["git", "-C", repo, "grep", "-w", "-e", stem, "--", "*.py"], capture_output=True, text=True)
        imp = re.compile(rf"^\s*(from|import)\s.*\b{re.escape(stem)}\b")  # git grep's -E has no \b on every platform
        hits = [x.split(":", 1)[0] for x in r.stdout.splitlines() if imp.match(x.split(":", 1)[-1])]
        out += [x for x in dict.fromkeys(hits) if x not in files and not NEVER.match(x)][:limit]
    return list(dict.fromkeys(out))


def _step_text(text: str, step: str) -> str:
    """The step's own section of the build order and the behaviour bullets it lists (with their continuation lines)."""
    m = re.search(rf"^(#+) Step {re.escape(step)}\b.*?$(.*?)(?=^#|\Z)", text, re.M | re.S)
    section = m.group(0) if m else ""
    ids = set(re.findall(r"`([a-z][a-z0-9-]*\.[a-z0-9.-]+)`", section))
    bullets = [b for b in re.findall(r"^- `[^`]+`.*(?:\n  .*)*", text, re.M) if re.match(r"- `([^`]+)`", b).group(1) in ids]
    return "\n".join([section, *bullets])


def _spec_rel(spec_path, repo: str) -> str:
    """The spec's path relative to the repo (its file name when it lies outside)."""
    spec = Path(spec_path)
    try:
        return spec.resolve().relative_to(Path(repo).resolve()).as_posix()
    except ValueError:
        return spec.name


def where_map(spec_path, step: str, repo: str, binary: str, issues=()) -> list[str]:
    """A step's map, so its worker reads less (the spec is named under Context, not here): the directories its design section names, and only the files that
    the step's section, its behaviour lines and its issues' Where/Test lines name, plus the Python files importing them, each
    with its outline (the code map when the repo is indexed, else by regex). Never agent-work/ or LICENSE (real use 2026-11-02:
    a search by the step's words listed both)."""
    text = Path(spec_path).read_text()
    rel = _spec_rel(spec_path, repo)
    m = re.search(r"^## (?:The )?[Dd]esign\b.*?$(.*?)(?=^## |\Z)", text, re.M | re.S)
    dirs = []
    for p in _PATH.findall(m.group(1) if m else ""):
        d = p if p.endswith("/") else p.rsplit("/", 1)[0] + "/"
        if (Path(repo) / d).is_dir() and d not in dirs and not NEVER.match(d):
            dirs.append(d)
    lines = [_step_text(text, step)] + [ln for i in issues for ln in (i.get("body") or "").splitlines() if re.search(r"\b(where|tests?)\b", ln, re.I)]
    paths = [f for f in dict.fromkeys(_PATH.findall("\n".join(lines))) if f != rel and not NEVER.match(f)]
    named = [f for f in paths if (Path(repo) / f).is_file()]
    to_write = [(f.rsplit("/", 1)[0] + "/", f) for f in paths if "." in f.rsplit("/", 1)[-1] and not (Path(repo) / f).exists()
                and (Path(repo) / f).parent.is_dir()]  # a file the step writes: its directory exists already
    files = named + _importers(repo, named)
    found = outlined(repo, files, binary)
    return [*(f"{d} (the directory the spec's design names)" for d in dirs),
            *(f"{d} (where {f} goes; it does not exist yet)" for d, f in to_write),
            *(f"{f}: {', '.join(syms) or '(no symbols)'}" for f, syms in found.items())]


PROJECT = "https://github.com/users/dtubb/projects/16"  # the one plan, the GitHub Project "Fichero 1.0" (owner 2026-12-23, #8514)
ARCHITECTURE = "docs/contributor_manual/architecture/"
LANDED_MAX = 10


def queued_steps(lane: str) -> list[tuple[str, str]]:
    """(step, state) of the lane's steps in queue.json still queued or in a train: the siblings a new brief must not collide with."""
    from fichero_builder import queue
    return [(s["step"], s["state"]) for x in queue.load() if x["id"] == lane for s in x["steps"] if s.get("state") in ("queued", "train")]


def landed_commits(repo: str, numbers: list[int], limit: int = LANDED_MAX) -> list[str]:
    """`<sha> <subject>` of at most `limit` commits on the repo's HEAD that name one of the issue numbers (`#N`), newest first."""
    if not numbers:
        return []
    r = subprocess.run(["git", "-C", repo, "log", f"-{limit}", "--format=%h %s", "-E", "--grep", "#(" + "|".join(str(n) for n in numbers) + r")([^0-9]|$)"],
                       capture_output=True, text=True)
    return r.stdout.splitlines()


def _place(spec_path, repo: str) -> str:
    """The step's place in the one plan: its milestone's place in build order (milestones.txt, the snapshot of GitHub's order),
    and that the order inside the milestone is the Project's issue order. '' when the milestone is not listed."""
    from fichero_builder import target_milestones, triage
    try:
        name = triage.spec_milestone(Path(spec_path).read_text())
        at = target_milestones.position(name, repo) if name else None
    except OSError:
        return ""
    if not at:
        return ""
    return (f"{target_milestones.PATH}: your milestone {name} is {at[0]} of {at[1]} in build order; inside it the order of work is "
            f"the issue order in the GitHub Project ({PROJECT})")


def _step_stamp(spec_path, step: str, repo: str) -> str:
    """plan.read.brief-stamps-the-link (#8622): `Step N.M — title: it owes <ids>; after step X`, from the spec's Build order (build_order,
    the one parser); '' when the spec has no such step."""
    try:
        s = next((s for s in build_order(spec_path, root=repo) if s["number"] == step.split(".p")[0]), None)
    except (OSError, ValueError):
        return ""
    if s is None:
        return ""
    ids = ", ".join(s["behaviours"]) or "no behaviour id"
    return f"Step {s['number']} — {s['title']}: it owes {ids}" + (f"; after step {', '.join(s['depends_on'])}" if s["depends_on"] else "")


def context_lines(spec_path, step: str, repo: str, planned: dict, numbers: list[int], queued=()) -> list[str]:
    """What a worker reads itself, as paths with one line each, never pasted text (local.builder.milestone-brief-names-context-by-path):
    the milestone spec and the step's Build order entry, the milestone's place in the one plan, the architecture rules, the commits already landed
    for the milestone's issues (at most LANDED_MAX) and the sibling steps queued, in a train or planned in this batch."""
    rel = _spec_rel(spec_path, repo)
    out = [f"{rel}: the milestone spec; its Build order, Step {step}, is yours, read it whole"]
    if stamp := _step_stamp(spec_path, step, repo):
        out.append(stamp)
    place = _place(spec_path, repo)
    if place:
        out.append(place)
    if (Path(repo) / ARCHITECTURE).is_dir():
        out.append(f"{ARCHITECTURE}: the architecture rules; read the ones for the code you change")
    landed = landed_commits(repo, numbers)
    out += [f"landed already for this milestone: {c}" for c in landed]
    mine = {step, step.split(".p")[0]}
    sib = {c["step"]: "planned beside you: " + c["title"] for c in planned["clusters"] if c.get("of", c["step"]) not in mine and c["step"] not in mine}
    for s_, st in queued:
        if s_ not in mine and s_.split(".p")[0] not in mine:
            sib.setdefault(s_, f"{st} in the queue")
    out += [f"sibling step {s_} ({t}); do not touch its files" for s_, t in sib.items()]
    return out


def write_briefs(planned: dict, *, out, repo_dir, base: str, rules: str, fetch, cluster, spec_path=None, binary: str = "", lane: str = "", queued=()) -> list[Path]:
    """One brief file per cluster, through the brief tool (`fetch` reads an issue with its comments, `cluster` builds the text);
    each carries the step's map when the spec is given. A brief over the line cap halves its cluster into chained parts (split_parts),
    each tried again down to one issue; `planned["clusters"]` ends as the clusters written."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    issue_text = functools.cache(fetch)  # each issue is read once, however often its cluster is split
    written, todo, done = [], list(planned["clusters"]), []
    while todo:
        c = todo.pop(0)
        issues = [issue_text(i["number"]) for i in c["issues"]]
        where = where_map(spec_path, c.get("of", c["step"]), str(repo_dir), binary, issues) if spec_path else []
        ctx = context_lines(spec_path, c.get("of", c["step"]), str(repo_dir), planned, [i["number"] for i in c["issues"]], queued) if spec_path else []
        try:
            text = cluster(issues, repo=str(repo_dir), branch=f"lane-{lane}" if lane else f"step-{c['step']}", base="the lane's head" if lane else base, rules=rules, where=where, context=ctx, refs=out)
        except brief_tool.Refused as e:
            if not e.over_cap or len(c["issues"]) < 2:
                raise
            todo = split_parts([c, *todo], lambda x: 2 if x is c else 1)
            continue
        if lane:  # a managed worker's brief: owner paths rewritten (an issue's text never inlines a file: SECURITY), its own done line cut (alert 544)
            text = brief_tool.for_worker(text, lane, allow=())[0]
        p = out / f"brief-step-{c['step']}.txt"
        p.write_text(text)
        written.append(p)
        done.append(c)
    planned["clusters"][:] = done
    return written
