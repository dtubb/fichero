"""#8721 local.reliable.silent-run-is-whole: a sent step on a runner-hosted lane is judged by its host's own session file, never by the
Pro's local tmux (a hosted session's window is on the runner). A silence the host cannot confirm alerts once and kills nothing."""
from __future__ import annotations

import shlex

from fichero_builder import check_tool, remote_lane as rl

ALERTED: dict = {}  # (lane, step) -> True once the unconfirmed-silence alert is raised; a step that is no longer sent drops out


def idle_s(lane: dict) -> float | None:
    """Seconds since the newest session file of the lane's tree on its runner was written, read on the runner's own clock;
    None when the host cannot say (no gate, no file, a failed ssh)."""
    host = lane["host"]
    try:
        slug = rl.runner_tree(lane["id"], rl._gate(check_tool._ssh, rl.CFG, host)).replace("/", "-")
    except OSError:
        return None
    pick = f'f=$(ls -t "$HOME"/.claude/projects/{shlex.quote(slug)}/*.jsonl 2>/dev/null | head -1); [ -n "$f" ]'
    r = rl._sh(check_tool._ssh, rl.lane_cfg(lane), host, f'{pick} && echo $(( $(date +%s) - $(stat -f %m "$f") ))', 30)
    out = r.stdout.decode().strip()
    return float(out) if not r.returncode and out.isdigit() else None


def verdict(lane: dict, silent_s: float) -> str:
    """'' unless the host says the lane's session has written nothing for `silent_s`: then the reason, which the loop kills the run for.
    An unconfirmed silence raises one alert for the sent step and returns ''."""
    from fichero_builder import queue  # queue imports this module: the alert is reached lazily
    step = next((s["step"] for s in lane["steps"] if s["state"] == "sent"), "")
    key = (lane["id"], step)
    idle = idle_s(lane)
    if idle is None:
        if key not in ALERTED:
            ALERTED[key] = True
            queue.alert(lane["id"], step, f"the silence of this step could not be confirmed on the host {lane['host']}: its session file is unreadable, so the run is not killed", "", [])
        return ""
    ALERTED.pop(key, None)
    if idle < silent_s:
        return ""
    why = f"the session on the host {lane['host']} has written nothing for {idle / 60:.0f} min"
    queue.alert(lane["id"], step, f"the run is silent and is killed: {why}", "", [])
    return why
