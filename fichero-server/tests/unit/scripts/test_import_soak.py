"""`fichero-server/tools/import_soak.py` (`importer.scale.five-thousand-pages-budget`, #6864): its budget, its verdict and its two-kill loop with a
fake engine. No engine, no network."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[3] / "tools" / "import_soak.py"
_SPEC = importlib.util.spec_from_file_location("import_soak", _SCRIPT)
assert _SPEC and _SPEC.loader
im = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = im
_SPEC.loader.exec_module(im)  # type: ignore[attr-defined]


def _s(t, status, processed, thumbs, rss=500.0):
    return {"t": t, "import_status": status, "processed": processed, "thumbnails": thumbs, "rss_mb": rss}


GOOD = [_s(0, "running", 0, 0), _s(10, "running", 250, 0), _s(30, "completed", 500, 3), _s(100, "completed", 500, 500)]


def _judge(samples=GOOD, **kw):
    args = {"rows_after_kill": 200, "rows_final": 500, "disk_mb": 50.0} | kw
    return im.judge(samples, 500, **args)


def test_the_budget_scales_the_5000_page_figures_but_not_the_first_thumbnail_or_memory():
    b = im.budget(500)
    assert b["rows_seconds"] == 30.0 and b["all_thumbnails_seconds"] == 120.0 and b["disk_mb"] == 102.4
    assert b["first_thumbnail_seconds"] == 60.0 and b["rss_mb"] == 1536.0


def test_a_run_inside_the_budget_is_ok():
    v = _judge()
    assert v["ok"] and v["reds"] == []


def test_slow_rows_slow_thumbnails_and_a_late_first_thumbnail_are_red():
    slow = [_s(0, "running", 0, 0), _s(90, "completed", 500, 0), _s(200, "completed", 500, 1), _s(400, "completed", 500, 500)]
    reds = " | ".join(_judge(slow)["reds"])
    assert "all rows took 90 s" in reds and "first thumbnail took 200 s" in reds and "every thumbnail took 400 s" in reds


def test_the_time_the_engine_was_down_is_not_counted():
    slow = [_s(0, "running", 0, 0), _s(80, "completed", 500, 3), _s(150, "completed", 500, 500)]
    assert not _judge(slow)["ok"]
    assert _judge(slow, down=[(10.0, 60.0)])["ok"]


def test_down_time_after_a_milestone_is_not_taken_off_it():
    late = [_s(0, "running", 0, 0), _s(20, "completed", 500, 0), _s(100, "completed", 500, 3), _s(110, "completed", 500, 500)]
    assert any("first thumbnail took 100 s" in r for r in _judge(late, down=[(105.0, 45.0)])["reds"])
    assert not any("first thumbnail" in r for r in _judge(late, down=[(50.0, 45.0)])["reds"])


def test_memory_disk_and_lost_or_doubled_rows_are_red():
    v = _judge([*GOOD[:3], _s(100, "completed", 500, 500, rss=2000.0)], disk_mb=500.0, rows_final=499)
    reds = " | ".join(v["reds"])
    assert "over the 1536 MB bound" in reds and "grew 500.0 MB" in reds and "pages were lost" in reds
    assert "imported twice" in " | ".join(_judge(rows_final=501)["reds"])


def test_rows_that_fall_after_the_import_kill_are_lost_rows():
    assert any("rows were lost" in r for r in _judge(rows_after_kill=510, rows_final=500)["reds"])


def test_a_thumbnail_count_that_falls_a_stall_and_a_never_finished_import_are_red():
    fell = [*GOOD[:3], _s(60, "completed", 500, 2), _s(100, "completed", 500, 500)]
    assert any("fell from 3 to 2" in r for r in _judge(fell)["reds"])
    assert any("stopped moving" in r for r in _judge(stalled=True)["reds"])
    assert any("never completed" in r for r in _judge([_s(0, "running", 0, 0)])["reds"])


def test_row_count_reads_a_list_or_an_object_holding_one_and_refuses_anything_else():
    assert im.row_count([{}, {}]) == 2 and im.row_count({"items": [{}]}) == 1 and im.row_count({"documents": []}) == 0
    try:
        im.row_count({"total": 3})
    except RuntimeError:
        return
    raise AssertionError("an answer with no list of rows was counted")


class FakeEngine:
    """Imports 100 files per reading, then makes 100 thumbnails per reading; every kill and restart is logged."""

    def __init__(self):
        self.processed, self.thumbs, self.log, self.n = 0, 0, [], 0

    def drop(self, folder):
        self.log.append("drop")
        return f"t{len(self.log)}"

    def import_status(self, task):
        self.n += 1
        if self.processed < 500:
            self.processed = min(500, self.processed + 100)
        elif self.thumbs < 500:
            self.thumbs += 100
        return {"status": "completed" if self.processed >= 500 else "running", "processed": self.processed}

    def thumbnails(self):
        return self.thumbs

    def rss_mb(self):
        return 400.0

    def rows(self):
        return self.processed

    def kill(self):
        self.log.append("kill")

    def start(self):
        self.log.append("start")

    def resume_held(self):
        self.log.append("resume")


def test_the_loop_kills_once_mid_import_and_once_mid_thumbnails_and_drops_the_folder_again_after_the_first():
    eng, now = FakeEngine(), [0.0]

    def clock():
        return now[0]

    def sleep(sec):
        now[0] += sec

    got = im.run(eng, Path("/x"), 500, kill_import_at=200, kill_thumbs_at=200, every=1.0, hours=1.0, clock=clock, sleep=sleep)
    assert eng.log == ["drop", "kill", "start", "resume", "drop", "kill", "start", "resume"]
    assert [at for at, _ in got["down"]] == sorted(at for at, _ in got["down"]) and len(got["down"]) == 2
    assert got["rows_after_kill"] == 200 and not got["stalled"] and got["samples"][-1]["thumbnails"] >= 500


def test_a_run_that_stops_moving_ends_stalled():
    eng = FakeEngine()
    eng.import_status = lambda task: {"status": "running", "processed": 0}
    now = [0.0]
    got = im.run(eng, Path("/x"), 500, kill_import_at=200, kill_thumbs_at=200, every=60.0, hours=5.0,
                 clock=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s))
    assert got["stalled"]


def test_every_command_the_leg_sends_is_one_the_cli_has(tmp_path):
    """WHY: the fake engine above answers any call, so a command the CLI does not have would end a real run "could not run"."""
    sys.path.insert(0, str(_SCRIPT.parents[2] / "fichero-cli" / "src"))
    import typer
    from fichero_cli.__main__ import app

    groups = typer.main.get_command(app).commands

    def cli_command_exists(args):
        return args[0] in groups and args[1] in getattr(groups[args[0]], "commands", {})

    calls: list[tuple[str, ...]] = []
    answers = {"folder": {"task_id": "t1"}, "get-status": {"status": "running"}, "stats": {"count": 0}, "list-documents": []}
    engine = im.ImportEngine.__new__(im.ImportEngine)
    engine.cli = lambda *args: calls.append(args) or answers.get(args[1])
    engine.import_status(engine.drop(tmp_path))
    engine.thumbnails()
    engine.rows()
    engine.resume_held()
    assert [c[:2] for c in calls] == [("ingest", "folder"), ("ingest", "get-status"), ("storage", "stats"), ("docs", "list-documents"),
                                      ("activity-api", "continue-after-quit")]
    missing = [" ".join(args[:2]) for args in calls if not cli_command_exists(args)]
    assert missing == [], f"the fichero CLI has no such command: {missing}"


def test_the_scratch_engine_runs_at_a_tier_that_has_the_activity_routes(tmp_path, monkeypatch):
    """WHY: Resume after a kill is `POST /api/activity/stopped-at-quit/continue`, and `/api/activity` is registered from the
    beta tier up. Started with no tier the engine ran at release and the Resume answered 404."""
    monkeypatch.delenv("FICHERO_FEATURE_TIER", raising=False)
    assert im.ImportEngine(tmp_path).env["FICHERO_FEATURE_TIER"] == "beta"
    monkeypatch.setenv("FICHERO_FEATURE_TIER", "dev")
    assert im.ImportEngine(tmp_path).env["FICHERO_FEATURE_TIER"] == "dev", "a tier the caller set is kept"
