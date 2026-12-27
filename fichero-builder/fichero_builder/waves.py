"""The builder runs the waves (#8653, Step 25.4 of building-fichero-locally): a READ-ONLY planner.

Pure functions over plain data decide which open issues of a milestone to hand to free workers now:
per spec track the lowest wave (step major) with open issues, unblocked, not already held, never
standing / spec-parent / needs-spec, and never two issues naming the same file in one batch.
Step-less issues (bugs) may go any time, ahead of the wave order. `simulate` replays that until
nothing is left or nothing can start. `read_milestone` builds the input from GitHub (REST only,
behind `GhClient`). Nothing here writes anywhere.

An issue is {number, title, labels, blocked_by [open blocker numbers], files [paths], state}.
"""
from __future__ import annotations

import json
import re
import subprocess
import time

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
        if st and not any(l in NEVER for l in i.get("labels", [])) and (t not in waves or st[0] < waves[t]):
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
        if n in held or any(l in ("standing", "spec-parent") for l in labels):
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
        mine = [i for i in open_ if tm[i["number"]] == t and step_of(i) and not any(l in NEVER for l in i.get("labels", []))]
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

    def __init__(self, gh: str = "gh", repo: str = REPO):
        self.gh, self.repo = gh, repo

    def get(self, path: str, paginate: bool = False) -> list | dict:
        cmd = [self.gh, "api", f"repos/{self.repo}/{path}"] + (["--paginate"] if paginate else [])
        for attempt in range(4):  # a transient network error is retried; a real refusal is not
            r = subprocess.run(cmd, capture_output=True, text=True)
            if not r.returncode or not any(w in r.stderr for w in ("timeout", "TLS", "EOF", "reset", "502", "503")):
                break
            time.sleep(2 * (attempt + 1))
        if r.returncode:
            raise RuntimeError(f"gh api {path}: {r.stderr.strip()[:200]}")
        dec, pos, out = json.JSONDecoder(), 0, []
        txt = r.stdout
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
        if any((l["name"] if isinstance(l, dict) else l) == "spec-parent" for l in raw.get("labels", [])):
            for c in client.get(f"issues/{raw['number']}/sub_issues?per_page=100", paginate=True):
                parent_of[c["number"]] = raw["number"]
    for raw in raws:
        if "pull_request" in raw:
            continue
        n = raw["number"]
        labels = [l["name"] if isinstance(l, dict) else l for l in raw.get("labels", [])]
        deps = client.get(f"issues/{n}/dependencies/blocked_by", paginate=True)
        blockers = [d["number"] for d in deps if d.get("state") != "closed"]
        files: list[str] = []
        if not any(l in NEVER for l in labels):
            cs = client.get(f"issues/{n}/comments?per_page=100", paginate=True)
            files = issue_files(raw.get("body") or "", [c.get("body") or "" for c in cs])
        out.append({"number": n, "title": raw["title"], "labels": labels, "blocked_by": blockers, "files": files, "state": raw.get("state", "open"),
                    **({"parent": parent_of[n]} if n in parent_of else {})})
    return out
