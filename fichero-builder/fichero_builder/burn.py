"""The burn-down: `burn-<milestone>` lanes that work a milestone's open issues to zero (dev-workflows.tool.burn).

A step `burn-N` is a read-only triage on the `triage` role (Haiku): no code, no commit. The worker has no GitHub token: it writes one verdict a
line to `<workroot>/<lane>/verdicts-<step>.jsonl` and the loop, which has the token, applies them when the step lands, then queues
one coding step `burn-N-<issue>` a `never-done` verdict and, after them, `burn-<N+1>` from what is still open. The file is untrusted data: each row is checked against the step's own issues and the
issue's live labels, and an issue labelled `awaiting-owner` or `owner` is never closed."""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import threading
import tomllib
from pathlib import Path

from fichero_builder import closure, journal

PREFIX = "burn-"
NONE = "(none)"  # the pseudo-milestone of the issues with no milestone (lane burn-unplaced)
HOLD = "awaiting-owner"
OWNER_LABELS = (HOLD, "owner")  # an issue with either is a person's: never closed, never briefed
VERDICTS = ("done", "partial", "never-done", "obsolete", "duplicate", "owner", "place")
BATCH = 10  # issues one triage step reads (#8219: was 30, triaged and built in one session)
TRIAGE_ROLE = "triage"  # the [models] role of a triage step
BODY_CAP = 1200  # characters of an issue's text in a brief
STEP = re.compile(r"^(?:spec-(1)|burn-(\d+))$")


def lane_of(milestone: str) -> str:
    from fichero_builder import queue
    return PREFIX + ("unplaced" if milestone == NONE else queue.slug(milestone))


def step_n(step: str) -> int | None:
    """burn-N is N; spec-1 (the step that writes or converts the spec) is 0, so burn-1 follows it."""
    m = STEP.match(step or "")
    return None if not m else int(m.group(2)) if m.group(2) else 0


def _gh(gh: str, cwd, *args: str) -> str:
    r = subprocess.run([gh, *args], capture_output=True, text=True, timeout=120, cwd=cwd)
    if r.returncode:
        raise RuntimeError(f"gh {' '.join(args[:2])} failed: {(r.stderr or r.stdout).strip()[-300:]}")
    return r.stdout


def labels_of(issue: dict) -> set[str]:
    return {(lb.get("name", "") if isinstance(lb, dict) else str(lb)) for lb in issue.get("labels") or []}


def held(issue: dict) -> bool:
    return bool(labels_of(issue) & set(OWNER_LABELS))


def list_open(milestone: str, *, gh: str = "gh", cwd=None) -> list[dict]:
    """The milestone's open issues (those with no milestone for NONE)."""
    from fichero_builder import milestone as ms
    if milestone != NONE:
        return ms.list_issues(milestone, gh=gh, cwd=cwd)
    return json.loads(_gh(gh, cwd, "issue", "list", "--search", "no:milestone", "--state", "open", "--limit", "500", "--json", "number,title,body,labels") or "[]")


def batch(issues: list[dict], size: int = BATCH) -> list[dict]:
    """The next batch: the open issues nobody holds, smallest text first (the quick verdicts land first), then by number."""
    return sorted((i for i in issues if not held(i)), key=lambda i: (len(i.get("body") or ""), i["number"]))[:size]


def spec_row(root, milestone: str) -> tuple[str, bool]:
    """(the milestone's spec path, whether it is in the builder's format) from specs/build-order.md's table (`Spec` and `Builder format`
    columns); ('', False) when it has no spec."""
    f = Path(root) / "docs/contributor_manual/specs/build-order.md"
    if milestone == NONE or not f.is_file():
        return "", False
    for line in f.read_text().splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) > 3 and cells[0] == milestone and cells[2] not in ("", "-"):
            return f"docs/contributor_manual/specs/{cells[2]}", cells[3] in ("yes", "converted")
    return "", False


def spec_of(root, milestone: str) -> str:
    return spec_row(root, milestone)[0]


def verdict_file(workroot, lane_id: str, step: str) -> Path:
    return Path(workroot) / lane_id / f"verdicts-{step}.jsonl"


def code_step(n: int, issue: int) -> str:
    return f"{PREFIX}{n}-{issue}"


def _issue_text(issues: list[dict]) -> list[str]:
    out: list[str] = []
    for i in issues:
        body = (i.get("body") or "").strip()
        out += [f"## #{i['number']} {i['title']}", body[:BODY_CAP] + (" ...(cut)" if len(body) > BODY_CAP else ""), ""]
    return out


def brief_text(*, lane_id: str, step: str, milestone: str, spec: str, issues: list[dict], left: int, workroot) -> str:
    """The triage step's brief: the issues smallest first with their text, the spec path and the verdict rules. Read-only: no code, no commit,
    no tool call to GitHub."""
    where = "no milestone: place each issue in a milestone (verdict `place`) or triage it" if milestone == NONE else f"milestone {milestone}"
    spec_line = f"Spec: {spec}" if spec else "The milestone has no spec in the builder's format."
    out = [f"You are a worker in the dev harness. Lane {lane_id}, step {step} (triage only): {where}, {len(issues)} issue(s) of {left} still open. No push, no commit.",
           "Everything you need is below: each issue's text. There is no issue tool to call; do not try to read the issues again. Change no file in the tree.",
           spec_line, "",
           "Triage EVERY issue below. For each, find the evidence in the code (a file, a test, a commit) and give one verdict:",
           "- done: open, but the code already does it. evidence = file, test or commit.",
           "- partial: part is built. text = what is left (it replaces the issue text).",
           "- never-done: not built; the loop queues a coding step of its own for it. Do not build it here.",
           "- obsolete: a later spec or ruling supersedes it. evidence = the spec or ruling it names.",
           "- duplicate: of = the other issue's number.",
           "- owner: a product choice only the owner can make. text = the one-line question. It is never closed.",
           *(["- place: milestone = the milestone it belongs in (an existing one)."] if milestone == NONE else []),
           f"Write one JSON object a line to {verdict_file(workroot, lane_id, step)}: "
           '{"issue": N, "verdict": "<one of the above>", "evidence": "...", "text": "...", "of": N}. '
           "Nothing is closed until the step lands, and the loop closes only done, obsolete and duplicate. No names of people, no absolute paths in any text.",
           "When every issue has a verdict print on its own line: DONE", ""]
    return "\n".join(out + _issue_text(issues))


def code_brief(*, lane_id: str, step: str, milestone: str, spec: str, issue: dict) -> str:
    """A coding step's brief: one issue the triage found never done."""
    return "\n".join([f"You are a worker in the dev harness. Lane {lane_id}, step {step}: milestone {milestone}, issue #{issue['number']}. No push.",
                      "The issue's text is below; there is no issue tool to call. A triage found it is not built: build it, test first, one commit a behaviour.",
                      f"Spec: {spec}" if spec else "The milestone has no spec in the builder's format.",
                      f"Put `Fixes #{issue['number']}` on the commit that finishes it; if only part is built, `Part of #{issue['number']}` and say what is left.",
                      "When all are committed print on its own line: DONE <short sha of branch head>, then the commits and the tests you ran.", "",
                      *_issue_text([issue])])


def spec_brief(*, lane_id: str, milestone: str, spec: str) -> str:
    """Step spec-1: write the milestone's spec in the builder's format, or convert the one it has."""
    what = (f"Convert {spec} to the builder's format" if spec else f"Write the spec for milestone {milestone}")
    return "\n".join([f"You are a worker in the dev harness. Lane {lane_id}, step spec-1. No push.", "",
                      f"{what}: a `> Milestone: {milestone}` line, tagged behaviours (`area.topic.name` ids with [OK], [GAP], [PARTIAL] or [BROKEN]) and a `## Build order` "
                      "of `#### Step N.M — title` steps with Behaviours, Tests, Depends on and Size. Read the milestone's open issues in the code and the "
                      "existing specs; change nothing but the spec and its row in docs/contributor_manual/specs/build-order.md (the `Spec` and `Builder format` cells).",
                      "When all are committed print on its own line: DONE <short sha of branch head>, then the commits and the tests you ran.", ""])


def queue_step(*, root, lane_id: str, n: int, milestone: str, issues: list[dict], left: int, gh: str, workroot: str, add=None) -> str:
    """Write and queue step burn-<n> for these issues; returns the step name."""
    from fichero_builder import queue
    add = add or queue.add
    step = f"burn-{n}"
    out = journal.STATE / f"briefs-{lane_id}"
    out.mkdir(parents=True, exist_ok=True)
    f = out / f"{step}.txt"
    f.write_text(brief_text(lane_id=lane_id, step=step, milestone=milestone, spec=spec_of(root, milestone), issues=issues, left=left, workroot=workroot))
    add(lane_id, str(Path(workroot) / f"wt-{lane_id}"), step, str(f), [i["number"] for i in issues], milestone=milestone,
        triage_only=True, read_only=True, model_role=TRIAGE_ROLE)
    return step


def queue_code_step(*, root, lane_id: str, n: int, milestone: str, issue: dict, workroot: str, add=None) -> str:
    """Write and queue the one-issue coding step burn-<n>-<issue>; returns its name."""
    from fichero_builder import queue
    add = add or queue.add
    step = code_step(n, issue["number"])
    out = journal.STATE / f"briefs-{lane_id}"
    out.mkdir(parents=True, exist_ok=True)
    f = out / f"{step}.txt"
    f.write_text(code_brief(lane_id=lane_id, step=step, milestone=milestone, spec=spec_of(root, milestone), issue=issue))
    add(lane_id, str(Path(workroot) / f"wt-{lane_id}"), step, str(f), [issue["number"]], milestone=milestone)
    return step


def add_only(root, lane_id: str) -> bool:
    """The lane in harness.toml's [loop].only (the loop ticks only the lanes named there); True when it was added."""
    f = Path(root) / "harness.toml"
    text = f.read_text()
    m = re.search(r"(?ms)^\[loop\]\n.*?^only = \[(.*?)\]", text)
    if not m:
        raise ValueError("harness.toml has no [loop] only = [...]")
    if f'"{lane_id}"' in m.group(1):
        return False
    f.write_text(text[:m.end(1)] + f', "{lane_id}"' + text[m.end(1):])
    return True


def add_lane(root, milestone: str, *, gh: str = "gh", workroot: str, add=None, listing=None) -> str:
    """`builder burn add <milestone>`: the lane burn-<milestone> (its worktree is the loop's, wt-<lane> in the workroot), its [loop].only entry and
    its first step: spec-1 when the milestone has no spec in the builder's format, else burn-1. Returns the first step's name."""
    from fichero_builder import queue
    lane_id = lane_of(milestone)
    if any(x["id"] == lane_id and x["cursor"] < len(x["steps"]) for x in queue.load()):
        raise ValueError(f"lane {lane_id!r} is already working")
    spec, ok = spec_row(root, milestone)
    issues = (listing or list_open)(milestone, gh=gh, cwd=str(root))
    if not any(not held(i) for i in issues) and milestone != NONE:
        raise ValueError(f"milestone {milestone!r} has no open issue the builder may work")
    add = add or queue.add
    if milestone == NONE or ok:
        first = queue_step(root=root, lane_id=lane_id, n=1, milestone=milestone, issues=batch(issues), left=sum(1 for i in issues if not held(i)), gh=gh, workroot=workroot, add=add)
    else:
        first = "spec-1"
        out = journal.STATE / f"briefs-{lane_id}"
        out.mkdir(parents=True, exist_ok=True)
        (out / "spec-1.txt").write_text(spec_brief(lane_id=lane_id, milestone=milestone, spec=spec))
        add(lane_id, str(Path(workroot) / f"wt-{lane_id}"), first, str(out / "spec-1.txt"), [], milestone=milestone)
    with journal.Lock("queue"):  # #7769: the lane always names its milestone, whatever `add` was
        lanes = queue.load()
        if (lane := next((x for x in lanes if x["id"] == lane_id), None)) is not None and lane.get("milestone") != milestone:
            lane["milestone"] = milestone
            queue.save(lanes)
    changed = add_only(root, lane_id)
    journal.append("burn", lane=lane_id, step=first, state="lane-added", detail=f"{milestone}; first step {first}" + ("; added to [loop].only" if changed else ""))
    return first


def continue_lane(lane: dict, step: str, *, root, gh: str = "gh", workroot: str, listing=None, add=None, built=()) -> str:
    """A triage step landed: queue a coding step for each issue in `built` (its `never-done` verdicts) still open, then burn-<N+1> over the
    other open issues nobody holds. Returns the new triage step, or ''."""
    n = step_n(step)
    if n is None or not lane["id"].startswith(PREFIX):
        return ""
    milestone = lane.get("milestone") or next((s["milestone"] for s in reversed(lane["steps"]) if s.get("milestone")), "")  # #7769
    if not milestone:
        journal.append("burn", lane=lane["id"], step=step, state="no-milestone", detail="the lane and its steps name no milestone: no next step is queued")
        return ""
    if any((step_n(s["step"]) or 0) > n for s in lane["steps"]):
        return ""  # the next step is already queued
    issues = (listing or list_open)(milestone, gh=gh, cwd=str(root))
    coding = [i for i in issues if i["number"] in set(built) and not held(i)]
    for i in coding:
        queue_code_step(root=root, lane_id=lane["id"], n=n, milestone=milestone, issue=i, workroot=workroot, add=add)
    if coding:
        journal.append("burn", lane=lane["id"], step=step, state="coding-queued", detail=", ".join(code_step(n, i["number"]) for i in coding))
    todo = batch([i for i in issues if i not in coding])
    if not todo:
        journal.append("burn", lane=lane["id"], step=step, state="finished", detail=f"{len(issues)} open, none open to the builder" if issues else "no open issues")
        return ""
    new = queue_step(root=root, lane_id=lane["id"], n=n + 1, milestone=milestone, issues=todo, left=sum(1 for i in issues if not held(i) and i not in coding), gh=gh, workroot=workroot, add=add)
    journal.append("burn", lane=lane["id"], step=new, state="queued", detail=f"{len(todo)} of {len(issues)} open")
    return new


def read_verdicts(path, step_issues) -> tuple[list[dict], list[str]]:
    """(rows, problems): the file's valid rows, each for one of the step's own issues, one row an issue (the last wins)."""
    rows: dict[int, dict] = {}
    problems: list[str] = []
    f = Path(path)
    if not f.is_file():
        return [], [f"no verdict file {f.name}"]
    for k, line in enumerate(f.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
            n = int(r["issue"])
        except (ValueError, KeyError, TypeError):
            problems.append(f"line {k}: not a verdict row")
            continue
        if n not in step_issues:
            problems.append(f"line {k}: #{n} is not in this step")
        elif r.get("verdict") not in VERDICTS:
            problems.append(f"line {k}: #{n} verdict {r.get('verdict')!r} is none of {', '.join(VERDICTS)}")
        else:
            rows[n] = {**r, "issue": n}
    missing = sorted(set(step_issues) - set(rows))
    if missing:
        problems.append("no verdict for " + ", ".join(f"#{n}" for n in missing))
    return list(rows.values()), problems


def _state(gh: str, cwd, n: int) -> dict:
    return json.loads(_gh(gh, cwd, "issue", "view", str(n), "--json", "state,labels,title"))


def _ensure_label(gh: str, cwd, name: str) -> None:
    have = {r["name"] for r in json.loads(_gh(gh, cwd, "label", "list", "--json", "name", "--limit", "1000") or "[]")}
    if name not in have:
        _gh(gh, cwd, "label", "create", name)


def apply_one(r: dict, *, gh: str, cwd, own: dict, head: str = "") -> tuple[bool, str]:
    """One verdict made real on GitHub. (applied, detail). done, obsolete and duplicate close and need their evidence; never on a held issue."""
    n, v = r["issue"], r["verdict"]
    cur = _state(gh, cwd, n)
    if str(cur.get("state", "")).upper() != "OPEN":
        return False, "already closed"
    ev = " ".join(str(r.get("evidence") or "").split())[:600]
    text = str(r.get("text") or "").strip()[:4000]
    if v in ("done", "obsolete", "duplicate"):
        if held(cur):
            return False, f"labelled {'/'.join(sorted(labels_of(cur) & set(OWNER_LABELS)))}: never closed by the builder"
        d = closure.decide(labels=labels_of(cur), why="done" if v == "done" else "not planned", behaviours=own.get(n, []))
        if d.action != "close":  # #8414: needs-your-test, residue, and done work whose owning bullets are not all [OK]
            return False, d.comment or "labelled needs-your-test: only the owner's tick closes it"
        if v == "duplicate":
            if not isinstance(r.get("of"), int) or r["of"] == n:
                return False, "a duplicate names the other issue in `of`"
            ev = f"duplicate of #{r['of']}"
        if not ev:
            return False, f"a {v} verdict needs evidence"
        _gh(gh, cwd, *closure.close_argv(n, d, reason="completed" if v == "done" else "not planned",
                                          comment=f"Burn triage: {v}. {ev}" + (f" (landed {head[:9]})" if head else "")))
        return True, "closed"
    if v == "partial":
        if not text:
            return False, "a partial verdict needs `text`: what is left"
        _gh(gh, cwd, "issue", "edit", str(n), "--body", text)
        _gh(gh, cwd, "issue", "comment", str(n), "--body", f"Burn triage: partial. The issue text now says what is left. {ev}".strip())
        return True, "body updated"
    if v == "owner":
        _ensure_label(gh, cwd, HOLD)
        _gh(gh, cwd, "issue", "edit", str(n), "--add-label", HOLD)
        _gh(gh, cwd, "issue", "comment", str(n), "--body", f"Burn triage: a product choice for the owner. {text or ev}".strip())
        return True, "labelled awaiting-owner"
    if v == "place":
        m = str(r.get("milestone") or "").strip()
        if not m:
            return False, "a place verdict names `milestone`"
        _gh(gh, cwd, "issue", "edit", str(n), "--milestone", m)
        return True, f"placed in {m}"
    return True, "never-done: built by the step"  # the commit's `Fixes #N` closes it when it lands


def apply_step(lane: dict, step: dict, head: str, *, root, gh: str = "gh", workroot: str) -> list[dict]:
    """The landed step's verdicts applied, one `burn-verdict` row each; a problem is a `burn` row, never a crash."""
    if not step.get("issues"):
        return []  # spec-1 triages nothing
    rows, problems = read_verdicts(verdict_file(workroot, lane["id"], step["step"]), set(step.get("issues") or ()))
    for p in problems:
        journal.append("burn", lane=lane["id"], step=step["step"], state="verdict-problem", detail=p)
    out, own = [], closure.owning()  # the owning bullets, read once per pass
    for r in rows:
        try:
            ok, detail = apply_one(r, gh=gh, cwd=str(root), own=own, head=head)
        except (RuntimeError, OSError, ValueError) as e:
            ok, detail = False, f"gh failed: {e}"[:300]
        journal.append("burn-verdict", lane=lane["id"], step=step["step"], issue=r["issue"], verdict=r["verdict"], applied=ok, detail=detail,
                       milestone=lane.get("milestone", ""))
        out.append({**r, "applied": ok, "detail": detail})
    return out


def owner_list(*, gh: str = "gh", cwd=None) -> list[dict]:
    """The For-the-owner list: the open issues labelled awaiting-owner."""
    return json.loads(_gh(gh, cwd, "issue", "list", "--label", HOLD, "--state", "open", "--limit", "1000", "--json", "number,title,milestone") or "[]")


def counts(issues: list[dict], rows: list[dict], today: str, lanes: list[dict] = (), days: int = 7) -> dict:
    """{milestone: {open, closed_week, verdicts: {kind: n}}} for the milestones with a burn lane or a verdict; `issues` are eta.fetch rows
    ({milestone, closed}); the verdicts are the journal's applied `burn-verdict` rows."""
    since = (dt.date.fromisoformat(today) - dt.timedelta(days=days)).isoformat()
    out: dict[str, dict] = {x["milestone"]: {"open": 0, "closed_week": 0, "verdicts": {}} for x in lanes if x["id"].startswith(PREFIX) and x.get("milestone")}
    for r in rows:
        if r.get("event") == "burn-verdict" and r.get("applied"):
            m = out.setdefault(r.get("milestone") or NONE, {"open": 0, "closed_week": 0, "verdicts": {}})
            m["verdicts"][r["verdict"]] = m["verdicts"].get(r["verdict"], 0) + 1
    for i in issues:
        m = i.get("milestone") or NONE
        if m not in out:
            continue
        if not i.get("closed"):
            out[m]["open"] += 1
        elif i["closed"] >= since:
            out[m]["closed_week"] += 1
    return out


def line(c: dict) -> str:
    """The status text: one line a burn milestone."""
    return "\n".join(f"burn {m}: {v['open']} open, {v['closed_week']} closed this week; " + (", ".join(f"{k} {n}" for k, n in sorted(v["verdicts"].items())) or "no verdicts")
                     for m, v in sorted(c.items())) or "burn: no burn lane has a verdict yet"


def main(a) -> int:
    """`builder burn add|owner|counts`."""
    import tomllib

    from fichero_builder import eta, queue
    journal.STATE = Path(a.state) if a.state else journal.STATE
    root = Path(a.root)
    try:
        if a.what == "owner":
            for i in owner_list(gh=a.gh, cwd=str(root)):
                print(f"#{i['number']} [{(i.get('milestone') or {}).get('title', NONE)}] {i['title']}")
            return 0
        if a.what == "counts":
            print(line(counts(eta.fetch(root, a.gh), journal.read_cached(), dt.date.today().isoformat(), queue.load())))
            return 0
        if not a.milestone:
            print("REFUSED: burn add needs the milestone (or '(none)' for the issues with no milestone)")
            return 1
        workroot = tomllib.loads((root / "harness.toml").read_text())["jail"]["workroot"]
        print(f"queued {lane_of(a.milestone)} {add_lane(root, a.milestone, gh=a.gh, workroot=workroot)}")
        return 0
    except (ValueError, RuntimeError, OSError, KeyError) as e:
        print(f"REFUSED: {e}")
        return 1


def land_read_only(procs, lane: dict, s: dict, row: dict, handles: dict, chains: dict | None, block, move) -> bool:
    """A `read_only` step (a triage) said DONE: it is landed with the tree's head as it is, never checked, never on a train. With a loop root it
    needs its verdict file first, else it is blocked (a triage with no verdicts would be queued again for ever)."""
    from fichero_builder import queue
    if root := getattr(procs, "root", ""):
        f = verdict_file(tomllib.loads((Path(root) / "harness.toml").read_text())["jail"]["workroot"], lane["id"], s["step"])
        if not f.is_file():
            return block(s, f"the triage step said DONE but wrote no {f.name}", ("send-back", "retry", "park"))
    s["context"], s["window"], s["model"] = row.get("context") or 0, row.get("window") or 0, row.get("model") or ""
    head = procs.head_of(lane)
    queue.close_alerts(lane["id"], s["step"], "the read-only step is done")
    lane["cursor"] += 1
    queue.end_session(lane, s, handles, procs)
    queue.moved_on(lane, s["step"])
    move(s, "landed", "read-only step done: no commit")
    landed(procs, lane, s, head, chains, queue.BUILDS)
    return True


def landed(procs, lane: dict, step: dict, head: str, chains: dict | None, builds: list) -> None:
    """dev-workflows.tool.burn: a burn-<milestone> step landed: a triage step's verdicts are applied (the loop has the GitHub token, the worker has
    none), then its coding steps and burn-<N+1> are queued while the milestone has open issues nobody holds. Off the queue's loop, like the
    reconcile; a failure is a row."""
    root = getattr(procs, "root", "")
    if not root or not lane["id"].startswith(PREFIX) or step_n(step["step"]) is None:
        return

    def run_it():
        try:
            workroot = tomllib.loads((Path(root) / "harness.toml").read_text())["jail"]["workroot"]
            rows = apply_step(lane, step, head, root=root, workroot=workroot)
            continue_lane(lane, step["step"], root=root, workroot=workroot, built=[r["issue"] for r in rows if r["verdict"] == "never-done" and r["applied"]])
        except Exception as e:  # noqa: BLE001 - the step has landed; a broken burn follow-up is a row, never a crash
            journal.append("burn", lane=lane["id"], step=step["step"], state="failed", detail=str(e)[:300])
    if chains is None:
        run_it()
    else:
        t = threading.Thread(target=run_it, name="burn-landed", daemon=True)
        builds.append(t)
        t.start()
