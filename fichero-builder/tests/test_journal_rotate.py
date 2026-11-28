"""Manager 2026-11-28: the journal keeps a week hot; older days go to archive/journal-YYYY-MM.jsonl. One test per reader whose
correctness rests on what stays hot or on reading the archive."""
from __future__ import annotations

import json
import time

import pytest

from fichero_builder import __main__ as cli
from fichero_builder import ci, journal, landed, queue


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    return tmp_path


def put(state, *rows):
    with journal.path().open("a") as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=True) + "\n")


TODAY = "2026-11-28"  # the cut is 2026-11-21


def test_old_rows_move_by_month_open_alerts_and_the_last_of_each_kind_stay_and_the_first_rotation_keeps_a_full_copy(state):
    put(state,
        {"ts": "2026-10-30T10:00:00", "event": "check", "state": "old-october"},
        {"ts": "2026-11-02T10:00:00", "event": "alert", "id": "a-1", "lane": "l", "step": "s", "what": "answered"},
        {"ts": "2026-11-02T10:01:00", "event": "alert-answer", "id": "a-1", "ok": True, "action": "retry"},
        {"ts": "2026-11-03T10:00:00", "event": "alert", "id": "a-2", "lane": "l", "step": "s", "what": "still open"},
        {"ts": "2026-11-04T10:00:00", "event": "nightly", "state": "published", "sha": "old"},
        {"ts": "2026-11-05T10:00:00", "event": "nightly", "state": "published", "sha": "newer"},
        {"ts": "2026-11-27T10:00:00", "event": "check", "state": "this-week"})
    whole = journal.path().read_text()
    dry = journal.rotate(TODAY, dry_run=True)
    assert journal.path().read_text() == whole and not journal.archive_dir().exists(), "a dry run writes nothing"
    plan = journal.rotate(TODAY)
    assert plan["cut"] == "2026-11-21" and len(plan["move"]) == len(dry["move"]) == 4
    assert [w for _r, w in plan["kept_old"]] == ["open alert", "the last nightly published"]
    hot = journal.read()
    assert [r.get("id") or r.get("sha") or r.get("state") for r in hot] == ["a-2", "newer", "this-week", None]
    assert hot[-1]["event"] == "rotated" and hot[-1]["alerts_before"] == 1
    oct_, nov = (journal.archive_dir() / f"journal-2026-{m}.jsonl" for m in ("10", "11"))
    assert [json.loads(x)["state"] for x in oct_.read_text().splitlines()] == ["old-october"]
    assert len(nov.read_text().splitlines()) == 3
    (full,) = journal.archive_dir().glob("journal-full-*.jsonl")
    assert full.read_text() == whole, "the one-off safety copy of the whole journal"
    put(state, {"ts": "2026-11-28T11:00:00", "event": "check", "state": "x"})
    journal.rotate("2026-12-06")
    assert len(list(journal.archive_dir().glob("journal-full-*.jsonl"))) == 1, "only the first rotation copies the whole file"


def test_an_alert_id_is_never_made_again_after_a_rotation(state):
    for i in range(3):
        queue.alert("l", "s", f"why {i}", "ev", ["retry"])
    ids = [r["id"] for r in journal.read() if r.get("event") == "alert"]
    for i in ids:
        assert queue.answer(i, "dismiss")[0] == 0
    rows = journal.read()
    journal.path().write_text("".join(json.dumps({**r, "ts": "2026-11-01T00:00:00"}) + "\n" for r in rows))
    journal.rotate(TODAY)
    assert not [r for r in journal.read() if r.get("event") == "alert"], "answered alerts were archived"
    new = queue.alert("l", "s", "after the rotation", "ev", ["retry"])
    assert new not in ids and new.endswith("-4"), new


def test_ci_month_counts_the_archived_days_of_the_month(state):
    put(state, {"ts": "2026-11-02T10:00:00", "event": "ci", "state": "job", "job": 1, "minutes": 30},
               {"ts": "2026-11-27T10:00:00", "event": "ci", "state": "job", "job": 2, "minutes": 12})
    journal.rotate(TODAY)
    assert len([r for r in journal.read() if r.get("event") == "ci"]) == 1
    now = time.mktime(time.strptime("2026-11-28T12:00:00", "%Y-%m-%dT%H:%M:%S"))
    assert ci.month(journal.read_since("2026-11-01"), now)["actions"] == 42
    assert ci.daily(ci.Cfg(), lambda m: None, now)["actions"] == 42


def test_read_since_reads_the_archive_months_that_cover_it(state):
    put(state, {"ts": "2026-10-10T00:00:00", "event": "check", "n": 1}, {"ts": "2026-11-10T00:00:00", "event": "check", "n": 2},
        {"ts": "2026-11-27T00:00:00", "event": "check", "n": 3})
    journal.rotate(TODAY)
    assert [r["n"] for r in journal.read_since("2026-11-05") if "n" in r] == [2, 3], "rung_stats --since 2026-11-05"
    assert [r["n"] for r in journal.read_since("2026-10-01") if "n" in r] == [1, 2, 3]


def test_an_unfolded_proposal_older_than_a_week_is_stale(tmp_path):
    (tmp_path / "s.md").write_text("- `x.one` [GAP] a line\n- `x.two` [GAP] another\n")
    rows = [{"ts": "2026-11-10T00:00:00", "event": "spec-ok-proposed", "file": "s.md", "id": "x.one"},
            {"ts": "2026-11-27T00:00:00", "event": "spec-ok-proposed", "file": "s.md", "id": "x.two"}]
    assert [(r["id"], r["stale"]) for r in landed.unfolded_proposals(tmp_path, rows, TODAY)] == [("x.one", True), ("x.two", False)]


def test_a_line_appended_while_the_rotation_rewrites_is_kept(state, monkeypatch):
    put(state, {"ts": "2026-11-01T00:00:00", "event": "check", "n": 1}, {"ts": "2026-11-27T00:00:00", "event": "check", "n": 2})
    real = journal.plan_rotation

    def plan_then_append(rows, today):
        p = real(rows, today)
        put(state, {"ts": "2026-11-28T09:00:00", "event": "check", "n": 3})  # another process writes mid-rotation
        return p
    monkeypatch.setattr(journal, "plan_rotation", plan_then_append)
    journal.rotate(TODAY)
    assert [r.get("n") for r in journal.read()] == [2, None, 3]


def test_the_loop_rotates_once_a_day_and_only_after_a_first_rotation_by_hand(state, capsys):
    put(state, {"ts": "2026-11-01T00:00:00", "event": "check", "n": 1})
    queue.rotate_when_due()
    assert not journal.archive_dir().exists(), "no first rotation by hand yet: the loop does nothing"
    assert cli.main(["journal", "rotate", "--dry-run", "--state", str(state)]) == 0
    out = capsys.readouterr().out
    assert "would move 1 row(s)" in out and "alerts_before" in out and "nothing written" in out
    assert cli.main(["journal", "rotate", "--state", str(state)]) == 0 and any(journal.archive_dir().glob("journal-full-*.jsonl"))
    put(state, {"ts": "2026-11-01T00:00:00", "event": "check", "n": 2})
    queue.rotate_when_due()
    assert [r["state"] for r in journal.read() if r.get("event") == "loop"] == ["rotated"]
    queue.rotate_when_due()
    assert len([r for r in journal.read() if r.get("event") == "loop"]) == 1, "once a day"
