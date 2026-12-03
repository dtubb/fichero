"""local.run.workers-on-a-runner (#7196): a lane's worker session runs on a check runner over ssh; a fake ssh stands in for the host."""
from __future__ import annotations

import subprocess

import pytest

from fichero_builder import journal, remote_lane, run

CP = subprocess.CompletedProcess


class Fake:
    """Records each script; `answers` maps a substring of the script to (rc, stdout, stderr)."""

    def __init__(self, **answers):
        self.answers, self.calls = answers, []

    def __call__(self, host, script, timeout_s, stdin=None):
        self.calls.append((host, script, stdin))
        for key, (rc, out, err) in self.answers.items():
            if key in script:
                return CP([], rc, out.encode(), err.encode())
        return CP([], 0, b"", b"")


FREE = "10\n2.0\nfree\n"
CFG = remote_lane.Cfg(host="imac", user="wk", remote_lanes=2, gate="/g")


@pytest.fixture(autouse=True)
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")


def rows():
    return journal.read()


def test_load_reads_the_loop_table():
    c = remote_lane.load({"loop": {"host": "imac", "remote_lanes": 3, "remote_user": "wk", "remote_gate": "/x"}})
    assert (c.host, c.remote_lanes, c.user, c.gate) == ("imac", 3, "wk", "/x")
    assert remote_lane.load({}).host == "" and remote_lane.load({}).remote_lanes == 4


def test_a_lane_names_its_own_host():
    assert remote_lane.host_of(CFG, {"host": "m4"}) == "m4" and remote_lane.host_of(CFG, {}) == "imac"
    assert remote_lane.host_of(remote_lane.Cfg(), {}) == ""


def test_an_idle_runner_is_picked():
    ssh = Fake(sysctl=(0, FREE, ""))
    assert remote_lane.pick(ssh, CFG, {"id": "a"}, []) == "imac"
    assert ssh.calls[0][0] == "wk@imac", "the worker account, never the owner's"


def test_no_host_means_the_pro_without_an_ssh():
    ssh = Fake()
    assert remote_lane.pick(ssh, remote_lane.Cfg(), {"id": "a"}, []) == "" and not ssh.calls


def test_load_over_cores_refuses_and_journals():
    ssh = Fake(sysctl=(0, "10\n10.5\nfree\n", ""))
    assert remote_lane.pick(ssh, CFG, {"id": "a"}, [], "s1") == ""
    assert "load 10.5 on 10 cores" in remote_lane.unfit(ssh, CFG, "imac")
    assert any(r.get("state") == "remote-lane-held" for r in rows())


def test_a_running_heavy_rung_refuses():
    ssh = Fake(sysctl=(0, "10\n1.0\nheld\n", ""))
    assert remote_lane.pick(ssh, CFG, {"id": "a"}, []) == ""
    assert "heavy" in remote_lane.unfit(ssh, CFG, "imac")


def test_unreachable_host_puts_the_lane_back_on_the_pro_with_a_row():
    ssh = Fake(sysctl=(255, "", "ssh: connect to host imac: refused"))
    assert remote_lane.pick(ssh, CFG, {"id": "a"}, [], "s1") == ""
    assert any(r.get("state") == "remote-lane-fallback" for r in rows())


def test_remote_lanes_caps_the_lanes_on_a_host():
    ssh = Fake(sysctl=(0, FREE, ""))
    lanes = [{"id": "x", "host": "imac"}, {"id": "y", "host": "imac"}, {"id": "z"}]
    assert remote_lane.pick(ssh, CFG, {"id": "a"}, lanes) == ""
    assert remote_lane.pick(ssh, CFG, {"id": "x"}, lanes) == "imac", "a lane already counted may restart there"


def test_alive_reads_the_panes_and_a_failed_ssh_is_not_a_death():
    assert remote_lane.alive(Fake(**{"list-panes": (0, "%1\n%2\n", "")}), CFG, "imac", "%2")
    assert not remote_lane.alive(Fake(**{"list-panes": (0, "%1\n", "")}), CFG, "imac", "%2")
    assert remote_lane.alive(Fake(**{"list-panes": (255, "", "refused")}), CFG, "imac", "%2")


def test_stop_kills_the_pane_over_ssh():
    ssh = Fake()
    remote_lane.stop(ssh, CFG, "imac", "%2")
    assert "tmux kill-pane -t %2" in ssh.calls[0][1] and ssh.calls[0][0] == "wk@imac"


def test_tell_types_the_words_literally_then_enter():
    ssh = Fake()
    remote_lane.tell(ssh, CFG, "imac", "%2", "it's 'done'; rm -rf /")
    script = ssh.calls[0][1]
    assert "send-keys -t %2 -l " in script and "Enter" in script and script.index("-l") < script.index("Enter")
    assert "'it'\"'\"'s" in script or "it'\"'\"'s" in script, "quoted for the remote shell"


def test_windows_name_the_lane_and_its_command():
    ssh = Fake(**{"list-windows": (0, "@1\ta\tclaude\n@2\tb\tzsh\n", "")})
    assert remote_lane.windows(ssh, CFG, "imac", "a") == [("@1", "claude")]
    assert remote_lane.session_live(ssh, CFG, "imac", "a") is True
    assert remote_lane.session_live(ssh, CFG, "imac", "b") is False
    assert remote_lane.session_live(Fake(**{"list-windows": (255, "", "x")}), CFG, "imac", "a") is None


def test_start_prepares_both_trees_sends_the_brief_and_runs_the_runners_own_start(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(remote_lane.runner_prep, "prepare", lambda ssh, host, rdir, spec: seen.append((host, rdir, spec.sha)) or {})
    monkeypatch.setattr(remote_lane, "_sha", lambda d: "abc" if "wt" in str(d) else "def")
    ssh = Fake(**{"harness_start.py": (0, "%7\n", "")})
    pane = remote_lane.start(ssh, CFG, "imac", "/pro/wt", "/pro/pin", "BRIEF TEXT", "a", "m", "harness", "lane-a", "git@x:r")
    assert pane == "%7"
    assert [(r, s) for _h, r, s in seen] == [("/g/wt-a", "abc"), ("/g/pin-a", "def")]
    brief = next(c for c in ssh.calls if c[2])
    assert brief[2] == b"BRIEF TEXT" and "/g/brief-a.txt" in brief[1]
    last = ssh.calls[-1][1]
    assert "harness_start.py" in last and "--worktree /g/wt-a" in last and "--root /g/pin-a" in last and "--name a" in last
    assert any("switch -c lane-a" in c[1] or "checkout -q -b lane-a" in c[1] for c in ssh.calls)


def test_a_failed_runner_start_is_an_error_with_its_words(monkeypatch):
    monkeypatch.setattr(remote_lane.runner_prep, "prepare", lambda *a: {})
    monkeypatch.setattr(remote_lane, "_sha", lambda d: "abc")
    ssh = Fake(**{"harness_start.py": (1, "", "harness_start refuses: no claude")})
    with pytest.raises(OSError, match="no claude"):
        remote_lane.start(ssh, CFG, "imac", "/w", "/p", "b", "a", "m", "harness", "lane-a", "")


def test_the_session_file_is_read_over_ssh_and_parsed(monkeypatch):
    line = '{"type":"assistant","message":{"role":"assistant","id":"m1","content":[{"type":"text","text":"DONE abc1234"}],"usage":{"input_tokens":1,"output_tokens":2}}}\n'
    ssh = Fake(**{"projects": (0, line, "")})
    s = remote_lane.read(ssh, CFG, "imac", "/g/wt-a")
    assert s["last_text"].strip().endswith("DONE abc1234")
    assert "-g-wt-a" in ssh.calls[0][1]
    assert remote_lane.read(Fake(), CFG, "imac", "/g/wt-a") is None, "no file yet"


def test_fetch_back_brings_the_runners_head_to_the_pro_worktree(tmp_path):
    def g(d, *a):
        return subprocess.run(["git", "-C", str(d), "-c", "user.name=t", "-c", "user.email=t@t", *a], capture_output=True, text=True, check=True).stdout.strip()
    remote, pro = tmp_path / "remote", tmp_path / "pro"
    subprocess.run(["git", "init", "-q", str(remote)], check=True)
    (remote / "f").write_text("1")
    g(remote, "add", "."), g(remote, "commit", "-qm", "one")
    subprocess.run(["git", "clone", "-q", str(remote), str(pro)], check=True)
    (remote / "f").write_text("2")
    g(remote, "commit", "-qam", "two")
    assert remote_lane.fetch_back(str(pro), str(remote)) == ""
    assert g(pro, "rev-parse", "HEAD") == g(remote, "rev-parse", "HEAD")
    assert remote_lane.fetch_back(str(pro), str(tmp_path / "nowhere")) != "", "a failed fetch says why"


def test_the_runs_procs_go_through_the_remote_lane(tmp_path, monkeypatch):
    ssh = Fake(**{"list-panes": (0, "%3\n", "")})
    p = run.remote_procs(ssh, CFG, "imac", tmp_path, "a")
    assert p.alive("%3") and not p.alive("%9")
    p.stop("%3")
    p.tell("%3", "hi")
    assert any("kill-pane" in c[1] for c in ssh.calls) and any("send-keys" in c[1] for c in ssh.calls)


def test_setup_commands_are_text_for_the_owner_and_run_nothing():
    cmds = remote_lane.setup_commands(CFG, "imac")
    text = "\n".join(cmds)
    assert "sysadminctl -addUser wk" in text and "claude" in text and "/g/repo" in text and "ssh-copy-id" in text


def test_a_lane_with_a_host_reads_its_windows_and_liveness_over_ssh(monkeypatch):
    from fichero_builder import check_tool, queue

    ssh = Fake(**{"list-windows": (0, "@1\tL1\tclaude\n@2\tL1\tzsh\n@3\tother\tclaude\n", "")})
    monkeypatch.setattr(check_tool, "_ssh", ssh)
    monkeypatch.setattr(remote_lane, "CFG", CFG)
    lane = {"id": "L1", "host": "imac"}
    assert queue.live_windows(None, lane) == ["@1"]
    assert queue.session_live(None, lane) is True
    assert ssh.calls and all(h == "wk@imac" for h, _, _ in ssh.calls)
    monkeypatch.setattr(check_tool, "_ssh", Fake(**{"list-windows": (255, "", "refused")}))
    assert queue.live_windows(None, lane) == []
    assert queue.session_live(None, lane) is None
