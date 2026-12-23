"""local.queue.waiting-keeps-session (#8491): a step's turn-end row names the writer's Claude session; a revived step's run starts
with `claude --resume <id>` in the same worktree, and falls back to a fresh session (the handoff brief) when there is none to resume."""
from __future__ import annotations

import pytest

from fichero_builder import journal, run, start_tool
from test_dry_run import HEALTHY, TOML

SID = "0b3f6c1e-5d2a-4c8e-9f71-2a6d4e8b9c10"


@pytest.fixture
def root(tmp_path, monkeypatch):
    (tmp_path / "harness.toml").write_text(TOML)
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    monkeypatch.setenv("FICHERO_HARNESS_REG", str(tmp_path / "reg"))
    (tmp_path / "b.txt").write_text("brief\nEnd with DONE <sha>.\n")
    return tmp_path


class Starts:
    def __init__(self, refuse_resume=False):
        self.calls, self.refuse, self.alive, self.t = [], refuse_resume, True, 0.0
        self.states = [{**HEALTHY, "file": f"{SID}.jsonl"}, {**HEALTHY, "idle": True, "moved": True, "last_text": "DONE bbbb222", "file": f"{SID}.jsonl"}]
        self.heads = ["aaaa111", "bbbb222"]
        self.procs = run.Procs(start=self.start, alive=lambda p: self.alive, stop=lambda p: None, read=self.read,
                               sleep=lambda s: None, now=lambda: self.t, head=lambda: self.heads[0])

    def start(self, root, worktree, brief, name, model, tmux_session, resume=""):
        self.calls.append(resume)
        if resume and self.refuse:
            raise RuntimeError(f"harness_start refuses: no session {resume} to resume")
        return "%9"

    def read(self):
        self.t += 30
        if not self.states:
            self.alive = False
            return None
        s = self.states.pop(0)
        if s.get("moved") and len(self.heads) > 1:
            self.heads.pop(0)
        return s


def test_a_step_row_names_the_session_the_turn_ran_in(root):
    f = Starts()
    (feed := root / "inbox").mkdir()
    run.run(root, root / "wt", root / "b.txt", name="w", procs=f.procs, out=lambda s: None, feed=feed)
    assert [r["session"] for r in journal.read() if r["event"] == "step"] == [SID]


def test_a_run_given_a_session_starts_with_resume(root):
    f = Starts()
    run.run(root, root / "wt", root / "b.txt", name="w", procs=f.procs, out=lambda s: None, resume=SID)
    assert f.calls == [SID]


def test_a_resume_that_cannot_start_falls_back_to_a_fresh_session_with_one_row(root):
    f = Starts(refuse_resume=True)
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=f.procs, out=lambda s: None, resume=SID) == "done"
    assert f.calls == [SID, ""]
    assert any("resume" in r.get("what", "") and SID in r.get("what", "") for r in journal.read() if r["event"] == "watch")


def test_resume_args_name_the_session_only_when_its_file_is_in_the_worktree_s_project(tmp_path):
    wt = tmp_path / "wt"
    with pytest.raises(RuntimeError, match="no session"):
        start_tool.resume_args(tmp_path, wt, SID)
    (d := run.session_dir(tmp_path, wt)).mkdir(parents=True)
    (d / f"{SID}.jsonl").write_text("{}\n")
    assert start_tool.resume_args(tmp_path, wt, SID) == [f"--resume={SID}"]


def test_resume_args_refuse_a_session_name_shaped_as_a_flag_even_when_its_file_exists(tmp_path):
    wt = tmp_path / "wt"
    (d := run.session_dir(tmp_path, wt)).mkdir(parents=True)
    (d / "--dangerously-skip-permissions.jsonl").write_text("{}\n")
    with pytest.raises(RuntimeError, match="not a session id"):
        start_tool.resume_args(tmp_path, wt, "--dangerously-skip-permissions")
