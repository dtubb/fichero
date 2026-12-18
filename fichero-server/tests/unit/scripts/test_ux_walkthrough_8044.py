"""scripts/ux_walkthrough.py: the step runner and the index writer (#8044)."""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "scripts"))
import ux_walkthrough as uw  # noqa: E402


def fake_shot(path):
    path.write_bytes(b"png")


def ctx():
    return uw.Ctx(app=Path("/x"), ready={})


def test_a_failing_step_is_recorded_and_the_walk_goes_on(tmp_path, monkeypatch):
    monkeypatch.setattr(uw, "ENGINE_LOG", tmp_path / "engine.log")
    (tmp_path / "engine.log").write_text("\n".join(f"line {i}" for i in range(100)))
    monkeypatch.setattr(uw, "REPORTS_DIR", tmp_path / "none")
    ran = []

    def boom(_):
        raise RuntimeError("verb refused")

    steps = [uw.Step("a", "bad step", "x", boom), uw.Step("b", "good step", "y", lambda _: ran.append(1))]
    out = tmp_path / "out"
    out.mkdir()
    code = uw.walk(steps, ctx(), out, shoot=fake_shot)
    assert code == 1 and ran == [1]
    index = (out / "index.md").read_text()
    assert "FAILED: RuntimeError: verb refused" in index and "| b | good step | ok |" in index
    assert (out / "screenshots" / "01-a-bad-step.png").is_file()
    tail = (out / "logs" / "02-b-good-step.engine-tail.txt").read_text()
    assert tail.splitlines()[-1] == "line 99" and len(tail.splitlines()) == uw.LOG_TAIL_LINES


def test_a_clean_walk_exits_zero_and_a_new_crash_report_fails_it(tmp_path, monkeypatch):
    monkeypatch.setattr(uw, "ENGINE_LOG", tmp_path / "engine.log")
    reports = tmp_path / "reports"
    reports.mkdir()
    monkeypatch.setattr(uw, "REPORTS_DIR", reports)
    out = tmp_path / "out"
    out.mkdir()
    assert uw.walk([uw.Step("a", "s", "e", lambda _: None)], ctx(), out, shoot=fake_shot) == 0
    assert "(engine.log unreadable" in (out / "logs" / "01-a-s.engine-tail.txt").read_text()

    out2 = tmp_path / "out2"
    out2.mkdir()
    steps = [uw.Step("a", "crashes", "e", lambda _: (reports / "Fichero-2026.ips").write_text("crash"))]
    assert uw.walk(steps, ctx(), out2, shoot=fake_shot) == 1
    assert (out2 / "crash-reports" / "Fichero-2026.ips").read_text() == "crash"
    assert "Fichero-2026.ips" in (out2 / "index.md").read_text()


def test_a_screenshot_that_cannot_be_taken_fails_the_step(tmp_path, monkeypatch):
    monkeypatch.setattr(uw, "REPORTS_DIR", tmp_path / "none")

    def no_shot(_):
        raise RuntimeError("no window")

    out = tmp_path / "out"
    out.mkdir()
    rec = uw.run_step(uw.Step("a", "s", "e", lambda _: None), ctx(), out, 1, 0, no_shot)
    assert rec["result"] == "FAILED" and rec["screenshot"] == "" and "no window" in rec["error"]


def test_journeys_cover_the_required_paths():
    names = " ".join(f"{s.journey} {s.name}" for s in uw.JOURNEYS).lower()
    for word in ("open library", "open a document", "several", "thumbnail", "workflow", "settings", "quit", "relaunch"):
        assert word in names
    assert all(s.expect for s in uw.JOURNEYS)
    assert (REPO / "scripts" / "ux_walkthrough_review.md").is_file()


def test_a_step_with_no_window_skips_its_screenshot_without_failing(tmp_path, monkeypatch):
    monkeypatch.setattr(uw, "REPORTS_DIR", tmp_path / "none")
    out = tmp_path / "out"
    out.mkdir()
    rec = uw.run_step(uw.Step("q", "quit", "e", lambda _: None, photograph=False), ctx(), out, 1, 0, fake_shot)
    assert rec["result"] == "ok" and rec["screenshot"] == ""
