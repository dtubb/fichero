"""`builder tell <pane> <message>`: a message into a Claude Code pane, submitted (the tracked port of the manager's tell.sh,
2026-11-02). A message over 400 characters goes to a file under <state>/tells/ and the pane gets `Read <path>` (a long one
arrived as its last line only). It waits up to five minutes for someone's unsent draft to leave the input box, types the
text, presses Enter, and presses it again (up to three times) while the text still sits in the box."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
import time
from collections.abc import Callable

from fichero_builder import journal

LONG = 400
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def _tmux(*a: str) -> subprocess.CompletedProcess:
    return subprocess.run(["tmux", *a], capture_output=True, text=True)


def _input_line(capture: str) -> tuple[str, str]:
    """(the pane's last ❯ line, its text after the ❯ with the box edge cut off)."""
    box = next((ln for ln in reversed(capture.splitlines()) if "❯" in ln), "")
    return box, re.sub(r"[│|].*$", "", ANSI.sub("", box).split("❯", 1)[-1]).strip()


def awaiting_enter(capture: str, words: str = "") -> bool:
    """#8014: the input line (the last ❯ line of an `-e` capture) holds a collapsed `[Pasted text ...]` or the first 40 characters of
    `words`: a message waiting for Enter. Other text (a `❯ 1. Yes` menu) is not, so Enter is never pressed on it."""
    _, text = _input_line(capture)
    return "[Pasted text" in text or (bool(words) and words[:40] in text)


def input_unsent(capture: str, words: str = "") -> bool:
    """#8014: the input line holds an unsent message (`awaiting_enter`) or any other non-empty draft that is not dim (a dim text is
    Claude Code's suggestion). For "do not type into this" (`tell.send`) and the idle check; never a reason to press Enter."""
    box, text = _input_line(capture)
    return bool(text) and (awaiting_enter(capture, words) or "\x1b[2m" not in box)


def stuck_after_turn(capture: str) -> bool:
    """#8092: the pane is idle (no spinner, `esc to interrupt` absent) with typed text in its input line that is not a numbered choice
    (`❯ 1. Yes`): messages typed after a turn ended and never submitted. Enter is the right key for it; while a turn runs the box holds
    queued input on purpose, and a menu's selected option is never submitted this way."""
    return "esc to interrupt" not in capture and input_unsent(capture) and not re.match(r"\d+\.\s", _input_line(capture)[1])


def deliver(tmux: Callable[..., str], target: str, text: str, sleep: Callable[[float], None] | None = None, settle: float = 0.5, wait: float = 2.0) -> bool:
    """The words literally, Enter as its own call (one send-keys with both loses the Enter), then Enter again (up to 3 times) while the
    input line still holds an unsent message. `tmux(*args)` returns stdout. True when the line was clear after an Enter."""
    sleep = sleep or time.sleep
    tmux("send-keys", "-t", target, "-l", text)
    sleep(settle)
    tmux("send-keys", "-t", target, "Enter")
    for _ in range(3):
        sleep(wait)
        if not awaiting_enter(tmux("capture-pane", "-e", "-p", "-t", target), text):
            return True
        tmux("send-keys", "-t", target, "Enter")
    return False


def current_address(task: str) -> dict | None:
    """dev-workflows.run.worker-address: the newest `worker` row of the task in the journal is its current generation's address.
    A row with no pane or generation (an older row) is an error naming the row, never a KeyError."""
    rows = journal.read_cached(markers=(b'"event": "worker"',), keep=lambda r: r.get("event") == "worker", cap=journal.KEY_CAP)
    mine = [r for r in rows if r.get("task") == task]
    if not mine:
        return None
    if "pane" not in mine[-1] or "generation" not in mine[-1]:
        raise ValueError(f"the newest worker row of {task} has no pane or generation: {sorted(mine[-1])}")
    return {"pane": mine[-1]["pane"], "generation": mine[-1]["generation"]}


def send(pane: str, msg: str, sleep=time.sleep, feed: str | None = None, task: str | None = None, generation: int | None = None) -> tuple[int, str]:
    if task is not None:  # a message to a stale generation is refused naming the current one
        try:
            cur = current_address(task)
        except ValueError as e:
            return 1, f"ERROR: {e}"
        if cur is None:
            return 1, f"ERROR: no worker registered for {task}"
        if (pane, generation) != (cur["pane"], cur["generation"]):
            return 1, f"ERROR: {pane} (generation {generation}) is stale: {task} is at {cur['pane']}, generation {cur['generation']}"
    if pane not in _tmux("list-panes", "-a", "-F", "#{pane_id}").stdout.split():
        return 1, f"ERROR: no pane {pane}"
    if len(msg) > LONG:
        d = Path(feed) if feed and Path(feed).is_dir() else journal.STATE / "tells"  # #8105: a jailed worker reads only its inbox
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"tell-{time.strftime('%Y%m%d-%H%M%S')}-{abs(hash(msg)) % 10 ** 6}.txt"
        f.write_text(msg + "\n")
        f.chmod(0o644)
        msg = f"Read {f}"
    def tmux(*a: str) -> str:
        return _tmux(*a).stdout

    for _ in range(60):  # an unsent draft (typed text, not a dim suggestion) is never typed into
        if not input_unsent(tmux("capture-pane", "-e", "-p", "-t", pane)):
            break
        sleep(5)
    if deliver(tmux, pane, msg, sleep, settle=1, wait=3):
        return 0, f"submitted to {pane}"
    why = "the text still sat in the input line after three Enters"
    journal.append("tell", pane=pane, state="undelivered", detail=why)  # local.flow.tell-fails-loudly: one row naming the pane and the reason
    return 1, f"ERROR: {pane} did not submit: {why}"


def main(a) -> int:
    if (a.task is None) != (a.generation is None):
        print("ERROR: --task and --generation go together")
        return 2
    rc, out = send(a.pane, " ".join(a.message), task=a.task, generation=a.generation)
    print(out)
    return rc
