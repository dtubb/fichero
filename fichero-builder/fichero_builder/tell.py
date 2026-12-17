"""`builder tell <pane> <message>`: a message into a Claude Code pane, submitted (the tracked port of the manager's tell.sh,
2026-11-02). A message over 400 characters goes to a file under <state>/tells/ and the pane gets `Read <path>` (a long one
arrived as its last line only). It waits up to five minutes for someone's unsent draft to leave the input box, types the
text, presses Enter, and presses it again (up to three times) while the text still sits in the box."""
from __future__ import annotations

import re
import subprocess
import time
from collections.abc import Callable

from fichero_builder import journal

LONG = 400
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def _tmux(*a: str) -> subprocess.CompletedProcess:
    return subprocess.run(["tmux", *a], capture_output=True, text=True)


def input_unsent(capture: str, words: str = "") -> bool:
    """#8014: the pane's input line (the last ❯ line of an `-e` capture) holds an unsent message: a collapsed `[Pasted text ...]`, the
    first 40 characters of `words`, or any other non-empty draft that is not dim (a dim text is Claude Code's suggestion). One rule
    for `run._unsent`, `tell.send`, `deliver`, the nudge and the watchdog."""
    box = next((ln for ln in reversed(capture.splitlines()) if "❯" in ln), "")
    text = re.sub(r"[│|].*$", "", ANSI.sub("", box).split("❯", 1)[-1]).strip()
    if not text:
        return False
    return "[Pasted text" in text or (bool(words) and words[:40] in text) or "\x1b[2m" not in box


def deliver(tmux: Callable[..., str], target: str, text: str, sleep: Callable[[float], None] | None = None, settle: float = 0.5, wait: float = 2.0) -> bool:
    """The words literally, Enter as its own call (one send-keys with both loses the Enter), then Enter again (up to 3 times) while the
    input line still holds an unsent message. `tmux(*args)` returns stdout. True when the line was clear after an Enter."""
    sleep = sleep or time.sleep
    tmux("send-keys", "-t", target, "-l", text)
    sleep(settle)
    tmux("send-keys", "-t", target, "Enter")
    for _ in range(3):
        sleep(wait)
        if not input_unsent(tmux("capture-pane", "-e", "-p", "-t", target), text):
            return True
        tmux("send-keys", "-t", target, "Enter")
    return False


def send(pane: str, msg: str, sleep=time.sleep) -> tuple[int, str]:
    if pane not in _tmux("list-panes", "-a", "-F", "#{pane_id}").stdout.split():
        return 1, f"ERROR: no pane {pane}"
    if len(msg) > LONG:
        d = journal.STATE / "tells"
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"tell-{time.strftime('%Y%m%d-%H%M%S')}-{abs(hash(msg)) % 10 ** 6}.txt"
        f.write_text(msg + "\n")
        msg = f"Read {f}"
    def tmux(*a: str) -> str:
        return _tmux(*a).stdout

    for _ in range(60):  # an unsent draft (typed text, not a dim suggestion) is never typed into
        if not input_unsent(tmux("capture-pane", "-e", "-p", "-t", pane)):
            break
        sleep(5)
    if deliver(tmux, pane, msg, sleep, settle=1, wait=3):
        return 0, f"submitted to {pane}"
    return 0, f"WARNING: {pane} may not have submitted"


def main(a) -> int:
    rc, out = send(a.pane, " ".join(a.message))
    print(out)
    return rc
