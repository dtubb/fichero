"""The builder runs the waves (#8653, Step 25.4 of building-fichero-locally).

Pure functions over plain data decide which open issues of a milestone to hand to free workers now:
per spec track the lowest wave (step major) with open issues, unblocked, not already held, never
standing / spec-parent / needs-spec, and never two issues naming the same file in one batch.
Step-less issues (bugs) may go any time, ahead of the wave order. `simulate` replays that until
nothing is left or nothing can start. `read_milestone` builds the input from GitHub (REST only,
behind `GhClient`). `feed` decides which hungry wave lane takes which handed-out issue, and
`run_feed` is the builder's round: it reads the current milestone, feeds the lanes through the
queue, and journals each row. The builder loop calls `run_feed` every `FEED_EVERY_S` seconds.

An issue is {number, title, labels, blocked_by [open blocker numbers], files [paths], state}.
"""
from __future__ import annotations

import json
import re
import subprocess
import threading
import time
import tomllib
from pathlib import Path

REPO = "dtubb/fichero"
NEVER = ("standing", "spec-parent", "needs-spec")  # labels that are never handed out
_STEP = re.compile(r"^step:(\d+)\.(\d+)$")


def step_of(issue: dict) -> tuple[int, int] | None:
    for lab in issue.get("labels", []):
        if m := _STEP.match(lab):
            return int(m[1]), int(m[2])
    return None


def spec_of(issue: dict) -> str:
    for lab in issue.get("labels", []):
        if lab.startswith("spec:"):
            return lab[5:]
    return ""


def _is_open(i: dict) -> bool:
    return i.get("state", "open") == "open"


def _main_spec(issues: list[dict]) -> str:
    """The milestone's main spec: the most common spec: label (ties: the name that sorts first)."""
    counts: dict[str, int] = {}
    for i in issues:
        if s := spec_of(i):
            counts[s] = counts.get(s, 0) + 1
    return sorted(counts, key=lambda s: (-counts[s], s))[0] if counts else ""


def track_map(issues: list[dict]) -> dict[int, str]:
    """Issue number -> spec track: its spec: label, else its parent issue's spec: label, else (for step issues only) the main spec."""
    main, by_num = _main_spec(issues), {i["number"]: i for i in issues}
    out = {}
    for i in issues:
        t = spec_of(i)
        if not t and i.get("parent") in by_num:
            t = spec_of(by_num[i["parent"]])
        out[i["number"]] = t or (main if step_of(i) else "")
    return out


def _order_key(issue: dict, tracks: list[str], tm: dict[int, str]) -> tuple:
    st = step_of(issue)
    if st is None:  # step-less: ahead of the wave order
        return (0, 0, 0, 0, issue["number"])
    t = tm[issue["number"]]
    return (1, tracks.index(t) if t in tracks else len(tracks), st[0], st[1], issue["number"])


def _cycle_members(by_num: dict[int, dict]) -> set[int]:
    """Numbers that sit on a blocked-by cycle among the given issues."""
    out: set[int] = set()
    for start in by_num:
        seen, stack = set(), [start]
        while stack:
            n = stack.pop()
            for b in by_num.get(n, {}).get("blocked_by", []):
                if b == start:
                    out.add(start)
                if b in by_num and b not in seen:
                    seen.add(b)
                    stack.append(b)
    return out


def plan(issues: list[dict], workers: int, held: set[int] | frozenset = frozenset(), tracks: list[str] | None = None) -> dict:
    """One planning round. Returns {handout: [numbers in Order], waiting: [{number, reason}], tracks: [{spec, wave, ...}]}.
    `held` = issues already held by queue steps (they run, count as open, and their files stay claimed).
    A blocker that is not among the open issues (closed, or in a milestone already done) is satisfied."""
    open_ = [i for i in issues if _is_open(i)]
    by_num = {i["number"]: i for i in open_}
    tm = track_map(open_ + [i for i in issues if not _is_open(i) and i["number"] not in by_num])
    track_names = tracks if tracks is not None else sorted({tm[i["number"]] for i in open_ if tm[i["number"]]})
    waves: dict[str, int] = {}  # the lowest step major with open issues, per track
    for i in open_:
        st, t = step_of(i), tm[i["number"]]
        if st and not any(lab in NEVER for lab in i.get("labels", [])) and (t not in waves or st[0] < waves[t]):
            waves[t] = st[0]
    claimed: dict[str, int] = {}  # file -> issue number holding it
    for n in sorted(held):
        for f in by_num.get(n, {}).get("files", []):
            claimed.setdefault(f, n)
    handout: list[int] = []
    waiting: list[dict] = []
    cyc = _cycle_members(by_num)
    for i in sorted(open_, key=lambda x: _order_key(x, track_names, tm)):
        n, labels = i["number"], i.get("labels", [])
        if n in held or any(lab in ("standing", "spec-parent") for lab in labels):
            continue
        why = ""
        if "needs-spec" in labels:
            why = "needs-spec"
        else:
            st, t = step_of(i), tm[n]
            if st and st[0] != waves.get(t):
                why = f"wave {waves[t]} not done"
            elif bl := [b for b in i.get("blocked_by", []) if b in by_num]:
                why = ("cycle: " if n in cyc else "") + "blocked-by " + ", ".join(f"#{b}" for b in bl)
            else:
                clash = next(((f, claimed[f]) for f in i.get("files", []) if f in claimed), None)
                if clash:
                    why = f"file overlap with #{clash[1]} ({clash[0]})"
                elif len(handout) >= workers:
                    why = "no free worker"
        if why:
            waiting.append({"number": n, "reason": why})
            continue
        handout.append(n)
        for f in i.get("files", []):
            claimed.setdefault(f, n)
    summary = []
    for t in track_names:
        mine = [i for i in open_ if tm[i["number"]] == t and step_of(i) and not any(lab in NEVER for lab in i.get("labels", []))]
        summary.append({"spec": t, "wave": waves.get(t), "open": len(mine), "handout": [n for n in handout if tm[n] == t and step_of(by_num[n])]})
    return {"handout": handout, "waiting": waiting, "tracks": summary}


def simulate(issues: list[dict], workers: int, minutes_per_step: int = 30, held: set[int] | frozenset = frozenset()) -> dict:
    """Replay with workers freed one by one: plan with the in-flight issues as held and the free workers as the cap; a step
    that starts lands minutes_per_step later. When nothing can start, time moves to the next finish. Ends when nothing is
    open, or nothing is in flight and nothing can start. Returns {rounds, never, minutes}; `never` = what is still waiting."""
    state = [dict(i) for i in issues]
    names = sorted({t for t in track_map(state).values() if t})  # fixed order for the whole run
    flying: dict[int, int] = {n: minutes_per_step for n in held}  # number -> minute it lands (held ones count as just started)
    rounds, minute, p = [], 0, {"waiting": []}
    while True:
        p = plan(state, max(workers - len(flying), 0), held=frozenset(flying), tracks=names)
        if p["handout"]:
            rounds.append({"round": len(rounds) + 1, "minute": minute, "started": p["handout"], "waiting": p["waiting"],
                           "waves": {t["spec"]: t["wave"] for t in p["tracks"]}})
            flying.update({n: minute + minutes_per_step for n in p["handout"]})
        if not flying:
            return {"rounds": rounds, "never": p["waiting"], "minutes": minute}
        minute = min(flying.values())
        landed = {n for n, at in flying.items() if at <= minute}
        for n in landed:
            del flying[n]
        for i in state:
            if i["number"] in landed:
                i["state"] = "closed"


def format_plan(p: dict, titles: dict[int, str] | None = None) -> str:
    t = titles or {}
    lines = ["tracks:"]
    for tr in p["tracks"]:
        lines.append(f"  {tr['spec'] or '(no spec)'}: wave {tr['wave']}, {tr['open']} open step issue(s), handing out {tr['handout'] or 'none'}")
    lines.append(f"hand out now ({len(p['handout'])}):")
    lines += [f"  #{n} {t.get(n, '')}".rstrip() for n in p["handout"]]
    lines.append(f"waiting ({len(p['waiting'])}):")
    lines += [f"  #{w['number']} {w['reason']}" for w in p["waiting"]]
    return "\n".join(lines)


def format_simulation(s: dict) -> str:
    lines = []
    for r in s["rounds"]:
        waves = ", ".join(f"{k or 'bugs'}:{v}" for k, v in r["waves"].items())
        lines.append(f"round {r['round']} (+{r['minute']} min) waves [{waves}]: start {', '.join('#%d' % n for n in r['started'])}")
        lines += [f"    #{w['number']} waits: {w['reason']}" for w in r["waiting"]]
    lines.append(f"finished after {s['minutes']} min" if not s["never"] else f"stopped after {s['minutes']} min; never start:")
    lines += [f"  #{w['number']} {w['reason']}" for w in s["never"]]
    return "\n".join(lines)


# ---- the reader: GitHub over REST, behind one small client -------------------------------------------------------

class GhClient:
    """`gh api` as a client; tests pass a fake with the same `get`."""

    def __init__(self, gh: str = "gh", repo: str = REPO, cwd=None):
        self.gh, self.repo, self.cwd = gh, repo, cwd

    def _run(self, cmd: list[str]) -> str:
        """One `gh api` call: a transient network error is retried, a rate limit is waited out (a minute, four times); a real refusal is not."""
        kw = {"cwd": self.cwd} if self.cwd else {}
        for attempt in range(5):
            r = subprocess.run(cmd, capture_output=True, text=True, **kw)
            limited = "rate limit" in r.stderr.lower()
            if not r.returncode or not (limited or any(w in r.stderr for w in ("timeout", "TLS", "EOF", "reset", "502", "503"))):
                break
            time.sleep(60 if limited else 2 * (attempt + 1))
        if r.returncode:
            raise RuntimeError(f"{' '.join(cmd[1:4])}: {r.stderr.strip()[:200]}")
        return r.stdout

    def post(self, path: str, **fields) -> dict:
        """POST with form fields (`gh api -F`); the parsed answer."""
        out = self._run([self.gh, "api", f"repos/{self.repo}/{path}", "-X", "POST", *(a for k, v in fields.items() for a in ("-F", f"{k}={v}"))])
        return json.loads(out) if out.strip() else {}

    def get(self, path: str, paginate: bool = False) -> list | dict:
        txt = self._run([self.gh, "api", f"repos/{self.repo}/{path}"] + (["--paginate"] if paginate else []))
        dec, pos, out = json.JSONDecoder(), 0, []
        while pos < len(txt):  # --paginate prints one JSON array per page
            while pos < len(txt) and txt[pos].isspace():
                pos += 1
            if pos >= len(txt):
                break
            v, pos = dec.raw_decode(txt, pos)
            out += v if isinstance(v, list) else [v]
        return out if paginate else (out[0] if len(out) == 1 and isinstance(out[0], dict) else out)


_FILES = re.compile(r"^[ \t>*_-]*Files?\**:\**[ \t]*(.*)$", re.I | re.M)


def parse_files(text: str) -> list[str]:
    """Paths of the last `Files:` line (backticked paths, else comma-separated words that look like paths)."""
    ms = _FILES.findall(text or "")
    if not ms:
        return []
    line = ms[-1]
    found = re.findall(r"`([^`]+)`", line) or [w.strip() for w in line.split(",")]
    return [f.strip() for f in found if "/" in f or "." in f]


def issue_files(body: str, comments: list[str]) -> list[str]:
    """The latest "Remaining" comment's Files line, else the body's."""
    for c in reversed(comments):
        if "remaining" in c.lower() and (f := parse_files(c)):
            return f
    return parse_files(body)


def read_milestone(title: str, client=None) -> list[dict]:
    client = client or GhClient()
    ms = client.get("milestones?state=open&per_page=100", paginate=True)
    m = next((x for x in ms if x["title"] == title), None)
    if m is None:
        raise ValueError(f"no open milestone titled {title!r}")
    out, parent_of = [], {}
    raws = client.get(f"issues?milestone={m['number']}&state=open&per_page=100", paginate=True)
    for raw in raws:
        if any((lab["name"] if isinstance(lab, dict) else lab) == "spec-parent" for lab in raw.get("labels", [])):
            for c in client.get(f"issues/{raw['number']}/sub_issues?per_page=100", paginate=True):
                parent_of[c["number"]] = raw["number"]
    for raw in raws:
        if "pull_request" in raw:
            continue
        n = raw["number"]
        labels = [lab["name"] if isinstance(lab, dict) else lab for lab in raw.get("labels", [])]
        deps = client.get(f"issues/{n}/dependencies/blocked_by", paginate=True)
        blockers = [d["number"] for d in deps if d.get("state") != "closed"]
        files: list[str] = []
        if not any(lab in NEVER for lab in labels):
            cs = client.get(f"issues/{n}/comments?per_page=100", paginate=True)
            files = issue_files(raw.get("body") or "", [c.get("body") or "" for c in cs])
        out.append({"number": n, "title": raw["title"], "labels": labels, "blocked_by": blockers, "files": files, "state": raw.get("state", "open"),
                    **({"parent": parent_of[n]} if n in parent_of else {})})
    return out


# --- the feed (#8653, Step 25.4): the builder hands each wave lane its next issue, in build order -----------------------------------
# ponytail: [waves].lanes, [waves].feed_every_s in harness.toml, once that file may be edited; until then the lanes are the queue's
# lanes with this prefix, and the interval is this constant (the outside script's ~20 min).
WAVE_LANE_PREFIX = "wave-builder-"
FEED_EVERY_S = 1200
FEED_WORKERS = 40  # the worker count the outside script planned with
LIVE_STEP = ("queued", "sent", "checking", "train", "blocked")  # a step at or after a lane's cursor in one of these: the lane is busy
FINISHED = ("landed", "retired", "dropped")  # a step in one of these no longer takes its issue or the files it names


def hungry(lane: dict) -> bool:
    """A lane with no live step at or after its cursor: it can take the next issue."""
    return not any(s["state"] in LIVE_STEP for s in lane["steps"][lane["cursor"]:])


def _taken(lanes: list[dict]) -> dict[int, str]:
    """issue -> the lane holding it, for every step not finished (a parked step still takes its issue)."""
    return {n: x["id"] for x in lanes for s in x["steps"] if s["state"] not in FINISHED for n in s["issues"]}


def feed(handout: list[int], lanes: list[dict], files_of: dict[int, set[str]], spec_by: dict[int, str]) -> dict:
    """One round over the wave lanes (ids with WAVE_LANE_PREFIX) among `lanes` (all of the queue's). `handout` is the plan's numbers in
    order. A hungry lane takes the first handed-out issue that is not taken and names no file a live step of another wave lane holds;
    among those it prefers (while a live step names a .swift file) an issue naming none, then an issue naming its own files, then one in its own spec, then the next in order. Two lanes never take
    overlapping files in one round. Returns {"assigned": [(lane id, number)], "held": [(number, reason)]}, one row per issue not taken."""
    wave = [x for x in lanes if x["id"].startswith(WAVE_LANE_PREFIX)]
    taken = _taken(lanes)
    claims: dict[str, str] = {}  # file -> the wave lane whose live step names it
    for x in wave:
        for s in x["steps"]:
            if s["state"] not in FINISHED:
                for n in s["issues"]:
                    for f in files_of.get(n, ()):
                        claims.setdefault(f, x["id"])
    swift_busy = any(f.endswith(".swift") for x in wave for s in x["steps"] if s["state"] in LIVE_STEP for n in s["issues"] for f in files_of.get(n, ()))  # a live wave step edits Swift: a Swift build or test is likely running
    assigned, given = [], set()
    for x in wave:
        if not hungry(x):
            continue
        own = {f for s in x["steps"] for n in s["issues"] for f in files_of.get(n, ())}
        own_specs = {spec_by.get(n) for s in x["steps"] for n in s["issues"]}
        best = None
        for idx, n in enumerate(handout):
            fs = files_of.get(n, set())
            if n in taken or n in given or any(claims.get(f, x["id"]) != x["id"] for f in fs):
                continue
            key = (1 if swift_busy and any(f.endswith(".swift") for f in fs) else 0, 0 if fs & own else 1, 0 if spec_by.get(n) in own_specs else 1, idx)
            if best is None or key < best[0]:
                best = (key, n)
        if best is None:
            continue
        n = best[1]
        assigned.append((x["id"], n))
        given.add(n)
        for f in files_of.get(n, ()):
            claims[f] = x["id"]
    held = []
    for n in handout:
        if n in given:
            continue
        if n in taken:
            held.append((n, f"taken by {taken[n]}"))
        elif any(f in claims for f in files_of.get(n, ())):
            held.append((n, "file held by " + ", ".join(sorted({claims[f] for f in files_of[n] if f in claims}))))
        else:
            held.append((n, "no hungry wave lane"))
    return {"assigned": assigned, "held": held}


TEST_TO_SPEC = "TEST TO SPEC: write the test from the words of the issue first, run it and see it fail, then make the smallest change that turns it green."


def open_milestone_titles(client) -> list[str]:
    """The open milestones in build order: the lowest number (the one opened first) first."""
    ms = client.get("milestones?state=open&per_page=100", paginate=True)
    return [m["title"] for m in sorted(ms, key=lambda m: m["number"])]


def run_feed(root, client, queue, fetch=None, cluster=None) -> dict:
    """The builder's round (#8653): the first open milestone in build order that still has an open issue is planned for 40 workers,
    its handed-out issues go to the hungry wave lanes through `queue.add`, and every handed-out or held issue is journalled. `queue` is
    the queue module (its `load` and `add`); `client` is `GhClient` (or a fake with the same `get`). Each brief is a file written by
    `milestone.write_briefs` (the brief tool's issue text, the project's [brief].rules and the test-to-spec line); `fetch` and
    `cluster` are the brief tool's, replaceable by a test."""
    from fichero_builder import brief_tool, journal, milestone  # the builder's modules; the planner above stays pure

    rules_doc = tomllib.loads((Path(root) / "harness.toml").read_text(encoding="utf-8"))
    rules = (rules_doc.get("brief", {}).get("rules", "") + "\n\n" + TEST_TO_SPEC).strip()
    milestone_title, issues = None, []
    for title in open_milestone_titles(client):
        issues = read_milestone(title, client)
        if any(_is_open(i) for i in issues):
            milestone_title = title
            break
    if milestone_title is None:
        return {"milestone": None, "assigned": [], "held": []}
    lanes = queue.load()
    p = plan(issues, FEED_WORKERS, held=set(_taken(lanes)))
    files_of = {i["number"]: set(i["files"]) for i in issues}  # full paths: two files of one name in different folders are two files
    spec_by = {i["number"]: spec_of(i) for i in issues}
    r = feed(p["handout"], lanes, files_of, spec_by)
    worktrees = {x["id"]: x["worktree"] for x in lanes}
    fetch = fetch or brief_tool.fetch_issue
    for lane_id, n in r["assigned"]:
        planned = {"clusters": [{"step": f"wb-{n}", "issues": [{"number": n}], "waits": []}]}
        try:
            path, = milestone.write_briefs(planned, out=journal.STATE / "wave-briefs" / lane_id, repo_dir=worktrees[lane_id], base="", rules=rules, fetch=fetch,
                                           cluster=cluster or brief_tool.cluster_for(worktrees[lane_id]), lane=lane_id)
        except (brief_tool.Refused, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as e:  # one oversized or unreadable issue never stops the round
            journal.append("waves", state="held", issue=n, why=f"brief not written: {e}", milestone=milestone_title)
            continue
        queue.add(lane_id, worktrees[lane_id], f"wb-{n}", str(path), [n])
        journal.append("waves", state="handout", lane=lane_id, issue=n, milestone=milestone_title)
    for n, why in r["held"]:
        journal.append("waves", state="held", issue=n, why=why, milestone=milestone_title)
    return {"milestone": milestone_title, "assigned": r["assigned"], "held": r["held"]}


_FEED_THREAD: list = [None]  # the round running now, if any: a round never starts over the last one


def when_due(root, every_s: int = FEED_EVERY_S) -> bool:
    """The loop's call, each tick (#8653): one round every `every_s` seconds, on its own thread (a GitHub read never holds the loop), and
    never while the last one still runs. Returns True when a round was started."""
    from fichero_builder import journal, queue, repos  # the loop's modules; the planner above stays pure

    if _FEED_THREAD[0] is not None and _FEED_THREAD[0].is_alive():
        return False
    marker = journal.STATE / "waves-feed.last"
    try:
        if time.time() - float(marker.read_text()) < every_s:
            return False
    except (OSError, ValueError):
        pass
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(f"{time.time()}\n")
    _FEED_THREAD[0] = threading.Thread(target=queue._safe, args=(lambda r: repos.feed_all(r, queue) if repos.load(r) else run_feed(r, GhClient(), queue), root), name="waves-feed", daemon=True)
    _FEED_THREAD[0].start()
    return True


def loop_tick(root, every_s: int = FEED_EVERY_S) -> bool:
    """The loop's call each tick (#8653). Only a project whose harness.toml has a [brief] table is fed: the round takes its standing
    rules from that table, so a root without one (a scratch or test root) has nothing to feed. Returns True when a round was started."""
    try:
        if "brief" not in tomllib.loads((Path(root) / "harness.toml").read_text(encoding="utf-8")):
            return False
    except (OSError, ValueError):
        return False
    return when_due(root, every_s)
