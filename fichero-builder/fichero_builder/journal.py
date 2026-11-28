"""Append-only JSONL journal: for a worker the truth is its journal, git and the handoff file
(dev-workflows.run.records-are-truth; ported from pipeline/journal.py 2026-11-01). `intent`/`done` pairs bracket every
side effect; `Lock` is the one flock the watcher and the test runs take."""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
import sys
import threading
import time
from pathlib import Path

from fichero_builder import client

# The Builder's state directory: FICHERO_BUILDER_STATE, else $XDG_STATE_HOME/fichero-builder, else ~/.local/state/fichero-builder.
# [harness].name of the checkout's harness.toml renames the variable and the directory (default fichero: FICHERO_BUILDER_STATE, fichero-builder).
STATE = Path(os.environ.get(client.state_env()) or Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
             / f"{client.harness_name()}-builder")


def path():
    return STATE / "journal.jsonl"


REQUIRED = {"item": ("issue", "task", "title", "window", "worktree", "ids", "key"), "since": ("issue", "task", "sha", "key")}


def append(event: str, **fields) -> dict:
    missing = [k for k in REQUIRED.get(event, ()) if k not in fields]
    if missing:  # an incomplete item or since line can never be written again
        raise ValueError(f"journal {event} line lacks {', '.join(missing)}")
    line = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "event": event, **fields}
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.write(json.dumps(line, sort_keys=True) + "\n")
    return line


def read() -> list[dict]:
    p = path()
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()] if p.exists() else []


HOT_DAYS = 7  # manager 2026-11-28: a week of rows in journal.jsonl, older days in archive/journal-YYYY-MM.jsonl
# the newest row of each of these stays hot whatever its age: what a reader looks up as "the last one"
LAST_OF_KIND = (("nightly published", lambda r: r.get("event") == "nightly" and r.get("state") == "published"),
                ("build with a dmg", lambda r: r.get("event") == "build" and r.get("ok") and r.get("dmg")),
                ("loop tick", lambda r: r.get("event") == "loop" and r.get("state") == "tick"))


def archive_dir() -> Path:
    return STATE / "archive"


def alert_count(rows: list[dict]) -> int:
    """Every alert row ever written: the archived ones (the last `rotated` row's alerts_before) and the hot ones. Alert ids end in
    this + 1, so a rotation never makes an id again."""
    before = next((int(r.get("alerts_before", 0)) for r in reversed(rows) if r.get("event") == "rotated"), 0)
    return before + sum(1 for r in rows if r.get("event") == "alert")


def read_since(since: str) -> list[dict]:
    """Rows dated `since` (YYYY-MM-DD...) or later, from the archive months that cover it and the hot file, by time."""
    rows = []
    for f in sorted(archive_dir().glob("journal-[0-9][0-9][0-9][0-9]-[0-9][0-9].jsonl")) if archive_dir().is_dir() else ():
        if f.stem.removeprefix("journal-") >= since[:7]:
            rows += [json.loads(ln) for ln in f.read_text().splitlines() if ln.strip()]
    rows += read()
    return sorted((r for r in rows if str(r.get("ts", "")) >= since), key=lambda r: r.get("ts", ""))


def plan_rotation(rows: list[dict], today: str) -> dict:
    """What a rotation on `today` (YYYY-MM-DD) moves and keeps: rows dated before today - HOT_DAYS move, except open alerts (no ok
    answer) and the newest row of each LAST_OF_KIND; alerts_before is the running count of alert rows archived."""
    cut = time.strftime("%Y-%m-%d", time.localtime(time.mktime(time.strptime(today, "%Y-%m-%d")) - HOT_DAYS * 86400))
    answered = {r.get("id") for r in rows if r.get("event") == "alert-answer" and r.get("ok")}
    last = {next((i for i in range(len(rows) - 1, -1, -1) if pred(rows[i])), -1): name for name, pred in LAST_OF_KIND}
    move, keep, why = [], [], {}
    for i, r in enumerate(rows):
        ts = str(r.get("ts", ""))
        old = len(ts) >= 10 and ts[:10] < cut and r.get("event") != "rotated"
        if old and r.get("event") == "alert" and r.get("id") not in answered:
            why[i] = "open alert"
        elif old and i in last:
            why[i] = f"the last {last[i]}"
        (move if old and i not in why else keep).append(r)
    before = next((int(r.get("alerts_before", 0)) for r in reversed(rows) if r.get("event") == "rotated"), 0)
    return {"cut": cut, "move": move, "keep": keep, "kept_old": [(rows[i], w) for i, w in sorted(why.items())],
            "alerts_before": before + sum(1 for r in move if r.get("event") == "alert")}


def rotate(today: str = "", dry_run: bool = False) -> dict:
    """Move the journal's rows older than HOT_DAYS days to archive/journal-YYYY-MM.jsonl (by each row's month) and rewrite the hot
    file with the rest and one `rotated` row. The first rotation copies the whole file to archive/journal-full-<date>.jsonl first,
    and keeps it. The hot file is replaced at once (a temp file, then os.replace); a line appended meanwhile is carried over."""
    today = today or time.strftime("%Y-%m-%d")
    p = path()
    if not p.exists():
        return {"cut": "", "move": [], "keep": [], "kept_old": [], "alerts_before": 0}
    with Lock("journal-rotate"):
        size = p.stat().st_size
        with p.open("rb") as f:
            data = f.read(size)
        rows = [json.loads(ln) for ln in data.splitlines() if ln.strip()]
        plan = plan_rotation(rows, today)
        if dry_run or not plan["move"]:
            return plan
        arch = archive_dir()
        arch.mkdir(parents=True, exist_ok=True)
        if not any(arch.glob("journal-full-*.jsonl")):
            import shutil
            shutil.copy2(p, arch / f"journal-full-{today}.jsonl")
        by_month: dict = {}
        for r in plan["move"]:
            by_month.setdefault(str(r["ts"])[:7], []).append(r)
        for mon, rs in by_month.items():
            with (arch / f"journal-{mon}.jsonl").open("a") as f:
                f.writelines(json.dumps(r, sort_keys=True) + "\n" for r in rs)
        mark = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "event": "rotated", "alerts_before": plan["alerts_before"],
                "moved": len(plan["move"]), "kept": len(plan["keep"]), "before": plan["cut"]}
        tmp = p.with_suffix(".jsonl.rotating")
        with tmp.open("w") as f:
            f.writelines(json.dumps(r, sort_keys=True) + "\n" for r in plan["keep"])
            f.write(json.dumps(mark, sort_keys=True) + "\n")
        with p.open("rb") as old:
            old.seek(size)
            tail = old.read()  # appended since the read: carried over
            with tmp.open("ab") as f:
                f.write(tail)
            os.replace(tmp, p)
            late = old.read()  # appended to the old file in the instant before the replace
        if late:
            with p.open("ab") as f:
                f.write(late)
        return plan


def open_intents() -> list[dict]:
    """Intent lines with no matching done line: side effects to reconcile against the world on resume."""
    key = lambda e: (e["task"], e["what"], e.get("ref", ""))  # noqa: E731
    done = {key(e) for e in read() if e["event"] == "done"}
    return [e for e in read() if e["event"] == "intent" and key(e) not in done]


class Lock:
    """flock on a file under the state dir; wait=False raises BlockingIOError when someone else holds it."""

    WARN_S = 30  # a wait longer than this is a row (soak 2026-11-02: a landing sat 16 min in flock with no word)

    def __init__(self, name: str = "journal", wait: bool = True, what: str = ""):
        self.name, self.p, self.wait, self.fd, self.what = name, STATE / f"{name}.lock", wait, None, what

    def __enter__(self):
        self.p.parent.mkdir(parents=True, exist_ok=True)
        self.fd = os.open(self.p, os.O_RDWR | os.O_CREAT, 0o644)
        if not self.wait or self.name == "journal":  # the journal's own lock is held for a line: never a row about itself
            try:
                fcntl.flock(self.fd, fcntl.LOCK_EX | (0 if self.wait else fcntl.LOCK_NB))
            except BlockingIOError:
                os.close(self.fd)  # a refused try keeps no descriptor (speed 3 retries every second)
                raise
        else:
            t0, said = time.time(), False
            while True:
                try:
                    fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if not said and time.time() - t0 > self.WARN_S:
                        holder = os.pread(self.fd, 200, 0).decode(errors="replace").strip() or "?"
                        append("lock", state="waiting", name=self.name, holder=holder, what=self.what, pid=os.getpid(),
                               detail=f"waiting for {self.name} held by {holder}")
                        said = True
                        print(f"waiting for the {self.name} lock, held by {holder} ...", file=sys.stderr, flush=True)  # a CLI says so (manager 2026-11-02)
                    time.sleep(1)
            if said:
                append("lock", state="acquired", name=self.name, what=self.what, pid=os.getpid(), seconds=int(time.time() - t0))
        if self.name != "journal":  # who holds it, for the next one who waits
            os.ftruncate(self.fd, 0)
            os.pwrite(self.fd, f"{os.getpid()} {self.what}".encode(), 0)
        return self

    def __exit__(self, *exc):
        fcntl.flock(self.fd, fcntl.LOCK_UN)
        os.close(self.fd)


def ladder_slots(n: int) -> list[str]:
    """The ladder locks [check].parallel allows: `ladder`, `ladder-2`, ... (speed 3)."""
    return ["ladder"] + [f"ladder-{i}" for i in range(2, max(1, n) + 1)]


def ladder_slots_known() -> list[str]:
    """Every ladder lock ever used here: a landing that must not pull a pinned copy from under a check probes them all."""
    return sorted({"ladder", *(p.name[:-5] for p in STATE.glob("ladder-*.lock") if p.name[7:-5].isdigit())})


def holders(names) -> str:
    """What holds these locks, from their lock files (`<pid> <what>`, written by the holder), joined by `; `; "" when none says."""
    out = []
    for n in names:
        try:
            text = (STATE / f"{n}.lock").read_text().strip()
        except OSError:
            continue
        if text:
            out.append(text)
    return "; ".join(out)


HEAVY_ENV = "FICHERO_HEAVY_HELD"  # set for what `builder heavy` runs: it already holds the lock


YIELD_POLL_S = 2  # how often a yielding job looks again for waiting checks


def manual_hold() -> str:
    """The person's hold on this machine's heavy lock, or "": the lock file names a `builder heavy` command (`<pid> heavy: ...`) whose pid
    still runs (owner 2026-11-06: an Xcode hold while the owner tests; a dead holder is no hold)."""
    try:
        text = (STATE / "heavy.lock").read_text().strip()
    except OSError:
        return ""
    pid, _, what = text.partition(" ")
    if not what.startswith("heavy: ") or not pid.isdigit():
        return ""
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return ""
    except PermissionError:
        pass  # alive, another user's: still a hold
    return text


def heavy_waiters() -> int:
    """Checks waiting for the heavy lock right now: one `heavy-wait.<pid>.<thread>` file each, a dead pid's file is dropped."""
    n = 0
    for p in STATE.glob("heavy-wait.*"):
        try:
            os.kill(int(p.name.split(".")[1]), 0)
            n += 1
        except (ValueError, IndexError, OSError):
            p.unlink(missing_ok=True)
    return n


@contextlib.contextmanager
def heavy(what: str, yields: bool = False):
    """One heavy job at a time on this machine (owner 2026-11-02): xcodebuild, the full engine suite and the guards rung take it,
    and so do check, build --dev, verify-all and `builder test` through those. A wait over Lock.WARN_S says who holds it. A
    child of `builder heavy` already holds it and passes straight through. Quick things (ruff, swiftlint, one test file) never ask.
    A waiting job leaves a marker; a `yields` job (the post-landing dev build) takes the lock only while no marker stands, so a queued
    check always outranks it (manager 2026-11-03: a harness-only batch's build held it 46 min while guards waited)."""
    if os.environ.get(HEAVY_ENV):
        yield
        return
    lk = Lock("heavy", what=what)
    if yields:
        said = False
        while True:
            if not heavy_waiters():
                try:
                    lk = Lock("heavy", wait=False, what=what)
                    lk.__enter__()
                    break
                except BlockingIOError:
                    pass
            if not said:
                append("lock", state="yielding", name="heavy", what=what, pid=os.getpid(), detail="a check waits for the heavy lock: the build waits")
                said = True
            time.sleep(YIELD_POLL_S)
    else:
        marker = STATE / f"heavy-wait.{os.getpid()}.{threading.get_ident()}"
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(what)
        try:
            lk.__enter__()
        finally:
            marker.unlink(missing_ok=True)
    try:
        yield
    finally:
        lk.__exit__(None, None, None)
