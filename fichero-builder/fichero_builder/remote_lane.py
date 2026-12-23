"""local.run.workers-on-a-runner (#7196): a lane's worker session runs on a check runner (the iMac first) over ssh, so the Pro is not the limit.

The runner makes the worker's tree and the pinned copy's tree from its own clone (runner_prep: the Pro sends only missing commits), the
runner's own `harness_start.py` opens the tmux window AS the worker account there (`[loop].remote_user`; its own jail rules, its own home),
and the Pro's `builder run` watcher drives it through `run.remote_procs`: liveness, stop, tell, the session file and the head, all over ssh.
When the worker's head moves it is fetched back into the lane's tree on the Pro, so the check, review and train paths are unchanged.

Never starts a session on a runner whose load is over its cores or that holds its heavy lock, nor past `[loop].remote_lanes` lanes on it;
an unreachable runner puts the lane back on the Pro with a journal row. ponytail: `session_output`'s pane capture still reads the Pro's
tmux, and `setup_commands` is text for the owner, run by nothing here."""
from __future__ import annotations

import shlex
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from fichero_builder import check_tool, journal, runner_prep, session

SHELLS = {"zsh", "bash", "sh", "fish", "login"}  # the one list: queue.SHELLS is this
LIST_WINDOWS = "tmux list-windows -a -F '#{window_id}\t#{window_name}\t#{pane_current_command}'"


@dataclass
class Cfg:
    host: str = ""                 # [loop].host: the runner every lane uses unless the lane names its own
    remote_lanes: int = 4          # at most this many lanes on one runner
    gate: str = "~/fichero-gate"   # the runner's gate dir (its clone is <gate>/repo, as runner_prep makes trees)
    user: str = ""                 # the worker account on the runner: the ssh target is user@host
    python: str = "python3"        # the runner's interpreter for harness_start.py
    check: check_tool.Config = field(default_factory=check_tool.Config)  # [check]: the fitness limits a runner must meet (runner_max_load, memory, disk, swap)


def load(rules: dict, check: check_tool.Config | None = None) -> Cfg:
    t = rules.get("loop", {})
    return Cfg(host=t.get("host", ""), remote_lanes=int(t.get("remote_lanes", 4)), gate=t.get("remote_gate", "~/fichero-gate"),
               user=t.get("remote_user", ""), python=t.get("remote_python", "python3"), check=check or check_tool.Config())


def lane_cfg(lane: dict) -> Cfg:
    """The ssh account of a lane that runs on a host, from the lane itself (`remote_user`, set when it started), so a reader needs no loop global."""
    return Cfg(host=lane["host"], user=lane.get("remote_user", ""))


CFG = Cfg()  # the running loop's: queue.real_procs sets it, session_live/stop of a host lane read it


def host_of(cfg: Cfg, lane: dict) -> str:
    return lane.get("host") or cfg.host


def target(cfg: Cfg, host: str) -> str:
    return f"{cfg.user}@{host}" if cfg.user else host


def _sh(ssh, cfg: Cfg, host: str, script: str, timeout_s: float = 60, stdin=None):
    return ssh(target(cfg, host), script, timeout_s, stdin)


def _gate(ssh, cfg: Cfg, host: str) -> str:
    """The runner's absolute gate dir (runner_prep shell-quotes paths, so a `~` is resolved here first)."""
    if not cfg.gate.startswith("~"):
        return cfg.gate
    r = _sh(ssh, cfg, host, "echo $HOME", 30)
    if r.returncode or not r.stdout.strip():
        raise OSError(f"{host}: no home: {r.stderr.decode(errors='replace').strip()[-200:]}")
    return r.stdout.decode().strip() + cfg.gate[1:]


_LOCK = ("import fcntl,sys\nf=open(sys.argv[1],'a')\ntry:\n fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);print('free')\n"
         "except OSError:\n print('held')")


def unfit(ssh, cfg: Cfg, host: str) -> str:
    """'' when a session may start on `host`, else why not: the check path's own runner rules (check_tool.probe_runner + runner_unfit: load per
    core against [check].runner_max_load, free memory, disk, /tmp, swap) and, one ssh more, whether the runner's heavy lock is held."""
    row = check_tool.probe_runner(f"{target(cfg, host)}:{cfg.gate}", max_load=cfg.check.runner_max_load)
    if why := check_tool.runner_unfit(row, cfg.check):
        return why
    gate = cfg.gate if cfg.gate.startswith("/") else '"$HOME"' + cfg.gate[1:]
    r = _sh(ssh, cfg, host, f"python3 -c {shlex.quote(_LOCK)} {gate}/heavy.lock", 30)
    if r.returncode:
        return f"unreachable: {(r.stderr.decode(errors='replace').strip() or 'no answer')[-200:]}"
    return "" if r.stdout.decode().strip() == "free" else "runs a heavy rung (its lock is held)"


def pick(ssh, cfg: Cfg, lane: dict, lanes: list, step: str = "") -> str:
    """The host a lane's new session starts on, or '' (the Pro): no host named, the runner full, busy or unreachable. A refusal is a
    journal row, never a start on a busy runner."""
    host = host_of(cfg, lane)
    if not host:
        return ""
    others = sum(1 for x in lanes if x.get("host") == host and x["id"] != lane["id"])
    if others >= cfg.remote_lanes:
        journal.append("queue", lane=lane["id"], step=step, state="remote-lane-held", detail=f"{host} already runs {others} lanes ([loop].remote_lanes = {cfg.remote_lanes}): this one starts on the Pro")
        return ""
    if why := unfit(ssh, cfg, host):
        journal.append("queue", lane=lane["id"], step=step, state="remote-lane-fallback" if why.startswith("unreachable") else "remote-lane-held",
                       detail=f"{host}: {why}: this lane starts on the Pro")
        return ""
    return host


def _sha(d) -> str:
    return subprocess.run(["git", "-C", str(d), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def runner_tree(name: str, gate: str) -> str:
    return f"{gate}/wt-{name}"


def start(ssh, cfg: Cfg, host: str, worktree, pinned, brief_text: str, name: str, model: str, session_name: str, branch: str, origin: str) -> str:
    """The lane's session on `host`: its tree and the pinned copy's made there from the runner's clone, the brief sent, the runner's own
    harness_start.py run as the worker account. The pane id; OSError with the runner's words when any step fails."""
    gate = _gate(ssh, cfg, host)
    wt, pin, bf, tgt, q = runner_tree(name, gate), f"{gate}/pin-{name}", f"{gate}/brief-{name}.txt", target(cfg, host), shlex.quote
    for d in (wt, pin):
        runner_prep.drop(ssh, tgt, d)
    runner_prep.prepare(ssh, tgt, wt, runner_prep.TreeSpec(repo=str(worktree), sha=_sha(worktree)))
    runner_prep.prepare(ssh, tgt, pin, runner_prep.TreeSpec(repo=str(pinned), sha=_sha(pinned)))
    add_origin = f"{{ git remote get-url origin >/dev/null 2>&1 || git remote add origin {q(origin)}; }} && " if origin else ""
    r = _sh(ssh, cfg, host, f"cd {q(wt)} && git checkout -q -b {q(branch)} && {add_origin}cat > {q(bf)}", 120, brief_text.encode())  # a lane's branch, not a detached head
    if r.returncode:
        raise OSError(f"{host}: tree or brief not ready: {r.stderr.decode(errors='replace').strip()[-300:]}")
    py = f"{q(pin)}/fichero-builder"
    r = _sh(ssh, cfg, host, f"cd {q(pin)} && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH={py} {q(cfg.python)} {py}/fichero_builder/scripts/harness_start.py --root {q(pin)} "
                            f"--worktree {q(wt)} --brief {q(bf)} --name {q(name)} --model {q(model)} --session {q(session_name)}", 300)
    if r.returncode:
        raise OSError(f"{host}: {r.stderr.decode(errors='replace').strip()[-400:] or 'harness_start failed'}")
    return r.stdout.decode().strip()


def alive(ssh, cfg: Cfg, host: str, pane: str) -> bool:
    """Is the pane there? A failed ssh is not a death (a network blip must not end a session): it reads as alive."""
    r = _sh(ssh, cfg, host, "tmux list-panes -a -F '#{pane_id}'", 30)
    return True if r.returncode else pane in r.stdout.decode().split()


def stop(ssh, cfg: Cfg, host: str, pane: str) -> None:
    """Close the whole window of `pane` (a window id or a pane id), as the local stop does."""
    _sh(ssh, cfg, host, f"tmux kill-window -t {shlex.quote(pane)}", 30)


def tell(ssh, cfg: Cfg, host: str, pane: str, words: str) -> None:
    """Into the pane: the words literally, then Enter as its own call (one send-keys with both loses the Enter; run._tell)."""
    p = shlex.quote(pane)
    _sh(ssh, cfg, host, f"tmux send-keys -t {p} -l {shlex.quote(words)} && sleep 0.5 && tmux send-keys -t {p} Enter", 60)


def windows(ssh, cfg: Cfg, host: str, name: str) -> list:
    """(window id, current command) of the windows named `name` on the runner's tmux; [] on any failure."""
    r = _sh(ssh, cfg, host, LIST_WINDOWS, 30)
    rows = [ln.split("\t") for ln in r.stdout.decode().splitlines()] if not r.returncode else []
    return [(x[0], x[2]) for x in rows if len(x) > 2 and x[1] == name]


def running(listing: str, name: str) -> bool:
    """Does a `LIST_WINDOWS` listing hold a window named `name` that runs more than a shell?"""
    rows = [ln.split("\t") for ln in listing.splitlines()]
    return any(len(x) > 2 and x[1] == name and x[2] and x[2].lstrip("-") not in SHELLS for x in rows)


def session_live(ssh, cfg: Cfg, host: str, name: str):
    """True: a window named for the lane runs more than a shell; False: none does; None: the runner could not be read."""
    r = _sh(ssh, cfg, host, LIST_WINDOWS, 30)
    if r.returncode or not r.stdout.strip():
        return None
    return running(r.stdout.decode(), name)


def read(ssh, cfg: Cfg, host: str, rdir: str, seen: dict | None = None) -> dict | None:
    """The newest session file of the runner tree, parsed as run.real_procs's read does; None before the first turn or when unreadable.
    `seen` (the caller's dict) remembers the file's path, size and mtime with its parse: a file that did not change is not copied again."""
    slug = str(rdir).replace("/", "-")
    pick = f'f=$(ls -t "$HOME"/.claude/projects/{shlex.quote(slug)}/*.jsonl 2>/dev/null | head -1); [ -n "$f" ]'
    if seen is not None:
        r = _sh(ssh, cfg, host, f"{pick} && stat -f '%N %z %m' \"$f\"", 30)
        key = r.stdout.decode().strip()
        if r.returncode or not key:
            return None
        if seen.get("key") == key:
            return seen["parsed"]
    r = _sh(ssh, cfg, host, f'{pick} && cat "$f"', 60)
    if r.returncode or not r.stdout.strip():
        return None
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "s.jsonl").write_bytes(r.stdout)
        parsed = session.parse_session(Path(d) / "s.jsonl")
    if seen is not None:
        seen.update(key=key, parsed=parsed)
    return parsed


def fetch_back(worktree: str, url: str) -> str:
    """The runner tree's HEAD (`url`: `user@host:<tree>`) fetched into the lane's tree on the Pro, which is moved to it when it differs
    (the worker rebases, so a fast-forward is not enough; nothing else writes that tree while the session runs there). '' or why not."""
    f = subprocess.run(["git", "-C", worktree, "fetch", "-q", url, "HEAD"], capture_output=True, text=True)
    if f.returncode:
        return f.stderr.strip()[-300:] or "fetch failed"
    head = subprocess.run(["git", "-C", worktree, "rev-parse", "FETCH_HEAD"], capture_output=True, text=True).stdout.strip()
    if head and head != _sha(worktree):
        r = subprocess.run(["git", "-C", worktree, "reset", "-q", "--hard", head], capture_output=True, text=True)
        return r.stderr.strip()[-300:] if r.returncode else ""
    return ""


def setup_commands(cfg: Cfg, host: str) -> list[str]:
    """What the owner runs by hand to make `host` ready (never run by this code)."""
    u, g = cfg.user or "<worker>", cfg.gate
    return [f"# on {host}, as an admin:",
            f"sudo sysadminctl -addUser {u} -password - -home /Users/{u}",
            f"sudo -u {u} -H sh -c 'mkdir -p {g} && git clone -q <the public origin url> {g}/repo'",
            f"sudo -u {u} -H brew install tmux  # or install tmux system-wide; and `claude` for {u} (the worker's own install)",
            f"sudo -u {u} -H claude setup-token  # save the token as <workroot>/.claude-token, mode 600; the runner's harness.toml [jail] names {u}",
            "# on the Pro, as the jail user that runs `builder run`:",
            f"ssh-copy-id {u}@{host}  # key-based ssh with BatchMode must work",
            f"# then in harness.toml: [loop] host = \"{host}\", remote_user = \"{u}\", remote_lanes = 1"]


WINDOWS: dict = {}  # a tick sets "on" and the listings fill in; outside a tick it is empty and nothing is cached


def cached_listing(user: str, read) -> str:
    """One `tmux list-windows` for every sent lane of a tick (#8256); outside a tick every call reads."""
    if user in WINDOWS:
        return WINDOWS[user]
    out = read()
    if WINDOWS.get("on"):
        WINDOWS[user] = out
    return out
