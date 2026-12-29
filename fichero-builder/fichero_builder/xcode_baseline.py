"""#8712 `perf-sweep.warnings.ratchet`: the Xcode warning baseline may only fall.

`since_guards` (check_tool) calls `rung` when the diff touches the baseline file: the baseline at the merge base is the `--was`, the one
at head the candidate, and `check_xcode_warning_ratchet.py --check-baseline` refuses a count the candidate raises, a kind it adds, or a
baseline the head deletes (which would leave the ratchet nothing to hold, so every count would pass). check_tool is imported inside
the functions: check_tool imports this module at its top."""
from __future__ import annotations

import tempfile
from pathlib import Path

RATCHET_BASELINE = "scripts/xcode_warning_baseline.json"


def due(repo, changed: list[str]) -> bool:
    """The ratchet's check runs when a repository is given and the diff touches the baseline file."""
    return repo is not None and RATCHET_BASELINE in changed


def rung(repo, since: str, head: str, cfg, changed: list[str], timeout_s: float = 300) -> list[dict]:
    """[] when the baseline is not touched, else the one result row of the check (a list, so since_guards appends it in one step)."""
    return [baseline_not_raised(repo, since, head, cfg, timeout_s)] if due(repo, changed) else []


def baseline_not_raised(repo, since: str, head: str, cfg, timeout_s: float = 120) -> dict:
    from fichero_builder import check_tool as ct  # the helpers of check_tool, imported here: check_tool imports this module

    old = ct._lines(repo, "show", f"{since}:{RATCHET_BASELINE}")
    new = ct._lines(repo, "show", f"{head}:{RATCHET_BASELINE}")
    if new is None:
        return {"name": "check_xcode_warning_ratchet", "ok": old is None, "exit_code": 0 if old is None else 1, "timed_out": False,
                "stdout_tail": "", "stderr_tail": "" if old is None else "xcode warning baseline REFUSED: the baseline was deleted"}
    with tempfile.TemporaryDirectory(prefix="ratchet-baseline-") as d:
        was, cand = Path(d) / "was.json", Path(d) / "new.json"
        was.write_text("\n".join(old or ["{}"]) + "\n", encoding="utf-8")
        cand.write_text("\n".join(new) + "\n", encoding="utf-8")
        return ct._run("check_xcode_warning_ratchet", [*ct._isolated(ct.RATCHET_SCRIPT, Path(repo), cfg), "--check-baseline", str(cand), "--was", str(was)],
                       Path(repo), timeout_s, cfg)
