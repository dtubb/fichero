"""Append-only JSONL journal: for a worker the truth is its journal, git and the handoff file
(dev-workflows.run.records-are-truth; ported from pipeline/journal.py 2026-11-01). `intent`/`done` pairs bracket every
side effect; `Lock` is the one flock the watcher and the test runs take."""
from __future__ import annotations

import contextlib
import contextvars
import errno
import fcntl
import json
import os
import re
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

from fichero_builder import client

# The Builder's state directory: FICHERO_BUILDER_STATE, else $XDG_STATE_HOME/fichero-builder, else ~/.local/state/fichero-builder.
# [harness].name of the checkout's harness.toml renames the variable and the directory (default fichero: FICHERO_BUILDER_STATE, fichero-builder).
STATE = Path(os.environ.get(client.state_env()) or Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state")
             / f"{client.harness_name()}-builder")


def path():
    return STATE / "journal.jsonl"


REQUIRED = {"item": ("issue", "task", "title", "window", "worktree", "ids", "key"), "since": ("issue", "task", "sha", "key"), "alert": ("id",)}


def append(event: str, **fields) -> dict:
    missing = [k for k in REQUIRED.get(event, ()) if k not in fields]
    if missing:  # an incomplete item, since or alert line can never be written again
        raise ValueError(f"journal {event} line lacks {', '.join(missing)}")
    line = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "event": event, **fields}
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with _HELD_LOCK:
        queued = [*_HELD, *([_dropped_row()] if _DROPPED[0] else []), line]
        data = "".join(json.dumps(r, sort_keys=True) + "\n" for r in queued).encode()
        try:
            _write_whole(p, data)
        except OSError as e:
            if e.errno != errno.ENOSPC:
                raise
            # local.reliable.full-disk-does-not-kill-the-loop (#8717): keep the row in memory, say so once, go on ticking
            if not _HELD:
                n = next_alert_number()  # read while the disk is full, as queue.alert does: the id ends in the alert's number
                what = f"the disk holding {p.parent} is full: journal rows are held in memory until they can be written"
                _HELD.append({"ts": line["ts"], "event": "alert", "id": f"harness-journal-{n}", "lane": "harness", "step": "journal", "what": what,
                              "evidence": str(p), "actions": []})
                print(f"journal: {what}", file=sys.stderr, flush=True)
            _hold(line)
        else:
            _HELD.clear()
            _DROPPED[0] = 0
    return line


HELD_CAP = 10_000  # rows kept in memory while the disk is full; beyond it the per-tick noise goes first, then the oldest
_HELD: list[dict] = []  # rows the full disk refused, written in order by the next append that succeeds (the first is the alert)
_HELD_LOCK = threading.RLock()
_DROPPED = [0]


def _hold(line: dict) -> None:
    _HELD.append(line)
    if len(_HELD) > HELD_CAP:
        noisy = next((i for i, r in enumerate(_HELD) if i and (r.get("event") in ("runner", "slots") or r.get("state") == "tick")), 1)
        del _HELD[noisy]  # never index 0: the alert
        _DROPPED[0] += 1


def _dropped_row() -> dict:
    return {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "event": "journal-dropped", "count": _DROPPED[0], "detail": f"{_DROPPED[0]} rows were dropped while the disk was full"}


def _write_whole(p: Path, data: bytes) -> None:
    """One O_APPEND write of `data`; a short write (the disk filled part way) is cut back to the size before it, so no row is half written
    and none is written twice when the held rows are tried again. ENOSPC is raised either way."""
    fd = os.open(p, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        before = os.fstat(fd).st_size
        n = os.write(fd, data)  # a write that raises wrote nothing: any growth since `before` is another process's rows, never cut
        if n < len(data):
            if os.fstat(fd).st_size == before + n:  # nobody else appended meanwhile (ponytail: another append can still land between this fstat and the ftruncate; a lock would close it)
                os.ftruncate(fd, before)
            raise OSError(errno.ENOSPC, "No space left on device")
    finally:
        os.close(fd)


def read() -> list[dict]:
    p = path()
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()] if p.exists() else []


_CACHED: dict = {}  # path -> [inode, bytes read, rows, first bytes]
_CACHED_LOCK = threading.Lock()


def _lines(chunk: bytes, end: int, markers: tuple):
    """The whole lines of chunk[:end]; with markers, only those holding one (found by one regex scan, not a test per line)."""
    if not markers:
        yield from chunk[:end].splitlines()
        return
    pat, pos = re.compile(b"|".join(re.escape(m) for m in markers)), 0
    while pos < end and (m := pat.search(chunk, pos, end)):
        a, b = chunk.rfind(b"\n", 0, m.start()) + 1, chunk.find(b"\n", m.end(), end)
        b = end if b < 0 else b
        yield chunk[a:b]
        pos = b + 1


NOISE = (b'"event": "runner"', b'"event": "slots"', b'"state": "tick"')  # 2026-12-14: 74% of the journal's bytes (the tick row names every lane)


def rows() -> list[dict]:
    """The journal without its `runner`, `slots` and loop `tick` rows, parsing only the bytes appended since the last call (#7762:
    the loop parsed the whole 362 MB journal three to five times a tick, 2 to 4 s each, for an alert's number, the watchdog and a
    lane's median). For a reader of alerts, queue, activity, train or landed rows; one that needs a runner or a tick row calls
    read() or read_cached(markers=...). The rows are shared, not to be changed."""
    return read_cached(skip=NOISE, cap=ROWS_CAP)


HARD_CAP = 300_000  # #8550: no key ever holds more rows than this, whatever its caller asks
ROWS_CAP = 100_000  # the loop's `rows()` keeps the newest this many rows that are not noise
TAIL_ROWS = 40_000  # the status page renders from the newest this many
KEY_CAP = 20_000  # a reader of a few events (heartbeat, trains, checks) keeps this many of them
TICKS_24H = 4_000  # the rolling speed row reads 24 h of loop ticks (2,880 at the 30 s tick), not the 7 days that KEY_CAP would hold


def cached_rows() -> int:
    """How many parsed rows the process holds across every key (#8550)."""
    with _CACHED_LOCK:
        return sum(len(c[2]) for c in _CACHED.values())


def own_rss_mb() -> float | None:
    """This process's resident memory in MB (`ps -o rss=`, in KB), or None when ps gives no figure. Each loop tick journals it, so growth shows (#8550)."""
    try:
        out = subprocess.run(["ps", "-o", "rss=", "-p", str(os.getpid())], capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return round(int(out) / 1024, 1) if out.isdigit() else None


def status_rows() -> list[dict]:
    """The status page's rows: the tail window of the journal without its noise, never the whole journal (#8550)."""
    return read_cached(skip=NOISE, cap=ROWS_CAP, limit=TAIL_ROWS)


def ticks(n: int = 20) -> list[dict]:
    """The last `n` loop `tick` rows (the heartbeat), which `rows()` and `status_rows()` leave out as noise."""
    return read_cached(markers=(b'"state": "tick"',), keep=lambda r: r.get("event") == "loop" and r.get("state") == "tick", cap=n)


def worker_journal(root) -> Path | None:
    """The jail user's shared journal (the `journal.jsonl` in `state` under `[jail].workroot` of the root's harness.toml) when it is a file
    and not the owner's own journal; else None. The one resolver: the console, the history index and the velocity reader use it."""
    import tomllib
    f = Path(root) / "harness.toml" if root else None
    workroot = tomllib.loads(f.read_text()).get("jail", {}).get("workroot") if f and f.is_file() else None
    shared = Path(workroot) / "state" / "journal.jsonl" if workroot else None
    return shared if shared and shared.is_file() and shared.resolve() != path().resolve() else None


def _worker_cost(r: dict) -> bool:
    """A cost row of the jail user's file the speed numbers can read: a 19-character naive stamp that parses, `seconds` a number in (0, 86400],
    `usd` missing or a number. The worker writes that file, so a bad row is left out here and never stops a velocity pass."""
    ts, sec, usd = r.get("ts"), r.get("seconds"), r.get("usd")
    try:
        ok = isinstance(ts, str) and len(ts) == 19 and time.strptime(ts, "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return False
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)  # noqa: E731
    return r.get("event") == "cost" and bool(ok) and num(sec) and 0 < sec <= 86400 and (usd is None or num(usd))


def velocity_rows(shared: Path | None = None) -> list[dict]:
    """The rows `watchdog.velocity` reads, in time order, from small caches: every event but `runner` (30 h of landings, with `cost` and `speed`),
    the newest `runner` rows (an hour of them), the loop's `tick` rows (the loop-gap rule), and, from the worker's `shared` journal when it is
    another file, only its `cost` rows (the jailed lanes' writer-hours; as console.rows_of, a worker cannot put a check or a landing here).
    The whole-file `read()` costs seconds at 500 MB (#8550)."""
    import heapq
    other = read_cached(markers=(b'"event": "check"', b'"event": "route"', b'"event": "train"', b'"event": "queue"', b'"event": "velocity"',
                                          b'"event": "cost"', b'"event": "speed"'), cap=ROWS_CAP)  # #9179: writer-hours and the last rolling speed row
    runner = read_cached(markers=(b'"event": "runner"',), cap=KEY_CAP)
    parts = [other, runner, ticks(TICKS_24H)]
    if shared is not None:
        parts.append(read_cached(shared, keep=_worker_cost, markers=(b'"event": "cost"',), cap=ROWS_CAP))
    return list(heapq.merge(*parts, key=lambda r: r.get("ts", "")))


def alert_rows() -> list[dict]:
    """Every `alert` and `alert-answer` row, in file order, read by marker with no row cap, from their own small cache: the console's
    open-alert list, `queue.answer`'s lookup and `next_alert_number` read them, so an alert older than the cap of `rows()` is still shown
    and answerable, and an id is never used twice (#8550)."""
    return read_cached(markers=(b'"event": "alert',), keep=lambda r: r.get("event") in ("alert", "alert-answer"))


def answered_ids(rows: list[dict]) -> set:
    """The ids of the alerts some `alert-answer` row in `rows` answered with ok true (a failed answer leaves the alert open)."""
    return {r.get("id") for r in rows if r.get("event") == "alert-answer" and r.get("ok")}


def next_alert_number() -> int:
    """One more than the highest number any alert id ends in: the number of the next alert. Not a count of rows, which the cap of
    `rows()` shrinks as old alerts age out, so an id is never used twice (#8550). Reads `alert_rows()`."""
    return 1 + max((int(m.group(1)) for r in alert_rows() if r.get("event") == "alert" and (m := re.search(r"-(\d+)$", str(r.get("id", ""))))), default=0)


def roadmap_rows(days: int = 90) -> list[dict]:
    """The Roadmap's rows: the `landed` queue rows, `eta` rows and applied `burn-verdict` rows of the last `days` days, a time window, not the
    100,000-row cap of `rows()` (#8550: that cap cut the page's 90 days short); its three kinds are few, so it keeps no row cap. Few rows: only those three kinds are kept, parsed or cached."""
    cut = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - days * 86400))
    keep = lambda r: (r.get("event") == "queue" and r.get("state") == "landed") or r.get("event") in ("eta", "burn-verdict")  # noqa: E731
    return [r for r in read_cached(markers=(b'"event": "queue"', b'"event": "eta"', b'"event": "burn-verdict"'), keep=keep) if r.get("ts", "") >= cut]


def cost_rows() -> list[dict]:
    """The `cost` rows (spend today and this week), cached and capped."""
    return read_cached(markers=(b'"event": "cost"',), cap=ROWS_CAP)


def read_cached(p: Path | None = None, keep: Callable[[dict], bool] | None = None, markers: tuple = (), skip: tuple = (), cap: int | None = None,
                limit: int | None = None) -> list[dict]:
    """The journal's rows, parsing only the bytes appended since the last call (2026-11-28: the console parsed a 102 MB journal,
    1.7 s, on every request, and its pages stayed on "loading"). A new file at the path (rotated, replaced) or a shorter one is read
    again from the start; a line not yet ended is left for the next call; a line that does not parse is skipped. `keep` filters the
    rows kept (one filter per path and `markers`). `markers`: byte strings; a line holding none of them is skipped before it is parsed
    (the journal writes `"event": "alert"` with sorted keys), so a reader of a few events scans 120 MB without parsing it. `skip`: byte
    strings; a line holding one of them is skipped before it is parsed (one cache per path, `markers` and `skip`). A new list each
    call; the rows are shared, not to be changed. `cap` (never over HARD_CAP; None keeps every row, for a reader of a few events
    that needs the whole history, such as undo): the cache keeps the newest this many rows of the key (#8550: the tick and status readers pass one; the cache
    used to keep every row of every key for the life of the process, 4.7 GB after 36 h); `limit`: the list returned is its newest rows only."""
    cap = None if cap is None else min(cap, HARD_CAP)
    p = Path(p or path())
    ck = f"{p}|cap{cap}" + "".join("|" + m.decode() for m in markers) + "".join("|!" + m.decode() for m in skip)
    drop = re.compile(b"|".join(re.escape(m) for m in skip)) if skip else None
    with _CACHED_LOCK:
        try:
            st = p.stat()
        except OSError:
            _CACHED.pop(ck, None)
            return []
        c = _CACHED.get(ck)
        with p.open("rb") as f:
            head = f.read(256)
            if c is None or c[0] != st.st_ino or st.st_size < c[1] or not head.startswith(c[3][: len(head)]) or len(head) < len(c[3]):
                c = _CACHED[ck] = [st.st_ino, 0, [], head]  # rewritten in place (a test's write_text) starts over too
            if st.st_size > c[1]:
                f.seek(c[1])
                chunk = f.read(st.st_size - c[1])
                end = chunk.rfind(b"\n") + 1  # whole lines only
                for ln in _lines(chunk, end, markers):
                    if ln.strip() and not (drop and drop.search(ln)):
                        try:
                            r = json.loads(ln)
                        except ValueError:
                            continue
                        if isinstance(r, dict) and (keep is None or keep(r)):
                            c[2].append(r)
                c[1] += end
                c[3] = head
            if cap is not None and len(c[2]) > cap:
                del c[2][: len(c[2]) - cap]
        return list(c[2] if limit is None else c[2][-limit:])


DECIDE_AFTER = 10  # ci.hosted-decides-after-agreement: agreeing report rows in a row before a hosted verdict is authoritative


def _verdict_rows(state: str, key: str) -> list[dict]:
    """The `ci` rows of `state` that carry both verdicts (`key` is not None), all areas: the one filter `deciding` and `agreement` share, so
    read_cached (one filter per path and markers) holds the same rows whichever runs first."""
    return read_cached(markers=(f'"state": "{state}"'.encode(),), keep=lambda r: r.get("event") == "ci" and r.get("state") == state and r.get(key) is not None)


def deciding(state: str, key: str) -> bool:
    """ci.hosted-decides-after-agreement: the last DECIDE_AFTER `ci` rows of `state` that carry both verdicts (`key` is not None) all
    agree (`key` True). One disagreement among them is report mode again. Reads only the rows of `state`, cached."""
    seen = [r[key] for r in _verdict_rows(state, key)]
    return len(seen) >= DECIDE_AFTER and all(seen[-DECIDE_AFTER:])


AGREE_OF, AGREE_NEED = 20, 18  # #9183: a tester counts as full for an area when its verdict agreed with the Macs' on this many of the last this many trains


def agreement(state: str, key: str, area: str) -> bool:
    """#9183: of the last AGREE_OF rows of `state` that carry `area` and both verdicts, at least AGREE_NEED agree (`key` True); fewer rows
    is not agreement. Differs from `deciding` on purpose: that one is the all-area streak of report mode (hosted_whole.deciding, ten in a
    row, no area testers); this is the per-area rule an area's `testers` turn on (hosted_whole.alone)."""
    seen = [r[key] for r in _verdict_rows(state, key) if r.get("area") == area]
    return len(seen) >= AGREE_OF and sum(seen[-AGREE_OF:]) >= AGREE_NEED


def open_intents() -> list[dict]:
    """Intent lines with no matching done line: side effects to reconcile against the world on resume."""
    key = lambda e: (e["task"], e["what"], e.get("ref", ""))  # noqa: E731
    done = {key(e) for e in read() if e["event"] == "done"}
    return [e for e in read() if e["event"] == "intent" and key(e) not in done]


WAIT_LIMIT: contextvars.ContextVar[float | None] = contextvars.ContextVar("lock_wait_limit", default=None)  # #7272: set, a waiting Lock gives up


ACQUIRING: dict[int, int] = {}  # #9096: thread -> nested Lock.__enter__ depth (a wait is life, not a stall; the journal append inside a wait nests)


@contextlib.contextmanager
def waiting():
    """A wait for a lock (a flock or a polling loop, no child process) is life for the rung watchdog, not a stall; nests."""
    me = threading.get_ident()
    ACQUIRING[me] = ACQUIRING.get(me, 0) + 1
    try:
        yield
    finally:
        if ACQUIRING[me] == 1:
            del ACQUIRING[me]
        else:
            ACQUIRING[me] -= 1


class Lock:
    """flock on a file under the state dir; wait=False raises BlockingIOError when someone else holds it. Under a WAIT_LIMIT (the DONE
    prediction sets one) a wait that long is a `gave-up` row naming the holder and a TimeoutError."""

    WARN_S = 30  # a wait longer than this is a row (soak 2026-11-02: a landing sat 16 min in flock with no word)

    def __init__(self, name: str = "journal", wait: bool = True, what: str = ""):
        self.name, self.p, self.wait, self.fd, self.what = name, STATE / f"{name}.lock", wait, None, what

    def __enter__(self):
        try:
            with waiting():
                return self._acquire()
        except BaseException:  # #9096: a rung ended inside the acquire leaks neither the descriptor nor the flock
            if self.fd is not None:
                os.close(self.fd)
                self.fd = None
            raise

    def _acquire(self):
        self.p.parent.mkdir(parents=True, exist_ok=True)
        self.fd = os.open(self.p, os.O_RDWR | os.O_CREAT, 0o644)
        if not self.wait or self.name == "journal":  # the journal's own lock is held for a line: never a row about itself
            try:
                fcntl.flock(self.fd, fcntl.LOCK_EX | (0 if self.wait else fcntl.LOCK_NB))
            except BlockingIOError:
                os.close(self.fd)  # a refused try keeps no descriptor (speed 3 retries every second)
                self.fd = None
                raise
        else:
            t0, said, limit = time.time(), False, WAIT_LIMIT.get()
            while True:
                try:
                    fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if limit is not None and time.time() - t0 >= limit:
                        holder = os.pread(self.fd, 200, 0).decode(errors="replace").strip() or "?"
                        os.close(self.fd)
                        self.fd = None
                        append("lock", state="gave-up", name=self.name, holder=holder, what=self.what, pid=os.getpid(), seconds=int(time.time() - t0),
                               detail=f"gave up on {self.name} held by {holder} after {limit:g} s")
                        raise TimeoutError(f"the {self.name} lock is held by {holder}: gave up after {limit:g} s")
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
        try:
            fcntl.flock(self.fd, fcntl.LOCK_UN)
        finally:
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


def auto_answer(alert_id: str, rule: str, action: str, detail: str) -> None:
    """An alert answered by a rule, not a person: one `alert-answer` row naming the rule, so the console lists it as resolved."""
    append("alert-answer", id=alert_id, action=action, ok=True, detail=f"rule {rule}: {detail}", rule=rule)


def session_progress(lane_id: str) -> float | None:
    """#8259: when the lane's session log last grew, as its `builder run` records it in the state's live/<lane>.json; None when no run has."""
    try:
        return float(json.loads((STATE / "live" / f"{lane_id}.json").read_text()).get("progress") or 0) or None
    except (OSError, ValueError, TypeError):
        return None
