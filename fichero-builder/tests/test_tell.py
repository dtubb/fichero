"""`builder tell` (manager 2026-11-02: tell.sh was untracked, and a long message arrived as its last line only)."""
from __future__ import annotations

import os

from fichero_builder import __main__ as cli
from fichero_builder import journal, tell


def test_a_short_message_is_typed_and_a_long_one_goes_to_a_file_the_pane_reads(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    b = tmp_path / "bin"
    b.mkdir()
    log = tmp_path / "keys"
    (b / "tmux").write_text(f'#!/bin/sh\ncase "$1" in list-panes) echo "%9";; capture-pane) echo "❯ ";; send-keys) shift; echo "$@" >> {__import__("shlex").quote(str(log))};; esac\n')
    (b / "tmux").chmod(0o755)
    monkeypatch.setenv("PATH", f"{b}:{os.environ['PATH']}")
    monkeypatch.setattr(tell.time, "sleep", lambda s: None)
    assert cli.main(["tell", "%9", "LANDED", "abc123"]) == 0
    assert "-l LANDED abc123" in log.read_text()
    long = "x" * 500
    assert tell.send("%9", long, sleep=lambda s: None)[0] == 0
    (f,) = (tmp_path / "s" / "tells").iterdir()
    assert f.read_text().strip() == long and f"-l Read {f}" in log.read_text()
    assert tell.send("%404", "hi")[0] == 1, "no such pane"


def test_a_collapsed_paste_and_an_undimmed_draft_are_unsent_and_a_dim_suggestion_is_not():
    """#8014: `❯ [Pasted text #2 +12 lines]` is the message waiting for its Enter, not a submitted one."""
    assert tell.input_unsent("x\n❯ [Pasted text #2 +12 lines]", "Read /x/msg-9.txt and do what it says")
    assert tell.input_unsent("❯ some half typed words")
    assert not tell.input_unsent("❯ \x1b[2mrun the tests\x1b[0m")
    assert not tell.input_unsent("❯ ")


def test_deliver_presses_enter_again_while_a_collapsed_paste_sits_in_the_input_line():
    calls, boxes = [], iter(["❯ [Pasted text #1 +9 lines]", "❯ [Pasted text #1 +9 lines]", "❯ "])

    def tmux(*a):
        calls.append(a)
        return next(boxes) if a[0] == "capture-pane" else ""
    assert tell.deliver(tmux, "%1", "a long message", sleep=lambda s: None)
    assert [c[-1] for c in calls if c[0] == "send-keys"] == ["a long message", "Enter", "Enter", "Enter"]


def test_a_choice_menu_is_a_draft_but_never_awaiting_enter():
    menu = "❯ [Pasted text #1 +4 lines]\nChoose:\n❯ 1. Yes\n  2. No\n"
    assert tell.input_unsent(menu) and not tell.awaiting_enter(menu, "the step words")
    assert tell.awaiting_enter("❯ [Pasted text #2 +12 lines]\n") and tell.awaiting_enter("❯ the step words go here", "the step words go here")


def test_a_long_message_is_written_into_the_lane_inbox_when_it_has_one(tmp_path, monkeypatch):
    """#8105: a file a message points a jailed worker at is in its inbox, world-readable, never in the builder's state dir."""
    b, feed = tmp_path / "bin", tmp_path / "feed"
    b.mkdir(), feed.mkdir()
    (b / "tmux").write_text('#!/bin/sh\ncase "$1" in list-panes) echo "%9";; capture-pane) echo "❯ ";; esac\n')
    (b / "tmux").chmod(0o755)
    monkeypatch.setenv("PATH", f"{b}:{os.environ['PATH']}")
    monkeypatch.setattr(tell.journal, "STATE", tmp_path / "state")
    assert tell.send("%9", "x" * 500, sleep=lambda s: None, feed=str(feed))[0] == 0
    (f,) = feed.iterdir()
    assert f.read_text().strip() == "x" * 500 and f.stat().st_mode & 0o044 == 0o044 and not (tmp_path / "state").exists()


def test_a_message_not_confirmed_submitted_exits_non_zero_and_journals_one_row_naming_the_pane(tmp_path, monkeypatch, capsys):
    """local.flow.tell-fails-loudly: a fake tmux whose input line keeps the text after every Enter (deliver returns False)."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    b = tmp_path / "bin"
    b.mkdir()
    (b / "tmux").write_text('#!/bin/sh\ncase "$1" in list-panes) echo "%9";; capture-pane) echo "❯ [Pasted text #1 +3 lines]";; esac\n')
    (b / "tmux").chmod(0o755)
    monkeypatch.setenv("PATH", f"{b}:{os.environ['PATH']}")
    monkeypatch.setattr(tell.time, "sleep", lambda s: None)
    monkeypatch.setattr(tell, "input_unsent", lambda capture, words="": False)
    assert cli.main(["tell", "%9", "FINDINGS", "x"]) != 0
    assert "did not submit" in capsys.readouterr().out
    rows = [r for r in journal.read() if r.get("event") == "tell"]
    assert len(rows) == 1 and rows[0]["pane"] == "%9" and rows[0]["state"] == "undelivered" and rows[0]["detail"]


def _fake_tmux(tmp_path, monkeypatch):
    b = tmp_path / "bin"
    b.mkdir()
    log = tmp_path / "keys"
    (b / "tmux").write_text(f'#!/bin/sh\ncase "$1" in list-panes) echo "%1"; echo "%2";; capture-pane) echo "❯ ";; send-keys) shift; echo "$@" >> {__import__("shlex").quote(str(log))};; esac\n')
    (b / "tmux").chmod(0o755)
    monkeypatch.setenv("PATH", f"{b}:{os.environ['PATH']}")
    monkeypatch.setattr(tell.time, "sleep", lambda s: None)
    return log


def test_a_tell_to_a_stale_generation_is_refused_naming_the_current_one(tmp_path, monkeypatch):
    """dev-workflows.run.worker-address (Step 2.2): the journal's newest `worker` row of the task is its address; a message reaches only that generation."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    log = _fake_tmux(tmp_path, monkeypatch)
    journal.append("worker", task="w5", pane="%1", generation=1)
    journal.append("worker", task="w5", pane="%2", generation=2)
    assert tell.current_address("w5") == {"pane": "%2", "generation": 2}
    rc, out = tell.send("%1", "hello", task="w5", generation=1)
    assert rc == 1 and "stale" in out and "%2" in out and "generation 2" in out
    assert not log.exists(), "nothing was typed into the dead pane"
    assert cli.main(["tell", "%1", "--task", "w5", "--generation", "1", "hello"]) == 1
    assert not log.exists()
    assert tell.send("%2", "hello", task="w5", generation=2)[0] == 0
    assert "-l hello" in log.read_text()


def test_a_tell_to_a_task_with_no_registered_worker_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    log = _fake_tmux(tmp_path, monkeypatch)
    rc, out = tell.send("%1", "hello", task="nobody", generation=1)
    assert rc == 1 and "no worker" in out and not log.exists()


def test_a_task_whose_newest_worker_row_has_no_pane_or_generation_is_refused_with_a_message(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    log = _fake_tmux(tmp_path, monkeypatch)
    journal.append("worker", task="w6", window="w")
    rc, out = tell.send("%1", "hello", task="w6", generation=1)
    assert rc == 1 and "no pane or generation" in out and "w6" in out and not log.exists()


def test_a_task_or_a_generation_given_alone_is_refused_with_exit_2_and_types_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    log = _fake_tmux(tmp_path, monkeypatch)
    assert cli.main(["tell", "%1", "--task", "w5", "hi"]) == 2
    assert cli.main(["tell", "%1", "--generation", "1", "hi"]) == 2
    assert "go together" in capsys.readouterr().out and not log.exists()
