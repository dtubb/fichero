"""#9263: a step's lifetime ceiling. `rounds` and `fix_rounds` are cleared by a manager's answer; `attempts` is not: it counts every fix
round the step was ever sent, so a step cannot reopen full cycles without end. A repeated finding stops the retries at once."""
from __future__ import annotations

MAX: list = [6]  # [loop].max_attempts: fix rounds a step is sent in its whole life, across answers and restarts


def stop(s: dict, findings: str, same) -> tuple[str, str] | None:
    """(auto rule, alert text) when the step must not be sent another fix round: its attempts are spent, or `findings` name what the last fix
    round already named (`same` is queue.same_blocker); else None."""
    if s.get("attempts", 0) >= MAX[0]:
        return "attempts-spent-parks", f"attempts spent ({s['attempts']} of [loop].max_attempts)"
    if s.get("fix_findings") and same(s["fix_findings"][-1], findings):
        return "repeat-finding-escalates", "the same finding came back after a fix round"
    return None
