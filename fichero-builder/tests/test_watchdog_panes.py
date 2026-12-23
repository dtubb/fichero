"""#8014: the watchdog's unsent-draft rule and the idle-prompt rule, over fake pane captures."""
from __future__ import annotations

from fichero_builder import journal, watchdog

PASTE = "● working\n❯ [Pasted text #2 +12 lines]\n"
IDLE = "● done with that\n\n❯ \n"
BUSY = "✻ Thinking… (esc to interrupt)\n❯ \n"
LANE = {"id": "lane-x", "cursor": 0, "steps": [{"step": "s1", "state": "sent"}]}


def run(tmp_path, monkeypatch, cap, now, log, rows=(), try_running=lambda lane: False):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    return watchdog.check([LANE], list(rows), now, last_output=lambda ln: None, rung_timeout=lambda r: 0.0, nudge=lambda ln, t: "",
                          stop_retry=lambda *a: "", cancel=lambda h: None, alert=lambda ln, s, why: log.append(("alert", why)) or "1",
                          state=tmp_path / "wd.json", median=lambda rows, lane: None,
                          pane_text=lambda ln: cap, enter=lambda ln: log.append(("enter",)), redeliver=lambda ln, s: log.append(("redeliver",)) or "", try_running=try_running)


def test_a_collapsed_paste_held_over_five_minutes_gets_an_enter(tmp_path, monkeypatch):
    log = []
    run(tmp_path, monkeypatch, PASTE, 1000, log)
    run(tmp_path, monkeypatch, PASTE, 1000 + 4 * 60, log)
    assert log == []
    run(tmp_path, monkeypatch, PASTE, 1000 + 6 * 60, log)
    assert log == [("enter",)]
    assert [r["cause"] for r in journal.read() if r["event"] == "watchdog"] == ["unsent-draft"]


def test_an_idle_empty_prompt_is_told_again_once_then_alerted_ten_minutes_later(tmp_path, monkeypatch):
    log, t = [], 1000
    run(tmp_path, monkeypatch, IDLE, t, log)
    run(tmp_path, monkeypatch, IDLE, t + 9 * 60, log)
    assert log == []
    run(tmp_path, monkeypatch, IDLE, t + 11 * 60, log)
    assert log == [("redeliver",)]
    run(tmp_path, monkeypatch, IDLE, t + 15 * 60, log)
    run(tmp_path, monkeypatch, IDLE, t + 22 * 60, log)
    assert [x[0] for x in log] == ["redeliver", "alert"]
    run(tmp_path, monkeypatch, IDLE, t + 40 * 60, log)
    assert [x[0] for x in log] == ["redeliver", "alert"], "told again once, alerted once"


def test_a_spinner_or_changing_output_is_not_an_idle_prompt(tmp_path, monkeypatch):
    log, t = [], 1000
    for i in range(5):
        run(tmp_path, monkeypatch, BUSY, t + i * 6 * 60, log)
    for i in range(5):
        run(tmp_path, monkeypatch, IDLE + "x" * i, t + 40 * 60 + i * 6 * 60, log)
    assert log == []


def test_a_permission_menu_held_over_five_minutes_gets_no_enter(tmp_path, monkeypatch):
    menu = "Do you want to run this?\n❯ 1. Yes\n  2. No\n"
    log = []
    run(tmp_path, monkeypatch, menu, 1000, log)
    run(tmp_path, monkeypatch, menu, 1000 + 20 * 60, log)
    assert ("enter",) not in log


def test_a_menu_below_an_old_paste_marker_in_the_scrollback_gets_no_enter(tmp_path, monkeypatch):
    menu = "❯ [Pasted text #1 +4 lines]\n● working\nChoose:\n❯ 1. Yes\n  2. No\n"
    log = []
    run(tmp_path, monkeypatch, menu, 1000, log)
    run(tmp_path, monkeypatch, menu, 1000 + 20 * 60, log)
    assert ("enter",) not in log


def test_idle_then_a_draft_then_idle_again_does_not_crash(tmp_path, monkeypatch):
    log, t = [], 1000
    run(tmp_path, monkeypatch, IDLE, t, log)
    run(tmp_path, monkeypatch, "● done with that\n\n❯ half typed\n", t + 60, log)
    run(tmp_path, monkeypatch, IDLE, t + 120, log)
    assert log == []


STACKED = "● DONE cf6847d\n❯ Your branch has commits and your turn ended without the DONE line… Read /x/msg-5.txt and do what it says\n"


def test_messages_typed_after_a_turn_ended_and_never_submitted_get_an_enter_then_an_alert_with_the_pane(tmp_path, monkeypatch):
    """#8092: two typed prompts sat in the input line for 45 minutes against a `sent` step, with no paste marker for the rule to see."""
    log, t = [], 1000
    run(tmp_path, monkeypatch, STACKED, t, log)
    run(tmp_path, monkeypatch, STACKED, t + 6 * 60, log)
    assert log == [("enter",)]
    run(tmp_path, monkeypatch, STACKED, t + 12 * 60, log)  # #8259: the fake pane swallowed the Enter: no second Enter, the pane goes in an alert
    assert [x[0] for x in log] == ["enter", "alert"] and "Read /x/msg-5.txt" in log[1][1]
    run(tmp_path, monkeypatch, STACKED, t + 20 * 60, log)
    assert [x[0] for x in log] == ["enter", "alert"]


def test_queued_input_while_a_turn_runs_and_a_choice_menu_never_get_an_enter(tmp_path, monkeypatch):
    for cap in ("✻ Thinking… (esc to interrupt)\n❯ a queued message\n", "Allow?\n❯ 1. Yes\n  2. No\n"):
        log = []
        run(tmp_path, monkeypatch, cap, 1000, log)
        run(tmp_path, monkeypatch, cap, 1000 + 20 * 60, log)
        assert log == [], cap


def test_session_progress_is_what_the_run_wrote_to_its_live_file_not_a_tmux_repaint(tmp_path, monkeypatch):
    """#8259: the silent-session and 'sent N h ago' clocks read the session log's growth (state live/<lane>.json `progress`)."""
    import json

    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    assert journal.session_progress("lane-x") is None
    (tmp_path / "s" / "live").mkdir(parents=True)
    (tmp_path / "s" / "live" / "lane-x.json").write_text(json.dumps({"usd": 1.0, "progress": 1234.0}))
    assert journal.session_progress("lane-x") == 1234.0


def test_an_idle_prompt_is_not_told_again_while_the_lanes_try_runs(tmp_path, monkeypatch):
    """#8256: a session at an empty prompt waiting for its try is not idle; the clock starts when the try ends."""
    log, t = [], 1000
    for dt in (0, 11 * 60, 30 * 60, 60 * 60):
        run(tmp_path, monkeypatch, IDLE, t + dt, log, try_running=lambda lane: True)
    assert log == []
    run(tmp_path, monkeypatch, IDLE, t + 61 * 60, log)
    assert log == []
    run(tmp_path, monkeypatch, IDLE, t + 72 * 60, log)
    assert log == [("redeliver",)]
