"""dev-workflows.pool.machines-declare-capabilities (#6887): a `[machines]` entry that declares `role` says how much that Mac may run.
Entries without `role` (the measure machines) are not machines here and change nothing; with none, the router routes as before."""
from __future__ import annotations

import contextlib
import fcntl
import functools
import inspect
import json
import os
import shutil
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from itertools import zip_longest

from fichero_builder import journal

REQUIRED = ("cores", "ram_gb", "check_slots", "build_slots", "test_workers", "min_free_gb", "work_root", "checks_beside_build")
ROLES = ("runner", "land")


@dataclass(frozen=True)
class Machine:
    name: str
    role: str                 # "runner": checks and builds; "land": git, merges, the journal, the console (a check only when spare)
    cores: int
    ram_gb: int
    check_slots: int          # check rungs at once
    build_slots: int          # builds at once, each under its own lock
    test_workers: int         # pytest-xdist workers per check slot
    min_free_gb: float        # less free on its work disk: no new work
    work_root: str            # the full path of its work dir (on its external disk)
    checks_beside_build: int  # a build only while at most this many checks run; a check beside a build only under it
    ssh: str = ""             # the ssh host its [check].remote / build_remotes entries name (a runner's is required)
    sys_min_free_gb: float = 15.0  # a runner's system data volume (/System/Volumes/Data) under this: no new work, one alert
    spare: bool = False       # land only: a check may run here when every runner slot is busy and its load is low
    load_ceiling: float = 30.0  # land only: the 15-minute load over which the writers go down one (#9403, queue.follow_capacity)


def declared(doc: dict) -> tuple[Machine, ...]:
    """The machines of a parsed harness.toml: only `[machines]` entries with `role`. A missing key is an error, never a default.
    Once any entry declares a role, every runner host in [check].remote, build_remote(s) and night_build_remotes must be a runner's
    `ssh`, else ValueError."""
    out = []
    for name, e in (doc.get("machines") or {}).items():
        if not isinstance(e, dict) or "role" not in e:
            continue
        if e["role"] not in ROLES:
            raise ValueError(f"[machines].{name}: role {e['role']!r} is not one of {ROLES}")
        if missing := [k for k in (*REQUIRED, *(("ssh",) if e["role"] == "runner" else ())) if k not in e]:
            raise ValueError(f"[machines].{name}: missing {', '.join(missing)}")
        if bad := [k for k in ("check_slots", "build_slots", "checks_beside_build") if type(e[k]) is not int or e[k] < 0]:
            raise ValueError(f"[machines].{name}: {', '.join(bad)} must be a whole number, 0 or more")
        out.append(Machine(name=name, role=e["role"], ssh=e.get("ssh", ""), spare=bool(e.get("spare", False)), load_ceiling=float(e.get("load_ceiling", 30.0)), sys_min_free_gb=float(e.get("sys_min_free_gb", 15.0)), **{k: e[k] for k in REQUIRED}))
    if not out:
        return ()
    c = doc.get("check") or {}
    remote = c.get("remote", [])
    entries = [*([remote] if isinstance(remote, str) else remote), c.get("build_remote", ""), *c.get("build_remotes", ()),
               *c.get("night_build_remotes", ())]
    hosts = {m.ssh for m in out if m.role == "runner"}
    if stray := sorted({h for x in entries if x and x != "local" and (h := x.partition(":")[0]) not in hosts}):
        raise ValueError(f"[machines]: no runner declares the host(s) {stray} that [check] names")
    return tuple(out)


# dev-workflows.pool.one-heavy-per-machine: the heavy lock is per slot. A slot is a flock under the state dir,
# slots/MACHINE/KIND-I.lock; who decides takes slots/MACHINE/decide first, so a count never races a take.

def _slot(m: Machine, kind: str, i: int) -> str:
    return f"slots/{m.name}/{kind}-{i}"


def _held(name: str) -> bool:
    p = journal.STATE / f"{name}.lock"
    if not p.exists():
        return False
    fd = os.open(p, os.O_RDWR)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(fd, fcntl.LOCK_UN)
        return False
    except BlockingIOError:
        return True
    finally:
        os.close(fd)


def _slots(m: Machine, kind: str) -> int:
    return m.check_slots if kind == "check" else m.build_slots


def _running(m: Machine, kind: str) -> int:
    return sum(_held(_slot(m, kind, i)) for i in range(_slots(m, kind)))


def _room(m: Machine, kind: str) -> bool:
    checks, builds = _running(m, "check"), _running(m, "build")
    if kind == "build":
        return builds < m.build_slots and checks <= m.checks_beside_build
    return checks < m.check_slots and (not builds or checks < m.checks_beside_build)


def _decide(m: Machine):
    return journal.Lock(f"slots/{m.name}/decide", what="decide")


def running(m: Machine, kind: str) -> int:
    """The slots of `kind` ("check" or "build") held on `m` now."""
    with _decide(m):
        return _running(m, kind)


def room(m: Machine, kind: str) -> bool:
    """A take of `kind` on `m` would get a slot now: a free slot, a build only while at most checks_beside_build checks run, and a
    check beside a running build only while fewer than that run."""
    with _decide(m):
        return _room(m, kind)


def _waiting_dir():
    return journal.STATE / "slots" / "waiting"


@contextlib.contextmanager
def take(m: Machine, kind: str, what: str = "", train: bool = False, poll_s: float = 5.0):
    """Hold one `kind` slot on `m`, yielding its index. A step tries the slots from the top, so slot 0 is left for the train, which
    tries from 0. None free: one `slot-wait` row and a waiting file (`waiting()`) until a slot frees."""
    n = _slots(m, kind)
    order = range(n) if train else range(n - 1, -1, -1)
    lk, mark = None, None
    try:
        while lk is None:
            with _decide(m):
                if _room(m, kind):
                    for i in order:
                        with contextlib.suppress(BlockingIOError):
                            lk = journal.Lock(_slot(m, kind, i), wait=False, what=what).__enter__()
                            break
            if lk is None:
                if mark is None:
                    journal.append("slot-wait", machine=m.name, kind=kind, what=what)
                    mark = _waiting_dir() / f"{os.getpid()}-{threading.get_ident()}.json"
                    mark.parent.mkdir(parents=True, exist_ok=True)
                    mark.write_text(json.dumps({"what": what, "kind": kind, "machine": m.name, "since": time.time(), "pid": os.getpid()}))
                time.sleep(poll_s)
    finally:
        if mark is not None:
            mark.unlink(missing_ok=True)
    try:
        yield i
    finally:
        lk.__exit__(None, None, None)


def waiting() -> list[dict]:
    """What waits for a slot now ({what, kind, machine, since}); a dead process's file is dropped."""
    out = []
    for p in sorted(_waiting_dir().glob("*.json")) if _waiting_dir().is_dir() else ():
        try:
            w = json.loads(p.read_text())
            os.kill(int(w["pid"]), 0)
        except PermissionError:
            pass  # alive, another user's
        except (OSError, ValueError, KeyError):
            p.unlink(missing_ok=True)
            continue
        out.append(w)
    return out


# dev-workflows.pool.placement-and-fallback, local.throughput.this-mac-lands

SWAP_WINDOW_S = 300  # swap that grew over this window: the machine takes no new work


def _row(m: Machine, rows: dict, now: float) -> dict | None:
    from .check_tool import ROUTE_ROW_S  # the one freshness window of a runner row
    mine = [r for k, r in rows.items() if k.partition(":")[0] == m.ssh and now - r["at"] < ROUTE_ROW_S]
    return max(mine, key=lambda r: r["at"]) if mine else None


def _refused(m: Machine, row: dict | None, history, now: float) -> str:
    """Why `m` takes no new work now, or "". Load alone never refuses."""
    if row is None:
        from .check_tool import ROUTE_ROW_S
        return f"{m.name}: no runner row in the last {ROUTE_ROW_S // 60} min"
    if not row.get("reachable", True):
        return f"{m.name}: unreachable"
    if row.get("free_gb") is not None and row["free_gb"] < m.min_free_gb:
        return f"{m.name}: {row['free_gb']:g} GiB free, under {m.min_free_gb:g}"
    if row.get("free_sys_gb") is not None and row["free_sys_gb"] < m.sys_min_free_gb:
        return f"{m.name}: {row['free_sys_gb']:g} GiB free on the system volume, under {m.sys_min_free_gb:g}"
    swaps = sorted((r["at"], r.get("swap_mb") or 0.0) for r in history
                   if (r.get("host") or r.get("runner", "").partition(":")[0]) == m.ssh and now - r["at"] <= SWAP_WINDOW_S)
    if len(swaps) > 1 and swaps[-1][1] > swaps[0][1]:
        return f"{m.name}: swap grew {swaps[0][1]:g} to {swaps[-1][1]:g} MB in {SWAP_WINDOW_S // 60} min"
    return ""


def place(machines, rows: dict, kind: str, now: float, history=(), exclude=(), land_load: float | None = None):
    """(machine, why) for a `kind` rung: the admitted runner with room and the lowest running / declared slots, ties by load / cores
    of its row. A runner that declares no slots of the kind, or with no fresh row, unreachable, under min_free_gb or with swap grown over 5 min is skipped (named in why).
    No runner with room: a check goes to the land Mac only when it is `spare`, has room and `land_load` (its load PER CORE) is under
    0.7; else to the least busy admitted runner, where take() waits. No runner admitted: (None, the reasons). Never a build on the
    land Mac."""
    ms = list(machines)
    skipped, fit = [], []
    for m in ms:
        if m.role != "runner" or m.name in exclude:
            continue
        if not _slots(m, kind):  # take() would wait forever on it
            skipped.append(f"{m.name} declares no {kind} slots")
            continue
        row = _row(m, rows, now)
        if why := _refused(m, row, history, now):
            skipped.append(why)
            continue
        fit.append((running(m, kind) / max(1, _slots(m, kind)), row["load"] / max(1, row.get("cores") or m.cores), m.name, m))
    note = "; ".join(skipped)
    tail = f"; {note}" if note else ""
    if free := [f for f in fit if room(f[3], kind)]:
        busy, per_core, _, m = min(free, key=lambda f: f[:3])
        return m, f"least busy runner {m.name}: {busy:.0%} of its {kind} slots, {per_core:.2f} load a core{tail}"
    land = next((m for m in ms if m.role == "land"), None)
    if (kind == "check" and land is not None and land.spare and land.name not in exclude and land_load is not None and land_load < 0.7
            and room(land, kind)):
        return land, f"every runner slot busy; {land.name} is spare at {land_load:.2f} load a core{tail}"
    if fit:
        m = min(fit, key=lambda f: f[:3])[3]
        return m, f"every runner {kind} slot busy: waits on {m.name}{tail}"
    return None, note or "no runner declared in [machines]"


def _last(event: str) -> dict | None:
    rows = [r for r in journal.read_cached(markers=(f'"event": "{event}"'.encode(),)) if r.get("event") == event and (event != "capacity" or "macs" in r)]
    return rows[-1] if rows else None


CAPACITY_EVERY_S = 60


def capacity(machines, rows: dict, waiting_n: int, now: float, land_load: float | None) -> dict | None:
    """One `capacity` row a minute (None sooner): per Mac its check and build slots running / declared, load per core and free GB,
    and how many steps and proofs wait for a slot. The land Mac's load is `land_load` (its raw load average) over its cores."""
    if (last := _last("capacity")) and now - last.get("at", 0) < CAPACITY_EVERY_S:
        return None
    macs = {}
    for m in machines:
        if m.role == "land":
            per_core = None if land_load is None else land_load / max(1, m.cores)
            free = shutil.disk_usage(m.work_root).free / 2**30 if os.path.isdir(m.work_root) else None
        else:
            row = _row(m, rows, now) or {}
            per_core = row["load"] / max(1, row.get("cores") or m.cores) if "load" in row else None
            free = row.get("free_gb")
        macs[m.name] = {"check": running(m, "check"), "check_slots": m.check_slots, "build": running(m, "build"),
                        "build_slots": m.build_slots, "load_per_core": None if per_core is None else round(per_core, 2),
                        "free_gb": None if free is None else round(free, 1)}
    return journal.append("capacity", at=now, waiting=waiting_n, macs=macs)


def capacity_line(rows) -> str:
    """The status text's line from the latest `capacity` row: `imac 1/5+0/2 ...` (checks+builds running / declared); "" when none."""
    last = next((r for r in reversed(rows) if r.get("event") == "capacity" and "macs" in r), None)  # the writers' capacity rows carry none
    if last is None:
        return ""
    macs = ", ".join(f"{n} {v['check']}/{v['check_slots']}+{v['build']}/{v['build_slots']}" for n, v in last["macs"].items())
    return f"slots (checks+builds): {macs}; {last['waiting']} waiting"


IDLE_WAIT_S = 600  # local.throughput.idle-while-waiting-is-a-row: a wait this long while a runner is under half its slots


def idle_while_waiting(machines, waiting: list, now: float) -> dict | None:
    """One `idle-while-waiting` row per IDLE_WAIT_S when something ({what, since, why}) has waited that long for a slot while a
    runner runs under half its check slots: it names what waited, the idle runners and why nothing was placed. None otherwise."""
    long = [w for w in waiting if now - w["since"] >= IDLE_WAIT_S]
    idle = sorted(m.name for m in machines if m.role == "runner" and running(m, "check") < m.check_slots / 2)
    if not long or not idle or ((last := _last("idle-while-waiting")) and now - last.get("at", 0) < IDLE_WAIT_S):
        return None
    return journal.append("idle-while-waiting", at=now, idle=idle,
                          waited="; ".join(f"{w['what']} {int(now - w['since']) // 60} min" for w in long),
                          why="; ".join(dict.fromkeys(w.get("why") or "no reason recorded" for w in long)))


def eligible(cfg, names: tuple, rows: dict) -> tuple:
    """`names` without the runners whose row in `rows` (check_tool._runner_rows: the fresh ones) does not fit a heavy run
    (check_tool.runner_unfit): the router's own test, applied to the fallback order too (#8091: the iMac at load 86-106 kept taking
    runs the router had refused). A runner with no fresh row stays: unknown is not unfit."""
    from . import check_tool
    return tuple(x for x in names if not ((r := rows.get(x)) is not None and check_tool.runner_unfit(r, cfg)))


def interleave(entries: tuple) -> tuple:
    """local.flow.ring-interleave (#8288): `entries` (runner `host:dir` names) dealt round-robin by host, each host's own order kept, hosts in first-seen
    order, so the ladder slots (slot i starts on entry i mod n) span the machines before any one machine's second directory is used."""
    by_host: dict[str, list[str]] = {}
    for e in entries:
        by_host.setdefault(e.partition(":")[0], []).append(e)
    return tuple(x for row in zip_longest(*by_host.values()) for x in row if x is not None)


_RESERVED: dict = {}  # runner -> heavy dispatches in flight that picked it (#8288: no atomic reservation between the pick and the run)
_RESERVE_LOCK = threading.Lock()
_picks = threading.local()


def reserve(choose: Callable, busy=()) -> str:
    """local.flow.atomic-reserve (#8288): `choose(busy)` (the router) is called under one lock with `busy` plus every runner another
    in-flight run already picked, and its pick is recorded before the lock is released, so simultaneous requests get distinct runners
    while distinct ones are eligible. The reservation is dropped when the `reserved` run ends."""
    with _RESERVE_LOCK:
        pick = choose(set(busy) | set(_RESERVED))
        if pick and (mine := getattr(_picks, "mine", None)) is not None:
            _RESERVED[pick] = _RESERVED.get(pick, 0) + 1
            mine.append(pick)
    return pick


def reserved(run: Callable) -> Callable:
    """Decorates check_tool._run: the runners `reserve` picked during the call are released when it returns or raises."""
    @functools.wraps(run)
    def wrapped(*a, **k):
        prev, _picks.mine = getattr(_picks, "mine", None), (mine := [])
        try:
            return run(*a, **k)
        finally:
            with _RESERVE_LOCK:
                for r in mine:
                    _RESERVED[r] -= 1
                    if not _RESERVED[r]:
                        del _RESERVED[r]
            _picks.mine = prev
    return wrapped


def dispatched(run: Callable) -> Callable:
    """check_tool._run's decorators: the reservation spans the run, and the run's `pytest-run` row is written inside it."""
    return reserved(pytest_row(run))


def pytest_row(run: Callable) -> Callable:
    """Decorates check_tool._run: an engine pytest run (`remote`) writes one `check` row `pytest-run` with host, gate dir, backend
    (`ssh`, `local`, or `none` when nothing ran it) and outcome (#8091: a remote run left no row naming where it ran)."""
    sig = inspect.signature(run)

    @functools.wraps(run)
    def wrapped(*a, **k) -> dict:
        res = run(*a, **k)
        bound = sig.bind(*a, **k)
        bound.apply_defaults()
        if bound.arguments["remote"]:
            ssh, none = bool(res.get("remote")), bool(res.get("not_run")) and not res.get("remote")  # a not-run row names no host it never reached
            runner = res.get("runner") or "" if ssh else ""
            journal.append("check", state="pytest-run", rung=bound.arguments["name"], host=runner.partition(":")[0] if ssh else ("" if none else "here"),
                           gate=runner.partition(":")[2], backend="ssh" if ssh else ("none" if none else "local"), ok=bool(res.get("ok")),
                           exit_code=res.get("exit_code"), not_run=bool(res.get("not_run")), lock_wait_s=res.get("lock_wait_s") or 0,
                           **{k: (res.get("placement") or {}).get(k) for k in ("proposed", "tried", "refused")})  # #8288: where the router proposed it, the runners tried and the ones refused
        return res
    return wrapped


IDLE_PER_CORE = 0.25  # local.runners.spread-by-load: a runner under this load per core is idle: the given order stands among the idle


FIT_WAIT_S, FIT_POLL_S = 1800.0, 30.0  # #8487: how long a train rung that every runner refuses waits for one to fit, and how often it looks
def retry_runner(cfg, skip=frozenset(), gui: bool = False) -> str:
    """#8722 (local.reliable.retry-only-on-a-fit-runner): the runner for one retry, "" when none. A candidate is taken only when
    check_tool.refusal (the one fit predicate: marked down, runner_unfit, and for `gui` an unlocked console) does not refuse it; a
    runner with no row yet is not refused. Candidates: the build runners, the check runners, build_remote. Skipped runners are out."""
    from . import check_tool
    hosts, rows, now = check_tool._build_hosts(cfg), check_tool._runner_rows(), time.time()
    ok = {h for h in (*cfg.build_remotes, *cfg.night_build_remotes, *check_tool._runners(cfg), cfg.build_remote)
          if h not in skip and not check_tool.refusal(cfg, h, rows, now, gui, need_row=False)}
    if len(hosts) > 1:  # [check].build_remotes: the first runner of the list that is not build_remote (a routed one may be second)
        return next((h for h in hosts if h != cfg.build_remote and h in ok), "")
    if cfg.build_remotes or cfg.night_build_remotes:  # 2026-12-07: a listed runner retries where it is, never on a check runner the list left out
        return cfg.build_remote if cfg.build_remote in ok else ""
    return next((r for r in check_tool._runners(cfg) if r != cfg.build_remote and r in ok), cfg.build_remote if not skip and cfg.build_remote in ok else "")


_sleep = time.sleep


def wait_fit(cfg, names: tuple) -> tuple[str, str]:
    """#8487: (the first of `names` fit for a heavy run, "") once one is, re-reading the runner rows every FIT_POLL_S; ("", why each
    was refused) once FIT_WAIT_S or the train's deadline (check_tool.TRAIN_LIMIT.at) would pass. For a train rung no runner was even
    tried for: 7 of 23 lost app trains on 12-22/12-23 ended `no check runner answered` seconds in, the only live Mac loaded by the
    train's own Swift run."""
    from . import check_tool
    end = min(time.time() + FIT_WAIT_S, getattr(check_tool.TRAIN_LIMIT, "at", None) or float("inf"))
    while True:
        rows, fresh, now = check_tool.runner_rows(), check_tool._runner_rows(), time.time()
        why = {x: check_tool.refusal(cfg, x, rows, now, need_row=False) or (check_tool.runner_unfit(fresh[x], cfg, now) if x in fresh else "") for x in names}
        if fit := next((x for x, w in why.items() if not w), ""):
            return fit, ""
        if time.time() + FIT_POLL_S > end:
            return "", "; ".join(f"{x}: {w}" for x, w in why.items())
        _sleep(FIT_POLL_S)
