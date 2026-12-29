"""#9172: a loop that stops ticking is restarted and paged by a supervisor outside it."""
from __future__ import annotations

import ast
import json
import plistlib
import time
from pathlib import Path

from fichero_builder import loop_watchdog as lw

NOW = time.mktime(time.strptime("2026-12-29T12:00:00", "%Y-%m-%dT%H:%M:%S"))


def _ts(ago_s: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(NOW - ago_s))


def _world(tmp_path, rows, procs=((500, 500, "python -m fichero_builder loop --root /r"), (501, 500, "claude -p"), (9, 9, "zsh"))):
    (tmp_path / "journal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    ev = {"killed": [], "started": 0, "pushes": [], "dumps": []}

    def start():
        ev["started"] += 1
        return 777

    act = lw.Actions(root="/r", state=tmp_path, procs=lambda: list(procs), alive=lambda p: p == 42,
                     killpg=ev["killed"].append, dump=lambda pid, to: ev["dumps"].append(pid), start=start, push=ev["pushes"].append)
    return act, ev


def _tick(ago): return {"ts": _ts(ago), "event": "loop", "state": "tick"}
def _restart(ago): return {"ts": _ts(ago), "event": "loop", "state": "restarted-by-watchdog"}
def _rows(tmp_path): return [json.loads(x) for x in (tmp_path / "journal.jsonl").read_text().splitlines()]


def test_a_tick_11_minutes_old_is_one_restart_one_row_one_push_and_a_tick_9_minutes_old_does_nothing(tmp_path):
    act, ev = _world(tmp_path, [_tick(660)])
    (tmp_path / "train.lock").write_text("41 train")  # dead holder: removed
    (tmp_path / "ladder.lock").write_text("42 ladder")  # live holder: stays
    assert lw.check(act, NOW) == "restarted"
    assert ev["dumps"] == [500] and ev["killed"] == [500] and ev["started"] == 1 and len(ev["pushes"]) == 1
    assert [r["state"] for r in _rows(tmp_path)].count("restarted-by-watchdog") == 1
    assert not (tmp_path / "train.lock").exists() and (tmp_path / "ladder.lock").exists()
    act2, ev2 = _world(tmp_path, [_tick(540)])
    assert lw.check(act2, NOW) == "ok" and ev2["started"] == 0 and ev2["pushes"] == [] and ev2["killed"] == []


def test_a_fourth_restart_inside_the_hour_pages_once_and_does_not_restart(tmp_path):
    act, ev = _world(tmp_path, [_tick(700), _restart(3000), _restart(2000), _restart(1000)])
    assert lw.check(act, NOW) == "gave-up"
    assert ev["started"] == 0 and ev["killed"] == [] and len(ev["pushes"]) == 1
    assert _rows(tmp_path)[-1]["state"] == "watchdog-gave-up"
    assert lw.check(act, NOW + 60) == "gave-up-quiet" and len(ev["pushes"]) == 1  # one page, not one a minute
    old, ev3 = _world(tmp_path, [_tick(700), _restart(5000), _restart(4000), _restart(3700)])  # all older than the hour: restarts again
    assert lw.check(old, NOW) == "restarted" and ev3["started"] == 1


def test_no_tick_at_all_after_a_reboot_starts_the_loop(tmp_path):
    act, ev = _world(tmp_path, [], procs=())
    assert lw.check(act, NOW) == "restarted" and ev["started"] == 1 and ev["killed"] == []


def test_the_supervisor_imports_nothing_of_the_queue_and_the_plist_runs_it_at_load_and_every_minute():
    src = Path(lw.__file__).read_text()
    mods = {n.module if isinstance(n, ast.ImportFrom) else a.name for n in ast.walk(ast.parse(src)) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in getattr(n, "names", [None])}
    assert not [m for m in mods if m and "fichero_builder" in m]
    plist = plistlib.loads((Path(lw.__file__).parents[1] / "launchd" / "local.builder.loop-watchdog.plist").read_bytes())
    assert plist["RunAtLoad"] is True and plist["StartInterval"] <= 120 and "loop_watchdog.py" in plist["ProgramArguments"][1]
