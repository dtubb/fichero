"""`builder status`: the owner's console (dev-workflows.run.loop-status, Console). A stdlib server on 127.0.0.1:
GET / (console.html), GET /api/status (journal + queue.json), GET /api/events (an SSE tail of the journal), POST /api/action
(an allow-list onto the existing verbs, nothing else). Every action writes one `console` row: who, the verb, its exit.
A POST needs the token the page was served with and a loopback Host, so another site in the browser cannot drive it; a
[console].tailnet_hosts name counts too, for the [console].tailnet_owner login that `tailscale serve` names (owner 2026-11-28)."""
from __future__ import annotations

import calendar
import getpass
import http.server
import json
import os
import re
import secrets
import statistics
import subprocess
import sys
import threading
import time
import tomllib
from pathlib import Path

from fichero_builder import check_tool, client, fleet, journal, load_profile, machines, queue, review_page

ROOT = Path.cwd()  # set by main: the checkout whose harness.toml the verbs read
TOKEN = secrets.token_urlsafe(24)
PAGE = Path(__file__).with_name("console.html")
PKG = Path(__file__).resolve().parents[1]
LOOPBACK = ("127.0.0.1", "localhost", "[::1]")
# owner 2026-11-28 (testing builds on other devices): the console behind `tailscale serve` on these names ([console].tailnet_hosts),
# for the one tailnet login [console].tailnet_owner. serve proxies from loopback and sets Tailscale-User-Login; the header from any
# other peer is ignored. A POST still needs the token, which the page served to that login carries
TAILNET_HOSTS: list = []
TAILNET_OWNER: list = [""]

WORKER_ROWS = ("worker", "cost", "reading")  # what `builder run` writes to the shared state; everything else there is the worker's word


def rows_of(root) -> list[dict]:
    """The owner's journal (checks, landings) and the worker's under the shared state (runs), by time. From the shared file, which
    the worker can write, only run rows are read, so a worker cannot put a check or a landing on the console; a line that does not
    parse is skipped. A page of one file alone shows half of this."""
    rows = journal.read_cached()  # only the new bytes are parsed (2026-11-28: 102 MB, 1.7 s a request)
    f = Path(root) / "harness.toml"
    workroot = tomllib.loads(f.read_text()).get("jail", {}).get("workroot") if f.is_file() else None
    shared = Path(workroot) / "state" / "journal.jsonl" if workroot else None
    if shared and shared.is_file() and shared.resolve() != journal.path().resolve():
        rows += journal.read_cached(shared, keep=lambda r: r.get("event") in WORKER_ROWS)
    return sorted(rows, key=lambda r: r.get("ts", ""))


RESOLVED_DAYS = 7


def _resolved(rows: list[dict], today: str) -> list[dict]:
    """Answered alerts of the last RESOLVED_DAYS days, newest first, with how they ended: the console's collapsed list (owner 2026-11-04)."""
    cut = time.strftime("%Y-%m-%d", time.localtime(time.mktime(time.strptime(today, "%Y-%m-%d")) - RESOLVED_DAYS * 86400))
    how = {}
    for r in rows:
        if r.get("event") == "alert-answer" and r.get("ok"):
            how[r.get("id")] = (r.get("action"), r.get("ts", ""))
    out = [{**{k: r.get(k) for k in ("id", "ts", "lane", "step", "what")}, "answer": how[r["id"]][0], "answered": how[r["id"]][1]}
           for r in rows if r.get("event") == "alert" and r.get("id") in how and str(r.get("ts", ""))[:10] >= cut]
    return list(reversed(out))[:100]

ALERT_FRESH_HOURS = 24  # an open alert older than this folds into the Alerts page's `older` list and leaves the badge
MANAGER_ANSWERS = ("retry", "approve", "send-back")  # an alert that offers ask-owner and none of these is the owner's


def _secs(ts) -> float:
    return time.mktime(time.strptime(str(ts)[:19].replace(" ", "T"), "%Y-%m-%dT%H:%M:%S"))


def alerts_view(rows: list[dict], now: float | None = None, st: dict | None = None) -> dict:
    """builder-console.alerts.badge-and-page: the open alerts under ALERT_FRESH_HOURS grouped by kind (the text before the first `;`,
    numbers masked), newest group first; the older ones grouped the same way apart; the badge's counts; each alert `owner` when it
    offers ask-owner and no manager answer; and what the manager answered ask-owner in the last RESOLVED_DAYS days. `st` is a
    status() of the same rows the caller already holds (api_status), so it is not computed twice."""
    from fichero_builder.queue import _alert_kind
    now = now or time.time()
    st = st or status(rows, [], today=time.strftime("%Y-%m-%d", time.localtime(now)))
    open_ = [{**a, "owner": "ask-owner" in (a["actions"] or []) and not set(a["actions"]) & set(MANAGER_ANSWERS)} for a in st["open_alerts"]]
    fresh = [a for a in open_ if now - _secs(a["ts"]) <= ALERT_FRESH_HOURS * 3600]
    older = [a for a in open_ if now - _secs(a["ts"]) > ALERT_FRESH_HOURS * 3600]

    def groups(alerts: list[dict]) -> list[dict]:
        by: dict = {}
        for a in alerts:
            by.setdefault(_alert_kind(a)[2], []).append(a)
        return sorted(({"kind": k, "n": len(v), "newest": v[-1]["ts"], "owner": any(x["owner"] for x in v), "alerts": v[::-1]} for k, v in by.items()),
                      key=lambda g: g["newest"], reverse=True)
    return {"count": len(fresh), "owner_count": sum(a["owner"] for a in fresh), "older_count": len(older), "groups": groups(fresh), "older": groups(older),
            "asked_owner": [a for a in st["resolved_alerts"] if a["answer"] == "ask-owner"], "resolved": st["resolved_alerts"]}


def open_alerts(rows: list[dict]) -> list[dict]:
    """The alerts with an id and no answer that took. #6589: a row with no id (the rung alerts before 2026-11-15) can take no answer."""
    answered = {r.get("id") for r in rows if r.get("event") == "alert-answer" and r.get("ok")}
    return [{k: r.get(k) for k in ("id", "ts", "lane", "step", "what", "actions")} for r in rows
            if r.get("event") == "alert" and r.get("id") and r.get("id") not in answered]


def trains(rows: list[dict], n: int = 10) -> list[dict]:
    """The last `n` `train` rows, each with its steps, candidate, result and the steps sent back."""
    return [{**{k: r.get(k) for k in ("id", "ts", "steps", "candidate", "result", "landed", "again", "extra_runs", "area")}, "back": sorted(r.get("back") or {})}
            for r in rows if r.get("event") == "train"][-n:]


def closed_issues(rows: list[dict], day: str) -> list[int]:
    """The issues a landing closed on `day` (a `YYYY-MM-DD` prefix of the row's ts), sorted."""
    return sorted({n for r in rows if r.get("event") == "landed" and r.get("step") == "done" and str(r.get("ts", "")).startswith(day)
                   for n in r.get("issues", []) if n not in r.get("left_open", [])})


def slot_states() -> list[dict]:
    """Every ladder slot ever used here: {slot, held, holder, name}. Held: the lock file's pid runs and its `.files` stands."""
    slots = []
    for slot in journal.ladder_slots_known():
        holder = journal.holders([slot])
        try:
            name = json.loads((journal.STATE / f"{slot}.files").read_text()).get("name", "")
        except (OSError, ValueError):
            name = None  # no files beside the lock: no ladder runs in it
        held = name is not None and _alive(holder.split(" ")[0])
        slots.append({"slot": slot, "held": held, "holder": holder if held else "", "name": name if held else ""})
    return slots


def held_slots() -> list[dict]:
    return [s for s in slot_states() if s["held"]]


def status(rows: list[dict], lanes: list[dict], today: str | None = None) -> dict:
    """dev-workflows.run.loop-status: what `builder status` and `/status.json` show, from journal rows and the queue only."""
    today = today or time.strftime("%Y-%m-%d")
    on = [r for r in rows if str(r.get("ts", "")).startswith(today)]
    checks = [r for r in rows if r.get("event") == "check"]
    lands = [r for r in rows if r.get("event") == "landed" and r.get("step") == "done"]
    return {
        "lanes": [{"lane": x["id"], "kind": x.get("kind", "worker"), "paused": bool(x.get("paused")), "done": x["cursor"] >= len(x["steps"]),
                   **({"step": x["steps"][x["cursor"]]["step"], "state": x["steps"][x["cursor"]]["state"]} if x["cursor"] < len(x["steps"]) else {"step": "-", "state": "done"})}
                  for x in lanes],
        "last_check": {k: checks[-1].get(k) for k in ("ts", "since", "head", "ok", "failed")} if checks else None,
        "last_land": {k: lands[-1].get(k) for k in ("ts", "sha", "branch", "pushed")} if lands else None,
        "issues_closed_today": closed_issues(on, today),
        "spend_today_usd": round(sum(float(r.get("usd") or 0) for r in on if r.get("event") == "cost"), 2),
        "open_alerts": open_alerts(rows),
        "resolved_alerts": _resolved(rows, today),
        "per_landing_today": per_landing(on),
        # local.train.console: a train is one row with its steps; the steps waiting for the next one beside it
        "trains": trains(rows),
        "trains_today": {k: sum(1 for r in on if r.get("event") == "train" and r.get("result") == k) for k in ("infra", "interrupted", "red", "green")},  # infra and interrupted apart from reds
        "waiting_for_train": [f"{x['id']}/{st['step']}" for x in lanes for st in queue.live_steps(x) if st["state"] == "train"],
        "pace": pace(rows, lanes),  # local.flow.writers-follow-the-checks: the pile, what the trains land, the writers and why
        "swift_down": check_tool.swift_down(),  # local.train.swift-down-holds-app-steps: the runner, the reason; None when Swift is up
        "by_area": by_area(rows, lanes),
        "open_questions": [{"lane": x["id"], "step": st["step"], "question": st["waiting"]}  # #6855: a worker asked and its step waits
                           for x in lanes for st in x["steps"] if st.get("waiting") and st["state"] == "blocked"],
        "capacity": machines.capacity_line(rows),  # #6887: the latest `capacity` row's slots running / declared per Mac, "" without one
    }


def pace(rows: list[dict], lanes: list[dict]) -> dict:
    """local.flow.writers-follow-the-checks (#6589): the steps waiting to land, the trains' landing rate per hour (None under
    `queue.PACE_TRAINS` trains), and the writers with the reason of the last `capacity` row (None and "" when none was written)."""
    pile = sum(1 for x in lanes for st in x["steps"] if st["state"] in queue.LAND_WAITING)  # as follow_capacity counts it
    rate = queue.landing_rate(rows, queue.TRAIN_SIZE[0] or queue.TRAIN[0].max_steps)
    cap = next((r for r in reversed(rows) if r.get("event") == "capacity" and r.get("writers") is not None), None)
    return {"pile": pile, "landing_per_h": round(rate, 2) if rate else None,
            "writers": cap["writers"] if cap else None, "writers_why": cap.get("detail", "") if cap else ""}


def by_area(rows: list[dict], lanes: list[dict], now: float | None = None) -> dict:
    """local.train.one-area-per-train: per area, the steps waiting for a train and the steps landed by trains in the last 24 hours, per hour
    (a train row without an `area`, or any train with `[train].by_area` off, counts as "app")."""
    now = now or time.time()
    out: dict = {}
    for x in lanes:
        for st in queue.live_steps(x):
            if st["state"] == "train":
                out.setdefault(st.get("train_area", "app") if st.get("train_area_head") == st.get("head") else "app", {"waiting": 0, "landed_per_hour": 0.0})["waiting"] += 1
    for r in rows:
        if r.get("event") == "train" and r.get("landed") and now - _secs(r.get("ts", "")) <= 86400:
            a = out.setdefault(r.get("area") or "app", {"waiting": 0, "landed_per_hour": 0.0})
            a["landed_per_hour"] = round(a["landed_per_hour"] + len(r["landed"]) / 24, 2)
    return out


def per_landing(on: list[dict]) -> dict:
    """#6893: the day's alerts a person had to answer (one a rule answered does not count) and the rules' `auto` rows, each per step
    landed (a `queue` row `landed`); None when nothing landed."""
    by_rule = {r.get("id") for r in on if r.get("event") == "alert-answer" and r.get("rule")}
    n = sum(1 for r in on if r.get("event") == "queue" and r.get("state") == "landed")
    alerts = sum(1 for r in on if r.get("event") == "alert" and r.get("id") not in by_rule)
    auto = sum(1 for r in on if r.get("event") == "auto")
    return {"landings": n, "alerts": alerts, "auto": auto,
            "alerts_per_landing": round(alerts / n, 2) if n else None, "auto_per_landing": round(auto / n, 2) if n else None}


def now_view(rows: list[dict], lanes: list[dict], now: float | None = None) -> dict:
    """builder-console.control.lanes-and-steps: what is running, in order: the lanes in the queue's order, each step with its state and
    its age (seconds since `entered_at`; None when the step has none); the last trains with their steps; every ladder slot ever used
    here, held (its lock file's pid runs and its `.files` stands) or free, with the lock file's `<pid> <what>` and the check's name."""
    now = now or time.time()
    st = status(rows, lanes)
    return {"lanes": [{"lane": x["id"], "kind": x.get("kind", "worker"), "paused": bool(x.get("paused")), "cursor": x["cursor"],
                       "steps": [{"step": s["step"], "state": s["state"], "issues": s.get("issues", []),
                                  "age_s": int(now - s["entered_at"]) if s.get("entered_at") else None} for s in x["steps"]]} for x in lanes],
            "trains": st["trains"], "waiting_for_train": st["waiting_for_train"], "slots": slot_states()}


PROGRESS_DAYS = 30
OK_LINE = re.compile(r"(?m)^\s*- `[^`\n]+`.{0,12}\[OK\]")  # a behaviour bullet tagged [OK]: "- `id` [OK]" or "- `id` — **[OK]**"


def _git_blobs(repo: str, names: list[str]) -> dict:
    """{name: text} of each `<commit>:<path>` in `names`, from one `git cat-file --batch`; a path the commit lacks reads ""."""
    r = subprocess.run(["git", "-c", "safe.directory=*", "-C", repo, "cat-file", "--batch"], input="".join(n + "\n" for n in names).encode(), capture_output=True, timeout=120)
    if r.returncode:
        raise OSError(f"git cat-file --batch in {repo}: {r.stderr.decode(errors='replace').strip()}")
    out, i, res = r.stdout, 0, {}
    for n in names:  # one answer per name, in order: "<sha> blob <size>\n<bytes>\n", or "<name> missing\n"
        nl = out.index(b"\n", i)
        head = out[i:nl].split()
        if head[-1] == b"missing":
            res[n], i = "", nl + 1
        else:
            size = int(head[-1])
            res[n], i = out[nl + 1:nl + 1 + size].decode(errors="replace"), nl + size + 2
    return res


def spec_ok_series(root, specs: dict, branch: str, first_day: str, git=None, blobs=None) -> dict:
    """{name: [{day, ok}], oldest first} for `specs` {name: path}: the count of behaviour lines tagged [OK] in the path at the last
    commit of origin/<branch> before `first_day` (dated the day before it), then at the last commit of each day since on which one
    touched the file. One `git log` per spec, and one process (`blobs`) reads every file at every commit."""
    if not specs:
        return {}
    git, blobs = git or _git_text, blobs or _git_blobs
    before = git(str(root), "rev-list", "-1", f"--before={first_day}T00:00:00", f"origin/{branch}").strip()
    day0 = time.strftime("%Y-%m-%d", time.localtime(_secs(first_day + "T12:00:00") - 86400))
    at: dict = {}  # name -> [(day, "<sha>:<path>")]
    for name, path in specs.items():
        last: dict = {}
        for ln in git(str(root), "log", f"--since={first_day}T00:00:00", "--format=%H %cs", f"origin/{branch}", "--", path).splitlines():
            sha, _, day = ln.partition(" ")
            last.setdefault(day, sha)  # the log is newest first: the day's last commit
        at[name] = [(d, f"{sha}:{path}") for d, sha in ([(day0, before)] if before else []) + sorted(last.items())]
    names = [n for v in at.values() for _d, n in v]
    text = blobs(str(root), names) if names else {}
    return {name: [{"day": d, "ok": len(OK_LINE.findall(text[n]))} for d, n in v] for name, v in at.items()}


def progress_view(rows: list[dict], root, specs: dict, branch: str = "integration", now: float | None = None, git=None, blobs=None) -> dict:
    """builder-console.progress.page: the last PROGRESS_DAYS days (`days`, oldest first) and, per day: `landings` (the `landed` rows
    of step `done`), `closed` (their issues less `left_open`), `trains` {result: counts}; `rounds` (one entry per `queue` row
    `landed` in the window: the `red` rows of that lane and step since its last landing); `specs` {name: spec_ok_series}."""
    now = now or time.time()
    days = [time.strftime("%Y-%m-%d", time.localtime(now - k * 86400)) for k in range(PROGRESS_DAYS - 1, -1, -1)]
    at = {d: i for i, d in enumerate(days)}
    landings, closed, trains, rounds, reds = [0] * len(days), [0] * len(days), {}, [], {}
    for r in rows:
        i = at.get(str(r.get("ts", ""))[:10])
        if r.get("event") == "queue" and r.get("state") in ("red", "landed"):
            k = (r.get("lane"), r.get("step"))
            if r["state"] == "red":
                reds[k] = reds.get(k, 0) + 1
            else:
                n = reds.pop(k, 0)
                if i is not None:
                    rounds.append({"ts": r["ts"], "lane": k[0], "step": k[1], "rounds": n})
        if i is None:
            continue
        if r.get("event") == "landed" and r.get("step") == "done":
            landings[i] += 1
            closed[i] += len([n for n in r.get("issues", []) if n not in r.get("left_open", [])])
        elif r.get("event") == "train" and r.get("result"):
            trains.setdefault(r["result"], [0] * len(days))[i] += 1
    return {"days": days, "landings": landings, "closed": closed, "trains": trains, "rounds": rounds,
            "specs": spec_ok_series(root, specs, branch, days[0], git, blobs)}


_CHARTS: dict = {}  # {"at", "data"}: ten minutes' cache of /api/progress (a `git log` per spec and one `git cat-file --batch`)
_CHARTS_LOCK = threading.Lock()


def progress_cached() -> dict:
    """Requests that overlap wait for the one compute in flight."""
    with _CHARTS_LOCK:
        if not _CHARTS or time.time() - _CHARTS["at"] > 600:
            f = Path(ROOT) / "harness.toml"
            doc = tomllib.loads(f.read_text()) if f.is_file() else {}
            _CHARTS.update(at=time.time(), data=progress_view(rows_of(ROOT), ROOT, doc.get("console", {}).get("progress_specs", {}),
                                                             doc.get("land", {}).get("branch", "integration")))
        return _CHARTS["data"]


def _manager(name: str) -> Path:
    return journal.STATE / "manager" / name


def message(text, who: str) -> dict:
    """builder-console.manager.thread: the owner's message to the manager: one `{ts, text}` line appended to manager/inbox.jsonl under
    the state dir and one `owner-message` row (who and the text's length, not the text). ValueError for a text that is not a
    string or is blank."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("a message needs {text}: a string that is not blank")
    line = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "text": text.strip()}
    _manager("inbox.jsonl").parent.mkdir(parents=True, exist_ok=True)
    with _manager("inbox.jsonl").open("a") as f:
        f.write(json.dumps(line) + "\n")
    journal.append("owner-message", who=who, chars=len(line["text"]))
    return line


def thread() -> list[dict]:
    """The owner's messages (manager/inbox.jsonl) and the manager's replies (manager/outbox.jsonl) as one list by time, each
    `{from, ts, text}`. A line that is not a `{ts, text}` object is shown as a message saying which line could not be read."""
    out = []
    for who, name in (("owner", "inbox.jsonl"), ("manager", "outbox.jsonl")):
        lines = _manager(name).read_text(errors="replace").splitlines() if _manager(name).is_file() else []
        for n, ln in enumerate(lines, 1):
            if not ln.strip():
                continue
            try:
                r = json.loads(ln)
                out.append({"from": who, "ts": str(r["ts"]), "text": str(r["text"])})
            except (ValueError, KeyError, TypeError):
                out.append({"from": who, "ts": "", "text": f"unreadable line {n} of {name}"})
    return sorted(out, key=lambda m: m["ts"])


def _builder(*args: str) -> list[str]:
    return [sys.executable, "-m", "fichero_builder", *args]


def _st() -> list[str]:
    return ["--state", str(journal.STATE)]


def _plist() -> str:
    return str(Path.home() / "Library" / "LaunchAgents" / f"{queue.agent_label('loop', ROOT)}.plist")


# verb -> (the argument names it takes, argv from them). Values are checked in `argv_for`: text only, never a flag.
VERBS = {
    "pause": (("lane",), lambda a: _builder("queue", "pause", "--lane", a["lane"], *_st())),
    "resume": (("lane",), lambda a: _builder("queue", "resume", "--lane", a["lane"], "--root", str(ROOT), *_st())),
    "stop": (("lane",), lambda a: _builder("queue", "stop", "--lane", a["lane"], *_st())),
    "start": (("lane",), lambda a: _builder("queue", "resume", "--lane", a["lane"], "--root", str(ROOT), *_st())),  # #6467: a blocked or parked lane goes again
    "queue-move": (("lane", "step", "to"), lambda a: _builder("queue", "move", "--lane", a["lane"], "--step", a["step"], "--to", a["to"], *_st())),
    "lane-move": (("lane", "to"), lambda a: _builder("queue", "move", "--lane", a["lane"], "--to", a["to"], *_st())),  # no --step: the lane's place among the lanes
    "park": (("lane", "step"), lambda a: _builder("queue", "park", "--lane", a["lane"], "--step", a["step"], *_st())),
    "unpark": (("lane", "step"), lambda a: _builder("queue", "unpark", "--lane", a["lane"], "--step", a["step"], *_st())),
    "loop-start": ((), lambda a: ["launchctl", "bootstrap", f"gui/{os.getuid()}", _plist()]),
    "loop-stop": ((), lambda a: ["launchctl", "bootout", f"gui/{os.getuid()}/{queue.agent_label('loop', ROOT)}"]),
    "alert": (("id", "action"), lambda a: _builder("alert", a["id"], a["action"], "--root", str(ROOT), *_st())),
    "build": ((), lambda a: _builder("build", "--dev", "--root", str(ROOT), *_st())),
    "done": (("lane", "sha"), lambda a: _builder("done", a["lane"], a["sha"], *_st())),
    "start-milestone": (("milestone",), lambda a: _builder("milestone", a["milestone"], "--enqueue", "--repo-dir", str(ROOT), *_st(),
                                                          "--out", str(journal.STATE / f"briefs-{queue.slug(a['milestone'])}"))),
    "measure": (("lane", "machine", "script"), lambda a: _builder("measure", "--lane", a["lane"], "--machine", a["machine"], "--root", str(ROOT), *_st(),
                                                                 "--", *__import__("shlex").split(a["script"]))),  # after `--`: the remote script's own args
    "start-issues": (("lane", "issues"), lambda a: _builder("lane", a["lane"], "--root", str(ROOT), *_st(), "--issues", *a["issues"])),
    "test": (("paths",), lambda a: _builder("test", "--root", str(ROOT), *_st(), *(a["paths"] if isinstance(a["paths"], list) else a["paths"].split()))),
    "check-lane": (("lane",), lambda a: _builder("check-lane", a["lane"], "--root", str(ROOT), *_st())),
    "install": (("machine",), lambda a: _builder("install", a["machine"], "--root", str(ROOT), *_st())),
    # owner 2026-11-05: Install works for the test Macs but not this one; the DMG on this Mac shown in Finder, or opened (mounted)
    "reveal-build": (("sha",), lambda a: ["/usr/bin/open", "-R", _build_path(a["sha"])]),
    "open-build": (("sha",), lambda a: ["/usr/bin/open", _build_path(a["sha"])]),
    "order": (("file",), lambda a: _builder("order", "--file", a["file"], "--root", str(ROOT), *_st())),
    "sweep": (("worktree",), lambda a: _builder("sweep", "--worktree", a["worktree"], "--root", str(ROOT), *_st())),
    "queue-add": (("lane", "worktree", "step", "brief", "issues", "kind"),
                  lambda a: _builder("queue", "add", "--lane", a["lane"], "--worktree", a["worktree"], "--step", a["step"], "--brief", a["brief"],
                                     "--kind", a.get("kind") or "worker", *_st(), "--issues", *a.get("issues", []))),
}
OPTIONAL = {"issues", "kind"}


def dev_builds(rows: list[dict]) -> list[dict]:
    """The dev DMGs still on disk, newest first, from the journal's green `build` rows: a path the next build overwrote keeps only its
    newest row (owner 2026-11-05: a Download link per dev build, with its size and build time)."""
    seen, out = set(), []
    for r in reversed(rows):
        p = r.get("dmg") if r.get("event") == "build" and r.get("ok") else None
        if not p or p in seen or not Path(p).is_file():
            continue
        seen.add(p)
        out.append({"sha": str(r.get("sha", ""))[:9], "path": p, "name": f"Fichero-dev-{str(r.get('sha', ''))[:9]}.dmg",
                    "bytes": Path(p).stat().st_size, "built": r.get("ts", ""), "dirty": bool(r.get("dirty"))})
    return out


def _build_path(sha: str) -> str:
    """The DMG a dev build of `sha` left, from the journal only: never a path a request names."""
    hit = next((b for b in dev_builds(journal.read_cached()) if sha and b["sha"] == sha[:9]), None)
    if hit is None:
        raise ValueError(f"no dev build of {sha!r} is on disk")
    return hit["path"]


def argv_for(verb: str, args: dict) -> list[str]:
    """The verb's argv, or ValueError: an unlisted verb, a missing argument, or a value that is not plain text."""
    if verb not in VERBS:
        raise ValueError(f"{verb!r} is not a console verb")
    names, make = VERBS[verb]
    clean: dict = {}
    for n in names:
        v = args.get(n)
        if v is None or v == "":
            if n in OPTIONAL:
                continue
            raise ValueError(f"{verb} needs {n}")
        vals = v if isinstance(v, list) else [v]
        for x in vals:
            if not isinstance(x, (str, int)) or str(x).startswith("-") or "\0" in str(x) or not str(x).strip():
                raise ValueError(f"{verb}: {n} must be plain text, never a flag")
        clean[n] = [str(x) for x in vals] if isinstance(v, list) else str(v)
    return make(clean)


def run_verb(argv: list[str]) -> tuple[int, str]:  # the tests replace this
    try:
        r = subprocess.run(argv, capture_output=True, text=True, cwd=str(PKG), env={**os.environ, "PYTHONPATH": str(PKG)}, timeout=7200)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)
    return r.returncode, (r.stdout + r.stderr)[-2000:]


def act(verb: str, args: dict, who: str) -> dict:
    """One action: refused (a row) or started in a thread whose exit is a second row; returns at once."""
    try:
        argv = argv_for(verb, args)
    except ValueError as e:
        journal.append("console", who=who, verb=verb, ok=False, state="refused", detail=str(e))
        return {"ok": False, "error": str(e)}
    named = {k: v for k, v in args.items() if k in VERBS[verb][0]}
    journal.append("console", who=who, verb=verb, state="started", args=named)

    def go():
        rc, out = run_verb(argv)
        _TREES.clear()  # a Clean up (or any action) shows at once
        journal.append("console", who=who, verb=verb, state="ended", ok=rc == 0, rc=rc, detail=out[-500:], args=named)  # args: the row finds its lane (last_action)
    t = threading.Thread(target=go, daemon=True)
    t.start()
    return {"ok": True, "started": verb, "thread": t}


_GIT_AT: dict = {}  # (worktree, HEAD, args) -> git output: a read that only changes with the head is made once per head (#6498)


def _git_at_head(worktree: str, *args: str, salt: str = "") -> str:
    """_git_text, cached by the worktree's HEAD (one rev-parse a call instead of the read); `salt` joins the key for a read that
    also depends on something else (the landing tip). ponytail: the dict grows a row per head seen; cleared at a landing."""
    head = _git_text(worktree, "rev-parse", "HEAD").strip()
    k = (worktree, head, salt, args)
    if head and k in _GIT_AT:
        return _GIT_AT[k]
    out = _git_text(worktree, *args)
    if head:
        if len(_GIT_AT) > 2000:
            _GIT_AT.clear()
        _GIT_AT[k] = out
    return out


def _last_commit(worktree: str) -> tuple[str, int]:
    """("<sha> <subject> (<age>)", its commit time) of the worktree's HEAD; ("", 0) when unreadable. Once per head (#6498)."""
    ct, _, text = _git_at_head(worktree, "log", "-1", "--format=%ct %h %s (%cr)").strip().partition(" ")
    return (text, int(ct)) if ct.isdigit() else ("", 0)


def _title(brief: str) -> str:
    """A heading of the brief, else its first line that is not the RULES preamble, to its first full stop."""
    try:
        lines = [ln.strip() for ln in Path(brief).read_text().splitlines() if ln.strip()]
    except OSError:
        return ""
    head = next((ln.lstrip("# ") for ln in lines if ln.startswith("#")), None)
    first = head or next((ln for ln in lines if not ln.upper().startswith("RULES")), "")
    return first.split(". ")[0][:120]


def _head(brief: str, n: int = 3000) -> str:
    try:
        return Path(brief).read_text()[:n]
    except OSError:
        return ""


_PROGRESS: dict = {}  # (worktree, head) -> progress: a commit's step never changes


def progress(worktree: str, step: str = "", milestone: str = "") -> dict:
    """{step, i, n, spec, milestone} for a lane: the step given (a worker lane's queue step), else the newest commit's
    `Step X.Y` or the step whose Build order section names its `Behaviour:` id (an external lane, re-read each call).
    N is the spec's build order, read from the lane's own worktree. {} when nothing says."""
    from fichero_builder import milestone as ms
    head = _git_text(worktree, "rev-parse", "HEAD").strip()
    if (worktree, head, step) in _PROGRESS:
        return _PROGRESS[(worktree, head, step)]
    msg = _git_text(worktree, "log", "-1", "--format=%B")
    beh = re.search(r"^Behaviour:\s*`?([a-z][\w.-]+\.[\w.-]+)", msg, re.M)
    out: dict = {}
    spec = ""
    if beh:
        spec = next(iter(_git_text(worktree, "grep", "-l", "-F", f"`{beh.group(1)}`", "--", "docs/contributor_manual/specs").split()), "")
    if not spec and milestone:
        from fichero_builder import triage
        spec = next((str(triage.SPECS / sp) for name, sp in triage.ORDER_LINE.findall((Path(worktree) / triage.BUILD_ORDER).read_text())
                     if queue.slug(name) == milestone and sp), "") if (Path(worktree) / triage.BUILD_ORDER).is_file() else ""
    st = step or (m.group(1) if (m := re.search(r"\bStep (\d+\.\d+)", msg)) else "")
    if spec:
        try:
            order = ms.build_order(Path(worktree) / spec)
            text = (Path(worktree) / spec).read_text()
            if not st and beh:  # the step whose section names the behaviour
                sec = text.split("Build order", 1)[-1]
                for part in re.split(r"(?m)^#### Step ", sec)[1:]:
                    if f"`{beh.group(1)}`" in part:
                        st = part.split()[0]
                        break
            nums = [o["number"] for o in order]
            out = {"step": st, "i": nums.index(st) + 1 if st in nums else None, "n": len(nums), "spec": spec, "milestone": ms.spec_slug(Path(worktree) / spec)}
        except (ValueError, OSError):
            out = {"step": st, "spec": spec}
    elif st:
        out = {"step": st}
    _PROGRESS[(worktree, head, step)] = out
    return out


WORKING_S = 15 * 60  # an external lane whose HEAD moved this recently is working
def _alive(pid) -> bool:
    try:
        os.kill(int(pid), 0)
    except (TypeError, ValueError, ProcessLookupError):
        return False
    except PermissionError:
        pass
    return True


LOOP_STALE_S = 3 * 30  # three ticks: no tick row since = the loop is off


_LIVE: dict = {"at": 0.0, "rows": {}}
LIVE_TTL_S = 10


def _tmux_as_worker(root, *args: str) -> str:
    """One tmux call as the jail user (the managed workers' server); '' on any failure. The seam the test replaces."""
    f = Path(root) / "harness.toml"
    jail = tomllib.loads(f.read_text()).get("jail", {}) if f.is_file() else {}
    if not jail.get("user"):
        return ""
    try:
        r = subprocess.run([jail.get("sudo", "sudo"), "-n", "-H", "-u", jail["user"], "tmux", *args], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return r.stdout if r.returncode == 0 else ""


def live_lines(root, now: float | None = None, tmux=None) -> dict:
    """{window name: {"line", "ts"}} for the managed workers' windows: the last real line of the pane and when the window last moved.
    Read from the pane, not the journal (a worker's minute-to-minute work is never a journal row); cached LIVE_TTL_S."""
    now = now or time.time()
    if now - _LIVE["at"] < LIVE_TTL_S:
        return _LIVE["rows"]
    tmux = tmux or (lambda *a: _tmux_as_worker(root, *a))
    out, newest = {}, {}
    for ln in tmux("list-windows", "-a", "-F", "#{window_id}\t#{window_name}\t#{window_activity}").splitlines():
        wid, name, act = (ln.split("\t") + ["", ""])[:3]
        if name and act.isdigit() and int(act) >= newest.get(name, -1):  # #6496: two windows of one name: the one that moved last
            newest[name] = int(act)
            out[name] = wid
    for name, wid in out.items():
        act = newest[name]
        pane = [x.strip() for x in tmux("capture-pane", "-p", "-t", wid).splitlines()]
        real = [x for x in pane if x and not set(x) <= set("─━│┃╭╮╰╯ >❯⏵") and "bypass permissions" not in x and "Update installed" not in x]
        out[name] = {"line": (real[-1] if real else "")[:160], "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(int(act)))}
    _LIVE.update(at=now, rows=out)
    return out


def api_status(rows: list[dict], lanes: list[dict], now: float | None = None, commit=_last_commit) -> dict:
    """status() plus the last review, the heartbeat, and per lane: its steps, the step now (id + title), elapsed since it
    was sent, the worker's spend and turns, its last commit, and the lane's last row."""
    now = now or time.time()
    st = status(rows, lanes)
    reviews = [r for r in rows if r.get("event") == "landed" and r.get("step") == "verdict"]
    ticks = [r for r in rows if r.get("event") == "loop" and r.get("state") == "tick"]
    st["last_review"] = {k: reviews[-1].get(k) for k in ("ts", "sha", "ok", "detail")} if reviews else None
    st["heartbeat"] = ticks[-1]["ts"] if ticks else None
    vel = next((r for r in reversed(rows) if r.get("event") == "velocity"), None)
    from fichero_builder import tip_watch
    st["tip"] = tip_watch.status_lines(now, rows)  # last green tip and its age, the open escape, escapes in 7 days
    st["velocity"] = {"ts": vel["ts"], "hits": vel.get("hits", [])} if vel else None  # the velocity check's last run (builder.selftest)
    st["loop_on"] = bool(ticks) and now - time.mktime(time.strptime(ticks[-1]["ts"], "%Y-%m-%dT%H:%M:%S")) <= LOOP_STALE_S
    st["console"] = [r for r in rows if r.get("event") == "console" and not (r.get("who") == "auto" and r.get("verb") == "refresh")][-20:]  # #6504: the person's actions, not the timer's
    st["loop_lanes"] = LOOP_LANES
    st["alerts"] = {k: v for k, v in alerts_view(rows, now, st).items() if k in ("count", "owner_count")}  # the toolbar's badge
    st["lane_usage"] = lane_usage(lanes, rows=rows)
    usage = {u["lane"]: u for u in st["lane_usage"]}
    # #6503: one spend number. External lanes (Max sessions) write no cost row: their transcripts say. Managed lanes' transcripts are
    # the jail user's, unreadable here: their end-of-session cost rows (the shared journal) say. Both API-equivalent, both today
    st["spend_today_usd"] = round(st["spend_today_usd"] + sum(u["usd"] for u in usage.values()), 2)
    st.update(_git_tiles())  # last landing and today's closes from origin itself: true even for a landing run by hand
    workers = [x for x in lanes if x.get("kind") != "external" and x["cursor"] < len(x["steps"])]
    st["lanes_note"] = f"{len(workers)} worker lane(s) (limit {LOOP_LANES}) · {sum(1 for x in lanes if x.get('kind') == 'external' and not x.get('hold'))} external"
    st["live_sessions"] = ticks[-1].get("sessions") if ticks else None  # the worker sessions the loop held at its last tick (#6887)
    if st["live_sessions"] is not None:
        st["lanes_note"] += f" · {st['live_sessions']} live session(s)"
    st["machines"] = MACHINES
    st["load_peak"] = load_profile.peak(journal.STATE / "load-profile.jsonl", now)  # #6887: what drove this Mac's last peak today
    acquired = {(r.get("pid"), r.get("name")) for r in rows if r.get("event") == "lock" and r.get("state") in ("acquired", "gave-up")}
    # a waiter that died (tmux crash 2026-11-08) never wrote `acquired`: its row is not a wait. flock is released by the kernel when
    # its holder dies, so a dead holder never blocks anyone; only a live waiter's row shows
    st["lock_waits"] = [dict(r) for r in rows if r.get("event") == "lock" and r.get("state") == "waiting" and (r.get("pid"), r.get("name")) not in acquired
                        and _alive(r.get("pid"))][-5:]
    for w in st["lock_waits"]:  # builder-console.lock.holder-named: a ladder row that says `?` reads the slots' lock files now
        if w.get("holder") == "?" and w.get("name") == "ladder":
            w["holder"] = journal.holders(journal.ladder_slots_known()) or "?"
    acts = activity(rows)["running"]
    running = {a["lane"]: a for a in acts if a.get("lane")}
    st["check_running"] = next(({"lane": a["lane"], "now": a["now"], "started": a["started"]} for a in acts if a["kind"] == "check"), None)
    st["order_saving"] = any(x["id"] == "build-order" and any(s["state"] != "landed" for s in x["steps"]) for x in lanes)
    st["events"] = [{k: (str(r.get(k, ""))[:160] if k == "detail" else r.get(k, "")) for k in ("ts", "event", "lane", "step", "state", "detail")}
                    for r in rows if r.get("event") in ("queue", "alert", "alert-answer", "loop", "landed", "console")
                    and not (r.get("event") == "loop" and r.get("state") == "tick") and not (r.get("who") == "auto" and r.get("verb") == "refresh")][-15:]  # #6467, #6504: the last journal events, ticks and timer refreshes left out
    by_id = {x["id"]: x for x in lanes}
    # one pass: each lane's newest console row (the later row wins). argv_for takes a list for any argument: such a row is no lane's
    acted = {r["args"]["lane"]: r for r in rows if r.get("event") == "console" and isinstance((r.get("args") or {}).get("lane"), str)}
    live = live_lines(ROOT) if ROOT else {}
    for row in st["lanes"]:
        x = by_id[row["lane"]]
        if row["lane"] in live:
            row["live"] = live[row["lane"]]
        cur = x["steps"][x["cursor"]] if x["cursor"] < len(x["steps"]) else None
        sent = [r for r in rows if r.get("event") == "queue" and r.get("lane") == x["id"] and r.get("state") == "sent"]
        cost = [r for r in rows if r.get("event") == "cost" and r.get("task") == x["id"]]
        u, windows = usage.get(x["id"]), sent_windows(rows, x["id"])
        batches = dict((u or {}).get("batches", {}))
        for r in cost:  # a worker's session cost goes to the batch it was sent on
            if b := batch_of(windows, r.get("ts", "")):
                batches[b] = round(batches.get(b, 0.0) + float(r.get("usd") or 0), 2)
        mine = [r for r in rows if r.get("lane") == x["id"] or r.get("task") == x["id"]]
        started = time.mktime(time.strptime(sent[-1]["ts"], "%Y-%m-%dT%H:%M:%S")) if sent and cur and cur["state"] not in ("queued", "blocked") else None
        last, ct = commit(x["worktree"]) if Path(x["worktree"]).is_dir() else ("", 0)
        if x.get("kind") == "external" and row["state"] == "queued":  # no worker of ours: its own commits say whether it works
            row["state"] = "held" if x.get("hold") else "working" if ct and now - ct <= WORKING_S else "idle"  # a held lane's tree may be another lane's
        if x.get("kind") == "external" and x.get("no_session") and row["state"] in ("queued", "idle", "working"):  # #6500: nobody is on it
            row["state"], row["no_session"] = "no-session", x["no_session"]
        if Path(x["worktree"]).is_dir():
            pr = progress(x["worktree"], "" if x.get("kind") == "external" else (cur or {}).get("step", ""), x["id"])
            if x.get("kind") == "external" and pr.get("step"):
                row["step"] = f"Step {pr['step']}"  # its own newest commit says where it is (the queue's step is the batch's name)
            row["progress"] = pr
            if x.get("kind") == "external":  # commits waiting since its last landing, and the head Land now hands to `done` (#6501)
                row["head"] = _git_text(x["worktree"], "rev-parse", "HEAD").strip()
                row["waiting"] = len(_git_at_head(x["worktree"], "rev-list", "origin/integration..HEAD", salt=(st.get("last_land_git") or {}).get("sha", "")).split())
        if a := running.get(x["id"]):  # what its check or review is doing now, and since when
            row["activity"] = {"kind": a["kind"], "now": a["now"], "started": a["started"], "done": len(a["rungs"])}
            base, tip = str(a.get("key", "")).partition(" ")[2].split("..")[0], (st.get("last_land_git") or {}).get("sha", "")
            if a["kind"] == "check" and base and tip and not tip.startswith(base):  # another batch landed under it (manager 2026-11-02)
                row["activity"]["base_moved"] = True
        shown = steps_on_origin(x, (st.get("last_land_git") or {}).get("sha", ""))
        if row["state"] == "done" and cur is None and shown and shown[-1]["state"] != "landed":  # a lane through its steps reads `done` (review 96)
            row["state"] = NOT_LANDED  # the lane is through its steps; the last one is not on origin/integration
        did = acted.get(x["id"])
        # builder-console.actions.beside-what-they-act-on: the lane's newest action and how it ended, shown beside its buttons
        row["last_action"] = {**{k: did.get(k) for k in ("verb", "state", "ok", "rc", "ts")}, "detail": (str(did.get("detail") or "").strip().splitlines() or [""])[-1][:200]} if did else None
        row.update(  # #6467: why the lane waits, in a line, and the batches queued behind its cursor
            why=("paused" if x.get("paused") else "held" if x.get("hold") else "finished" if cur is None
                 else "done, waiting for the check" if cur["state"] == "done" and not cur.get("why", "").strip()  # #6504: mid-lane, never the finished-lane label
                 else f"{cur['state']}: {cur['why'].strip().splitlines()[0][:160]}" if cur.get("why", "").strip() else cur["state"]),
            queued=[{"step": q["step"], "state": q["state"], "issues": q.get("issues", [])} for q in x["steps"][x["cursor"] + 1:]],
            worktree=x["worktree"], title=_title(cur["brief"]) if cur else "", brief_text=_head(cur["brief"]) if cur else "",
            commit_ts=time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(ct)) if ct else "",
            steps=shown, landed_n=sum(1 for s in shown if s["state"] == "landed"), not_landed_n=sum(1 for s in shown if s["state"] == NOT_LANDED),
            elapsed_s=int(now - started) if started else None,
            usd=round(sum(float(r.get("usd") or 0) for r in cost) + (u or {}).get("usd", 0.0), 2),
            turns=((u or {}).get("turns") or 0) + sum(int(r.get("turns") or 0) for r in cost) or None,
            batches=batches, batch_usd=batches.get(cur["step"]) if cur else None,
            last_commit=last,
            doing=(mine[-1].get("state") or mine[-1].get("event", "")) + (f": {str(mine[-1].get('detail', ''))[:160]}" if mine and mine[-1].get("detail") else "") if mine else "")
    return st


PRICES: dict = {}  # [spend].prices {model key: [in, out] USD per million tokens}, read by main
PROJECTS = Path.home() / ".claude" / "projects"
_USAGE: dict = {}  # transcript path -> ((mtime, size, day), {msg id: (local day, model, usage)})


def _usage_rows(f: Path, day: str) -> dict:
    """One transcript's assistant messages by id (a message's content blocks repeat its usage: counted once); cached per mtime."""
    st = f.stat()
    key = (st.st_mtime, st.st_size, day)
    if (hit := _USAGE.get(str(f))) and hit[0] == key:
        return hit[1]
    out = {}
    with f.open(errors="replace") as fh:
        for line in fh:
            if '"usage"' not in line:
                continue
            try:
                r = json.loads(line)
                m = r["message"]
                ts = time.strftime("%Y-%m-%d", time.localtime(calendar.timegm(time.strptime(r["timestamp"][:19], "%Y-%m-%dT%H:%M:%S"))))  # the stamp is UTC
            except (ValueError, KeyError, TypeError):
                continue
            if ts == day and m.get("id"):
                local = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(calendar.timegm(time.strptime(r["timestamp"][:19], "%Y-%m-%dT%H:%M:%S"))))
                out[m["id"]] = (m.get("model", ""), m.get("usage") or {}, local)
    _USAGE[str(f)] = (key, out)
    return out


def batch_of(windows: list[tuple], ts: str) -> str:
    """The step a spend at `ts` belongs to: the lane's last `sent` row at or before it (#6503). windows = [(ts, step)] sorted."""
    return next((step for w, step in reversed(windows) if w <= ts), "")


def sent_windows(rows: list[dict], lane_id: str) -> list[tuple]:
    return sorted((r["ts"], r.get("step", "")) for r in rows if r.get("event") == "queue" and r.get("lane") == lane_id and r.get("state") == "sent")


def lane_usage(lanes: list[dict], day: str = "", base: Path | None = None, prices: dict | None = None, rows: list[dict] | None = None) -> list[dict]:
    """Per external lane (owner 2026-11-02 'Lane usage today'): today's tokens in/out and turns from its Claude Code session
    transcripts (~/.claude/projects/<worktree, non-alphanumerics as '-'>/**/*.jsonl), and the API-equivalent USD (on Max, not
    billed): cache reads at 0.1x and cache writes at 1.25x the input price. One row per worktree; held lanes are left out."""
    day = day or time.strftime("%Y-%m-%d")
    base = base or PROJECTS
    prices = PRICES if prices is None else prices
    out, seen = [], set()
    for x in lanes:
        if x.get("kind") != "external" or x.get("hold") or x["worktree"] in seen:
            continue
        seen.add(x["worktree"])
        d = base / re.sub(r"[^A-Za-z0-9]", "-", x["worktree"])
        msgs = {}
        for f in sorted(d.rglob("*.jsonl")) if d.is_dir() else []:
            try:
                msgs.update(_usage_rows(f, day))
            except OSError:
                continue
        t = {"in": 0, "cache_write": 0, "cache_read": 0, "out": 0}
        usd, batches, windows = 0.0, {}, sent_windows(rows or [], x["id"])
        for model, u, ts in msgs.values():
            i, cw, cr, o = (int(u.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"))
            t["in"] += i; t["cache_write"] += cw; t["cache_read"] += cr; t["out"] += o  # noqa: E702
            p = next((v for k, v in prices.items() if k in model), None)
            if p:
                one = (i + 1.25 * cw + 0.1 * cr) * p[0] / 1e6 + o * p[1] / 1e6
                usd += one
                if b := batch_of(windows, ts):  # #6503: the batch this message was spent on
                    batches[b] = round(batches.get(b, 0.0) + one, 2)
        out.append({"lane": x["id"], "turns": len(msgs), "tokens_in": t["in"] + t["cache_write"] + t["cache_read"], "tokens_out": t["out"],
                    **t, "usd": round(usd, 2), "batches": batches})
    return out


SECTIONS = ("In order", "Then", "Parked")  # Then: an older file; the owner's list is In order + Parked
NOT_LANDED = "done, not landed yet"  # closed or finished, but its commit is not on origin/<land branch> (owner 2026-11-03: 'landed' means on origin/integration only)
RANK = ("open", "in progress", "built, waiting to land", NOT_LANDED, "landed", "released")


def _cited(log: str) -> list[tuple[str, str, int]]:
    """(sha, kind, issue) for every `Fixes|Closes|Part of #N` line of a `git log --format=%x1e%H%x00%B` text."""
    from fichero_builder.landed import ISSUE_LINES
    out = []
    for rec in log.split("\x1e"):
        sha, _, body = rec.partition("\x00")
        out += [(sha.strip(), m.group(1).lower(), int(m.group(2))) for m in ISSUE_LINES.finditer(body)]
    return out


BUILT_IN = re.compile(r"^Built in ([0-9a-f]{7,40}) ", re.M)  # the first line of a reconcile's close comment (issue_reconcile.built_in)


def statuses(open_ns: set, closed_ns: set, branches: dict, landing_log: str, unreleased: set, built_in: dict | None = None) -> dict:
    """{issue: (status, where)}. `branches`: {lane: its unlanded log text}; `landing_log`: the land branch's log;
    `unreleased`: the land branch's shas not on main. A closed issue is landed when its Fixes commit is in the land branch's log, released
    when that commit is on main. With no Fixes commit, a lane's unlanded commit citing it keeps it "done, not landed yet"; else it is landed
    at the land branch's latest commit citing it anyhow (a `(#N)` subject, a `Part of`), or at the commit its close comment names
    (`built_in`: {issue: the sha of its `Built in <sha>` line}) when that commit is in the land branch's log (2026-11-27: the train work
    landed citing the umbrella #6589, so its closed step issues read not landed forever). Nothing on the land branch: not landed."""
    landing = {n: sha for sha, kind, n in _cited(landing_log) if kind in ("fixes", "closes")}
    mentioned: dict = {}
    shas = []
    for rec in landing_log.split("\x1e"):
        sha, _, body = rec.partition("\x00")
        shas.append(sha.strip())
        for n in {int(x) for x in re.findall(r"#(\d+)\b", body)}:
            mentioned.setdefault(n, sha.strip())  # the log is newest first: the latest mention
    built: dict = {}
    for lane, log in branches.items():
        for sha, kind, n in _cited(log):
            st = "built, waiting to land" if kind in ("fixes", "closes") else "in progress" if kind == "part of" else None
            if st and (n not in built or RANK.index(st) > RANK.index(built[n][0])):
                built[n] = (st, f"{lane} {sha[:9]}")
    out = {}
    for n in open_ns:
        out[n] = built.get(n, ("open", ""))
    for n in closed_ns:
        sha = landing.get(n, "")
        if not sha and n in built:  # a lane still holds its commit: not on origin yet
            out[n] = (NOT_LANDED, built[n][1])
            continue
        said = (built_in or {}).get(n, "")
        sha = sha or mentioned.get(n, "") or next((s for s in shas if said and s.startswith(said)), "")
        if not sha:
            out[n] = (NOT_LANDED, "")  # owner 2026-11-03: landed means a commit on the land branch
            continue
        out[n] = ("released" if sha not in unreleased else "landed", sha[:9])
    return out


_ON_ORIGIN: dict = {}  # (worktree, head, tip) -> bool


def on_origin(worktree: str, head: str, tip: str) -> bool:
    """`head` is an ancestor of origin/<land branch> (`tip` is its sha, the cache key): the only meaning of 'landed' on the console."""
    if not head or not tip:
        return False
    key = (worktree, head, tip)
    if key not in _ON_ORIGIN:
        g = ["git", "-c", "safe.directory=*", "-C", worktree, "merge-base", "--is-ancestor", head]
        r = subprocess.run([*g, tip], capture_output=True)
        if r.returncode == 128:  # the tip is unknown in that tree (its own clone): its own origin ref, as fresh as its last fetch
            r = subprocess.run([*g, "origin/integration"], capture_output=True)
        _ON_ORIGIN[key] = r.returncode == 0
    return _ON_ORIGIN[key]


NO_ISSUE = "no issue"  # a build-order step no issue is placed on: nothing says whether it is built (2026-11-27: Builder 11.9 read done)


FOREIGN_TITLE = re.compile(r"^\s*([\w.-]+) Step \d+\.\d+\b")
SPEC_LINE = re.compile(r"^Spec:\s*(\S+?\.md)\b", re.M)


def own_steps(issue: dict, slug: str, spec: str) -> dict:
    """The issue as this milestone's plan should read it: a step another spec gave it (its title `<other> Step N.M`, or a `Spec:` line
    naming another spec file) is dropped, its `step:` label and its `Step:` body line both, so it sits on no step of this spec rather than
    on the one of the same number (2026-11-27: agent-profiles Step 1.5, #6626, sat on Builder's own Step 1.5)."""
    t, sp = FOREIGN_TITLE.match(issue.get("title") or ""), SPEC_LINE.search(issue.get("body") or "")
    if not ((t and t.group(1) != slug) or (sp and not sp.group(1).endswith(spec))):
        return issue
    return {**issue, "labels": [lb for lb in issue.get("labels") or [] if not str(lb.get("name", "") if isinstance(lb, dict) else lb).startswith("step:")],
            "body": re.sub(r"^Step:?\s+\d+\.\d+.*$", "", issue.get("body") or "", flags=re.M)}


PART_RANK = ("landed", "queued", "blocked")  # a split step's parts, least to most advanced; any other state (sent, running...) outranks them


def live_by_step(steps: list[dict]) -> dict[str, str]:
    """The queue's step states keyed by the spec's step number: the parts of a split step (`2.1.p1`, `2.1.p2`, queue.py split_big) fold into
    `2.1`, which takes the most advanced part's state (a part still to do outranks the landed ones)."""
    out: dict[str, str] = {}
    for s in steps:
        k, st = s["step"].rsplit(".p", 1)[0] if re.search(r"\.p\d+$", s["step"]) else s["step"], s["state"]
        rank = lambda x: PART_RANK.index(x) if x in PART_RANK else len(PART_RANK)  # noqa: E731
        if k not in out or rank(st) > rank(out[k]):
            out[k] = st
    return out


def step_state(finished: bool, live: str | None, is_next: bool, low: str, has_issues: bool = True) -> str:
    """A milestone step's state on the console: `finished` = no open issue left in it; `live` = its queue step's state; `low` = the
    lowest status of its issues. A finished step whose issues are not all landed is `done, not landed yet` (owner 2026-11-03); a step
    with no issue at all, open or closed, is `no issue`, never `done`, unless its queue step is live."""
    if not has_issues and live in (None, "queued", "landed"):
        return NO_ISSUE
    finished = finished and has_issues  # with no issue, a live queue step says what it is doing
    state = ("done" if finished else "running" if live not in (None, "queued", "landed", "blocked")
             else "question" if live == "blocked" else "next" if is_next else "waiting")
    if state == "done" and low and RANK.index(low) < RANK.index("landed"):
        return NOT_LANDED  # the lane finished it; its commit is not on origin/integration yet
    return state


def steps_on_origin(lane: dict, tip: str) -> list[dict]:
    """The lane's steps for the console: a step whose queue state is `landed` shows `landed` only when its head is on origin/integration,
    else `done, not landed yet` (a not-pushed run, or origin not fetched); the rest keep their state."""
    out = []
    for s in lane["steps"]:
        state = s["state"]
        if state == "landed" and not on_origin(lane["worktree"], s.get("head", ""), tip):
            state = NOT_LANDED
        out.append({"step": s["step"], "state": state, "issues": s["issues"], "parts": s["issues"], "session": s.get("session", ""), "why": s["why"][:300]})
    return out


def _git_text(repo: str, *args: str) -> str:
    r = subprocess.run(["git", "-c", "safe.directory=*", "-C", repo, *args], capture_output=True, text=True, timeout=120)
    return r.stdout if r.returncode == 0 else ""


def git_reads(root, lanes: list[dict], branch: str) -> tuple[dict, str, set]:
    """The unlanded log of every lane's worktree, the land branch's log (90 days) and its shas not on main."""
    main = client.release_branch(root)  # "" = no release branch: nothing is unreleased
    _git_text(str(root), "fetch", "-q", "origin", branch, *([main] if main else []))
    fmt = "--format=%x1e%H%x00%B"
    branches = {x["id"]: _git_text(x["worktree"], "log", fmt, f"origin/{branch}..HEAD") for x in lanes if Path(x["worktree"]).is_dir()}
    # the landing queue: every branch worktree of the repo (land-*, lanes started by hand) with unlanded commits.
    # ponytail: commits of the last 7 days only, so the hundreds of stale branches from before the history rewrite never count
    for block in _git_text(str(root), "worktree", "list", "--porcelain").strip().split("\n\n"):
        f = dict((ln.split(" ", 1) + [""])[:2] for ln in block.splitlines())
        name = f.get("branch", "").removeprefix("refs/heads/")
        if name and name not in (branch, main) and name not in branches:
            if log := _git_text(f["worktree"], "log", fmt, "--since=7.days", f"origin/{branch}..HEAD"):
                branches[name] = log
    landing = _git_text(str(root), "log", fmt, "--since=90.days", f"origin/{branch}")
    unreleased = set(_git_text(str(root), "rev-list", f"origin/{main}..origin/{branch}").split()) if main else set()
    return branches, landing, unreleased


def milestones(root, gh: str = "gh", lanes: list[dict] | None = None, reads=None, closed=None) -> dict:
    """The build-order list by section, each milestone's open/closed counts (one gh call), and for an In order one with a
    spec its steps from the `builder milestone` plan (done / running / next / waiting) and questions, and its open issues
    with labels and the step that names them. Read through gh only here: the console serves the cached copy."""
    from fichero_builder import milestone as ms
    from fichero_builder import triage

    text = (Path(root) / triage.BUILD_ORDER).read_text()
    r = subprocess.run([gh, "api", "repos/{owner}/{repo}/milestones?state=all&per_page=100", "--paginate"], capture_output=True, text=True,
                       timeout=120, cwd=str(root))
    counts = {m["title"]: (m["open_issues"], m["closed_issues"]) for m in json.loads(r.stdout or "[]")} if r.returncode == 0 else {}
    held = {x["id"]: x for x in (lanes if lanes is not None else queue.load())}
    try:
        branch = tomllib.loads((Path(root) / "harness.toml").read_text()).get("land", {}).get("branch", "integration")
    except (OSError, ValueError):
        branch = "integration"
    branches, landing, unreleased = reads(root, list(held.values()), branch) if reads else git_reads(root, list(held.values()), branch)
    url = repo_url(root)  # builder-console.milestones.issue-links: "" with no origin remote, and then no link
    out = []
    for sec in SECTIONS:
        body = next((part.split("\n", 1)[1] for part in text.split("\n## ")[1:] if part.startswith(sec)), "")
        specs = dict(triage.ORDER_LINE.findall(body)) if sec == "In order" else {}
        for name in dict.fromkeys(re.findall(r"`([^`]+)`", body)):
            o, c = counts.get(name, (None, None))
            m = {"name": name, "section": sec, "open": o, "closed": c, "spec": specs.get(name, ""), "steps": [], "questions": [], "issues": [],
                 "lane": queue.slug(name) if queue.slug(name) in held else "", "owner": queue.external_owner(specs.get(name, ""), name) if specs.get(name) else ""}
            if sec == "In order" and m["spec"] and o:
                try:
                    issues = ms.list_issues(name, gh=gh, cwd=str(root))  # #6497: gh resolves the remote in the repo, wherever the console runs
                    shut = closed(name) if closed else _closed_issues(name, gh, cwd=str(root))
                    sp = Path(root) / triage.SPECS / m["spec"]
                    order, slug = ms.build_order(sp), ms.spec_slug(sp)
                    issues, shut = [own_steps(i, slug, m["spec"]) for i in issues], [own_steps(i, slug, m["spec"]) for i in shut]
                    planned = ms.plan(issues, order, slug)
                    every = ms.plan(issues + shut, order, slug)  # closed ones too: a step's status needs all its issues
                except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as e:
                    m["questions"] = [f"could not plan: {e}"]
                    out.append(m)
                    continue
                lane = held.get(m["lane"]) or {"steps": []}
                live = live_by_step(lane["steps"])
                open_steps = {c["step"]: c for c in planned["clusters"]}
                nxt = next((c["step"] for c in planned["clusters"] if not c["waits"] and live.get(c["step"]) in (None, "queued")), None)
                said = {i["number"]: m_.group(1) for i in shut for c in i.get("comments") or []
                        if (m_ := BUILT_IN.search(c.get("body", "") if isinstance(c, dict) else str(c)))}
                status = statuses({i["number"] for i in issues}, {i["number"] for i in shut}, branches, landing, unreleased, said)
                all_steps = {c["step"]: c for c in every["clusters"]}
                for st in order:
                    c = open_steps.get(st["number"])
                    ns = [i["number"] for i in all_steps[st["number"]]["issues"]] if st["number"] in all_steps else []
                    low = min((status[n][0] for n in ns), key=RANK.index, default="")
                    state = step_state(c is None, live.get(st["number"]), st["number"] == nxt, low, has_issues=bool(ns))
                    m["steps"].append({"step": st["number"], "title": st["title"], "state": state, "status": low,
                                       "issues": [i["number"] for i in c["issues"]] if c else []})
                m["questions"] = planned["questions"]
                m["issues"] = [{"number": i["number"], "title": i["title"], "labels": [lb.get("name", "") for lb in i.get("labels") or []],
                                "step": ms.step_of(i, slug) or "", "status": status[i["number"]][0], "where": status[i["number"]][1],
                                "url": f"{url}/issues/{i['number']}" if url else ""} for i in issues]
                m["counts"] = {k: sum(1 for v in status.values() if v[0] == k) for k in RANK}
                if not m["lane"]:  # a lane named otherwise holds it when its commits cite the milestone's issues
                    m["lane"] = next((w.split()[0] for st_, w in status.values() if st_ in RANK[1:3] and w.split()[0] in held), "")
                m["startable"] = not m["lane"] and not m["owner"] and any(x["status"] == "open" for x in m["steps"])
                m["held_by"] = f"owned by {m['owner']}" if m["owner"] else "Lane running" if m["lane"] else ("" if m["startable"] else "Built, waiting to land" if m["counts"]["built, waiting to land"] else "")
            out.append(m)
    stems = {Path(m["spec"]).stem for m in out if m["spec"]}
    out = [m for m in out if not (m["open"] is None and m["name"] in stems)]  # the spec's empty twin of a GitHub milestone: one row
    return {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "milestones": out, "gh_ok": r.returncode == 0, "repo": url}


def _closed_issues(name: str, gh: str, cwd=None) -> list[dict]:
    r = subprocess.run([gh, "issue", "list", "--milestone", name, "--state", "closed", "--limit", "500", "--json", "number,title,body,labels,comments"],
                       capture_output=True, text=True, timeout=120, cwd=cwd)
    return json.loads(r.stdout) if r.returncode == 0 else []


def _ts(t: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t)) if t else ""


def worktrees(root, git=_git_text) -> dict:
    """Every worktree of the owner's checkout and of the jail root: branch, last commit, dirty, landed (HEAD on origin/<land
    branch>), the sweep's grace deadline, and whether Clean up is offered (landed, clean, not a main tree, no lane in it)."""
    from fichero_builder import landed
    doc = tomllib.loads((Path(root) / "harness.toml").read_text())
    branch, grace = doc.get("land", {}).get("branch", "integration"), float(doc.get("land", {}).get("worktree_grace_hours", 36))
    workroot = doc.get("jail", {}).get("workroot", "")
    live = landed.live_worktrees()
    # #6505: other sessions' scratch checkouts (/private/tmp/claude-*/.../scratchpad/...) are not the owner's trees and cannot be cleaned from
    # here: only a tree beside the checkout (its parent folder) or under the workroot is listed. ponytail: a [land].worktree_dirs list if a third place turns up
    homes = tuple(os.path.realpath(p) + "/" for p in (str(Path(root).parent), workroot) if p)
    todo = []
    for repo, where in ((str(root), "checkout"), (f"{workroot}/root", "jail")) if workroot else ((str(root), "checkout"),):
        blocks = git(repo, "worktree", "list", "--porcelain").strip().split("\n\n")
        for k, block in enumerate(b for b in blocks if b.strip()):
            f = dict((ln.split(" ", 1) + [""])[:2] for ln in block.splitlines())
            if f.get("worktree") and Path(f["worktree"]).is_dir() and (os.path.realpath(f["worktree"]) + "/").startswith(homes):
                todo.append((repo, where, k, f))

    def one(item) -> dict:
        repo, where, k, f = item
        wt = f["worktree"]
        ct = int((git(wt, "log", "-1", "--format=%ct").strip() or "0"))
        dirty = bool(git(wt, "status", "--porcelain").strip())
        landed_ = bool(f.get("HEAD")) and subprocess.run(["git", "-c", "safe.directory=*", "-C", repo, "merge-base", "--is-ancestor", f["HEAD"], f"origin/{branch}"],
                                                         capture_output=True).returncode == 0
        return ({"path": wt, "where": where + (" (main tree)" if k == 0 else ""), "branch": f.get("branch", "").removeprefix("refs/heads/"),
                    "commit_ts": _ts(ct), "dirty": dirty, "landed": landed_, "grace_until": _ts(ct + grace * 3600) if k and ct else "",
                    "can_clean": k > 0 and landed_ and not dirty and os.path.realpath(wt) not in live and os.path.realpath(wt) != os.path.realpath(root)})
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=8) as pool:  # git status of ~35 trees one by one took 25 s
        out = list(pool.map(one, todo))
    return {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "trees": out}


_ROADMAP: dict = {}  # builder-console.roadmap.eta: the Roadmap page, worked out in the background at most hourly (gh takes ~40 s)
_ROADMAP_BUSY = threading.Lock()
ROADMAP_S = 3600


def roadmap_refresh() -> None:
    """One read of the issues and the page's data; the day's first one also writes an `eta` row (each group's 14-day median date),
    so the page can show how the estimate moved."""
    from fichero_builder import burn, eta
    try:
        today = time.strftime("%Y-%m-%d")
        rows = journal.read_cached()
        try:  # builder-console.roadmap.eta: each phase too, once roadmap.yaml can be read
            from fichero_builder import roadmap
            groups = roadmap.groups(roadmap.load(ROOT))
        except roadmap.Missing:
            groups = {}
        issues = eta.fetch(ROOT)
        v = eta.view(issues, today, rows, groups)
        v["flow"], v["burn"] = eta.flow(issues, today), burn.counts(issues, rows, today, queue.load())  # the per-milestone burn-down: open, closed this week, verdicts
        if not any(r.get("event") == "eta" and str(r.get("ts", ""))[:10] == today for r in rows):
            p50 = {g: e["14"]["p50"] for g, e in v["estimates"].items()}
            journal.append("eta", p50=p50, line=eta.line(v["estimates"], v["flow"]), burn=burn.line(v["burn"]))
            v["made"].append({"day": today, "p50": p50})
        _ROADMAP.update(at=time.time(), data=v, error="")
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as e:
        _ROADMAP.update(at=time.time(), error=str(e)[:300])
    finally:
        _ROADMAP_BUSY.release()


_LANDING: dict = {}  # a minute's cache of view B
_LANDING_BUSY = threading.Lock()  # one background landing read at a time
_TREES: dict = {}  # {"at": time, "data": ...}: a minute's cache; a console action (a Clean up) clears it


def worktrees_cached(root) -> dict:
    if not _TREES or time.time() - _TREES["at"] > 60:
        _TREES.update(at=time.time(), data=worktrees(root))
    return _TREES["data"]


STALE_HOURS = 6  # the longest check or build is well under this (a build is about 6 min, a full check under an hour)


def activity(rows: list[dict]) -> dict:
    """View A: each check, review, build and landing from its `activity` rows: running (a start with no end) with its rungs
    so far and the rung now, and the last finished ones."""
    seen: dict = {}
    for r in rows:
        if r.get("event") != "activity":
            continue
        k = (r.get("kind"), r.get("key"))
        if r.get("state") == "start" or k not in seen:
            seen[k] = {"kind": r.get("kind"), "key": r.get("key"), "lane": r.get("lane", ""), "started": r["ts"], "rungs": [], "now": "", "ended": None, "ok": None}
        a = seen[k]
        if r.get("state") == "rung-start":
            a["now"] = r.get("rung", "")
        elif r.get("state") == "rung":
            a["rungs"].append({"rung": r.get("rung"), "ok": r.get("ok"), "not_run": bool(r.get("not_run")), "seconds": r.get("seconds")})
            a["now"] = ""
        elif r.get("state") == "end":
            a.update(ended=r["ts"], ok=r.get("ok"), failed=r.get("failed", ""), groups=r.get("groups"))
    items = list(seen.values())
    for a in items:  # a start with no end after STALE_HOURS is a process that died: shown as abandoned, never as running
        if not a["ended"] and time.time() - time.mktime(time.strptime(a["started"][:19].replace(" ", "T"), "%Y-%m-%dT%H:%M:%S")) > STALE_HOURS * 3600:
            a.update(ended=a["started"], ok=False, failed="no end row: the process died")
    times: dict = {}  # speed item 1: each rung's usual time, so a running one reads "usually 4 min"
    for a in items:
        for r in a["rungs"]:
            if r.get("seconds") is not None:
                times.setdefault(r["rung"], []).append(float(r["seconds"]))
    medians = {k: round(statistics.median(v)) for k, v in times.items()}
    for a in items:
        a["usual"] = medians.get(a["now"]) if a["now"] else None
    return {"running": [a for a in items if not a["ended"]], "recent": [a for a in reversed(items) if a["ended"]][:15], "medians": medians}


def landing(root, lanes: list[dict], branch: str = "integration") -> dict:
    """View B: every branch with commits not on origin/<branch>: the queue lanes' trees and the repo's branch worktrees with
    commits of the last 7 days; head, commits, files, the Fixes issues, and the stage the queue gives it."""
    srcs = [(x["id"], x["worktree"], x) for x in lanes if Path(x["worktree"]).is_dir()]
    seen = {os.path.realpath(w) for _n, w, _x in srcs}
    release = client.release_branch(root)
    for block in _git_text(str(root), "worktree", "list", "--porcelain").strip().split("\n\n"):
        f = dict((ln.split(" ", 1) + [""])[:2] for ln in block.splitlines())
        name = f.get("branch", "").removeprefix("refs/heads/")
        if name and name not in (branch, release) and f.get("worktree") and os.path.realpath(f["worktree"]) not in seen:
            srcs.append((name, f["worktree"], None))
    stage_of = {"queued": "waiting", "sent": "building", "done": "waiting for the check", "checking": "checking", "reviewing": "reviewing",
                "blocked": "question", "landed": "landed"}
    out = []

    def reads(src):  # ponytail: 8 at once; a per-tree cache keyed on its HEAD is the next step if this is still slow
        _n, wt, lane = src
        log = _git_text(wt, "log", "--format=%x1e%H%x00%B", *([] if lane else ["--since=7.days"]), f"origin/{branch}..HEAD")
        return log, (_git_text(wt, "diff", "--name-only", f"origin/{branch}...HEAD") if log.strip() else "")
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=8) as pool:
        got = list(pool.map(reads, srcs))
    for (name, wt, lane), (log, diff) in zip(srcs, got):
        if not log.strip():
            continue
        cited = _cited(log)
        files = len([x for x in diff.splitlines() if x])
        cur = lane["steps"][min(lane["cursor"], len(lane["steps"]) - 1)] if lane and lane["steps"] else None
        out.append({"name": name, "worktree": wt, "head": log.split("\x1e")[1].split("\x00")[0][:9] if "\x1e" in log else "",
                    "commits": log.count("\x1e"), "files": files, "fixes": sorted({n for _s, k, n in cited if k in ("fixes", "closes")}),
                    "stage": stage_of.get(cur["state"], cur["state"]) if cur else "waiting",
                    "batch": f"batch {min(lane['cursor'] + 1, len(lane['steps']))} of {len(lane['steps'])}" if lane and lane["steps"] else ""})
    return {"ts": _ts(time.time()), "branches": out}


def repo_url(root) -> str:
    u = _git_text(str(root), "remote", "get-url", "origin").strip()
    m = re.search(r"github\.com[:/](.+?)(?:\.git)?$", u)
    return f"https://github.com/{m.group(1)}" if m else ""


def issues_today(rows: list[dict], url: str = "", today: str = "") -> list[dict]:
    """View C: what the harness did to GitHub today: the landings' issue lines, ask-owner answers, failed asks."""
    today = today or time.strftime("%Y-%m-%d")
    out = []
    for r in rows:
        if not str(r.get("ts", "")).startswith(today):
            continue
        what = ""
        if r.get("event") == "landed" and r.get("step") == "issues" and r.get("ok"):
            what = str(r.get("detail", ""))
        elif r.get("event") == "alert-answer" and r.get("action") == "ask-owner" and r.get("ok"):
            what = f"asked the owner (needs-your-decision) for {r.get('id')}"
        elif r.get("event") == "queue" and r.get("state") in ("ask-failed", "issue-open", "issue-reconcile"):
            what = f"{r.get('state')}: {r.get('detail', '')}"
        if what:
            out.append({"ts": r["ts"], "what": what, "links": [{"n": int(n), "url": f"{url}/issues/{n}" if url else ""} for n in re.findall(r"#(\d+)", what)]})
    return out


def _issue_of(n: int, gh: str, root) -> dict:
    r = subprocess.run([gh, "issue", "view", str(n), "--json", "title,body,milestone"], capture_output=True, text=True, timeout=60, cwd=str(root))
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else {}


CHECKED = (("window test", "not run", "window test written, not run"), ("window test", "not yet run", "window test written, not run"),
           ("unverified", "", "unverified"), ("window test", "", "window test"), ("app tests not run", "", "unit tests only"))


def _checked(bodies: list[str]) -> str:
    """How the batch said it was checked, from its commit bodies: the first CHECKED entry whose words all appear; else unit tests only."""
    text = "\n".join(bodies).lower()
    return next((label for a, b, label in CHECKED if a in text and b in text), "unit tests only")


def since_build(root, rows: list[dict], branch: str = "integration", gh: str = "gh", issue=None) -> dict:
    """#6524 (Release tab, 'Since your last build'): the issues the Fixes/Closes lines after the last green `build` row close, each with a line
    to try (the issue's 'Done looks like' line, else the Test line of the spec behaviour the commit's Behaviour trailer names) and how it was
    checked (CHECKED, from the commit bodies); 'Part of' commits as worked on, not closed. `issue` (n -> gh's {title, body, milestone}) is the seam."""
    builds = [r for r in rows if r.get("event") == "build" and r.get("ok") and r.get("sha")]
    if not builds:
        return {"build": None, "issues": [], "worked_on": []}
    b = builds[-1]
    log = _git_text(str(root), "log", "--format=%x1e%H%x00%B", f"{b['sha']}..origin/{branch}")
    bodies = {rec.partition("\x00")[0].strip(): rec.partition("\x00")[2] for rec in log.split("\x1e") if rec.strip()}
    # a `(Fixes #N)` at the end of a subject counts too (the branch's own commits say it there), unlike the landing's own-line rule
    cited = [(sha, m.group(1).lower(), int(m.group(2))) for sha, body in bodies.items() for m in re.finditer(r"(Fixes|Closes|Part of)\s*#(\d+)", body, re.I)]
    issue = issue or (lambda n: _issue_of(n, gh, root))
    url = repo_url(root)
    closed = sorted({n for _s, k, n in cited if k in ("fixes", "closes")})
    worked = sorted({n for _s, k, n in cited if k not in ("fixes", "closes")} - set(closed))

    def one(n: int) -> dict:
        mine = [bodies[sha] for sha, _k, nn in cited if nn == n and sha in bodies]
        info = issue(n) or {}
        done = next((ln.split(":", 1)[1].strip() for ln in (info.get("body") or "").splitlines() if ln.lower().lstrip("*- ").startswith("done looks like")), "")
        if not done and (beh := next((m.group(1) for body in mine if (m := re.search(r"(?m)^Behaviour:\s*`?([a-z][\w.-]+\.[\w.-]+)", body))), "")):
            line = _git_text(str(root), "grep", "-h", "-F", f"`{beh}`", f"origin/{branch}", "--", "docs/contributor_manual/specs")
            done = f"Test {m.group(1)}" if (m := re.search(r"Tests? `([^`]+)`", line)) else ""
        return {"number": n, "url": f"{url}/issues/{n}" if url else "", "title": info.get("title") or (mine[0].strip().splitlines()[0] if mine else ""), "try": done,
                "checked": _checked(mine), "milestone": (info.get("milestone") or {}).get("title", "") if isinstance(info.get("milestone"), dict) else ""}
    return {"build": {"sha": b["sha"][:9], "ts": b.get("ts", "")}, "issues": [one(n) for n in closed], "worked_on": [one(n) for n in worked]}


def release(root, branch: str = "integration", gh: str = "gh", pr=None, rows: list[dict] | None = None, issue=None) -> dict:
    """View D: the commits on origin/<branch> not on main, the last release tag, an open release PR (gh, on Refresh), and what
    landed since the last dev build (#6524)."""
    main = client.release_branch(root)  # "" = no release branch: no ahead count, no tag, no release PR
    log = _git_text(str(root), "log", "--format=%h %s", f"origin/{main}..origin/{branch}").splitlines() if main else []
    tag = _git_text(str(root), "describe", "--tags", "--abbrev=0", f"origin/{main}").strip() if main else ""
    if pr is None and not main:
        pr = []
    if pr is None:
        r = subprocess.run([gh, "pr", "list", "--base", main, "--head", branch, "--state", "open", "--json", "number,url,title"],
                           capture_output=True, text=True, timeout=60, cwd=str(root))
        pr = json.loads(r.stdout or "[]") if r.returncode == 0 else []
    return {"ts": _ts(time.time()), "ahead": len(log), "commits": log[:40], "tag": tag, "prs": pr,
            "since_build": since_build(root, journal.read_cached() if rows is None else rows, branch, gh, issue)}


_TILES: dict = {}


def _git_tiles(branch: str = "integration") -> dict:
    """{last_land_git: {sha, ts, subject}, closed_today_git: [n...]}: origin/<branch> itself, a minute's cache."""
    if _TILES and time.time() - _TILES["at"] < 60:
        return _TILES["data"]
    tip = _git_text(str(ROOT), "log", "-1", "--format=%H%x00%cI%x00%s", f"origin/{branch}").strip().split("\x00")
    today = _git_text(str(ROOT), "log", "--since=midnight", "--format=%x1e%H%x00%B", f"origin/{branch}")
    data = {"last_land_git": {"sha": tip[0], "ts": tip[1][:19], "subject": tip[2][:120]} if len(tip) == 3 else None,
            "closed_today_git": sorted({n for _s, k, n in _cited(today) if k in ("fixes", "closes")})}
    _TILES.update(at=time.time(), data=data)
    return data


_STATUS: dict = {"at": 0.0, "data": None}
_STATUS_LOCK = threading.Lock()
STATUS_TTL_S = 3.0


def status_light(rows: list[dict], lanes: list[dict], now: float | None = None) -> dict:
    """#8331: the answer while the full one (api_status: git, gh, tmux per lane) is still computing. One newest-first pass over the rows
    that stops when every lane's last landing, the last landing and the heartbeat are found; no subprocess, no worktree read. Per lane:
    state, step, why, age and last landing. `partial` says the rest is still loading."""
    now = now or time.time()
    want = {x["id"] for x in lanes}
    mine: dict = {}
    land = tick = None
    for r in reversed(rows):
        ev = r.get("event")
        if ev == "queue" and r.get("state") == "landed":
            land = land or r
            if r.get("lane") in want:
                mine.setdefault(r["lane"], r)
        elif ev == "loop" and r.get("state") == "tick":
            tick = tick or r
        if land and tick and len(mine) == len(want):
            break
    out = []
    for x in lanes:
        cur = x["steps"][x["cursor"]] if x["cursor"] < len(x["steps"]) else None
        why = (cur or {}).get("why", "").strip().splitlines()
        m = mine.get(x["id"])
        age = int(now - cur["entered_at"]) if cur and cur.get("entered_at") else None
        out.append({"lane": x["id"], "kind": x.get("kind", "worker"), "paused": bool(x.get("paused")), "done": cur is None,
                    "step": cur["step"] if cur else "-", "state": cur["state"] if cur else "done",
                    "why": "paused" if x.get("paused") else "finished" if cur is None else f"{cur['state']}: {why[0][:160]}" if why else cur["state"],
                    "age_s": age, "elapsed_s": age,
                    "last_landed": {"ts": m["ts"], "step": m.get("step", "")} if m else None,
                    "steps": [], "queued": [], "last_action": None, "worktree": x.get("worktree", ""), "title": "", "usd": 0})
    return {"partial": True, "lanes": out, "last_land": {"ts": land["ts"], "lane": land.get("lane"), "step": land.get("step", "")} if land else None,
            "heartbeat": tick["ts"] if tick else None, "console": [], "events": [], "lock_waits": [], "lane_usage": [], "machines": MACHINES,
            "loop_lanes": LOOP_LANES, "alerts": {"count": 0, "owner_count": 0}, "open_alerts": [], "tip": [], "loop_on": bool(tick) and now - _secs(tick["ts"]) <= LOOP_STALE_S,
            "spend_today_usd": 0, "last_check": None, "last_review": None, "last_land_git": None, "closed_today_git": [], "lanes_note": f"{len(lanes)} lane(s), loading the rest"}


def _status_recompute() -> dict:
    data = api_status(rows_of(ROOT), queue.load())
    _STATUS.update(data=data, at=time.time())
    return data


def _status_background() -> None:
    try:  # the caller took _STATUS_LOCK without waiting; this thread gives it back
        _status_recompute()
    except Exception as e:  # noqa: BLE001 - a row, never a dead thread; the last answer keeps being served
        journal.append("console", who="status", verb="recompute", state="ended", ok=False, rc=1, detail=str(e)[-500:])
    finally:
        _STATUS_LOCK.release()


def status_cached() -> dict:
    """#6498, #6589 (owner 2026-12-01: the page took 14 s to over 90 s at load 57): one compute serves STATUS_TTL_S. Once an answer exists a
    request never waits for a recompute: past the TTL it gets the last answer with `status_age_s` and one background thread recomputes
    (stale-while-revalidate). The first-ever request gets `status_light` (#8331): no request waits for a compute."""
    d = _STATUS["data"]
    if d is None:  # #8331: the first-ever request gets the light answer at once; the full one is computed in the background
        if _STATUS_LOCK.acquire(blocking=False):
            try:
                threading.Thread(target=_status_background, daemon=True).start()
            except BaseException:
                _STATUS_LOCK.release()
                raise
        return status_light(rows_of(ROOT), queue.load())
    age = time.time() - _STATUS["at"]
    if age <= STATUS_TTL_S:
        return d
    if _STATUS_LOCK.acquire(blocking=False):  # one recompute in flight; a request that finds the lock taken just serves the stale answer
        try:
            threading.Thread(target=_status_background, daemon=True).start()
        except BaseException:  # a thread that never started never releases the lock
            _STATUS_LOCK.release()
            raise
    return {**d, "status_age_s": round(age, 1)}


def _cache() -> Path:
    return journal.STATE / "console-milestones.json"


def refresh(who: str) -> threading.Thread:
    """Recompute the milestones cache in a thread; a console row each way."""
    journal.append("console", who=who, verb="refresh", state="started")

    def go():
        try:
            data = milestones(ROOT)
            _cache().write_text(json.dumps(data))
            (journal.STATE / "console-release.json").write_text(json.dumps(release(ROOT)))
            _TREES.update(at=time.time(), data=worktrees(ROOT))  # #6505: a page open never waits the 30 s of a cold worktree read
            journal.append("console", who=who, verb="refresh", state="ended", ok=True, rc=0, detail=f"{len(data['milestones'])} milestones")
        except Exception as e:  # noqa: BLE001 - a row, never a dead thread
            journal.append("console", who=who, verb="refresh", state="ended", ok=False, rc=1, detail=str(e)[-500:])
    t = threading.Thread(target=go, daemon=True)
    t.start()
    return t


def review_verdict(item_id: str, status, note, who: str) -> dict:
    """One verdict on a review item, for the page's POST and the MCP tool: `review_page.set_item`, and one `console` row
    `review <id> <status>`; a refused one is a row too, then the ValueError."""
    try:
        item = review_page.set_item(item_id, status, note)
    except ValueError as e:
        journal.append("console", who=who, verb=f"review {item_id} {status}", ok=False, state="refused", detail=str(e))
        raise
    journal.append("console", who=who, verb=f"review {item_id} {item['status']}", ok=True, state="ended", rc=0, detail=item.get("note", "")[-500:])
    return item


def _json(h, code: int, body) -> None:
    b = json.dumps(body, default=str).encode()
    h.send_response(code)
    h.send_header("Content-Type", "application/json")
    h.send_header("Content-Length", str(len(b)))
    h.end_headers()
    h.wfile.write(b)


class Handler(http.server.BaseHTTPRequestHandler):
    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].lower()
        if host in LOOPBACK:
            return True
        login = (self.headers.get("Tailscale-User-Login") or "").strip().lower()
        return (host in TAILNET_HOSTS and self.client_address[0] in ("127.0.0.1", "::1")  # through serve, never a direct peer
                and bool(TAILNET_OWNER[0]) and login == TAILNET_OWNER[0].lower())

    def do_GET(self):
        path = self.path.split("?")[0]
        if not self._host_ok():
            return _json(self, 403, {"error": "a loopback Host, or a [console].tailnet_hosts name for the tailnet owner, only"})
        if path in ("/", "/review"):  # /review is the same page opened on its Review tab
            b = PAGE.read_text().replace("__TOKEN__", TOKEN).replace("__TAB__", "review" if path == "/review" else "lanes").encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            return self.wfile.write(b)
        if path in ("/api/status", "/status.json"):
            return _json(self, 200, status_cached())
        if path == "/api/milestones":
            try:
                return _json(self, 200, json.loads(_cache().read_text()))
            except (OSError, ValueError):
                return _json(self, 200, {"ts": None, "milestones": []})
        if path == "/api/alerts":
            return _json(self, 200, alerts_view(rows_of(ROOT)))
        if path == "/api/progress":
            return _json(self, 200, progress_cached())
        if path == "/api/thread":
            return _json(self, 200, {"messages": thread()})
        if path == "/api/machines":
            return _json(self, 200, fleet.machines_now(ROOT))
        if path == "/api/now":
            return _json(self, 200, now_view(rows_of(ROOT), queue.load()))
        if path == "/api/activity":
            return _json(self, 200, activity(journal.read_cached()))
        if path == "/api/hotspots":  # the Hotspots panel reads latest.json (perf-sweep.output.table)
            try:
                return _json(self, 200, json.loads((journal.STATE / "perf" / "latest.json").read_text()))
            except (OSError, ValueError):
                return _json(self, 200, {"run": None, "top": [], "notes": []})
        if path == "/api/warnings":  # the Warnings table beside Hotspots (perf-sweep.warnings.ranked-list-and-issues)
            from fichero_builder import perf_warnings
            return _json(self, 200, perf_warnings.latest(journal.STATE))
        if path == "/api/landing":
            # 2026-11-28: 141 git calls, 21 s a request; worked out in the background, at most one at a time, every 60 s: a
            # request gets the last answer at once (the first one, `computing`)
            if (not _LANDING or time.time() - _LANDING["at"] > 60) and _LANDING_BUSY.acquire(blocking=False):
                def refresh():
                    try:
                        _LANDING.update(at=time.time(), data=landing(ROOT, queue.load()))
                    finally:
                        _LANDING_BUSY.release()
                threading.Thread(target=refresh, daemon=True).start()
            return _json(self, 200, _LANDING.get("data") or {"ts": None, "branches": [], "computing": True})
        if path == "/api/roadmap":  # builder-console.roadmap.eta
            if (not _ROADMAP or time.time() - _ROADMAP["at"] > ROADMAP_S) and _ROADMAP_BUSY.acquire(blocking=False):
                threading.Thread(target=roadmap_refresh, daemon=True).start()
            return _json(self, 200, _ROADMAP.get("data") or {"computing": True, "error": _ROADMAP.get("error", "")})
        if path == "/api/history":  # builder-console.history.all-time-index: the History page, from the index (?range=30|90|all)
            from urllib.parse import parse_qs, urlparse
            from fichero_builder import history
            rng = (parse_qs(urlparse(self.path).query).get("range") or ["30"])[0]
            try:
                return _json(self, 200, history.views(rng if rng in history.RANGES else "30"))
            except Exception as e:  # noqa: BLE001 - no duckdb, or no index yet
                return _json(self, 503, {"error": f"the history index is not ready: {e}"[:300]})
        if path == "/api/issues":
            return _json(self, 200, {"issues": issues_today(journal.read_cached(), repo_url(ROOT))})
        if path == "/api/release":
            try:
                return _json(self, 200, json.loads((journal.STATE / "console-release.json").read_text()))
            except (OSError, ValueError):
                return _json(self, 200, {"ts": None, "ahead": None, "commits": [], "tag": "", "prs": []})
        if path == "/api/deps":  # deps.console.panel
            from fichero_builder import deps_weekly
            return _json(self, 200, deps_weekly.panel())
        if path == "/api/worktrees":
            return _json(self, 200, worktrees_cached(ROOT))
        if path == "/api/review":
            try:
                return _json(self, 200, review_page.load())
            except ValueError as e:
                return _json(self, 500, {"error": str(e)})
        if path == "/api/builds":
            return _json(self, 200, {"builds": dev_builds(journal.read_cached())})
        if path.startswith("/download/"):
            return self._download(path.rsplit("/", 1)[-1])
        if path == "/api/events":
            return self._events()
        return _json(self, 404, {"error": "not found"})

    def _download(self, sha: str):
        """One dev DMG, streamed: only a path a green `build` row names (owner 2026-11-05: download the build on this Mac)."""
        try:
            if not re.fullmatch(r"[0-9a-f]{9,40}", sha):
                raise ValueError(f"{sha!r} is not a build sha")
            f = Path(_build_path(sha))
        except ValueError as e:
            return _json(self, 404, {"error": str(e)})
        self.send_response(200)
        self.send_header("Content-Type", "application/x-apple-diskimage")
        self.send_header("Content-Length", str(f.stat().st_size))
        self.send_header("Content-Disposition", f'attachment; filename="Fichero-dev-{sha[:9]}.dmg"')
        self.end_headers()
        with f.open("rb") as src:
            while chunk := src.read(1 << 20):
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    return None
        return None

    def _events(self):
        """Each new journal line as one SSE `data:` event; a comment line every 15 s keeps the stream open."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        p, pos, idle = journal.path(), journal.path().stat().st_size if journal.path().exists() else 0, 0
        try:
            while True:
                size = p.stat().st_size if p.exists() else 0
                if size < pos:
                    pos = 0  # rotated
                if size > pos:
                    with p.open("rb") as f:
                        f.seek(pos)
                        chunk = f.read(size - pos)
                    pos = size
                    for ln in chunk.decode(errors="replace").splitlines():
                        if ln.strip():
                            self.wfile.write(f"data: {ln}\n\n".encode())
                    self.wfile.flush()
                    idle = 0
                elif (idle := idle + 1) >= 15:
                    self.wfile.write(b": keep-alive\n\n")
                    self.wfile.flush()
                    idle = 0
                time.sleep(EVENT_POLL_S)
        except (BrokenPipeError, ConnectionResetError):
            return

    def do_POST(self):
        if not self._host_ok() or self.headers.get("X-Builder-Token") != TOKEN:
            journal.append("console", who="?", verb=self.path, ok=False, state="refused", detail="no token or a foreign Host")
            return _json(self, 403, {"error": "the console's token and a loopback Host are required"})
        if self.path.split("?")[0] == "/api/order":  # the owner's reorder: the body to a file, then the `order` verb
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                req = journal.STATE / f"order-request-{int(time.time())}.json"
                req.write_text(json.dumps({"order": [str(x) for x in body["order"]], "parked": [str(x) for x in body.get("parked", [])]}))
            except (ValueError, KeyError, TypeError):
                return _json(self, 400, {"error": "order needs {order: [...], parked: [...]}"})
            r = act("order", {"file": str(req)}, f"{getpass.getuser()}@console")
            r.pop("thread", None)
            return _json(self, 200 if r["ok"] else 400, r)
        if self.path.split("?")[0] == "/api/review":  # one verdict: a status and a note on one item
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                item_id, status, note = str(body["id"]), body.get("status"), body.get("note")
                if status is None and note is None:
                    raise KeyError("status")
            except (ValueError, KeyError, TypeError):
                return _json(self, 400, {"ok": False, "error": "review needs {id, status, note}"})
            try:
                item = review_verdict(item_id, status, note, f"{getpass.getuser()}@console")
            except ValueError as e:
                return _json(self, 404 if str(e).startswith("no review item") else 400, {"ok": False, "error": str(e)})
            return _json(self, 200, {"ok": True, "item": item})
        if self.path.split("?")[0] == "/api/message":  # the owner's message to the manager
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                line = message(body.get("text") if isinstance(body, dict) else None, f"{getpass.getuser()}@console")
            except ValueError as e:
                return _json(self, 400, {"ok": False, "error": str(e)})
            return _json(self, 200, {"ok": True, "message": line})
        if self.path.split("?")[0] == "/api/refresh":
            refresh(f"{getpass.getuser()}@console")
            return _json(self, 200, {"ok": True, "started": "refresh"})
        if self.path.split("?")[0] != "/api/action":
            return _json(self, 404, {"error": "not found"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        except ValueError:
            return _json(self, 400, {"error": "not JSON"})
        who = f"{getpass.getuser()}@console"
        r = act(str(body.get("verb", "")), body.get("args") or {}, who)
        r.pop("thread", None)
        return _json(self, 200 if r["ok"] else 400, r)

    def log_message(self, *a):
        pass


EVENT_POLL_S = 1.0
MACHINES: list = []  # [machines] names, read by main
LOOP_LANES = 1  # [loop].lanes, read by main: the page starts no more lanes than this


def _auto_refresh() -> None:
    """Milestones from GitHub again after each landing and every 15 minutes (owner 2026-11-02: 'read 1 h ago')."""
    seen = ""
    while True:
        try:
            cache = json.loads(_cache().read_text()) if _cache().exists() else {}
            land = next((r["ts"] for r in reversed(journal.read_cached()) if r.get("event") == "landed" and r.get("step") == "done"), "")
            old = not cache.get("ts") or time.time() - time.mktime(time.strptime(cache["ts"], "%Y-%m-%dT%H:%M:%S")) > 900
            if old or (land and land != seen and land > cache.get("ts", "")):
                seen = land
                refresh("console (auto)").join()
        except (OSError, ValueError):
            pass
        time.sleep(60)


def server(host: str, port: int) -> http.server.ThreadingHTTPServer:
    s = http.server.ThreadingHTTPServer((host, port), Handler)
    s.daemon_threads = True
    return s


def configure(root) -> None:
    """The checkout the verbs act on, and what its harness.toml gives the views; for the console and for `builder mcp`."""
    global ROOT
    global LOOP_LANES
    ROOT = Path(root)
    try:
        doc = tomllib.loads((ROOT / "harness.toml").read_text())
        LOOP_LANES = int(doc.get("loop", {}).get("lanes", 1))
        MACHINES[:] = sorted(doc.get("machines", {}))
        PRICES.update(doc.get("spend", {}).get("prices", {}))
        TAILNET_HOSTS[:] = [str(h).lower() for h in doc.get("console", {}).get("tailnet_hosts", [])]
        TAILNET_OWNER[0] = str(doc.get("console", {}).get("tailnet_owner", ""))
    except (OSError, ValueError):
        pass


HISTORY_S = 30  # the history index's incremental pass, this often


def _history_loop() -> None:
    """The history index kept current (owner 2026-11-28): this process is its one writer. A pass that fails is one row, then tried again."""
    from fichero_builder import history
    said = False
    while True:
        try:
            history.update(ROOT)
            said = False
        except Exception as e:  # noqa: BLE001 - the console goes on without history
            if not said:
                journal.append("console", who="-", verb="history", ok=False, state="failed", detail=str(e)[-300:])
                said = True
        time.sleep(HISTORY_S)


def main(a) -> int:
    configure(a.root)
    threading.Thread(target=_auto_refresh, daemon=True).start()
    threading.Thread(target=lambda: rows_of(ROOT), daemon=True).start()  # the journal parsed once now, so the first page is quick
    threading.Thread(target=_history_loop, daemon=True).start()
    srv = server("127.0.0.1", a.port)
    print(f"the builder console at http://127.0.0.1:{srv.server_address[1]}/ (Ctrl-C stops)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0
