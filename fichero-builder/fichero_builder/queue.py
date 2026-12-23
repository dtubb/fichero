"""`builder queue [add|run|pause|resume]`: one long-running worker per lane (a milestone), fed step by step, with no manager in
the loop (dev-workflows.tool.queue, Step 2.6; owner ruling 2026-11-01).

`<state>/queue.json` holds the lanes: id, worktree, cursor, seq, feed, paused, and the steps in build order (step, brief,
issues, waits, state, head, why, rounds, restarts). A step goes queued -> sent -> done -> checking -> reviewing -> landed, or
blocked with its question in `<state>/question-<lane>-<step>.txt`. The worker stays open after `DONE <sha>` (`builder run
--feed`, as the jail user, so it keeps what it has read); this owner-side loop sees its `step` row, runs rebase, patches,
fetch, check, review and the land gate (`work.after_run`), then `builder landed` (push only with --push), then sends the next
brief into the same session. Findings go back as a fix brief, two rounds, then blocked. A new session only when the worker
is gone or at its own 85 % handoff. Pause = idle with nothing sent; resume = send the next brief.
`run` feeds itself from the build order: while fewer than `lanes_n` lanes have steps left, it takes the next build-order
milestone no lane holds (`Procs.next_milestone`), so one command runs a spec to the end and then the next, until the order
is done or a lane blocks on a QUESTION or a cap. With one lane the chain runs inside the tick; with more, each lane's chain
runs in its own thread, so a lane waits only for the ladder lock (`work.after_run`), never for another lane's review."""
from __future__ import annotations

import hashlib
import importlib
import contextlib
import faulthandler
import json
import os
import pwd
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import statistics
import time
import traceback
import tomllib
from concurrent.futures import ThreadPoolExecutor
import types
from dataclasses import dataclass, fields
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Optional

from fichero_builder import done_range, loop_stop, waiting, lane_priority, stale, brief_tool, budget, burn, check_tool, ci, cli_worker, client, codemap, daily_lock, hosted_track, jail, journal, land_tool, lone, models, nightly, reexec_wait, remote_lane, rules_carry, safety, tip_watch, train, train_areas, train_files, try_run, watchdog, watcher, work, worker_cli, queue_after, queue_withdraw, area_trains, train_size, runner_wait, runner_prep, pieces
from fichero_builder.queue_merge import _merge_outside, claimed, needs_clean_up, snapshot

ROUNDS, RESTARTS = 2, 2
DISPATCH: list = [()]  # [loop].dispatch: external lanes the loop runs itself, as managed worker lanes (#6466); the verb sets it
APPROVED_PINNED: list = [{}]  # [loop.approved_pinned] {path: blob sha}: a maintainer lane's pinned diff of exactly these blobs is approved by itself (#6466)
DISK_FLOOR_GB: list = [0.0]  # [loop].disk_floor_gb: under this many free GB no new lane starts; 0 = off
DISK_THIN_GB: list = [8.0]  # [loop].disk_thin_gb: the bytes (in GB) asked of `tmutil thinlocalsnapshots` before a lane is held for disk
THINNED_AT: list = [0.0]  # when the loop last thinned local snapshots: at most once an hour
THIN_EPISODE: list = [False]  # a low-disk episode already thinned: set when it thins, cleared when a lane passes the floor
THIN_EVERY_S = 3600
PARKED: list = []  # the lanes whose worker a cap or a provider refusal parked in this tick: one alert for them all
DISK_HELD: list = []  # the lanes the floor held in this tick; `tick` turns them into one alert, and one more when the floor clears
STALE_H: list = [dict(stale.HOURS)]  # [loop].stale_hours.<state> over the defaults (builder-console.stale.acted-on)
SENT_H: list = [3.0]  # [loop].sent_hours: a sent step this old with no row of its own is one alert (retry, park)
SILENT_MIN: list = [30.0]  # [loop].silent_minutes: a sent step this old whose run log and pane have both been quiet this long has its run killed and restarts (0 = off)
MAX_ROUNDS: list = [3]  # [loop].max_rounds: fix rounds a step is sent in all, across sessions and retries; past it the step is blocked with every finding (#7168)
PER_STAGE: list = [False]  # [review].per_stage: a worker lane's steps wait `held` for one review of their build-order stage (local.speed.one-review-per-stage)
CLOSE_IDLE: list = [False]  # [loop].close_idle_sessions: an idle session is closed once its handoff is written (local.flow.idle-sessions-close, #6887)
IDLE_BLOCKED_S = 30 * 60  # a blocked step this old holds no session
BLOCKED_H: list = [4.0]  # [loop].blocked_hours: a blocked step this old is retried once in a fresh session, then parked (#6466)
_now = time.time  # the tests set the clock
TIP: list = [tip_watch.Cfg()]  # [tip]: the landed-tip watch (local.tip.watch-runs-everything); re-read at every tick
TIP_THREAD: list = [None]
TRAIN: list = [train.Cfg()]  # [train]: the merge train (local.train.*); re-read at every tick
AUTO_SEND_BACKS = 3  # an external lane's red check is sent back by the loop this many times a batch, then it is an alert
FIX = ("Step {step}: the {kind} did not pass. Fix it on this branch with new commit(s), under the same rules.\n\n{findings}\n\n"
       "When it is committed, end your turn with the exact line DONE <short sha of the branch head>.\n")
OWNER_PATH = re.compile(r"(?<![\w/])(?:~/[\w./-]+|/Users/(?!Shared/)[\w./-]+)")  # what a jail user cannot read; brief_preflight refuses it
BOUNDARY_HIT = re.compile(r"(?m)^\s*([0-9a-f]{7,40}) (\S.*?): pattern \d+$")
REWRITE = "rewrite that commit; a later commit does not clear it (history is pushed)"


TEST_PYTHON: list = [""]  # [check].python: the interpreter with pytest a worker runs its tests with (local.run.worker-knows-its-test-python)
CFG: dict = {"batch_max": 4, "session": "lane", "session_max_context": 0.70, "session_max_steps": 5, "small_builder": False}  # [queue]; small_builder: [models].small_builder is declared: batching and session keeping
PART_HEAD = re.compile(r"(?m)^## PART (\d+) \(((?:#\d+(?:, )?)+)\)$")  # a batch brief's part heading: the part number and its issues


def load_cfg(root) -> None:
    """`[queue]` of harness.toml into CFG. A bad value is a ValueError, never a default."""
    f = Path(root) / "harness.toml"
    q = tomllib.loads(f.read_text()).get("queue", {}) if f.is_file() else {}
    if unknown := sorted(set(q) - {"workers", "batch_max", "session", "session_max_context", "session_max_steps"}):
        raise ValueError(f"[queue] has no key {', '.join(unknown)}")
    cfg = {"batch_max": int(q.get("batch_max", 4)), "session": str(q.get("session", "lane")),
           "session_max_context": float(q.get("session_max_context", 0.70)), "session_max_steps": int(q.get("session_max_steps", 5))}
    if cfg["session"] not in ("lane", "step"):
        raise ValueError(f"[queue].session is {cfg['session']!r}: it is \"lane\" or \"step\"")
    if cfg["batch_max"] < 1 or cfg["session_max_steps"] < 1 or not 0 < cfg["session_max_context"] <= 1:
        raise ValueError(f"[queue] batch_max and session_max_steps are at least 1, session_max_context is in (0, 1]: {cfg}")
    CFG.update(cfg)
    toml = tomllib.loads(f.read_text()) if f.is_file() else {}
    TEST_PYTHON[0] = str(toml.get("check", {}).get("python") or "")
    PER_STAGE[0], CFG["small_builder"] = bool(toml.get("review", {}).get("per_stage", False)), models.SMALL_ROLE in toml.get("models", {})


def parts_of(text: str) -> dict[int, tuple[list[int], str]]:
    """A batch brief's parts: {number: (issues, text with its heading)}; empty for a brief that is not a batch."""
    heads = list(PART_HEAD.finditer(text))
    return {int(m.group(1)): ([int(n) for n in re.findall(r"#(\d+)", m.group(2))],
                              text[m.start():heads[i + 1].start() if i + 1 < len(heads) else len(text)].rstrip("\n"))
            for i, m in enumerate(heads)}


STATES = ("queued", "sent", "said-done", "checking", "reviewing", "train", "held", "fixing", "blocked", "red", "done-not-landed", "landed", "parked", "closed-out")


def state_view(lane: dict, s: dict, now: float | None = None, on_origin: bool = True) -> dict:
    """The one state a step is in (builder-console.step.one-state): the stored `done` reads `said-done`, a `sent` after a fix round
    `fixing` (so does a `queued` one waiting for its fix brief's new session), a `blocked` from a failed check `red`, a `landed` whose head is not on origin `done-not-landed`. `why` is the stored
    reason of the current state (`move` rewrites it on every transition); `since`/`age_s` are the entered-at time and its age.
    `paused` and `hold` are lane flags beside it, never a state."""
    st = s["state"]
    if st == "done":
        st = "said-done"
    elif st in ("sent", "queued") and s.get("rounds"):
        st = "fixing"
    elif st == "blocked" and s.get("red_head"):
        st = "red"
    elif st == "landed" and not on_origin:
        st = "done-not-landed"
    since = s.get("entered_at", 0.0)
    return {"state": st, "why": s.get("why", ""), "since": since, "age_s": max(0.0, (_now() if now is None else now) - since),
            "flags": [f for f, on in (("paused", lane.get("paused")), ("held", lane.get("hold"))) if on]}


FILE_BOUND = re.compile(r"failed rung: diff-bound\b[\s\S]*?diff bound: (\d+) (files|lines), over (\d+)")
SPLIT = ("Step {step}: the diff is {size} {unit}, over the bound of {bound}. Split it, do not shrink the work: keep the core, at most {bound} {unit}, "
         "on this branch; the rest goes to the branch {part2}.\n"
         "1. `git branch -f {part2} HEAD` (everything you have now is kept there).\n"
         "2. `git reset --soft $(git merge-base HEAD origin/integration)`, `git reset`, then `git add` the core files only (at most {bound} {unit}, "
         "the ones the step cannot do without) and commit them as before, one commit per behaviour.\n"
         "3. Leave the other files to {part2}: `git checkout -- .` and `git clean -fd` remove them from this tree (they are kept on {part2}).\n"
         "The next step brings {part2} back. When the core is committed, end your turn with the exact line DONE <short sha of the branch head>.\n")
PART2_BRIEF = ("Step {step}-part2: the rest of step {step}, which was over the diff bound and was split. It is on the branch {part2} (pushed to origin), "
               "with these commits:\n{commits}\n"
               "Bring it back: `git checkout {part2} -- .` for the files it holds, commit them one commit per behaviour with their tests, "
               "keep the diff at most the bound, then end your turn with the exact line DONE <short sha of the branch head>.\n")


def split_text(lane_id: str, step: str, findings: str) -> str:
    """The split brief for a step red only on the file bound ('' for any other red): core on the lane branch, the rest on <lane>-part2."""
    m = FILE_BOUND.search(findings)
    return SPLIT.format(step=step, size=m.group(1), unit=m.group(2), bound=m.group(3), part2=f"{lane_id}-part2") if m else ""


def moved_on(lane: dict, left: str) -> None:
    """builder-console.step.moves-on: one `moves-on` row when a lane's cursor passes a final step: the step left and the step taken
    ('-' when the lane has none left; the feed then takes the next milestone's first step and says so)."""
    nxt = lane["steps"][lane["cursor"]]["step"] if lane["cursor"] < len(lane["steps"]) else "-"
    journal.append("moves-on", lane=lane["id"], left=left, taken=nxt)


RETRY_NOTE = "Retried by the manager:"
QUOTED_ALERT = (RETRY_NOTE, "Sent back by the manager:", "QUESTION")  # lines that quote an alert's text, never the brief's ask


def brief_of(s: dict) -> str:
    """The brief a step's session gets: its resume brief (a fix round, a retry, a send-back, a stop) or its brief. A resume brief is
    the brief's text then an addendum; when the brief was rewritten after it was made (2026-11-26: a retry re-sent a stale
    retry-/question-/fix- file with the old brief), it is made again from the CURRENT brief and the newest addendum, in place."""
    rb, b = s.get("resume_brief"), Path(s["brief"])
    if not rb:
        return s["brief"]
    try:
        if b.stat().st_mtime <= Path(rb).stat().st_mtime:
            return rb
        old = Path(rb).read_text()
    except OSError:
        return rb if Path(rb).is_file() else s["brief"]
    marks = [f"Step {s['step']}: the ", STOPPED, "Sent back by the manager:", RETRY_NOTE]
    at = max((old.rfind(m) for m in marks), default=-1)
    tail = old[at:] if at > 0 else ""
    Path(rb).write_text(b.read_text().rstrip("\n") + ("\n\n" + tail if tail else "\n"))
    journal.append("queue", step=s["step"], state="brief-renewed", detail=f"{Path(rb).name}: made again from the rewritten {b.name}" + (" and its newest addendum" if tail else ""))
    return rb


def fix_text(step: str, kind: str, findings: str) -> str:
    """The fix brief's text. Owner paths quoted in a finding are cut (brief_preflight would refuse the whole brief: alert 528); a
    boundary refusal says, per hit, that the COMMIT is rewritten: its added line is pushed as history whether a later commit removes it."""
    findings = OWNER_PATH.sub("<a path outside the jail>", findings)
    findings = BOUNDARY_HIT.sub(lambda m: f"{m.group(0)} -- commit {m.group(1)[:10]}, {m.group(2)}: {REWRITE}", findings) if "REFUSED (boundary)" in findings else findings
    findings = try_run.bound_kept(findings, journal.STATE, f"findings-{step}")  # one budget with `builder try` (#8216)
    return FIX.format(step=step, kind=kind, findings=findings) + test_python_line()


def test_python_line() -> str:
    """2026-11-25, builder-fixes reliab-1: a worker asked to run tests found no interpreter with pytest (no .venv, no uv) and said
    WAITING. Every fix round and send-back names the one that has it, `[check].python`."""
    return f"Check with `builder-try --tests <files>`, not local pytest; to rerun a red, name its node ids: `{TEST_PYTHON[0]} -m pytest <node ids> --maxfail=1 -q`.\n" if TEST_PYTHON[0] else ""


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9.-]+", "-", name.lower()).strip("-")


def path() -> Path:
    return journal.STATE / "queue.json"


def load() -> list[dict]:
    lanes = json.loads(path().read_text())["lanes"] if path().is_file() else []
    for x in lanes:  # 2026-11-27 10:52-11:15: two lanes with no `paused` key crashed every tick in idle_alert, and launchd restarted the loop into it
        x.setdefault("paused", False)
    return lanes


RESUME: dict = {}  # tid -> the record of a train a restart cut off, to run again from its candidate (`train_when_due`)


def train_record(tid: str) -> Path:
    return journal.STATE / f"run-{tid}.json"


def train_hold() -> Path:
    """The file `queue hold-trains` leaves: while it stands no new train starts; the one running finishes."""
    return journal.STATE / "hold-trains"


def _resumable(tid: str, members: list) -> dict | None:
    """The record of train `tid` (its steps, the candidate and the rungs that passed on it) when it still describes exactly the steps
    that hold the id: same keys, same heads, a candidate made. Anything else (a step re-sent, no candidate yet) is a lost train."""
    try:
        rec = json.loads(train_record(tid).read_text())
    except (OSError, ValueError):
        return None
    want = {f"{x['id']}/{st['step']}": st.get("head") for x, st in members}
    got = {s["key"]: s["head"] for s in rec.get("steps", [])}
    return rec if rec.get("candidate") and got == want else None


def requeue_lost_trains() -> list[str]:
    """At the loop's start no train runs in this process. A train whose record names a candidate and the same steps and heads is
    resumed from that candidate by `train_when_due` (its rungs that passed are not run again); a step still holding any other train_id
    (a restart mid-train, 2026-11-27 10:58, train-20261127-104519) waits again, its train_since kept; one `train-lost` row per train."""
    lost: dict = {}
    RESUME.clear()
    with journal.Lock("queue"):
        lanes = load()
        groups: dict = {}
        for x in lanes:
            for st in x["steps"]:
                if st["state"] == "train" and "train_back" not in st and (tid := st.get("train_id")):
                    groups.setdefault(tid, []).append((x, st))
        for tid, members in groups.items():
            if (rec := _resumable(tid, members)) is not None:
                RESUME[tid] = rec
                continue
            train_record(tid).unlink(missing_ok=True)  # its steps are freed: a record left behind would read as a running train
            for x, st in members:
                st.pop("train_id", None)
                st.pop("train_pos", None)
                lost.setdefault(tid, []).append(f"{x['id']}/{st['step']}")
        freed = []
        for x in lanes:  # a step held after a train's earlier steps: when that train was lost, nothing is left to wait for
            for st in x["steps"]:
                if (w := st.get("train_wait_land")) and st["state"] == "train" and w in lost:
                    st["train_after"] = []  # `manage` then drops the marks and has its chain rebase it onto origin
                    freed.append((x["id"], st["step"], w))
        if lost or freed:
            save(lanes)
    for lid, step, w in freed:
        journal.append("queue", lane=lid, step=step, state="train-requeued", detail=f"{w} was lost: the step no longer waits for it and joins the next train")
    for tid, keys in lost.items():
        journal.append("train", state="train-lost", id=tid, steps=keys, detail=f"train {tid} lost to a restart: {', '.join(keys)} wait for the next one")
    for tid, rec in RESUME.items():
        journal.append("train", state="train-resuming", id=tid, steps=[s["key"] for s in rec["steps"]], passed=list(rec.get("passed", {})),
                       detail=f"train {tid} cut off by a restart: it resumes on its candidate {rec['candidate'][:9]}; passed: {', '.join(rec.get('passed', [])) or 'none'}")
    return sorted(lost)


def _live_train_ids() -> set:
    """The ids of the trains this process runs (a thread alive), and of those a restart cut off that `train_when_due` will resume."""
    live = set(RESUME)
    if TRAIN_THREAD[0] is not None and TRAIN_THREAD[0].is_alive():
        live.add(FIRST_TID[0])
    return (live | {x.get("tid", "") for x in (SECOND, HOSTED) if x.get("thread") and x["thread"].is_alive()}) - ABANDONED


TRAIN_GRACE_S = 300  # #7726: the loop's own deadline is [train].max_run_min plus this, so the train's inner deadline normally ends it first


def train_overdue() -> list[str]:
    """#7726 every tick: a train thread still alive past `[train].max_run_min` + 5 min (its inner deadline lives in that thread, which can
    hang: train-20261212-175150 wrote nothing after 18:03) is timed out by the loop as the train's own `timeout` is: one row, one alert,
    its steps wait again. Its Python stack is journaled; the thread is abandoned, its id is no longer live, a late result from it is
    ignored, and a new train can start."""
    out = []
    for tid, th in ((FIRST_TID[0], TRAIN_THREAD[0]), (SECOND.get("tid", ""), SECOND.get("thread")), (HOSTED.get("tid", ""), HOSTED.get("thread"))):
        if not tid or th is None or not th.is_alive() or tid in ABANDONED or tid not in TRAIN_STARTED:
            continue
        t0, spec, area, size, _left = TRAIN_STARTED[tid]
        if _now() - t0 < TRAIN[0].max_run_min * 60 + TRAIN_GRACE_S:
            continue
        ABANDONED.add(tid)
        train.CANCEL[tid] = lambda: "timed out by the loop"  # should the thread wake, it starts no further run
        frames = sys._current_frames()
        stack = "".join(traceback.format_stack(frames[th.ident]))[-4000:] if th.ident in frames else "no frame"
        rungs = {t.name: "".join(traceback.format_stack(frames[t.ident]))[-3000:] for t in threading.enumerate()  # #7730: the rung threads
                 if t.name.startswith(f"train-{tid}-") and t.ident in frames}  # it joins: the one that hangs is named
        keys = [x["key"] for x in spec]
        res = train.Result(id=tid, steps=keys, again=keys, result="timeout")
        journal.append("train", id=tid, steps=keys, result="timeout", cause="timeout", again=keys, seconds=round(_now() - t0, 1), stack=stack, rung_stacks=rungs,
                       detail=f"the loop timed out the train thread {th.name}: alive past {TRAIN[0].max_run_min:g} min with no verdict")
        alert("-", "train", f"the merge train {tid} stopped after {TRAIN[0].max_run_min:g} min with no verdict (its thread hung; the loop "
              f"timed it out); its {len(keys)} step(s) wait for the next train", str(journal.path()), [])
        train_size.remember(_mem(area), size, res, TRAIN[0], area)  # #8309: a train the loop timed out shrinks the next one, kept across a restart
        _train_memory(save_it=True)
        TRAIN_DONE[tid] = res
        apply_train(res, spec)
        out.append(tid)
    return out


def requeue_stranded_trains() -> list[str]:
    """Every tick: a step in state `train` whose `train_id` or `train_wait_land` names a train with no live thread and no record younger
    than `[train].max_run_min` waits for nothing (2026-12-11 12:41: six steps stayed so after a loop restart). It is requeued as a lost
    train's step is: its marks go, a held step joins the next train after `manage` has its chain rebase it; one `train-requeued` row each.
    A step waiting on steps still in the queue is `manage`'s; a step sent back (`train_back`) is the lane's to take."""
    live, now, stale_s = _live_train_ids(), _now(), TRAIN[0].max_run_min * 60
    rows: list = []

    def young(tid: str) -> bool:
        try:
            return now - train_record(tid).stat().st_mtime < stale_s
        except OSError:
            return False
    with journal.Lock("queue"):
        lanes = load()
        ids = {f"{x['id']}/{s['step']}" for x in lanes for s in x["steps"]}
        for x in lanes:
            for st in x["steps"]:
                if st["state"] != "train" or "train_back" in st:
                    continue
                for key in ("train_id", "train_wait_land"):
                    tid = st.get(key)
                    if not tid or tid in live or young(tid):
                        continue
                    if key == "train_wait_land" and ids & set(st.get("train_after", ())):
                        continue  # the steps it waits for are still in the queue: `manage` releases it when none can move
                    if key == "train_id":
                        st.pop("train_id", None)
                        st.pop("train_pos", None)
                    else:
                        st["train_after"] = []  # `manage` then drops the marks and has its chain rebase the step onto origin
                    rows.append((x["id"], st["step"], tid, key))
        if rows:
            save(lanes)
    for lid, step, tid, key in rows:
        journal.append("queue", lane=lid, step=step, state="train-requeued", detail=f"{key} {tid} names a train with no live thread and no record "
                       f"younger than {TRAIN[0].max_run_min:g} min: the step waits for the next train")
    return [f"{lid}/{step}" for lid, step, _t, _k in rows]


def save(lanes: list[dict]) -> None:
    path().parent.mkdir(parents=True, exist_ok=True)
    tmp = path().with_suffix(".tmp")
    # one lane a line, by the C encoder (#7762: `indent=1` is the pure-Python encoder, 0.28 s for the 3.7 MB file, 10 to 14 times a tick)
    tmp.write_text('{"lanes": [\n' + ",\n".join(json.dumps({k: v for k, v in x.items() if k != "_base"}) for x in lanes) + "\n]}\n")
    tmp.replace(path())


def store(lane: dict, expect: tuple | None = None) -> bool:
    """This lane's row back in the file; a step added or a pause set while the chain ran is kept, and so is a park, move or drop made from
    outside since the tick took its copy (`_merge_outside`). `expect` = (step, head): the
    write happens only if the file's step still holds that head, checked UNDER the queue lock (a `builder done` at a newer head
    holds that lock through its git work and saves last: a check made before taking the lock would pass and then overwrite it)."""
    with journal.Lock("queue"):
        lanes = load()
        fresh = next((x for x in lanes if x["id"] == lane["id"]), None)
        if expect and fresh and next((st.get("head", "") for st in fresh["steps"] if st["step"] == expect[0]), "") != expect[1]:
            return False
        if fresh:
            lane["paused"] = fresh["paused"]
            for k in ("pane", "hold", "maintainer"):  # set from outside while the tick held its copy (manager 2026-11-02: %537 was lost)
                if k in fresh:
                    lane[k] = fresh[k]
            _merge_outside(lane, fresh)
            have = {s["step"] for s in lane["steps"]}
            lane["steps"] += [s for s in fresh["steps"] if s["step"] not in have]
        save([lane if x["id"] == lane["id"] else x for x in lanes])
        snapshot(lane)
        return True


def workers(root) -> int:
    f = Path(root) / "harness.toml"
    return int(tomllib.loads(f.read_text()).get("queue", {}).get("workers", 1)) if f.is_file() else 1


def worker_slots(root, lanes_n: int) -> int:
    """How many sessions the loop may run at once: one per lane at least, but `[queue].workers = 0` is no new start at all."""
    w = workers(root)
    return 0 if w == 0 else max(w, lanes_n)


def add(lane_id: str, worktree: str, step: str, brief: str, issues: list[int], waits: list[str] | None = None, kind: str = "worker",
        hold: bool | None = None, pane: str = "", maintainer: bool | None = None, role: str = "", milestone: str = "",
        batch: bool = False, alone: bool = False, triage_only: bool = False, read_only: bool = False, model_role: str = "") -> str:
    """A step at the end of its lane (made when new); a step the lane has already keeps its state. `milestone` is the lane's place in the work tree.
    `batch` (queue add): a brief naming one issue joins the lane's next queued step as a new part while that step has fewer than
    [queue].batch_max issues; `alone` keeps it a step of its own; `triage_only` marks a step that writes no code, ticked before the lanes that do (_green_first); `read_only` makes it land on its DONE with no commit and no check (a burn triage); `model_role` is the [models] role this one step runs on instead of the lane's. Returns the step it joined, or ''."""
    with journal.Lock("queue"):
        lanes = load()
        lane = next((x for x in lanes if x["id"] == lane_id), None)
        if lane is None:
            lane = {"id": lane_id, "worktree": os.path.abspath(worktree), "cursor": 0, "seq": 0, "feed": "", "paused": False, "steps": [], "kind": kind}
            lanes.append(lane)
        elif lane["cursor"] >= len(lane["steps"]) and not any(s["step"] == step for s in lane["steps"]):
            lane.update(kind=kind, worktree=os.path.abspath(worktree))  # a finished lane handed new work takes its kind and tree
        if milestone:
            lane["milestone"] = milestone
        if hold is not None:
            lane["hold"] = hold  # a milestone a person holds: never taken by the intake
        if pane:
            lane["pane"] = pane  # where findings and LANDED are told (an external lane's session)
        if maintainer is not None:
            lane["maintainer"] = maintainer  # the harness builder's lane: its batches change pinned files on purpose (--maintainer)
        if role:
            lane["role"] = role  # the [models] role its worker and every handoff successor run on
        if any(s["step"] == step for s in lane["steps"]):
            save(lanes)
            return ""
        target = next((s for s in lane["steps"][lane["cursor"]:] if s["state"] == "queued"), None) if batch and not alone and len(issues) == 1 and lane["kind"] == "worker" else None
        if target and target["issues"] and len(target["issues"]) < CFG["batch_max"] and issues[0] not in target["issues"] and not target.get("resume_brief") and not target["rounds"] and not target["head"]:
            f, new = Path(target["brief"]), Path(brief).read_text().rstrip("\n")
            old = f.read_text().rstrip("\n")
            if not parts_of(old):
                old = f"## PART 1 ({', '.join('#' + str(n) for n in target['issues'])})\n\n{old}"
            n = max(parts_of(old)) + 1
            f.write_text(f"{old}\n\n## PART {n} (#{issues[0]})\n\n{new}\n")
            target["issues"].append(issues[0])
            save(lanes)
            journal.append("queue", lane=lane_id, step=target["step"], state="part-added", detail=f"part {n} (#{issues[0]}) joined from {step}")
            return target["step"]
        lane["steps"].append({"step": step, "brief": str(brief), "issues": list(issues), "waits": list(waits or []), "state": "queued",
                              "head": "", "why": "", "rounds": 0, "restarts": 0, "entered_at": _now(), **({"triage_only": True} if triage_only else {}),
                              **({"read_only": True} if read_only else {}), **({"model_role": model_role} if model_role else {}),
                              **({"milestone": milestone} if milestone else {}), "kind": models.kind_of(btext := Path(brief).read_text() if Path(brief).is_file() else ""), "sized": models.sized_start(btext, "sonnet", [x for y in lanes for x in y["steps"]], small=CFG["small_builder"]) if not model_role and (role or lane.get("role", "")) in ("", "builder") else ""})  # #7769: burn.continue_lane reads it when the lane lost its own
        save(lanes)
    journal.append("queue", lane=lane_id, step=step, state="queued", detail=f"after {', '.join(waits or []) or 'nothing'}", brief=str(brief), issues=list(issues), worktree=lane["worktree"])  # the parked sweep queues a lost step again from it (#8491)
    return ""


@dataclass
class Procs:
    """What the loop does to the world; the tests replace each one."""
    start: Callable[[dict, dict], object]           # (lane, step) -> a handle: a new session on this step's brief
    alive: Callable[[object], bool]
    send: Callable[[dict, str], None]               # (lane, text): into the running session, as message number lane["seq"]
    rebase: Callable[[dict], str]                   # lane -> '' or why not, before a new step goes in
    row: Callable[[dict], dict | None]              # lane -> the worker's `step` row for lane["seq"], None while it works
    chain: Callable[[dict, dict, Callable], dict]   # (lane, step, stage) -> {ok, kind, why, findings, head}
    landed: Callable[[dict, str, bool], tuple]      # (lane, head, push) -> (rc, output)
    end_of: Callable[[dict], str]                   # lane -> how its worker process ended
    stop: Callable[[dict], None]                    # end the lane's session
    sleep: Callable[[float], None] = time.sleep
    still_open: Callable[[dict, dict], list] = lambda lane, step: []  # (lane, step) -> issues of a landed step not closed, as "#N"
    # (lane, step, head) -> [{issue, cls, closed, note}]: the issues the landed step cites, reconciled against the spec (dev-workflows.run.issues-close-when-done)
    reconcile: Callable[[dict, dict, str], list] | None = None
    reconcile_nightly: Callable[[], tuple] | None = None  # () -> (rc, output) of the nightly reconcile over every open issue; None = off
    # taken lane ids -> (lane id, worktree, [{step, brief, issues, waits}]) of the next build-order milestone, or None
    next_milestone: Callable[[set], tuple | None] = lambda taken: None
    daily_builds: Callable[[], tuple] | None = None  # () -> (rc, output) of `builder daily-builds`; None = no [check.daily_builds]
    verify_all: Callable[[], tuple] = lambda: (0, "")  # () -> (rc, output) of `builder verify-all` over the loop's checkout
    touches_product: Callable[[dict, str], bool] = lambda lane, head: True  # (lane, head) -> does the batch about to land change app/engine product paths
    tell: Callable[[dict, str], str] = lambda lane, text: ""  # (lane, text) -> '' or why: into an external lane's registered pane
    # (lane, branch) -> (rc, commits | error): the branch a split left behind, pushed to origin, and the subjects of its commits over the base (#6849)
    push_part2: Callable[[dict, str], tuple] = lambda lane, branch: (0, "")
    after_land: Callable[[dict, dict, str], None] = lambda lane, step, head: None  # an external lane's batch landed: sweep its land tree
    intake: Callable[[dict], str] = lambda lane: ""  # an external lane -> the sha to take now by itself (thresholds), or ''
    cleanup_ref: str = ""  # origin/<land branch>: what a landing leaves behind is removed once its head is on it; "" = off (#6589 item 16)
    trees: Callable[[list], dict] = lambda paths: {}  # paths -> {path: "HEAD status-hash"}: what a step must leave unmoved (run.loop-machine-checked)
    fast_forward: Callable[[str, str, str], bool] = lambda path, old, new: False  # the tree's new head is origin's land tip and the old one its ancestor
    jail_root: str = ""
    blob: Callable[[dict, dict, str], str] = lambda lane, step, path: ""  # (lane, step, path) -> the blob sha of path at the checked head, '' if none
    workroot: str = ""  # [jail].workroot: a managed lane's tree is wt-<lane> here (run.loop-dispatch)
    root: str = ""  # the loop's checkout (its harness.toml): the rules warnings at start and the scratch sweep read it
    jail_gh: bool = False  # [jail].gh: the jail user has a gh token, so a brief may ask for gh (#6495)
    inline_paths: tuple = ()  # [jail].inline_paths: the owner folders a hand-written brief may inline a file from (brief_tool.for_worker)
    on_branch: Callable[[dict, str], bool] = lambda lane, head: False  # lane, head -> every commit of head is on origin/<branch> by patch (git cherry)
    ahead_of_origin: Callable[[dict], bool] = lambda lane: False  # lane -> its tree has commits past origin/<branch> (#6507: a retried batch's DONE)
    range_state: Callable[[dict], tuple] = lambda lane: ("", "")  # lane -> (class of an empty DONE range, the land branch), done_range.range_state
    nightly: object = None  # nightly.Cfg from [nightly] (run.nightly-build); None = the project has none
    nightly_runners: object = None  # nightly.Runners; None = no nightly
    nightly_spawn: Callable[[str, str], object] | None = None  # (sha, night) -> start the night detached (local.nightly.detached); None = a thread
    watchdog: Callable[[list], list] | None = None  # lanes -> what the slow-work watchdog did (local.watchdog.slow-work); None = off
    now: Callable[[], datetime] = datetime.now  # the clock the nightly rules read; the tests set a fake
    adopt: Callable[[dict], object | None] = lambda lane: None  # #6589: lane -> a handle on its live session (a tmux window named for it), else None
    attach: Callable[[dict, dict, str], object | None] = lambda lane, step, window: None  # a new `builder run --attach` on a live window's session
    autofix: Callable[[dict, dict, str, tuple], dict] | None = None  # (lane, step, findings, classes tried at this head) -> {"rows": [fixes committed], "ask": bool}; None = off
    thin: Callable[[int], str] | None = None  # bytes -> "" when local snapshots were thinned, else why not; None = not tried (local.disk.thin-snapshots-before-holding)
    free_gb: Callable[[], float] | None = None  # the free disk on the Mac the lanes' trees live on; None = not checked (#6589 2026-11-20)
    head_of: Callable[[dict], str] = lambda lane: ""  # lane -> its tree's HEAD now (recorded when a step is sent: an adopted session must descend from it)
    descends: Callable[[dict, str], bool] = lambda lane, sha: bool(sha)  # lane, sha -> the tree's HEAD is the sha or a commit on it
    last_output: Callable[[dict], str] = lambda lane: ""  # lane -> its pane's and its run log's last lines, saved as session-<lane>-<seq>.log
    # local.run.silent-run-restarts: (lane, silent seconds) -> why its `builder run` is silent ('' = it is not); kill_run ends that run
    silent_run: Callable[[dict, float], str] = lambda lane, silent_s: ""
    kill_run: Callable[[dict], None] = lambda lane: None
    reap_orphans: Callable[[list, set], None] = lambda lanes, starting: None  # local.run.one-pane-per-lane: each tick closes a lane's stale windows
    session_live: Callable[[dict], Optional[bool]] = lambda lane: True  # lane -> a session at work on its step: a window that runs more than a shell (local.run.sent-needs-a-live-session)
    live_windows: Callable[[dict], list] = lambda lane: []  # #6850: lane -> ids of its tmux windows that run more than an idle shell; the loop never ends one
    end_start: Callable[[object], None] = lambda h: None  # a given-up start's own process group (its index build, its run) is killed
    drop_index: Callable[[str], None] = lambda tree: None  # a removed tree's path -> its jcodemunch index in the worker's home is deleted
    uv_prune: Callable[[], tuple] | None = None  # () -> (rc, output): the worker's uv cache pruned; None = off
    worker_cli: Callable[[], None] | None = None  # local.run.worker-cli-current: the worker's claude synced, its models probed; None = off
    deps: Callable[[], int] | None = None  # `builder deps` once (local.deps.weekly); None = [deps] off
    deps_cfg: object = None  # its deps.Cfg: the day and hour it runs
    deps_lock: Callable[[], Callable[[], object] | None] | None = None  # deps.scan: a cheap stat check; the audit to run when a lock file changed, else None; None = [deps].scan off
    gh_watch: Callable[[], int] | None = None  # `builder github-watch` once (local.github.watch); None = [github_watch] off
    gh_watch_s: float = 600.0  # how often it runs
    model_of: Callable[[dict], str] = lambda lane: ""  # lane -> the model its worker should run on now ([models] role); "" = not known
    park_cleared: Callable[[dict], bool] = lambda lane: False  # lane -> its last park was a day cap that today's cap and spend clear
    watched: Callable[[dict], bool] = lambda lane: False  # lane -> a `builder run` watches its feed now (run_alive)
    handoff_of: Callable[[dict], str] = lambda lane: ""  # lane -> its session's handoff text when newer than the session's last write, else ""
    builder_moved: Callable[[dict], str] = lambda lane: ""  # lane -> why its session's pinned builder code is behind the land branch's; "" = it is not
    tip_env: Callable[[], tip_watch.Env] | None = None  # the tip watch's runners and queue edits ([tip].every_min)
    area_of: Callable[[str], str] | None = None  # (head) -> "docs" | "app" | "other" by its diff against the land branch ([train].by_area); None = "app"
    premerge: Callable[[dict, str], list] | None = None  # (lane, head) -> [(waiting step key, [files])] its head conflicts with (merge-tree)
    # local.step.stacks-on-a-waiting-step: (lane, step, under head) -> '' or why: the step's work as commits under stack/<lane>/<step>
    # (its uncommitted work as one `wip: <step>` commit) and the tree reset to the head under it
    stack_hold: Callable[[dict, dict, str], str] = lambda lane, step, under: ""
    # (lane, head, push, train id, step key) -> (rc, output): a train-cleared step lands its head merged onto the land branch, the train
    # its verdict (no ladder, no review); None = procs.landed. TRAIN_CONFLICT in the output: the merge conflicts, the step goes back
    land_cleared: Callable | None = None
    # (lane, step, the under head it was held at) -> '' or why (work.REBASE_CONFLICT marks a conflict): the kept commits onto the tree's head
    stack_resume: Callable[[dict, dict, str], str] = lambda lane, step, under: ""
    build_free: Callable[[], bool] = lambda: True  # a runner that can build the app is free for a second train (local.train.second-train-on-the-first)
    merge_check: Callable[[str, list, list], str] = lambda tid, heads, spec: "no merge check"  # (train id, heads, spec) -> '' or why (area_trains.checked)
    hosted_report: Callable[[str, str], object] | None = None  # (first train id, its candidate): [train].hosted_track = "report" runs the candidate on hosted runners and journals the agreement
    train_run: Callable[[list, str], train.Result] | None = None  # ([{key, head}] in queue order, train id) -> the merge train's result; None = no train, each step lands by itself
    # local.speed.one-review-per-stage: (lane, the held steps of one stage in order) -> {ok, text}: ONE review of their whole range; None = per-step reviews
    stage_review: Callable[[dict, list], dict] | None = None
    step_files: Callable[[dict, dict], list] = lambda lane, step: []  # (lane, step) -> the files the step's own commits touch
    swift_canary: Callable[[], None] = lambda: None  # each tick: while Swift is down or a machine is benched, the runner canaries that are due (local.check.swift-canary)
    generated: tuple = ()  # [check].generated: files the train re-bakes, so sharing only them is no overlap (local.train.disjoint-steps-board)
    touches_app: Callable[[dict, dict], bool] = lambda lane, step: True  # (lane, step) -> its diff has a [check].build_paths file; unread = True


QUIET = ("queued", "blocked", "landed", "parked")  # a step state in which the lane's own worker is not moving its tree


def _others(lane: dict, handles: dict, procs: Procs, lanes: list | None = None) -> list[str]:
    """The jail root and every other lane's worktree that no worker of its own may be moving now. ponytail: a lane with a live
    session (even a blocked one) or an external lane in flight is skipped, so a stray write there is not seen until it is quiet."""
    out = [procs.jail_root] if procs.jail_root else []
    for x in (load() if lanes is None else lanes):  # `lanes`: the tick's own snapshot, so a tick reads the 3.7 MB queue file once, not per lane
        if x["id"] == lane["id"] or x["id"] in handles or x["worktree"] == lane["worktree"]:
            continue
        st = x["steps"][x["cursor"]]["state"] if x["cursor"] < len(x["steps"]) else "landed"
        if st != "landed" and st in QUIET and not (x.get("kind") == "external" and st == "queued"):
            out.append(x["worktree"])
    return out


def tree_check(lane: dict, s: dict, handles: dict, procs: Procs) -> list[str]:
    """After a step's DONE: each tree snapped when it started that is still quiet must be unmoved (HEAD and `git status`).
    Excused (local.run.recorded-move-is-not-a-stray-write): the jail root when a landing refreshed it meanwhile, or when it is clean
    and its new head is the land branch's tip on origin with the old head an ancestor (what a refresh does); any tree a `tree-moved`
    row recorded since the snapshot, at exactly the state it has now."""
    snap, since = s.pop("trees", None) or {}, s.pop("trees_at", "")
    rows = [r for r in journal.rows() if r.get("ts", "") >= since]
    if procs.jail_root in snap and any(r.get("event") == "landed" and r.get("step") == "jail-root" for r in rows):
        snap.pop(procs.jail_root)
    now = procs.trees([p for p in _others(lane, handles, procs) if p in snap and os.path.isdir(p)])  # a tree removed meanwhile did not move by a stray write
    recorded = {(r.get("path"), r.get("to")) for r in rows if r.get("event") == "tree-moved"}
    moved = []
    for p in now:
        if now[p] == snap[p] or (p, now[p]) in recorded:
            continue
        old, new = snap[p].split(" ")[0], now[p].split(" ")[0]
        if p == procs.jail_root and now[p].endswith(" clean") and procs.fast_forward(p, old, new):
            continue
        moved.append(f"{p}: {snap[p]} -> {now[p]}")
    return moved


def stray_alert(lane_id: str, step: str, moved: list[str]) -> str:
    """One alert per move, not one per step that saw it: a move an open alert already names is a `stray-write-seen` row naming
    this step and that alert. Returns the alert id."""
    rows = journal.alert_rows()  # #8550: by marker, no cap: the same move is not alerted again because its alert is old
    answered = {r.get("id") for r in rows if r.get("event") == "alert-answer" and r.get("ok") and r.get("rule") != "outside-tree-moved"}  # the rule's answer still names the move
    what = "a tree outside the step's own moved: " + "; ".join(moved)
    for r in reversed(rows):
        if r.get("event") == "alert" and r.get("id") not in answered and r.get("moves") == sorted(moved):
            journal.append("queue", lane=lane_id, step=step, state="stray-write-seen", detail=f"the same move as alert {r['id']}: {'; '.join(moved)}"[:300])
            return r["id"]
    n = journal.next_alert_number()
    aid = f"{lane_id.lstrip('-') or 'harness'}-{step}-{n}"
    journal.append("alert", id=aid, lane=lane_id, step=step, what=what[:300], evidence=str(journal.STATE / "journal.jsonl"), actions=[], moves=sorted(moved))
    _answer_by_rule(aid, what)
    return aid


def record_move(path: str, why: str, state: Callable[[list], dict]) -> str:
    """`builder queue moved --worktree P --text WHY`: the manager moved a tree by hand (a jail-root refresh after a pushed rules change);
    one `tree-moved` row with its state now, which excuses that state in every step's tree check."""
    if not why.strip():
        return "moved needs --text: why the tree was moved"
    now = state([path]).get(path, "")
    if not now or now.startswith("unreadable"):
        return f"{path} cannot be read"
    journal.append("tree-moved", path=path, to=now, detail=why.strip()[:300])
    return ""


def _gh_quiet(gh: str, args: list[str], cwd=None) -> str:
    """'' or why the call failed; never raises."""
    try:
        r = subprocess.run([gh, *args], capture_output=True, text=True, timeout=60, cwd=cwd)
    except (subprocess.TimeoutExpired, OSError) as e:
        return str(e)
    return r.stderr.strip()[-200:] if r.returncode else ""


def ask(issues: list[int], where: str, why: str, gh: str = "gh", cwd=None) -> None:
    """A blocked step's QUESTION where the owner sees it (issues-and-labels: a question labels needs-your-decision and
    comments, #6343); a gh that fails is an `ask-failed` row, never a traceback."""
    for n in issues:
        for args in (["issue", "edit", str(n), "--add-label", "needs-your-decision"],
                     ["issue", "comment", str(n), "--body", f"QUESTION (queue {where}): {why.strip()[:1500]}"]):
            if err := _gh_quiet(gh, args, cwd):
                journal.append("queue", lane=where, step="-", state="ask-failed", detail=f"#{n} {args[1]}: {err}"[-300:])


def open_of(issues: list[int], gh: str = "gh", cwd=None) -> list[str]:
    """The issues GitHub does not say are closed; one it cannot read counts, and says so. Never raises: the step has landed by now."""
    out = []
    for n in issues:
        try:
            r = subprocess.run([gh, "issue", "view", str(n), "--json", "state", "--jq", ".state"], capture_output=True, text=True, timeout=60, cwd=cwd)
        except (subprocess.TimeoutExpired, OSError):
            out.append(f"#{n} (could not read)")
            continue
        if r.returncode:
            out.append(f"#{n} (could not read)")
        elif r.stdout.strip().upper() != "CLOSED":
            out.append(f"#{n}")
    return out


def end_session(lane: dict, s: dict, handles: dict, procs: Procs) -> None:
    """A step landed and the cursor is past it. With a next step queued, the lane's live session is kept (the next brief is sent into
    it) unless a reason ends it; one `session-kept` or `session-fresh` row says which. The first reason that holds is the row's detail."""
    lane["session_steps"] = lane.get("session_steps", 0) + 1
    if lane["cursor"] >= len(lane["steps"]):
        if lane.get("fresh") and lane["id"] in handles:  # a managed lane's worker ends with its batch, so a step added later starts a fresh one
            procs.stop(lane)
            del handles[lane["id"]]
            lane["feed"] = ""
        return  # no next step: the lane's session ends with the lane
    h, ctx, win = handles.get(lane["id"]), s.get("context") or 0, s.get("window") or 0
    pct = f"{ctx * 100 / win:.0f}%" if ctx and win else ""
    want, have = procs.model_of(lane), s.get("model") or ""
    if lane.get("fresh"):
        why = "a managed lane starts a fresh worker for each batch"
    elif CFG["session"] == "step":
        why = "[queue].session = step"
    elif h is None or not procs.alive(h):
        why = "the session is gone"
    elif s.get("model_role"):
        why = f"the landed step ran on its own role {s['model_role']}: the next step starts on the lane's model"
    elif s.get("model_up"):  # local.queue.nothing-stays-parked: the model up is that one step's; the lane's next step is on the lane's model
        why = f"the landed step ran its one round on {s['model_up']}: the next step starts on the lane's model"
    elif want and have and want not in have and have not in want:
        why = f"the lane's model changed: the session runs {have}, the lane now runs {want}"
    elif moved := procs.builder_moved(lane):  # owner 2026-11-27: a step never runs on the builder code of an old pin
        why = moved
    elif ctx and win and ctx / win > CFG["session_max_context"]:
        why = f"context {pct} is over {CFG['session_max_context'] * 100:.0f}%"
    elif lane["session_steps"] >= CFG["session_max_steps"]:
        why = f"{lane['session_steps']} steps landed in this session (session_max_steps = {CFG['session_max_steps']})"
    else:
        journal.append("queue", lane=lane["id"], step=s["step"], state="session-kept",
                       detail=f"step {lane['session_steps']} of at most {CFG['session_max_steps']} in this session; context {pct or 'unknown'}")
        return
    if h is not None:
        procs.stop(lane)
        del handles[lane["id"]]
    lane["feed"], lane["session_steps"] = "", 0
    journal.append("queue", lane=lane["id"], step=s["step"], state="session-fresh", detail=why)


def claim(lane: dict, s: dict) -> bool:
    """The step goes `sent` in the queue file under the queue lock, with the issues the file holds (a part `add` joined before this
    point is in them and in the brief). False when the file no longer has the step queued."""
    with journal.Lock("queue"):
        lanes = load()
        fresh = next((x for x in lanes if x["id"] == lane["id"]), None)
        f = next((x for x in fresh["steps"] if x["step"] == s["step"]), None) if fresh else None
        if f is None or f["state"] != "queued" or queue_after.refuse_beside_sent(fresh, f, s, lambda x: state_view(fresh, x)["state"] in ("sent", "fixing"), lambda: save(lanes)):  # #8484
            return False
        f["state"], s["state"], s["issues"] = "sent", "sent", f["issues"]
        save(lanes)
    return claimed(lane, s["step"], f["issues"])


ACTIVE = ("sent", "said-done", "done", "checking", "reviewing", "fixing", "done-not-landed")  # a step state in which a worker or a check is at work


WRITING = ("sent", "fixing", "queued", "blocked", "red")  # local.flow.writers-are-not-capped-by-checks: a model session at work (or its window kept)
PAST_DONE = ("said-done", "done", "checking", "reviewing", "done-not-landed", "train", "held")  # finished work its checks have not landed yet
MAX_IN_FLIGHT: list = [0]  # [loop].max_in_flight; 0 = three times [loop].lanes
IN_FLIGHT_SAID = [False]
DONE_STALE_H: list = [6.0]  # [loop].done_stale_hours: a step done or said-done this long without moving is not counted in flight
STALE_DONE_SAID: list = [frozenset()]  # the stale steps the one alert already named


def _working(handles: dict) -> int:
    """#6589 reliab-1 + local.flow.writers-are-not-capped-by-checks: the lanes with a live session whose cursor step is a writer: sent or
    fixing, queued for that session, or blocked/red (the window stays open). A step past DONE (checks, review, the train) holds none,
    nor does a window idle at a prompt (its steps landed, or its cursor step parked)."""
    lanes = {x["id"]: x for x in load()}
    return sum(1 for k in handles if (x := lanes.get(k)) and x["cursor"] < len(x["steps"]) and x["steps"][x["cursor"]]["state"] in WRITING) - lane_priority.waiting_continuations(list(lanes.values()), handles)  # local.flow.priority-admission


def never_checked(x: dict, st: dict) -> bool:
    """A `done` step whose check never starts: its lane paused, or not one of the lane's live steps (2026-12-01: 16 held it 5 h)."""
    return st["state"] == "done" and bool(x.get("paused") or not any(st is v for v in live_steps(x)))


def _in_flight_full(lane: dict, s: dict, workers_n: int) -> bool:
    """Steps past DONE and not landed, over every lane, at `[loop].max_in_flight`: no new step starts, one row until it falls below.
    A `done` step whose check never starts (never_checked) holds no place,
    nor does a step done for over `[loop].done_stale_hours` (one alert names those)."""
    old = [(x["id"], st["step"]) for x in load() for st in x["steps"]
           if st["state"] in ("done", "said-done") and not never_checked(x, st) and _now() - st.get("entered_at", 0.0) > DONE_STALE_H[0] * 3600]
    n = sum(1 for x in load() for st in x["steps"] if st["state"] in PAST_DONE and not never_checked(x, st)) - len(old)
    if (names := frozenset(f"{lid} {step}" for lid, step in old)) != STALE_DONE_SAID[0]:
        STALE_DONE_SAID[0] = names
        if names:
            alert("harness", "in-flight", f"{len(names)} step(s) done for over {DONE_STALE_H[0]:g} h are not counted against [loop].max_in_flight: {', '.join(sorted(names))}", "", ["dismiss"])
    cap = MAX_IN_FLIGHT[0] or 3 * workers_n
    if n < cap:
        IN_FLIGHT_SAID[0] = False
        return False
    if not IN_FLIGHT_SAID[0]:
        IN_FLIGHT_SAID[0] = True
        journal.append("queue", lane=lane["id"], step=s["step"], state="in-flight-cap",
                       detail=f"{n} step(s) past DONE wait for their checks ([loop].max_in_flight = {cap}): no new step starts until one lands")
    return True


STACK_DEPTH: list = [0]  # [loop].stack_depth: 1 = a lane's next step starts on its step waiting for the train; 0 = after it lands
STACK_RESUMED = ("Continue from the tree: this step was set aside while the step under it was fixed, and its work is back: its commits on "
                 "that step's new head and its uncommitted changes as you left them. Go on from there under the same rules.")


def live_steps(x: dict) -> list[dict]:
    """The lane's steps in flight: its cursor step, and before it the step it is stacked on (local.step.stacks-on-a-waiting-step)."""
    if x["cursor"] >= len(x["steps"]):
        return []
    s, i = x["steps"][x["cursor"]], x["cursor"]
    u = x["steps"][i - 1] if s.get("stacked_on") and i and x["steps"][i - 1]["step"] == s["stacked_on"] and x["steps"][i - 1]["state"] != "landed" else None
    return [u, s] if u is not None else [s]


def _stack(lane: dict, s: dict, procs: Procs, handles: dict, chains: dict | None, out) -> bool | None:
    """local.step.stacks-on-a-waiting-step, before the cursor's step is ticked; None = tick it as usual. The cursor's step N waits for
    the train and the next is queued: the cursor moves to N+1, which starts on N's head (stacked). N leaves the train (sent back, cleared
    to land, moved by hand) or N+1 is parked: N+1's work is set aside under its ref, the tree goes to N's head and the cursor back to N.
    N green again, or landed: the kept work goes back on the tree's head and N+1 goes on."""
    i, fut = lane["cursor"], (chains or {}).get(lane["id"])

    def row(st: dict, state: str, detail: str) -> None:
        journal.append("queue", lane=lane["id"], step=st["step"], state=state, detail=detail[-300:])
        out(f"{lane['id']} {st['step']}: {state} ({detail[:120]})")

    def resume(t: dict, onto: dict | None) -> bool:
        held = t.pop("stack_held")
        why = procs.stack_resume(lane, t, held["under_head"])
        t["entered_at"] = _now()
        if why and work.REBASE_CONFLICT in why:  # the conflict fix round of section J: the worker puts its commits back itself
            head_line, text = why.split(work.REBASE_CONFLICT, 1)
            t["conflict_rounds"] = t.get("conflict_rounds", 0) + 1
            fix = journal.STATE / f"fix-{lane['id']}-{t['step']}-stack.txt"
            fix.write_text(Path(t["brief"]).read_text().rstrip("\n") + "\n\n" + fix_text(t["step"], "rebase", text))
            t.update(state="queued", why=head_line[-500:], resume_brief=str(fix))
            row(t, "stack-conflict", head_line)
        elif why:  # the tree could not be read or written: a person's call; the step under it goes on alone
            t.update(state="blocked", why=why[-500:], blocked_at=_now(), stack_held=held)
            store(lane)
            row(t, "blocked", why)
            alert(lane["id"], t["step"], f"its set-aside work could not be put back: {why}", str(journal.path()), ["retry", "park"])
            return True
        else:
            if held["was"] in PAST_DONE:
                t.update(state="done", why="its work is back on the head under it: checked again")
            else:
                t["state"], t["why"] = "queued", "its work is back on the head under it"
                if held["was"] != "queued":
                    cont = journal.STATE / f"stacked-{lane['id']}-{t['step']}.txt"
                    cont.write_text(Path(brief_of(t)).read_text().rstrip("\n") + "\n\n" + STACK_RESUMED)
                    t["resume_brief"] = str(cont)
            row(t, "stack-resumed", f"its kept commits are back on {(onto or {}).get('head', 'the tree head')[:9]}")
        if onto is not None:
            t["stacked_on"], t["stack_base"] = onto["step"], onto["head"]
            lane["cursor"] = i + 1
            row(t, "stacked", f"on {onto['step']} at {onto['head'][:9]}, which waits for the train")
        store(lane)
        return True

    if s.get("stacked_on"):
        u = lane["steps"][i - 1] if i and lane["steps"][i - 1]["step"] == s["stacked_on"] else None
        if u is None or u["state"] == "landed":  # N landed: N+1 is a step like any other; its chain rebases it onto the land branch
            s.pop("stacked_on", None)
            s.pop("stack_base", None)
            store(lane)
            return None
        if u["state"] == "train" and "train_back" not in u and s["state"] != "parked":
            return None  # N waits for its train; N+1 goes on
        if fut is not None and not fut.done():
            return True  # N+1's check ends first; its result is dropped
        if fut is not None:
            chains.pop(lane["id"])
            row(s, "stack-cancelled", "its check is dropped: the step under it left the train")
        if s["state"] != "queued" or s.get("resume_brief"):  # it was started: its work is set aside, never lost
            if handles.pop(lane["id"], None) is not None or lane.get("feed"):
                procs.stop(lane)
                lane["feed"] = ""
            if why := procs.stack_hold(lane, s, u["head"]):
                if s.get("stack_hold_err") != why:
                    s["stack_hold_err"] = why
                    store(lane)
                    alert(lane["id"], s["step"], f"its work could not be set aside for {u['step']}: {why}", str(journal.path()), ["retry", "park"])
                return True
            s["stack_held"] = {"under_head": u["head"], "was": s["state"]}
        s.pop("stack_hold_err", None)
        if s.get("train_cleared") != u.get("train_cleared") or not s.get("train_cleared"):
            s.pop("train_cleared", None)  # cleared with N's old head only: it is checked again
        for k in ("stacked_on", "stack_base", "train_back", "train_id"):
            s.pop(k, None)
        why_u = "was sent back by its train" if "train_back" in u else "was cleared to land" if u.get("train_cleared") else f"is {u['state']}"
        if s["state"] != "parked":
            s.update(state="queued", entered_at=_now(), why=f"set aside: {u['step']} {why_u}")
        lane["cursor"] = i - 1
        store(lane)
        row(s, "stack-held", f"{u['step']} {why_u}: the work is kept under {stack_ref(lane['id'], s['step'])} and the tree is at {u['head'][:9]}")
        return True
    if s.get("stack_held") and s["state"] != "parked":  # the step under it landed: the kept work goes on the tree's head
        return resume(s, None)
    nxt = lane["steps"][i + 1] if i + 1 < len(lane["steps"]) else None
    if (nxt is None or s["state"] != "train" or "train_back" in s or not s.get("head") or s.get("part2") or s.get("left")
            or nxt["state"] == "parked" or (fut is not None and not fut.done())):
        return None
    if nxt.get("stack_held"):  # N is green again: N+1's kept work goes on its new head
        return resume(nxt, s)
    if STACK_DEPTH[0] < 1 or nxt["state"] != "queued":
        return None
    nxt["stacked_on"], nxt["stack_base"] = s["step"], s["head"]
    lane["cursor"] = i + 1
    store(lane)
    row(nxt, "stacked", f"on {s['step']} at {s['head'][:9]}, which waits for the train")
    return True


def stack_ref(lane_id: str, step: str) -> str:
    return f"stack/{lane_id}/{step}"


def _close_idle(lane: dict, s: dict | None, handles: dict, procs: Procs, why: str) -> None:
    procs.stop(lane)
    del handles[lane["id"]]
    lane["feed"] = ""
    journal.append("queue", lane=lane["id"], step=s["step"] if s else "-", state="idle-window-closed", detail=f"the lane's tmux window was idle: {why}")


HANDOFF_NOTE = "Your earlier session on this step was closed while the step waited; its handoff follows. Read it, then carry on:"


def _close_when_idle(lane: dict, s: dict, handles: dict, procs: Procs, why: str) -> bool:
    """local.flow.idle-sessions-close: with [loop].close_idle_sessions, a session whose step is not being written is closed once its
    handoff is newer than its last write; the handoff is kept for the step's next session (`_reopen_brief`). With none, the session
    stays open and one `idle-kept` row says why. True when it was closed."""
    if not CLOSE_IDLE[0] or lane["id"] not in handles or lane.get("kind") == "external" or waiting.keeps_session(s, _now()):  # #8487: fix rounds keep the window
        return False
    if not (text := procs.handoff_of(lane)):
        if s.get("idle_kept") != why:
            s["idle_kept"] = why
            store(lane)
            journal.append("queue", lane=lane["id"], step=s["step"], state="idle-kept", detail=f"{why}, but its session wrote no handoff after its last write: it stays open")
        return False
    keep = journal.STATE / f"handoff-{lane['id']}-{s['step']}.md"  # the tree's HANDOFF.md is the next session's to rewrite
    keep.write_text(text)
    s["handoff"] = str(keep)
    s.pop("idle_kept", None)
    _close_idle(lane, s, handles, procs, why)
    store(lane)
    return True


def _close_in_train(lane: dict, s: dict, handles: dict, procs: Procs) -> None:
    """local.flow.idle-sessions-close: a step waiting in a train has no session. It closes with no flag and no handoff needed (a handoff
    the tree holds is kept for the next session); a send-back starts a new session on the brief, the findings and the branch head."""
    if lane["id"] not in handles or lane.get("kind") == "external" or waiting.keeps_session(s, _now()):  # #8487: a step in fix rounds keeps its window, so send_fix reaches it
        return
    if text := procs.handoff_of(lane):
        keep = journal.STATE / f"handoff-{lane['id']}-{s['step']}.md"
        keep.write_text(text)
        s["handoff"] = str(keep)
    _close_idle(lane, s, handles, procs, "its step waits in a train")
    store(lane)


def _reopen_brief(lane: dict, s: dict) -> None:
    """A step whose session was closed idle: its next session's first prompt is its brief, then the handoff that session left."""
    f = journal.STATE / f"reopen-{lane['id']}-{s['step']}.txt"
    f.write_text(try_run.reopen_text(Path(brief_of(s)).read_text(), Path(s.pop("handoff")).read_text(), HANDOFF_NOTE, journal.STATE, f"handoff-full-{lane['id']}-{s['step']}"))  # one handoff (#8216)
    s["resume_brief"] = str(f)


def stage_key(step: str) -> str:
    """The build-order stage of a step: its number before the last dot (1.1, 1.2 and 1.3 are stage 1)."""
    return step.rsplit(".", 1)[0]


def route_findings(text: str, owned: dict[str, list[str]], last: str) -> dict[str, str]:
    """A stage review's findings by the step to fix them: a blank-line block naming a file one step's commits touch goes to the earliest
    such step, a block naming no step's file goes to `last` (the stage's last step). ponytail: a file name match, not a diff-line match."""
    out: dict[str, list[str]] = {}
    for b in (x.strip() for x in re.split(r"\n\s*\n", text) if x.strip()) or [text.strip() or "the stage review is not READY"]:
        owner = next((k for k, files in owned.items() if any(f in b for f in files)), last)
        out.setdefault(owner, []).append(b)
    return {k: "\n\n".join(v) for k, v in out.items()}


def carry_head(steps: list, i: int) -> None:
    """A fix round's head carries the commits of the held steps after it in its own stage; a later stage's held steps keep their heads."""
    for x in steps[i + 1:]:
        if x["state"] == "held" and stage_key(x["step"]) == stage_key(steps[i]["step"]):
            x["head"] = steps[i]["head"]


def _run_stage(procs: Procs, lane: dict, held: list) -> dict:
    try:
        return procs.stage_review(lane, held)
    except Exception as e:  # noqa: BLE001 - one lane's bug is that lane's error, never the loop's death
        journal.append("loop", state="lane-error", lane=lane["id"], step=held[-1]["step"], detail=traceback.format_exc()[-1500:])
        return {"ok": False, "error": True, "text": f"{type(e).__name__}: {e}"}


def send_fix(lane: dict, s: dict, text: str, findings: str, why: str, procs: Procs, handles: dict, move) -> None:
    """One fix round for a step: count it, keep its findings, and put the brief into the lane's live session; with none, write the brief
    plus the findings as the step's resume brief and queue it (a new session)."""
    s["rounds"] += 1
    s["fix_rounds"] = s.get("fix_rounds", 0) + 1
    s.setdefault("fix_findings", []).append(findings[-1500:])
    live = handles.get(lane["id"])
    if live is not None and procs.alive(live) and not s.get("model_up") and (not s.get("sized") or models.step_model(s, "sonnet") == s.get("ran_on")):  # the findings into the running session (never when the step runs on the model up, nor a sized step whose model moved up after this red: a session of its own) (dev-workflows.run.loop-tell)
        lane["seq"] += 1
        procs.send(lane, text)
        move(s, "sent", f"fix brief, round {s['rounds']}: {why}")
        return
    fix = journal.STATE / f"fix-{lane['id']}-{s['step']}-{s['rounds']}.txt"  # gone: a new session on the brief plus the findings
    fix.write_text(Path(s["brief"]).read_text().rstrip("\n") + "\n\n" + text + (f"\n\nThe step's branch head is {s['head']}." if s.get("head") else ""))
    s["resume_brief"], lane["feed"] = str(fix), ""
    move(s, "queued", f"fix brief, round {s['rounds']}, in a new session: {why}")


def land_held(procs: Procs, lane: dict, x: dict, head: str, why: str, move, chains: dict | None) -> None:
    """The one landing of a held step: its alerts close, it moves to landed, its issues reconcile."""
    close_alerts(lane["id"], x["step"], f"the step landed at {head[:9]}")
    move(x, "landed", why)
    if procs.reconcile:
        reconcile_landed(procs, lane, x, head, chains)


def _stage_tick(lane: dict, procs: Procs, handles: dict, chains: dict | None, push: bool, move, block) -> bool:
    """local.speed.one-review-per-stage: once every step of the first held step's stage is held or landed, ONE review reads the stage's
    range (in the chain pool; inline when `chains` is None). READY lands the held steps in order; a NOT READY sends the earliest step
    that owns a file its findings name back through the usual fix round. True when it changed a step (the tick ends there).
    ponytail: a merge train and a base that moves between this review and the landing are not handled for held steps."""
    steps = lane["steps"]
    first = next((x for x in steps if x["state"] == "held"), None)
    if first is None:
        return False
    stage = [x for x in steps if stage_key(x["step"]) == stage_key(first["step"])]
    if any(x["state"] not in ("held", "landed") for x in stage):
        return False
    held = [x for x in stage if x["state"] == "held"]
    writing = lane["cursor"] < len(steps) and steps[lane["cursor"]]["state"] in ACTIVE  # the lane's session is at work on a later step
    heads, key = tuple(x["head"] for x in held), lane["id"] + "#stage"
    fut = (chains or {}).get(key)
    if fut is None and chains is not None and not DRAIN[0]:  # #8091: no stage check starts while the loop drains for a re-exec
        chains[key] = chains["pool"].submit(_run_stage, procs, lane, [dict(x) for x in held])
        chains[key].heads = heads
        return False
    if fut is not None:
        if not fut.done():
            return False
        if fut.heads == heads and not fut.result().get("ok") and writing:
            return False  # a not-READY waits until the lane's session is quiet: the fix brief must not land in a session writing a later step
        chains.pop(key)
        if fut.heads != heads:  # a step moved while the review ran: it is read again
            journal.append("queue", lane=lane["id"], step=held[-1]["step"], state="stale-result", detail="the stage review read heads that have moved: dropped")
            return True
        res = fut.result()
    else:
        res = _run_stage(procs, lane, held)
    idx = {x["step"]: i for i, x in enumerate(steps)}
    if res.get("error"):
        lane["cursor"] = idx[held[-1]["step"]]
        block(held[-1], f"the stage review of {stage_key(first['step'])} could not run: {res['text']}")
        return True
    if res["ok"]:
        done: set = set()
        for name in [h["step"] for h in held]:
            x = next(y for y in steps if y["step"] == name)  # store() swaps an untouched step for the file's copy: read it again by name
            x["product"] = bool(procs.touches_product(lane, x["head"]))
            rc, output = (0, "") if x["head"] in done else procs.landed(lane, x["head"], push)  # a fix round's head covers the steps after it
            if rc:
                if not writing:  # the session is mid-step on a later stage: the cursor stays on that step
                    lane["cursor"] = idx[x["step"]]
                block(x, output)
                return True
            done.add(x["head"])
            land_held(procs, lane, x, x["head"], f"landed {x['head'][:9]} after the stage review" + (" (pushed)" if push else " (not pushed)"), move, chains)
            while lane["cursor"] < len(steps) and steps[lane["cursor"]]["state"] == "landed":
                lane["cursor"] += 1
        if writing:  # the session is mid-step on a later stage: it is neither stopped nor told it moved on
            lane["session_steps"] = lane.get("session_steps", 0) + len(held)
        else:
            end_session(lane, held[-1], handles, procs)
            moved_on(lane, held[-1]["step"])
        if push and lane["cursor"] >= len(steps) and any(x.get("product") for x in steps):
            (journal.STATE / VERIFY_PENDING).write_text(held[-1]["head"])
        store(lane)
        return True
    later = next((x for x in steps if x["state"] == "held" and stage_key(x["step"]) != stage_key(first["step"])), None)
    if later is not None:  # the fix round's commits would sit under a later stage's held step: that stage's head would cover this stage's landing
        lane["cursor"] = idx[held[-1]["step"]]
        block(held[-1], f"the stage review of {stage_key(first['step'])} is not READY while stage {stage_key(later['step'])} is held: {res['text'][:300]}")
        return True
    routed = route_findings(res["text"], {x["step"]: procs.step_files(lane, x) for x in held}, held[-1]["step"])
    owner = next(x for x in held if x["step"] in routed)
    findings = "\n\n".join(f"## {k}\n{v}" for k, v in routed.items())
    lane["cursor"] = idx[owner["step"]]
    if owner.get("fix_rounds", 0) >= MAX_ROUNDS[0] or owner["rounds"] >= ROUNDS:
        every = "\n".join(f"round {i}: {f}" for i, f in enumerate(owner.get("fix_findings", []), 1))
        block(owner, f"fix rounds spent after the stage review: {res['text'][:300]}\nevery finding:\n{every}", red=True)
        return True
    text = fix_text(owner["step"], "stage review", findings)
    send_fix(lane, owner, text, findings, "the stage review is not READY", procs, handles, move)
    return True


def tick_lane(lane: dict, procs: Procs, handles: dict, workers_n: int, push: bool, out, chains: dict | None = None, off_cursor: bool = False, lanes: list | None = None) -> bool:
    """One pass over one lane. False when it can do nothing more without a person: finished, blocked or paused.
    off_cursor: the landing leaves the lane's session record and its moves-on row alone (the off-cursor pass: the live worker is the cursor step's). lanes: the tick's snapshot (None reads the file)."""
    def move(s, state, detail="", only_head=None):
        s["state"], s["why"], s["entered_at"] = state, detail[-500:], _now()
        s.pop("settling", None)  # a final write ends the claim
        s.pop("sent_alerted", None)
        lane.pop("sent_misses", None)  # the count of failed session checks belongs to the step that was sent
        if only_head is not None and not store(lane, expect=(s["step"], only_head)):
            return  # a newer head took the step while this chain ran: its stale copy is not written, nor said
        journal.append("queue", lane=lane["id"], step=s["step"], state=state, detail=detail[-300:])
        out(f"{lane['id']} {s['step']}: {state}" + (f" ({detail.strip().splitlines()[-1][:120]})" if detail.strip() else ""))
        if only_head is None:
            store(lane)

    def findings_to_lane(s, why, evidence, q, state="told", note=""):
        n = sum(1 for p in journal.STATE.glob(f"findings-{lane['id']}-*.txt")) + 1
        f = journal.STATE / f"findings-{lane['id']}-{n}.txt"
        f.write_text(f"{lane['id']} batch {s['step']} at {s.get('head', '')[:9]}: {why}\n\nEvidence: {evidence or q}\n")
        err = procs.tell(lane, f"FINDINGS for {lane['id']} at {s.get('head', '')[:9]}: {why.splitlines()[0][:300]} (full: {f}). "
                               f"Fix on your branch (a conflict: rebase onto origin/integration), then run: {done_cmd(lane['id'])}")
        journal.append("queue", lane=lane["id"], step=s["step"], state=state if not err else "tell-refused", detail=err or note + str(f))

    def block(s, why, actions=ACTIONS, evidence="", auto_send_back=False, red=False, quiet=False):
        q = journal.STATE / f"question-{lane['id']}-{s['step']}.txt"
        q.write_text(f"QUESTION: {why}\n")
        if red:  # a failed check only (#6506: a retry of the same head says so); a question block is not shown as red
            s["red_head"], s["red_at"] = s.get("head") or s.get("checked_head", ""), time.strftime("%Y-%m-%dT%H:%M:%S")
        else:
            s.pop("red_head", None)
        if auto_send_back:
            s["auto_sb"] = s.get("auto_sb", 0) + 1  # before the move, which stores it
        s["blocked_at"] = _now() - (BLOCKED_H[0] * 3600 if s.pop("tool_due", None) else 0)  # the watchdog's clock (#6466); #8259: a tool failure is due its one retry now
        move(s, "blocked", why)
        if auto_send_back:  # a red the manager would only send back: the lane gets the findings, and an alert names it (#6466: a lane with no pane saw nothing)
            findings_to_lane(s, why, evidence, q, state="auto-send-back",  # ONE row: the count, the reason and the findings file (review 361)
                             note=f"sent back automatically ({s['auto_sb']} of {AUTO_SEND_BACKS}): {why.splitlines()[0][:200]}; findings in ")
            alert(lane["id"], s["step"], why, evidence or str(q), ["send-back", "retry", "park"])
            return False
        if not quiet:  # a cap park is the tick's one alert (`park_alert`), not one a lane
            alert(lane["id"], s["step"], why, evidence or str(q), list(actions))
        if lane.get("kind") == "external" and s.get("land_tree"):  # the lane fixes it on its branch: tell it where the findings are
            findings_to_lane(s, why, evidence, q)
        return False

    def fresh_stop():  # run.loop-dispatch: a managed lane's worker ends with its batch; the next batch starts a fresh one
        if lane.get("fresh") and lane["id"] in handles:
            procs.stop(lane)
            del handles[lane["id"]]
            lane["feed"] = ""

    h = handles.get(lane["id"])
    if lane.get("stop_at") and (h is None or not procs.alive(h) or time.time() >= lane["stop_at"]):  # `queue stop`: the grace is over
        procs.stop(lane)  # with or without a handle: an idle lane's window (or one a restarted loop lost) is closed too (2026-11-11)
        if h is not None:
            del handles[lane["id"]]
        lane["feed"] = ""
        lane.pop("stop_at")
        if lane["cursor"] < len(lane["steps"]) and (s := lane["steps"][lane["cursor"]])["state"] == "sent":
            cont = journal.STATE / f"stopped-{lane['id']}-{s['step']}.txt"
            cont.write_text(Path(brief_of(s)).read_text().rstrip("\n") + "\n\n" + STOPPED)
            waiting.fresh(s)["resume_brief"] = str(cont)  # #8491: never the stopped session resumed
            move(s, "queued", "stopped by the owner: resume starts a fresh session from the tree")
        else:
            store(lane)
        journal.append("queue", lane=lane["id"], step="-", state="stopped", detail="the session is closed; the tree is kept")
        return False
    if PER_STAGE[0] and procs.stage_review and lane.get("kind") != "external":
        if _stage_tick(lane, procs, handles, chains, push, move, block):
            return True
        while lane["cursor"] < len(lane["steps"]) - 1 and lane["steps"][lane["cursor"]]["state"] == "held":
            lane["cursor"] += 1  # a held step waits for its stage's review; the lane goes on to the next step
            store(lane)
        if lane["cursor"] < len(lane["steps"]) and lane["steps"][lane["cursor"]]["state"] == "held":
            return True  # the lane's last step is held: its stage review is pending
    if lane["cursor"] >= len(lane["steps"]):
        if h is not None:
            _close_idle(lane, None, handles, procs, "its lane has no step left")
        return False
    while lane["cursor"] < len(lane["steps"]) and lane["steps"][lane["cursor"]]["state"] == "dropped":  # local.train.steps-off-cursor-still-board
        journal.append("queue", lane=lane["id"], step=lane["steps"][lane["cursor"]]["step"], state="cursor-advanced", detail="the cursor stood on a dropped step")
        lane["cursor"] += 1
        store(lane)
    if lane["cursor"] >= len(lane["steps"]):
        return False
    s = lane["steps"][lane["cursor"]]
    if (STACK_DEPTH[0] or s.get("stacked_on") or s.get("stack_held")) and lane.get("kind") != "external":
        if (stk := _stack(lane, s, procs, handles, chains, out)) is not None:
            return stk
    moved: set[str] = set()  # #7725: each parked step moves once a tick; two parked steps whose queued tails wait on each other rotated 98 min
    sig = [lane["cursor"], *([x["step"], x["state"]] for x in lane["steps"])]  # the lane as it stood when its cursor last waited
    while lane.get("cursor_waits") != sig and lane["cursor"] < len(lane["steps"]) - 1 and s["state"] in ("parked", "landed") and (deps := _dependents(lane, s) if s["state"] == "parked" else []) is not None and any(
            x["state"] == "queued" and x not in deps for x in lane["steps"][lane["cursor"] + 1:]):
        # #6589 reliab-1: the cursor sat on a parked step (or one already landed) with a queued step behind it, and the lane idled for hours
        if s["step"] in moved:  # a full rotation: every queued step behind waits for some parked step, so the lane waits for an unpark
            journal.append("queue", lane=lane["id"], step=s["step"], state="cursor-waits", detail="every queued step behind waits for a parked step")
            lane["cursor_waits"] = [lane["cursor"], *([x["step"], x["state"]] for x in lane["steps"])]  # later ticks skip it until a step changes
            store(lane)
            break
        if s["state"] == "landed":
            lane["cursor"] += 1
        else:
            moved.add(s["step"])
            _to_end(lane, s)  # to the end of the lane, still parked, its dependents behind it: `unpark` and `retry` find it there
        journal.append("queue", lane=lane["id"], step=s["step"], state="cursor-advanced", detail=f"the cursor stood on a {s['state']} step with a queued one behind it")
        store(lane)
        s = lane["steps"][lane["cursor"]]
    s = pieces.go_on(lane, s, importlib.import_module(__name__)) if s["state"] == "blocked" and lane.get("kind") == "external" and lane["cursor"] < len(lane["steps"]) - 1 else s  # #8553: a bounced piece comes back alone
    if s["state"] == "parked":
        if h is not None and not waiting.keeps_session(s, _now()):  # a parked step holds no slot: its idle window is closed
            _close_idle(lane, s, handles, procs, "its step is parked")
            h = None
        return False  # the lane's last step, parked: an answer `retry` or `builder done` takes it again
    if s["state"] == "blocked":  # #6466 (run.loop-blocked-watchdog): never forever
        if not s.get("blocked_at"):
            s["blocked_at"] = _now()  # blocked before this code: the clock starts now
            store(lane)
            return False
        age_h = (_now() - s["blocked_at"]) / 3600
        if h is not None and age_h * 3600 >= IDLE_BLOCKED_S and not waiting.keeps_session(s, _now()) and _close_when_idle(lane, s, handles, procs, "its step is blocked 30 min or more"):
            h = None
        due = s.get("why", "").startswith("the worker was parked") and procs.park_cleared(lane)  # #8259: a park whose resume time has come waits for nothing
        if age_h < BLOCKED_H[0] and not due: return False  # noqa: E701
        if due or s.get("block_retries", 0) < 1:  # once: a fresh session on the brief plus the question
            s["block_retries"] = s.get("block_retries", 0) if due else 1  # a cap resume spends no retry
            q = journal.STATE / f"question-{lane['id']}-{s['step']}.txt"
            fix = journal.STATE / f"retry-{lane['id']}-{s['step']}.txt"
            fix.write_text(Path(s["brief"]).read_text().rstrip("\n") + "\n\n" + fix_text(s["step"], "last session",
                           (q.read_text() if q.is_file() else s.get("why", "")).strip()))
            s["resume_brief"], s["rounds"], s["restarts"], kept = str(fix), 0, 0, waiting.keep_or_fresh(s, _now())  # judged while blocked_at is still set
            s.pop("blocked_at")
            if h is not None and not kept:  # a fresh session, never the one that blocked, unless it waits on a question within the window (#8491)
                procs.stop(lane)
                del handles[lane["id"]]
            lane["feed"] = lane["feed"] if lane["id"] in handles else ""
            close_alerts(lane["id"], s["step"], f"retried after {age_h:.0f} h blocked")
            journal.append("queue", lane=lane["id"], step=s["step"], state="park-cleared" if due else "blocked-retry", detail="its park has cleared: a fresh session takes the step" if due else f"blocked {age_h:.0f} h: retried once in a fresh session")
            move(s, "done" if lane.get("kind") == "external" and s.get("head") else "queued", f"blocked {age_h:.0f} h: retried once in a fresh session")
            return True
        _park(lane, s, f"blocked {age_h:.0f} h after its retry: parked at the end of the lane")
        store(lane)
        close_alerts(lane["id"], s["step"], "parked by the watchdog")
        alert(lane["id"], s["step"], f"parked: blocked {age_h:.0f} h after its retry; {s.get('why', '').splitlines()[0][:200] if s.get('why') else ''}",
              str(journal.STATE / f"question-{lane['id']}-{s['step']}.txt"), ["retry", "park"])
        return True
    if lane.get("kind") == "external" and s["state"] in ("queued", "sent"):
        return False  # no worker: the lane's own session says `builder done <lane> <sha>` (dev-workflows.run.loop-external-lane)
    fut = (chains or {}).get(lane["id"])
    if fut is not None and not fut.done():
        return True  # its check or review is running in its own thread
    if s["state"] == "train" and s.get("train_wait_land") and not queue_after.live(procs, lane, s, _pending(s.get("train_after") or (), lanes), lanes):
        # the steps it conflicted with in its train landed (or left the train): its chain rebases it onto origin, then it rides again
        dropped = _stuck(s.get("train_after") or ())  # a step that cannot move holds nothing: one row names it (2026-12-04: a paused lane held three steps)
        _release_held(s)
        move(s, "done", "the steps it conflicted with in its train are no longer waiting: rebased onto origin and checked again"
             + "".join(f"; dropped {k}, which cannot move: {why}" for k, why in dropped.items()))
        return True
    back = s.pop("train_back", None) if s["state"] == "train" else None  # the train's verdict on this step: sent back (a red, a conflict)
    if s["state"] == "train" and back is None:
        if h is not None:
            _close_in_train(lane, s, handles, procs)
        return True  # waits for a train (train_when_due)
    if s["state"] == "done" and s.get("train_cleared") and train_waits(lane, s):
        if h is not None:
            _close_when_idle(lane, s, handles, procs, "its step is cleared and waits to land")
        return True  # the train's steps land in the order they entered it
    if h is not None and not procs.alive(h):
        del handles[lane["id"]]
        live = lane.get("feed") and procs.end_of(lane) not in ("parked", "lane-done")
        if (live and s["state"] == "sent"
                and (hh := attach_live(lane, s, procs, "the session's watcher ended while the session lives"))):
            handles[lane["id"]] = hh
            return True
        # past its DONE the session idles at its prompt and needs no watcher (2026-11-25, seg-inspector swift-green-2: a new watcher
        # every tick, each ended at once, and the `return` above starved the READY chain's collection below for 37 min). The feed stays,
        # so a fix round reaches the same session; the step goes on to collect its chain.
        if live and s["state"] in ATTACHABLE and procs.live_windows(lane):
            h = None
        else:
            h, lane["feed"], end = None, "", procs.end_of(lane)
            if end == "parked" and procs.park_cleared(lane):  # 2026-11-28 08:29: canvas-organize's 07:53 park at the 300 cap blocked it when
                # its train sent it back, after the cap went to 800; a day-cap park the cap now clears blocks nothing: a fresh session takes the step
                journal.append("queue", lane=lane["id"], step=s["step"], state="park-cleared", detail="its session was parked at a day cap that no longer holds")
                end = "gone"
            if end == "parked":
                PARKED.append(lane["id"])
                return block(s, "the worker was parked (a cap or a provider refusal); read the journal, then `builder queue resume`", quiet=True)
            if s["state"] == "sent" and end == "gone":  # 2026-11-27: 'gone' rows said nothing; the pane's and the run's last lines
                tail = procs.last_output(lane)
                journal.append("queue", lane=lane["id"], step=s["step"], state="gone", tail=tail, detail="the worker's session ended 'gone'")
                if refused := _refusal(tail):
                    return _refused_block(block, s, refused, tail)
            if s["state"] == "sent" and end == "gone" and _now() - s.get("entered_at", 0) < QUICK_GONE_S:
                WORKER_CLI_AT[0] = 0.0  # gone at once: the next tick probes the worker's CLI (a revoked sign-in holds every lane)
            if s["state"] == "sent":
                last = procs.last_output(lane)  # before the kill: the pane goes with its window
                procs.kill_run(lane)  # the session is gone: its old window and process tree go before a new one starts
                s["restarts"] += 1
                if s["restarts"] > RESTARTS:
                    return start_error_block(block, lane, s, f"the worker ended {end!r} {s['restarts']} times on this step", last)
                start_backoff(lane, s, f"the worker ended {end!r}")
                move(s, "queued", f"the worker ended {end!r}: a new session after {s['start_after'] - _now():.0f} s")
                return True
    if h is None and (s["state"] == "sent" or (s["state"] == "queued" and lane["feed"])):  # no handle: this loop restarted; the old session may be up
        mismatch = "" if s["state"] != "sent" else (f"the session was sent step {lane.get('session_step') or '-'}, the queue is at {s['step']}" if lane.get("session_step") != s["step"]
                    else f"the tree's HEAD does not descend from the head the session was sent at ({(lane.get('session_head') or '-')[:9]})"
                    if not procs.descends(lane, lane.get("session_head", "")) and not procs.watched(lane) else "")  # a queued step's kept session holds no step
        # 2026-11-27 20:35: activity's fix round rewrote 16 commits' trailers (the round's own ask), so its HEAD no longer descended from
        # the sent head; the restarted loop refused to adopt the watched session and alerted "no `builder run` on its feed", which was
        # wrong. The same step, with its watcher on the feed, is adopted whatever its history did; the check judges the new head.
        if mismatch:  # never adopt a session of another step or of a tree that moved under it
            journal.append("queue", lane=lane["id"], step=s["step"], state="adopt-refused", detail=mismatch)
        elif (adopted := procs.adopt(lane)) is not None:  # #6589: a restart resets nothing: the live window of this lane is watched again
            handles[lane["id"]] = adopted
            journal.append("queue", lane=lane["id"], step=s["step"], state="adopted", detail="a restarted loop took over the lane's live tmux window")
            return True
        if not mismatch and s["state"] == "sent" and (hh := attach_live(lane, s, procs, "a restarted loop found the session with no watcher")):
            handles[lane["id"]] = hh
            return True
        if s["state"] == "queued" and lane["feed"] and procs.live_windows(lane):  # a kept session with no step out: closed, the step sent afresh
            procs.stop(lane)
            lane["feed"] = ""
            journal.append("queue", lane=lane["id"], step=s["step"], state="window-closed", detail="a kept session with no step in flight and no watcher: closed; the step starts afresh")
            store(lane)
            return True
        if wins := procs.live_windows(lane):  # #6850: a live session this loop cannot watch is told, never ended or started beside
            if s.get("live_window_alert") != wins:
                s["live_window_alert"] = wins
                store(lane)
                why = f"it was not adopted: {mismatch}" if mismatch else "no `builder run` on its feed"
                alert(lane["id"], s["step"], f"a live session runs in tmux window {', '.join(wins)} and this loop cannot watch it ({why}): "
                      "it is left running; `builder queue stop` ends it, then retry", str(journal.STATE / "journal.jsonl"), ["retry", "park"])
            return True
        if not mismatch and s["state"] == "sent" and _now() - s.get("entered_at", 0) < START_GRACE_S:  # a mismatch is never a slow start
            # 2026-11-27 12:14:52: a re-exec came 40-90 s after seg-tools, training and perf-optimize were sent; their sessions had no
            # window, process id or watcher yet, and the restarted loop stopped all three as lost. A session this young is still
            # starting: wait for it to show (one row), and judge it once the grace is over.
            if not s.get("start_wait"):
                s["start_wait"] = True
                store(lane)
                journal.append("queue", lane=lane["id"], step=s["step"], state="start-wait",
                               detail=f"no handle, window or watcher yet for a session sent {_now() - s.get('entered_at', 0):.0f} s ago: waiting up to {START_GRACE_S} s for it to start")
            return True
        s.pop("start_wait", None)
        procs.stop(lane)  # ponytail: it stops within its own tick and the new one starts one tick later; two workers never share a worktree for long
        lane["feed"] = ""
        move(s, "queued", "stopping the session this loop lost track of")
        return True
    if s["state"] == "queued":
        # the file, not this tick's copy: a pause written after the tick loaded the lanes must stop the start (manager 2026-11-02)
        if lane["paused"] or next((x.get("paused") for x in load() if x["id"] == lane["id"]), False):
            lane["paused"] = True
            return False
        if procs.nightly is not None and not s.get("resume_brief") and not s["rounds"]:  # run.nightly-build: a NEW step, after the cutoff, must fit before the freeze
            if why := nightly.hold_why(procs.now(), procs.nightly, lambda: nightly.median_land_s(journal.rows(), lane["id"])):
                if s.get("held") != why:
                    s["held"] = why
                    store(lane)
                    journal.append("queue", lane=lane["id"], step=s["step"], state="night-hold", detail=why)
                return False
        s.pop("held", None)
        try:
            if ((h is None or lane_priority.yields(lane, handles)) and _working(handles) >= workers_n) or (h is None and (_now() < s.get("start_after", 0) or _in_flight_full(lane, s, workers_n))):  # #6589: a failed start waits out its backoff; local.flow.priority-admission: a retained session also waits for a slot while a priority head does
                return True
            if h is None:
                if procs.free_gb is not None and DISK_FLOOR_GB[0] and (free := procs.free_gb()) < DISK_FLOOR_GB[0] and procs.thin is not None \
                        and not THIN_EPISODE[0] and _now() - THINNED_AT[0] >= THIN_EVERY_S:  # local.disk.thin-snapshots-before-holding: what a sweep freed may be pinned by a snapshot
                    THINNED_AT[0], THIN_EPISODE[0] = _now(), True
                    err = procs.thin(int(DISK_THIN_GB[0] * 1e9))
                    after = procs.free_gb()
                    journal.append("queue", lane=lane["id"], step=s["step"], state="disk-thinned",
                                   detail=f"{free:.0f} GB free before, {after:.0f} GB after" + (f"; thinning failed: {err}"[:200] if err else ""))
                if worker_cli.HELD[0]:  # local.run.worker-cli-current: a revoked sign-in would end every session 'gone' at once
                    if not s.get("auth_held"):
                        s["auth_held"] = True
                        store(lane)
                        journal.append("queue", lane=lane["id"], step=s["step"], state="auth-hold",
                                       detail="the worker's Claude sign-in is revoked: no new session until a probe passes")
                    return False
                s.pop("auth_held", None)
                if procs.free_gb is not None and DISK_FLOOR_GB[0] and (free := procs.free_gb()) < DISK_FLOOR_GB[0]:
                    why = f"{free:.0f} GB free, under the floor of {DISK_FLOOR_GB[0]:g} GB: no new lane starts"
                    DISK_HELD.append(lane["id"])
                    if not s.get("disk_held"):  # a row when the lane is first held, not at every figure the disk reads
                        s["disk_held"] = why
                        store(lane)
                        journal.append("queue", lane=lane["id"], step=s["step"], state="disk-hold", detail=why)
                    return False
                s.pop("disk_held", None)
                THIN_EPISODE[0] = False  # the floor is met: the next low reading is a new episode
            if s.get("rules_wait") == s.get("head", "") and DRAIN[0]:  # refused by newer rules, the re-exec is coming: no start, no row until then
                return False
            s["trees"], s["trees_at"] = procs.trees(_others(lane, handles, procs, lanes)), time.strftime("%Y-%m-%dT%H:%M:%S")  # #8256: after the slot, in-flight, backoff, disk and claim-free gates (a lane that cannot start costs no git call); before the claim
            if not claim(lane, s):  # sent in the file, under the queue lock, BEFORE the brief is read: `queue add` joins only a queued step
                return True
            if h is None and s.get("handoff"):
                _reopen_brief(lane, s)
            bp = Path(brief_of(s))
            # alert 544: a brief written for the owner's session, made the worker's. SECURITY: only the owner's hand-written brief may
            # inline from [jail].inline_paths; a resume brief carries findings (the worker's own words) and inlines nothing
            fixed, notes = brief_tool.for_worker(bp.read_text(), lane["id"], allow=() if s.get("resume_brief") else procs.inline_paths, rulings=waiting.rulings_for(lane["id"]))
            if notes:
                bp.write_text(fixed)  # in place, so a fix round appends to the same text
                journal.append("queue", lane=lane["id"], step=s["step"], state="brief-inlined", detail="; ".join(notes)[:300])
            if bad := brief_preflight(fixed, lane["id"], procs.jail_gh):  # #6495: before a session is spent
                return block(s, "the brief asks for what a managed worker cannot do; " + " / ".join(bad), actions=("retry", "park"))
            if not s.get("resume_brief") and procs.root:  # the worker has no gh: its milestone's issues ride in the brief (after the preflight, which scans the brief's own asks)
                try:
                    from fichero_builder import issue_actions
                    if more := issue_actions.brief_block(fixed, procs.root):
                        bp.write_text(fixed.rstrip("\n") + "\n" + more)
                        journal.append("queue", lane=lane["id"], step=s["step"], state="brief-issues", detail="the milestone's issues appended to the brief")
                except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as e:
                    return block(s, f"the milestone's issues could not be fetched for the brief: {e}"[:300], actions=("retry", "park"))
            if h is not None and (s.get("model_up") or s.get("sized") or s.get("model_role") or lane.get("session_model_up")):  # a model-up round is a session of its own: never the lane's live one, and never left running for the next step
                procs.stop(lane)
                del handles[lane["id"]]
                lane["feed"], h = "", None
                journal.append("queue", lane=lane["id"], step=s["step"], state="session-fresh", detail=(f"this step runs on {s.get('model_up') or s['sized']}: a session of its own" if s.get("model_up") or s.get("sized")
                               else f"this step runs on the {s['model_role']} role: a session of its own" if s.get("model_role")
                               else f"the live session was started for another step's round on {lane['session_model_up']}: this step runs on the lane's model"))
            if h is None:
                lane["seq"] += 1
                handles[lane["id"]] = procs.start(lane, s)
                lane["session_model_up"] = s.get("model_up") or s.get("sized", "") or s.get("model_role", "")
                lane["session_pid"] = getattr(handles[lane["id"]], "pid", 0)  # #6589: a restarted loop adopts a session whose window was renamed by this pid
                s["session"], lane["session_steps"] = "fresh", 0
            else:
                if not s.get("stacked_on") and (why := procs.rebase(lane)):  # a stacked step stays on the head under it
                    if work.REBASE_CONFLICT not in why:
                        if not s.get("rebase_auto"):  # rule rebase-boilerplate: the first rebase refusal is retried once by the rule; a second is the manager's
                            s["rebase_auto"] = True
                            journal.append("queue", lane=lane["id"], step=s["step"], state="retry", rule="rebase-boilerplate", detail=f"retried once by the rule: {why[:200]}")
                            move(s, "queued", why)
                            return True
                        return block(s, why)
                    # run.rebase-conflict-fix-round: the live session gets the step with the conflict to resolve first, not a block
                    head_line, text = why.split(work.REBASE_CONFLICT, 1)
                    lane["seq"] += 1
                    procs.send(lane, Path(brief_of(s)).read_text().rstrip("\n") + "\n\n" + fix_text(s["step"], "rebase", text))
                    journal.append("queue", lane=lane["id"], step=s["step"], state="conflict-told", detail=head_line[:300])
                    lane["session_step"], lane["session_head"] = s["step"], procs.head_of(lane)
                    move(s, "sent", f"message {lane['seq']}, with a conflict to resolve first: {head_line}")
                    return True
                lane["seq"] += 1
                if not s["rounds"] and not s.get("resume_brief"):
                    s["session"] = "kept"
                procs.send(lane, Path(brief_of(s)).read_text())  # a send-back or a fix round writes it (review 2026-11-02: the finding never reached a live session)
        except (RuntimeError, OSError, ValueError, KeyError) as e:  # a refusal is a row, never a traceback
            if rules_error(e):  # the loop's own old code: the step waits queued for the re-exec, never blocked
                first = s.get("rules_wait") != s.get("head", "")
                s["rules_wait"] = s.get("head", "")
                if first:
                    move(s, "queued", f"rules newer than this code: {e}")
                else:  # no follow helped: back to queued without a row per tick
                    s["state"] = "queued"
                    store(lane)
                if first and rules_newer_follow(e, getattr(procs, "root", "") or ""):  # local.safe.follow-before-refuse: no alert
                    return True
                if first:  # one follow and one alert per head, not one per tick
                    got = _follow_now(getattr(procs, "root", "") or "")
                    alert(lane["id"], s["step"], f"the loop's code refuses the rules ({str(e)[:150]}); the step waits queued (follow: {got or 'none'})", str(journal.path()), [])
                return True
            return block(s, f"the step could not start: {e}")
        lane["session_step"], lane["session_head"] = s["step"], procs.head_of(lane)  # what an adopting loop checks (items: step and head must match)
        move(s, "sent", f"message {lane['seq']}")
        return True
    if s["state"] == "sent":
        row = waiting.note_session(s, procs.row(lane))  # #8491: the writer's session id, for a resume
        if row is None and SILENT_MIN[0] > 0 and _now() - s.get("entered_at", _now()) >= SILENT_MIN[0] * 60 \
                and (why := procs.silent_run(lane, SILENT_MIN[0] * 60)):
            # local.run.silent-run-restarts (2026-12-06 uds-path-fits: "sent (message 1)" for 2 h, its run's log one shell-init line)
            tail = procs.last_output(lane)  # before the kill: the pane goes with its window
            journal.append("queue", lane=lane["id"], step=s["step"], state="silent-run", tail=tail, detail=why[:300])
            out(f"{lane['id']}: step {s['step']} silent, its run is killed and the step restarts: {why}")
            procs.kill_run(lane)
            procs.stop(lane)
            procs.end_start(handles.pop(lane["id"], None))
            lane["feed"] = ""
            s["restarts"] += 1
            if s["restarts"] > RESTARTS:
                return start_error_block(block, lane, s, f"the worker went silent {s['restarts']} times on this step", tail, evidence=tail)
            start_backoff(lane, s, "the worker ended 'gone' (silent)")
            move(s, "queued", f"the worker ended 'gone': silent, {why}: a new session after {s['start_after'] - _now():.0f} s")
            return True
        if row is None:
            live = procs.session_live(lane)  # True, False, or None when the window list could not be read: unknown counts nothing
            starting = (hh := handles.get(lane["id"])) is not None and getattr(hh, "poll", lambda: 0)() is None
            if live is False and starting and _now() - s.get("entered_at", 0) < START_SLOW_S:
                # 2026-11-28 spec-view-choosers: its start runs the code index before `builder run`, which took over 8 min at load 120;
                # the 300 s grace stopped it as "no session" three times, and each restart added an indexer. While the start's own
                # process lives, no window yet is a slow start, up to START_SLOW_S
                return True
            if live is False and _now() - s.get("entered_at", 0) < START_GRACE_S and not _refusal(procs.last_output(lane)):
                # 2026-11-27 spec-retag: its `builder run` took ~2 min to open the window (sent 14:39:06, window 14:41:23); two misses
                # had already stopped it (14:41:00), so the run opened the window and ended it at once as lane-done, six times. A run that
                # refused its start says so in its output and blocks below at once; with no refusal, a young step's missing window is a slow start.
                return True
            if live is False:  # local.run.sent-needs-a-live-session: a shell in the window is no session
                lane["sent_misses"] = lane.get("sent_misses", 0) + 1
                if lane["sent_misses"] < 2:
                    store(lane)
                    return True
                lane["sent_misses"] = 0
                tail = procs.last_output(lane)  # before the stop: the pane goes with its window
                journal.append("queue", lane=lane["id"], step=s["step"], state="sent-no-session", tail=tail,
                               detail="the window runs no session: the step is queued again from its tree")
                procs.stop(lane)
                procs.end_start(handles.pop(lane["id"], None))  # 2026-11-28: seven given-up starts' index builds ran on, at load 120
                lane["feed"] = ""
                if refused := _refusal(tail):  # a start the run refuses (a config gap) is never three rounds of 'gone'
                    return _refused_block(block, s, refused, tail)
                s["restarts"] += 1
                if s["restarts"] > RESTARTS:
                    return start_error_block(block, lane, s, f"the step lost its session {s['restarts']} times", tail, evidence=tail)
                start_backoff(lane, s, "no session was at work on it")
                move(s, "queued", f"no session was at work on it: a new session after {s['start_after'] - _now():.0f} s")
                return True
            if live is True and lane.get("sent_misses"):
                lane["sent_misses"] = 0
                store(lane)
            if _now() - max(s.get("entered_at", _now()), journal.session_progress(lane["id"]) or 0) >= SENT_H[0] * 3600 and not s.get("sent_alerted"):  # #8259: a session that wrote to its log lately is not silent
                s["sent_alerted"] = True
                alert(lane["id"], s["step"], f"sent {SENT_H[0]:g} h ago with no word from the session", str(journal.STATE / "journal.jsonl"), ["retry", "park"])
                store(lane)
            return True
        if waiting.is_blocked(row):  # #8259: `BLOCKED:` or `WAITING: dependency:`
            # local.speed.blocked-is-set-aside (#7762): the worker ended with `BLOCKED: <step or issue>: <what is missing>`: work that has not
            # landed, not a question. No ask alert: the step is parked behind its lane's other steps and the hourly parked sweep takes it up
            _park(lane, s, row["waiting"])
            journal.append("auto", rule="blocked-parks", lane=lane["id"], step=s["step"], detail=f"the worker named a precondition that has not landed: parked, no alert: {row['waiting'][:200]}")
            store(lane)
            return True
        if row.get("waiting") and s.get("waiting") and same_blocker(s["waiting"], row["waiting"]):
            # local.speed.repeat-waiting-is-not-retried: the unanswered question again: its text joins the first alert's file, the step is parked, no new alert
            q = journal.STATE / f"question-{lane['id']}-{s['step']}.txt"
            with q.open("a") as f:
                f.write(f"REPEAT: {row['waiting']}\n")
            _park(lane, s, f"asked again with no answer: {row['waiting'][:200]}")
            journal.append("auto", rule="waiting-repeat-parks", lane=lane["id"], step=s["step"], detail=f"the same blocker asked again: parked, no new alert: {row['waiting'][:200]}")
            store(lane)
            return True
        if row.get("waiting"):  # #6855: the worker ended its turn with `WAITING: <question>`: one ask alert, and the step waits for an answer
            s["waiting"] = row["waiting"]
            return block(s, f"WAITING: {row['waiting']}", ("send-back", "retry", "park"), quiet=(q := waiting.tool_retry(row, s, lane["id"]))) or q  # a quiet one is progress: the tick goes on to its retry
        if s.get("read_only"):  # a burn triage: it writes no code, so its DONE lands it with no commit, check or train
            return burn.land_read_only(procs, lane, s, row, handles, chains, block, move)
        if not row.get("moved") and not procs.ahead_of_origin(lane): return done_range.tell_back(block, lane["id"], s, *procs.range_state(lane))  # noqa: E701  #6507: a retried batch's commits predate this session; #8259: told back once
        s.update(context=row.get("context") or 0, window=row.get("window") or 0, model=row.get("model") or "", left=row.get("left") or [], **{k: round(s.get(k, 0) + row[k], 4) for k in ("usd", "seconds", "turns") if row.get(k) is not None}, **({"tokens_first": row["tokens_first"]} if row.get("tokens_first") is not None and "tokens_first" not in s else {}))  # #8216: usd, seconds and turns summed over every attempt, tokens_first the first one: they feed `builder model-report`
        if bad := [x["part"] for x in s["left"] if x["part"] not in parts_of(Path(s["brief"]).read_text())]:  # before any check or push
            s["left"] = []
            return block(s, f"the worker left part(s) {bad} that the brief does not have (its parts: {sorted(parts_of(Path(s['brief']).read_text()))}); "
                            "send it back to name the parts it did not do, or retry")
        s.pop("train_cleared", None)  # new work: an earlier train's clearance does not cover it
        move(s, "done", "")
        if moved := tree_check(lane, s, handles, procs):  # an alert to read; the step goes on: the stray write was not in its tree
            stray_alert(lane["id"], s["step"], moved)
        if lane_priority.yields(lane, handles):  # local.flow.priority-yield-at-done: the head and the checks stay; a red becomes a fix brief for a later session
            _close_idle(lane, s, handles, procs, "a priority head waits for the slot")
    if s["state"] == "done" and not s.get("train_cleared") and (lane["paused"] or next((x.get("paused") for x in load() if x["id"] == lane["id"]), False)):
        # manager 2026-11-02: a paused lane is never checked; its DONE head waits for `queue resume`. A step a train cleared is not
        # checked again: it lands below whatever the pause (2026-12-03: three paused lanes held `cleared by train-...: lands next`)
        lane["paused"] = True
        checked = f"{time.strftime('%Y-%m-%d')} {s.get('head', '')}"  # nothing writes a paused tree: one `git cherry` a lane a day a head, never one a tick
        if lane.get("paused_done_checked") == checked or str(lane.get("paused_done_told", ""))[:10] >= time.strftime("%Y-%m-%d"):
            return False
        lane["paused_done_checked"] = checked
        store(lane)
        if procs.ahead_of_origin(lane):  # one alert a lane a day
            lane["paused_done_told"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            store(lane)
            behind = _behind(f"{lane['id']}/{s['step']}")
            alert(lane["id"], s["step"], f"{lane['id']} is paused with a DONE head {s.get('head', '')[:9]} whose commits are not on integration; "
                                         + (f"{', '.join(behind)} wait behind it; " if behind else "") + "resume it to check and land them, or park the step", str(journal.STATE / "queue.json"), ["resume", "park"])
        return False

    h0 = s.get("head", "")

    def stage_cb(stage: str) -> None:
        move(s, stage, "", only_head=h0)  # a `builder done` at a newer head took the step: this old chain must not write its stale copy back over it

    def chain() -> dict:
        try:
            return procs.chain(lane, s, stage_cb)
        except Exception as e:  # noqa: BLE001 - one lane's bug is that lane's error, never the loop's death (2026-11-03: an AttributeError killed it on every ladder)
            if rules_newer_follow(e, getattr(procs, "root", "") or ""):  # local.safe.follow-before-refuse: the new process checks it
                return {"ok": False, "kind": "rules-newer", "why": str(e)[:300]}
            journal.append("loop", state="lane-error", lane=lane["id"], step=s["step"], detail=traceback.format_exc()[-1500:])
            return {"ok": False, "kind": "error", "why": f"{type(e).__name__}: {e}", "crash": True}  # the builder's bug: no environment retry
    if back is None and fut is None and s["state"] == "done" and not s.get("train_cleared") and train_on(procs) and procs.premerge is not None:
        told_at_done(lane, s, procs)
    if back is None and fut is None and s["state"] == "done" and s.get("train_cleared"):
        # 2026-11-26 train-20261126-181343: a cleared step ran a whole new ladder and review over a moved base, was NOT READY, and held
        # the other two cleared steps behind it. The train is the verdict: the head is merged onto the land branch and pushed at once
        tid = s["train_cleared"]
        if procs.on_branch(lane, s["head"]):  # every commit is already upstream (2026-12-11: four cleared steps stayed `done` for hours): nothing to land
            rc, output = 0, ""
        else:
            rc, output = (procs.land_cleared or (lambda ln, hd, p, t, k: procs.landed(ln, hd, p)))(lane, s["head"], push, tid, f"{lane['id']}/{s['step']}")
        if rc and TRAIN_CONFLICT in output and not off_cursor:  # off the cursor a conflict fix round would sit `queued` behind it: it blocks below
            s.pop("train_cleared", None)
            back = {"ok": False, "kind": "conflict", "why": f"cleared by {tid}, but it no longer merges onto the land branch", "findings": output.split(TRAIN_CONFLICT, 1)[-1]}
        elif rc:
            s["was_cleared"] = s.pop("train_cleared", None)  # blocked, it no longer holds the train's later steps (train_waits); "already-landed" now means landed
            return block(s, f"cleared by {tid}; the landing refused: {output}")
        else:
            r = {"ok": True, "head": s["head"], "landed_by_train": tid, "review": s.get("review") or ""}
    if back is not None:
        r = back
    elif s["state"] == "done" and s.get("train_cleared") and fut is None:
        pass  # landed above
    elif chains is None:
        r = chain()
    elif fut is None:
        if DRAIN[0] and DRAIN_GRACE_S[0] is not None:  # local.safe.drain-has-a-short-clock: queued checks still start under the grace
            DRAIN_SINCE[0] = DRAIN_SINCE[0] or time.time()
            if time.time() - DRAIN_SINCE[0] >= DRAIN_GRACE_S[0]:
                return True  # the re-exec comes at the end of this tick; the check starts on the new code
        elif DRAIN[0]:  # new code waits: no new chain starts, so the loop can re-exec between chains
            DRAIN_SINCE[0] = DRAIN_SINCE[0] or time.time()
            if time.time() - DRAIN_SINCE[0] < DRAIN_MAX_S:
                if lane.get("drain_head") != s.get("head"):  # one row per head: the wait is visible (2026-11-11: ux's retry and done sat 5 h with no row)
                    lane["drain_head"] = s.get("head")
                    journal.append("queue", lane=lane["id"], step=s["step"], state="drain-held",
                                   detail=f"new code on disk: the chain waits for the loop's re-exec (at most {DRAIN_MAX_S // 60} min; a live worker session holds it off)")
                    store(lane, expect=(s["step"], s.get("head", "")))
                return True
            # past the cap: one row per lane and head, and still no chain starts, so the first tick with none running re-execs (#6589)
            if lane.get("drain_expired_head") != s.get("head"):
                lane["drain_expired_head"] = s.get("head")
                journal.append("queue", lane=lane["id"], step=s["step"], state="drain-expired", detail=f"waited {DRAIN_MAX_S // 60} min for a re-exec: no chain starts before it, which comes at the first tick with no chain running")
                store(lane, expect=(s["step"], s.get("head", "")))
            drain_alert(chains)
            return True
        if (hold := journal.manual_hold()) and touches_build(lane, s, getattr(procs, "root", None)):
            # owner 2026-11-06: a held Xcode build rung sat on the only chain worker for an hour; a batch that would build waits HERE,
            # holding no worker, one `held` row per head, and starts by itself once the person's hold ends
            if lane.get("held_head") != s.get("head"):
                lane["held_head"] = s.get("head")
                journal.append("queue", lane=lane["id"], step=s["step"], state="held", detail=f"waits for the heavy-lock hold ({hold[:80]}): its batch builds Swift")
                store(lane, expect=(s["step"], s.get("head", "")))  # review 116: a newer `builder done` saved meanwhile wins
            return True
        running = [k for k, f in chains.items() if k not in ("pool", lane["id"]) and not f.done()]
        free = chains["pool"]._max_workers - len(running)
        # 2026-11-27: canvas-organize, code-audit, console and perf-optimize waited 1-2 h for a chain worker while lanes that became ready
        # later took each freed one (green-first order); the lanes waiting longest now go first
        mine = lane.get("waiting_since") or _now()
        older = [x["id"] for x in load() if x["id"] != lane["id"] and x["id"] not in running and x.get("waiting_since") and x["waiting_since"] < mine
                 and not x.get("paused") and x["cursor"] < len(x["steps"]) and x["steps"][x["cursor"]]["state"] in ("done", "checking", "reviewing")
                 and not x["steps"][x["cursor"]].get("retry_of")]  # #6506 still: an alert's retry never goes before a fresh done
        # owner 2026-11-27 (lanes stay 9): a chain takes a worker only when no other chain already waits for a ladder slot; ready checks
        # wait here, in waiting_since order, instead of pinning workers in the slot wait (9 workers on 4 slots: up to 5 pinned)
        slot_wait = [x for x, w in dict(work.SLOT_WAITING).items() if x != lane["id"] and w["busy"] and not w.get("stale")]  # a file clash with a free slot holds only its own chain; a stale waiter (check_stall) none
        if free <= 0 or len(older) >= free or slot_wait:  # #6506: held HERE (one row per head), never queued FIFO in the pool
            if (told := (str(journal.STATE), lane["id"], s.get("head", ""))) not in WAIT_TOLD:  # one row per head and process: a restarted loop says it again
                WAIT_TOLD.add(told)
                journal.append("queue", lane=lane["id"], step=s["step"], state="waiting-for-worker",
                               detail=f"waiting for a chain worker ({len(running)} running: {', '.join(sorted(running))}; [loop].lanes = {chains['pool']._max_workers}"
                                      + (f"; {len(older)} waited longer: {', '.join(sorted(older))}" if older else "")
                                      + (f"; {', '.join(slot_wait)} already waits for a ladder slot" if slot_wait else "") + ")")
            if not lane.get("waiting_since"):
                lane["waiting_since"] = mine
                store(lane, expect=(s["step"], s.get("head", "")))
            return True
        if lane.pop("waiting_since", None) is not None:
            store(lane, expect=(s["step"], s.get("head", "")))
        s.pop("retry_of", None)
        chains[lane["id"]] = chains["pool"].submit(chain)
        chains[lane["id"]].head = s.get("head", "")
        return True
    else:
        f = chains.pop(lane["id"])
        r = f.result()
        if (ran := getattr(f, "head", h0)) != h0:  # the chain ran on an OLDER head: a `builder done` at a newer one cancelled it. It ends silently: no alert, no tell, no finding (manager 2026-11-03)
            journal.append("queue", lane=lane["id"], step=s["step"], state="stale-result", detail=f"the check of {ran[:9]} was cancelled by {h0[:9]}: dropped without a word")
            return True
    if r.get("kind") in ("rules-newer", "drain-held"):  # local.safe.follow-before-refuse, #8091: the step goes again on the new code, no round
        s["state"] = "done"
        s.pop("settling", None)
        store(lane, expect=(s["step"], h0))
        return True
    if r.get("kind") == "already-landed" and s.get("was_cleared"):  # 12-18 15:55: a cleared step's landing errored (RPC failed), yet origin has every commit: it LANDED
        r = {"ok": True, "head": s.get("head", ""), "landed_by_train": s.setdefault("train_cleared", s.pop("was_cleared")), "review": s.get("review") or ""}
    # the ONE claim of the chain's outcome: a compare-and-set of (step, head) under the queue lock. Every write a chain makes to the step is `store(expect=...)`
    # (the stage callbacks above, this claim); after it the step is `settling`, which `builder done` refuses, so no outcome below (landed, blocked, a fix brief) can overwrite a newer head, and no unlocked read decides anything (review -92/-94/-96).
    if not r["ok"] or not r.get("head"):
        s["settling"] = True
        if r.get("head"):
            s["checked_head"] = r["head"]  # the head the check judged: a retry re-runs it from the failed rung instead of a fresh session (2026-11-11)
    else:
        s["head"], s["settling"] = r["head"], True
    s.pop("retry_rungs", None)
    if not store(lane, expect=(s["step"], h0)):
        journal.append("queue", lane=lane["id"], step=s["step"], state="stale-result", detail=f"the check of {h0[:9]} ended after a newer head took the step: dropped")
        return True
    if r["ok"] and r.get("held") and PER_STAGE[0] and not s.get("part2"):  # a split step lands per step (push_part2, #6849); cheap rungs green: the step waits for its stage's one review (local.speed.one-review-per-stage)
        carry_head(lane["steps"], lane["cursor"])
        if lane["cursor"] + 1 < len(lane["steps"]):
            lane["cursor"] += 1
        move(s, "held", f"cheap rungs green at {s['head'][:9]}; waits for its stage's review")
        return True
    if r["ok"]:
        part2_commits = ""
        if s.get("part2"):  # #6849: the rest of a split goes to origin BEFORE the core lands, so it can never be lost with the worktree
            rc, part2_commits = procs.push_part2(lane, s["part2"])
            if rc:
                return block(s, f"the split branch {s['part2']} was not pushed: {part2_commits}")
        if train_on(procs) and not s.get("train_cleared") and s.get("train_finding") and s.get("train_red_head") == r["head"]:
            # local.train.sent-back-keeps-its-finding: a train judged this head red; green cheap rungs do not send it to another train
            ev = journal.STATE / f"train-finding-{lane['id']}-{s['step']}.txt"
            ev.write_text(s["train_finding"] + "\n")
            return block(s, f"the merge train sent {r['head'][:9]} back and the head is unchanged: it boards a train again at a new head or after a retry",
                         evidence=str(ev), red=True)
        if train_on(procs) and not s.get("train_cleared"):  # green on the cheap rungs: the expensive ones run once, for every waiting step (local.train.*)
            s.pop("train_id", None)
            s["train_since"] = _now()
            s["review"] = r.get("review") or ""  # the reviewer's text: the train's landing files its Simplify notes (#7311)
            s["owed"] = list(r.get("owed") or [])  # the whole-tests dirs its ladder left to the train (local.train.whole-tests-against-base)
            move(s, "train", f"green on the cheap rungs at {r['head'][:9]}; waits for a merge train")
            return True
        s["product"] = bool(procs.touches_product(lane, r["head"]))  # BEFORE landing: origin/integration is still the base; kept by the landing's one store
        rc, output = (0, "") if r.get("landed_by_train") else procs.landed(lane, r["head"], push)
        if rc:
            return block(s, output)
        if lane.get("kind") == "external" and s.get("land_tree"):
            err = procs.tell(lane, f"LANDED {r['head'][:9]}: rebase onto origin/integration at your next step boundary.")
            journal.append("queue", lane=lane["id"], step=s["step"], state="told" if not err else "tell-refused", detail=err or "LANDED")
            procs.after_land(lane, s, r["head"])
        left_parts = {}
        if s.get("left"):  # the worker's "PART x left: why" lines: the parts it did not do are the lane's next step, the rest landed
            have = parts_of(Path(s["brief"]).read_text())
            left_parts = {x["part"]: x["why"] for x in s["left"]}
            gone = {n for p in left_parts for n in have[p][0]}
            s["issues"] = [n for n in s["issues"] if n not in gone]
        left = [] if procs.reconcile else procs.still_open(lane, s)  # the reconcile (below) is off the loop; without one the plain open check
        close_alerts(lane["id"], s["step"], f"the step landed at {r['head'][:9]}")
        for x in lane["steps"][:lane["cursor"]]:  # held siblings of this step's stage: their commits are in this head and its review read them
            if x["state"] == "held" and stage_key(x["step"]) == stage_key(s["step"]):
                land_held(procs, lane, x, r["head"], f"landed with {s['step']} at {r['head'][:9]}", move, chains)
        lane["cursor"] += 1  # ONE write ends the landing: the step is landed and the cursor is past it in the same store, so no `builder done` can run between the two
        if s.get("part2"):  # a split step: its rest is the next step of this lane, so the lane is not landed until it is
            brief = Path(s["brief"]).with_name(f"brief-{lane['id']}-{s['step']}-part2.txt")
            brief.write_text(PART2_BRIEF.format(step=s["step"], part2=s["part2"], commits=part2_commits or "(none listed)"))
            lane["steps"].insert(lane["cursor"], {"step": f"{s['step']}-part2", "brief": str(brief), "issues": [], "waits": [], "state": "queued",
                                                  "head": "", "why": "", "rounds": 0, "restarts": 0, "entered_at": _now()})
            journal.append("queue", lane=lane["id"], step=f"{s['step']}-part2", state="queued", detail=f"the rest of {s['step']}, on the pushed branch {s['part2']}")
        if left_parts:
            name = f"{s['step']}-left"
            while any(x["step"] == name for x in lane["steps"]):
                name += "-2"
            brief = Path(s["brief"]).with_name(f"{slug(lane['id'])}-{slug(name)}.txt")
            have = parts_of(Path(s["brief"]).read_text())
            brief.write_text("\n\n".join(have[p][1] for p in sorted(left_parts)) + "\n")  # the owner's own part text only: the worker's reasons are never in a brief the inliner reads
            lane["steps"].insert(lane["cursor"], {"step": name, "brief": str(brief), "issues": sorted({n for p in left_parts for n in have[p][0]}), "waits": [],
                                                  "state": "queued", "head": "", "why": "", "rounds": 0, "restarts": 0, "entered_at": _now()})
            journal.append("queue", lane=lane["id"], step=name, state="queued",
                           detail=f"part(s) {sorted(left_parts)} left by {s['step']}: " + "; ".join(f"{p}: {w}" for p, w in left_parts.items())[:250])
        if not off_cursor:
            end_session(lane, s, handles, procs)
            moved_on(lane, s["step"])
        train_id = s.pop("train_cleared", "")  # the id of the train that cleared it
        move(s, "landed", f"landed {r['head'][:9]}" + (f" (train {train_id})" if train_id else "") + (" (pushed)" if push else " (not pushed)") + (f"; still open: {', '.join(left)}" if left else ""))
        if push and not off_cursor and lane.get("kind") != "external" and lane["cursor"] >= len(lane["steps"]) and any(x.get("product") for x in lane["steps"]):
            # dev-workflows.run.verify-all (owner 2026-11-03): a MILESTONE's last step landed (a worker lane has no step left) and some step touched the product: ONE verify-all once every lane is idle
            (journal.STATE / VERIFY_PENDING).write_text(r["head"])
        if procs.reconcile and not lane["id"].startswith("burn-"):  # a burn step's issues are settled by its verdicts (burn.landed): the old closer never sees them
            reconcile_landed(procs, lane, s, r["head"], chains)  # owner 2026-11-14: an issue closes when it is done
        elif left:
            journal.append("queue", lane=lane["id"], step=s["step"], state="issue-open", detail=", ".join(left))
        file_simplify_notes(lane, s, r, chains)
        milestone_review(procs, lane, s, r, chains)
        milestone_review_landed(procs, lane, s, r, chains)
        burn.landed(procs, lane, s, r["head"], chains, BUILDS)
        issue_actions_landed(procs, lane, r["head"])
        return True
    if r.get("kind") == "already-landed" and lane.get("kind") == "external":  # #6466 (run.loop-already-landed); a worker lane's step with no commits over origin is never landed (#6589, catalogue-1): it falls to the block below
        close_alerts(lane["id"], s["step"], "already on origin")
        fresh_stop()
        lane["cursor"] += 1
        moved_on(lane, s["step"])
        move(s, "landed", f"already on origin: {r['why']}")
        return True
    if r.get("kind") == "needs-maintainer" and lane.get("maintainer") and APPROVED_PINNED[0] and r.get("approvals", ["maintainer"]) == ["maintainer"]:
        files = pinned_files(r.get("evidence", ""))  # run.loop-auto-approve-pinned: every file the diff names, by blob, never by name alone
        if files and all(APPROVED_PINNED[0].get(f, "?") == procs.blob(lane, s, f) for f in files):
            s["maintainer"], s["approved_head"] = True, s.get("head", "")
            journal.append("queue", lane=lane["id"], step=s["step"], state="auto-approve", detail=f"pinned diff of {', '.join(files)} matches [loop.approved_pinned]: approved by itself")
            move(s, "done", "pinned diff matches [loop.approved_pinned]: the check runs again as the maintainer")
            return True
    if (r.get("kind") in ("needs-maintainer", "weakened-tests", "pinned-new") and s.get("approved_diff")
            and (patch_id(r.get("evidence", "")) == s["approved_diff"] or same_refused_diffs(r, s))):  # the diff the manager approved, at another head: approved by itself
        for k in r.get("approvals") or ["maintainer"]:
            s[k] = True
        s["approved_head"] = s.get("head", "")
        journal.append("queue", lane=lane["id"], step=s["step"], state="auto-approve",
                       detail=f"the pinned diff is the one approved at {s.get('approved_diff_head', '')[:9]} (same patch-id): approved by itself")
        move(s, "done", "the pinned diff is the one already approved: the check runs again with that approval")
        return True
    if r.get("kind") in ("needs-maintainer", "weakened-tests", "red-on-base", "pinned-new", "guard-data"):  # a pinned check or a test changed on purpose: the manager's call
        judged = (r.get("judged") or r.get("head") or s.get("checked_head") or s.get("head", ""))[:9]  # the 9-character head the alert names, as answer() keys it
        once = s.setdefault("reapproved", [])
        if judged and r["kind"] in (s.get("approved_for") or {}).get(judged, []) and f"{judged}:{r['kind']}" not in once:
            # #6589 2026-11-20 (runner-soak blocked 3x at one head): an approve is remembered for the head it judged; the same head and
            # the same reason go on once by themselves, then it blocks as before (an approve that did not take effect must not loop)
            once.append(f"{judged}:{r['kind']}")
            _set_approval(s, r["kind"], r.get("approvals"))
            s["approved_head"] = s.get("head", "")  # the flag counts only at its approved head (_approved): a head set since the approve must not void it
            journal.append("queue", lane=lane["id"], step=s["step"], state="auto-approve", detail=f"{r['kind']} at {judged[:9]} was approved: the same head goes on by itself")
            move(s, "done", f"{r['kind']} at {judged[:9]} was approved already: the check runs again with that approval")
            return True
        s["approve_kind"] = r["kind"]
        s["approvals"] = r.get("approvals") or []  # every reason the refusal listed: one approve sets them all
        changed = refused_files(r.get("findings", "")) or pinned_files(r.get("evidence", ""))  # an approve is the manager's: the alert says what changed
        return block(s, (f"[changed: {', '.join(changed[:6])}] " if changed else "") + r["why"].rstrip(), ("approve", "send-back"), r.get("evidence", ""), red=True)
    if r.get("kind") == "conflict" and s.get("conflict_rounds", 0) < 1 and lane.get("kind") != "external":
        # run.rebase-conflict-fix-round (2026-11-25: 4 steps blocked on "conflict left to a person"): the loop's rebase stopped on a conflict;
        # the lane's worker gets ONE fix round naming the files and the commits that touched them. A second conflict is an alert.
        s["conflict_rounds"] = s.get("conflict_rounds", 0) + 1
        text = fix_text(s["step"], "rebase", r.get("findings") or r["why"])
        files = re.findall(r"(?m)^- (\S+)$", (r.get("findings") or "").split("Conflicting files:\n", 1)[-1].split("\nCommits on ", 1)[0]) if "Conflicting files:" in (r.get("findings") or "") else []
        journal.append("auto", rule="rebase-conflict-to-worker", lane=lane["id"], step=s["step"],  # #6893: answered by the rule, no alert
                       detail="the rebase conflict goes to the worker with its files: " + (", ".join(files) or r["why"][:200]))
        move(s, "red", r["why"])
        live = handles.get(lane["id"])
        if live is not None and procs.alive(live):
            lane["seq"] += 1
            procs.send(lane, text)
            move(s, "sent", f"conflict fix round: {r['why']}")
            return True
        fix = journal.STATE / f"fix-{lane['id']}-{s['step']}-conflict.txt"  # no session: a new one on the brief plus the conflict
        fix.write_text(Path(s["brief"]).read_text().rstrip("\n") + "\n\n" + text + (f"\n\nThe step's branch head is {s['head']}." if s.get("head") else ""))
        s["resume_brief"], lane["feed"] = str(fix), ""
        move(s, "queued", f"conflict fix round, in a new session: {r['why']}")
        return True
    if r.get("kind") != "conflict":
        s.pop("conflict_rounds", None)  # the rebase went through: a later conflict is a new one
    ask = False
    if r.get("kind") in ("red", "not-ready", "refused") and procs.autofix and lane.get("kind") != "external":
        # local.autofix.loop-applies-the-printed-fix: a red whose fix the check prints, of an opted-in class, is one commit and a second check;
        # no worker is asked. A class is tried once for a head (the head it fixed counts too): the same red again goes to the worker.
        head = procs.head_of(lane)
        tried = s.setdefault("autofix_tried", [])
        res = procs.autofix(lane, s, r.get("findings") or r["why"], tuple(sorted({t.split(":", 1)[1] for t in tried if t.startswith(head + ":")})))
        ask = res["ask"]
        if res["rows"]:
            after = procs.head_of(lane)
            tried += [f"{h}:{x['class']}" for x in res["rows"] for h in (head, after)]
            move(s, "red", r["why"])
            move(s, "done", "autofix " + ", ".join(x["class"] for x in res["rows"]) + ": the check runs again, no message to the worker")
            return True
    capped = s.get("fix_rounds", 0) >= MAX_ROUNDS[0]
    if r.get("kind") in ("red", "not-ready", "refused") and not ask and capped and lane.get("kind") != "external":
        # local.speed.rounds-are-capped-per-step: the step's own count, kept across sessions and retries; only a manager's answer clears it
        every = "\n".join(f"round {i}: {f}" for i, f in enumerate(s.get("fix_findings", []), 1))
        spent = f"fix rounds spent ({s['fix_rounds']} of [loop].max_rounds): {r['why']}"
        block(s, f"{spent}\nladder log: {r.get('evidence', '')}\nevery finding:\n{every}\nlast: {r.get('findings', '')}".strip(), ACTIONS,
              evidence="", red=True)  # the question file above is the evidence: it lists every round
        # #6893: parked with that one alert, so the lane goes on to its next step; the alert's answer sends it again
        _park(lane, s, spent)
        journal.append("auto", rule="fix-rounds-spent-parks", lane=lane["id"], step=s["step"], detail=f"fix rounds spent: parked with one alert: {r['why'][:200]}")
        store(lane)
        if off_cursor or lane["cursor"] >= len(lane["steps"]) or lane["steps"][lane["cursor"]] is s:
            return False
        # local.rework.two-rounds-then-set-aside (#7762): the lane's next step starts in the same tick
        return tick_lane(lane, procs, handles, workers_n, push, out, chains)
    if r.get("kind") in ("red", "not-ready", "refused") and not ask and s["rounds"] < ROUNDS and lane.get("kind") != "external":  # external: an alert
        move(s, "red", r["why"])  # the failed check is its own state with its rung; the fix brief below moves the step on
        if (again := s.pop("retry_of", None)) and again == s.get("red_head"):
            # #6893: a retried head red again is the worker's: its findings go back in a fix round, no new alert
            journal.append("auto", rule="repeat-red-to-worker", lane=lane["id"], step=s["step"], detail=f"red again at the retried head {again[:9]}: the findings go to the worker")
        text = split_text(lane["id"], s["step"], r.get("findings") or "")
        if text:
            s["part2"] = f"{lane['id']}-part2"  # the next step's brief carries the note when this one lands
            journal.append("queue", lane=lane["id"], step=s["step"], state="split", detail=f"over the file bound: the core stays, the rest goes to {s['part2']}")
        else:
            text = fix_text(s["step"], r["kind"], r.get("findings") or r["why"])
        send_fix(lane, s, text, r.get("findings") or r["why"], r["why"], procs, handles, move)
        return True
    judged = s.get("head") or s.get("checked_head", "")
    if r.get("kind") == "error" and not r.get("crash") and lane.get("kind") != "external" and s.get("env_retry_head") != judged:
        # #6893: a check that could not run (runner, network, fetch) is run once more at once by the rule; the same error again at that head
        # is an alert as before: a worker cannot fix a runner
        s["env_retry_head"] = judged
        journal.append("auto", rule="environment-red-retries", lane=lane["id"], step=s["step"], detail=f"retried at once at {judged[:9]}: {r['why'][:200]}")
        move(s, "done", f"environment red, retried at once: {r['why']}")
        return True
    # an external lane fixes its own reds: send-back (findings to its pane, its next done re-takes); park keeps the lane too
    acts = ("send-back", "retry", "park") if lane.get("kind") == "external" else ACTIONS
    auto = (lane.get("kind") == "external" and bool(s.get("land_tree")) and r.get("kind") in ("red", "not-ready", "refused")
            and s.get("auto_sb", 0) < AUTO_SEND_BACKS)  # the cap spent, the alert comes as before
    return block(s, f"{r['why']}\n{r.get('findings', '')}".strip(), acts, evidence=r.get("evidence", ""), auto_send_back=auto, red=r.get("kind") in ("red", "not-ready", "refused"))


def pinned_files(diff_path: str) -> list[str]:
    """The paths a pinned diff file names (`diff --git a/X b/X`); [] when it cannot be read."""
    try:
        return list(dict.fromkeys(re.findall(r"(?m)^diff --git a/(\S+) b/", Path(diff_path).read_text())))
    except OSError:
        return []


BLOCKER = re.compile(r"#\d+|\b(?=[0-9a-f]*\d)[0-9a-f]{7,40}\b|[\w./-]+/[\w.-]+\.\w{1,5}\b|\b[\w-]+\.(?:py|md|sh|toml|swift|json|yml|yaml|html|txt)\b|\blocal\.[\w.-]*[\w-]")  # an issue number, a commit, a file or a behaviour id


def same_blocker(old: str, new: str) -> bool:
    """local.speed.repeat-waiting-is-not-retried: two WAITING texts name the same blocker when they share an issue number, a commit, a file
    or a behaviour id; a text that names none is never a repeat."""
    return bool(set(BLOCKER.findall(old)) & set(BLOCKER.findall(new)))


def _dependents(lane: dict, s: dict) -> list[dict]:
    """The steps of the lane that wait for `s`, and those that wait for them (`waits`), in lane order; a landed step is not one."""
    names, out = {s["step"]}, []
    for x in lane["steps"]:  # a step waits only for earlier ones, so one pass in lane order finds the whole chain
        if x is not s and x["state"] != "landed" and names & set(x.get("waits") or ()):
            names.add(x["step"])
            out.append(x)
    return out


def _to_end(lane: dict, s: dict) -> None:
    """`s` to the end of its lane, its dependents behind it in their order: a step never ends up behind one that waits for it."""
    moved = [s, *_dependents(lane, s)]
    lane["steps"][:] = [x for x in lane["steps"] if x not in moved] + moved


def _park(lane: dict, s: dict, why: str, row: bool = True) -> None:
    """The step to the end of its lane as `parked` (#6466): the lane's cursor then names the batch behind it, so nothing freezes.
    One `queue` row; the caller saves."""
    _to_end(lane, s)
    s["state"], s["why"], s["entered_at"] = "parked", why[-500:], _now()
    for k in ("blocked_at", "settling"):
        s.pop(k, None)
    row and journal.append("queue", lane=lane["id"], step=s["step"], state="parked", detail=why[-300:])


def repeated_brief(lane_id: str, step: str, text: str) -> str:
    """local.queue.add-refuses-a-repeated-brief: the step of the lane (landed or not, not `step` itself) whose kept brief has this
    text, '' when none; whitespace at the ends does not count."""
    want = text.strip()
    lane = next((x for x in load() if x["id"] == lane_id), None)
    for s in (lane or {}).get("steps", []):
        try:
            if s["step"] != step and Path(s.get("brief", "")).read_text().strip() == want:
                return s["step"]
        except OSError:
            continue
    return ""


def continuation(lane_id: str, step: str, left: str) -> str:
    """What a continuation of `step` is told beyond the repeated brief: each step the lane landed since `step` was first sent (its
    landed head: sha, subject and files), then what is left."""
    rows = journal.rows()
    start = next((r["ts"] for r in rows if r.get("event") == "queue" and r.get("lane") == lane_id and r.get("step") == step and r.get("state") == "sent"), "")
    lane = next((x for x in load() if x["id"] == lane_id), {})
    lines = [f"## Continues {step}", "", "Landed since it began:"]
    for r in rows:
        if r.get("event") != "queue" or r.get("lane") != lane_id or r.get("state") != "landed" or (start and r.get("ts", "") < start):
            continue
        sha = (re.match(r"landed ([0-9a-f]{7,40})", r.get("detail", "")) or [None, ""])[1]
        if not sha:
            continue
        g = ["git", "-c", "safe.directory=*", "-C", lane.get("worktree", ".")]
        subj = subprocess.run(g + ["log", "-1", "--format=%h %s", sha], capture_output=True, text=True).stdout.strip() or sha
        files = subprocess.run(g + ["show", "--name-only", "--format=", sha], capture_output=True, text=True).stdout.split()
        lines.append(f"- {r.get('step')}: {subj}" + (f" ({', '.join(files[:20])})" if files else ""))
    if len(lines) == 3:
        lines.append("- nothing yet")
    return "\n".join(lines + ["", "Left:", left.strip()])


def move_lane(lane_id: str, to: int | None) -> str:
    """`builder queue move --lane L --to N` with no `--step` (builder-console.control.lanes-and-steps): the lane goes to index N of the
    queue's lanes (clamped to the list). '' or why; one `queue` row `lane-moved`."""
    with journal.Lock("queue"):
        lanes = load()
        lane = next((x for x in lanes if x["id"] == lane_id), None)
        if lane is None or to is None:
            return f"no lane {lane_id!r}" if lane is None else "move needs --to"
        lanes.remove(lane)
        at = min(max(0, to), len(lanes))
        lanes.insert(at, lane)
        save(lanes)
        journal.append("queue", lane=lane_id, step="-", state="lane-moved", detail=f"to place {at + 1} of {len(lanes)}")
    return ""


def reorder(lane_id: str, step: str, action: str, to: int | None = None, why: str = "") -> str:
    """`builder queue move|park|unpark` (#6467): among the steps from the cursor on, `move` puts a queued or parked step at
    index `to` of the lane's steps (clamped: below the cursor = the cursor's place, past the end = last); `park` sends a queued or blocked one to the end as parked; `unpark` makes a parked one queued where it is. A landed step, the cursor's step in flight, or a missing one is refused. '' or why; one `queue` row (moved, parked, unparked)."""
    with journal.Lock("queue"):
        lanes = load()
        lane = next((x for x in lanes if x["id"] == lane_id), None)
        s = next((x for x in (lane or {}).get("steps", []) if x["step"] == step), None)
        if lane is None or s is None:
            return f"no lane {lane_id!r}" if lane is None else f"no step {step!r} in {lane_id}"
        if action == "send-back" or action == "park" and s["state"] == "train":  # local.queue.waiting-step-can-go-back
            return queue_withdraw.withdraw(lanes, lane, s, action, why)
        i, cur = lane["steps"].index(s), lane["cursor"]
        if i < cur or s["state"] not in {"move": ("queued", "parked"), "park": ("queued", "blocked"), "unpark": ("parked",),
                                         "drop": ("parked", "queued")}[action]:
            return f"{lane_id} {step} is {s['state']}: a step that landed or is in flight is left as it is"
        if action == "drop" and s["state"] == "queued" and (started := [k for k in ("rounds", "head", "restarts", "resume_brief", "pinned") if s.get(k)]):
            # local.queue.drop-takes-a-queued-step: only a step that never started; one with a round, a head or a session is in flight
            return f"{lane_id} {step} is queued but has started ({', '.join(started)}): park it first"
        if action == "move":
            lane["steps"].remove(s)  # #8484: a step in flight keeps the cursor
            at = min(max(cur + (i != cur and state_view(lane, lane["steps"][cur])["state"] in ("sent", "fixing")), to if to is not None else cur), len(lane["steps"]))
            lane["steps"].insert(at, s)
            journal.append("queue", lane=lane_id, step=step, state="moved", detail=f"to index {at} (the cursor is at {cur})")
        elif action == "park":
            _park(lane, s, "parked from the console")
        elif action == "drop":  # #6589: a parked step that is superseded, or a queued one that never started, leaves the lane; its record is this row
            if not why.strip(): return "drop needs --text: why the step is no longer wanted"  # noqa: E701
            lane["steps"].remove(s)
            lane["set_aside"] = s.get("head") or lane.get("set_aside", "")  # #8564: the intake never takes this head again (the writer's tree still holds it)
            journal.append("queue", lane=lane_id, step=step, state="dropped", detail=f"{why.strip()[:300]} (head {str(s.get('head', ''))[:10]})")
        else:
            s["state"], s["why"], s["entered_at"] = "queued", "", _now()
            journal.append("queue", lane=lane_id, step=step, state="unparked", detail="")
        save(lanes)
    return ""


ACTIONS = ("retry", "park", "ask-owner")
STOP_NOTE = ("STOP (the owner): commit what is green now, leave the rest uncommitted in the worktree, and end your session. "
             "The lane resumes later in a fresh session from this tree.")
STOPPED = ("Continue from the tree: this step was stopped by the owner mid-way. Its commits so far are on the branch and any "
           "uncommitted work is still in the worktree; read them first, then finish the step.")


def intake_sha(lane: dict, branch: str, commits: int, hours: float, now: float | None = None, any_subject: bool = False) -> str:
    """The lane's HEAD when it is a finished step (`(Step ` in its subject or a `Behaviour:` trailer; any subject for a lane in
    [loop].intake_any, #6501: the owner's own branch) and the lane has `commits` commits past origin/<branch>, or its oldest
    unlanded one is `hours` old; else ''."""
    g = ["git", "-c", "safe.directory=*", "-C", lane["worktree"]]
    if not missing(lane["worktree"], branch):  # every commit is on origin by patch (a pre-rebase copy of a landed batch)
        return ""
    log = subprocess.run(g + ["log", "--format=%H %ct", f"origin/{branch}..HEAD"], capture_output=True, text=True).stdout.split("\n")
    log = [x.split() for x in log if x.strip()]
    if not log:
        return ""
    msg = subprocess.run(g + ["log", "-1", "--format=%B"], capture_output=True, text=True).stdout
    if not any_subject and "(Step " not in msg.split("\n", 1)[0] and not re.search(r"(?m)^Behaviour:", msg):
        return ""
    old = (now or time.time()) - int(log[-1][1])
    return log[0][0] if len(log) >= commits or old >= hours * 3600 else ""


def brief_preflight(text: str, lane_id: str, gh_ok: bool = False) -> list[str]:
    """#6495 (run.loop-brief-preflight): what a managed worker, the jail user, cannot do that this brief asks for, each with what
    to put in the brief instead (short: an alert's text is one line). ponytail: three regexes; a fourth kind when one turns up.
    A line that quotes an alert (the retry note, a send-back, a QUESTION) is not scanned: gains-auto item 15, masterplan-1 alerts
    2878/2879, the retry note quoted `gh (gh issue list)` and every retry was refused on its own quote. The owner's brief and the
    manager's new text (`Note:`, `Answer:`) still are."""
    from fichero_builder import issue_actions
    text = "\n".join(ln for ln in issue_actions.without_block(text).splitlines() if not ln.startswith(QUOTED_ALERT))  # the builder's own issue block quotes issue text, not an ask; text after it is scanned
    out = []
    if m := OWNER_PATH.findall(text):
        out.append(f"owner paths ({', '.join(dict.fromkeys(x.rstrip('.') for x in m))}): paste their text in")
    if not gh_ok and (m := re.findall(r"\bgh\s+(?:issue|pr|api|repo|release|run|label|milestone|search)\b(?:\s+[\w#-]+)?", text)):
        out.append(f"gh ({'; '.join(dict.fromkeys(m))}): no token in the jail, paste the issue text in (or [jail].gh = true)")
    if m := re.findall(rf"(?:builder\s+)?done\s+{re.escape(lane_id)}\b", text):
        out.append(f"`{m[0]}`: a worker lane's done is refused, drop it (the worker ends with its DONE line)")
    return out


def done_cmd(lane_id: str) -> str:
    """The exact command an external lane runs to queue its next batch (manager 2026-11-02: lanes said DONE to a person)."""
    pkg = Path(__file__).resolve().parents[1]
    return f"cd {shlex.quote(str(pkg))} && PYTHONPATH=. {shlex.quote(sys.executable)} -m fichero_builder done {lane_id} --state {shlex.quote(str(journal.STATE))}"


def external_owner(spec: str, title: str = "") -> str:
    """The external lane with steps left whose brief names this spec (or milestone), or ''. Manager 2026-11-02: the loop
    planned `Sharing & Pairing` while lane-sharing (external) worked that spec."""
    stem = Path(spec).name
    for x in load():
        if x.get("kind") != "external" or x.get("hold") or x["cursor"] >= len(x["steps"]):
            continue
        try:
            text = Path(x["steps"][x["cursor"]]["brief"]).read_text()
        except OSError:
            continue
        if stem in text or (title and f"`{title}`" in text):
            return x["id"]
    return ""


def missing(worktree: str, branch: str = "integration", head: str = "HEAD") -> int:
    """How many commits of head origin/<branch> lacks by patch (`git cherry`: '+'); -1 when git cannot say."""
    r = subprocess.run(["git", "-c", "safe.directory=*", "-C", worktree, "cherry", f"origin/{branch}", head], capture_output=True, text=True)
    return sum(1 for ln in r.stdout.splitlines() if ln.startswith("+")) if r.returncode == 0 else -1


def lane_head(worktree: str) -> str:
    r = subprocess.run(["git", "-c", "safe.directory=*", "-C", worktree, "rev-parse", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def rewrites(worktree: str, old: str, new: str) -> bool:
    """`new` rewrites `old`: not a descendant of it (that is the next piece, #8553), and some commit of old's patch is in new (`git cherry` '-')."""
    g = ["git", "-c", "safe.directory=*", "-C", worktree]
    if subprocess.run(g + ["merge-base", "--is-ancestor", old, new], capture_output=True).returncode == 0:
        return False
    r = subprocess.run(g + ["cherry", old, new], capture_output=True, text=True)
    return r.returncode == 0 and any(ln.startswith("-") for ln in r.stdout.splitlines())


APPROVALS = ("approve_red", "approve_weakened", "approve_pinned_new", "approve_guard_data", "approve_kind", "approvals", "approved_head", "approved_tests", "maintainer")


def _writable_by_us(p: Path) -> str:
    """'' when this process may write `p` (the owner, or a group-writable path), else why, naming the path and its owner (#8496:
    a land tree made by one user inside a repo another user writes refused every rebase with a bare Permission denied)."""
    st = p.stat()
    if os.access(p, os.W_OK) and (st.st_uid == os.getuid() or st.st_mode & stat.S_IWGRP):
        return ""
    try:
        owner = pwd.getpwuid(st.st_uid).pw_name
    except KeyError:
        owner = str(st.st_uid)
    return f"{p} is not writable by this user (owner {owner}, mode {stat.filemode(st.st_mode)}): the land tree's git state must be group-writable; fix its mode and run builder done again"


def _land_access(path: str) -> str:
    """'' when the land tree's admin dir, the common refs and its FETCH_HEAD are writable here, else the first why (#8496). Checked
    before a rebase, so an unwritable land tree is one alert and not a `could not detach HEAD` in the chain."""
    g = ["git", "-c", "safe.directory=*", "-C", path]
    admin = Path(path, subprocess.run(g + ["rev-parse", "--git-dir"], capture_output=True, text=True).stdout.strip()).resolve()
    common = Path(path, subprocess.run(g + ["rev-parse", "--git-common-dir"], capture_output=True, text=True).stdout.strip()).resolve()
    for p in (admin, common / "refs" / "heads", admin / "FETCH_HEAD"):
        if p.exists() and (why := _writable_by_us(p)):
            return why
    return ""


def land_tree(lane: dict, sha: str, n: str = "") -> tuple[str, str]:
    """(path, '') of `land-<lane>` (a queued piece's: `land-<lane>-<n>`, #8553) beside the lane's worktree, made or reset at `sha` as the owner; the lane's own tree and
    branch are never touched (its agent works there). ('', why) when git refuses or this user cannot write the tree's git state.
    A new tree is made group-writable (umask 002, core.sharedRepository=group, its admin dir g+rwX; #8496)."""
    path = str(Path(lane["worktree"]).resolve().parent / (name := f"land-{lane['id']}" + (f"-{n}" if n else "")))
    g = ["git", "-c", "safe.directory=*"]
    if Path(path).is_dir():
        if why := _land_access(path):
            return "", why
        r = subprocess.run(g + ["-C", path, "checkout", "-q", "-f", "-B", name, sha], capture_output=True, text=True)
    else:
        old = os.umask(0o002)
        try:
            subprocess.run(g + ["-C", lane["worktree"], "config", "core.sharedRepository", "group"], capture_output=True, text=True)
            r = subprocess.run(g + ["-C", lane["worktree"], "worktree", "add", "-q", "-f", "-B", name, path, sha], capture_output=True, text=True)
        finally:
            os.umask(old)
        if r.returncode == 0:
            admin = subprocess.run(g + ["-C", path, "rev-parse", "--git-dir"], capture_output=True, text=True).stdout.strip()
            subprocess.run(["chmod", "-R", "g+rwX", str(Path(path, admin).resolve())], capture_output=True)
    if r.returncode != 0:
        return "", (r.stderr or r.stdout).strip()[-300:]
    if why := _land_access(path):
        return "", why
    return path, ""


IN_LADDER = ("checking", "reviewing", "sent")


def done(lane_id: str, sha: str = "") -> str:
    """`builder done <lane> [sha]`: an external lane's DONE (dev-workflows.run.loop-external-intake). The sha (default: the
    lane's HEAD now) is a snapshot: `land-<lane>` is made there and the chain takes it, so later commits go in the next batch.
    A blocked step is re-taken from the new sha (the lane fixed its findings); a finished lane gets a new batch step; behind a batch
    in the ladder a rewrite of it supersedes it and any other head is the next piece (pieces.stack, #8553). '' or why it is refused."""
    with journal.Lock("queue"):
        lanes = load()
        lane = next((x for x in lanes if x["id"] == lane_id), None)
        s = None
        if lane is None or lane.get("kind") != "external":
            why = f"no external lane {lane_id!r}"
        elif lane["cursor"] < len(lane["steps"]) and lane["steps"][lane["cursor"]].get("settling"):  # a chain's outcome is being written, whatever state the chain left the step in (it may return before its first stage)
            why = f"{lane_id} has a batch settling its outcome: one at a time; run done again once it is written"
        elif lane["cursor"] < len(lane["steps"]) and lane["steps"][lane["cursor"]]["state"] in IN_LADDER and not (
                lane["steps"][lane["cursor"]]["state"] in ("checking", "reviewing") and not lane["steps"][lane["cursor"]].get("settling")
                and (sha := sha or lane_head(lane["worktree"]))
                and (own := lane["steps"][lane["cursor"]].get("piece_head") or lane["steps"][lane["cursor"]].get("head")) and sha != own
                and rewrites(lane["worktree"], own, sha)) or len(lane["steps"]) - 1 > lane["cursor"] and lane["steps"][lane["cursor"]]["state"] in ("done", "blocked"):  # #8553 review: pieces wait behind the cursor's: the head queues, never overwrites one
            why, s = pieces.stack(lane, sha or lane_head(lane["worktree"]), land_tree, rewrites, _now(), lambda: save(lanes), BASE_REF)
        elif not (sha := sha or lane_head(lane["worktree"])) and Path(lane["worktree"]).is_dir():
            why = f"cannot read {lane_id}'s HEAD in {lane['worktree']}"
        elif Path(lane["worktree"]).is_dir() and missing(lane["worktree"], "integration", sha) == 0:
            why = f"every commit of {sha[:9]} is already on origin/integration (git cherry): nothing to land"
        else:
            if lane["cursor"] >= len(lane["steps"]):  # finished: the next batch
                n = sum(1 for x in lane["steps"] if x["step"].startswith("batch-")) + 1
                lane["steps"].append({"step": f"batch-{n}", "brief": lane["steps"][-1]["brief"] if lane["steps"] else "", "issues": [], "waits": [],
                                      "state": "queued", "head": "", "why": "", "rounds": 0, "restarts": 0, "entered_at": _now()})
            s = lane["steps"][lane["cursor"]] if lane["steps"][lane["cursor"]]["state"] in ("checking", "reviewing") else pieces.bounced(lane, sha) or lane["steps"][lane["cursor"]]  # a rewrite of the piece in the ladder supersedes it; else the writer's fix of a bounced piece re-takes that (#8553)
            path, why = land_tree(lane, sha, pieces.tree_n(lane, s)) if Path(lane["worktree"]).is_dir() else ("", "")  # in the step's own tree (#8553: a stacked piece's `land-<lane>-<n>`, never another's); none here (a lane named by hand): the old DONE
            old_head, why = s.get("head", ""), why or pieces.retake(s, path, sha, BASE_REF)  # #8553 review #5: a piece that went on alone is replanted again
            if not why and s["state"] in ("checking", "reviewing"):  # a newer head of the same work: the old check is cancelled, its approvals and alerts end with it (only once the new head is taken: a refused done cancels nothing)
                from fichero_builder import check_tool
                journal.STATE.mkdir(parents=True, exist_ok=True)
                check_tool.cancel_file(old_head).write_text(sha)
                for k in APPROVALS:
                    s.pop(k, None)
                journal.append("queue", lane=lane_id, step=s["step"], state="superseded", detail=f"{old_head[:9]} by {sha[:9]}: its check is cancelled")
            if not why:
                pieces.fresh_head(s)  # a new head is not the one a train or a retry judged
                s.update(state="done", why=f"DONE {sha} (external)", **({"land_tree": path} if path else {}))
                save(lanes)
    journal.append("queue", lane=lane_id, step=s["step"] if not why else "-", state="done" if not why else "done-refused", detail=why or sha)
    if not why:
        close_alerts(lane_id, s["step"], f"superseded by the new head {sha[:9]}")
    elif "not writable by this user" in why:  # #8496: one alert naming the path and its owner, before any rebase runs
        n = sum(1 for x in journal.read() if x.get("event") == "alert") + 1
        journal.append("alert", id=f"land-access-{n}", lane=lane_id, step=s["step"] if s else "-", what=why[:300], evidence=lane_id, actions=[])
    return why


def landed(lane_id: str, step: str, sha: str, only: tuple = ()) -> str:
    """`builder queue landed --lane --step --sha`: a landing made by hand (throughput review 2026-11-24, item 7). The lane's cursor step
    is marked landed at `sha`, the cursor moves on and the step's open alerts are answered. '' or why it is refused."""
    if not re.fullmatch(r"[0-9a-f]{7,40}", sha or ""):
        why = f"{sha!r} is not a commit sha"
    else:
        with journal.Lock("queue"):
            lanes = load()
            lane = next((x for x in lanes if x["id"] == lane_id), None)
            if lane is None:
                why = f"no lane {lane_id!r}"
            elif lane["cursor"] >= len(lane["steps"]) or lane["steps"][lane["cursor"]]["step"] != step:
                why = f"{step!r} is not {lane_id}'s cursor step"
            elif only and lane["steps"][lane["cursor"]]["state"] not in only:  # the sweeper (sweep_parked): only a step still parked or blocked, judged under the lock
                why = f"{lane_id} {step} is {lane['steps'][lane['cursor']]['state']}, not one of {list(only)}"
            elif lane["steps"][lane["cursor"]]["state"] in IN_LADDER:
                why = f"{lane_id} {step} is in the ladder ({lane['steps'][lane['cursor']]['state']}): let it finish, or stop the lane"
            else:
                why = ""
                s = lane["steps"][lane["cursor"]]
                s.update(state="landed", head=sha, why=f"landed by hand at {sha[:9]}", entered_at=_now())
                s.pop("settling", None)
                lane["cursor"] += 1
                lane["feed"] = ""
                save(lanes)
    journal.append("queue", lane=lane_id, step=step if not why else "-", state="landed" if not why else "landed-refused", detail=why or f"landed by hand at {sha[:9]}")
    if not why:
        close_alerts(lane_id, step, f"landed by hand at {sha[:9]}")
    return why


MECHANICAL = re.compile(r"a live session runs in tmux window|said DONE with no commit")  # the alerts the manager answered `retry` to, unread


ANSWERING = [None]  # the thread of the answer sweep, one at a time
RETRY_SCANNED = [-1]  # the journal size at the loop's last scan for mechanical alerts


def auto_retry_mechanical() -> list[str]:
    """Throughput review 2026-11-24, item 7 (54 plain `retry` answers): an open alert that says "live session" or "DONE with no commit"
    is answered `retry` once per lane and step by the loop itself, with an `auto-retry` row. The second one is a person's."""
    rows = journal.alert_rows()  # #8550: alerts and their answers by marker, no cap
    answered = {r.get("id") for r in rows if r.get("event") == "alert-answer" and r.get("ok")}
    tried = {(r.get("lane"), r.get("step")) for r in journal.read_cached(markers=(b'"event": "auto-retry"',)) if r.get("event") == "auto-retry"}
    out = []
    for a in rows:
        if a.get("event") != "alert" or not a.get("id") or a["id"] in answered or not MECHANICAL.search(a.get("what", "")) or "retry" not in a.get("actions", []):
            continue
        key = (a.get("lane"), a.get("step"))
        if key in tried:
            continue
        tried.add(key)
        journal.append("auto-retry", lane=a.get("lane", ""), step=a.get("step", ""), id=a["id"], detail=a["what"][:200])
        code, _ = answer(a["id"], "retry")
        if code == 0:
            out.append(a["id"])
    return out


def close_alerts(lane_id: str, step: str, why: str) -> list[str]:
    """Manager defect 2026-11-02: an alert about a superseded head stayed open on the console. Every open alert of this lane and
    step is answered `superseded` (never park: that would act on the live step), so a new head or a passed step clears them."""
    rows = journal.alert_rows()  # #8550: by marker, no cap: an old open alert of the step is still closed
    answered = {r.get("id") for r in rows if r.get("event") == "alert-answer" and r.get("ok")}
    ids = [r["id"] for r in rows if r.get("event") == "alert" and r.get("lane") == lane_id and r.get("step") == step and r.get("id") and r["id"] not in answered]
    for i in ids:
        journal.append("alert-answer", id=i, action="superseded", ok=True, detail=why)
    return ids


def alert(lane_id: str, step: str, why: str, evidence: str, actions: list[str], issues: list[int] | None = None) -> str:
    """One `alert` row: what failed in a line, where its evidence is, what the manager may answer (dev-workflows.run.loop-alerts).
    `issues` is for an alert with no queue step behind it (a review's owner question): `ask-owner` puts it on those issues."""
    n = journal.next_alert_number()
    aid = f"{lane_id.lstrip('-') or 'harness'}-{step}-{n}"  # the console refuses an id that starts with "-": a lane named "-" made Dismiss do nothing
    extra = {"issues": issues} if issues else {}
    journal.append("alert", id=aid, lane=lane_id, step=step, what=(why.strip().splitlines() or [""])[0][:300], evidence=evidence, actions=actions, **extra)
    _answer_by_rule(aid, why)
    return aid


def _answer_by_rule(aid: str, why: str) -> None:
    """An alert a rule can answer is answered by the rule, in the journal (the first rule whose pattern matches)."""
    for rule, pattern, detail in AUTO_RULES:
        if pattern.match(why.strip()):
            journal.auto_answer(aid, rule, "dismiss", detail)
            break


# (rule, what-pattern, why a person is not needed): the alerts overnight 2026-12-01 that a rule answered 65-70% of
AUTO_RULES = (
    ("hosted-ci", re.compile(r"hosted CI check \S+ at \S+ failed on its infrastructure|the merge train \S+ is red on hosted CI"), "hosted CI's own state: the train's steps wait again and the next run judges them"),
    ("runner-down", re.compile(r"the check runner \S+ is unreachable"), "the check ran on the next runner or here; the outage ends with a runner-back row"),
    ("outside-tree-moved", re.compile(r"a tree outside the step's own moved: "), "the step went on (the stray write was not in its tree); the move stays in the journal and the same move is not alerted again"),
    ("watchdog", re.compile(r"watchdog (?!.*no live session)"), "the watchdog's alert names what it did; its second strike stops and retries by itself (an alert that says there was no session to nudge is a person's call)"),
)


def patch_id(diff_path: str) -> str:
    """The content identity of a diff file (`git patch-id --stable`: line numbers and index lines left out); '' when unreadable or empty.
    An approval bound to it holds at any head whose diff of the same files is the same (2026-11-11: alerts 539/543 re-asked for one diff)."""
    try:
        text = Path(diff_path).read_bytes()
    except OSError:
        return ""
    if not text.strip():
        return ""
    r = subprocess.run(["git", "patch-id", "--stable"], input=text, capture_output=True)
    return r.stdout.decode().split(" ")[0] if r.returncode == 0 and r.stdout else hashlib.sha256(text).hexdigest()


def diff_sections(diff_path: str) -> dict:
    """{path: that file's own section of a diff file}; {} when unreadable."""
    try:
        text = Path(diff_path).read_text(errors="replace")
    except OSError:
        return {}
    return {m.group(1): sec for sec in re.split(r"(?m)^(?=diff --git )", text) if (m := re.match(r"diff --git a/(\S+) b/", sec))}


def file_patch_ids(diff_path: str) -> dict:
    """{path: patch-id of that file's own section} of a diff file; {} when unreadable (local.approve.keyed-by-content, #6589)."""
    out = {}
    for f, sec in diff_sections(diff_path).items():
        r = subprocess.run(["git", "patch-id", "--stable"], input=sec.encode(), capture_output=True)
        out[f] = (r.stdout.decode().split(" ")[0] if r.returncode == 0 and r.stdout else "") or hashlib.sha256(sec.encode()).hexdigest()
    return out


def same_refused_diffs(r: dict, s: dict) -> bool:
    """local.approve.keyed-by-content (#6589): every file the new refusal names has, in the new diff, the patch-id it had in the diff the
    manager approved; files the refusal does not name (other tests, a rebase's base) never matter. No named file: no match."""
    named, had = refused_files(r.get("findings", "")), s.get("approved_diff_files") or {}
    if not named or not had:
        return False
    now = file_patch_ids(r.get("evidence", ""))
    return all(f in had and now.get(f) == had[f] for f in named)


def refused_files(findings: str) -> list[str]:
    """The files a pinned-checks refusal names: `<path>: <reason>` lines and the weakened tests' `(a, b)` list."""
    named = re.findall(r"(?m)^([\w./-]+\.[\w]+): ", findings or "")
    for group in re.findall(r"weakens existing tests \(([^)]*)\)", findings or ""):
        named += [x.strip() for x in group.split(",") if x.strip()]
    return list(dict.fromkeys(named))


def named_files(said: str, ladder: str, ext: str) -> list[str]:
    """The files an approve names (2026-11-25, app-bugs nightly-green-1, alerts 1863/1869): the ladder's own red rows first, since an
    alert's one-line text is cut to 300 characters and named only ".html" or a path's tail ("chero-server/tests/..."). A name that is
    the tail of a longer name found is a cut-off copy of it and is dropped."""
    return whole_names(list(dict.fromkeys(re.findall(r"[\w/][\w./-]*" + ext + r"\b", ladder + "\n" + said))))


def whole_names(names) -> list[str]:
    """The names that are not the cut-off tail of another name in the list."""
    return [f for f in names if not any(o != f and o.endswith(f) for o in names)]


def evidence_text(path: str, cap: int = 20000) -> str:
    """What a red alert's ladder file says (its red rungs' output): the file names an alert's one-line `what` leaves out (#6589: a
    red-on-base approve named no test file, so it bound to nothing and was asked again after each of 13 rebases)."""
    try:
        doc = json.loads(Path(path).read_text()) if str(path).endswith(".json") else {}
    except (OSError, ValueError):
        return ""
    keys = ("reason", "stdout_tail", "stderr_tail")
    rows = [r for r in doc.get("rungs") or [] if isinstance(r, dict) and not r.get("ok")]
    return "\n".join(str(r.get(k, "")) for r in rows for k in keys if r.get(k))[:cap]


def _alert_kind(r: dict) -> tuple:
    """What makes two alerts the same alert for Dismiss: lane, step, and the text before its first `;`, its numbers masked."""
    return (r.get("lane"), r.get("step"), re.sub(r"\d+", "N", str(r.get("what", "")).split(";")[0]).strip())


def _set_approval(s: dict, kind: str | None, approvals) -> None:
    """The flags an approve sets on a step: every reason the alert listed, else the one for its kind."""
    if approvals:  # maintainer, weakened, pinned-new, red
        for k in approvals:
            s[k] = True
    elif kind == "pinned-new":
        s["approve_pinned_new"] = True  # the chain re-runs the check recording the new pinned files as approved
    elif kind == "red-on-base":
        s["approve_red"] = True  # the chain re-runs the check recording the approval in the red-on-base row
    elif kind == "weakened-tests":
        s["approve_weakened"] = True  # the chain re-runs the check recording the approval (the check row says so)
    else:
        s["maintainer"] = True  # the chain runs the check with --maintainer


def tree_head(lane: dict) -> str:
    """The lane's worktree HEAD now ('' when it cannot be read): what a retry judges, never a stale stored sha."""
    tree = (lane or {}).get("worktree") or ""
    if not tree or not Path(tree).exists():
        return ""
    r = subprocess.run(["git", "-c", "safe.directory=*", "-C", tree, "rev-parse", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def resume_lane(lane: dict) -> list[int]:
    """Unpause the lane and put its blocked steps back to queued with their rounds reset; call under the queue lock, then
    `resumed` with what it returns. Returns the issues those steps asked about."""
    lane["paused"], unasked = False, []
    for s in lane["steps"]:
        if s["state"] == "blocked":
            s.update(state="queued", rounds=0, restarts=0, why="")
            if s.get("fix_rounds", 0) >= MAX_ROUNDS[0]:
                s.pop("fix_rounds"), s.pop("fix_findings", None)
            unasked += s["issues"]
    return unasked


def resumed(lane_id: str, unasked: list[int], gh: str = "gh", cwd=None) -> None:
    """After `resume_lane`, outside the lock: the `queue` resume row, and the needs-your-decision label off each asked issue."""
    journal.append("queue", lane=lane_id, step="-", state="resume", detail="")
    for n in unasked:  # answered: the label goes (the comment stays as the record)
        if err := _gh_quiet(gh, ["issue", "edit", str(n), "--remove-label", "needs-your-decision"], cwd):
            journal.append("queue", lane=lane_id, step="-", state="ask-failed", detail=f"#{n} unlabel: {err}"[-300:])


def answer(alert_id: str, action: str, gh: str = "gh", cwd=None, text: str = "", only: tuple = ()) -> tuple[int, str]:
    """The manager's one verb: retry or approve re-run the step, send-back gives it to a new session with the finding,
    park leaves it, ask-owner puts it on GitHub for the owner. An action the alert does not offer is refused, with a row.
    `only` (local.queue.nothing-stays-parked): the step states the caller may act on, judged under the lock; any other is refused."""
    rows = journal.alert_rows()  # #8550: by marker, no row cap: an alert older than the cap of `rows()` is still answerable
    if alert_id == "all" and action == "dismiss":  # owner 2026-11-08: Dismiss All answers every open alert at once
        answered = {r.get("id") for r in rows if r.get("event") == "alert-answer" and r.get("ok")}
        ids = list(dict.fromkeys(r["id"] for r in rows if r.get("event") == "alert" and r.get("id") and r.get("id") not in answered))
        for i in ids:
            journal.append("alert-answer", id=i, action="dismiss", ok=True, detail="dismissed with all, from the console")
        return 0, f"dismissed {len(ids)} open alert(s)"
    a = next((r for r in reversed(rows) if r.get("event") == "alert" and r.get("id") == alert_id), None)
    if a is not None and action == "dismiss":  # owner 2026-11-04: an alert never hangs around; dismiss answers it and changes nothing else (2026-12-07: not the step either)
        # owner 2026-11-05: Dismiss "did nothing": 75 identical runner alerts were open, and each click only showed the next one. It
        # answers every open alert of the same kind (lane, step, and the text before its first `;` with the numbers masked)
        answered = {r.get("id") for r in rows if r.get("event") == "alert-answer" and r.get("ok")}
        same = [r["id"] for r in rows if r.get("event") == "alert" and r.get("id") and r.get("id") not in answered and r.get("id") != alert_id
                and _alert_kind(r) == _alert_kind(a)]
        journal.append("alert-answer", id=alert_id, action="dismiss", ok=True, detail="dismissed from the console")
        for other in dict.fromkeys(same):
            journal.append("alert-answer", id=other, action="dismiss", ok=True, detail=f"dismissed with {alert_id}: the same alert")
        return 0, f"{alert_id}: dismissed" + (f", with {len(set(same))} open alert(s) of the same kind" if same else "")
    if a is None or (action not in a.get("actions", []) and not (action == "park" and not a.get("actions"))):  # a no-action alert may be parked
        why = f"no alert {alert_id!r}" if a is None else f"{action!r} is not one of {a['actions']}"
        journal.append("alert-answer", id=alert_id, action=action, ok=False, detail=why)
        return 1, f"REFUSED: {why}"
    if a.get("lane") == "-" and a.get("step") == "daily-builds" and action == "retry":  # #6502: the builds run at the next tick
        (journal.STATE / DAILY).unlink(missing_ok=True)
        journal.append("alert-answer", id=alert_id, action=action, ok=True, detail="the daily builds run at the next tick")
        return 0, f"{alert_id}: retry (the daily builds run at the next tick)"
    if action == "ask-owner" and a.get("issues") and not any(x["id"] == a["lane"] and any(s["step"] == a["step"] for s in x["steps"]) for x in load()):
        ask(a["issues"], f"{a['lane']} {a['step']}", f"{a['what']} (evidence: {a['evidence']})", gh=gh, cwd=cwd)  # a review's question: no step behind it
        journal.append("alert-answer", id=alert_id, action=action, ok=True, detail="")
        return 0, f"{alert_id}: {action}"
    with journal.Lock("queue"):
        lanes = load()
        lane = next((x for x in lanes if x["id"] == a["lane"]), None)
        s = next((x for x in (lane or {}).get("steps", []) if x["step"] == a["step"]), None)
        if s is None and action == "park":  # nothing to leave in place: the alert is answered (a plan's questions)
            journal.append("alert-answer", id=alert_id, action=action, ok=True, detail="parked; no lane or step behind it")
            return 0, f"{alert_id}: park"
        if s is None:
            journal.append("alert-answer", id=alert_id, action=action, ok=False, detail="the lane or step is gone")
            return 1, "REFUSED: the lane or step is gone"
        if only and s["state"] not in only:  # the sweeper never touches a step that moved on while it looked
            journal.append("alert-answer", id=alert_id, action=action, ok=False, detail=f"the step is {s['state']}, not one of {list(only)}")
            return 1, f"REFUSED: the step is {s['state']}"
        if action == "send-back" and s.get("waiting") and a["what"].startswith("WAITING:") and not text.strip():  # #6855: a question's send-back is its answer; with none the session is asked the same thing
            why = f"{a['lane']} {a['step']} asked: {s['waiting'][:200]}: send-back needs the answer (--text)"
            journal.append("alert-answer", id=alert_id, action=action, ok=False, detail=why)
            return 1, f"REFUSED: {why}"
        if action == "make-worker":  # #7762: the lane's worktree is under the worker root: its steps start as a worker's
            workroot = ""
            with contextlib.suppress(OSError, KeyError, tomllib.TOMLDecodeError):
                workroot = tomllib.loads((Path(cwd or ".") / "harness.toml").read_text()).get("jail", {}).get("workroot", "")
            wt = os.path.realpath(lane["worktree"])
            if not workroot or not (wt + "/").startswith(os.path.realpath(workroot) + "/"):
                why = f"{a['lane']}'s worktree {lane['worktree']} is not under the worker root {workroot or '(none set)'}"
                journal.append("alert-answer", id=alert_id, action=action, ok=False, detail=why)
                return 1, f"REFUSED: {why}"
            lane.update(kind="worker", fresh=True)
            for k in ("pane", "no_session", "no_pane_told"):
                lane.pop(k, None)
            save(lanes)
        if action == "dispatch":  # #6500: the loop runs this lane from now on, as [loop].dispatch would
            lane["dispatch"] = True
            save(lanes)
        unasked, resumes = None, []
        if action == "resume" and s["state"] == "train" and s.get("train_wait_land"):
            # the held-step alert: resume the paused lanes the step waits for, not its own lane
            holders = [x for x in lanes if x.get("paused") and x["id"] in {k.split("/")[0] for k in s.get("train_after") or ()}]
            if not holders:
                why = f"no paused lane holds {a['lane']}/{a['step']}; use release"
                journal.append("alert-answer", id=alert_id, action=action, ok=False, detail=why)
                return 1, f"REFUSED: {why}"
            resumes = [(h["id"], resume_lane(h)) for h in holders]
            unasked = []
            save(lanes)
        elif action == "resume":  # the paused-DONE alert's answer: `builder queue resume` (2026-12-03: it answered ok and left builder-fixes paused)
            unasked = resume_lane(lane)
            save(lanes)
        if action == "release":  # held-step alert: stop waiting, rebase onto origin and check again
            if s["state"] == "train" and s.get("train_wait_land"):
                _release_held(s)
                s.update(state="done", why="released by the manager from the held-step alert: rebased onto origin and checked again", entered_at=_now())
                journal.append("queue", lane=a["lane"], step=a["step"], state="done", detail=s["why"])
                save(lanes)
        if action in ("retry", "approve", "send-back"):
            # an external lane has no worker to send a step to: retry and approve re-take its snapshot; send-back waits for its done
            head_ = s.get("head") or s.get("checked_head", "")  # a worker lane's step records a head only when green: the checked one counts (2026-11-11)
            moved = ""
            if action == "retry" and lane is not None and lane.get("kind") != "external" and (now := tree_head(lane)) and head_ and not now.startswith(head_):
                # 2026-11-26: a retry of a rebase-conflict alert retried the stale stored sha and met the same conflict within a second,
                # before the worker had done anything: the tree's head now is what is judged, as a new head, the whole chain
                moved, head_ = head_, now
            again = "done" if action == "approve" or (action == "retry" and head_) else "queued"
            said = f"{a.get('what', '')}\n{s.get('why', '')}"
            if action == "retry" and again == "queued" and DRAIN[0] and s["state"] == "done" and not head_:  # a drain starts no check: the step stays done, not sent to a session
                again = "done"
            s.update(state=again, rounds=0, restarts=0, why="")
            for k in ("train_red_head", "train_finding", "train_finding_guards"):  # the manager's retry or approve is the one way a train's finding on a head is set aside
                s.pop(k, None)
            if s.get("fix_rounds", 0) >= MAX_ROUNDS[0]:  # only a manager's answer to the cap's alert sends a capped step again
                s.pop("fix_rounds"), s.pop("fix_findings", None)
            s.pop("waiting", None)  # the question is answered, retried or approved past: it is not asked again by a later alert
            if action == "retry" and head_ and not moved:  # the same head, the chain again from the failed rung: green rungs stand, no fresh session
                s["head"], s["retry_rungs"] = head_, True
            elif moved:
                s["head"] = head_
                s.pop("retry_rungs", None)
                s.pop("checked_head", None)
            if action == "retry":  # #6506: the retried head goes behind fresh dones; an unchanged head is said to be one
                s["retry_of"] = head_
                same = head_ and s.get("red_head") == head_
                journal.append("queue", lane=a["lane"], step=a["step"], state="retry", detail=(f"same head ({head_[:9]}) and same rules as the red at {s.get('red_at', '')[11:16]}: "
                               "it answers the same unless the base or the harness changed" if same else
                               f"retried at the tree's head {head_[:9]} (the stored {moved[:9]} is stale): the whole chain" if moved else
                               f"retried at {head_[:9]} from the failed rung" if head_ else
                               "retried: no check behind it, and the loop is draining for a re-exec, so no check starts yet; the step stays done" if again == "done" else
                               "retried: no check behind it, a session again"))
            if action == "approve" and s.get("approve_kind") == "guard-data" and s.get("head") and lane is not None:
                repo_ = s.get("land_tree") or lane["worktree"]  # bound to the files' content: a later head with the same blobs is approved by itself (alert 541)
                s["approved_guard_blobs"] = {f: blob_at(repo_, s["head"], f) for f in re.findall(r"[\w./-]+\.json", said)}
            if action == "approve" and lane is not None and ({s.get("approve_kind")} | set(s.get("approvals") or ())) & {"red-on-base", "weakened-tests", "approve_red", "approve_weakened"}:
                # ladder.approve-is-fingerprinted (2026-11-14: a red-on-base approve was lost at every new head though the test file never
                # changed): bound to each named test file's blob, so any later head with the same blobs is approved by itself
                at = re.search(r"\bat ([0-9a-f]{7,40})\b", a.get("what", ""))  # the head the alert judged first, never a newer step head (review)
                h, repo_ = (at.group(1) if at else s.get("head", "")), s.get("land_tree") or lane["worktree"]
                kind = "approve_weakened" if s.get("approve_kind") == "weakened-tests" or "approve_weakened" in (s.get("approvals") or ()) else "approve_red"
                for f in named_files(said, evidence_text(a.get("evidence", "")), r"\.py"):
                    if h and (fp := test_fingerprint(repo_, h, f)) and (fp.get("head") or fp.get("base")):  # a path in neither tree binds nothing
                        s.setdefault("approved_test_blobs", {})[f] = {**fp, "kind": kind}
                bound = s.get("approved_test_blobs") or {}  # stale entries go: a cut-off name or one bound to no blob never matches again
                keep = set(whole_names([f for f, fp in bound.items() if not isinstance(fp, dict) or fp.get("base") or fp.get("head")]))
                for f in [f for f in bound if f not in keep]:
                    del bound[f]
                    s["approved_tests"] = [t for t in s.get("approved_tests") or () if t != f]
            if action == "approve" and s.get("approve_kind") in ("needs-maintainer", "weakened-tests", "pinned-new") and (pid := patch_id(a.get("evidence", ""))):
                at = re.search(r"\bat ([0-9a-f]{7,40})\b", a.get("what", ""))  # a refused chain stores no head on a worker lane's step: the alert names it
                s["approved_diff"], s["approved_diff_head"] = pid, at.group(1) if at else s.get("head", "")  # bound to the diff's content, not the head
                s["approved_diff_files"] = file_patch_ids(a.get("evidence", ""))  # and per file: a rebase that changed only other files still holds
            if action == "approve":  # manager 2026-11-02: an approve binds to this head and the tests the alert named; a new head clears it
                # one head's approvals ACCUMULATE (manager 2026-11-03: sharing bb3 was asked about the same test three times,
                # each approve replacing the last one's files); a new head starts empty
                had = set(s.get("approved_tests") or ()) if s.get("approved_head") == s.get("head", "") else set()
                s["approved_head"] = s.get("head", "")
                s["approved_tests"] = sorted(whole_names(had | set(named_files(said, evidence_text(a.get("evidence", "")), r"\.(?:py|json)"))))
            if action == "approve":
                _set_approval(s, s.get("approve_kind"), s.get("approvals"))
                at_ = re.search(r"\bat ([0-9a-f]{7,40})\b", a.get("what", ""))  # the head the alert judged: the approve is remembered for it
                judged = (at_.group(1) if at_ else s.get("checked_head") or s.get("head", ""))[:9]
                if judged and s.get("approve_kind"):
                    kinds = s.setdefault("approved_for", {}).setdefault(judged, [])
                    if s["approve_kind"] not in kinds:
                        kinds.append(s["approve_kind"])
            if action == "retry" and text.strip() and lane is not None and lane.get("kind") != "external":
                # 2026-11-27 23:03: `alert <id> retry --text` dropped the text; activity's next message repeated its brief unchanged
                note = journal.STATE / f"retrynote-{alert_id}.txt"
                note.write_text(Path(brief_of(s)).read_text().rstrip("\n") + OWNER_PATH.sub("<a path outside the jail>", f"\n\n{RETRY_NOTE} {a['what']}\nNote: {text.strip()}\n"))
                s["resume_brief"] = str(note)
            if action == "send-back":
                fix = journal.STATE / f"sendback-{alert_id}.txt"
                fix.write_text(Path(s["brief"]).read_text().rstrip("\n") + OWNER_PATH.sub("<a path outside the jail>", f"\n\nSent back by the manager: {a['what']}\nEvidence: {waiting.readable(a['evidence'])}\n" + (f"Answer: {text.strip()}\n" if text.strip() else "")) + test_python_line())
                s["resume_brief"] = str(fix)
            lane["paused"] = False
            save(lanes)
    if unasked is not None:
        for lane_id, asked in resumes or [(a["lane"], unasked)]:
            resumed(lane_id, asked, gh, cwd)
    if action == "ask-owner":
        ask(s["issues"], f"{a['lane']} {a['step']}", f"{a['what']} (evidence: {a['evidence']})", gh=gh, cwd=cwd)
    if action in ("send-back", "park") and lane is not None and lane.get("kind") == "external":  # the lane fixes it: tell it how to come back
        from fichero_builder import tell as tell_mod
        rc, out = tell_mod.send(lane["pane"], f"SENT BACK ({action}) {a['lane']} {a['step']}: {a['what'][:300]} (evidence: {a['evidence']}). "
                                f"Fix on your branch (a conflict: rebase onto origin/integration), then run: {done_cmd(a['lane'])}") if lane.get("pane") else (1, "no registered pane")
        journal.append("queue", lane=a["lane"], step=a["step"], state="told" if rc == 0 else "tell-refused", detail=out[-200:])
    journal.append("alert-answer", id=alert_id, action=action, ok=True, detail="", **({"text": text.strip()[:500]} if text.strip() else {}))
    return 0, f"{alert_id}: {action}"


def heartbeat_check(tick_s: float = 30.0, ticks: int = 3, now: float | None = None) -> str | None:
    """The watchdog (dev-workflows.run.loop-alerts): reads only the journal. No `loop` tick row for `watchdog.heartbeat_limit`
    (`ticks` measured ticks, 90 s to 10 min) is an alert, once per silence (a later tick row ends it)."""
    rows = journal.read_cached(markers=(b'"event": "loop"', b'"event": "alert'), cap=journal.KEY_CAP)  # #8550: not the whole file
    i = next((k for k in range(len(rows) - 1, -1, -1) if rows[k].get("event") == "loop" and rows[k].get("state") == "tick"), -1)
    age, tick_s, limit = watchdog.heartbeat_limit(rows, tick_s, ticks, now or time.time())
    if age is not None and age <= limit:
        answered = {r.get("id") for r in rows if r.get("event") == "alert-answer" and r.get("ok")}
        for r in rows[:i]:  # the silence ended: its alert is answered, so it never hangs around (owner 2026-11-04)
            if r.get("event") == "alert" and r.get("step") == "heartbeat" and r.get("id") not in answered:
                journal.append("alert-answer", id=r["id"], action="loop-back", ok=True, detail="the loop ticks again")
        return None
    if any(r.get("event") == "alert" and r.get("step") == "heartbeat" for r in rows[i + 1:]):
        return None  # already said for this silence
    what = f"no loop tick for {int(age)} s (> {limit:g} s: {ticks} measured ticks of {tick_s:g} s, 90 s to 10 min)" if age is not None else "no loop tick in the journal"
    # ponytail: no action to answer: KeepAlive restarts a dead loop; a wedged one needs the owner (launchctl kickstart -k)
    return alert("loop", "heartbeat", what, str(journal.path()), [])


CHECK_STALL_S = 30 * 60


def check_stall(now: float | None = None) -> str | None:
    """2026-12-03 16:00-18:00: no check started for two hours while 30 steps sat at `done` and the runners answered. No `checking`
    row for CHECK_STALL_S since the later of the last one and the oldest `done` step, with a runner whose latest row is reachable,
    is one alert per silence (a later `checking` row answers it), and a self-heal with one `check-stall-healed` row: the chains
    waiting for a busy ladder slot no longer hold the others (marked stale; the gate in tick_lane skips them). The runners' down
    marks are the probe's (count_slots). Returns the new alert's id, or None."""
    t = _now() if now is None else now
    rows = journal.read_cached(markers=(b'"checking"', b'"check-stall"', b'"alert-answer"'), cap=journal.KEY_CAP)
    ts = lambda r: time.mktime(time.strptime(r["ts"], "%Y-%m-%dT%H:%M:%S"))  # noqa: E731
    stall = lambda r: r.get("event") == "alert" and r.get("step") == "check-stall"  # noqa: E731
    i = next((k for k in range(len(rows) - 1, -1, -1) if rows[k].get("event") == "queue" and rows[k].get("state") == "checking"), -1)
    done_since = [s.get("entered_at", t) for x in load() for s in x["steps"]
                  if s["state"] == "done" and not never_checked(x, s) and not s.get("train_cleared")]  # only steps that wait for a check
    since = max(ts(rows[i]) if i >= 0 else 0.0, min(done_since, default=0.0))
    if not done_since or t - since < CHECK_STALL_S:
        # a check started: the last silence's alert is answered (one alert a silence, so only the last one before it can be open)
        j = next((k for k in range(i - 1, -1, -1) if stall(rows[k])), -1) if i >= 0 else -1
        if j >= 0 and not any(r.get("event") == "alert-answer" and r.get("id") == rows[j]["id"] for r in rows[j + 1:]):
            journal.append("alert-answer", id=rows[j]["id"], action="check-back", ok=True, detail="a check started again")
        return None
    up = [n for n, r in dict(RUNNERS).items() if r.get("reachable")]
    if not up or any(stall(r) for r in rows[i + 1:]):
        return None  # every runner down is the runner-down alert's; this silence is already said
    stale = [n for n, w in dict(work.SLOT_WAITING).items() if w.get("busy")]
    for n in stale:
        work.SLOT_WAITING.get(n, {})["stale"] = True
    aid = alert("loop", "check-stall", f"no check started for {int((t - since) / 60)} min with {len(done_since)} step(s) done and {len(up)} "
                f"runner(s) answering; dropped {len(stale)} slot waiter(s) from the gate", str(journal.path()), [])
    journal.append("loop", state="check-stall-healed", alert=aid, slot_waiters=stale, runners=up,
                   detail=f"{len(stale)} slot waiter(s) no longer hold the chains")
    return aid


def machines_tick(root, now: float | None = None) -> None:
    """#6887 items 6/7, with `[machines]` entries that declare role in the pinned rules: what waits (the slot waiters and the `done`
    steps waiting for a check, as check_stall counts them) goes into the minute's `capacity` row and, waited 10 min beside an idle
    runner, an `idle-while-waiting` row. A rules file that does not read is count_slots' to say; here it writes nothing."""
    from fichero_builder import machines
    try:
        ms = check_tool.load(check_tool.pinned_root(root)).machines
    except (OSError, ValueError, TypeError, tomllib.TOMLDecodeError):
        return None
    if not ms:
        return None
    t = time.time() if now is None else now
    waiting = [{"what": w.get("what", ""), "since": w.get("since", t), "why": f"waits for a {w.get('kind')} slot on {w.get('machine')}"}
               for w in machines.waiting()]
    waiting += [{"what": f"{x['id']}/{s['step']}", "since": s.get("entered_at", t), "why": "waits for a check"} for x in load()
                for s in x["steps"] if s["state"] == "done" and not never_checked(x, s) and not s.get("train_cleared")]
    machines.capacity(ms, check_tool.runner_rows(), len(waiting), t, os.getloadavg()[2])
    machines.idle_while_waiting(ms, waiting, t)
    return None


def restart_loop(root, tick_s: float = 30.0) -> int:
    """The watchdog's one restart per silence: the stale loop (loop.pid) and its children are killed, a new `builder loop` starts
    detached from the checkout's package, and loop.pid names it. A wedged tick never recovers by itself (2026-11-02)."""
    journal.STATE.mkdir(parents=True, exist_ok=True)
    pidf = journal.STATE / "loop.pid"
    try:
        old = int(pidf.read_text().strip())
    except (OSError, ValueError):
        old = 0
    if not old:  # no pid to kill: a second loop would tick beside the stuck one (review 2026-11-02), so say so and start nothing
        journal.append("loop", state="restart-refused", detail="no loop.pid: the loop has not written its pid, nothing was started")
        return 0
    if old:
        def kill_tree(pid: int) -> None:  # the whole tree: a build's script and xcodebuild are grandchildren and outlive a parent-only kill (2026-11-02)
            for c in subprocess.run(["pgrep", "-P", str(pid)], capture_output=True, text=True).stdout.split():
                kill_tree(int(c))
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
        kill_tree(old)
    pkg = Path(__file__).resolve().parents[1]
    log = open(journal.STATE / "loop.out", "a")
    p = subprocess.Popen([sys.executable, "-m", "fichero_builder", "loop", "--root", str(root), "--tick", f"{tick_s:g}", "--state", str(journal.STATE)],
                         cwd=str(pkg), env={**os.environ, "PYTHONPATH": str(pkg)}, stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True)
    pidf.write_text(f"{p.pid}\n")
    journal.append("loop", state="restarted", detail="restarted by the heartbeat watchdog", pid=p.pid, was=old)
    return p.pid


def agent_label(name: str, root) -> str:
    """The launchd label of one of the builder's agents: [harness].label_prefix (default local.builder) and the agent's name."""
    return f"{client.label_prefix(root)}.{name}"


def launch_agents(root, out, *, branch: str | None = None, state=None, tick_s: float = 30.0, port: int = 8766) -> list[Path]:
    """The owner's four LaunchAgents (dev-workflows.run.loop, run.loop-launchd): `builder loop` and the console (`builder status`)
    kept alive and started at login, `builder heartbeat` every three ticks, and `builder release` at 03:00 (run.release-stages). All run as the owner from the checkout's package;
    logs beside the journal."""
    import plistlib
    import tomllib

    branch = branch or tomllib.loads((Path(root) / "harness.toml").read_text())["land"]["branch"]  # the release agent freezes this branch's origin head
    pkg, out = Path(__file__).resolve().parents[1], Path(out)
    logs = Path(state) if state else journal.STATE
    st = ["--state", str(state)] if state else []
    jobs = {"loop": (["loop", "--root", str(root), "--tick", f"{tick_s:g}", *st], {"KeepAlive": True, "RunAtLoad": True, "AbandonProcessGroup": True}),
            "heartbeat": (["heartbeat", "--tick", f"{tick_s:g}", *st], {"StartInterval": int(3 * tick_s)}),
            "console": (["status", "--port", str(port), "--root", str(root), *st], {"KeepAlive": True, "RunAtLoad": True}),
            "release": (["release", "--root", str(root), "--branch", branch, *st], {"StartCalendarInterval": {"Hour": 3, "Minute": 0}})}  # #6726: the nightly release; no model runs while it is green
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, (args, when) in jobs.items():
        label = agent_label(name, root)
        f = out / f"{label}.plist"
        f.write_bytes(plistlib.dumps({"Label": label, "ProgramArguments": [sys.executable, "-m", "fichero_builder", *args],
                                      "WorkingDirectory": str(logs), "EnvironmentVariables": {"PYTHONPATH": str(pkg), "PATH": os.environ.get("PATH", ""), "PYTHONUNBUFFERED": "1",
                                                              **({"FICHERO_NIGHTLY_TEXT_TO": os.environ["FICHERO_NIGHTLY_TEXT_TO"]} if "FICHERO_NIGHTLY_TEXT_TO" in os.environ else {})},  # #6466: loop.log lagged the journal by hours
                                      "StandardOutPath": str(logs / f"{name}.log"), "StandardErrorPath": str(logs / f"{name}.log"), **when}))
        paths.append(f)
    return paths


def load_agents(paths, run=subprocess.run) -> list[str]:
    """`builder launchd --load`: each agent booted out (an old copy, ignored when none) and bootstrapped into the owner's GUI
    domain, so a reboot starts the loop and the console by themselves. One line per agent: loaded, or launchctl's own error."""
    dom = f"gui/{os.getuid()}"
    lines = []
    for p in paths:
        run(["launchctl", "bootout", f"{dom}/{Path(p).stem}"], capture_output=True, text=True)
        r = run(["launchctl", "bootstrap", dom, str(p)], capture_output=True, text=True)
        lines.append(f"loaded {Path(p).stem}" if r.returncode == 0 else f"FAILED {Path(p).stem}: {(r.stderr or r.stdout).strip()[-200:]}")
    return lines


def other_loop() -> int:
    """The pid of a live `builder loop` other than this process named in loop.pid, else 0. A launchd loop at login and a hand-started
    one must never tick together; a pid the reboot left behind (dead, or reused by another program) is no loop."""
    try:
        pid = int((journal.STATE / "loop.pid").read_text().strip())
    except (OSError, ValueError):
        return 0
    if pid == os.getpid():
        return 0
    cmd = subprocess.run(["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True).stdout
    return pid if "fichero_builder loop" in cmd else 0


SHELLS = remote_lane.SHELLS


def repane(listing: str | None = None) -> list[str]:
    """dev-workflows.run.loop-launchd: pane ids change after a reboot. An external lane whose registered pane is gone is pointed at
    the one live pane running something other than a shell (a Claude session) in its worktree or below it; none or several = left
    as it is. One `queue` row per move. ponytail: two dead lanes on one worktree both take its one session; a pane title match
    if that ever picks wrong."""
    if listing is None:
        try:
            r = subprocess.run(["tmux", "list-panes", "-a", "-F", "#{pane_id}\t#{pane_current_command}\t#{pane_current_path}"], capture_output=True, text=True)
        except OSError:
            return []  # no tmux on this PATH (the jail running the tests, a launchd PATH without it): nothing to re-point
        if r.returncode:
            return []  # no tmux server yet (the loop starts at login, before any session): next tick
        listing = r.stdout
    panes = [ln.split("\t") for ln in listing.splitlines() if ln.count("\t") == 2]
    live = {p[0] for p in panes}
    moved = []
    with journal.Lock("queue"):
        lanes = load()
        for x in lanes:
            if x.get("kind") != "external" or "pane" not in x or x["pane"] in live:
                continue  # a lane that never registered a pane is the owner's own branch: the intake rule's (#6501), not a lost session
            wt = os.path.realpath(x["worktree"])
            fit = [p[0] for p in panes if p[1].lstrip("-") not in SHELLS and (os.path.realpath(p[2]) + "/").startswith(wt + "/")]
            if len(fit) == 1:
                moved.append(f"{x['id']}: pane {x['pane']} -> {fit[0]}")
                journal.append("queue", lane=x["id"], state="repane", detail=moved[-1])
                x["pane"] = fit[0]
                x.pop("no_session", None)
            elif (not fit and x["cursor"] < len(x["steps"]) and (s := x["steps"][x["cursor"]])["state"] == "queued"  # #6500: nobody is on it, and a session would move it
                  and str(x.get("no_session", ""))[:10] < time.strftime("%Y-%m-%d")):  # at most one alert a lane a day (lead 2026-11-10: six at the first tick)
                x["no_session"], old = time.strftime("%Y-%m-%dT%H:%M:%S"), x["pane"]
                x["pane"] = ""
                moved.append(f"{x['id']}: pane {old or 'none'} gone, no session in its tree: no-session")
                journal.append("queue", lane=x["id"], step=s["step"], state="no-session", detail=moved[-1])
                alert(x["id"], s["step"], f"{x['id']}: {s['state']} since {x['no_session'][:16]}, nobody is on it; dispatch it (the loop runs it) or park it",
                      str(journal.STATE / "queue.json"), ["dispatch", "park"])
        if moved:
            save(lanes)
    return moved


def feed(procs: Procs, lanes_n: int, out=print) -> bool:
    """While fewer than `lanes_n` lanes have steps left, queue the next build-order milestone no lane holds. True if one was taken."""
    took = False
    while True:
        lanes = load()
        busy = [x for x in lanes if x["cursor"] < len(x["steps"])]
        # an external lane (a session of its own, or one holding a milestone) is not one of the loop's lanes, but it holds its milestone;
        # a finished external lane (a batch landed for it) frees its milestone, so the issues left open are briefed (soak 2026-11-02)
        # an external lane whose step the loop is checking, reviewing or landing uses one of the loop's lanes while it does
        if sum(1 for x in busy if x.get("kind") != "external" or x["steps"][x["cursor"]]["state"] != "queued") >= lanes_n:
            return took
        nxt = procs.next_milestone({x["id"] for x in lanes if x in busy or x.get("kind") != "external"} | _SKIPPED)
        if not nxt:
            return took
        lane_id, worktree, steps = nxt
        for st in steps:
            add(lane_id, worktree, st["step"], st["brief"], st["issues"], waits=st.get("waits"), milestone=st.get("milestone", ""))
        if not any(x["id"] == lane_id and x["cursor"] < len(x["steps"]) for x in load()):  # every step it has already ran: never again this run
            _SKIPPED.add(lane_id)
            journal.append("queue", lane=lane_id, step="-", state="question", detail="the milestone's open issues brief only steps this lane already ran")
            continue
        done_lanes = [x for x in lanes if x["steps"] and x["cursor"] >= len(x["steps"]) and x["id"] != lane_id]
        left = max(done_lanes, key=lambda x: x["steps"][-1].get("entered_at", 0.0)) if done_lanes else None
        journal.append("moves-on", lane=lane_id, left=f"{left['id']} {left['steps'][-1]['step']}" if left else "-", taken=steps[0]["step"])
        journal.append("queue", lane=lane_id, step="-", state="milestone", detail=f"taken: {len(steps)} steps")
        out(f"{lane_id}: taken from the build order, {len(steps)} steps")
        took = True


VERIFY_PENDING = "verify-pending"  # a product landing's head, waiting for every lane to go idle


def verify_landed(repo, branch: str, pkg, run=subprocess.run) -> tuple[int, str]:
    """`builder verify-all` over a clean detached worktree of the land branch's tip, removed after; never the loop's own checkout,
    whose local harness.toml and files judged a green landing red (2026-11-25 21:37, alert 1950: four guards and a test red there,
    green on a clean tree of 7ab1780)."""
    why = ""
    try:
        tip = land_tool.resolve_branch(repo, branch)
    except RuntimeError as e:
        tip, why = "", str(e)[-200:]
    if not tip:
        return 1, f"NOT VERIFIED: no tip of {branch} in {repo}: {why}"
    tree = tempfile.mkdtemp(prefix="verify-landed-")
    git = [land_tool.GIT, "-c", "safe.directory=*", "-C", str(repo)]
    try:
        r = subprocess.run([*git, "worktree", "add", "--detach", "-q", tree, tip], capture_output=True, text=True)
        if r.returncode:
            return 1, f"NOT VERIFIED {tip[:9]}: its clean tree could not be made: {(r.stderr or r.stdout).strip()[-300:]}"
        r = run([sys.executable, "-m", "fichero_builder", "verify-all", "--root", tree, "--state", str(journal.STATE)],
                cwd=str(pkg), capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(pkg)})
        return r.returncode, (r.stdout + r.stderr)[-2000:]
    finally:
        subprocess.run([*git, "worktree", "remove", "--force", tree], capture_output=True)
        shutil.rmtree(tree, ignore_errors=True)


def verify_when_idle(procs: Procs, chains: dict | None) -> None:
    """dev-workflows.run.verify-all (owner 2026-11-03): after a worker lane's MILESTONE is complete (its last step landed, some step product), once no lane is busy and no build runs, `builder verify-all`
    runs once over the loop's checkout: one `verify` row and its activity rows, an alert when red; it never pushes and takes the heavy lock."""
    marker = journal.STATE / VERIFY_PENDING
    if not marker.is_file() or any(t.is_alive() for t in BUILDS):
        return
    head = marker.read_text().strip()
    marker.unlink(missing_ok=True)

    def run_it():
        rc, output = procs.verify_all()
        journal.append("queue", lane="-", step="-", state="verified" if rc == 0 else "verify-failed", detail=f"{head[:9]}: {output[-300:]}")
        if rc:
            alert("-", "verify", f"verify-all after the landing of {head[:9]} is red: {(output.strip().splitlines() or [''])[-1]}", str(journal.STATE), [])
    if chains is None:
        run_it()
    else:
        t = threading.Thread(target=run_it, name="verify-all", daemon=True)
        BUILDS.append(t)
        t.start()


def reconcile_landed(procs: Procs, lane: dict, step: dict, head: str, chains: dict | None) -> None:
    """dev-workflows.run.issues-close-when-done (a): the landed step's issues reconciled OFF the queue's loop (a thread, like the
    daily jobs; inline only when `chains` is None, as in tests): one `issue-reconcile` row names each issue, its class and whether it closed."""
    lane_id, step_id = lane["id"], step["step"]
    issues = list(step.get("issues") or [])

    def run_it():
        try:
            results = procs.reconcile({"id": lane_id}, {"step": step_id, "issues": issues}, head)
        except Exception as e:  # noqa: BLE001 - the step has landed; a broken reconcile is a row, never a crash
            journal.append("queue", lane=lane_id, step=step_id, state="issue-reconcile", detail=f"failed: {e}"[:300])
            for n in issues:  # #6848: an issue left unread is an alert naming it, never only a row
                alert(lane_id, step_id, f"the reconcile of #{n} failed: {e}", str(journal.path()), [])
            return
        for x in results or []:
            if x["cls"] == "UNREAD":
                alert(lane_id, step_id, f"the reconcile left #{x['issue']} unread: {x['note']}", str(journal.path()), [])
        if results:
            journal.append("queue", lane=lane_id, step=step_id, state="issue-reconcile",
                           detail="; ".join(f"#{x['issue']} {x['cls']}{' closed' if x['closed'] else ''}" + (f": {x['note']}" if x["note"] and not x["closed"] else "") for x in results))
    if not issues:
        return
    if chains is None:
        run_it()
    else:
        t = threading.Thread(target=run_it, name="issue-reconcile-landed", daemon=True)
        BUILDS.append(t)
        t.start()


def _off_loop(name: str, run_it, chains: dict | None) -> None:
    """The gh and git calls a landing starts run in a thread beside the queue's loop (inline only when `chains` is None, as in tests)."""
    if chains is None:
        run_it()
    else:
        t = threading.Thread(target=run_it, name=name, daemon=True)
        BUILDS.append(t)
        t.start()


def file_simplify_notes(lane: dict, step: dict, r: dict, chains: dict | None = None) -> None:
    """A reviewer's `Simplify - <area>` notes become issues on the step's (else the lane's) milestone; a failure is an alert, never a block."""
    from fichero_builder import file_tool

    def run_it():
        try:
            file_tool.file_simplify(r.get("review") or "", milestone=lane.get("milestone") or "", step=step["step"], sha=r["head"][:9],
                                    alert=lambda why: alert(lane["id"], step["step"], why, "", []))
        except Exception as e:  # noqa: BLE001 - the step has landed; a broken filing is a row
            journal.append("queue", lane=lane["id"], step=step["step"], state="simplify-failed", detail=str(e)[:300])
    _off_loop("simplify-notes", run_it, chains)


def milestone_review(procs: Procs, lane: dict, step: dict, r: dict, chains: dict | None = None) -> None:
    """local.review.milestone-review (#7311): when a milestone's last step lands, ONE review of the milestone is queued on the
    reviewer-fable role (the `review` step kind); the mark file keeps a fix step landing on the same lane later from queueing a second.
    A failure is a row and an alert, never a block: the step has landed."""
    from fichero_builder import review

    root, ms = getattr(procs, "root", ""), lane.get("milestone") or ""
    if not root or not ms or lane.get("kind") == "external" or lane["id"].startswith(("review-", "burn-")) or lane["cursor"] < len(lane["steps"]):
        return
    area = slug(ms)
    mark = journal.STATE / f"milestone-review-{area}"
    tname = f"milestone-review-{area}"
    if mark.exists() or any(t.name == tname and t.is_alive() for t in BUILDS):
        return

    def run_it():
        try:
            rc, msg = review.start(root, area, written_by=review.written_by_of(root, review.MILESTONE_ROLE), role=review.MILESTONE_ROLE, milestone=ms,
                                   scope=f"milestone {ms}: the code its steps changed, its spec, its open issues")
        except Exception as e:  # noqa: BLE001
            rc, msg = 1, f"{type(e).__name__}: {e}"
        journal.append("queue", lane=f"review-{area}", step="review", state="milestone-review" if rc == 0 else "milestone-review-failed", detail=msg[:300])
        if rc:
            alert(lane["id"], step["step"], f"the review of milestone {ms} was not queued: {msg}"[:300], "", [])
        else:
            mark.write_text(r["head"])  # only a queued review stops the next landing from queueing another
    _off_loop(tname, run_it, chains)


def milestone_review_landed(procs: Procs, lane: dict, step: dict, r: dict, chains: dict | None = None, gh: str = "gh") -> None:
    """local.review.milestone-review: the milestone review landed: the builder files its report's bugs and comments on the milestone's issues
    (the worker has no GitHub login), then queues the bugs as fix steps on the milestone's own lane. A failure is a row and an alert."""
    from fichero_builder import file_tool, review

    root, ms = getattr(procs, "root", ""), lane.get("milestone") or ""
    area = lane["id"].removeprefix("review-")
    if not root or not ms or not lane["id"].startswith("review-") or not (journal.STATE / f"milestone-review-{area}").exists() or slug(ms) != area:
        return

    def run_it():
        try:
            filed = file_tool.file_milestone_review(review.report_of(root, area).read_text(), milestone=ms, sha=r["head"][:9], gh=gh)
            if filed:
                rc, msg = lane_from_issues(root, area, filed, gh=gh)
                journal.append("queue", lane=area, step="-", state="milestone-fixes" if rc == 0 else "milestone-fixes-failed", detail=msg[:300])
        except Exception as e:  # noqa: BLE001 - the review has landed; a broken filing is a row and an alert
            journal.append("queue", lane=lane["id"], step=step["step"], state="milestone-review-filing-failed", detail=f"{type(e).__name__}: {e}"[:300])
            alert(lane["id"], step["step"], f"the report of the review of milestone {ms} was not filed: {e}"[:300], "", [])
    _off_loop(f"milestone-review-landed-{area}", run_it, chains)


def issue_actions_landed(procs: Procs, lane: dict, head: str) -> None:
    """local.review.issues-fetched-and-applied-by-the-builder: the landed head's `_issue-actions/*.txt` applied with the builder's gh and the
    files deleted in the lane's tree, synchronously: the lane's next step is not claimed until this returns. A failure is a row."""
    from fichero_builder import issue_actions
    root = getattr(procs, "root", "")
    if not root or lane.get("kind") == "external":
        return

    try:
        issue_actions.apply_landed(lane, head, root=root)
    except Exception as e:  # noqa: BLE001 - the step has landed; a broken follow-up is a row, never a crash
        journal.append("issue-action", lane=lane["id"], spec="-", line="-", kind="failed", applied=False, detail=str(e)[:300])


RECONCILE = "issue-reconcile.last"  # when the nightly issue reconcile last started (epoch seconds)


def reconcile_when_due(procs: Procs, chains: dict | None) -> None:
    """dev-workflows.run.issues-close-when-done (b): once a day over every open issue, the dry-run TSV and ONE `issue-reconcile`
    row (the summary), closing only CLOSE-A/B. A thread like the daily builds; a failure is a row, never a crash."""
    if procs.reconcile_nightly is None or any(t.name == "issue-reconcile" and t.is_alive() for t in BUILDS):
        return
    marker = journal.STATE / RECONCILE
    try:
        if time.time() - float(marker.read_text()) < DAILY_S:
            return
    except (OSError, ValueError):
        pass
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(f"{time.time()}\n")

    def run_it():
        rc, output = procs.reconcile_nightly()
        journal.append("issue-reconcile", state="ok" if rc == 0 else "failed", detail=output.strip()[-1500:])
    if chains is None:
        run_it()
    else:
        t = threading.Thread(target=run_it, name="issue-reconcile", daemon=True)
        BUILDS.append(t)
        t.start()


DAILY = "daily-builds.last"  # when the daily builds last started (epoch seconds)
DAILY_S = 24 * 3600


def daily_when_due(procs: Procs, chains: dict | None) -> None:
    """#6390 (owner 2026-11-07): the iOS Simulator app and the Swift test target, which the build rung does not compile, built once a day
    on the build remote (`builder daily-builds`), busy lanes or not: a `daily-builds` row, and an alert when one is red. It runs
    in a BUILDS thread, so a re-exec waits for it. ponytail: one day from the last START; a down Air waits the day too."""
    if procs.daily_builds is None or any(t.name == "daily-builds" and t.is_alive() for t in BUILDS):
        return
    marker = journal.STATE / DAILY
    try:
        if time.time() - float(marker.read_text()) < DAILY_S:
            return
    except (OSError, ValueError):
        pass
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(f"{time.time()}\n")

    def run_it():
        rc, output = procs.daily_builds()
        journal.append("daily-builds", state={0: "green", 1: "red"}.get(rc, "not-run"), detail=output[-1500:])
        if rc == 1:  # #6502: the `: RED` lines only, never a tail of the verb's output; retry runs the builds now, not tomorrow
            red = [ln.strip() for ln in output.splitlines() if ": RED" in ln] or [output.strip()[-200:]]
            logs = [m for ln in red for m in re.findall(r"\(log (/\S+)\)", ln)]  # the file each red line names, else the folder
            alert("-", "daily-builds", f"a daily build is red: {'; '.join(red)}", " ".join(logs) or str(journal.STATE / "build-logs"), ["retry"])
        elif rc:  # the verb itself failed: its BUILDER BUG / COULD NOT RUN lines name why, else its last line; the row holds the traceback
            lines = output.strip().splitlines() or ["no output"]
            last = "; ".join(ln.strip() for ln in lines if "BUILDER BUG" in ln or "COULD NOT RUN" in ln)[:400] or lines[-1][:200]
            alert("-", "daily-builds", f"the daily-builds verb failed: {last}", str(journal.STATE / "journal.jsonl"), ["retry"])
    if chains is None:
        run_it()
    else:
        t = threading.Thread(target=run_it, name="daily-builds", daemon=True)
        BUILDS.append(t)
        t.start()


UV_PRUNE = "uv-prune.last"  # when the worker's uv cache was last pruned (epoch seconds)
UV_PRUNE_S = 7 * 24 * 3600


def uv_prune_when_due(procs: Procs, chains: dict | None) -> None:
    """#6589 2026-11-20 item 5: the worker's uv cache grows with every run; pruned weekly, one `uv-prune` row. A BUILDS thread, so a re-exec waits."""
    if procs.uv_prune is None or any(t.name == "uv-prune" and t.is_alive() for t in BUILDS):
        return
    marker = journal.STATE / UV_PRUNE
    try:
        if time.time() - float(marker.read_text()) < UV_PRUNE_S:
            return
    except (OSError, ValueError):
        pass
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(f"{time.time()}\n")

    def run_it():
        rc, output = procs.uv_prune()
        journal.append("uv-prune", state="done" if rc == 0 else "failed", detail=output[-300:])
    if chains is None:
        run_it()
    else:
        t = threading.Thread(target=run_it, name="uv-prune", daemon=True)
        BUILDS.append(t)
        t.start()


WORKER_CLI_S = 3600
WORKER_CLI_HELD_S = 300
START_SLOW_S = 2700  # a start whose own process still lives (the index build before `builder run`) has this long to open its window
START_GRACE_S = 300  # a sent step's session this young may have no window, process id or watcher yet: a restarted loop waits for it
START_BACKOFF_S = 60  # #6589 gains-auto: the first restart of a failed start waits this long, each further one twice the last


def start_backoff(lane: dict, s: dict, why: str) -> None:
    """#6589 gains-auto: a worker start that failed (its session gone, no session in its window) is started again after
    START_BACKOFF_S * 2**(restarts - 1), not at the next tick; one `recover` row (rule start-backoff)."""
    wait = START_BACKOFF_S * 2 ** (s["restarts"] - 1)
    s["start_after"] = _now() + wait
    journal.append("recover", rule="start-backoff", lane=lane["id"], step=s["step"], wait_s=wait, restarts=s["restarts"], detail=f"{why}: started again after {wait} s")


START_ERRORS = (("tmux", re.compile(r"\btmux\b|no server running|can't find (?:pane|window|session)", re.I)),
                ("sign-in", re.compile(r"/login|sign.?in|log.?in|oauth|unauthori[sz]ed|\b401\b|credential", re.I)),
                ("session-gone", re.compile(r"\bsession\b.{0,20}\b(?:gone|ended|not found|died)\b|\bno session\b", re.I)))


def start_error_class(tail: str) -> str:
    """#6589 gains-auto: the class of a failed start's last output: tmux, sign-in, session-gone, or other."""
    return next((name for name, rx in START_ERRORS if rx.search(tail or "")), "other")


def start_error_block(block, lane: dict, s: dict, why: str, tail: str, evidence: str = "") -> bool:
    """#6589 gains-auto: a step past RESTARTS blocks naming its start error class; while an alert of that class is open, the block
    is quiet and one `recover` row (rule start-error-one-alert) names that alert, so N lanes dying on one cause are one alert."""
    cls = start_error_class(tail)
    why, mark = f"{why} (start error class: {cls})", f"(start error class: {cls})"
    rows = journal.alert_rows()  # #8550: by marker, no cap
    answered = {r.get("id") for r in rows if r.get("event") == "alert-answer" and r.get("ok")}
    if same := next((r["id"] for r in rows if r.get("event") == "alert" and r.get("id") and r["id"] not in answered and mark in r.get("what", "")), None):
        journal.append("recover", rule="start-error-one-alert", lane=lane["id"], step=s["step"], error_class=cls, alert=same,
                       detail=f"{why}: alert {same} is open for this class")
        return block(s, why, evidence=evidence, quiet=True)
    return block(s, why, evidence=evidence)


QUICK_GONE_S = 60  # a session that ends 'gone' this soon is probed for a revoked sign-in at the next tick
WORKER_CLI_AT = [0.0]  # in memory: so the first tick after a start checks


def worker_cli_when_due(procs: Procs, chains: dict | None) -> None:
    """local.run.worker-cli-current: at start and hourly, the worker's claude matches the manager's and takes every lane's model."""
    every = WORKER_CLI_HELD_S if worker_cli.HELD[0] else WORKER_CLI_S  # held: probed every few minutes, so a new sign-in frees it soon
    if procs.worker_cli is None or any(t.name == "worker-cli" and t.is_alive() for t in BUILDS) or time.time() - WORKER_CLI_AT[0] < every:
        return
    WORKER_CLI_AT[0] = time.time()
    if chains is None:
        procs.worker_cli()
        return
    t = threading.Thread(target=procs.worker_cli, name="worker-cli", daemon=True)
    BUILDS.append(t)
    t.start()


def worker_cli_job(root, rules: dict, mdl: dict):
    """The real check: <workroot>/bin/claude against the manager's, with the Claude Code models of the builder and every lane's role."""
    from fichero_builder import start_tool, worker_cli

    work_root = rules.get("jail", {}).get("workroot")
    manager = start_tool.find_claude()
    if not (rules.get("jail", {}).get("user") and work_root and manager):
        return None
    worker = Path(work_root) / "bin" / "claude"

    def say(_model, _ver, what, why):
        alert("-", "worker-cli", what, why, ["retry"])
    j = jail.load(root)
    as_user = (j.sudo, "-n", "-H", "-u", j.user) if j and j.user and j.enabled else ()
    def job():
        try:
            worker_cli.check(worker, manager, worker_cli.wanted_models(mdl, [x.get("role") for x in load()]), say, as_user, user=rules["jail"]["user"],
                             token=start_tool.token_file(work_root))
        except Exception:  # noqa: BLE001 - never a silent thread: the probe's own failure is a row
            journal.append("worker-cli", state="error", detail=traceback.format_exc()[-1500:])
    return job


DEPS_LAST = "deps.last"  # the date `builder deps` last ran from the loop


def deps_when_due(procs: Procs, chains: dict | None) -> None:
    """local.deps.weekly: on [deps].day at or after [deps].hour, once a day, `builder deps` in a BUILDS thread (a re-exec waits)."""
    from fichero_builder import deps

    if (procs.deps is None and procs.deps_lock is None) or any(t.name == "deps" and t.is_alive() for t in BUILDS):
        return
    try:
        audit = procs.deps_lock() if procs.deps_lock is not None else None
    except Exception:  # noqa: BLE001 - an unreadable lock file is a row, never the loop's death
        journal.append("deps", state="error", detail=traceback.format_exc()[-1000:])
        audit = None
    if audit is not None:  # a lock file changed: the audit alone now, in its own thread; the weekly pass waits for its day
        spawn_deps(audit, chains)
        return
    if procs.deps is None:
        return
    marker = journal.STATE / DEPS_LAST
    try:
        last = marker.read_text().strip()
    except OSError:
        last = ""
    now = procs.now().timestamp()
    if not deps.due(procs.deps_cfg, now, last):
        return
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(time.strftime("%Y-%m-%d", time.localtime(now)) + "\n")

    spawn_deps(procs.deps, chains)


def spawn_deps(job, chains) -> None:
    def run_it():
        try:
            job()
        except Exception:  # noqa: BLE001 - a failed pass is a row, never the loop's death
            journal.append("deps", state="error", detail=traceback.format_exc()[-1000:])
    if chains is None:
        run_it()
    else:
        t = threading.Thread(target=run_it, name="deps", daemon=True)
        BUILDS.append(t)
        t.start()


GH_WATCH_LAST = "gh-watch.last"  # when `builder github-watch` last ran from the loop (epoch seconds)


def gh_watch_when_due(procs: Procs, chains: dict | None) -> None:
    """local.github.watch: every [github_watch].every_s, one pass in a BUILDS thread (a re-exec waits for it)."""
    if procs.gh_watch is None or any(t.name == "gh-watch" and t.is_alive() for t in BUILDS):
        return
    marker = journal.STATE / GH_WATCH_LAST
    try:
        if time.time() - float(marker.read_text()) < procs.gh_watch_s:
            return
    except (OSError, ValueError):
        pass
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(f"{time.time()}\n")

    def run_it():
        try:
            procs.gh_watch()
        except Exception:  # noqa: BLE001 - a failed pass is a row, never the loop's death
            journal.append("gh-watch", state="error", detail=traceback.format_exc()[-1000:])
    if chains is None:
        run_it()
    else:
        t = threading.Thread(target=run_it, name="gh-watch", daemon=True)
        BUILDS.append(t)
        t.start()


def gh_watch_job(root):
    """The loop's `builder github-watch` with the owner's gh and texter; (None, 600) when [github_watch].enabled is not true."""
    from fichero_builder import gh_watch

    cfg = gh_watch.load(root)
    return ((lambda: gh_watch.main_run(root, out=lambda s: None)) if cfg.enabled else None), float(cfg.every_s)


def deps_cfg(root):
    from fichero_builder import deps

    return deps.load(root)


def deps_job(root) -> Callable[[], int] | None:
    """The loop's weekly `builder deps` with the owner's gh, from the owner's checkout; None when [deps].enabled is not true."""
    from fichero_builder import deps

    return (lambda: deps.main_run(root, out=lambda s: None)) if deps.load(root).enabled else None


def deps_lock_job(root) -> Callable[[], Callable[[], object] | None] | None:
    """deps.scan.vulnerabilities-weekly: the audit alone, when a lock file changed; None when [deps].scan is not true."""
    from fichero_builder import deps_weekly

    return (lambda: deps_weekly.lock_change_job(root)) if deps_weekly.scan_on(root) else None


def real_watchdog(root, stop: Callable[[dict], None], tell: Callable[[dict, str], str]) -> Callable[[list], list]:
    """The watchdog with the real world: a session's last output is when its session log last grew (`session_progress`, #8259; a tmux
    repaint is not progress; an external lane's registered pane is told through `tell`), a rung's timeout is its [check] figure, the second strike stops the session and answers
    the watchdog's own alert with retry (local.watchdog.slow-work)."""
    from fichero_builder import watchdog

    cfg = check_tool.load(root)
    # the rungs whose figure is a whole-rung budget the ladder enforces; guard_timeout_s is per guard and perf's timeout_s is not
    # passed to its run, so those are unknown: watchdog.RUNG_S (and no rung is given less, for its lock wait)
    limits = {"build": cfg.build_timeout_s, "security": float(cfg.security.get("timeout_s", 0) or 0)}
    started = time.time()  # rung-starts older than this died with an earlier loop

    def nudge(lane, text):
        if lane.get("pane"):
            return tell(lane, text)
        j = jail.load(root)
        wins = worker_windows(j, lane["id"]) if j is not None and j.user else []
        if not wins:
            return "no window"
        from fichero_builder import tell as tell_mod
        ok = tell_mod.deliver(lambda *a: tmux_as_worker(j, *a), wins[0], text)  # #8014: the same confirm-and-retry path as run._tell
        return "" if ok else "the text still sat in the input line after three Enters"  # #8259: the result is kept, not dropped

    def pane_text(lane):
        """The lane's pane as an `-e` capture (None when there is none): what the watchdog's unsent-draft and idle-prompt rules read."""
        if lane.get("pane"):
            r = subprocess.run(["tmux", "capture-pane", "-e", "-p", "-t", lane["pane"]], capture_output=True, text=True)
            return r.stdout if r.returncode == 0 else None
        j = jail.load(root)
        wins = worker_windows(j, lane["id"]) if j is not None and j.user else []
        return (tmux_as_worker(j, "capture-pane", "-e", "-p", "-t", wins[0]) or None) if wins else None

    def enter(lane):
        if lane.get("pane"):
            subprocess.run(["tmux", "send-keys", "-t", lane["pane"], "Enter"], capture_output=True)
        elif (j := jail.load(root)) is not None and j.user and (wins := worker_windows(j, lane["id"])):
            tmux_as_worker(j, "send-keys", "-t", wins[0], "Enter")

    def redeliver(lane, step):
        return nudge(lane, jail.redelivery_text(lane.get("feed"), brief_of(step)))

    def stop_retry(lane_id, step, aid):
        lane = next((x for x in load() if x["id"] == lane_id), None)
        if lane is None:
            return "the lane is gone"
        stop(lane)
        rc, said = answer(aid, "retry") if aid else (1, "no alert to answer")
        return "" if rc == 0 else said

    def run(lanes):
        return watchdog.check(lanes, journal.rows(), time.time(), last_output=lambda lane: journal.session_progress(lane["id"]), rung_timeout=lambda r: limits.get(r, 0.0), only=ONLY[0], loop_start=started, try_running=lambda lane: lane["id"] in try_run.RUNNING and try_run.RUNNING[lane["id"]].is_alive(),
                              nudge=nudge, pane_text=pane_text, enter=enter, redeliver=redeliver, stop_retry=stop_retry, cancel=lambda head: check_tool.cancel_file(head).write_text("watchdog"),
                              alert=lambda lane, step, why: alert(lane, step, why, str(journal.STATE / "journal.jsonl"), ["retry", "park", "dismiss"]))
    return run


VELOCITY_AT: list = [0.0]  # when the velocity check last ran (builder.selftest)


def velocity_when_due() -> None:
    """The velocity check (watchdog.velocity_check) once every watchdog.VELOCITY_S, with the watchdog: one `velocity` row a run, one
    alert when the set of broken rules changes."""
    from fichero_builder import watchdog

    if _now() - VELOCITY_AT[0] < watchdog.VELOCITY_S:
        return
    VELOCITY_AT[0] = _now()
    try:
        watchdog.velocity_check(load(), journal.velocity_rows(), TRAIN_SIZE[0], _now(),
                                alert=lambda why: alert("-", "velocity", why, str(journal.STATE / "journal.jsonl"), ["dismiss"]))
    except Exception:  # noqa: BLE001 - the velocity check never stops the tick
        journal.append("loop", state="velocity-error", detail=traceback.format_exc()[-1500:])


PROFILE_AT: list = [0.0]  # when the load profile last ran (#6887)


def profile_when_due() -> None:
    """Once every 60 s: while the load is over load_profile.FLOOR, one row of the top processes in the state's load-profile.jsonl."""
    from fichero_builder import load_profile

    if _now() - PROFILE_AT[0] < 60:
        return
    PROFILE_AT[0] = _now()
    try:
        load_profile.capture(journal.STATE / "load-profile.jsonl")
    except Exception:  # noqa: BLE001 - the profile never stops the tick
        journal.append("loop", state="profile-error", detail=traceback.format_exc()[-1500:])


def nightly_when_due(procs: Procs, chains: dict | None) -> None:
    """dev-workflows.run.nightly-build: at the freeze the integration head is the night's candidate and the nightly starts: its own
    process when `procs.nightly_spawn` is set (local.nightly.detached; a running one is adopted by pid each tick), else its own thread."""
    say = lambda why: alert("-", "nightly", why, str(journal.STATE), ["retry"])  # noqa: E731
    if procs.nightly_spawn is not None:
        nightly.adopt(journal.STATE, say)
    nightly.when_due(procs.nightly, procs.nightly_runners, procs.now(), say, chains, BUILDS, spawn=procs.nightly_spawn)


ONLY: list = [()]  # [loop].only: the lanes the loop ticks; () = every lane in the queue (tests); the verb sets it (manager 2026-11-04)


def _ours(lane: dict) -> bool:
    return not ONLY[0] or lane["id"] in ONLY[0]


def manage(lane: dict, procs: Procs) -> bool:
    """run.loop-dispatch (#6466): an external lane in [loop].dispatch whose cursor step is queued (no session of its own says done)
    becomes a managed worker lane: its tree is <workroot>/wt-<lane> (its own tree is kept as `own_tree`), its pane is forgotten,
    one fresh session per batch (`fresh`). Written under the lock; one `queue` row `managed`. False when nothing changed."""
    if lane.get("kind") != "external" or (lane["id"] not in DISPATCH[0] and not lane.get("dispatch")) or lane.get("hold") or lane["cursor"] >= len(lane["steps"]):
        return False
    if lane["steps"][lane["cursor"]]["state"] != "queued":
        return False
    tree = str(Path(procs.workroot) / f"wt-{lane['id']}") if procs.workroot else lane["worktree"]
    with journal.Lock("queue"):
        lanes = load()
        x = next((y for y in lanes if y["id"] == lane["id"]), None)
        if x is None or x.get("kind") != "external":
            return False
        x.update(kind="worker", fresh=True, own_tree=x["worktree"], worktree=tree)
        x.pop("pane", None)
        x.pop("no_session", None)
        save(lanes)
    journal.append("queue", lane=lane["id"], step=lane["steps"][lane["cursor"]]["step"], state="managed",
                   detail=f"dispatched by the loop: a managed worker in {tree} (own tree {lane['worktree']})")
    return True


def _green_first(lane: dict) -> int:
    """#6506: a lane whose cursor step is a fresh `done` (a worker's or its own) ticks before one whose step an alert retried;
    a triage-only burn step (no code, cheap) ticks right after those."""
    s = lane["steps"][lane["cursor"]] if lane["cursor"] < len(lane["steps"]) else None
    return 0 if s and s["state"] == "done" and not s.get("retry_of") else 1 if s and s.get("triage_only") else 2


CLEAN_KEPT: dict = {}  # (lane, path) -> the reason last written, so a kept tree is one row, not one a tick


def _cg(cwd, *a) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(cwd), *a], capture_output=True, text=True)


def tree_descends(tree, sha) -> bool:
    """The tree's HEAD is `sha` or a commit after it. `safe.directory=*` as on every other read of a lane tree: the jail's worker owns it."""
    return bool(sha) and subprocess.run(["git", "-c", "safe.directory=*", "-C", str(tree), "merge-base", "--is-ancestor", sha, "HEAD"], capture_output=True).returncode == 0


def _cleanup_row(lane: dict, step: str, path: str, state: str, detail: str) -> None:
    journal.append("cleanup", lane=lane["id"], step=step, path=path, state=state, detail=detail)


def _remove_tree(lane: dict, step: str, tree: str, repo: str, on_removed: Callable[[str], None] = lambda tree: None) -> bool:
    """`git worktree remove` (never --force) of `tree`, run from `repo`; a dirty tree stays and one row says why. True when removed."""
    key = (lane["id"], tree)
    if _cg(tree, "status", "--porcelain").stdout.strip():
        why = f"{tree} kept: it has uncommitted changes"
    else:
        r = _cg(repo, "worktree", "remove", tree)
        if r.returncode == 0:
            CLEAN_KEPT.pop(key, None)
            _cleanup_row(lane, step, tree, "removed", f"{tree} removed")
            on_removed(tree)
            return True
        why = f"{tree} kept: {(r.stderr or r.stdout).strip()[-200:]}"
    if CLEAN_KEPT.get(key) != why:
        CLEAN_KEPT[key] = why
        _cleanup_row(lane, step, tree, "kept", why)
    return False


def clean_up(lane: dict, ref: str, on_removed: Callable[[str], None] = lambda tree: None) -> None:
    """#6589 item 16 (dev-workflows.run.loop-cleanup): a landed step whose head is an ancestor of `ref` loses its land-<lane> snapshot; a
    worker lane with no step left also loses its tree wt-<lane> and, when merged into `ref`, its branch. Never --force; one row each."""
    heads: dict = {}
    for s in lane["steps"]:
        tree = s.get("land_tree") or ""
        if s["state"] != "landed" or not s.get("head") or not tree or not os.path.isdir(tree):
            continue
        if any(o is not s and o.get("land_tree") == tree and o["state"] != "landed" for o in lane["steps"]):
            continue  # a later batch is using this same snapshot
        if not (h := heads.setdefault(tree, _cg(tree, "rev-parse", "HEAD").stdout.strip())) or _cg(tree, "merge-base", "--is-ancestor", h, ref).returncode or (
                h != s["head"] and ((c := _cg(tree, "cherry", ref, s["head"])).returncode or "+" in c.stdout)):
            continue  # it holds an unlanded sha, or not this step's head nor its rebased landing (#8553 review #5: the chain rebases the snapshot, so a landed piece's tree is never at its own head)
        _remove_tree(lane, s["step"], tree, _cg(tree, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip() or lane["worktree"], on_removed)
    wt = lane["worktree"]
    if (lane.get("kind") == "external" or not lane["steps"] or lane["cursor"] < len(lane["steps"]) or any(s["state"] != "landed" for s in lane["steps"])
            or os.path.basename(wt) != f"wt-{lane['id']}" or not os.path.isdir(wt)):
        return
    branch = _cg(wt, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    common = _cg(wt, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip()
    if not branch or branch == "HEAD" or not common:
        why = f"{wt} kept: its branch or git dir could not be read from this user"
        if CLEAN_KEPT.get((lane["id"], wt)) != why:
            CLEAN_KEPT[(lane["id"], wt)] = why
            _cleanup_row(lane, "", wt, "kept", why)
        return
    if _cg(wt, "merge-base", "--is-ancestor", branch, ref).returncode != 0 and not _fully_on(wt, ref, branch):
        why = f"{wt} kept: its branch {branch} is not merged into {ref}"
        if CLEAN_KEPT.get((lane["id"], wt)) != why:
            CLEAN_KEPT[(lane["id"], wt)] = why
            _cleanup_row(lane, "", wt, "kept", why)
        return
    if _remove_tree(lane, "", wt, common, on_removed):
        r = subprocess.run(["git", "--git-dir", common, "branch", "-D", branch], capture_output=True, text=True)
        _cleanup_row(lane, "", wt, "removed" if r.returncode == 0 else "kept", f"branch {branch} " + ("removed" if r.returncode == 0 else f"kept: {r.stderr.strip()[-200:]}"))
        prune_remote(lane, common, ref, branch)


def _fully_on(cwd, ref: str, commit: str) -> bool:
    """`git cherry ref commit` shows no '+': every commit of it is on `ref`, as itself or as a rebased copy."""
    r = _cg(cwd, "cherry", ref, commit)
    return r.returncode == 0 and not any(x.startswith("+") for x in r.stdout.splitlines())


def prune_remote(lane: dict, common: str, ref: str, branch: str) -> None:
    """local.landed.prune-branch (2026-11-26: 54 merged branches had piled up on origin): the lane's branch on origin goes when it is
    fully on `ref`; one with a commit of its own stays, with a row. No such branch on origin: nothing."""
    remote = ref.split("/", 1)[0] if "/" in ref else "origin"
    if _cg(common, "fetch", "-q", remote, f"refs/heads/{branch}").returncode != 0:
        return  # not on origin (or origin unreachable): nothing to prune
    if not _fully_on(common, ref, "FETCH_HEAD"):
        _cleanup_row(lane, "", f"{remote}/{branch}", "kept", f"{remote}/{branch} kept: it has commits not on {ref}")
        return
    r = _cg(common, "push", "-q", remote, "--delete", branch)
    _cleanup_row(lane, "", f"{remote}/{branch}", "removed" if r.returncode == 0 else "kept",
                 f"{remote}/{branch} " + ("deleted: fully on " + ref if r.returncode == 0 else f"kept: {(r.stderr or r.stdout).strip()[-200:]}"))


IDLE_S = 600  # reliab-1: queued work and nothing running, unexplained, this long is one alert
IDLE: dict = {"since": 0.0, "alerted": set()}


def idle_alert(chains: dict | None) -> None:
    """#6589 reliab-1: queued steps, no step in flight, no hold that explains it (paused lane, disk floor, night hold, drain, a heavy-lock
    hold) for IDLE_S: one `idle-queue` alert naming each queued lane and why it does not start; a (lane, reason) is said once until the
    idleness ends."""
    lanes = load()
    running = any(x["cursor"] < len(x["steps"]) and x["steps"][x["cursor"]]["state"] in ACTIVE for x in lanes) or any(
        not f.done() for k, f in (chains or {}).items() if k != "pool")
    causes = {}
    for x in lanes:
        if not _ours(x) or x.get("kind") == "external" or x["cursor"] >= len(x["steps"]) or x["steps"][x["cursor"]]["state"] != "queued":
            continue
        st = x["steps"][x["cursor"]]
        if x["paused"] or x["id"] in DISK_HELD or st.get("held") or DRAIN[0] or journal.manual_hold():
            continue  # a hold the journal or the console already shows
        undone = [w for w in st.get("waits", []) if not any(y["step"] == w and y["state"] == "landed" for z in lanes for y in z["steps"])]
        causes[x["id"]] = f"step {st['step']} waits for {', '.join(undone)}, which has not landed" if undone else f"step {st['step']} is queued and nothing starts it"
    if running or not causes:
        IDLE["since"], IDLE["alerted"] = 0.0, set()
        return
    IDLE["since"] = IDLE["since"] or time.time()
    new = {(k, v) for k, v in causes.items()} - IDLE["alerted"]
    if time.time() - IDLE["since"] >= IDLE_S and new:
        IDLE["alerted"] |= new
        why = f"queued work and nothing running for {IDLE_S // 60} min: " + "; ".join(f"{k}: {v}" for k, v in sorted(new))
        journal.append("loop", state="idle-queue", detail=why[:500])
        alert("-", "idle-queue", why, str(journal.STATE / "journal.jsonl"), [])


NO_PANE_S = 30 * 60  # an external lane's queued cursor step with no registered pane this long is one alert
LATE_START_S = 2 * 3600  # a step whose start_after is more than this ahead is shown in why_waiting and listed once a day


def external_pane_alert(now: float | None = None) -> list[str]:
    """#7762 (2026-12-15: three external lanes' queued land steps sat 8 h, "no registered pane", because the loop never sends an
    external lane): an external lane of ours, not paused or held, whose cursor step has been queued over NO_PANE_S with no registered
    pane is ONE alert naming it, actions `make-worker` and `park`; `no_pane_told` on the lane keeps it to one a step. The lanes named."""
    t = _now() if now is None else now
    told = []
    with journal.Lock("queue"):
        lanes = load()
        for x in lanes:
            if not _ours(x) or x.get("kind") != "external" or x.get("pane") or x.get("no_session") or x.get("paused") or x.get("hold") or x["cursor"] >= len(x["steps"]):
                continue
            st = x["steps"][x["cursor"]]
            if st["state"] != "queued" or t - st.get("entered_at", t) < NO_PANE_S or x.get("no_pane_told") == st["step"]:
                continue
            x["no_pane_told"] = st["step"]
            told.append(x["id"])
            alert(x["id"], st["step"], f"{x['id']}: step {st['step']} has been queued {(t - st['entered_at']) / 3600:.1f} h and no session is registered on it; "
                  "make it a managed worker lane (its tree is under the worker root) or park it", str(journal.STATE / "queue.json"), ["make-worker", "park"])
        if told:
            save(lanes)
    return told


def late_starts(lanes: list[dict], now: float | None = None) -> list[tuple]:
    """(lane, step, start_after) of every unlanded step whose `start_after` is more than LATE_START_S ahead."""
    t = _now() if now is None else now
    return [(x["id"], s["step"], s["start_after"]) for x in lanes for s in x["steps"]
            if s["state"] in ("queued", "sent") and s.get("start_after", 0) - t > LATE_START_S]


def late_start_alert(today: str = "", now: float | None = None) -> list[tuple]:
    """#7762 (36 steps carried a 16.6 h `start_after` overnight, unseen): one alert a day listing the steps whose start is more than
    LATE_START_S ahead; the state dir's `late-start.last` keeps it to one a day. The steps listed."""
    late = late_starts(load(), now)
    today = today or time.strftime("%Y-%m-%d")
    f = journal.STATE / "late-start.last"
    try:
        last = f.read_text().strip()
    except OSError:
        last = ""
    if not late or last == today:
        return []
    f.write_text(today + "\n")
    shown = ", ".join(f"{a}/{b} at {time.strftime('%H:%M', time.localtime(c))}" for a, b, c in late[:12]) + (f" and {len(late) - 12} more" if len(late) > 12 else "")
    alert("-", "late-start", f"{len(late)} step(s) wait on a start more than {LATE_START_S // 3600} h ahead: {shown}", str(journal.STATE / "queue.json"), [])
    return late


def park_alert() -> None:
    """#6851: a cap parks every running worker in the same tick; the alert is one row listing the lanes. Only `kill-window` ever
    stops a worker here, so a park leaves the tmux server and the other sessions alone."""
    lanes, PARKED[:] = sorted(set(PARKED)), []
    if lanes:
        alert("-", "cap-park", f"workers parked by a cap or a provider refusal: {', '.join(lanes)}; read the journal, then `builder queue resume`",
              str(journal.STATE / "journal.jsonl"), [])


DISK_FLOOR_MARK = "disk-floor.held"  # present while the floor holds lanes: survives a restart, costs one stat a tick (the journal is tens of MB)


def disk_floor_alerts(procs: Procs) -> None:
    """#6852: every lane held by the disk floor is one alert naming them, and the floor clearing is one more; the marker file
    under the state dir says which of the two the loop is in, so a restart repeats neither."""
    held, DISK_HELD[:] = sorted(set(DISK_HELD)), []
    mark = journal.STATE / DISK_FLOOR_MARK
    if not held and not mark.exists():
        return
    if held and not mark.exists():
        why = f"{procs.free_gb():.0f} GB free, under the floor of {DISK_FLOOR_GB[0]:g} GB: no new lane starts ({', '.join(held)} held)"
        mark.parent.mkdir(parents=True, exist_ok=True)
        mark.write_text(why + "\n")
        journal.append("loop", state="disk-floor", detail=why)
        alert("-", "disk-floor", why, str(journal.STATE / "journal.jsonl"), [])
    elif not held and (not DISK_FLOOR_GB[0] or procs.free_gb is None or procs.free_gb() >= DISK_FLOOR_GB[0]):
        mark.unlink(missing_ok=True)
        if DISK_FLOOR_GB[0] and procs.free_gb is not None:
            why = f"{procs.free_gb():.0f} GB free, over the floor of {DISK_FLOOR_GB[0]:g} GB: lanes start again"
            journal.append("loop", state="disk-floor-clear", detail=why)
            alert("-", "disk-floor", why, str(journal.STATE / "journal.jsonl"), [])


CYCLES_SEEN: set = set()
STUCK_TOLD = [""]  # the last `train-stuck` text alerted: one alert a stuck set


def _after_no_cycle(waiting: list) -> dict:
    """{key: the keys it rides after} among the waiting steps, with every train_after cycle broken: the oldest step of a cycle (lowest
    train_since) rides first, one `train-after-cycle` row per cycle found. A stacked step and its base are one node (a stack rides as
    one, so its members' edges are the stack's edges): a cycle through a stack is a cycle too."""
    since = {f"{x['id']}/{s['step']}": s.get("train_since", 0) for x, s in waiting}
    after = {k: set(s.get("train_after") or ()) & set(since) for (x, s), k in zip(waiting, since)}
    node = {k: f"{x['id']}/{s['stacked_on']}" if s.get("stacked_on") else k for (x, s), k in zip(waiting, since)}
    for _ in since:  # a stack of stacks: each key resolves to the bottom base
        node = {k: node.get(n, n) for k, n in node.items()}
    while True:
        members: dict = {}
        for k, n in node.items():
            members.setdefault(n, set()).add(k)
        graph = {n: {node[a] for k in ks for a in after[k]} - {n} for n, ks in members.items()}
        cycle = _a_cycle(graph)
        if not cycle:
            return after
        oldest = min(cycle, key=lambda n: min(since[k] for k in members[n]))
        gone = set().union(*(members[n] for n in cycle))
        for k in members[oldest]:
            after[k] -= gone
        keys = sorted(gone)
        if frozenset(keys) not in CYCLES_SEEN:
            CYCLES_SEEN.add(frozenset(keys))
            first = min(members[oldest], key=lambda k: since[k])
            journal.append("queue", lane=first.split("/")[0], step=first.split("/", 1)[1], state="train-after-cycle", other=", ".join(keys),
                           detail=f"{' -> '.join(cycle)} each rode after the next (a stack counts as one): {oldest}, the oldest, rides first")


def _a_cycle(after: dict) -> list:
    """One cycle of the rides-after graph as a list of keys, or []."""
    state: dict = {}

    def visit(k, path):
        state[k] = 1
        path.append(k)
        for n in sorted(after.get(k, ())):
            if state.get(n) == 1:
                return path[path.index(n):]
            if not state.get(n) and (c := visit(n, path)):
                return c
        path.pop()
        state[k] = 2
        return []
    for k in sorted(after):
        if not state.get(k) and (c := visit(k, [])):
            return c
    return []


def _release_held(s: dict) -> None:
    """Drop the marks of a step held by train_wait_land; the caller moves it to `done`, so its chain rebases it onto origin and checks it again."""
    for k in ("train_wait_land", "train_after", "train_since", "premerged", "train_wait_since", "train_wait_told"):
        s.pop(k, None)


def _cannot_move(x: dict, st: dict) -> str:
    """Why this step can move no further by itself, '' when it can: blocked or parked, or waiting for a train in a paused lane with
    no clearance and no train carrying it. A cleared step in a paused lane lands, so it is not here."""
    if st["state"] in ("blocked", "parked"):
        return f"it is {st['state']}"
    if st["state"] == "train" and x.get("paused") and not st.get("train_cleared") and not st.get("train_id"):
        return f"its lane {x['id']} is paused and no train has cleared it"
    return ""


def _stuck(keys) -> dict[str, str]:
    """{lane/step: why} of the keys among `keys` whose step cannot move (`_cannot_move`)."""
    want = set(keys)
    return {k: why for x in load() for st in x["steps"] if (k := f"{x['id']}/{st['step']}") in want and (why := _cannot_move(x, st))}


def _pending(keys, lanes: list | None = None) -> list[str]:
    """The keys among `keys` whose step still waits to land from a train: in a train, or cleared and not landed yet. A step that
    cannot move (`_cannot_move`) is not waiting: nothing is held behind it."""
    want = set(keys)
    return [f"{x['id']}/{st['step']}" for x in (load() if lanes is None else lanes) for st in x["steps"] if f"{x['id']}/{st['step']}" in want and not _cannot_move(x, st)
            and (st["state"] == "train" or (st["state"] in ("done", "checking", "reviewing") and st.get("train_cleared")))]


def _behind(key: str) -> list[str]:
    """The steps held by train_wait_land with `key` among their train_after: what waits behind it."""
    return [f"{x['id']}/{st['step']}" for x in load() for st in x["steps"] if st["state"] == "train" and st.get("train_wait_land") and key in (st.get("train_after") or ())]


HELD_ALERT_S = 2 * 3600  # a step held by train_wait_land this long raises one alert naming the chain


def held_alert() -> None:
    """One `alert` per held step past HELD_ALERT_S: who holds it and why, with resume (the holder's lane) and release (rebase it onto
    origin now). 2026-12-04: three steps waited 5-16 h behind one paused lane, with a journal row each."""
    told = []
    with journal.Lock("queue"):
        lanes = load()
        state = {f"{x['id']}/{st['step']}": (x, st) for x in lanes for st in x["steps"]}
        for x in lanes:
            for st in x["steps"]:
                since = st.get("train_wait_since") or st.get("entered_at") or _now()
                if st["state"] != "train" or not st.get("train_wait_land") or st.get("train_wait_told") or _now() - since < HELD_ALERT_S:
                    continue
                st["train_wait_told"] = st["train_wait_land"]
                holders = []
                for k in st.get("train_after") or ():
                    h = state.get(k)
                    holders.append(f"{k} ({_cannot_move(*h) or h[1]['state'] + (' cleared' if h[1].get('train_cleared') else '')})" if h else f"{k} (gone)")
                told.append((x["id"], st["step"], f"{x['id']}/{st['step']} has waited {(_now() - since) / 3600:.1f} h for {', '.join(holders) or 'nothing named'} "
                             f"(held by {st['train_wait_land']})"))
        if told:
            save(lanes)
    for lane_id, step, why in told:
        alert(lane_id, step, why, str(journal.STATE / "queue.json"), ["resume", "release"])


def other_heads(lane_id: str) -> list[tuple[str, str]]:
    """[(lane/step, head)] of every OTHER lane's step that has a head and has not landed: commits a step of this lane must never hold.
    A retired or dropped step is not work in flight (#7821): its head stays on the step as `retired_head`, which this skips."""
    return [(f"{x['id']}/{st['step']}", st["head"]) for x in load() if x["id"] != lane_id for st in x["steps"]
            if st.get("head") and st["state"] not in ("landed", "parked", "retired", "dropped")]


def told_at_done(lane: dict, s: dict, procs: Procs) -> None:
    """local.check.conflict-told-at-done: before the step's ladder, its head is test-merged (in memory) onto each step waiting for the
    train; one `conflicts-with` row per conflict, and the step is held out of that step's train, so it merges after it. A conflict
    with the land branch is the chain's own rebase, before any ladder slot (run.rebase-conflict-fix-round)."""
    head = s.get("head") or procs.head_of(lane)  # a worker lane's DONE: its tree's head (the chain fetches it later)
    if not head or s.get("premerged") == head:  # once per head: a chain held for a worker or a drain asks again next tick
        return
    mark_conflicts(lane, s, head, procs.premerge(lane, head))


def mark_conflicts(lane: dict, s: dict, head: str, hits: list | None) -> None:
    """`hits` of a premerge of `head`; None = it could not judge (the head is not in the engine repo yet: a worker lane's DONE before
    the chain fetched it, which asks again from the chain right after its fetch)."""
    if hits is None:
        return
    s["premerged"] = head
    s.pop("train_after", None)
    me, mine = f"{lane['id']}/{s['step']}", s.get("train_since") or float("inf")  # not waiting yet: the newer one
    freed = []  # 2026-11-26/27: seg-batch-6 and seg-select-1 each rode after the other and joined no train for 9 h
    with journal.Lock("queue"):
        lanes = load()
        for k, _f in list(hits):
            o = next((st for x in lanes for st in x["steps"] if f"{x['id']}/{st['step']}" == k), None)
            if o is None or me not in (o.get("train_after") or ()):
                continue
            if (o.get("train_since") or float("inf")) <= mine:  # the other is older: it goes first, so it stops waiting on this one
                o["train_after"] = [x for x in o["train_after"] if x != me] or None
                if o["train_after"] is None:
                    o.pop("train_after")
                freed.append(k)
            else:  # this one is older: it never waits on a step that waits on it
                hits = [h for h in hits if h[0] != k]
        if freed:
            save(lanes)
    for k in freed:
        journal.append("queue", lane=lane["id"], step=s["step"], state="train-after-cycle", other=k,
                       detail=f"{k} waited on {me} and {me} on it: {k}, the older, rides first; only {me} waits")
    if hits:
        s["train_after"] = sorted(k for k, _f in hits)
    store(lane, expect=(s["step"], s.get("head", "")))  # the chain's outcome is claimed from the file: these fields must be in it first
    if not hits:
        return
    for k, files in hits:
        journal.append("queue", lane=lane["id"], step=s["step"], state="conflicts-with", other=k,
                       detail=f"{head[:9]} conflicts with {k}, waiting for the train, in: {', '.join(files) or '(unknown)'}; it rides the train after it")


def train_on(procs: Procs) -> bool:
    return procs.train_run is not None and TRAIN[0].enabled


def train_waits(lane: dict, s: dict) -> bool:
    """A step the train cleared waits while an earlier step of the same train is still on its way to landing."""
    return any(x["id"] != lane["id"] and (
        (o.get("train_cleared") == s["train_cleared"] and o.get("train_pos", 0) < s.get("train_pos", 0))
        or (s.get("train_base") and o.get("train_cleared") == s["train_base"])) and o["state"] in ("done", "checking", "reviewing") for x in load() for o in live_steps(x))


TRAIN_THREAD: list = [None]  # the first train in flight
FIRST_TID: list = [""]
PROBE_TID: list = [""]  # local.train.swift-down-probe-train: the id of the probe train (an app step alone) the last pick boarded
SECOND: dict = {}  # local.train.second-train-on-the-first: {"tid", "thread", "base"} of a train started on the first one's candidate
HOSTED: dict = {}  # local.throughput.hosted-track-has-its-own-slot: {"tid", "thread", "base"} of the hosted train, beside SECOND so neither shuts out the other
TRAIN_DONE: dict = {}  # tid -> its Result, for the second train to read the first's outcome
TRAIN_STARTED: dict = {}  # tid -> (start time, spec, area, size, left; the record keeps area, size and left): the loop's own deadline for a train thread (#7726)
ABANDONED: set = set()  # tids the loop timed out while their thread still ran: no longer live, a late result is ignored (#7726)
RECENT: list = []  # the last train results, newest last (kept with TRAIN_SIZE in the state dir)


def _waiting_for_train() -> list[tuple[dict, dict]]:
    """[(lane, step)] of every step in state `train` of the lanes in [loop].only, wherever the lane's cursor stands, oldest first (the
    train's queue order; local.train.steps-off-cursor-still-board); a stacked step comes right behind the step under it, and not at all
    while that one is not waiting (local.step.stacks-on-a-waiting-step)."""
    got = sorted([(x, st) for x in filter(_ours, load()) for st in x["steps"] if st["state"] == "train" and "train_back" not in st and not (x.get("paused") and not st.get("train_cleared"))],  # local.train.paused-lane-never-boards (#8420)
                 key=lambda p: p[1].get("train_since", 0))
    return _under_first(got)


def _under_first(got: list) -> list:
    out = [p for p in got if not p[1].get("stacked_on")]
    for x, st in got:
        if st.get("stacked_on") and (j := next((k for k, (y, u) in enumerate(out) if y["id"] == x["id"] and u["step"] == st["stacked_on"]), None)) is not None:
            out.insert(j + 1, (x, st))
    return out


TRAIN_SIZE: list = [0]  # the next train's size (0 = [train].max_steps); kept in the state dir (train-memory.json) across a restart
MEMORY_READ: list = [False]
AREA_MEM: dict = {}  # [train].by_area: "docs" | "other" -> ([size], recent results); the "app" area (and every train with the key off) uses TRAIN_SIZE and RECENT
GATE: dict = {}  # local.reliable.no-second-train-on-a-doomed-first: area -> the last five first-train results, no-verdict ones too
GATE_NO = ("cancelled", "swift-held", "timeout", "infra", "error")  # one of these in the last five: no second train
AREA_SKIPS: dict = {}  # area -> trains that left while a step of it waited (fair boarding: at 3 it boards next)
LAST_AREA = [""]
FIRST_AREA = [""]  # the area of the train in flight


def _mem(area: str) -> tuple[list, list]:
    """(size list, recent list) of the area's memory; the one shared memory with `[train].by_area` off."""
    if not TRAIN[0].by_area or area in ("", "app"):
        return TRAIN_SIZE, RECENT
    return AREA_MEM.setdefault(area, ([0], []))


def _gate(area: str) -> list:
    """The second-train gate's last five results for the area (the shared one with `[train].by_area` off)."""
    return GATE.setdefault("app" if not TRAIN[0].by_area or area in ("", "app") else area, [])


def train_size_file() -> Path:
    """The file `queue train-size <n>` leaves: the loop reads it each tick, sets the next train's size and removes it."""
    return journal.STATE / "train-size"


def _size_by_hand() -> None:
    """`queue train-size <n>`: the size in the running loop's memory (every area's), written to train-memory.json at once. Editing
    train-memory.json by hand has no effect: the loop reads it once per process and writes it after every train."""
    f = train_size_file()
    try:
        n = int(f.read_text().strip())
    except FileNotFoundError:
        return
    except ValueError:
        f.unlink(missing_ok=True)
        journal.append("queue", lane="-", step="-", state="train-size-refused", detail="the train-size file did not hold a whole number")
        return
    f.unlink(missing_ok=True)
    if n < 1:
        journal.append("queue", lane="-", step="-", state="train-size-refused", detail=f"the train-size file held {n}: a size is 1 or more")
        return
    was = TRAIN_SIZE[0]  # a second `queue train-size` between the read above and this unlink is lost; an area not yet in AREA_MEM takes it from TRAIN_SIZE when first read
    TRAIN_SIZE[0] = n
    for sizes, _recent in AREA_MEM.values():
        sizes[0] = n
    _train_memory(save_it=True)
    journal.append("train-size", size=n, was=was, detail="set by `queue train-size`")


def _train_memory(save_it: bool = False) -> None:
    """TRAIN_SIZE and RECENT (and each area's with `[train].by_area`) in the state dir's train-memory.json: read once per process,
    written after every train. A missing or bad file starts at max_steps with no results, as before; a file with no areas (written
    before the key) is the app area's, and its size and results are copied to the other areas once."""
    f = journal.STATE / "train-memory.json"
    if save_it:
        d = {"size": TRAIN_SIZE[0], "recent": RECENT[-5:]}
        if TRAIN[0].by_area:
            d["areas"] = {a: {"size": AREA_MEM[a][0][0], "recent": AREA_MEM[a][1][-5:]} for a in ("docs", "other") if a in AREA_MEM}
        d["gate"] = {a: g[-5:] for a, g in GATE.items()}
        f.write_text(json.dumps(d) + "\n")
        return
    if MEMORY_READ[0]:
        return
    MEMORY_READ[0] = True
    with contextlib.suppress(OSError, ValueError, TypeError, AttributeError):
        d = json.loads(f.read_text())
        TRAIN_SIZE[0], RECENT[:] = (lift := lambda n, a="app" if TRAIN[0].by_area else "": max(n, min(TRAIN[0].size_min, train_size.cap(TRAIN[0], a))) if n else n)(int(d.get("size", 0))), [str(r) for r in d.get("recent", [])][-5:]
        for a in ("docs", "other"):
            m = (d.get("areas") or {}).get(a) or {"size": TRAIN_SIZE[0], "recent": RECENT}
            AREA_MEM[a] = ([int(m.get("size", 0)) if a == "docs" else lift(int(m.get("size", 0)), a)], [str(r) for r in m.get("recent", [])][-5:])
        GATE.update({str(a): [str(r) for r in g][-5:] for a, g in (d.get("gate") or {}).items()})


def _area(procs: Procs, s: dict) -> str:
    """The step's area, by its head's diff; kept on the step (`train_area` of `train_area_head`) so the console, another process, reads it."""
    if s.get("train_area_head") != s.get("head"):
        s["train_area"], s["train_area_head"] = procs.area_of(s["head"]) if procs.area_of is not None else "app", s.get("head")
    return s["train_area"]


def _is_due(waiting: list, recent: list, base_tid: str, need: int = 0, area: str = "") -> bool:
    cfg = train_areas.overlay(TRAIN[0], area)  # local.train.settings-per-area: the area's own min_steps, max_wait_min, gather_min and lone_wait_min
    return bool(any(s.get("train_due") for _l, s in waiting) or train.due([s.get("train_since", 0) for _l, s in waiting], _now(), cfg, recent)
                or lone.left(cfg, waiting, _now(), base_tid, need,
                lambda: lone.near(waiting, load(), _ours, TRAIN[0].by_area))) \
        and not (base_tid and len(waiting) < (need or cfg.min_steps)) and not _gathering(waiting, base_tid, area)


GATHER_TOLD: list = [0.0]  # the oldest wait a `train-gathering` row was written for: one row a spell
GATHER_DUE: dict = {}  # area -> (oldest wait, when first seen due, steps waiting, when that count last grew): gather_min counts from the last (#8279)


def _gathering(waiting: list, base_tid: str = "", area: str = "") -> bool:
    """local.train.gathers-what-is-near (#7762). With `[train].gather_min`, a train that is due but has room (fewer steps than
    `max_steps`) does not start while a step of another lane is in its check or review now and the train has been due under
    gather_min minutes (from when it was first due, #8279, or another step last boarded, #8487; never past max_wait_min from due):
    the steps about to pass ride with it. Never for a second train, a step marked `train_due`, or with nothing in a check. One `train-gathering` row a spell."""
    g, most = (c := train_areas.overlay(TRAIN[0], area)).gather_min, c.max_wait_min * 60
    if g <= 0 or base_tid or not waiting or len(waiting) >= TRAIN[0].max_steps or any(s.get("train_due") for _l, s in waiting):
        return False
    oldest = min(s.get("train_since", 0) for _l, s in waiting)
    if (new := GATHER_DUE.get(area, (None, 0))[0] != oldest) or len(waiting) > GATHER_DUE[area][2]:  # `_is_due` asks once due: the wait starts; #8487: a step boarded inside it: it opens again
        GATHER_DUE[area] = (oldest, _now() if new else GATHER_DUE[area][1], len(waiting), _now())
    if _now() - GATHER_DUE[area][3] >= g * 60 or _now() - GATHER_DUE[area][1] >= most:
        return False
    near = lone.near(waiting, load(), _ours, TRAIN[0].by_area)
    if near and GATHER_TOLD[0] != oldest:
        GATHER_TOLD[0] = oldest
        journal.append("train", state="train-gathering", waiting=len(waiting), near=near[:8],
                       detail=f"{len(waiting)} step(s) wait and {len(near)} more are in their checks: the train waits up to {g:g} min for them")
    return bool(near)


def _choose_area(waiting: list, base_tid: str, procs: Procs, busy: frozenset = frozenset()) -> tuple[str, list] | None:
    """local.train.one-area-per-train: (area, its waiting steps) of the next train, None when none is due. Docs first, at once unless `[train.docs]` is set (#8279); an area passed over by 3 trains boards next; after an app train an "other" step that is due boards first; else the area waiting longest."""
    groups: dict = {}
    held = tip_watch.held_areas()  # an open tip-watch escape: that area boards nothing until the tip is green
    for p in waiting:
        if (area := _area(procs, p[1])) not in held and area not in busy:  # busy: a train of that area runs now (areas_at_once)
            groups.setdefault(area, []).append(p)
    if base_tid and FIRST_AREA[0]:  # a second train rides the first one's candidate: the same area
        groups = {a: g for a, g in groups.items() if a == FIRST_AREA[0]}
    ready = {a: g for a, g in groups.items() if (a == "docs" and "docs" not in TRAIN[0].areas) or AREA_SKIPS.get(a, 0) >= 3
             or _is_due(g, _mem(a)[1][-5:], base_tid, 0, a)}
    if not ready:
        return None
    oldest = lambda a: min(s.get("train_since", 0) for _l, s in ready[a])  # noqa: E731
    starved = [a for a in ready if AREA_SKIPS.get(a, 0) >= 3]
    pick = (min(starved, key=oldest) if starved else "docs" if "docs" in ready else "other" if "other" in ready and LAST_AREA[0] == "app"
            else min(ready, key=oldest))
    for a in groups:
        AREA_SKIPS[a] = 0 if a == pick else AREA_SKIPS.get(a, 0) + 1
    LAST_AREA[0] = pick
    return pick, groups[pick]


def _follow_now(root, why: str = "") -> str:
    """One follow of the landed builder code at once (`follow.now` lifts the [loop].follow_min_s hold); the loop then re-execs at its next tick."""
    if not root:
        return ""
    (journal.STATE / "follow.now").touch()
    FOLLOWED_AT[0] = time.time()
    got = follow_landed(root, why=why) if why else follow_landed(root)
    FOLLOWED[0] = FOLLOWED[0] or got.startswith("followed")
    return got


def _save_areas(seen: list) -> None:
    """The area of each (lane, step) in `seen`, saved on the step in the lanes file."""
    with journal.Lock("queue"):
        lanes = load()
        for x, s in seen:
            st = next((y for z in lanes if z["id"] == x["id"] for y in z["steps"] if y["step"] == s["step"]), None)
            if st is not None:
                st["train_area"], st["train_area_head"] = s["train_area"], s["train_area_head"]
        save(lanes)


def _pick_train(base_tid: str, procs: Procs | None = None, hosted: bool = False, beside: bool = False, busy: frozenset = frozenset()) -> tuple | None:
    """The steps the next train takes, with their `train_id` set: (tid, spec, size, left, area); None when none is due. `area` is ""
    with `[train].by_area` off. `beside`: a probe train runs, so none boards beside it."""
    touches_app = procs.touches_app if procs else (lambda lane, step: True)
    waiting = _under_first([(x, s) for x, s in _waiting_for_train()
                            if not s.get("train_id") and not s.get("train_wait_land") and s.get("owed_wait_until", 0) <= _now()])  # a step another train holds is not taken twice; a held one is rebased first
    first = {}  # one step per lane per train: of a lane's steps off the cursor, the earliest boards first (a stacked step rides with its base)
    for x, s in waiting:
        if not s.get("stacked_on"):
            first[x["id"]] = min(first.get(x["id"], len(x["steps"])), x["steps"].index(s))
    waiting = _under_first([(x, s) for x, s in waiting if not s.get("stacked_on") and x["steps"].index(s) == first[x["id"]]]
                           + [(x, s) for x, s in waiting if s.get("stacked_on")])  # a stacked step stays only if its base stayed
    keys = {f"{x['id']}/{s['step']}" for x, s in waiting}
    # local.train.swift-down-holds-app-steps (2026-12-04 09:39-12:19: six trains cancelled on a Swift NOT RUN, each carrying an app step)
    down = check_tool.swift_down() if TRAIN[0].swift_down_holds_app_only else None
    app = {f"{x['id']}/{s['step']}" for x, s in waiting if touches_app(x, s)} if down else set()
    held = app if down and down.get("down") else set()  # down: no app step boards, and none holds another back by train_after
    if down and down.get("down"):  # local.reliable.swift-held-is-its-own-result: a step whose train was swift-held waits while Swift is down; recovering, it boards first
        held |= {f"{x['id']}/{s['step']}" for x, s in waiting if s.get("waits_for") == "swift-runner"}
    after = queue_after.drop_disjoint(_after_no_cycle(waiting), waiting, procs)
    held_waiting = [p for p in waiting if f"{p[0]['id']}/{p[1]['step']}" in held and not p[1].get('stacked_on') and not after.get(f"{p[0]['id']}/{p[1]['step']}", set()) & keys]
    waiting = _under_first([(x, s) for x, s in waiting if f"{x['id']}/{s['step']}" not in held
                            and not (after.get(f"{x['id']}/{s['step']}", set()) - held) & keys])  # it merges after the step it conflicts with
    if hosted:  # local.throughput.hosted-train-track: tests.yml's Swift job is report-only, so no app step boards the hosted track
        tip_held = tip_watch.held_areas()
        waiting = _under_first([p for p in waiting if not touches_app(*p) and _area(procs, p[1]) not in tip_held])  # a held area boards nothing here either; a child of an excluded step goes with it
    if keys and not waiting and not held_waiting and not hosted:  # steps wait and none can board (the hosted track leaves app steps for the local train): what rides after is a loop, or leans on a step that cannot board
        why = ", ".join(sorted(keys)) + " wait for a train and none can board: " + "; ".join(f"{k} rides after {', '.join(sorted(v & keys))}" for k, v in sorted(after.items()) if v & keys)
        if why != STUCK_TOLD[0]:
            STUCK_TOLD[0] = why
            alert("-", "train-stuck", why, str(journal.STATE / "journal.jsonl"), [])
    # local.train.swift-down-probe-train (2026-12-05 10:44-14:35: 18 steps waited, every one an app step or after one, and only a train
    # carrying an app step runs Swift): the oldest app step boards alone as a probe, on a timer or when nothing else can board
    if held_waiting and not base_tid and not beside and (why := check_tool.swift_probe_train_due(TRAIN[0].swift_probe_min, len(waiting), len(held_waiting))):
        tid, spec = _board(held_waiting[:1], base_tid)
        check_tool.swift_probe_train_boarded(tid, spec[0]["key"], why)
        PROBE_TID[0] = tid
        return tid, spec, 1, len(held) - 1 + len(waiting), ""
    area, seen = "", []
    if TRAIN[0].by_area and not hosted:
        seen, was = list(waiting), [s.get("train_area_head") for _x, s in waiting]
        got = _choose_area(waiting, base_tid, procs, busy)
        if [s.get("train_area_head") for _x, s in seen] != was:  # a head classified now: save it, so no tick runs its diff again and the console shows it
            _save_areas(seen)
        if got is None:
            return None
        area, waiting = got
    elif not _is_due(waiting, RECENT[-5:], base_tid, TRAIN[0].hosted_min_steps if hosted else 0):
        return None
    sizes = _mem(area)[0]
    top, size = (t := train_size.cap(TRAIN[0], area)), min(sizes[0] or t, t)  # the area's own cap (`[train.<area>].max_steps`), else max_steps
    if TRAIN[0].size_floor:  # the floor: the memory's size never leaves green, cleared steps waiting (one named in a red rides alone or waits)
        eligible = [p for p in waiting if p[1].get("train_red_head") != p[1].get("head")]
        floor = min(TRAIN[0].size_floor, top, len(eligible))
        if size < floor:
            journal.append("size-floor", size=floor, was=size, waiting=len(waiting), eligible=len(eligible),
                           detail=f"the size memory gave {size}; {len(eligible)} of {len(waiting)} waiting step(s) are eligible: the train takes {floor}",
                           **({"area": area} if area else {}))
            size, waiting = floor, eligible
    elif sizes[0] == 1 and len(waiting) >= 4 and top >= 2:  # a size of 1 left 4+ green steps landing one per train
        sizes[0] = 2
        journal.append("train-size", size=2, was=1, waiting=len(waiting), **({"area": area} if area else {}))
        _train_memory(save_it=True)
        size = min(sizes[0], top)
    # 2026-11-27 07:05-10:15: trains of 1-2 (the size halves after each non-green) took the same front steps in queue order every time
    # (bug-7077, nav-3, unresolved again and again) while training 1b, seg-select-1, 0.3, seg-batch-6 and 3.1 waited 3-5 h. The fewest
    # rides first, then the longest wait; a stacked step still follows its base
    waiting = _under_first(sorted(waiting, key=lambda p: (p[1].get("train_rides", 0), p[1].get("train_since", 0))))
    if app and not held:  # Swift is back, recovering: the first app step boards first, the other app steps wait for the next trains
        first = next((p for p in sorted(waiting, key=lambda p: p[1].get("waits_for") != "swift-runner") if f"{p[0]['id']}/{p[1]['step']}" in app), None)
        waiting = ([first] if first else []) + [p for p in waiting if f"{p[0]['id']}/{p[1]['step']}" not in app]
    # local.train.unresolved-rides-alone (2026-12-07: the same three steps were unresolved together in train after train): a step left
    # unjudged by an unresolved train boards alone next, and no train of others takes it (or a step stacked on it) meanwhile
    n, out = len(waiting), set()
    for x, st in waiting:
        if st.get("train_unresolved_head") == st.get("head") or (st.get("stacked_on") and (x["id"], st["stacked_on"]) in out):
            out.add((x["id"], st["step"]))
    if out:
        waiting = waiting[:1] if (waiting[0][0]["id"], waiting[0][1]["step"]) in out else [p for p in waiting if (p[0]["id"], p[1]["step"]) not in out]
    waiting = waiting[:size]
    left = n - len(waiting)  # the rest wait for the next train
    tid, spec = _board(waiting, base_tid, "-h" if hosted else "-2")
    return tid, spec, size, left, area


def _board(waiting: list, base_tid: str, tag: str = "-2") -> tuple[str, list]:
    """A new train id; the steps `waiting` take its seats (`train_id`, `train_pos`). (tid, the train's spec)."""
    tid = "train-" + time.strftime("%Y%m%d-%H%M%S", time.localtime(_now())) + (tag if base_tid else "")
    spec = [{"key": f"{x['id']}/{s['step']}", "head": s["head"], "owed": list(s.get("owed") or [])} for x, s in waiting]  # the owed tests board with the step
    with journal.Lock("queue"):
        lanes = load()
        for i, (x, s) in enumerate(waiting):
            st = next(y for z in lanes if z["id"] == x["id"] for y in z["steps"] if y["step"] == s["step"])
            st["train_id"], st["train_pos"] = tid, i
            for k in ("train_due", "waits_for", "waits_why"):
                st.pop(k, None)
            if base_tid:
                st["train_base"] = base_tid  # it lands only after every step of that train
            else:
                st.pop("train_base", None)
        save(lanes)
    return tid, spec


def front_step(kind: str, culprit: dict, text: str, name: str = "") -> str:
    """A step at the front of the culprit's lane (`fix`: the tip is red; `revert`: it stayed red), boarding before the lane's queued work.
    Returns the step's name, "" when the lane is not known. `name`: the step's own name (default tip-<kind>-<culprit step>)."""
    with journal.Lock("queue"):
        lanes = load()
        lane = next((x for x in lanes if x["id"] == culprit.get("lane")), None)
        if lane is None:
            return ""
        name = name or f"tip-{kind}-{culprit.get('step', '')}"
        if any(s["step"] == name for s in lane["steps"]):
            return name
        brief = journal.STATE / f"brief-{lane['id']}-{name}.txt"
        brief.write_text(text)
        lane["steps"].insert(lane["cursor"], {"step": name, "brief": str(brief), "issues": [], "waits": [], "state": "queued",
                                              "head": "", "why": "", "rounds": 0, "restarts": 0, "entered_at": _now()})
        save(lanes)
    journal.append("queue", lane=lane["id"], step=name, state="queued", detail=f"the tip watch: {kind} for {culprit.get('step', '')}" if not kind.startswith("reds") else f"the known-reds list: a fix step for {culprit.get('step', '')}")
    return name


REDS_LANE = "base-reds-now"  # local.reds.each-entry-has-a-fix-step-a-cap-and-an-end: the lane of a fix step no landing owns
REDS_TOLD: dict = {}  # "cap" / (case, "expired") / (case, "no-lane") -> True: one alert each per process


def _case_file(case: str, kind: str, repo: str) -> str:
    """The file a known red lives in: a pytest id's path, a Swift case's suite file, a guard's script; '' when not found."""
    if kind == "pytest":
        return case.split("::")[0]
    if kind == "guard":
        name = case.removeprefix("guard:")
        r = subprocess.run(["git", "-C", repo, "ls-files", f"*{name}.py"], capture_output=True, text=True) if repo else None
        return (r.stdout.split() or [""])[0] if r is not None and r.returncode == 0 else ""
    train.REPO[0] = train.REPO[0] or repo
    return train._test_file(train._suite_name(case))


def _owning_lane(path: str, repo: str, branch: str) -> str:
    """The lane that last landed a change to `path`: the newest commit on the land branch touching it, matched to a step's head."""
    if not path or not repo:
        return ""
    r = subprocess.run(["git", "-C", repo, "log", "-20", "--format=%H", branch, "--", path], capture_output=True, text=True)
    shas = r.stdout.split() if r.returncode == 0 else []
    heads = {s.get("head", ""): x["id"] for x in load() for s in x["steps"] if s.get("state") == "landed" and s.get("head")}
    return next((heads[h] for h in shas if h in heads), "")


def reds_tick(root, now: float | None = None) -> list[str]:
    """local.reds.each-entry-has-a-fix-step-a-cap-and-an-end (#7762): with [train].reds_list, an entry older than reds_fix_after_min
    with no fix step gets one at the front of the lane that last landed a change to its file (or of REDS_LANE); more than reds_max
    entries is one alert; an entry older than reds_expire_h is one alert naming it and its fix step (the fix step is at the front of
    its lane, so the lane's next step waits for it while trains keep boarding). The fix steps filed now."""
    if not train.reds_on():
        return []
    cfg, now = TRAIN[0], time.time() if now is None else now
    entries = train.reds_entries()
    try:
        rules = tomllib.loads((Path(root) / "harness.toml").read_text())
        repo, branch = rules["check"]["engine_repo"], rules["land"]["branch"]
    except (OSError, KeyError, ValueError, tomllib.TOMLDecodeError):
        repo, branch = "", ""
    filed = []
    for case, v in sorted(entries.items(), key=lambda kv: kv[1].get("first_seen", 0)):
        age = now - float(v.get("first_seen") or now)
        if not v.get("fix") and age >= cfg.reds_fix_after_min * 60:
            path = _case_file(case, v.get("kind", "swift"), repo)
            lane = _owning_lane(path, repo, branch) or REDS_LANE
            text = (f"Fix the known red `{case}` ({v.get('kind', 'swift')}, red on the land branch since {time.strftime('%Y-%m-%d %H:%M', time.localtime(float(v.get('first_seen') or now)))}).\n"
                    f"File: {path or '(not found)'}\nLast failure line: {v.get('line') or '(none read)'}\n\n"
                    "Make it pass, or fix the code it tests; never skip, weaken or delete a test.\n")
            short = slug(case.split("::")[-1].split("/")[-1].removeprefix("guard:"))[:40]
            name = front_step("reds-fix", {"lane": lane, "step": case}, text, name=f"reds-fix-{short}")
            if name:
                fix = f"{lane}/{name}"
                train.reds_update(lambda d, c=case, fx=fix: d[c].update(fix=fx) if c in d else None)
                filed.append(fix)
            elif REDS_TOLD.setdefault((case, "no-lane"), False) is False:
                REDS_TOLD[(case, "no-lane")] = True
                alert("-", "reds-fix", f"the known red {case} has no fix step: neither a lane that landed {path or 'its file'} nor the lane {REDS_LANE} is in the queue", str(journal.STATE / train.BASE_REDS), ["retry"])
        if age >= cfg.reds_expire_h * 3600 and not REDS_TOLD.get((case, "expired")):
            REDS_TOLD[(case, "expired")] = True
            alert("-", "reds-expired", f"the known red {case} is over {cfg.reds_expire_h:g} h old; its fix step {v.get('fix') or '(none)'} has not landed", str(journal.STATE / train.BASE_REDS), [])
    if len(entries) > cfg.reds_max and not REDS_TOLD.get("cap"):
        REDS_TOLD["cap"] = True
        alert("-", "reds-cap", f"{len(entries)} known reds on the list, over [train].reds_max {cfg.reds_max}: no new flaky entry is added while over", str(journal.STATE / train.BASE_REDS), [])
    elif len(entries) <= cfg.reds_max:
        REDS_TOLD.pop("cap", None)
    return filed


def tip_tick(procs: Procs) -> None:
    """local.tip.watch-runs-everything: every [tip].every_min one watch cycle on a thread; nothing with the key at 0."""
    if procs.tip_env is None or (TIP_THREAD[0] is not None and TIP_THREAD[0].is_alive()) or not tip_watch.wake(TIP[0], _now()):
        return
    cfg = TIP[0]

    def run():
        try:
            tip_watch.cycle(cfg, procs.tip_env())
        except Exception:  # noqa: BLE001 - a watch error is a row; the next cycle tries again
            journal.append("loop", state="tip-watch-error", detail=traceback.format_exc()[-1500:])
    TIP_THREAD[0] = threading.Thread(target=run, name="tip-watch", daemon=True)
    TIP_THREAD[0].start()


HOSTED_REPORTED: set = set()  # first trains whose candidate the hosted track already ran in "report" mode


def _hosted_track(procs: Procs):
    """local.throughput.hosted-train-track, while a local train runs: "report" starts the hosted run of the local candidate once per
    train; "on", with no hosted train running and at least [train].hosted_min_steps steps waiting, boards them (steps that touch no app
    file) on the local candidate. (candidate, pick) or None."""
    mode, tid = TRAIN[0].hosted_track, FIRST_TID[0]
    cand = train.CAND.get(tid)
    if mode == "off" or not cand or (HOSTED.get("thread") and HOSTED["thread"].is_alive() and HOSTED.get("tid") not in ABANDONED):
        return None
    if mode == "report":
        if tid not in HOSTED_REPORTED and procs.hosted_report is not None:
            HOSTED_REPORTED.add(tid)
            threading.Thread(target=procs.hosted_report, args=(tid, cand), name="hosted-report", daemon=True).start()
        return None
    waiting = [p for p in _waiting_for_train() if not p[1].get("train_id") and not p[1].get("train_wait_land") and p[1].get("owed_wait_until", 0) <= _now()
               and not procs.touches_app(*p)]
    if len(waiting) < TRAIN[0].hosted_min_steps or not (pick := _pick_train(tid, procs, True)):
        return None
    return cand, pick


def train_when_due(procs: Procs, chains: dict | None) -> bool | None:
    """local.train.start: when `[train].min_steps` steps wait, or the oldest has waited `[train].max_wait_min`, one train runs over them
    (a thread; inline when `chains` is None). One at a time; a step's cheap rungs never wait for it."""
    procs.swift_canary()
    if not train_on(procs) or train_hold().exists():  # `queue hold-trains`: the running train finishes, none starts
        return
    if DRAIN[0]:  # new builder code on disk (a follow): no train starts on the old code, so the re-exec comes when the running one ends
        return
    if TRAIN[0].infra_is_not_red and (root_ := getattr(procs, "root", "") or ""):
        if why := rules_problem(root_):  # no train, no row per attempt: one alert until the file loads
            if RULES_ALERT[0] != why:
                RULES_ALERT[0] = why
                alert("-", "train", f"no merge train starts: harness.toml does not load: {why}", str(journal.path()), [])
            return
        RULES_ALERT[0] = ""
    _train_memory()
    _size_by_hand()
    first = TRAIN_THREAD[0] is not None and TRAIN_THREAD[0].is_alive() and FIRST_TID[0] not in ABANDONED
    base_tid, hpick, beside, early = "", None, False, None
    if first and not (SECOND.get("thread") and SECOND["thread"].is_alive()) and not (HOSTED.get("thread") and HOSTED["thread"].is_alive()) and (FIRST_TID[0] == PROBE_TID[0] and check_tool.swift_down() or area_trains.on(TRAIN[0]) and (early := _pick_train("", procs, beside=True, busy=area_trains.busy(TRAIN[0], _live_train_ids(), TRAIN_STARTED))) is not None):
        # local.train.swift-down-probe-train (#7815: steps waited behind a probe that cannot land) or local.train.areas-run-at-once (one train beside the running one): a train on no base, of another area, only when one is waiting
        first, beside = False, True
    if first:
        hpick = _hosted_track(procs)
    if hpick:  # local.throughput.hosted-train-track: boarded, on the running train's candidate
        base_tid, cand = FIRST_TID[0], hpick[0]
    elif first:  # local.train.second-train-on-the-first: one more, on the running train's candidate, only when the trains are mostly green
        if (TRAIN[0].overlap < 2 or (SECOND.get("thread") and SECOND["thread"].is_alive() and SECOND.get("tid") not in ABANDONED) or not (cand := train.CAND.get(FIRST_TID[0]))
                or sum(1 for r in _mem(FIRST_AREA[0])[1][-5:] if r in ("green", "conflict", "red-landed")) < TRAIN[0].overlap_min_green or not procs.build_free()
                or check_tool.swift_down()  # local.reliable.no-second-train-on-a-doomed-first: a probe boards only while it stands
                or any(r in GATE_NO for r in _gate(FIRST_AREA[0])[-5:])):
            return
        base_tid = FIRST_TID[0]
    with journal.Lock("queue"):
        lanes, requeued = load(), False
        for x in lanes:  # a train a restart cut short: its steps wait again
            for st in x["steps"]:
                if not first and not beside and st["state"] == "train" and "train_back" not in st and st.get("train_id") not in _live_train_ids() and (old := st.pop("train_id", None)):
                    train_record(old).unlink(missing_ok=True)
                    requeued = True
                    journal.append("queue", lane=x["id"], step=st["step"], state="train-requeued", detail="the train that held it did not finish: it waits for the next one")
        if requeued:
            save(lanes)
    resume = None
    if not first and not beside and RESUME:  # a train a restart cut off goes on from its candidate before any new one starts
        tid, resume = next(iter(RESUME.items()))
        RESUME.pop(tid)
        spec, size, left, area = resume["steps"], resume.get("size", len(resume["steps"])), resume.get("left", 0), resume.get("area", "")  # the record keeps what the train started with
        journal.append("train", state="train-resumed", id=tid, steps=[x["key"] for x in spec], detail=f"{tid} starts again on its candidate")
    elif (pick := hpick[1] if hpick else early or _pick_train(base_tid, procs, beside=beside, busy=frozenset() if base_tid else area_trains.busy(TRAIN[0], _live_train_ids(), TRAIN_STARTED))) is None:
        return
    else:
        tid, spec, size, left, area = pick
    kw = {**({"base": cand} if base_tid else {}), **({"hosted": True} if hpick else {}), **({"resume": resume} if resume else {}), **({"area": area} if area else {})}
    ar = {"area": area} if area else {}
    TRAIN_STARTED[tid] = (_now(), spec, area, size, left)
    journal.append("train-start", id=tid, state="started", steps=[x["key"] for x in spec], area=area, detail=f"{tid} starts with {len(spec)} step(s)")  # #7816: every train, not only the probe; its own event, since rows of event `train` are one per train, at its end

    def run_it():
        t0 = _now()
        config_error = False
        try:
            try:
                res = procs.train_run(spec, tid, **kw)
            except ValueError as e:
                if not rules_error(e):
                    raise
                # local.speed.train-follows-code-on-a-rules-error: the rules do not load (an unknown key, a bad value): the landed builder code
                # is followed now, whatever [loop].follow_min_s says, and the train starts once more; a second failure is the one alert below
                followed = _follow_now(getattr(procs, "root", "") or "")
                journal.append("train", id=tid, steps=[x["key"] for x in spec], result="rules-error", cause="infra", detail=str(e)[:300], followed=followed)
                res = procs.train_run(spec, tid, **kw)
            if tid in ABANDONED:  # #7726: the loop timed this train out; what its thread says now changes nothing
                journal.append("train", id=tid, state="train-late-result", detail=f"{tid} ended after the loop timed it out: its result is ignored")
                return
        except Exception as e:  # noqa: BLE001 - a train that cannot run is a row and an alert; its steps wait again
            if tid in ABANDONED:  # #7726: timed out by the loop already: no second row, no second alert
                return
            config_error = rules_error(e)
            # 2026-11-28: "PermissionError: [Errno 1] Operation not permitted" said neither where nor what: the row has both now
            journal.append("train", id=tid, steps=[x["key"] for x in spec], result="error", cause="infra", detail=f"{type(e).__name__}: {e}"[:500],
                           path=str(getattr(e, "filename", "") or ""), traceback=traceback.format_exc()[-3000:])
            alert("-", "train", f"the merge train {tid} could not run: {type(e).__name__}: {e}"[:300], str(journal.path()), [])
            res = train.Result(id=tid, steps=[x["key"] for x in spec], again=[x["key"] for x in spec], result="error")
        else:
            held = owed_held(res := area_trains.checked(procs, tid, res, spec), spec)  # areas-run-at-once: another area landed under it; a step held for its owed tests is not landed
            journal.append("train", id=tid, steps=res.steps, candidate=res.candidate, rungs=res.rungs, result=res.result, landed=[k for k in res.landed if k not in held],
                           cause=train.cause(res.result, res.why or (res.bisect or [""])[-1], res.base_red),
                           **({"known_reds": sum(int(x.get("known_reds", 0)) for x in res.rungs), "base_runs": sum(int(x.get("base_runs", 0)) for x in res.rungs)} if train.reds_on() else {}),
                           **({"owed_not_run": held} if held else {}),
                           back=res.back, again=res.again, bisect=res.bisect, extra_runs=res.extra_runs, seconds=round(_now() - t0, 1),
                           size=size, left=left, **ar, **({"ci": res.ci} if res.ci else {}), **({"aside": res.aside} if res.aside else {}),
                           **({"runner": res.runner, "reason": res.why} if res.result in ("infra", "interrupted") else {}),
                           **({"detail": res.why or (res.bisect or [""])[-1]} if res.result != "green" else {}))  # #7303: the reason, where readers look
            infra_streak(res)
            if res.result == "timeout":  # owner 2026-11-26: a train never holds its steps past [train].max_run_min; one alert, they wait again
                alert("-", "train", f"the merge train {tid} stopped after {TRAIN[0].max_run_min:g} min with no verdict; its {len(res.again)} step(s) "
                      f"wait for the next train ({(res.bisect or [''])[-1][:120]})", str(journal.path()), [])
        if base_tid:  # its result stands only when the first train landed every step it held
            hosted_track.await_first(base_tid, ABANDONED)
            under = TRAIN_DONE.get(base_tid)
            if under is None or under.back or under.again or under.result not in ("green",):
                journal.append("train", id=tid, steps=res.steps, result="cancelled", cause="conflict" if under is not None and under.result == "conflict" else ("new-red" if under is not None and under.result == "red" else "infra"), detail=f"cancelled: its base did not land ({base_tid}: "
                               f"{under.result if under else 'no result'})")
                res = train.Result(id=tid, steps=res.steps, again=list(res.steps), result="cancelled")
        TRAIN_DONE[tid] = res
        train.CANCEL.pop(tid, None)
        # local.train.speculative-cancel-is-no-result: its base's own result is already counted; a train that set its app steps aside on a
        # Swift NOT RUN says nothing about the size (dev-workflows.check.swift-tests-command)
        if not base_tid and not config_error:  # local.reliable.no-second-train-on-a-doomed-first: every first train, no verdict too
            (g := _gate(area)).append(res.result)
            del g[:-5]
            _train_memory(save_it=True)
        if res.result not in train.NO_VERDICT and not res.aside and not config_error:  # the loop's own rules error says nothing about the steps
            train_size.remember(_mem(area), size, res, TRAIN[0], area)
            _train_memory(save_it=True)
        apply_train(res, spec, procs)
        area_trains.rebase(TRAIN[0], procs, tid, area, res, _live_train_ids(), TRAIN_STARTED, base_tid)

    def run_it(body=run_it):  # the loop's deadline entries for this train go when its thread ends (TRAIN_STARTED holds its spec)
        try:
            body()
        finally:
            TRAIN_STARTED.pop(tid, None), hosted_track.FIRST_THREADS.pop(tid, None)  # a first train's thread entry goes with it
            ABANDONED.discard(tid)
    if base_tid:
        def base_failed(b=base_tid) -> str:  # it stops at its next run once the first train has a result that is not all landed
            u = TRAIN_DONE.get(b)
            return "" if u is None or (u.result == "green" and not u.back and not u.again) else f"its base {b} did not land ({u.result})"
        train.CANCEL[tid] = base_failed
        slot = HOSTED if hpick else SECOND
        slot.update(tid=tid, base=base_tid, thread=threading.Thread(target=run_it, name="merge-train-2", daemon=True))
        slot["thread"].start()
    elif beside:
        SECOND.update(tid=tid, base="", thread=threading.Thread(target=run_it, name="merge-train-2", daemon=True))
        SECOND["thread"].start()
    elif chains is None:
        FIRST_TID[0], FIRST_AREA[0] = tid, area
        run_it()
    else:
        FIRST_TID[0], FIRST_AREA[0] = tid, area
        TRAIN_THREAD[0] = hosted_track.FIRST_THREADS[tid] = threading.Thread(target=run_it, name="merge-train", daemon=True)
        TRAIN_THREAD[0].start()
    return True  # a train started (#8557: the tick's second call is skipped)


INFRA_LAST: dict = {}  # runner -> how many infra results in a row named it; a train that ran on it and proved something clears it
RULES_ALERT: list = [""]  # the rules error the loop already alerted; "" = the rules load


def infra_streak(res: train.Result) -> None:
    """Two infra results in a row for one runner raise one alert naming it; check_tool._DEAD already skips it until its probe is green."""
    if res.result != "infra" or not res.runner:
        if res.result in ("green", "red", "conflict", "unresolved"):
            INFRA_LAST.clear()
        return
    for r in filter(None, res.runner.split(",")):
        INFRA_LAST[r] = INFRA_LAST.get(r, 0) + 1
        if INFRA_LAST[r] == 2:
            alert("-", "train", f"the runner {r} proved nothing in two trains in a row ({res.why[:160]}); it is skipped until its probe is green",
                  str(journal.path()), [])


def rules_problem(root) -> str:
    """[train].infra_is_not_red: why harness.toml does not load ("" = it loads); a train starts only when it does, and the problem is alerted once."""
    from fichero_builder import check_tool
    try:
        check_tool.load(root)
        train.load(tomllib.loads((Path(root) / "harness.toml").read_text()))
    except (ValueError, tomllib.TOMLDecodeError, OSError) as e:
        return f"{type(e).__name__}: {e}"[:300]
    return ""


def _owed_short(st: dict, res: train.Result) -> list:
    """The tests a step owes that the train's whole-tests rung did not run."""
    ran = {d for r in res.rungs if r.get("name") == "whole-tests" and r.get("ok") for d in r.get("dirs") or ()}
    return sorted(set(st.get("owed") or ()) - ran)


def owed_held(res: train.Result, spec: list) -> dict:
    """key -> the owed tests this train did not run, for each cleared step that owes any (local.train.whole-tests-against-base): those steps
    are held, not landed. Read from the queue, like apply_train, for the steps still on this train at their head."""
    heads = {x["key"]: x["head"] for x in spec}
    held = {}
    for lane in load():
        for st in lane["steps"]:
            key = f"{lane['id']}/{st['step']}"
            if key in res.landed and heads.get(key) == st.get("head") and st["state"] == "train" and st.get("train_id") == res.id \
                    and (short := _owed_short(st, res)):
                held[key] = short
    return held


def apply_train(res: train.Result, spec: list, procs: Procs | None = None) -> None:
    """The train's verdict onto its steps, under the queue lock: a cleared step goes back to `done` (its chain then rebases and lands it,
    in train order), a sent-back one gets its failure as `train_back` (the next tick sends it to the lane), an unjudged one waits again.
    A step whose head moved while the train ran (a newer `builder done`) is left alone."""
    heads, alerts = {x["key"]: x["head"] for x in spec}, []  # alerts: list of tuples
    files = queue_after.read_files(procs, load(), heads) if any(b.get("kind") == "conflict" for b in res.back.values()) else {}  # git diffs before the lock
    with journal.Lock("queue"):
        lanes = load()
        for lane in lanes:
            for st in list(lane["steps"]):  # a copy: _park reorders the lane's steps
                key = f"{lane['id']}/{st['step']}"
                if key not in heads or st["state"] != "train" or st.get("train_id") != res.id or st.get("head") != heads[key]:
                    continue
                if res.result not in (*train.NO_VERDICT, "timeout", "error") and key not in res.aside:  # local.train.fair-boarding: a verdict is a ride
                    st["train_rides"] = st.get("train_rides", 0) + 1
                if key in res.landed and (short := _owed_short(st, res)):  # local.train.whole-tests-against-base
                    st.pop("train_id", None)
                    # a train that ran none of what a step owes proved nothing: the step waits [train].max_wait_min before it boards again,
                    # and the second time raises one alert instead of looping every minute
                    st["owed_not_run"] = st.get("owed_not_run", 0) + 1
                    st["owed_wait_until"] = _now() + TRAIN[0].max_wait_min * 60
                    journal.append("queue", lane=lane["id"], step=st["step"], state="owed-not-run",
                                   detail=f"{res.id} did not run the whole-tests dirs it owes ({', '.join(short)}): it waits "
                                          f"{TRAIN[0].max_wait_min:g} min for the next train")
                    if st["owed_not_run"] == 2:
                        alerts.append((lane["id"], st["step"], f"{key} came back owed-not-run twice ({res.id} ran none of {', '.join(short)}): "
                                       f"it waits {TRAIN[0].max_wait_min:g} min between trains"))
                    continue
                if key in res.landed:
                    st.update(state="done", why=f"cleared by {res.id}: lands next", entered_at=_now(), train_cleared=res.id)
                elif key in res.back and res.back[key].get("kind") == "conflict" and (earlier := [
                        x["key"] for x in spec[:[y["key"] for y in spec].index(key)] if x["key"] not in res.back]):
                    # it conflicts only with steps of this train, not with origin: no worker round. It waits for them to land, then its
                    # chain rebases it onto origin (a conflict THERE is the worker's round); cycle-safe as mark_conflicts
                    st.pop("train_id", None)
                    st["train_after"] = earlier = queue_after.holders(procs, lanes, key, earlier, files)
                    st["train_wait_land"], st["train_wait_since"] = res.id, _now()
                    st.pop("train_wait_told", None)
                    journal.append("queue", lane=lane["id"], step=st["step"], state="train-conflict-held", other=", ".join(earlier),
                                   detail=f"{res.id}: conflicts with {', '.join(earlier)} in the train: it waits for them to land, then is rebased onto origin")
                    continue
                elif key in res.back and ci.park_if_same_red(lane, st, res.back[key], res.id, _park, alerts):
                    continue
                elif key in res.back:
                    st["train_back"] = {"ok": False, **res.back[key]}
                    st["train_red_head"] = st["head"]  # named in a train red: the size floor leaves it out until its head changes
                    ci.keep_finding(st, res.back[key])
                elif res.result == "unresolved" and not res.base_red and not res.tooling and len(spec) == 1 and st.get("train_unresolved_head") == st["head"]:
                    # local.train.unresolved-rides-alone: unresolved with others, then alone, on a base that judged: the red is its own
                    red = next((r for r in reversed(res.rungs) if not r.get("ok") and r.get("tail")), {})
                    why = f"the merge train {res.id} is red with this step alone in it, after a train that left it unjudged"
                    st["train_back"] = {"ok": False, "kind": "red", "why": why,
                                        "findings": f"{why}.\n" + "\n".join(res.bisect) + (f"\n{red['name']} on the train candidate:\n{red['tail']}" if red else "")}
                    st["train_red_head"] = st["head"]
                    journal.append("queue", lane=lane["id"], step=st["step"], state="train-sent-back", detail=f"{res.id}: {why}"[:260])
                    continue
                else:
                    st.pop("train_id", None)
                    if res.result == "unresolved" and not res.tooling:  # local.train.unresolved-rides-alone: it boards alone next (a tooling result judged nothing)
                        st["train_unresolved_head"] = st["head"]
                    # cancelled: its base did not land, it boards the next train at once (speed idea 4); swift-held: no runner fits, it waits for one
                    # (local.reliable.swift-held-is-its-own-result); infra: it re-boards after a back-off (local.train.dead-runners-are-probed-again, #8552)
                    st.update({"cancelled": {"train_due": res.id}, "swift-held": {"waits_for": "swift-runner", "waits_why": res.why[:200]},
                               "infra": {"owed_wait_until": _now() + runner_wait.REBOARD_S}}.get(res.result, {}))
                    continue
                journal.append("queue", lane=lane["id"], step=st["step"], state="train-cleared" if key in res.landed else "train-sent-back",
                               detail=f"{res.id}: " + ("green; lands in train order" if key in res.landed else res.back[key]["why"][:200]))
        save(lanes)
    for lane_id, step, why in alerts:
        alert(lane_id, step, why, str(journal.path()), [])


HELPER_FAILS: dict = {}  # helper name -> [exception type, ticks running]: local.reliable.tick-helpers-are-guarded


def _safe(fn, *a):
    """local.reliable.tick-helpers-are-guarded (2026-12-05: a KeyError in idle_alert crash-looped the loop for 35 minutes): a per-tick
    helper that raises writes one `helper-error` row naming it, and the tick goes on; the same exception three ticks running is one alert."""
    name = getattr(fn, "__name__", str(fn))
    try:
        r = fn(*a)
    except Exception as e:  # noqa: BLE001 - no helper ends the loop
        journal.append("loop", state="helper-error", helper=name, detail=traceback.format_exc()[-1500:])
        was = HELPER_FAILS.get(name, ["", 0])
        HELPER_FAILS[name] = now = [type(e).__name__, was[1] + 1 if was[0] == type(e).__name__ else 1]
        if now[1] == 3:
            with contextlib.suppress(Exception):
                alert("-", "helper-error", f"{name} raised {now[0]} three ticks running: {e}"[:300], str(journal.STATE / "journal.jsonl"), [])
        return None
    HELPER_FAILS.pop(name, None)
    return r


def _land_cleared_off_cursor(lane: dict, procs: Procs, workers_n: int, push: bool, out, cursor_ctx: tuple | None = None) -> bool:
    """A step a train cleared lands wherever its lane's cursor stands: one tick_lane pass with the cursor on it (own empty handles and chains, the lane's session record kept), then the cursor back."""
    busy = False
    for key in [x["step"] for i, x in enumerate(lane["steps"]) if (cursor_ctx or i != lane["cursor"]) and x["state"] == "done" and x.get("train_cleared") and x.get("head") and not x.get("part2") and not x.get("left")]:  # a split or left-over step inserts steps at the cursor: it waits for it
        cur = next((x for x in load() if x["id"] == lane["id"]), None)
        names = [x["step"] for x in cur["steps"]] if cur else []
        if key not in names or (cur["steps"][names.index(key)]["state"], bool(cur["steps"][names.index(key)].get("train_cleared"))) != ("done", True):
            continue
        if cur["cursor"] == names.index(key):  # #8279: the cursor's own step lands as tick_lane always lands it (session, moves-on, verify-all), once its train's earlier steps have
            busy = (not train_waits(cur, cur["steps"][cur["cursor"]]) and tick_lane(cur, procs, cursor_ctx[0], workers_n, push, out, cursor_ctx[1])) or busy
            continue
        old, mine = cur["cursor"], {k: cur[k] for k in ("feed", "session_steps", "sent_misses") if k in cur}
        cur["cursor"] = names.index(key)
        snapshot(cur)
        try:
            busy = tick_lane(cur, procs, {}, workers_n, push, out, {}, off_cursor=True) or busy
        finally:
            back = next(x for x in load() if x["id"] == lane["id"])
            snapshot(back)
            back.pop("sent_misses", None)
            back.update(mine, cursor=old)
            store(back)
    return busy


def _cursor_to_stranded(lane: dict) -> bool:
    """A lane whose cursor stands on a parked, landed or dropped step (or past the end) goes first to its earliest `done` or
    sent-back step: `_advance` only visits the cursor's step, so those sat for 23 h on 2026-12-11 while the manager moved seven cursors by hand.
    One `cursor-advanced` row; the lane's own advance logic takes the cursor on from there."""
    steps = lane["steps"]
    if lane.get("kind") == "external" or (lane["cursor"] < len(steps) and steps[lane["cursor"]]["state"] not in ("parked", "landed", "dropped")):
        return False
    i = next((i for i, x in enumerate(steps) if i != lane["cursor"] and (x["state"] == "done" or "train_back" in x) and not x.get("train_cleared")), None)
    if i is None:
        return False
    lane["cursor"] = i
    store(lane)
    journal.append("queue", lane=lane["id"], step=steps[i]["step"], state="cursor-advanced", detail=f"the cursor stood on a parked, landed or dropped step; {steps[i]['state']} step {steps[i]['step']} is visited first")
    return True


PHASES: dict = {}  # #7762: seconds per part of the tick now running; the `loop` tick row carries the parts of a second or more
PHASE_NOW: list = ["", 0.0]


def _mark(name: str) -> None:
    """The part of the tick that starts now (#7762: the tick went from 39 s to 97 s and no row said where); "" ends the last one."""
    now = time.monotonic()
    if PHASE_NOW[0]:
        PHASES[PHASE_NOW[0]] = PHASES.get(PHASE_NOW[0], 0.0) + now - PHASE_NOW[1]
    PHASE_NOW[:] = [name, now]


TICK_MAX_S = 600  # #7725: a tick longer than this appends every thread's stack to tick-stack.txt, so the next hang names its line
TICK_STACK_MAX = 1 << 20  # tick-stack.txt starts again past 1 MB: only the latest hangs are kept


def tick(procs: Procs, handles: dict, *, workers_n: int, push: bool, out=print, chains: dict | None = None) -> bool:
    journal.STATE.mkdir(parents=True, exist_ok=True)
    t0, stacks = time.monotonic(), journal.STATE / "tick-stack.txt"
    with open(stacks, "w" if stacks.exists() and stacks.stat().st_size > TICK_STACK_MAX else "a") as f:
        faulthandler.dump_traceback_later(TICK_MAX_S, file=f)
        try:
            return remote_lane.WINDOWS.update(on=True) or _tick(procs, handles, workers_n=workers_n, push=push, out=out, chains=chains)
        finally:
            remote_lane.WINDOWS.clear()
            faulthandler.cancel_dump_traceback_later()
            if (took := time.monotonic() - t0) > TICK_MAX_S:
                journal.append("loop", state="tick-slow", detail=f"the tick took {took:.0f} s; the stacks are in tick-stack.txt")


def _tick(procs: Procs, handles: dict, *, workers_n: int, push: bool, out=print, chains: dict | None = None) -> bool:
    workers_n = min(WRITERS[0] or workers_n, LANES_CAP[0] or float("inf"))  # local.flow.writers-follow-the-checks: the count follow_capacity set this tick; local.loop.from-roadmap: the phase's lane count
    busy = False
    DISK_HELD.clear(), PARKED.clear()
    _mark("sweeps")
    _safe(tip_tick, procs)
    _safe(train_overdue)
    if getattr(procs, "root", "") and train.reds_on():
        _safe(reds_tick, procs.root)
    _safe(requeue_stranded_trains)
    early = _safe(train_when_due, procs, chains)  # #8557: a due train starts before the serial lane sweep (5-6 min with slow lanes)
    _safe(procs.reap_orphans, [x for x in load() if _ours(x)], set(handles))
    _mark("lanes")
    for lane in lane_priority.order(lanes := load(), handles, _green_first, _ours, needs_clean_up):
        try:
            if manage(lane, procs):
                lane = next(x for x in load() if x["id"] == lane["id"])
            snapshot(lane)  # #6589 reliab-1: before the stale watch stores this copy, so an outside park, move or drop is kept
            if stale.act(lane, q=importlib.import_module(__name__), chains=chains, hours=STALE_H[0], now=_now(), gh="gh"):
                lane = next(x for x in load() if x["id"] == lane["id"])
            snapshot(lane)  # #6589 reliab-1: what a `store` of this copy tells an outside change from
            if _cursor_to_stranded(lane):
                lane = next(x for x in load() if x["id"] == lane["id"])
                snapshot(lane)
            busy = _land_cleared_off_cursor(lane, procs, workers_n, push, out) or busy
            busy = tick_lane(lane, procs, handles, workers_n, push, out, chains, lanes=lanes) or busy
            if procs.cleanup_ref and needs_clean_up(lane):  # #8256: only a lane with something to remove
                with journal.Lock("queue"):  # a concurrent `builder done` resets land-<lane>; re-read the lane inside the lock, so HEAD is checked against the current queue
                    if cur := next((x for x in load() if x["id"] == lane["id"]), None):
                        clean_up(cur, procs.cleanup_ref, procs.drop_index)
        except Exception as e:  # noqa: BLE001 - the same for the tick's own work on a lane: a row, and the other lanes still tick
            if rules_newer_follow(e, getattr(procs, "root", "") or ""):  # local.safe.follow-before-refuse
                continue
            journal.append("loop", state="lane-error", lane=lane["id"], detail=traceback.format_exc()[-1500:])
            out(f"{lane['id']}: lane error (journal row lane-error); the loop goes on")
    busy = lane_priority.land_cleared_passes(load, lambda: lane_priority.order(load(), handles, _green_first, _ours, needs_clean_up), lambda lane: _safe(_land_cleared_off_cursor, lane, procs, workers_n, push, out, (handles, chains))) or busy  # #8279: land only, never manage or tick_lane again
    _mark("alerts")
    _safe(idle_alert, chains)
    _safe(lambda: lane_priority.starved_alert(handles, load(), _now(), _ours, alert, WRITING, str(journal.STATE / "queue.json")))
    _safe(external_pane_alert)
    _safe(late_start_alert)
    _safe(park_alert)
    _safe(held_alert)
    _safe(disk_floor_alerts, procs)
    _mark("train")
    if early is None and "train_when_due" not in HELPER_FAILS:  # #8557: and after it, unless the early call started a train or raised (one row a tick)
        _safe(train_when_due, procs, chains)
    _safe(daily_when_due, procs, chains)
    _safe(nightly_when_due, procs, chains)
    _mark("watchdog")
    if procs.watchdog is not None:  # local.watchdog.slow-work: slow steps, silent sessions, hung rungs, acted on once per cause
        try:
            for line in procs.watchdog(load()):
                out(f"watchdog: {line}")
        except Exception:  # noqa: BLE001 - the watchdog never stops the tick
            journal.append("loop", state="watchdog-error", detail=traceback.format_exc()[-1500:])
        _safe(velocity_when_due)
        _safe(profile_when_due)
    _mark("housekeeping")
    _safe(reconcile_when_due, procs, chains)
    _safe(uv_prune_when_due, procs, chains)
    _safe(worker_cli_when_due, procs, chains)
    _safe(try_run.when_due, procs)  # #8091: the workers' tries on GitHub ([ci].try_share; 0 = off)
    _safe(deps_when_due, procs, chains)
    _safe(gh_watch_when_due, procs, chains)
    if getattr(procs, "root", ""):
        from fichero_builder import build_reap, pin_prune, scratch, worker_reap
        _safe(scratch.daily, procs.root), _safe(pin_prune.when_due, procs.root), _safe(worker_reap.when_due, procs.root), _safe(build_reap.reap, procs.root)  # local.pin.hourly-prune; #8091 test-run cap; local.runner.reap-orphan-worker-builds
    if not busy:
        _safe(verify_when_idle, procs, chains)
        if getattr(procs, "root", ""):  # housekeeping at a quiet tick: the ladders' old scratch dirs (run.scratch-sweep)
            from fichero_builder import scratch
            _safe(scratch.when_idle, procs.root)
    return busy


DRAIN: list = [False]
DRAIN_MAX_S = 15 * 60  # 2026-11-11: a live worker session held the re-exec off 5 h; every other lane's check waited, silently, for a hand restart
DRAIN_ALERTED: list = [0.0]  # the DRAIN_SINCE a `drain-stalled` alert was raised for: one alert a drain spell


def drain_alert(chains: dict | None) -> None:
    """A drain past DRAIN_MAX_S raises one `drain-stalled` alert (2026-12-04: a rules edit held every check for 106 minutes behind
    back-to-back trains, with journal rows only): what changed and what is still alive, so it is seen in one tick."""
    if DRAIN_ALERTED[0] == DRAIN_SINCE[0]:
        return
    DRAIN_ALERTED[0] = DRAIN_SINCE[0]
    live = sorted(k for k, f in (chains or {}).items() if k != "pool" and not f.done())
    train = FIRST_TID[0] if TRAIN_THREAD[0] is not None and TRAIN_THREAD[0].is_alive() else ""
    alive = f"chains {', '.join(live) or 'none'}; train {train or ('second' if train_running() else 'none')}; builds {sum(t.is_alive() for t in BUILDS)}"
    alert("-", "drain-stalled", f"the loop waited {DRAIN_MAX_S // 60} min for a re-exec after the code or [check]/[jail] rules on disk changed; still alive: {alive}",
          str(journal.STATE / "journal.jsonl"), [])
DRAIN_SINCE: list = [0.0]
WAIT_TOLD: set = set()  # (lane, head) whose `waiting-for-worker` row this process wrote
BUILDS: list = []  # the post-landing dev builds' threads: a re-exec waits for them


PER_TICK_KEYS = ("stack_depth", "max_in_flight", "rounds", "max_rounds", "only", "dispatch", "blocked_hours", "sent_hours", "silent_minutes", "approved_pinned", "disk_floor_gb", "disk_thin_gb", "stale_hours", "done_stale_hours", "lanes_max", "lanes_min", "priority",
                 "follow_before_refuse", "drain_grace_s", "canary", "canary_min", "good_after_min", "throughput_row")  # #7762 Phase 0  # the `[loop]` keys `apply_loop_cfg` re-reads at every tick


def code_mark(root="") -> tuple:
    """What the running loop's code is: each fichero_builder source's name, size and mtime. Only a change here re-execs the loop
    (#7762: a rules edit alone re-reads the rules in place, see rules_mark). `root` is accepted for the callers that pass the loop's
    checkout and is not read."""
    pkg = Path(__file__).resolve().parent
    return tuple(sorted((f.name, f.stat().st_size, f.stat().st_mtime_ns) for f in pkg.glob("*.py")))


def rules_mark(root) -> tuple:
    """What the loop's once-read rules are (#6466): harness.toml minus the `[loop]` keys of PER_TICK_KEYS (#6589: those are read at
    every tick). A change makes the loop rebuild its procs from the file in place (`reread_rules`): no drain, no re-exec (#7762)."""
    f = Path(root) / "harness.toml" if root else None
    if f is None or not f.is_file():
        return ()
    try:
        cfg = tomllib.loads(f.read_text())
        cfg["loop"] = {k: v for k, v in cfg.get("loop", {}).items() if k not in PER_TICK_KEYS}
        return (hashlib.sha256(json.dumps(cfg, sort_keys=True, default=str).encode()).hexdigest(),)
    except (OSError, tomllib.TOMLDecodeError):
        return ("unreadable",)


# #7762: the Procs fields a rules reread leaves alone: each holds state of the running loop (the watchdog's loop_start, the nightly's runners,
# the jobs' schedules, the tip watch's closure over the pinned copy), so a change of what they read waits for a restart.
KEEP_ON_REREAD = frozenset({"watchdog", "nightly", "nightly_runners", "nightly_spawn", "deps", "deps_cfg", "deps_lock", "gh_watch",
                            "gh_watch_s", "worker_cli", "uv_prune", "tip_env", "swift_canary"})


def reread_rules(procs: Procs, root) -> None:
    """#7762: the rules the loop read once (`[check]`, `[jail]`, `[train]`, `[models]`, `[loop].tell`, ...) are read again from
    harness.toml and the procs' rules-dependent fields take the new values (not KEEP_ON_REREAD), so a rules-only edit costs no drain and
    no re-exec. A file that does not load leaves the procs as they were and `real_procs` sets `[queue]`, `[train]` and `[tip]` only after
    the whole file loaded, so this reread changes none of them; it says so in one `loop` row. `reload_rules` reads those three sections
    on every tick on its own, each with its own `*-cfg-refused` row, so a refused file can still change them through that path."""
    try:
        new = real_procs(root)
    except Exception as e:  # noqa: BLE001 - a bad edit is a row, never the loop's death
        journal.append("loop", state="rules-reread-refused", detail=str(e)[:300])
        return
    for f in fields(Procs):
        if f.name not in KEEP_ON_REREAD:
            setattr(procs, f.name, getattr(new, f.name))
    journal.append("loop", state="rules-reread", detail="harness.toml changed: the rules were read again in place")


RUNNERS: dict = {}  # runner -> its latest `runner` row (with `at`), written by the probe thread
PROBED_AT: list = [0.0]
RUNNER_ROW_S = 300  # with slots_from_runners off, the runners are probed for their rows this often, not every tick
PROBING: list = [None]
SLOT_WHY: list = [None]


def count_slots(root, tick_s: float = 30.0, probe=None, now=None, measured_s: float = 0.0) -> int:
    """local.flow.check-slots-from-runners: with `[check].slots_from_runners`, the runners are probed in a thread each tick (one `runner`
    row each) and the ladder slots are their count, `[check].parallel` a ceiling; a change of the count or a reason is one `slots` row.
    Off: work.SLOTS stays 0 and the ladders use `[check].parallel`, as before. [check] is the pinned copy's, as the ladders read it;
    a host with two gate dirs is probed once; that probe tests each dir's interpreter and each row carries its own dir's `python_ok`.
    `measured_s`: the loop's measured interval between ticks (#7760); a row is fresh for three of them, or of `tick_s` when that is longer."""
    from fichero_builder import check_tool
    try:
        cfg = check_tool.load(check_tool.pinned_root(root))
    except (OSError, ValueError, TypeError, tomllib.TOMLDecodeError) as e:  # the running loop keeps the last count and says so, once
        if rules_newer_follow(e, root):  # local.safe.follow-before-refuse: the last good count stands, no row; the new process counts
            return work.SLOTS[0]
        if SLOT_WHY[0] != ("refused", str(e)[:200]):
            SLOT_WHY[0] = ("refused", str(e)[:200])
            journal.append("slots", state="slots-cfg-refused", slots=work.SLOTS[0], detail=f"[check] does not read: {e}"[:300])
        return work.SLOTS[0]
    fake = probe is not None  # a test's fake probe: the rows are there at once
    probe = probe or (lambda n: check_tool.probe_runner(n, last=RUNNERS.get(n), max_load=cfg.runner_max_load, python=cfg.remote_python, gates=tuple(g for g in check_tool._runners(cfg) if g.partition(":")[0] == n.partition(":")[0])))  # a GUI proof under GUI_PROOF_S is carried over
    t_now = now if now is not None else time.time()

    def run():
        hosts: dict = {}
        for name in check_tool._runners(cfg):
            hosts.setdefault(name.partition(":")[0], []).append(name)
        for host, names in ((h, n) for h, n in hosts.items() if not check_tool._host_marked(h)):  # #8489: a timed-out host, once per window
            row = runner_prep.note_host(host, probe(names[0]))  # the host's row
            if DISK_FLOOR_GB[0] and row.get("free_gb") is not None and row["free_gb"] < DISK_FLOOR_GB[0]:  # local.check.gate-run-sweep
                try:
                    check_tool.sweep_gate_runs(names[0], cfg.run_keep_h)
                except OSError as e:
                    journal.append("runner", runner=names[0], state="gate-runs-sweep-failed", detail=str(e)[:200])
            check_tool.sysdisk_watch(cfg.machines, names[0].partition(":")[0], row, RUNNERS.get(names[0]))
            for name in names:  # 2026-11-27: one row per listed gate dir, so a dir that runs nothing (m4 all day) is seen
                check_tool.python_watch(name, mine := {k: v for k, v in row.items() if k != "python_ok_of"} | ({"python_ok": row["python_ok_of"][name]} if "python_ok_of" in row else {}), RUNNERS.get(name))
                journal.append("runner", **{**mine, "runner": name, "host": name.partition(":")[0]})
                RUNNERS[name] = {**mine, "runner": name, "at": time.time()}
                if row.get("reachable"):  # 2026-12-03: 8 of 11 stayed `down` while every Mac answered; only a ladder's run ended it
                    check_tool._DEAD.pop(name, None)
                    check_tool._remote_back(name)
    if not cfg.slots_from_runners:  # the count stays [check].parallel; the rows still come, every RUNNER_ROW_S
        work.SLOTS[0] = 0
        if t_now - PROBED_AT[0] >= RUNNER_ROW_S and (PROBING[0] is None or not PROBING[0].is_alive()):
            PROBED_AT[0] = t_now
            PROBING[0] = threading.Thread(target=run, daemon=True, name="runner-probe")
            PROBING[0].start()
            if fake:
                PROBING[0].join()
        return 0
    if PROBING[0] is None or not PROBING[0].is_alive():
        PROBING[0] = threading.Thread(target=run, daemon=True, name="runner-probe")
        PROBING[0].start()
        if fake:
            PROBING[0].join()  # a test's fake probe: the rows are there at once
    n, why = check_tool.runner_slots(RUNNERS, cfg, now if now is not None else time.time(), max(tick_s, measured_s))
    if SLOT_WHY[0] != (n, why):
        SLOT_WHY[0] = (n, why)
        journal.append("slots", slots=n, runners=why, tick_s=max(tick_s, measured_s), detail=f"{n} ladder slot(s): " + "; ".join(f"{k}: {v}" for k, v in why.items()))
    work.SLOTS[0] = n
    return n


LANES_MAX: list = [0]  # [loop].lanes_max: the owner's ceiling on writers that follow the checks; 0 = off, workers_n as started
WRITERS: list = [0]  # local.flow.writers-follow-the-checks: this tick's writer count; 0 = workers_n as started
LANES_MIN: list = [1]  # [loop].lanes_min: the floor the writers never go under
SWAP_UNREAD: list = [False]  # the swap could not be read last tick (one row a spell)
CHECK_WAITING = ("done", "said-done", "checking")  # a step waiting for (or in) its check
LAND_WAITING = (*CHECK_WAITING, "train")  # a step waiting to land: its check, a train or its landing
INFRA_RESULTS = ("error", "rules-error", "cancelled", "swift-held", "timeout", "infra", "interrupted")  # a train that said nothing about the code
PACE_TRAINS = 10  # the trains the landing rate is read from; fewer and the pile rule does not move the writers
PACE_HOLD_S = 20 * 60  # at most one pile-rule change this often
PACE_LAST: list = [0.0]
LOAD_PER_CORE_MAX = 1.5


def landing_rate(rows: list[dict], size: int) -> float | None:
    """Steps landing per hour: 60 / the median minutes of the last PACE_TRAINS non-infra trains x the current train size x the green
    share of those trains; None with fewer than PACE_TRAINS of them or no green one."""
    trains = [r for r in rows if r.get("event") == "train" and r.get("result") and r["result"] not in INFRA_RESULTS and r.get("seconds")]
    trains = trains[-PACE_TRAINS:]
    if len(trains) < PACE_TRAINS:
        return None
    median = statistics.median(r["seconds"] / 60 for r in trains)
    green = sum(1 for r in trains if r["result"] in ("green", "conflict")) / len(trains)
    rate = 60 / median * max(1, size) * green if median > 0 else 0.0
    return rate if rate > 0 else None


def follow_capacity(root, workers_n: int, slots: int = 0, per_core: float | None = None, spent: float | None = None,
                    swap_mb: float | None = None, now: float | None = None, pressure: str | None = None) -> int:
    """local.flow.writers-follow-the-checks (#6589): with `[loop].lanes_max`, the writers go up one while the steps waiting for a check
    are fewer than the ladder slots (`slots`, or `[check].parallel`), the load per core is under LOAD_PER_CORE_MAX, the swap in use is
    under half SWAP_MB_MAX (or, #7762, the memory pressure is normal and the swap is not tight) and today's spend is under
    `[spend].day_usd`; down one when the waiting steps reach twice the slots, the load per core reaches twice LOAD_PER_CORE_MAX or
    the swap is tight (budget.swap_tight: over SWAP_MB_MAX with memory pressure warn or critical or unread, or over SWAP_MB_HARD;
    the total in use alone lowers nothing); within [`[loop].lanes_min`, lanes_max]. Only the
    start gate in tick_lane reads the count, so a lower one never stops a running writer. One `capacity` row per change, with its reason.
    The pile (steps waiting for a check, a train or their landing) against what the trains land per hour (landing_rate): over 2 h
    of it the writers go down one and none goes up, under 1 h they may go up; one such change per PACE_HOLD_S; with fewer than
    PACE_TRAINS trains in the journal this rule does not move them."""
    if not LANES_MAX[0]:
        WRITERS[0] = 0
        return 0
    floor = min(max(1, LANES_MIN[0]), LANES_MAX[0])
    cur = min(max(WRITERS[0] or workers_n, floor), LANES_MAX[0])
    if not slots:
        try:
            slots = check_tool.load(check_tool.pinned_root(root)).parallel
        except (OSError, ValueError, TypeError, tomllib.TOMLDecodeError):  # count_slots wrote its own row: the writers hold
            return WRITERS[0]
    steps = [s["state"] for x in load() for s in x["steps"]]
    waiting, pile = sum(1 for t in steps if t in CHECK_WAITING), sum(1 for t in steps if t in LAND_WAITING)
    per_core = os.getloadavg()[0] / (os.cpu_count() or 1) if per_core is None else per_core
    spent = watcher.spent_today(journal.cost_rows(), time.strftime("%Y-%m-%d")) if spent is None else spent
    if swap_mb is None:
        swap_mb = budget.swap_mb()
        if swap_mb is None and not SWAP_UNREAD[0]:  # one row a spell; the writers never go up while it lasts
            journal.append("capacity", state="swap-unread", detail="`sysctl -n vm.swapusage` gave no `used`: the writers do not go up")
        SWAP_UNREAD[0] = swap_mb is None
    pressure = budget.pressure() if pressure is None else pressure
    tight = "" if swap_mb is None else budget.swap_tight(swap_mb, pressure)
    cap = float(watcher.table(root).get("day_usd", 0) or 0)
    now = time.time() if now is None else now
    pace = landing_rate(journal.read_cached(markers=(b'"event": "train"',), cap=journal.KEY_CAP), TRAIN_SIZE[0] or TRAIN[0].max_steps)
    pile_h = pile / pace if pace else None
    held = bool(pace) and now - PACE_LAST[0] < PACE_HOLD_S  # the pile and room rules wait; the checks, load and swap downs never do
    new, reason = cur, ""
    if pile_h is not None and pile_h > 2 and not held:
        new, reason = cur - 1, f"pile: {pile} step(s) wait to land, {pile_h:.1f} h of what the trains land"
    elif waiting >= 2 * slots:
        new, reason = cur - 1, f"checks behind: {waiting} step(s) wait for {slots} check slot(s)"
    elif per_core >= 2 * LOAD_PER_CORE_MAX:
        new, reason = cur - 1, f"load: {per_core:.2f} per core"
    elif tight:
        new, reason = cur - 1, f"swap: {tight}"
    elif (waiting < slots and per_core < LOAD_PER_CORE_MAX and swap_mb is not None
          and (swap_mb < budget.SWAP_MB_MAX / 2 or pressure == "normal")
          and (not cap or spent < cap) and (pile_h is None or pile_h < 1) and not held):
        new, reason = cur + 1, f"room: {waiting} step(s) wait for {slots} check slot(s)"
    new = min(max(new, floor), LANES_MAX[0])
    if new != (WRITERS[0] or workers_n):
        reason = reason or f"bounds: [{floor}, {LANES_MAX[0]}]"
        if pace and reason.split(":")[0] in ("pile", "room"):
            PACE_LAST[0] = now
        journal.append("capacity", writers=new, was=WRITERS[0] or workers_n, reason=reason.split(":")[0], waiting=waiting, slots=slots,
                       pile=pile, landing_per_h=round(pace, 2) if pace else None,
                       per_core=round(per_core, 2), swap_mb=None if swap_mb is None else round(swap_mb), spent=round(spent, 2), cap=cap,
                       detail=f"writers {WRITERS[0] or workers_n} -> {new}: {reason}")
    WRITERS[0] = new
    return new

SPEC_LANES = 1  # owner 2026-11-28: 6 writing lanes and 1 spec lane; a phase's `lanes` counts the writing ones
ROADMAP_S = 1800  # the current phase is worked out from GitHub's open counts at most this often
PHASE: dict = {}  # local.loop.from-roadmap: {at, id, lanes, lane_ids, why}
LANES_CAP: list = [0]  # the phase's workers cap (0 = none: workers_n as started)


def from_roadmap(root, cfg: dict, now: float | None = None, open_counts=None) -> None:
    """local.loop.from-roadmap: with [loop].from_roadmap, the lanes ticked are the current phase's `lane_ids`, its milestones' own
    lanes (local.loop.feed-by-phase: the feed takes only its milestones), the rotating slot's lane, the hand-named [loop].only lanes
    and `owner-bugs`; the workers are capped at the phase's `lanes` plus the spec lane. A roadmap that cannot be
    read, or a GitHub that does not answer, keeps [loop].only as it is, with one row a spell."""
    from fichero_builder import roadmap
    now = time.time() if now is None else now
    if not cfg.get("from_roadmap"):
        LANES_CAP[0] = 0
        PHASE.clear()
        return
    if not PHASE or now - PHASE.get("at", 0) >= ROADMAP_S:
        try:
            counts = (open_counts or roadmap.open_counts)(root)
            if counts is None:
                raise roadmap.Missing("GitHub did not answer the milestones' open counts")
            was = PHASE.get("id")
            PHASE.clear()
            d = roadmap.load(root)
            p = roadmap.current(d, counts.get)
            PHASE.update(at=now, id=p["id"] if p else "", lanes=int(p.get("lanes") or 0) if p else 0,
                         lane_ids=tuple(p.get("lane_ids") or ()) if p else (), milestones=tuple(p.get("milestones") or ()) if p else (),
                         rotate=tuple(cfg.get("rotate") or d.get("rotate") or ()), why="")  # [loop].rotate in harness.toml
            if PHASE["id"] != was:  # one row a change of phase
                journal.append("loop", state="phase", phase=PHASE["id"], lanes=PHASE["lanes"], lane_ids=list(PHASE["lane_ids"]))
        except roadmap.Missing as e:
            if PHASE.get("why") != str(e):
                journal.append("loop", state="roadmap-unread", detail=str(e)[:300])
            PHASE.update(at=now, why=str(e))
    if not PHASE.get("id"):
        LANES_CAP[0] = 0
        return
    # the phase's milestones' own lanes too (feed names a milestone's lane by its slug), and the one rotating slot
    turn = rotation(PHASE.get("rotate", ()), load())
    ONLY[0] = tuple(dict.fromkeys((*PHASE["lane_ids"], *(slug(m) for m in PHASE.get("milestones", ())), *((turn,) if turn else ()),
                                   *cfg.get("only", ()), "owner-bugs")))
    LANES_CAP[0] = PHASE["lanes"] + SPEC_LANES if PHASE["lanes"] else 0


def _landed_n(lane: dict) -> int:
    return sum(1 for s in lane.get("steps", ()) if s["state"] == "landed")


def _has_work(lane: dict | None) -> bool:
    return bool(lane) and lane["cursor"] < len(lane["steps"]) and lane["steps"][lane["cursor"]]["state"] not in ("blocked", "parked") and not lane.get("hold")


def rotation(order: tuple, lanes: list[dict]) -> str:
    """Owner 2026-11-28: one slot of the phase rotates through the plan's `rotate:` lanes (KG, canvas-organize, read-any-hand), so
    none is forgotten. A lane keeps the slot until it lands a step, runs out of steps, or blocks; then the next one with work takes it.
    The turn is kept in `<state>/rotation.json`; '' when none has work."""
    if not order:
        return ""
    by = {x["id"]: x for x in lanes}
    f = journal.STATE / "rotation.json"
    try:
        cur = json.loads(f.read_text())
    except (OSError, ValueError):
        cur = {}
    lane = by.get(cur.get("lane", ""))
    if cur.get("lane") in order and _has_work(lane) and _landed_n(lane) == cur.get("landed", -1):
        return cur["lane"]
    start = (order.index(cur["lane"]) + 1) if cur.get("lane") in order else 0
    for k in range(len(order)):
        nxt = order[(start + k) % len(order)]
        if _has_work(by.get(nxt)):
            f.write_text(json.dumps({"lane": nxt, "landed": _landed_n(by[nxt])}))
            journal.append("loop", state="rotation", lane=nxt, detail=f"the rotating slot goes to {nxt}" + (f" after {cur['lane']}" if cur.get("lane") else ""))
            return nxt
    return ""


def reload_rules(root) -> None:
    """#6589: `[loop]` of harness.toml, read at every tick: a new lane in `only` needs no restart. An unreadable file keeps what was set."""
    f = Path(root) / "harness.toml"
    try:
        cfg = tomllib.loads(f.read_text()).get("loop", {})
    except (OSError, tomllib.TOMLDecodeError):
        return
    apply_loop_cfg(cfg)
    from_roadmap(root, cfg)
    try:
        TRAIN[0] = train.load(tomllib.loads(f.read_text()))
        train.REDS[0] = TRAIN[0]  # local.reds.one-list: the judges read [train].reds_list and its limits from here
    except (ValueError, tomllib.TOMLDecodeError) as e:  # the running loop keeps the last good [train] and says so
        journal.append("loop", state="train-cfg-refused", detail=str(e)[:300])
    try:
        TIP[0] = tip_watch.load(tomllib.loads(f.read_text()))
    except (ValueError, tomllib.TOMLDecodeError) as e:
        journal.append("loop", state="tip-cfg-refused", detail=str(e)[:300])
    try:
        load_cfg(root)
    except (ValueError, tomllib.TOMLDecodeError) as e:  # the running loop keeps the last good [queue] and says so
        journal.append("loop", state="queue-cfg-refused", detail=str(e)[:300])


def publish_rules(root, feed) -> None:
    """local.perf.caps-reread-each-tick (#6851): a lane's run reads its caps from `<feed>/rules.json` every tick, because its --root is
    a pinned copy and the owner's own override is unreadable to the jail user. Written from the live rules file, checked first (a bad
    table raises and leaves the last good copy), then renamed into place, readable by all."""
    doc = {"spend": watcher.table(root), "models": models.load(root)}
    watcher.parse(doc["spend"])
    tmp = Path(feed) / ".rules.json.tmp"  # the feed is the owner's 0755 folder: no worker can plant this name
    tmp.write_text(json.dumps(doc))
    tmp.chmod(0o644)
    tmp.replace(Path(feed) / "rules.json")


PUBLISH_ERR = [""]  # the last publish failure told, so a bad rules file gives one row, not one a tick


def publish_all(root, out=print) -> None:
    """Every lane with a live feed gets the current rules; a failure is told once and the lanes keep their last copy."""
    for lane in load():
        if not lane.get("feed") or not Path(lane["feed"]).is_dir():
            continue
        try:
            publish_rules(root, lane["feed"])
        except (OSError, ValueError) as e:
            if str(e) != PUBLISH_ERR[0]:
                journal.append("rules", state="warning", detail=f"rules.json not published, the lanes keep their last caps: {e}"[:300])
                out(f"rules.json not published: {e}")
            PUBLISH_ERR[0] = str(e)
            return
    PUBLISH_ERR[0] = ""


def apply_loop_cfg(cfg: dict) -> None:
    global ROUNDS
    ROUNDS = int(cfg.get("rounds", ROUNDS))
    MAX_ROUNDS[0] = int(cfg.get("max_rounds", MAX_ROUNDS[0]))
    ONLY[0], DISPATCH[0], lane_priority.PRIORITY[0] = (tuple(cfg.get(k, ())) for k in ("only", "dispatch", "priority"))
    BLOCKED_H[0], waiting.KEEP_H[0] = float(cfg.get("blocked_hours", BLOCKED_H[0])), float(cfg.get("keep_waiting_hours", 6.0))  # #8491
    CLOSE_IDLE[0] = bool(cfg.get("close_idle_sessions", False))
    SENT_H[0] = float(cfg.get("sent_hours", SENT_H[0]))
    SILENT_MIN[0] = float(cfg.get("silent_minutes", SILENT_MIN[0]))
    DISK_FLOOR_GB[0] = float(cfg.get("disk_floor_gb", DISK_FLOOR_GB[0]))
    DISK_THIN_GB[0] = float(cfg.get("disk_thin_gb", DISK_THIN_GB[0]))
    STALE_H[0] = {**stale.HOURS, **{str(k): float(v) for k, v in dict(cfg.get("stale_hours", {})).items()}}
    APPROVED_PINNED[0] = {str(k): str(v) for k, v in dict(cfg.get("approved_pinned", {})).items()}
    MAX_IN_FLIGHT[0] = int(cfg.get("max_in_flight", 0))
    DONE_STALE_H[0] = float(cfg.get("done_stale_hours", 6))
    LANES_MAX[0] = int(cfg.get("lanes_max", 0))
    LANES_MIN[0] = int(cfg.get("lanes_min", 1))
    STACK_DEPTH[0] = min(1, int(cfg.get("stack_depth", 0)))  # one step stacks on one
    FOLLOW_BEFORE_REFUSE[0] = bool(cfg.get("follow_before_refuse", False))
    DRAIN_GRACE_S[0] = float(cfg["drain_grace_s"]) if cfg.get("drain_grace_s") is not None else None
    CANARY[0] = str(cfg.get("canary", "off") or "off")
    CANARY_MIN[0] = float(cfg.get("canary_min", 30))
    GOOD_AFTER_MIN[0] = float(cfg.get("good_after_min", 60))
    THROUGHPUT_ROW[0] = bool(cfg.get("throughput_row", False))


# builder throughput Phase 0 (#7762): each [loop] key unset = today's behaviour
FOLLOW_BEFORE_REFUSE: list = [False]  # local.safe.follow-before-refuse
DRAIN_GRACE_S: list = [None]  # local.safe.drain-has-a-short-clock: None = DRAIN_MAX_S and today's wait for no chain running
CANARY: list = ["off"]  # local.safe.canary-reverts: "off", "alert" or "revert"
CANARY_MIN: list = [30.0]
GOOD_AFTER_MIN: list = [60.0]  # local.safe.known-good-sha
THROUGHPUT_ROW: list = [False]  # local.throughput.before-after-report: one `throughput` row at local midnight
FOLLOW_LOCK = threading.Lock()  # chains in threads may all meet the newer rules at once: one follow at a time
NEWER_KNOWS = "a NEWER builder knows them"  # check_tool.newer_code_knows's words


def rules_newer_follow(e: BaseException, root) -> bool:
    """local.safe.follow-before-refuse: with [loop].follow_before_refuse, rules that do not load on this code but that the landed
    builder code knows (check_tool.newer_code_knows said so) are followed first: True when this process followed (or already did) and
    re-execs at once, so the caller refuses nothing (no lane-error row, no blocked step, no alert, no slots row). False: refuse as today."""
    if not (FOLLOW_BEFORE_REFUSE[0] and root and rules_error(e) and NEWER_KNOWS in str(e)):
        return False
    with FOLLOW_LOCK:
        if FOLLOWED[0]:
            return True
        got = _follow_now(root, why="rules-newer")
    return got.startswith("followed")


WATCH: list = [None]  # this process's safety.Watch: a re-exec opens a new canary window


def safety_tick(root, took: float, now: float | None = None) -> list[str]:
    """One tick of the known-good recorder and the canary; what tripped now. A step waits when a lane's cursor step is `done` or `train`."""
    if WATCH[0] is None or WATCH[0].root != str(root):
        WATCH[0] = safety.Watch(root, now=now)
    waiting = any(x["cursor"] < len(x["steps"]) and x["steps"][x["cursor"]]["state"] in ("done", "train") for x in load())
    return WATCH[0].tick(took, waiting, now=now, mode=CANARY[0], canary_min=CANARY_MIN[0], good_after_min=GOOD_AFTER_MIN[0], alert=alert)


THROUGHPUT_THREAD: list = [None]


def throughput_row_when_due(today: str = "") -> str:
    """local.throughput.before-after-report: with [loop].throughput_row, one `throughput` row for yesterday after local midnight,
    computed on a thread of its own (it reads the day's journal); the state dir's `throughput.last` keeps it to one a day. '' or the day."""
    if not THROUGHPUT_ROW[0]:
        return ""
    today = today or time.strftime("%Y-%m-%d")
    f = journal.STATE / "throughput.last"
    try:
        last = f.read_text().strip()
    except OSError:
        last = ""
    day = (datetime.strptime(today, "%Y-%m-%d").date() - timedelta(days=1)).isoformat()
    if last >= day or (THROUGHPUT_THREAD[0] is not None and THROUGHPUT_THREAD[0].is_alive()):
        return ""
    f.write_text(day + "\n")
    from fichero_builder import throughput
    THROUGHPUT_THREAD[0] = threading.Thread(target=_safe, args=(throughput.daily_row, day), daemon=True, name="throughput-row")
    THROUGHPUT_THREAD[0].start()
    return day


def drain_grace_over(now: float | None = None) -> bool:
    """local.safe.drain-has-a-short-clock: [loop].drain_grace_s is set and the drain has lasted that long: running chains no longer
    hold the re-exec (their steps go again from queue.json); unset, False always (today: the re-exec waits for no chain running)."""
    g = DRAIN_GRACE_S[0]
    return g is not None and bool(DRAIN_SINCE[0]) and (time.time() if now is None else now) - DRAIN_SINCE[0] >= g


def restart_due(mark: tuple, root, chains, builds=(), followed: bool = False) -> bool:
    """#6589: re-exec between ticks only when the package's code changed (a landing under fichero-builder/); a live worker session no
    longer holds it off, because the restarted loop adopts it. A running chain or dev build still does (its thread would be lost).
    After a follow (`followed`) only a dev build holds it: the chains' steps go again from queue.json, and the old process meanwhile
    read the landed rules with older code (2026-11-25 21:2x-21:39, alerts 1938-1948: every check refused "unknown rules" while
    nine busy lanes kept the quiet tick from coming)."""
    chain_runs = reexec_wait.holds(chains, DRAIN_SINCE[0]) if followed else not drain_grace_over() and any(not f.done() for k, f in (chains or {}).items() if k != "pool")  # #8091
    return code_mark(root) != mark and not chain_runs and not any(daily_lock.holds(t) for t in builds) and (not train_running() or check_tool.runner_waiting())


def train_running() -> bool:
    """A merge train's thread (or its second) is alive in this process: a re-exec now would lose it (2026-11-27 11:51 and 12:14:55,
    trains 115103 and 120535 lost to a follow of a landed config-only commit)."""
    return bool(_live_train_ids() - set(RESUME))  # #8308: an abandoned thread never holds a re-exec


def follow_due() -> bool:
    """Time to compare the loop's checkout with the landed tip: every FOLLOW_S, and only with no train running (after its result).
    With [loop].follow_before_refuse (#7762, live 2026-12-14: trains ran back to back, so no follow ran from 18:25 and a touched
    `follow.now` was never read) a running train does not hold the follow: the follow only moves the checkout, and the re-exec still
    waits for the train (restart_due), while the drain starts no new one."""
    return time.time() - FOLLOWED_AT[0] >= FOLLOW_S and (FOLLOW_BEFORE_REFUSE[0] or not train_running())


def reexec() -> None:  # the tests replace this
    daily_lock.exec_self([sys.executable, "-m", "fichero_builder", *sys.argv[1:]], journal.STATE / DAILY)  # #8091: a waiting daily build is cut


def run(procs: Procs, *, workers_n: int, push: bool, lanes_n: int = 1, tick_s: float = 30.0, once: bool = False, forever: bool = False,
        heartbeat: bool = False, out=print, feed_milestones: bool = True) -> int:
    """Ticks until nothing can move without a person; `forever` (the verb) keeps ticking so a blocked or paused lane keeps its
    session and a resume from another shell is picked up. Each tick first takes build-order milestones up to `lanes_n`."""
    handles: dict = {}
    DRAIN[0] = False  # a fresh process (a re-exec included) runs the code on disk
    root = getattr(procs, "root", "") or ""
    mark = code_mark(root)
    rmark = rules_mark(root)
    if heartbeat:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(line_buffering=True)  # #6466: under launchd a block-buffered loop.log is hours behind
        journal.STATE.mkdir(parents=True, exist_ok=True)
        (journal.STATE / "loop.pid").write_text(f"{os.getpid()}\n")  # the watchdog's restart kills this pid; an exec keeps it
        requeue_lost_trains()
        if getattr(procs, "root", ""):  # the scratch sweep at the start, then daily in the tick (scratch.daily)
            from fichero_builder import scratch
            scratch.daily(procs.root, force=True)
        from fichero_builder import check_tool
        for w in check_tool.rules_warnings(getattr(procs, "root", "") or "."):
            journal.append("rules", state="warning", detail=w)
        if getattr(procs, "root", ""):  # a role model with no price would only die 'gone': refused here, one alert per key
            from fichero_builder import watcher
            with contextlib.suppress(OSError, ValueError, KeyError, tomllib.TOMLDecodeError):
                for model, msg in watcher.price_problems(procs.root):
                    journal.append("rules", state="refused", detail=msg)
                    price_alert(model)
        if getattr(procs, "root", ""):
            from fichero_builder import land_tool
            with contextlib.suppress(OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError):
                r = tomllib.loads((Path(procs.root) / "harness.toml").read_text())
                for w in check_tool.live_vs_pinned(procs.root, land_tool.resolve_branch(r["check"]["engine_repo"], r["land"]["branch"])):
                    journal.append("rules", state="live-differs", detail=w)
        if getattr(procs, "root", ""):  # a killed ladder's run-XXXXXX dir on a runner: swept at start (local.check.gate-run-sweep)
            with contextlib.suppress(OSError, ValueError, KeyError, tomllib.TOMLDecodeError):
                check_tool.sweep_orphan_runs(check_tool.load(check_tool.pinned_root(procs.root)))
    # the loop always chains in a thread: a one-lane check inside the tick would starve the heartbeat for its whole ladder
    chains: dict | None = {"pool": ThreadPoolExecutor(max_workers=lanes_n)} if lanes_n > 1 or heartbeat else None
    if heartbeat:  # this process is the current code: a step the old code blocked on newer rules goes again
        retry_rules_blocked(out)
        if getattr(procs, "root", ""):  # presubmit judges with the live loop's checkout, whoever runs `builder done`
            (journal.STATE / "live-root").write_text(str(Path(procs.root).resolve()) + "\n")
    if heartbeat and threading.current_thread() is threading.main_thread():  # #8562: the stop is the loop's, whatever [train] says
        def stop_loop(_sig, _frame):  # local.loop.stop-starts-nothing: nothing new starts; the work in flight ends, at most 600 s
            train.INTERRUPT.set()  # the running train ends `interrupted` at its next rung (its steps wait, the size memory is untouched)
            def trains():  # read afresh: a train may end while we wait
                return TRAIN_THREAD[0], SECOND.get("thread"), HOSTED.get("thread")
            loop_stop.wait(trains, chains)  # writes the `stopping` row, then waits at most 600 s for what is in flight
            raise SystemExit(0)
        signal.signal(signal.SIGTERM, stop_loop)
    tick_at = 0.0
    while True:
        PHASES.clear()
        _mark("rules-slots-publish")
        if root:
            _safe(reload_rules, root)  # #6589
            t = time.time()
            measured, tick_at = (t - tick_at if tick_at else 0.0), t  # #7760: the real gap between ticks, not the sleep
            _safe(follow_capacity, root, workers_n, count_slots(root, tick_s, measured_s=measured))
            _safe(check_stall)  # after the probe: it reads the runners' rows
            _safe(machines_tick, root)
            _safe(publish_all, root, out)  # #6851
        _mark("repane-intake-feed")
        if heartbeat:  # after a reboot the lanes' sessions come back in new panes (run.loop-launchd)
            for m in repane():
                out(m)
        for x in filter(_ours, load()):  # dev-workflows.run.loop-external-intake: an external lane past its thresholds is taken as if done ran
            cur = x["steps"][x["cursor"]]["state"] if x["cursor"] < len(x["steps"]) else "landed"
            if x.get("kind") == "external" and not x.get("hold") and cur in ("queued", "landed") and (sha := procs.intake(x)) and sha not in {x.get("set_aside"), *(st.get("head") for st in x["steps"] if st["state"] == "parked")}:  # #8564: never a set-aside head
                why = done(x["id"], sha)
                out(f"{x['id']}: intake at {sha[:9]}" + (f" refused: {why}" if why else ""))
        seen = journal.path().stat().st_size if journal.path().exists() else 0
        if seen != RETRY_SCANNED[0]:  # the journal is read only when it has grown since the last scan
            RETRY_SCANNED[0] = seen
            for aid in auto_retry_mechanical():  # the two mechanical alerts, once each (throughput review 2026-11-24, item 7)
                out(f"{aid}: retried by the loop")
            if root and not (ANSWERING[0] and ANSWERING[0].is_alive()):  # local.queue.auto-answer-questions: a session answers in the background, never inside a tick
                from fichero_builder import answer_session
                ANSWERING[0] = threading.Thread(target=_safe, args=(answer_session.sweep, root), daemon=True)
                ANSWERING[0].start()
        if root and heartbeat:  # local.queue.nothing-stays-parked: hourly, on its own thread, never inside a tick
            from fichero_builder import sweep_parked
            _safe(sweep_parked.when_due, root)
            from fichero_builder import builder_suite  # velocity-fix/builder-suite-guard: the hourly base canary and the live harness.toml watch
            _safe(builder_suite.tick, root)
        took = feed(procs, lanes_n, out) if feed_milestones else False  # the verb: only when [loop].feed_milestones (manager 2026-11-04)
        busy = tick(procs, handles, workers_n=workers_n, push=push, out=out, chains=chains) or took
        _mark("")
        if heartbeat:  # dev-workflows.run.loop: a watchdog reads the gap between these
            journal.append("loop", state="tick", lanes=[f"{x['id']} {x['cursor']}/{len(x['steps'])}" for x in load()], busy=busy,
                           sessions=len(handles),  # the worker sessions this loop holds (#6887)
                           took=round(sum(PHASES.values()), 1), phases={k: round(v, 1) for k, v in PHASES.items() if v >= 1})  # #7762
        if heartbeat and root:  # local.safe.known-good-sha, local.safe.canary-reverts (#7762)
            _safe(safety_tick, root, sum(PHASES.values()))
            _safe(throughput_row_when_due)
        if once or not (busy or forever):
            return 0
        if heartbeat and root and follow_due():  # a landing (or a hand push) of builder code: the loop follows it, never mid-train
            FOLLOWED_AT[0] = time.time()
            try:
                FOLLOWED[0] = follow_landed(root, out).startswith("followed") or FOLLOWED[0]  # always asked: a hand-moved start must not end follows
            except Exception:  # noqa: BLE001 - following is housekeeping, never the loop's death
                journal.append("loop", state="follow-error", detail=traceback.format_exc()[-1000:])
        if heartbeat and root and rules_mark(root) != rmark:  # #7762: a rules-only edit is read in place
            rmark = rules_mark(root)
            reread_rules(procs, root)
        # new code (soak 2026-11-02: a hand restart is a defect): between ticks, nothing in flight, the loop execs itself, same args.
        # ponytail: a live worker session holds the restart off (a restart would lose its handle); it runs at the next quiet tick
        DRAIN[0] = heartbeat and code_mark(root) != mark  # serial chains never left a gap: stop starting them until it re-execs
        if not DRAIN[0]:
            DRAIN_SINCE[0] = 0.0
        elif DRAIN_GRACE_S[0] is not None and not DRAIN_SINCE[0]:  # local.safe.drain-has-a-short-clock: the clock starts with the drain
            DRAIN_SINCE[0] = time.time()
        if heartbeat and restart_due(mark, root, chains, BUILDS, followed=FOLLOWED[0]):
            cut = sorted(k for k, f in (chains or {}).items() if k != "pool" and not f.done())  # their steps go again from queue.json
            journal.append("loop", state="restarted", detail="loop restarted for new code" + (f"; cut checks: {', '.join(cut)}" if cut else ""),
                           pid=os.getpid(), argv=sys.argv[1:], **({"cut": cut} if cut else {}),
                           **({"drain_s": round(time.time() - DRAIN_SINCE[0])} if DRAIN_SINCE[0] else {}))
            reexec()
            mark = code_mark(root)  # a test's reexec returns
        procs.sleep(tick_s)



FOLLOW_S = 120  # how often the loop compares its own checkout with the land branch's tip
FOLLOWED_AT = [0.0]
FOLLOWED = [False]  # this process followed the landed code: it re-execs at once, never waiting for a quiet tick


def follow_landed(root, out=print, why: str = "") -> str:
    """local.loop.follows-landed-code (2026-11-25 16:42, alerts 1902-1909: a landing added `[check].swift_tests`; the loop's older
    checkout refused every check for 80 minutes until a person updated it). When the land branch's tip changed the builder
    package or harness.toml since the loop's own checkout HEAD: with `[loop].follow_landed = true` the checkout goes to that tip,
    its own harness.toml edits carried as a patch, and the loop re-execs onto it at once, only a dev build holding it (one `loop` row `followed`);
    a checkout with other local changes, or follow_landed off while the tip's rules refuse this code, is ONE alert per tip.
    '' or what it did."""
    from fichero_builder import check_tool

    def git(*a):
        return subprocess.run(["git", "-c", "safe.directory=*", "-C", str(root), *a], capture_output=True, text=True)
    try:
        rules = tomllib.loads((Path(root) / "harness.toml").read_text())
        repo, branch = rules["check"]["engine_repo"], rules["land"]["branch"]
    except (OSError, ValueError, KeyError):
        return ""
    tip, head = land_tool.resolve_branch(repo, branch), git("rev-parse", "HEAD").stdout.strip()
    if safety.pinned():  # local.safe.known-good-sha: `builder rollback` pinned the follow; no newer tip is followed while it stands
        return _follow_pin(root, repo, head, git, out)
    if not tip or not head or (journal.STATE / "follow.tip").is_file() and (journal.STATE / "follow.tip").read_text().strip() == tip:
        return ""
    # manager 2026-11-27 (four follows in 24 min, each re-exec reset every check queue): at most one follow per [loop].follow_min_s from
    # the last one; `touch <state>/follow.now` forces the next. The tip is not marked, so a held follow happens once the time is up.
    now_file, at = journal.STATE / "follow.now", journal.STATE / "follow.at"
    if now_file.exists():
        now_file.unlink(missing_ok=True)
    elif at.exists() and time.time() - at.stat().st_mtime < float(rules.get("loop", {}).get("follow_min_s", FOLLOW_MIN_S)):
        return ""
    origin_tip = subprocess.run(["git", "-c", "safe.directory=*", "-C", repo, "rev-parse", "-q", "--verify", f"refs/remotes/origin/{branch}^{{commit}}"],
                                capture_output=True, text=True).stdout.strip()
    if head in (tip, origin_tip):  # the engine repo's own branch may lag origin's (2026-11-27, cb39c90)
        # 2026-11-27 16:51-18:00: a person moved the checkout to the landed tip by hand (a re-pin). Nothing set `followed`, so the
        # re-exec waited for a tick with no chain running; with steps always in their checks it never came, and the drain held every
        # new chain for over an hour on the old code. A checkout at the landed tip is followed code: it re-execs as a follow does
        # (restart_due still needs the code on disk to differ from the running code's mark).
        (journal.STATE / "follow.tip").write_text(tip + "\n")  # ponytail: keyed on the local tip; a later origin-only move rows again, once
        at.touch()
        journal.append("loop", state="followed", **({"why": why} if why else {}), detail=f"the loop's checkout is already at the landed {head[:9]} (moved by hand): it re-execs onto it, a running dev build first")
        return f"followed {head[:9]} (already there)"
    # the builder's code only: a landing of harness.toml or docs alone changes nothing this process runs (the checkout keeps its
    # own harness.toml), so it is never followed (2026-11-27: a config-only commit restarted the loop and cost a train)
    paths = [client.package_dir(root)]
    changed = subprocess.run(["git", "-c", "safe.directory=*", "-C", repo, "diff", "--name-only", head, tip, "--", *paths],
                             capture_output=True, text=True)
    behind = subprocess.run(["git", "-c", "safe.directory=*", "-C", repo, "merge-base", "--is-ancestor", head, tip], capture_output=True).returncode == 0
    if not behind or changed.returncode or not changed.stdout.strip():
        return ""  # nothing of the builder's moved (or the loop's HEAD is not in the engine repo: a person's own checkout)
    (journal.STATE / "follow.tip").write_text(tip + "\n")  # one action per tip, whatever it was

    def say(why: str) -> str:
        alert("-", "loop-code", f"the loop runs older code than the landed rules at {tip[:9]}: {why}", str(root), ["retry"])
        return why
    if not rules.get("loop", {}).get("follow_landed"):
        shown = subprocess.run(["git", "-C", repo, "show", f"{tip}:harness.toml"], capture_output=True, text=True)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "harness.toml").write_text(shown.stdout)
            try:
                check_tool.load(d)
            except ValueError as e:
                return say(f"{e}; set [loop].follow_landed = true, or update the loop's checkout to {tip[:9]} by hand ({root})")
        return ""
    dirty = [ln[3:] for ln in git("status", "--porcelain", "--untracked-files=no").stdout.splitlines() if ln[3:] != "harness.toml"]
    if dirty:
        return say(f"its checkout has local changes ({', '.join(dirty[:5])}): it was not updated; update {root} by hand")
    r, clash = rules_carry.move(git, root, repo, tip)  # the loop's own harness.toml edits ride on the tip's rules as a patch (#8091)
    if clash:  # they do not apply: the old file stays whole, one alert a tip (follow.tip is written above)
        alert("-", "loop-rules", clash, str(root), ["retry"])
    if r.returncode:
        return say(f"the update to {tip[:9]} failed: {(r.stderr or r.stdout).strip()[-200:]}")
    journal.append("loop", state="followed", **({"why": why} if why else {}), detail=f"the loop's checkout went from {head[:9]} to the landed {tip[:9]} ({len(changed.stdout.split())} builder file(s)); it re-execs now, a running dev build first")
    out(f"loop: followed the landed code to {tip[:9]}")
    at.touch()
    return f"followed {tip[:9]}"


def _follow_pin(root, repo, head: str, git, out) -> str:
    """The rollback pin's follow: the checkout goes to the pinned sha (its own harness.toml kept) and the loop re-execs; at the pin, nothing.
    One `loop-rolled-back` alert naming both shas, at the move."""
    p = safety.pin()
    sha = str(p.get("sha", ""))
    if not sha or not head or head.startswith(sha) or sha.startswith(head):
        return ""
    dirty = [ln[3:] for ln in git("status", "--porcelain", "--untracked-files=no").stdout.splitlines() if ln[3:] != "harness.toml"]
    if dirty:
        if p.get("told") != head:
            safety._write(safety.PIN_FILE, {**p, "told": head})
            alert("-", "loop-rolled-back", f"the rollback to {sha[:9]} did not move the loop's checkout: local changes ({', '.join(dirty[:5])}); update {root} by hand", str(root), [])
        return ""
    keep = (Path(root) / "harness.toml").read_text()
    r = git("fetch", "-q", repo, sha)
    r = r if r.returncode else git("checkout", "-q", "-f", "--detach", sha)
    (Path(root) / "harness.toml").write_text(keep)
    if r.returncode:
        if p.get("told") != head:
            safety._write(safety.PIN_FILE, {**p, "told": head})
            alert("-", "loop-rolled-back", f"the rollback to {sha[:9]} failed: {(r.stderr or r.stdout).strip()[-200:]}", str(root), [])
        return ""
    journal.append("loop", state="followed", why="rolled-back", detail=f"the loop's checkout went from {head[:9]} to the rollback pin {sha[:9]}; it re-execs now and follows no newer tip until `builder rollback --release`")
    alert("-", "loop-rolled-back", f"the loop is rolled back from {head[:9]} to {sha[:9]} ({p.get('why', 'by hand')}); `builder rollback --release` follows the tip again", str(journal.STATE / safety.PIN_FILE), [])
    out(f"loop: rolled back to {sha[:9]}")
    (journal.STATE / "follow.at").touch()
    return f"followed {sha[:9]} (rolled back)"


CAP_PARK = re.compile(r"park: today's spend ([\d.]+) USD reached the cap ([\d.]+)")


def day_cap_park_cleared(rows: list[dict], lane_id: str, day_usd: float, today: str = "") -> bool:
    """The lane's last park no longer holds: its `resume_at` (#8259: a day or week cap reset, an hour after a quota refusal) has come, or it was the day cap and it is another day or today's cost rows are under the cap now."""
    from fichero_builder import watcher
    today = today or time.strftime("%Y-%m-%d")
    last = next((r for r in reversed(rows) if r.get("event") == "watch" and r.get("task") == lane_id and str(r.get("what", "")).startswith("park")), None)
    if last is None or not (cap := CAP_PARK.match(str(last.get("what", "")))) and not last.get("resume_at"):
        return False  # a provider error, a generation cap, a handoff loop: no resume time, still a person's call
    return time.time() >= float(last.get("resume_at") or "inf") or bool(cap) and (not str(last.get("ts", "")).startswith(today) or watcher.spent_today(rows, today) < day_usd)


FOLLOW_MIN_S = 1800.0  # [loop].follow_min_s


RULES_NEWER = re.compile(r"unknown keys|unknown rules|rules file refused")  # "unknown rules": [check].auto (alerts 1938-1948)


def rules_error(e: BaseException) -> bool:
    """The loop's own fault, not a step's: the rules do not load with this code (check_tool.load's refusals all name the file)."""
    return isinstance(e, ValueError) and bool(RULES_NEWER.search(str(e)) or str(e).startswith("harness.toml"))


def retry_rules_blocked(out=print) -> list[str]:
    """At the loop's start (a re-exec onto new code included): a step that blocked because the rules file was newer than the code
    that read it (`unknown keys`, `rules file refused`) is retried once per head, with a row, so a harness landing that adds a key
    never leaves the lanes blocked (manager 2026-11-04: 35 min, 10:16-10:50)."""
    done_ = []
    with journal.Lock("queue"):
        lanes = load()
        for x in lanes:
            if x["cursor"] >= len(x["steps"]):
                continue
            st = x["steps"][x["cursor"]]
            if st.get("state") == "blocked" and RULES_NEWER.search(st.get("why", "")) and st.get("rules_retry") != st.get("head", ""):
                st.update(state="done" if x.get("kind") == "external" and st.get("head") else "queued", why="", rules_retry=st.get("head", ""))
                journal.append("queue", lane=x["id"], step=st["step"], state="rules-retry", detail="blocked by rules newer than the code that read them: retried once on the current code")
                done_.append(x["id"])
        if done_:
            save(lanes)
    for d in done_:
        out(f"{d}: retried (rules newer than the old code)")
    return done_

def worker_kind(mdl: dict, role: str) -> tuple[str, tuple]:
    """A lane's worker kind and its `builder run` arguments, from its [models] role (agent-profiles, the Qwen3-Coder-Next trial):
    `claude-code` (or no role) is an interactive Claude Code session; any other provider is a Pi session on that provider, priced by
    the owner-owned Pi agent dir `[models].pi_agent_dir` (its models.json; the worker's own could set its own prices). The caps,
    [spend.week_usd] among them, are `builder run`'s own. RuntimeError when a Pi role has no agent dir: the step does not start."""
    provider = models.for_role(mdl, role).provider if role else "claude-code"
    if provider == "claude-code":
        return "claude", ()
    if provider in cli_worker.KIND:  # #8216: the codex and antigravity CLIs, one headless session per step, once admitted
        return cli_worker.admitted_kind(provider, role), ()
    if not (agent_dir := str(mdl.get("pi_agent_dir") or "")):
        raise RuntimeError(f"[models].{role} runs on {provider!r} (a Pi session) and harness.toml [models].pi_agent_dir names no agent dir")
    return "pi", ("--provider", provider, "--agent-dir", agent_dir)


def table() -> list[list[str]]:
    return [[x["id"], s["step"], s["state"], ", ".join(f"#{n}" for n in s["issues"]), s["head"][:9] or "-", s["why"].strip().replace("\n", " ")[:200]]
            for x in load() for s in x["steps"]]


TRAIN_CONFLICT = "TRAIN MERGE CONFLICT\n"  # `builder landed --train`: the cleared head no longer merges onto the land branch


def landed_argv(root, lane_id: str, head: str, push: bool, step: str = "") -> list[str]:
    """`builder landed` for a lane: the verdict store `builder work`'s chain wrote under the lane's name."""
    return [sys.executable, "-m", "fichero_builder", "landed", head, "--root", str(root), "--state", str(journal.STATE),
            "--verdicts", str(journal.STATE / f"verdicts-{lane_id}.json"), "--keep-worktree", "--lane", lane_id] + (["--step", f"{lane_id}/{step}"] if step else []) + (["--push"] if push else [])


def check_head(root, lane_id: str, w=None) -> tuple[int, str]:
    """`builder check-lane`: the lane's HEAD fetched into the engine repo (as `work-<lane>-check`, never the chain's ref) and
    the pinned ladder run over it, in a ladder slot like any check; a check row, no review, nothing lands."""
    w = w or work
    rules = tomllib.loads((Path(root) / "harness.toml").read_text())
    repo, branch = rules["check"]["engine_repo"], rules["land"]["branch"]
    lane = next((x for x in load() if x["id"] == lane_id), None)
    if lane is None:
        return 1, f"REFUSED: no lane {lane_id!r}"
    a = types.SimpleNamespace(worktree=lane["worktree"], name=f"{lane_id}-check", external=lane.get("kind") == "external", root=str(root),
                              maintainer=bool(lane.get("maintainer")), ids=[], repo=repo)
    a.pinned = w.ensure_pinned(str(root), "", w.r_since(repo, branch))
    head = w.do_fetch(a, repo, branch)
    if not head:
        return 1, f"REFUSED: could not fetch {lane_id}'s HEAD into {repo}"
    files = w._git(repo, "diff", "--name-only", w.r_since(repo, branch), head).stdout.split()
    a.name = lane_id  # its activity rows sit on the lane's console row
    with w.ladder_slot(f"{lane_id} (Run check)", files, check_tool.load(a.pinned).parallel):
        r = w.do_check(a, repo, branch, head, str(journal.STATE / f"ladder-{lane_id}-check.json"))
    return (0, f"{lane_id} at {head[:9]}: GREEN") if r.get("ok") else (1, f"{lane_id} at {head[:9]}: RED at {r.get('failed') or '?'}")


def build_head(root, lane_id: str, w=None) -> tuple[int, str]:
    """`builder build-check` (design batch ii, manager 2026-11-04): the app's build rung over a lane's HEAD before its `done`, so a
    compile error reaches the lane's pane in minutes, not after a queue and a ladder. The HEAD is fetched into the engine repo as
    `check-lane` does, the pinned check files are laid over a scratch tree of it, and `check_tool.build` runs it exactly as the
    ladder's rung: jailed, in the stable build tree, under the build and heavy locks, a green key stored, so the ladder's own build
    rung reuses it for the same `fichero/` tree. Nothing lands; one `build-check` row."""
    w = w or work
    rules = tomllib.loads((Path(root) / "harness.toml").read_text())
    repo, branch = rules["check"]["engine_repo"], rules["land"]["branch"]
    lane = next((x for x in load() if x["id"] == lane_id), None)
    if lane is None:
        return 1, f"REFUSED: no lane {lane_id!r}"
    a = types.SimpleNamespace(worktree=lane["worktree"], name=f"{lane_id}-check", external=lane.get("kind") == "external", root=str(root),
                              maintainer=bool(lane.get("maintainer")), ids=[], repo=repo)
    a.pinned = w.ensure_pinned(str(root), "", w.r_since(repo, branch))
    head = w.do_fetch(a, repo, branch)
    if not head:
        return 1, f"REFUSED: could not fetch {lane_id}'s HEAD into {repo}"
    cfg = check_tool.load(a.pinned)
    if not cfg.build:
        return 0, f"{lane_id} at {head[:9]}: no [check].build configured, nothing to compile"
    j = jail.load(a.pinned)
    if j is not None:
        j.require()
    check_tool._jail_enter(j)
    check_tool._KEY[0] = f"build-check {head[:9]}"
    tree = None
    try:
        tree = check_tool._scratch_tree(repo, head, a.pinned, cfg)
        r = check_tool.build(tree, list(cfg.build_paths), cfg)  # the build paths themselves as the change: it always compiles
    finally:
        check_tool._jail_exit()
        if tree:
            check_tool.drop_tree(repo, tree)
    res = (r.get("results") or [{}])[0]
    journal.append("build-check", lane=lane_id, head=head, ok=bool(r["ok"]), seconds=res.get("seconds"), reused=bool(res.get("reused")),
                   log=res.get("log", ""))
    if r["ok"]:
        how = "reused a green build of the same tree" if res.get("reused") else f"built in {res.get('seconds', '?')} s"
        return 0, f"{lane_id} at {head[:9]}: BUILD GREEN ({how}); the ladder's build rung will reuse it"
    errors = (res.get("errors") or res.get("stderr_tail") or res.get("stdout_tail") or "").strip()
    return 1, f"{lane_id} at {head[:9]}: BUILD RED{' (timed out)' if res.get('timed_out') else ''}\n{errors[-4000:]}\nlog: {res.get('log', '-')}"



def touches_build(lane: dict, step: dict, root) -> bool:
    """The step's batch changes a `[check].build_paths` file (a Swift build would run). The batch is the step's head, or, on a worker
    lane whose step has no head until a chain is green, the lane worktree's HEAD (review 116). Unknown (no root, git fails): False."""
    if not root:
        return False
    try:
        rules = tomllib.loads((Path(root) / "harness.toml").read_text())
    except (OSError, ValueError):
        return False
    if rules.get("check", {}).get("build_remote"):  # t88: the build runs on another Mac, so the owner's hold here holds nothing back
        return False
    paths = tuple(rules.get("check", {}).get("build_paths", ()))
    branch = rules.get("land", {}).get("branch", "integration")
    tree = step.get("land_tree") or lane.get("worktree", "")
    r = subprocess.run(["git", "-c", "safe.directory=*", "-C", str(tree), "diff", "--no-ext-diff", "--name-only", f"origin/{branch}...{step.get('head') or 'HEAD'}"],
                       capture_output=True, text=True)
    return bool(paths) and r.returncode == 0 and any(f.startswith(paths) for f in r.stdout.split())


CARRYABLE = {"approve_red", "approve_weakened", "approve_guard_data"}  # approvals bound to the files they named; never maintainer or pinned-new


def carry_approvals(step: dict, repo: str, base_ref: str, auto) -> bool:
    """`approval-carry-same-file-diffs`: the step's approve, given on an older head, holds at its new head when each file the approve
    named has the same diff from its base at both heads (one patch-id): commits only added elsewhere, or a rebase whose range-diff of
    those files is empty. A named file whose diff changed, an approval kind not bound to files, or no named file: no carry.
    True when it carried (one `auto` row; the step's approved_head moves)."""
    old, new, named = step.get("approved_head", ""), step.get("head", ""), list(step.get("approved_tests") or [])
    if not old:  # approved while a worker lane's step had no head (#6589 2026-11-21): the head its alert judged stands in for it
        old = next((h for j in (step.get("approved_for") or {}) if (h := subprocess.run(["git", "-c", "safe.directory=*", "-C", repo, "rev-parse", "--verify", "-q", f"{j}^{{commit}}"],
                                                                                   capture_output=True, text=True).stdout.strip())), "")
    flags = {k for k in (*CARRYABLE, "approve_pinned_new", "maintainer") if step.get(k)}
    if not old or not new or old == new or not flags:
        return False  # nothing to carry

    def declined(why: str) -> bool:  # an older approve that does not carry says why (2026-11-04: a miss left no trace)
        journal.append("carry-declined", step=step.get("step", ""), head=new, approved_head=old, detail=why)
        return False
    if "approval-carry-same-file-diffs" not in auto:
        return declined("the rule is not in [check].auto")
    if not named:
        return declined("the approve named no file")
    if flags - CARRYABLE:
        return declined(f"an approval kind that never carries: {sorted(flags - CARRYABLE)}")

    def pid(head: str, f: str) -> str | None:
        g = ["git", "-c", "safe.directory=*", "-C", repo]
        base = subprocess.run(g + ["merge-base", base_ref, head], capture_output=True, text=True).stdout.strip()
        if not base:
            return None
        d = subprocess.run(g + ["diff", "--no-ext-diff", base, head, "--", f], capture_output=True)
        if d.returncode:
            return None
        if not d.stdout:
            return ""
        return subprocess.run(["git", "patch-id", "--stable"], input=d.stdout, capture_output=True).stdout.decode().split(" ")[0]
    for f in named:
        a, b = pid(old, f), pid(new, f)
        if a is None or a != b:
            return declined(f"{f}: " + ("its diff could not be read at one head" if a is None or b is None else "its diff changed"))
    step["approved_head"] = new
    journal.append("auto", rule="approval-carry-same-file-diffs", head=new, file=", ".join(named), detail=f"the approve given at {old[:9]} holds: the same diff of each named file")
    return True

def carry_in_lane(step: dict, lane: dict, branch: str, auto) -> bool:
    """The chain's carry, in the lane's own repo (its land tree, else its worktree) against its origin/<branch>: that repo holds both
    heads; the engine repo gets the new head only when the chain fetches it, after the carry (2026-11-04: carry-declined 'its diff could
    not be read at one head', twice)."""
    return carry_approvals(step, step.get("land_tree") or lane["worktree"], f"origin/{branch}", auto)


def blob_at(repo: str, head: str, path: str) -> str:
    r = subprocess.run(["git", "-c", "safe.directory=*", "-C", repo, "rev-parse", "--verify", "-q", f"{head}:{path}"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def guard_data_for(step: dict | None, repo: str) -> tuple:
    """The guard DATA files (.json under a check path) whose HEAD copy the pinned guards judge against: the approve's files at the head it
    was given on, or (2026-11-11, alert 541) at any later head where each file's blob is the one approved (`approved_guard_blobs`): one
    `auto` row. A file whose content changed: nothing, the manager's call again."""
    if not step:
        return ()
    if _approved(step, "approve_guard_data"):
        return tuple(f for f in step.get("approved_tests", ()) if f.endswith(".json"))
    blobs, head = step.get("approved_guard_blobs") or {}, step.get("head", "")
    if blobs and head and all(blob_at(repo, head, f) == b for f, b in blobs.items()):
        journal.append("auto", rule="guard-data-same-content", head=head, file=", ".join(sorted(blobs)),
                       detail=f"the guard data approved at {step.get('approved_head', '')[:9]} is unchanged at this head: HEAD's copies under the pinned guards")
        return tuple(sorted(blobs))
    return ()


BASE_REF = "origin/integration"  # ponytail: the land branch the presubmit diffs against too; a project with another branch passes its own


def test_fingerprint(repo: str, head: str, f: str, base_ref: str = BASE_REF) -> dict:
    # the chain passes the ladder's own base COMMIT (the engine repo's land branch tip), never the lane repo's possibly stale origin
    # ref; a commit the lane repo lacks gives {} (no match: the manager is asked again)
    """{base, head}: the file's blob at the merge base of `head` with `base_ref` and at `head` ('' = absent there); {} when git cannot say.
    Both, so a base that changed the file (new tests added upstream, the lane's copy kept) never matches an approve given before it."""
    r = subprocess.run(["git", "-c", "safe.directory=*", "-C", repo, "merge-base", base_ref, head], capture_output=True, text=True)
    base = r.stdout.strip()
    return {"base": blob_at(repo, base, f), "head": blob_at(repo, head, f)} if r.returncode == 0 and base else {}


def content_approvals(step: dict | None, repo: str, base_ref: str = BASE_REF) -> dict:
    """The red-on-base and weakened-tests approvals the ladder runs with (ladder.approve-is-fingerprinted): the approve given at this head,
    or, per file and per kind, at any later head where a test file the approve named has the same blob at its base and at head as when it
    was approved (`approved_test_blobs`; one `auto` row `approve-same-test-content`). A file not named, or changed on either side: the
    manager's call again, and its stale binding is dropped. {approve_red: False | True | (files), approve_weakened: likewise}; a tuple
    excuses only refusals naming those files."""
    out: dict = {"approve_red": False, "approve_weakened": False}
    if not step:
        return out
    if _approved(step, "approve_red"):
        out["approve_red"] = tuple(f for f in step.get("approved_tests") or () if f.endswith(".py")) or True
    if _approved(step, "approve_weakened"):
        out["approve_weakened"] = True
    bound = step.get("approved_test_blobs") or {}
    # a worker lane's step has no head until a chain is green (2026-11-25: app-bugs nightly-green-1 was approved at f8dd07262 and asked
    # again at the SAME head, the binding never read): the tree's HEAD is the head the ladder will judge
    head = step.get("head", "") or (subprocess.run(["git", "-c", "safe.directory=*", "-C", repo, "rev-parse", "HEAD"],
                                                   capture_output=True, text=True).stdout.strip() if bound else "")
    if not bound or not head:
        return out
    held: dict = {}
    for f, fp in list(bound.items()):
        if not isinstance(fp, dict):  # an older plain-blob entry: never matches, never raises
            continue
        now = test_fingerprint(repo, head, f, base_ref)
        if now and now == {"base": fp.get("base"), "head": fp.get("head")}:
            held.setdefault(fp.get("kind", "approve_red"), []).append(f)
        elif now:
            del bound[f]  # changed on the lane's side or the base's: never again by itself
    for k, files in held.items():
        if out.get(k) is not True:
            out[k] = tuple(sorted({*(out[k] or ()), *files}))
            journal.append("auto", rule="approve-same-test-content", head=head, file=", ".join(sorted(files)),
                           detail=f"{k}: each named test file has the blob at its base and at head that it had when approved")
    return out


def _approved(step: dict | None, key: str) -> bool:
    """An approve counts only for the head it was given on (defect 2026-11-02: alert -36's approve_red excused a later head)."""
    # a worker lane's step has no head until a chain is green: its approve is recorded with head "" and holds while it still has none
    return bool(step and step.get(key) and step.get("approved_head") == step.get("head", ""))


def tmux_as_worker(j, *args: str) -> str:
    """One tmux call on the managed workers' server (the jail user's); '' on any failure. The seam the tests replace."""
    try:
        r = subprocess.run([j.sudo, "-n", "-H", "-u", j.user, "tmux", *args], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return r.stdout if r.returncode == 0 else ""


def run_alive(j, feed: str) -> bool:
    """Is a `builder run` still watching this feed? (pgrep as the owner sees the jail user's processes.) The seam the tests replace."""
    if not feed:
        return False
    # `--` ends pgrep's options: the pattern starts with `--feed`, which pgrep read as an option and refused ("illegal option -- -",
    # exit 2), so this said no watcher for every lane; a restarted loop never adopted, and attached a second and third watcher to
    # kg-readable-representation's one window (2026-11-27 18:14, 18:20)
    r = subprocess.run(["pgrep", "-u", j.user, "-f", "--", f"--feed {feed}"], capture_output=True, text=True)
    return r.returncode == 0


PRICE_ALERTED: set = set()  # the price keys already alerted on: ONE manager alert per missing key, however many lanes meet it
NO_PRICE = re.compile(r"has no price for '([^']+)'")


def price_alert(model: str) -> None:
    from fichero_builder import watcher
    if (key := watcher.price_key(model)) in PRICE_ALERTED:
        return
    PRICE_ALERTED.add(key)
    alert("-", f"spend-prices-{slug(key)}", watcher.price_message(model), "harness.toml [spend].prices", ["retry"])


REFUSES = re.compile(r"^(?:builder run|harness_start) refuses:?\s*(.+)$", re.M)


def _refused_block(block, s, refused: str, tail: str):
    """Block the step on its refusal; a missing price is one alert per key (price_alert), so each step blocks quietly."""
    if m := NO_PRICE.search(refused):
        price_alert(m.group(1))
        return block(s, f"the session's start was refused: {refused}", evidence=tail, quiet=True)
    return block(s, f"the session's start was refused: {refused}", evidence=tail)


def _refusal(tail: str) -> str:
    """The last `builder run refuses: ...` (or harness_start's) line of a session's output, or ''."""
    hits = REFUSES.findall(tail or "")
    return hits[-1].strip()[:300] if hits else ""


START_MARK = "--- start "  # spawn's dated line in run-<lane>.log at each start


def session_output(j, lane: dict, n: int = 20) -> str:
    """The lane's pane (captured as the worker, while its window is there) and the last lines of `<workroot>/run-<lane>.log` (where a
    start that fails writes), saved as `session-<lane>-<seq>.log` in the state dir; the last `n` lines of both are returned."""
    parts = []
    for wid in worker_windows(j, lane["id"]):
        if pane := tmux_as_worker(j, "capture-pane", "-p", "-J", "-S", "-200", "-t", wid).rstrip():
            parts.append(f"--- pane {wid} ---\n{pane}")
    try:
        lines = (Path(j.workroot) / f"run-{lane['id']}.log").read_text(errors="replace").splitlines()
        # 2026-11-27: the log holds every run of the lane all day, undated; an 11:37 "cap 300.00" park read as a 17:26 one, and an
        # old `refuses` line could block a new start. Only this start's lines, from its dated mark, count
        starts = [i for i, ln in enumerate(lines) if ln.startswith(START_MARK)]
        lines = lines[starts[-1]:] if starts else lines
        noise = ("shell-init:", "job-working-directory:", "chdir:")  # the sudo'd shell starts in the owner's unreadable cwd
        parts.append("--- run log ---\n" + "\n".join([ln for ln in lines if not ln.startswith(noise)][-60:]))
    except OSError:
        pass
    text = "\n".join(parts)
    try:
        (journal.STATE / f"session-{lane['id']}-{lane.get('seq', 0)}.log").write_text(text + "\n")
    except OSError:
        pass
    return "\n".join(text.splitlines()[-n:])


def handoff_newer(j, lane: dict) -> str:
    """local.flow.idle-sessions-close: the text of the tree's HANDOFF.md when it was written after the session's last line in its run
    log (`run-<lane>.log` in the workroot), else "" (no handoff, or no log to compare: the session stays open).
    SECURITY: the loop runs as the owner and the tree is the jailed worker's: the file is opened without following a link and read only
    when it is a regular file owned by the jail user, so a link or hard link to an owner's file is never copied into a brief.
    ponytail: the run log's mtime stands for the session's last write; the session's own transcript would be exact."""
    try:
        uid = pwd.getpwnam(j.user).pw_uid if getattr(j, "enabled", True) else os.getuid()
        fd = os.open(Path(lane["worktree"]) / "HANDOFF.md", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except (OSError, KeyError):
        return ""
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid != uid or st.st_nlink != 1:
            return ""
        try:
            if st.st_mtime <= (Path(j.workroot) / f"run-{lane['id']}.log").stat().st_mtime:
                return ""
        except OSError:
            return ""
        return f.read().decode("utf-8", "replace")


def process_table() -> str:
    """`pid ppid` per process on this Mac. The seam the tests replace."""
    return subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True, timeout=15).stdout


def descendants(table: str, roots: list[int]) -> list[int]:
    """The roots and every process under them in a `pid ppid` table."""
    kids: dict[int, list[int]] = {}
    for ln in table.splitlines():
        a = ln.split()
        if len(a) == 2 and all(x.isdigit() for x in a):
            kids.setdefault(int(a[1]), []).append(int(a[0]))
    out, todo = [], list(roots)
    while todo:
        n = todo.pop()
        if n not in out:
            out.append(n)
            todo += kids.get(n, [])
    return out


TMUX_SESSION = "harness"  # the session the builder creates for the workers' windows (run.run, harness_start)


def window_target(name: str) -> str:
    """A lane's window by name. A bare `=name` is a SESSION name to tmux and answers "" with rc 0 (2026-12-09: every quiet lane read
    as silent and was restarted); the session-qualified form names the window."""
    return f"{TMUX_SESSION}:={name}"


def kill_pids(j, pids: list[int]) -> None:
    """KILL these processes as the jail user. The seam the tests replace."""
    if pids:
        subprocess.run([j.sudo, "-n", "-u", j.user, "/bin/kill", "-KILL", *map(str, pids)], capture_output=True, timeout=30)


def reap_window(j, wid: str) -> None:
    """local.run.one-pane-per-lane: close a worker window and KILL the process tree of its panes; the window's SIGHUP left the
    `claude` session (and its children) running with no pane (2026-12-08: 75 of them on the iMac)."""
    pids = [int(x) for x in tmux_as_worker(j, "list-panes", "-t", wid, "-F", "#{pane_pid}").split() if x.isdigit()]
    tree = descendants(process_table(), pids) if pids else []  # read before the kill: the children are re-parented after it
    tmux_as_worker(j, "kill-window", "-t", wid)
    kill_pids(j, tree)


def reap_orphan_panes(j, lanes: list, starting: set) -> None:
    """local.run.one-pane-per-lane: a managed lane has at most one worker window. Of the windows named for a lane the newest stays
    when a session is expected there (a feed, or a step in a session state, or a start under way); the older ones, and all of them
    when none is expected, are reaped. A window named for no managed lane (a person's, an external lane's) is never touched."""
    if j is None or not j.user:
        return
    by: dict[str, list[str]] = {}
    for ln in tmux_as_worker(j, "list-windows", "-a", "-F", "#{window_id}\t#{window_name}").splitlines():
        wid, _, name = ln.partition("\t")
        if wid.startswith("@") and wid[1:].isdigit():
            by.setdefault(name, []).append(wid)
    for lane in lanes:
        wids = sorted(by.get(lane["id"], []), key=lambda w: int(w[1:]))
        if lane.get("kind") == "external" or lane.get("host") or not wids:
            continue
        expected = lane.get("feed") or lane["id"] in starting or any(x.get("state") in ATTACHABLE for x in lane.get("steps", ()))
        for w in (wids[:-1] if expected else wids):
            reap_window(j, w)
            journal.append("queue", lane=lane["id"], step="-", state="window-closed", rule="one-pane-per-lane",
                           detail=f"window {w} named {lane['id']} had no session to serve ({'a newer window holds it' if expected else 'none is expected'}): closed with its processes")


def run_table(j) -> str:
    """`pid ppid command` per process of the jail user. The seam the tests replace."""
    return subprocess.run(["ps", "-U", j.user, "-o", "pid=,ppid=,command="], capture_output=True, text=True, timeout=15).stdout


RUN_FEED = re.compile(r"-m fichero_builder run\b.*?--feed (\S+)")
WRAPPERS = ("sh", "bash", "zsh", "sudo", "env")


def reap_orphan_runs(j, lanes: list, starting: set, all_lanes: list | None = None) -> None:
    """local.run.no-orphan-workers: each tick, a `builder run` (the jail user's) whose feed no lane holds is reaped with its tree; of those
    holding one lane's feed the ones under the lane's live `session_pid` stay (with none, the newest, a watcher a restarted loop adopted).
    In a lane's window a pane that is not the session's (the pane id in the kept run's `--attach`, else the newest) is killed with its processes.
    `lanes` are the ones this loop ticks, `all_lanes` every lane: a feed is orphaned only when no lane at all holds it, and the extra runs and panes
    of a lane are reaped only for a lane in `lanes` that is not starting. One `run-reaped` / `pane-reaped` row each; an external or remote lane's feed and windows are never touched."""
    if j is None or not j.user:
        return
    runs: dict[str, list[tuple[int, int]]] = {}
    attach: dict[int, str] = {}  # run pid -> the pane id it was started on (`--attach %N`)
    ours = {x["id"] for x in lanes}
    for ln in run_table(j).splitlines():
        a = ln.split(None, 2)
        if len(a) == 3 and a[0].isdigit() and a[1].isdigit() and os.path.basename(a[2].split()[0]) not in WRAPPERS and (m := RUN_FEED.search(a[2])):
            runs.setdefault(m.group(1), []).append((int(a[0]), int(a[1])))
            if pm := re.search(r"--attach (%\d+)", a[2]):
                attach[int(a[0])] = pm.group(1)
    by_feed = {x["feed"]: x for x in (all_lanes if all_lanes is not None else lanes) if x.get("feed")}
    ptable = process_table()
    kept: dict[str, int] = {}
    for feed, rs in runs.items():
        lane = by_feed.get(feed)
        if lane is None:
            reap = rs
        elif lane.get("kind") == "external" or lane.get("host") or lane["id"] not in ours or lane["id"] in starting:
            continue
        else:
            sp = lane.get("session_pid")
            under = set(descendants(ptable, [sp])) if sp and pid_alive(sp) else set()
            keep = [r for r in rs if r[0] in under] or [max(rs)]
            kept[lane["id"]] = keep[0][0]
            reap = [r for r in rs if r not in keep]
        for pid, _ppid in reap:
            kill_pids(j, descendants(ptable, [pid]))
            journal.append("queue", lane=lane["id"] if lane else "-", step="-", state="run-reaped", rule="no-orphan-workers",
                           detail=f"builder run {pid} of feed {feed} belongs to {'no lane' if lane is None else 'a lane whose live session it is not under'}: killed with its processes")
    panes: dict[str, list[tuple[str, int]]] = {}
    for ln in tmux_as_worker(j, "list-panes", "-a", "-F", "#{window_name}\t#{pane_id}\t#{pane_pid}").splitlines():
        name, _, rest = ln.partition("\t")
        pid_, _, pane_pid = rest.partition("\t")
        if pid_.startswith("%") and pane_pid.isdigit():
            panes.setdefault(name, []).append((pid_, int(pane_pid)))
    for lane in lanes:
        ps = sorted(panes.get(lane["id"], []), key=lambda p: int(p[0][1:]))
        if lane.get("kind") == "external" or lane.get("host") or lane["id"] in starting or len(ps) < 2:
            continue
        mine = attach.get(kept.get(lane["id"], -1))
        keep = [p for p in ps if p[0] == mine] or [ps[-1]]
        for pane, pane_pid in ps:
            if (pane, pane_pid) in keep:
                continue
            tree = descendants(ptable, [pane_pid])
            tmux_as_worker(j, "kill-pane", "-t", pane)
            kill_pids(j, tree)
            journal.append("queue", lane=lane["id"], step="-", state="pane-reaped", rule="no-orphan-workers",
                           detail=f"pane {pane} of window {lane['id']} is not the session's pane ({keep[0][0]} is): killed with its processes")


def worker_windows(j, name: str, with_command: bool = False) -> list:
    """#6496: the ids of the windows named `name` on the workers' server (a name is ambiguous to tmux once there are two);
    `with_command`: (id, the pane's current command) pairs, so an idle shell can be told from a live session (alert 540)."""
    rows = [ln.split("\t") for ln in tmux_as_worker(j, "list-windows", "-a", "-F", "#{window_id}\t#{window_name}\t#{pane_current_command}").splitlines()]
    hits = [(r[0], (r[2] if len(r) > 2 else "")) for r in rows if len(r) > 1 and r[1] == name]
    return hits if with_command else [i for i, _ in hits]


def live_windows(j, lane: dict) -> list:
    """#6850: the ids of the windows named for the lane that run more than an idle shell; [] with no jail user."""
    if lane.get("host"):  # local.run.workers-on-a-runner: the session is on a runner
        return [wid for wid, cmd in remote_lane.windows(check_tool._ssh, remote_lane.lane_cfg(lane), lane["host"], lane["id"]) if cmd and cmd.lstrip("-") not in SHELLS]
    if j is None or not j.user:
        return []
    return [wid for wid, cmd in worker_windows(j, lane["id"], with_command=True) if cmd and cmd.lstrip("-") not in SHELLS]


def thin_snapshots(nbytes: int) -> str:
    """`tmutil thinlocalsnapshots / <bytes> 4` (no sudo); "" when it exited 0, else why not (no tmutil, a failure, a timeout)."""
    try:
        r = subprocess.run(["tmutil", "thinlocalsnapshots", "/", str(nbytes), "4"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        return str(e)
    return "" if r.returncode == 0 else (r.stderr or r.stdout).strip()[-150:] or f"exit {r.returncode}"


def session_live(j, lane: dict):
    """True: the lane's window runs more than a shell; False: a successful listing shows only a shell or no such window;
    None: the list could not be read (no jail user, or tmux failed or printed nothing), so nothing is known."""
    if lane.get("host"):
        return remote_lane.session_live(check_tool._ssh, remote_lane.lane_cfg(lane), lane["host"], lane["id"])
    if j is None or not j.user:
        return None
    out = remote_lane.cached_listing(j.user, lambda: tmux_as_worker(j, "list-windows", "-a", "-F", "#{window_id}\t#{window_name}\t#{pane_current_command}"))  # one per tick
    if not out.strip():  # ponytail: a server with no window at all reads as unknown too; the sent_hours alert still covers it
        return None
    return remote_lane.running(out, lane["id"])


def silent_run(j, lane: dict, silent_s: float) -> str:
    """local.run.silent-run-restarts: '' unless the lane's `builder run` lives and has said nothing for `silent_s`: its log
    (`run-<lane>.log` in the workroot) not written to, and no window of the lane with output (tmux `window_activity`) in that
    time. Both quiet: a worker busy in its pane is never ended, however little the run logs. Seams: `run_alive`, `tmux_as_worker`."""
    if j is None or not j.user or lane.get("host") or not run_alive(j, lane.get("feed", "")):
        return ""
    now = _now()
    try:
        log_idle = now - (Path(j.workroot) / f"run-{lane['id']}.log").stat().st_mtime
    except OSError:
        log_idle = silent_s  # no log at all: nothing was ever written
    acts = [int(x) for x in tmux_as_worker(j, "display-message", "-p", "-t", window_target(lane["id"]), "#{window_activity}").split() if x.isdigit()]
    pane_idle = now - max(acts) if acts else float("inf")
    if log_idle < silent_s or pane_idle < silent_s:
        return ""
    return f"the run log has not grown for {log_idle / 60:.0f} min and the pane has had no output for {'ever' if not acts else f'{pane_idle / 60:.0f} min'}"


def kill_run(j, lane: dict) -> None:
    """KILL every process of the jail user whose command line holds the lane's feed (the run and the shell that started it)."""
    if j is not None and j.user and lane.get("feed"):
        subprocess.run([j.sudo, "-n", "-u", j.user, "/usr/bin/pkill", "-KILL", "-f", "--", f"--feed {lane['feed']}"], capture_output=True, timeout=30)
    if j is not None and j.user and not lane.get("host"):  # local.run.one-pane-per-lane: a restart starts in a fresh window, so the old ones go now
        for w in worker_windows(j, lane["id"]):
            reap_window(j, w)


def pid_alive(pid) -> bool:
    """Is a process with this id running (any user's: a permission error means it exists)? The seam the tests replace."""
    if not pid:
        return False
    try:
        os.kill(int(pid), 0)
    except PermissionError:
        return True
    except (ProcessLookupError, ValueError, OverflowError):
        return False
    return True


ATTACHABLE = ("sent", "said-done", "done", "checking", "reviewing", "fixing", "red")  # a step whose session may outlive its watcher


def attach_live(lane: dict, s: dict, procs, why: str):
    """local.run.sessions-survive-watchers (2026-11-25: five "this loop cannot watch it" alerts; seg-tools and builder-fixes sat at the
    prompt after `DONE <sha>` with no watcher, and the loop never read it): a live window named for the lane gets a new `builder run
    --attach` on the same feed, which reads a DONE already on screen. A handle, or None when there is no live window or no attach."""
    wins = procs.live_windows(lane)
    if not wins:
        return None
    if procs.watched(lane):  # a `builder run` already watches its feed: a second one would type each message twice (kg, 18:14 and 18:20)
        journal.append("queue", lane=lane["id"], step=s["step"], state="attach-refused", detail=f"{why}: a watcher already runs on its feed; no second one")
        return None
    hh = procs.attach(lane, s, wins[0])
    if hh is not None:
        journal.append("queue", lane=lane["id"], step=s["step"], state="attached", detail=f"{why}: a new watcher on window {wins[0]}")
    return hh


def said_done(lane_id: str, step: str, sha: str, head_of: Callable[[dict], str]) -> str:
    """`builder queue said-done --lane --step --sha` (manager 2026-11-25): a managed lane's worker said `DONE <sha>` and no watcher
    recorded it. The cursor step, sent, whose tree's HEAD is that sha, goes to `done` as the watcher's row would put it. '' or why not."""
    if not re.fullmatch(r"[0-9a-f]{7,40}", sha or ""):
        why = f"{sha!r} is not a commit sha"
    else:
        with journal.Lock("queue"):
            lanes = load()
            lane = next((x for x in lanes if x["id"] == lane_id), None)
            s = lane["steps"][lane["cursor"]] if lane and lane["cursor"] < len(lane["steps"]) else None
            if lane is None:
                why = f"no lane {lane_id!r}"
            elif s is None or s["step"] != step:
                why = f"{step!r} is not {lane_id}'s cursor step"
            elif s["state"] != "sent" and not (s["state"] == "blocked" and not any(
                    (s.get(k) or "").startswith(sha) or sha.startswith(s.get(k) or "-") for k in ("head", "checked_head", "red_head"))):
                # a blocked step takes a DONE that names a NEW sha (the worker fixed what blocked it); the same sha is still refused
                why = f"{lane_id} {step} is {s['state']}, not sent" + (" (at the sha it was blocked at)" if s["state"] == "blocked" else "")
            elif not (head := head_of(lane)) or not head.startswith(sha):
                why = f"{lane_id}'s tree is at {head[:9] or 'an unreadable head'}, not {sha[:9]}"
            else:
                why = ""
                s.update(state="done", why=f"DONE {sha[:9]} recorded by hand", entered_at=_now())
                save(lanes)
    journal.append("queue", lane=lane_id, step=step, state="done" if not why else "said-done-refused", detail=why or f"DONE {sha[:9]} recorded by hand")
    if not why:
        close_alerts(lane_id, step, f"DONE {sha[:9]} said: the step goes to its check")  # a blocked step's alert is answered by the new head
    return why


def adopt_session(j, lane: dict):
    """#6589: a handle on the lane's live session, or None. Its `builder run` must still watch the lane's feed (an unwatched session
    reports no DONE and reads no message: that is the #6850 alert, never an adoption), and the session is alive when a window named
    for the lane runs more than an idle shell, or the process id recorded at start is running. Seams: `run_alive`, `tmux_as_worker`, `pid_alive`."""
    if j is None or not j.user or not lane.get("feed") or not run_alive(j, lane["feed"]):
        return None
    pid = lane.get("session_pid")
    if not live_windows(j, lane) and not pid_alive(pid):
        return None
    return Adopted(lambda: run_alive(j, lane["feed"]) and (bool(live_windows(j, lane)) or pid_alive(pid)))


class Adopted:
    """#6589: a handle on a session this loop did not start (a restart kept it): `poll()` is None while it is up, like a Popen's."""

    def __init__(self, up: Callable[[], bool]):
        self.up = up

    def poll(self):
        return None if self.up() else 0


def real_procs(root) -> Procs:
    root = Path(root)
    rules = tomllib.loads((root / "harness.toml").read_text())
    repo, branch = rules["check"]["engine_repo"], rules["land"]["branch"]
    ncfg = nightly.load(rules)
    mdl = models.load(root)
    train_cfg = train.load(rules)  # a bad [train] refuses the start
    tip_cfg = tip_watch.load(rules)
    models.for_role(mdl, "builder")  # a missing builder role still refuses the start; its model is read live at each start (model_for)
    reviewer = models.for_role(mdl, "reviewer").model
    reviewer_fast = models.for_role(mdl, "reviewer_fast").model if "reviewer_fast" in mdl else reviewer
    opus_paths = tuple(mdl.get("reviewer_paths") or work.OPUS_PATHS)
    opus_lanes = set(mdl.get("opus_lanes") or ())  # owner 2026-11-06: a lane whose rounds cost more than its review minutes gets the full reviewer
    pkg = Path(__file__).resolve().parents[1]

    def ns(lane: dict, step: dict | None = None) -> types.SimpleNamespace:
        brief = brief_of(step) if step else ""  # a fix brief after a gone session (run.loop-fix-rounds)
        tree = (step or {}).get("land_tree") or lane["worktree"]  # an external lane's batch is taken from its land-<lane> snapshot
        return types.SimpleNamespace(worktree=tree, name=lane["id"], pinned=str(root), root=str(root), kind="claude", session=TMUX_SESSION,
                                     tick=30.0, issues=step["issues"] if step else [], brief=brief, ids=[], repo=repo,
                                     maintainer=_approved(step, "maintainer") or bool(lane.get("maintainer")), **content_approvals(step, tree, land_tool.resolve_branch(repo, branch) or f"origin/{branch}"),
                                     external=lane.get("kind") == "external",
                                     approve_pinned_new=_approved(step, "approve_pinned_new"),
                                     guard_data=guard_data_for(step, tree), train_guards=tuple((step or {}).get("train_finding_guards") or ()), retry=bool(step and step.get("retry_rungs")),
                                     reviewer_fast=reviewer if lane["id"] in opus_lanes else reviewer_fast, opus_paths=opus_paths,
                                     last_step=work.milestone_end(lane, step),
                                     train=TRAIN[0].enabled,  # a merge train runs the build and ui rungs once for many steps
                                     owe_whole=TRAIN[0].enabled and TRAIN[0].whole_tests,  # and, with [train].whole_tests, the whole-tests dirs
                                     owe_scans=TRAIN[0].enabled and (TRAIN[0].security_perf or TRAIN[0].scans_at_tip),  # and, with [train].security_perf, the scanners and perf
                                     stack_base=(step or {}).get("stack_base", "") if (step or {}).get("stacked_on") else "",
                                     hold_review=bool(PER_STAGE[0] and lane.get("kind") != "external" and not (step or {}).get("stacked_on") and not (step or {}).get("part2") and not TRAIN[0].enabled))

    def role_of(lane, step=None) -> str:
        """The [models] role a start runs on: the step's own `model_role` (a burn triage), else the lane's, else '' = [models].builder."""
        return (step or {}).get("model_role") or lane.get("role", "") or (step or {}).get("routed_role", "") or models.step_role(step or {})

    def model_for(lane, step=None) -> tuple[str, dict]:
        """The lane's model from the live harness.toml [models], read at each start (2026-11-28 08:20: builder went to sonnet in the
        live file, and the 08:23 starts still ran claude-fable-5-2[1m], read when the loop started); the start's [models] too."""
        role = role_of(lane, step) or "builder"
        try:
            m = models.load(root)
            return models.for_role(m, role).model, m
        except (OSError, ValueError, KeyError, models.Question):  # a bad edit: the models the loop started with
            return models.for_role(mdl, role).model, mdl

    def start(lane, step):
        cli_worker.route(root, lane, step, role_of(lane, step), [x["id"] for x in load()])  # #8216: the [cli_workers] switch
        model, live = model_for(lane, step)
        step["ran_on"] = model = models.up_model(models.step_model(step, model), step.get("model_up", ""))  # #8216: a sized step's model, one up after a red; local.queue.nothing-stays-parked: fix rounds spent, one round on the next model up
        kind = worker_kind(live, role_of(lane, step))  # a role on a Pi provider (openrouter) runs Pi under the same caps; refused before any tree is made
        a = ns(lane, step)
        a.pinned = work.ensure_pinned(str(root), step["brief"], land_tool.resolve_branch(repo, branch))  # #6466: the worker imports fichero_builder from here
        step["pinned"] = lane["session_pin"] = a.pinned  # local.pin.prune-keeps-live-pins: a landing's prune keeps the copy this session runs from
        a.root = a.pinned  # #6466: the worker reads harness.toml from --root; the owner's checkout is unreadable to it, the pinned copy is not
        j = work._jail(a)
        for wid, cmd in worker_windows(j, lane["id"], with_command=True):  # #6496: a second session of one name is unreachable by name
            if cmd.lstrip("-") in SHELLS or not cmd:  # alert 540: an idle window (a shell, no session) is closed here, never a person's `queue stop`
                reap_window(j, wid)
                journal.append("queue", lane=lane["id"], step=step["step"], state="window-closed", detail=f"an idle tmux window named {lane['id']} ({wid}, {cmd or 'no command'}) was closed before the start")
            elif lane.get("session_step") and any(x["step"] == lane["session_step"] and x["state"] == "landed" for x in lane.get("steps", ())):
                # 2026-11-26 20:24: a landed step's session (its watcher gone, or landed by train or by hand) is done: closed for this one
                reap_window(j, wid)
                journal.append("queue", lane=lane["id"], step=step["step"], state="window-closed",
                               detail=f"the landed step {lane['session_step']}'s session ({wid}, {cmd}) was closed: this step starts in a fresh one")
            elif lane.get("session_step") == step["step"]:
                # 2026-11-25 21:03-21:06 (alerts 1933-1935): a red step's fix round "in a new session" met the step's OWN last session,
                # still open after its DONE. It is this step's session, which the loop sent: closed for the fresh one, never an alert
                reap_window(j, wid)
                journal.append("queue", lane=lane["id"], step=step["step"], state="window-closed",
                               detail=f"this step's own last session ({wid}, {cmd}) was closed: its fix round starts in a fresh one")
            else:  # rule leftover-session: a window whose session's step has not landed is stale; closed, and the start goes on in a fresh one
                reap_window(j, wid)
                journal.append("queue", lane=lane["id"], step=step["step"], state="window-closed", rule="leftover-session",
                               detail=f"a leftover session ({wid}, {cmd}) held the tmux window named {lane['id']}: closed by the rule, the start goes on")
        if lane.get("fresh") and not Path(a.worktree).exists() and step.get("head"):  # a retried batch: its head (in the engine repo) travels as a bundle
            bundle, ref = work.shared_state(a) / f"base-{lane['id']}.bundle", f"base-lane-{lane['id']}"  # the ref ensure_worktree fetches
            r = work._git(repo, "update-ref", f"refs/heads/{ref}", step["head"])
            r = r if r.returncode else work._git(repo, "bundle", "create", str(bundle), f"{land_tool.resolve_branch(repo, branch)}..{ref}")
            if r.returncode:
                raise RuntimeError(f"no bundle of {step['head'][:9]} for the managed tree: {r.stderr.strip()[-200:]}")
            bundle.chmod(0o644)
            a.base_bundle = str(bundle)
        if why := work.ensure_worktree(a, f"lane-{lane['id']}"):
            raise RuntimeError(why)
        text_of_brief, conflict = Path(a.brief).read_text(), ""
        if not step.get("stacked_on") and (why := work.do_rebase(a, branch)):  # every start: 2026-12-02 idle lanes got steps 1160 commits behind origin's tip
            if work.REBASE_CONFLICT not in why:
                raise RuntimeError(why)
            head_line, text = why.split(work.REBASE_CONFLICT, 1)  # run.rebase-conflict-fix-round: the new session gets the brief plus the round
            if f"Step {step['step']}: the rebase did not pass." not in text_of_brief:  # the loop's own conflict round (resume_brief) already holds it
                conflict = "\n\n" + fix_text(step["step"], "rebase", text)
                journal.append("queue", lane=lane["id"], step=step["step"], state="conflict-told", detail=head_line[:300])
        # the owner's folder: a worker cannot write its own next brief. The workroot is world-writable, so the name is one no worker can
        # plant a link at: made exclusively, then opened to reading (the sticky bit keeps a worker from replacing it)
        feed = Path(tempfile.mkdtemp(prefix=f"inbox-{lane['id']}-{lane['seq']}-", dir=j.workroot))
        feed.chmod(0o755)
        lane["feed"] = str(feed)
        (feed / "brief.txt").write_text(text_of_brief.rstrip("\n") + conflict if conflict else text_of_brief)  # #6466: the brief lives under the owner's state dir, which the worker cannot read
        (feed / "brief.txt").chmod(0o644)
        a.brief = str(feed / "brief.txt")
        publish_rules(root, feed)  # #6851: the run's caps, from the live rules, re-read by it every tick
        codemap.provide_all(root)
        role = role_of(lane, step)  # the step's or the lane's [models] role: its model and window; no role = [models].builder
        a.kind, pi = kind
        host = remote_lane.pick(check_tool._ssh, remote_lane.CFG, lane, load(), step["step"]) if kind[0] == "claude" else ""
        lane["host"] = host  # '' = the Pro; a host: the session runs there (remote_lane), the watcher here
        if host:
            lane["remote_user"] = remote_lane.CFG.user  # the ssh account, kept on the lane for every reader of it
        else:
            lane.pop("host"), lane.pop("remote_user", None)
        cmd = work.run_cmd(a, model, "--feed", feed, "--seq", lane["seq"], "--rules", feed / "rules.json",
                           *(("--role", role) if role else ()), *(("--host", host) if host else ()), *pi, *(("--resume", step["claude_session"]) if step.get("claude_session") and kind[0] == "claude" and not host else ()))  # #8491
        return spawn(j, lane, cmd)

    def spawn(j, lane, cmd):
        log = open(Path(j.workroot) / f"run-{lane['id']}.log", "ab")  # #6466: a start that fails is read here, not lost to /dev/null (the workroot is where the owner may write)
        log.write(f"{START_MARK}{time.strftime('%Y-%m-%d %H:%M:%S')} {lane['id']} message {lane.get('seq', 0)} ---\n".encode())  # session_output reads from here
        log.flush()
        # #6589: its own session, so launchd's kill of the loop job (kickstart -k) never reaches the worker's tmux server
        # #6869: the worker starts in a directory it made (the workroot is world-writable), and its TMPDIR and pytest's basetemp are inside it
        own = shlex.quote(str(Path(j.workroot) / f"work-{lane['id']}"))
        env = f"export TMPDIR={own}/tmp PYTEST_ADDOPTS=--basetemp={own}/tmp/pytest PYTHONPYCACHEPREFIX={own}/pycache PYTHONDONTWRITEBYTECODE=1"  # 12-18, #8212: no pyc in a pin
        return subprocess.Popen([j.sudo, "-n", "-H", "-u", j.user, "sh", "-c", f"mkdir -p {own}/tmp && [ -d {own} ] && [ ! -L {own} ] && [ -O {own} ] && cd {own} && {env} && {cmd}"],
                                stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True,
                                cwd=j.workroot)  # the sudo'd shell inherits this directory: the owner's own may be unreadable to the worker (getcwd failed 2026-12-06)

    def attach(lane, step, window):
        """local.run.sessions-survive-watchers: a `builder run --attach <pane>` on the lane's existing feed; None when it cannot."""
        j = jail.load(root)
        feed = Path(lane.get("feed") or "")
        if j is None or not j.user or not lane.get("feed") or not (feed / "brief.txt").is_file():
            return None
        pane = tmux_as_worker(j, "display-message", "-p", "-t", window, "#{pane_id}").strip()
        if not pane.startswith("%"):
            return None
        a = ns(lane, step)
        a.pinned = step["pinned"] if Path(step.get("pinned") or "/-").is_dir() else work.ensure_pinned(str(root), step["brief"], land_tool.resolve_branch(repo, branch))
        a.root, a.brief = a.pinned, str(feed / "brief.txt")
        lane["session_pin"] = a.pinned
        role = role_of(lane, step)
        cmd = work.run_cmd(a, model_for(lane, step)[0], "--feed", feed, "--seq", lane["seq"], "--rules", feed / "rules.json",
                           "--attach", pane, "--base", lane.get("session_head") or "", *(("--role", role) if role else ()),
                           *(() if step["state"] == "sent" else ("--idle",)))
        return spawn(j, lane, cmd)

    def builder_moved(lane):
        """Why the lane's session runs builder code the land branch has moved past ('' = the same): its pin's fichero-builder/
        against the land branch's tip. Only the builder's own code counts, so an engine landing keeps the session."""
        pin = Path(lane.get("session_pin") or "").name.removeprefix("pinned-")
        if not pin:
            return ""
        if not Path(lane["session_pin"]).is_dir():  # #8488: its hooks point at a copy that is gone (Bash is blocked): a fresh session on the current pin
            return f"the session's pinned copy {lane['session_pin']} is gone"
        tip = land_tool.resolve_branch(repo, branch)
        r = work._git(repo, "diff", "--quiet", pin, tip, "--", "fichero-builder/")
        return f"the builder code moved: the session runs pinned-{pin}, the land branch is at {tip[:9]}" if r.returncode == 1 else ""

    def send(lane, text):
        p = Path(lane["feed"]) / f"msg-{lane['seq']}.txt"
        p.write_text(text)
        p.chmod(0o644)

    def row(lane):
        return next((r for r in reversed(work._shared_rows(ns(lane))) if r.get("event") == "step" and r.get("task") == lane["id"]
                     and r.get("seq") == lane["seq"]), None)

    def chain(lane, step, stage):
        carry_in_lane(step, lane, branch, tuple(rules.get("check", {}).get("auto", ())))
        a = ns(lane, step)
        a.pinned = work.ensure_pinned(str(root), step["brief"], land_tool.resolve_branch(repo, branch))
        a.repin = lambda: work.ensure_pinned(str(root), step["brief"], land_tool.resolve_branch(repo, branch))
        a.foreign_heads = other_heads(lane["id"])  # local.check.no-foreign-commits: another lane's unlanded steps
        if TRAIN[0].enabled and step.get("premerged") is None:  # local.check.conflict-told-at-done for a worker lane: once its head is here
            a.after_fetch = lambda head: mark_conflicts(lane, step, head, premerge(lane, head))
        return work.after_run(a, repo, branch, reviewer, stage=stage)

    def stage_review(lane, held):
        a = ns(lane, held[-1])
        a.pinned = work.ensure_pinned(str(root), held[-1]["brief"], land_tool.resolve_branch(repo, branch))
        return work.stage_review(a, repo, branch, [x["head"] for x in held], reviewer)

    def step_files(lane, step):
        """The files one step's own commits touch: from the step before it (its head), or the land branch."""
        i = lane["steps"].index(step)
        prev = next((x["head"] for x in reversed(lane["steps"][:i]) if x.get("head")), "") or land_tool.resolve_branch(repo, branch)
        return work.lane_diff(repo, prev, step["head"], "--name-only").split()

    def touches_app(lane, step):
        """local.train.swift-down-holds-app-steps: the step's diff over the land branch has a [check].build_paths file; unread is True."""
        r = subprocess.run([land_tool.GIT, "-c", "safe.directory=*", "-C", str(repo), "diff", "--no-ext-diff", "--name-only",
                            f"{land_tool.resolve_branch(repo, branch) or f'origin/{branch}'}...{step.get('head') or ''}"], capture_output=True, text=True)
        return r.returncode != 0 or not step.get("head") or work.app_changed(r.stdout.split(), tuple(rules.get("check", {}).get("build_paths", ())))

    def landed(lane, head, push):
        r = subprocess.run(landed_argv(root, lane["id"], head, push, next((x["step"] for x in lane["steps"] if x.get("head") == head and x["state"] not in ("landed", "closed-out")), "")), cwd=str(pkg), capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(pkg)})
        return r.returncode, (r.stdout + r.stderr)[-2000:]

    def land_cleared(lane, head, push, tid, key):
        argv = [*landed_argv(root, lane["id"], head, push), "--train", tid, "--train-step", key]
        r = subprocess.run(argv, cwd=str(pkg), capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(pkg)})
        return r.returncode, (r.stdout + r.stderr)[-2000:]

    def push_part2(lane, part2):
        g = ["git", "-c", "safe.directory=*", "-C", lane["worktree"]]
        if subprocess.run([*g, "rev-parse", "--verify", "--quiet", f"refs/heads/{part2}"], capture_output=True).returncode:
            return 1, f"the branch {part2} does not exist in {lane['worktree']}: the worker did not make it"
        r = subprocess.run([*g, "push", "--force", "origin", f"refs/heads/{part2}:refs/heads/{part2}"], capture_output=True, text=True)
        if r.returncode:
            return r.returncode, (r.stdout + r.stderr)[-500:]
        log = subprocess.run([*g, "log", "--format=%h %s", f"origin/{branch}..refs/heads/{part2}"], capture_output=True, text=True)
        return 0, log.stdout.strip()

    def park_cleared(lane):
        try:  # read now: the cap is raised in the live file without a restart (08:20)
            cap = float(tomllib.loads((root / "harness.toml").read_text()).get("spend", {}).get("day_usd", 0) or 0)
        except (OSError, ValueError):
            return False
        return day_cap_park_cleared(work._shared_rows(ns(lane)), lane["id"], cap)

    def end_of(lane):
        return next((r["end"] for r in reversed(work._shared_rows(ns(lane))) if r.get("event") == "cost" and r.get("task") == lane["id"]
                     and r.get("end") != "handoff"), "gone")

    def touches_product(lane, head):
        prefixes = tuple(rules.get("check", {}).get("product_paths", ()))
        if not prefixes:
            return True
        r = subprocess.run([land_tool.GIT, "-C", str(repo), "diff", "--name-only", f"{land_tool.resolve_branch(repo, branch)}..{head}"],
                           capture_output=True, text=True)
        return r.returncode != 0 or any(f.startswith(prefixes) for f in r.stdout.split())  # unknown = build

    def verify_all():
        return verify_landed(repo, branch, pkg)

    def daily_builds():
        r = subprocess.run([sys.executable, "-m", "fichero_builder", "daily-builds", "--root", str(root), "--state", str(journal.STATE)],
                           cwd=str(pkg), capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(pkg)})
        return r.returncode, (r.stdout + r.stderr)[-2000:]

    env = {**os.environ, "PYTHONPATH": str(pkg)}
    mod = [sys.executable, "-m", "fichero_builder.issue_reconcile"]  # as a module: never the package folder first on sys.path (its queue.py shadows the stdlib one)

    def reconcile(lane, step, head):  # never raises: the step has landed
        if not step.get("issues"):
            return []
        try:
            r = subprocess.run(mod + ["--issues", ",".join(str(n) for n in step["issues"]), "--ref", head, "--landed", head],
                               capture_output=True, text=True, timeout=900, cwd=str(root), env=env)
            return json.loads(r.stdout) if r.returncode == 0 else [{"issue": n, "cls": "UNREAD", "closed": False, "note": (r.stderr or r.stdout)[-200:]} for n in step["issues"]]
        except (subprocess.TimeoutExpired, OSError, ValueError) as e:
            return [{"issue": n, "cls": "UNREAD", "closed": False, "note": str(e)[:200]} for n in step["issues"]]

    def reconcile_nightly():
        try:
            r = subprocess.run(mod + ["--nightly", "--ref", f"origin/{branch}", "--tsv", str(journal.STATE / "issue-reconcile.tsv")],
                               capture_output=True, text=True, timeout=3600, cwd=str(root), env=env)
        except (subprocess.TimeoutExpired, OSError) as e:
            return 2, str(e)
        return r.returncode, (r.stdout + r.stderr)[-1500:]

    def stop(lane):
        if lane.get("feed") and not Path(lane["feed"]).is_dir():  # the folder is gone, so the session is: stopped, never a crash every tick
            journal.append("queue", lane=lane["id"], step="-", state="stop", detail=f"the feed folder {lane['feed']} is gone: the session is treated as stopped")
            lane["feed"] = ""
        if lane.get("feed"):
            (Path(lane["feed"]) / "stop").write_text("")
        j = jail.load(root)
        if j is not None and j.user and run_alive(j, lane.get("feed", "")):
            return  # a live `builder run` TERMs its pane on the marker within its tick
        if lane.get("host"):  # the session is on a runner: no jail user on the Pro is needed to end it
            rc = remote_lane.lane_cfg(lane)
            for w, _ in remote_lane.windows(check_tool._ssh, rc, lane["host"], lane["id"]):
                remote_lane.stop(check_tool._ssh, rc, lane["host"], w)
            return
        if j is None or not j.user:
            return
        for w in worker_windows(j, lane["id"]):  # #6496: the run is gone, so nothing else will end the session
            reap_window(j, w)

    loop_cfg = rules.get("loop", {})
    remote_lane.CFG = remote_lane.load(rules, check_tool.load(root))

    def tell(lane, text):
        if not lane.get("pane"):
            return "no registered pane"
        if not loop_cfg.get("tell"):  # the tracked `builder tell`
            from fichero_builder import tell as tell_mod
            rc, out = tell_mod.send(lane["pane"], text, feed=lane.get("feed"))
            return "" if rc == 0 else out
        try:
            r = subprocess.run([os.path.expanduser(loop_cfg["tell"]), lane["pane"], text[:780]], capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as e:
            return str(e)
        return "" if r.returncode == 0 else (r.stderr or r.stdout).strip()[-200:]

    def blob(lane, step, path):  # the checked head is the engine repo's work-<lane> ref (work.do_fetch)
        r = work._git(repo, "rev-parse", "--verify", "-q", f"refs/heads/work-{lane['id']}:{path}")
        return r.stdout.strip() if r.returncode == 0 else ""

    def after_land(lane, step, head):
        from fichero_builder import landed
        landed.sweep_one(root, step["land_tree"])
        refresh_live(root, branch)

    def intake(lane):
        return intake_sha(lane, branch, int(loop_cfg.get("intake_commits", 8)), float(loop_cfg.get("intake_hours", 3)),
                          any_subject=lane["id"] in loop_cfg.get("intake_any", ()))

    def as_worker(script: str) -> tuple:
        j = jail.load(root)
        if not (j and j.user):
            return 1, "no [jail] user"
        r = subprocess.run([j.sudo, "-n", "-H", "-u", j.user, "sh", "-c", script], capture_output=True, text=True)
        return r.returncode, (r.stdout + r.stderr)[-500:]

    def end_start(h):
        """The start's process group (sudo leads it, so the jail user kills what it owns there: check_tool._kill_group)."""
        if h is None or not hasattr(h, "pid") or h.poll() is not None:
            return
        try:
            check_tool._kill_group(h, jail.load(root))
            h.wait(timeout=10)
        except (OSError, subprocess.SubprocessError) as e:
            journal.append("queue", lane="-", step="-", state="warning", detail=f"a given-up start's process group {h.pid} was not ended: {e}"[:300])

    def drop_index(tree):  # the worker's jcodemunch index of a removed tree: ~/.code-index/local-<tree name>-<8 hex> and its .db
        base = shlex.quote(f"local-{Path(tree).name}-") + "????????"
        rc, out = as_worker(f'rm -rf "$HOME"/.code-index/{base} "$HOME"/.code-index/{base}.db')
        journal.append("cleanup", lane="-", step="", path=tree, state="index-dropped" if rc == 0 else "index-kept", detail=out.strip()[-200:] or f"index of {tree} dropped")

    def model_of(lane):
        return model_for(lane)[0]

    def premerge(lane, head):
        if subprocess.run([land_tool.GIT, "-C", str(repo), "cat-file", "-e", f"{head}^{{commit}}"], capture_output=True).returncode:
            return None  # not fetched yet: the chain asks again once it is
        out = []
        for x, st in _waiting_for_train():
            if x["id"] == lane["id"] or not st.get("head"):
                continue
            r = subprocess.run([land_tool.GIT, "-C", str(repo), "merge-tree", "--write-tree", "--name-only", "--no-messages", head, st["head"]],
                               capture_output=True, text=True)
            if r.returncode == 1 and (names := queue_after.real_conflicts(r.stdout.split()[1:], tuple(rules.get("check", {}).get("generated", ())))):  # 1 = conflicts (the tree's oid, then the conflicted paths); anything else is no verdict
                out.append((f"{x['id']}/{st['step']}", names))
        return out

    def area_of(head):
        chk = rules.get("check", {})
        r = subprocess.run([land_tool.GIT, "-C", str(repo), "diff", "--name-only", f"{land_tool.resolve_branch(repo, branch)}...{head}"], capture_output=True, text=True)
        return train.area_of(r.stdout.split() if r.returncode == 0 else None, tuple(chk.get("build_paths", ())), chk.get("guard_inputs", {}))

    def hosted_report(first_tid, cand):
        cicfg = ci.load(tomllib.loads((root / "harness.toml").read_text()))
        tell = lambda m: alert("-", "train", m, str(journal.path()), [])  # noqa: E731

        def local():
            hosted_track.await_first(first_tid, ABANDONED)
            return TRAIN_DONE.get(first_tid)
        hosted_track.report(first_tid + "-r", cand, land_tool.resolve_branch(repo, branch), ci.Hosted(cicfg, str(repo)), cicfg, tell, local)

    def train_run(spec, tid, base="", resume=None, area="", hosted=False):
        pinned = work.ensure_pinned(str(root), "", land_tool.resolve_branch(repo, branch))
        deadline = time.time() + TRAIN[0].max_run_min * 60
        merge, rung, rungs_for = train.real_runners(repo, branch, pinned, tid, deadline, base=base, scans=tip_watch.scans_on_train(TRAIN[0].security_perf, TRAIN[0].scans_at_tip), area=area,
                                                    infra=TRAIN[0].infra_is_not_red, python_at_once=TRAIN[0].python_at_once,
                                                    owed={x["head"]: x.get("owed") or [] for x in spec}, guard_data=area_trains.guard_data(spec, str(repo)))
        cicfg = ci.load(tomllib.loads((root / "harness.toml").read_text()))  # local.ci.*: read each train, so a change needs no restart
        base_sha = base or land_tool.resolve_branch(repo, branch)
        tell = lambda m: alert("-", "train", m, str(journal.path()), [])  # noqa: E731
        if hosted:  # local.throughput.hosted-train-track: the rungs run on GitHub's runners; the local ones only search a red
            try:
                return hosted_track.run(spec, tid, base_sha, merge, ci.Hosted(cicfg, str(repo)), cicfg, tell,
                                        search=lambda r, cases: train.search(r, spec, cases, merge, rung, rung.touches))
            finally:
                train.drop_refs(repo, tid)
        hosted = ci.Hosted(cicfg, str(repo)) if cicfg.train != "off" else None
        if resume and train._git(repo, "cat-file", "-e", f"{resume['candidate']}^{{commit}}").returncode:  # the ref that pinned it is gone: a fresh merge
            journal.append("train", state="train-resume-gone", id=tid, detail=f"candidate {resume['candidate'][:9]} is not in the repo: the train merges again")
            resume = None
        rec, rec_lock = {"steps": spec, "candidate": "", "passed": {}, "pinned": Path(pinned).name, "area": area, "size": TRAIN_STARTED[tid][3],
                          "left": TRAIN_STARTED[tid][4]}, threading.Lock()
        if resume:
            rec.update(candidate=resume["candidate"], passed=dict(resume.get("passed", {})), conflicts=resume.get("conflicts", {}))

        def progress(kind, value):  # the train's record: what a restart resumes from (a second train, with a base, is never resumed)
            if base:
                return
            with rec_lock:
                if kind == "passed":
                    rec["passed"][value["name"]] = value
                else:
                    rec[kind] = value
                tmp = train_record(tid).with_suffix(".tmp")
                tmp.write_text(json.dumps(rec))
                tmp.replace(train_record(tid))
        progress("pinned", Path(pinned).name)  # local.reliable.train-pin-is-in-use: at once, so no landing during the train prunes it
        # ponytail: a second train (base) writes no record; it shares the first train's pin, made a moment before
        try:  # the checks are read while the train branch still exists (a re-run needs it); it goes however the train ends
            res = ci.with_train(cicfg, hosted, tid, lambda on_candidate: ci.land_on_checks(train_files.run_train(train.run_train,
                spec, getattr(rung, "present", None), merge=merge, rung=rung, rungs_for=lambda heads: ci.local_rungs(cicfg, rungs_for(heads)), tid=tid, deadline=deadline,
                touches_swift=getattr(rung, "touches_swift", None), touches=getattr(rung, "touches", None), on_candidate=on_candidate,
                side_by_side=TRAIN[0].side_by_side, resume=resume, on_progress=progress, touches_app=getattr(rung, "touches_app", None),
                infra=TRAIN[0].infra_is_not_red, python_at_once=TRAIN[0].python_at_once), cicfg, hosted, base_sha, tell,
                run_local=lambda c: rung("unit", c), search=lambda r, cases: train.search(r, spec, cases, merge, rung, rung.touches)))
            if hosted is not None:
                ci.daily(cicfg, tell)
            return res
        finally:  # the candidate refs are only kept while the train runs: a ref pins its commits against gc
            train.drop_refs(repo, tid)
            train_record(tid).unlink(missing_ok=True)

    procs = Procs(start=start, alive=lambda h: h.poll() is None, send=send, model_of=model_of, builder_moved=builder_moved,
                 handoff_of=lambda lane: handoff_newer(j, lane) if (j := jail.load(root)) else "",
                 park_cleared=park_cleared, watched=lambda lane: run_alive(jail.load(root), lane.get("feed", "")), thin=thin_snapshots, autofix=lambda lane, step, findings, skip: work.autofix(ns(lane), step["step"], findings, Path(step["brief"]).read_text(), skip), free_gb=lambda: shutil.disk_usage(rules.get("jail", {}).get("workroot") or str(root)).free / 1e9,
                 drop_index=drop_index, premerge=premerge, deps=deps_job(root), deps_cfg=deps_cfg(root), deps_lock=deps_lock_job(root), gh_watch=gh_watch_job(root)[0], gh_watch_s=gh_watch_job(root)[1], uv_prune=(lambda: as_worker("uv cache prune")) if rules.get("jail", {}).get("user") else None, worker_cli=worker_cli_job(root, rules, mdl), rebase=lambda lane: work.do_rebase(ns(lane), branch), row=row, chain=chain,
                 stack_hold=lambda lane, step, under: work.stack_hold(ns(lane), step["step"], under),
                 build_free=lambda: check_tool.build_lock_free(check_tool.load(root)),
                 swift_canary=lambda: check_tool.swift_canary_tick(repo, check_tool.load(check_tool.pinned_root(root))),
                 stack_resume=lambda lane, step, under: work.stack_resume(ns(lane), step["step"], under),
                 on_branch=lambda lane, head: Path(lane["worktree"]).is_dir() and missing(lane["worktree"], branch, head) == 0,
                 ahead_of_origin=lambda lane: Path(lane["worktree"]).is_dir() and missing(lane["worktree"], branch) > 0, range_state=lambda lane: (done_range.range_state(lane["worktree"], branch) if Path(lane["worktree"]).is_dir() else "", branch), adopt=lambda lane: adopt_session(jail.load(root), lane), attach=attach,
                 head_of=lambda lane: lane_head(lane["worktree"]),
                 descends=lambda lane, sha: tree_descends(lane["worktree"], sha),
                 live_windows=lambda lane: live_windows(jail.load(root), lane), session_live=lambda lane: session_live(jail.load(root), lane),
                 silent_run=lambda lane, silent_s: silent_run(jail.load(root), lane, silent_s), kill_run=lambda lane: kill_run(jail.load(root), lane), reap_orphans=lambda lanes, starting: (reap_orphan_panes(jail.load(root), lanes, starting), reap_orphan_runs(jail.load(root), lanes, starting, load())),
                 landed=landed, land_cleared=land_cleared, last_output=lambda lane: session_output(jail.load(root), lane) if jail.load(root) else "", train_run=train_run, merge_check=lambda tid, heads, spec: area_trains.real_merge_check(root, repo, branch, tid, heads, spec, TRAIN[0].max_run_min), hosted_report=hosted_report, area_of=area_of, push_part2=push_part2, end_of=end_of, stop=stop, end_start=end_start, still_open=lambda lane, step: open_of(step["issues"], cwd=str(root)),
                 next_milestone=lambda taken: next_in_order(root, taken), verify_all=verify_all, daily_builds=daily_builds if rules.get("check", {}).get("daily_builds") else None, nightly=ncfg, nightly_runners=nightly.real_runners(root, ncfg, branch, journal.STATE) if ncfg else None, nightly_spawn=(lambda sha, night: nightly.start_detached(root, journal.STATE, sha, night)) if ncfg else None, watchdog=real_watchdog(root, stop, tell), reconcile=reconcile, reconcile_nightly=reconcile_nightly, touches_product=touches_product, trees=trees, fast_forward=lambda p, old, new: refreshed(p, old, new, branch), tell=tell, after_land=after_land, intake=intake, cleanup_ref=f"origin/{branch}",
                 jail_root=str(Path(rules["jail"]["workroot"]) / "root") if rules.get("jail", {}).get("workroot") else "",
                 workroot=str(rules.get("jail", {}).get("workroot", "")), blob=blob, root=str(root), jail_gh=bool(rules.get("jail", {}).get("gh")),
                 inline_paths=tuple(rules.get("jail", {}).get("inline_paths", brief_tool.INLINE_DEFAULT)), stage_review=stage_review, step_files=step_files, touches_app=touches_app, generated=tuple(rules.get("check", {}).get("generated", ())),
                 tip_env=lambda: tip_watch.real_env(repo, branch, work.ensure_pinned(str(root), "", land_tool.resolve_branch(repo, branch)),
                                                    TIP[0].every_min * 60, load, front_step, lambda m: alert("-", "tip", m, str(journal.path()), []),
                                                    **tip_whole(root, ncfg, branch)))
    load_cfg(root)  # the shared settings change only here, after everything above loaded (#7762): a refused load leaves the old ones
    TRAIN[0], TIP[0] = train_cfg, tip_cfg
    return procs


def tip_whole(root, ncfg, branch: str) -> dict:
    """local.tip.watch-runs-everything: the whole-suite rung's runners (the nightly's check runner, in clones of their own); none without `[nightly]`."""
    if ncfg is None:
        return {}
    runners = nightly.real_runners(root, ncfg, branch, journal.STATE)
    return {"whole": lambda sha: runners.check(sha, "tip-check"), "probe": runners.probe, "check_runner": ncfg.check_runner}


PRESUBMIT_TIMEOUT_S = 1200
PRESUBMIT_ROOT: list = [None]  # the pinned checkout presubmit judges with; None = the builder's own (tests set it)


def presubmit(lane_id: str, sha: str, pinned=None) -> tuple[bool, str]:
    """`builder done`'s shift-left gate (speed batch 2, manager 2026-11-03): the ready check WITH its guards (`--no-guards` dropped:
    every fast guard, the spec guards among them, the lint ratchet, the git checks) over the lane's `sha`, so a red a guard would find
    stops here, in minutes, not after a whole ladder. The script and the guards are the PINNED ones (manager 2026-11-04: a lane that
    edits its own ready script must not pass its own presubmit): a scratch tree of `sha` from the lane's repo with the owner's check
    files laid over it (`check_tool._scratch_tree`, as the ladder does), `pinned` = the builder's own checkout. Still unjailed with the
    caller's environment: the lane's code under test runs there. (ok, what it said); one `presubmit` journal row."""
    from fichero_builder import check_tool
    live = journal.STATE / "live-root"  # the running loop's own checkout, written at its start: never the code `done` was run from (review -89)
    pinned = Path(pinned or PRESUBMIT_ROOT[0] or (live.read_text().strip() if live.is_file() else "") or "/nonexistent")
    lane = next((x for x in load() if x["id"] == lane_id), None)
    wt = Path(lane["worktree"]) if lane else None
    f = pinned / "harness.toml"
    ready = [x for x in tomllib.loads(f.read_text()).get("check", {}).get("ready", []) if x != "--no-guards"] if f.is_file() else []
    if not ready or wt is None or not (wt / ".git").exists():
        journal.append("presubmit", lane=lane_id, head=sha, state="skipped", detail="no pinned [check].ready, or no lane worktree")
        return True, "presubmit skipped: no pinned [check].ready, or no lane worktree"
    g = ["git", "-c", "safe.directory=*", "-C", str(wt)]
    want = subprocess.run(g + ["rev-parse", "--verify", "-q", f"{sha or 'HEAD'}^{{commit}}"], capture_output=True, text=True).stdout.strip()
    if not want:
        journal.append("presubmit", lane=lane_id, head=sha, state="skipped", detail=f"{sha[:12]} is not in the lane's repo")
        return True, f"presubmit skipped: {sha[:12]} is not in the lane's repo"
    try:
        cfg = check_tool.load(pinned)
    except (ValueError, OSError) as e:  # the live loop's rules are newer than this code (a new key) or unreadable: said, never a traceback
        journal.append("presubmit", lane=lane_id, head=want, state="skipped", detail=f"the live rules could not be read by this code: {e}"[-300:])
        return True, f"presubmit skipped: the live rules could not be read by this code (update it): {e}"
    base_ref = cfg.base_ref or "origin/integration"
    stricter = check_tool.stricter_files(wt, base_ref, want, cfg, pinned)  # allowlist entries only removed: head's copy judges, as in the ladder

    def run(data: tuple = ()) -> tuple[bool, str]:
        tree = None
        try:
            tree = check_tool._scratch_tree(wt, want, pinned, cfg, data_from_head=data, stricter_from_head=stricter)
            r = subprocess.run(["bash", *ready], cwd=tree, capture_output=True, text=True,
                               timeout=PRESUBMIT_TIMEOUT_S, env={**os.environ, "FICHERO_PYTHON_BIN": sys.executable})
            return r.returncode == 0, (r.stdout + r.stderr).strip()
        except subprocess.TimeoutExpired:
            return False, f"presubmit timed out after {PRESUBMIT_TIMEOUT_S} s"
        except RuntimeError as e:  # the scratch tree refused the lane's tree (a symlink out, ...): the ladder would too (review -89)
            return False, f"presubmit refused: {e}"
        finally:
            check_tool.drop_tree(wt, tree)  # a worktree of the lane's repo, or the shared clone made when its git dir was not writable
    step = lane["steps"][lane["cursor"]] if lane["cursor"] < len(lane["steps"]) else None
    ok, said = run(guard_data_for({**step, "head": want} if step else None, str(wt)))  # a guard-data approval bound to the files' content holds here too
    if not ok and not said.startswith(("presubmit refused", "presubmit timed out")):
        # a batch that changes guard DATA (a known-gaps entry for a new route) is red under the pinned copy by design: run again with
        # head's copy of exactly those files, as the ladder's guard-data approve does. Green then = the data was the only cause: the done
        # goes through and the ladder raises the approve (manager 2026-11-04); any other red stays a refusal.
        base = subprocess.run(g + ["merge-base", want, "origin/integration"], capture_output=True, text=True).stdout.strip()
        files = subprocess.run(g + ["diff", "--no-ext-diff", "--name-only", base, want], capture_output=True, text=True).stdout.split() if base else []
        data = tuple(f for f in files if f.endswith(".json") and f.startswith(tuple(cfg.check_paths)) and f not in stricter)
        if data and run(data)[0]:
            ok, said = True, f"presubmit green but would need the guard-data approve for {', '.join(data)} (red under the pinned copy):\n{said}"
    if not ok:  # the exact command for a mechanical red (2026-11-14): a stale allowlist entry, a missing Spec-change trailer, stale contracts
        from fichero_builder import autofix
        read = lambda f: subprocess.run(g + ["show", f"{want}:{f}"], capture_output=True, text=True).stdout  # noqa: E731
        if fixes := autofix.fix_hints(said, read, work.regen_shown(cfg), tuple(cfg.contract_guards), cfg.rebake_issue):
            said += "\nFix: " + "\nFix: ".join(fixes)
    journal.append("presubmit", lane=lane_id, head=want, state=("guard-data" if said.startswith("presubmit green but") else "green") if ok and not said.startswith("presubmit skipped") else "skipped" if ok else "red", detail=said[-1500:])
    return ok, said


def changed_files(worktree, head: str, cfg) -> tuple[str, str, list[str]]:
    """(the commit `head` names, its merge base with the pinned [check].base_ref, the added or modified paths between them); "" and [] when unknown.
    The one place the ladder's cheap rungs and the worker's own prediction (run.predict_red) work this out."""
    g = ["git", "-c", "safe.directory=*", "-C", str(worktree)]
    want = subprocess.run(g + ["rev-parse", "--verify", "-q", f"{head}^{{commit}}"], capture_output=True, text=True).stdout.strip()
    base = subprocess.run(g + ["merge-base", want, cfg.base_ref or "origin/integration"], capture_output=True, text=True).stdout.strip() if want else ""
    names = subprocess.run(g + ["diff", "-z", "--name-only", "--diff-filter=AM", base, want], capture_output=True, text=True).stdout.split("\0") if want and base else []
    return want, base, [n for n in names if n]


def precheck(root, worktree: str, head: str = "HEAD", pinned: str = "") -> tuple[int, str]:
    """`builder precheck <worktree>` (2026-11-14: the manager's hand-run guards passed and the ladder bounced the batch twice: the scripts
    find the repo from their own `__file__`, so a pinned script run from its own dir judges the PINNED tree, and the batch's own copy
    misses what the base copy refuses). The ladder's own guard rungs (`guards`: every `[check].guard_glob` script not in `guard_skip`;
    `contract-current`; `since-guards`) over a scratch tree of the worktree's `head` with the pinned check files laid over it, files whose
    only change is removed allowlist entries kept as head's (`allowlist-entries-only-removed`). The pinned copy is `--pinned`, else the
    one the ladder pins for origin/<[land].branch> now. Each red is printed with its output and, when mechanical, its exact fix. Unjailed,
    as the caller: the worktree's code runs under the caller's account (the manager's own lanes). (exit code, text); one `precheck` row."""
    from fichero_builder import check_tool
    if not pinned:
        rules = tomllib.loads((Path(root) / "harness.toml").read_text())
        repo, branch = rules["check"]["engine_repo"], rules["land"]["branch"]
        base_sha = land_tool.resolve_branch(repo, branch)
        if not base_sha:
            return 2, f"REFUSED: origin/{branch} is not known in {repo}: no pinned copy to judge with"
        pinned = work.ensure_pinned(str(root), "", base_sha)
    cfg = check_tool.load(pinned)
    g = ["git", "-c", "safe.directory=*", "-C", str(worktree)]
    want, base, names = changed_files(worktree, head, cfg)
    if not want or not base:
        return 2, f"REFUSED: {head} or its merge base with {cfg.base_ref or 'origin/integration'} is not in {worktree}"
    stricter = check_tool.stricter_files(worktree, base, want, cfg, pinned)
    tree = check_tool._scratch_tree(worktree, want, pinned, cfg, stricter_from_head=stricter)
    try:
        diff = subprocess.run(g + ["diff", "-z", "--name-only", "--no-renames", base, want], capture_output=True, text=True).stdout.split("\0")
        rungs = [("guards", check_tool.guards(tree, cfg, [n for n in diff if n] if cfg.guards_by_diff else None)), ("contract-current", check_tool.contract_current(tree, names, cfg)),
                 ("since-guards", check_tool.since_guards(tree, base, names, cfg))]
        rdy = check_tool.ready(tree, cfg)  # the ladder's first rung, over the same scratch tree (local.speed.worker-predicts-red-before-done)
    finally:
        check_tool.drop_tree(worktree, tree)
    glob_dir = str(Path(cfg.guard_glob).parent) if cfg.guard_glob else "scripts"
    red = [(n, x) for n, r in rungs for x in r.get("results") or [] if not x.get("ok")]
    reasons = [f"{n}: {r['reason']}" for n, r in rungs if not r.get("ok") and r.get("reason")]
    ran = sum(len(r.get("results") or []) for _, r in rungs)
    text = "\n".join(f"FAIL: {glob_dir}/{x['name']}.py\n{(x.get('stdout_tail') or '').rstrip()}\n{(x.get('stderr_tail') or '').rstrip()}".rstrip() for _, x in red)
    from fichero_builder import autofix
    fixes = autofix.fix_hints(text, lambda f: subprocess.run(g + ["show", f"{want}:{f}"], capture_output=True, text=True).stdout,
                              work.regen_shown(cfg), tuple(cfg.contract_guards), cfg.rebake_issue)
    if not rdy.get("ok"):
        text = "\n".join(x for x in [text, f"FAIL: ready\n{(rdy.get('stdout_tail') or '').rstrip()}\n{(rdy.get('stderr_tail') or '').rstrip()}".rstrip()] if x)
    ok = not red and not reasons and bool(rdy.get("ok"))
    journal.append("precheck", worktree=str(worktree), head=want, pinned=str(pinned), ok=ok, red=[x["name"] for _, x in red] + ([] if rdy.get("ok") else ["ready"]), fixes=fixes)
    said = [f"precheck {want[:12]} with {pinned}: {ran} guard runs, " + ("all green" if ok else f"{len(red) + (not rdy.get('ok'))} red"),
            *([f"skipped (the ladder skips them too): {', '.join(sorted(cfg.guard_skip))}"] if cfg.guard_skip else []),
            *reasons, *([text] if text else []), *(f"Fix: {f}" for f in fixes)]
    return (0 if ok else 1), "\n".join(said)


def refresh_live(root, branch: str, git=None) -> str:
    """The loop's own tree (`--root`) follows origin/<branch> after each landing, so the code it runs is never behind the rules it
    reads (2026-11-03: a list in harness.toml landed while the loop's tree lacked the code for it, and the loop died on every ladder).
    Only a DETACHED tree moves (a person's branch checkout is never touched); the re-exec for new code follows by itself
    at the next quiet tick. A hot-patched (dirty) tree moves too, its edits carried, when origin did not touch those files: a
    dirty tree left in place froze the rules data, so a landed known-gaps entry stayed a red in every presubmit (manager
    2026-11-07 21:37, lane-sharing). Origin touching a patched file = left, said. One `loop` row; the word back is what happened."""
    git = git or [land_tool.GIT, "-C", str(root)]
    def g(*a):
        return subprocess.run([*git, *a], capture_output=True, text=True)
    if g("symbolic-ref", "-q", "HEAD").returncode == 0:
        return "on a branch: left"
    dirty = g("diff", "--name-only", "HEAD").stdout.split()
    f = g("fetch", "-q", "origin", branch)
    if f.returncode:
        journal.append("loop", state="live-tree-refused", detail=(f.stderr or f.stdout).strip()[-300:])
        return "refused"
    if clash := sorted(set(dirty) & set(g("diff", "--name-only", "HEAD", f"origin/{branch}").stdout.split())):
        journal.append("loop", state="live-tree-dirty", detail=f"{root}: origin/{branch} changes the hot-patched {', '.join(clash)}: not moved")
        return "dirty: left"
    c = g("checkout", "-q", "--detach", f"origin/{branch}")  # git carries edits to files the move does not touch
    if c.returncode:
        journal.append("loop", state="live-tree-refused", detail=(c.stderr or c.stdout).strip()[-300:])
        return "refused"
    head = g("rev-parse", "HEAD").stdout.strip()
    DRAIN[0] = True  # the code on disk is newer than this process: no chain starts on the old code before the re-exec (2026-11-04)
    carried = f", carrying the hot patch of {', '.join(dirty)}" if dirty else ""
    journal.append("loop", state="live-tree", detail=f"{root} at origin/{branch} {head[:9]}{carried}")
    return f"moved to {head[:9]}{carried}"

def refreshed(path: str, old: str, new: str, branch: str) -> bool:
    """`new` is origin/<branch>'s tip in `path` and `old` is its ancestor: a refresh, not a stray write."""
    g = [land_tool.GIT, "-c", "safe.directory=*", "-C", path]
    tip = subprocess.run(g + ["rev-parse", f"refs/remotes/origin/{branch}"], capture_output=True, text=True).stdout.strip()
    return bool(tip and new and tip.startswith(new) and subprocess.run(g + ["merge-base", "--is-ancestor", old, new], capture_output=True).returncode == 0)


def trees(paths: list) -> dict:
    """{path: "HEAD sha1-of-status"} read as the owner (the jail's trees are the worker's: safe.directory); unreadable is its own word."""
    out = {}
    for p in paths:
        g = [land_tool.GIT, "-c", "safe.directory=*", "-C", p]
        head = subprocess.run(g + ["rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() or "unreadable"
        st = subprocess.run(g + ["status", "--porcelain"], capture_output=True, text=True).stdout
        out[p] = f"{head[:12]} {'clean' if not st else 'dirty ' + hashlib.sha1(st.encode(), usedforsecurity=False).hexdigest()[:8]}"
    return out


_SKIPPED: set = set()  # milestones this process found with no step to brief: asked once, not re-planned every tick


def next_in_order(root, taken: set, gh: str = "gh") -> tuple | None:
    """The first `## In order` milestone of the build-order file that no lane holds, has open issues and a spec, with one
    brief per step (the `builder milestone --enqueue` plan); a milestone whose issues place no step is a row and is skipped."""
    from fichero_builder import brief_tool, milestone, triage

    root = Path(root)
    rules = tomllib.loads((root / "harness.toml").read_text())
    for title, spec in triage.build_order(root)[0]:
        lane = slug(title)
        if PHASE.get("id") and title not in PHASE.get("milestones", ()):  # local.loop.feed-by-phase: only the current phase's milestones
            continue
        if lane in taken or lane in _SKIPPED or not spec:
            continue
        if owner := external_owner(spec, title):  # a session of its own works this spec: a lane here would duplicate it
            journal.append("queue", lane=lane, step="-", state="owned", detail=f"{owner} (external) owns {spec}")
            _SKIPPED.add(lane)
            continue
        issues = milestone.list_issues(title, gh=gh, cwd=str(root))
        if not issues:
            continue
        spec_path = root / triage.SPECS / spec
        planned = milestone.plan(issues, milestone.build_order(spec_path, root=root), milestone.spec_slug(spec_path))
        planned = {**planned, "clusters": milestone.split_big(planned["clusters"])}  # local.speed.big-steps-are-split-before-they-are-sent
        for q in planned["questions"]:
            journal.append("queue", lane=lane, step="-", state="question", detail=q[-300:])
        if planned["questions"]:  # the owner places them: ONE alert for the milestone listing every question (not 25)
            what = f"{lane}: {len(planned['questions'])} question(s) to place: " + "; ".join(planned["questions"])
            if not any(r.get("event") == "alert" and r.get("lane") == lane and r.get("step") == "plan" and r.get("what") == what[:300] for r in journal.alert_rows()):
                alert(lane, "plan", what, str(spec_path), ["park"])
        if not planned["clusters"]:
            _SKIPPED.add(lane)
            continue
        try:
            written = milestone.write_briefs(planned, out=journal.STATE / f"briefs-{lane}", repo_dir=str(root), base="", lane=lane,
                                             rules=rules.get("brief", {}).get("rules", ""), fetch=lambda n: brief_tool.fetch_issue(n, gh=gh),
                                             cluster=brief_tool.cluster_for(root, need_tests="check" in rules),
                                             spec_path=str(spec_path), binary=codemap.owner_binary(root), queued=milestone.queued_steps(lane))
        except brief_tool.Refused as e:  # agent-profiles.worker.small: a brief over the line cap was already split (write_briefs); what is left (one issue too big, no test named) is a person's
            _SKIPPED.add(lane)
            alert(lane, "plan", f"{lane}: the brief is refused: {e}"[:300], str(spec_path), ["park"])
            continue
        except (RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as e:  # local.flow.brief-carries-the-issue (#7314): an issue that cannot be read makes no brief
            _SKIPPED.add(lane)
            what = f"{lane}: an issue of the milestone could not be read, so no brief is queued: {type(e).__name__}: {e}"[:300]
            journal.append("queue", lane=lane, step="-", state="brief-refused", detail=what)
            alert(lane, "plan", what, str(spec_path), ["park"])
            continue
        worktree = str(Path(rules["jail"]["workroot"]) / f"wt-{lane}")
        return lane, worktree, [{"step": c["step"], "brief": str(b), "issues": [i["number"] for i in c["issues"]], "waits": c["waits"], "milestone": title}
                                for c, b in zip(planned["clusters"], written)]
    return None


def main(a) -> int:
    if a.action == "add":
        if not (a.lane and a.worktree and a.step and a.brief):
            print("REFUSED: queue add needs --lane, --worktree, --step and --brief")
            return 1
        if a.role:
            try:
                models.for_role(models.load(a.root), a.role)
            except models.Question as e:
                print(f"REFUSED: --role {a.role}: {e}")
                return 1
        src = Path(a.brief).expanduser()
        if not src.is_file():
            print(f"REFUSED: the brief {a.brief} is not a file")
            return 1
        kept = journal.STATE / "manager" / "briefs"  # a lane never depends on a loose file (#6589 item 21)
        dest = kept / f"{slug(a.lane)}-{slug(a.step)}.txt"
        continues, left = getattr(a, "continues", "") or "", getattr(a, "left", "") or ""
        if continues and not left.strip():
            print("REFUSED: --continues needs --left: what is left of the step it continues")
            return 1
        if (twin := repeated_brief(a.lane, a.step, src.read_text())) and twin != continues:
            print(f"REFUSED: {a.lane} {twin} already has this brief; a continuation is `--continues {twin} --left TEXT`")
            journal.append("queue", lane=a.lane, step=a.step, state="add-refused", detail=f"the same brief as {twin}")
            return 1
        if src.resolve() != dest.resolve():
            kept.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
        if continues:
            with dest.open("a") as f:
                f.write("\n" + continuation(a.lane, continues, left) + "\n")
        milestone = ""
        if a.issues:  # the lane joins the work tree under its issues' milestone (builder-console.ordered-work.one-source)
            from fichero_builder import work_store, work_tree
            try:
                milestone = work_tree.milestone_of(work_store.open_store("github"), a.issues)
            except (ValueError, work_store.StoreError) as e:
                print(f"REFUSED: {e}")
                return 1
        try:
            load_cfg(a.root)
        except (ValueError, tomllib.TOMLDecodeError) as e:
            print(f"REFUSED: {e}")
            return 1
        joined = add(a.lane, a.worktree, a.step, str(dest), a.issues, role=a.role, kind=getattr(a, "kind", "worker"), hold=True if getattr(a, "hold", False) else None,
                     pane=getattr(a, "pane", ""), maintainer=True if getattr(a, "maintainer", False) else None, milestone=milestone,
                     batch=True, alone=getattr(a, "alone", False))
        if joined:
            dest.unlink(missing_ok=True)
            print(f"joined {a.lane} {joined} as part {len(parts_of(Path(next(s for x in load() if x['id'] == a.lane for s in x['steps'] if s['step'] == joined)['brief']).read_text()))}")
            return 0
        print(f"queued {a.lane} {a.step}")
        return 0
    if a.action == "tell":  # dev-workflows.run.loop-tell: a finding into the lane's live session, as its next message
        text = Path(a.file).read_text() if getattr(a, "file", None) else (a.text or "")
        with journal.Lock("queue"):
            lanes = load()
            lane = next((x for x in lanes if x["id"] == a.lane), None)
            if lane is None or not lane.get("feed") or not text:
                why = f"no lane {a.lane!r}" if lane is None else ("no text" if not text else "no live session: the finding goes in the next fix brief")
                print(f"REFUSED: {why}")
                journal.append("queue", lane=a.lane, step="-", state="tell-refused", detail=why)
                return 1
            lane["seq"] += 1
            p = Path(lane["feed"]) / f"msg-{lane['seq']}.txt"
            p.write_text(text.rstrip("\n") + "\n")
            p.chmod(0o644)
            cur = lane["steps"][lane["cursor"]] if lane["cursor"] < len(lane["steps"]) else None
            for f in filter(None, (cur["brief"], cur.get("resume_brief"))) if cur else ():  # #7166: a restarted session reads only its brief; the brief first, so the retry brief stays the newer file
                with Path(f).open("a", encoding="utf-8") as fh:
                    fh.write(f"\n\nTold to the running session ({p.name}):\n{text.rstrip(chr(10))}\n")
            save(lanes)
        journal.append("queue", lane=a.lane, step="-", state="told", detail=text[:300])
        return 0
    if a.action == "train-size":  # the next train's size, taken by the running loop at its next tick
        if not isinstance(getattr(a, "size", None), int) or a.size < 1:
            print("REFUSED: train-size needs a whole number of 1 or more")
            return 1
        journal.STATE.mkdir(parents=True, exist_ok=True)
        train_size_file().write_text(f"{a.size}\n")
        print(f"train-size: the next train's size is {a.size} (the loop takes it at its next tick)")
        return 0
    if a.action in ("hold-trains", "release-trains"):  # a hand landing or a restart without cutting a train: the running one finishes, none starts
        journal.STATE.mkdir(parents=True, exist_ok=True)
        if a.action == "hold-trains":
            train_hold().touch()
        else:
            train_hold().unlink(missing_ok=True)
        running = sorted(p.stem.removeprefix("run-") for p in journal.STATE.glob("run-train-*.json"))
        journal.append("queue", lane="-", step="-", state=a.action, detail="")
        print(f"{a.action}: " + ("no new train starts" if a.action == "hold-trains" else "trains start again")
              + (f"; running now (a record stands): {', '.join(running)}" if running else ""))
        return 0
    if a.action == "said-done":  # local.run.sessions-survive-watchers: a managed lane's missed DONE, recorded by hand
        if why := said_done(a.lane or "", a.step or "", getattr(a, "sha", "") or "",
                            lambda lane: subprocess.run(["git", "-c", "safe.directory=*", "-C", lane["worktree"], "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()):
            print(f"REFUSED: {why}")
            return 1
        print(f"{a.lane} {a.step}: done; the loop checks it")
        return 0
    if a.action == "landed":  # a landing made by hand: the cursor step is landed at --sha
        if why := landed(a.lane or "", a.step or "", getattr(a, "sha", "") or ""):
            print(f"REFUSED: {why}")
            return 1
        return 0
    if a.action == "stop":  # pause = no new step is fed; stop = the session ends (the loop closes it after the grace)
        with journal.Lock("queue"):
            lanes = load()
            lane = next((x for x in lanes if x["id"] == a.lane), None)
            if lane is None:
                print(f"REFUSED: no lane {a.lane!r}")
                journal.append("queue", lane=a.lane, step="-", state="stop-refused", detail="no such lane")
                return 1
            lane["paused"], lane["stop_at"] = True, time.time() + a.grace
            told = bool(lane.get("feed"))
            if told:
                lane["seq"] += 1
                m = Path(lane["feed"]) / f"msg-{lane['seq']}.txt"
                m.write_text(STOP_NOTE + "\n")
                m.chmod(0o644)
            save(lanes)
        journal.append("queue", lane=a.lane, step="-", state="stop", detail=f"grace {a.grace:g} s" + ("; the worker was told" if told else "; no live session"))
        print(f"stopping {a.lane}: the session closes within {a.grace:g} s; `builder queue resume --lane {a.lane}` starts a fresh one")
        return 0
    if a.action == "moved":  # local.run.recorded-move-is-not-a-stray-write: a hand move of a tree, recorded
        why = record_move(os.path.abspath(a.worktree or ""), a.text or "", trees)
        print(f"REFUSED: {why}" if why else f"recorded the move of {a.worktree}")
        return 1 if why else 0
    if a.action in ("move", "park", "unpark", "drop", "send-back"):  # #6467 (run.loop-plan): the console's Plan clicks, under the queue lock
        why = move_lane(a.lane, a.to) if a.action == "move" and not a.step else reorder(a.lane, a.step, a.action, a.to, a.text or "")
        print(f"REFUSED: {why}" if why else f"{a.lane} {a.step or '(the lane)'}: {a.action}")
        return 1 if why else 0
    if a.action in ("pause", "resume"):
        with journal.Lock("queue"):
            lanes = load()
            lane = next((x for x in lanes if x["id"] == a.lane), None)
            if lane is None:
                print(f"REFUSED: no lane {a.lane!r}")
                return 1
            lane["paused"] = a.action == "pause"
            unasked = resume_lane(lane) if a.action == "resume" else []
            save(lanes)
        if a.action == "resume":
            resumed(a.lane, unasked, a.gh, a.root)
        else:
            journal.append("queue", lane=a.lane, step="-", state=a.action, detail="")
        return 0
    if a.action == "run":
        try:
            procs = real_procs(a.root)
        except (OSError, KeyError, ValueError, tomllib.TOMLDecodeError, models.Question, jail.JailMissing) as e:
            print(f"REFUSED: the rules file cannot run the queue: {e}")
            return 1
        lanes_n = max(1, a.lanes)
        return run(procs, workers_n=worker_slots(a.root, lanes_n), push=a.push, lanes_n=lanes_n, tick_s=a.tick, once=a.once, forever=not a.once,
                   heartbeat=getattr(a, "heartbeat", False))
    for row in table():
        print("\t".join(row))
    return 0


def lane_from_issues(root, lane_id: str, issues: list[int], gh: str = "gh") -> tuple[int, str]:
    """`builder lane <name> --issues N...` (the console's Start as one lane): one cluster brief from those issues (the brief tool,
    as `builder milestone` writes them), queued as a worker lane in the jail. One `queue` row."""
    from fichero_builder import brief_tool, land_tool

    root = Path(root)
    rules = tomllib.loads((root / "harness.toml").read_text())
    branch, workroot = rules["land"]["branch"], rules["jail"]["workroot"]
    if not issues:
        return 1, "no issues ticked"
    if any(x["id"] == lane_id and x["cursor"] < len(x["steps"]) for x in load()):
        return 1, f"lane {lane_id!r} is already working"
    try:
        got = [brief_tool.fetch_issue(n, gh=gh) for n in issues]
    except (RuntimeError, OSError, ValueError) as e:
        return 1, f"gh could not read the issues: {e}"
    base = land_tool.resolve_branch(str(root), branch) or f"origin/{branch}"
    out = journal.STATE / f"briefs-{lane_id}"
    try:
        text = brief_tool.cluster_for(root, need_tests="check" in rules)(got, repo=str(root), branch=branch, base=base, refs=out,
                                                                         rules=rules.get("brief", {}).get("rules", ""))
    except brief_tool.Refused as e:
        return 1, f"the brief is refused: {e}"
    out.mkdir(parents=True, exist_ok=True)
    step = "issues-" + "-".join(str(n) for n in issues[:4])
    (out / f"{step}.md").write_text(text)
    add(lane_id, str(Path(workroot) / f"wt-{lane_id}"), step, str(out / f"{step}.md"), list(issues))
    return 0, f"queued {lane_id} {step}: {len(issues)} issue(s) in one cluster brief"
