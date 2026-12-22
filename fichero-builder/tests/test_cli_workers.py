"""#8216: codex and antigravity CLI workers, the [cli_workers] switch, and per-provider accounting; every CLI here is a fake script."""
from __future__ import annotations

import json
import stat
import subprocess
import time
from pathlib import Path

import pytest

from fichero_builder import adapters, cli_worker, journal, queue, run, session, watcher

MODELS = {"providers": ["claude-code", "codex", "antigravity"], "builder": {"provider": "claude-code", "model": "sonnet"},
          "codex-builder": {"provider": "codex", "model": "efficient-codex"}, "agy-builder": {"provider": "antigravity", "model": "default"}}


def _fake(path: Path, body: str) -> str:
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


def _wt(tmp_path):
    wt = tmp_path / "wt"
    wt.mkdir()
    for c in (["init", "-q"], ["config", "user.email", "a@b"], ["config", "user.name", "a"], ["commit", "-q", "--allow-empty", "-m", "base"]):
        subprocess.run(["git", "-C", str(wt), *c], check=True)
    return wt


def test_argv_of_each_cli_names_its_sandbox_and_leaves_the_model_to_config():
    assert cli_worker.argv("codex", "m1", "BRIEF") == ["codex", "exec", "--sandbox", "workspace-write", "-m", "m1", "BRIEF"]
    assert cli_worker.argv("antigravity", "default", "BRIEF") == ["agy", "--print", "BRIEF", "--sandbox"]
    assert cli_worker.argv("antigravity", "m2", "B", {"antigravity": {"bin": "/x/agy", "args": ["-v"]}}) == ["/x/agy", "--print", "B", "--sandbox", "--model", "m2", "-v"]
    with pytest.raises(ValueError):
        cli_worker.argv("claude-code", "m", "B")


def test_a_cli_harness_that_is_not_admitted_is_never_routed():
    assert cli_worker.ADMITTED == ()
    for role in ("codex-builder", "agy-builder"):
        with pytest.raises(RuntimeError, match="adapter admission"):
            queue.worker_kind(MODELS, role)


def test_a_role_on_codex_or_antigravity_is_a_cli_worker_kind(monkeypatch):
    monkeypatch.setattr(cli_worker, "ADMITTED", ("codex", "antigravity"))
    assert queue.worker_kind(MODELS, "codex-builder") == ("codex", ())
    assert queue.worker_kind(MODELS, "agy-builder") == ("agy", ())
    assert queue.worker_kind(MODELS, "builder") == ("claude", ())
    assert [adapters.get(n).harness for n in ("codex", "antigravity")] == ["Codex", "Antigravity"]


def _go(tmp_path, monkeypatch, body, provider="codex", model="efficient-codex", cfg_extra=None):
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    monkeypatch.setenv("FICHERO_HARNESS_REG", str(tmp_path / "reg"))
    (tmp_path / "harness.toml").write_text("[spend]\nday_usd = 5\nwindow = 1000\n")
    brief, wt = tmp_path / "b.txt", _wt(tmp_path)
    brief.write_text("do the step\n")
    cfg = {provider: {"bin": _fake(tmp_path / "fake-cli", body)}, **(cfg_extra or {})}
    procs = cli_worker.cli_procs(root=tmp_path, provider=provider, model=model, cfg=cfg, log_dir=tmp_path / "logs",
                                 trailer="Written-By: M using Codex using Fichero Builder")
    lines = []
    end = run.run(tmp_path, wt, brief, name="w", model=model, kind=cli_worker.KIND[provider], procs=procs, out=lines.append, tick_s=0.05,
                  provider=provider)
    return end, lines, wt, journal.read()


COMMIT = 'echo "$@" > "$PWD/args.txt"; git commit -q --allow-empty -m "work" ; sha=$(git rev-parse --short HEAD); echo "tokens used: 1,234"; echo "DONE $sha"\n'


@pytest.mark.parametrize("provider,model", [("codex", "efficient-codex"), ("antigravity", "default")])
def test_a_cli_worker_reads_the_brief_commits_and_ends_with_done(tmp_path, monkeypatch, provider, model):
    end, _, wt, rows = _go(tmp_path, monkeypatch, COMMIT, provider, model)
    assert end == "done"
    args = (wt / "args.txt").read_text()
    assert "do the step" in args and "Written-By: M using Codex using Fichero Builder" in args and "DONE <short sha" in args
    assert ("--sandbox" in args) and (("-m efficient-codex" in args) == (provider == "codex"))
    cost = [r for r in rows if r["event"] == "cost"][-1]
    assert cost["provider"] == provider and cost["tokens"] == 1234 and cost["usd"] == 0


def test_a_cli_that_hits_its_limit_parks_the_run(tmp_path, monkeypatch):
    end, _, _, rows = _go(tmp_path, monkeypatch, 'echo "429 usage limit reached, resets 5pm"; exit 1\n')
    assert end == "parked" and any("quota or credit" in r.get("what", "") for r in rows if r["event"] == "watch")


def test_a_message_after_the_cli_exited_starts_it_again_with_the_words(tmp_path):
    seen = tmp_path / "seen"
    cli = _fake(tmp_path / "fake-cli", f'echo "$@" >> {seen}\n')
    wt = _wt(tmp_path)
    brief = tmp_path / "b.txt"
    brief.write_text("first\n")
    procs = cli_worker.cli_procs(root=tmp_path, provider="codex", model="m", cfg={"codex": {"bin": cli}}, log_dir=tmp_path / "logs", trailer="T")
    h = procs.start(tmp_path, wt, brief, "w", "m", "s")
    procs.tell(h, "ignored while alive or not")
    for _ in range(100):
        if not procs.alive(h):
            break
        time.sleep(0.05)
    procs.tell(h, "the fix round")
    for _ in range(100):
        if seen.read_text().count("\n") == 2 and not procs.alive(h):
            break
        time.sleep(0.05)
    text = seen.read_text()
    assert "first" in text and "the fix round" in text and procs.read()["tokens"] == 0
    assert sorted(f.name for f in (tmp_path / "logs").iterdir()) == ["codex-2.log"], "the earlier run's log is removed when the next starts"
    procs.stop(h)
    assert list((tmp_path / "logs").iterdir()) == [] and procs.read() is None, "the last log goes when the run stops"


def test_the_log_tail_reads_only_the_end_and_starts_on_a_whole_line(tmp_path):
    f = tmp_path / "l.log"
    f.write_text("tokens used: 9,999\n" + "x" * 100 + "\n12,3\n")
    assert cli_worker.tail(f, 20) == "12,3\n" and cli_worker.tail(f, 10_000).startswith("tokens used")


def test_the_token_count_adds_up_across_a_restart():
    assert cli_worker.parse_log("x\ntokens used: 1,000\n", 0, earlier=500)["tokens"] == 1500
    assert cli_worker.parse_log("working", None)["idle"] is False


def test_the_switch_routes_n_lanes_and_overflows_after_claude_codes_usage_limit(tmp_path):
    off = {"role": "codex-builder"}
    ids = ["b", "a", "c"]
    assert cli_worker.routed_role(off, tmp_path, "a", ids) == ""  # off by default
    assert cli_worker.routed_role({**off, "lanes": 1}, tmp_path, "a", ids) == "codex-builder"
    assert cli_worker.routed_role({**off, "lanes": 1}, tmp_path, "b", ids) == ""
    ov = {"overflow": True, "overflow_role": "agy-builder", "overflow_hold_min": 10}
    assert cli_worker.routed_role(ov, tmp_path, "b", ids) == ""  # no usage limit seen yet
    cli_worker.note_quota(tmp_path, "claude-code", now=1000.0)
    assert cli_worker.routed_role(ov, tmp_path, "b", ids, now=1300.0) == "agy-builder"
    assert cli_worker.routed_role(ov, tmp_path, "b", ids, now=1700.0) == ""  # the hold ran out


def test_a_claude_code_run_parked_on_its_limit_notes_it_for_the_overflow(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    (tmp_path / "state").mkdir()
    monkeypatch.setenv("FICHERO_HARNESS_REG", str(tmp_path / "reg"))
    (tmp_path / "harness.toml").write_text('[spend]\nday_usd = 5\nwindow = 1000\nprices = { sonnet = [3, 15] }\n')
    brief = tmp_path / "b.txt"
    brief.write_text("step\n")
    (tmp_path / "wt").mkdir()
    limited = {**session.EMPTY, "started": True, "rate_limited": True}
    procs = run.Procs(start=lambda *a, **k: "%1", alive=lambda p: True, stop=lambda p: None, read=lambda: limited, sleep=lambda s: None)
    assert run.run(tmp_path, tmp_path / "wt", brief, name="w", model="sonnet", procs=procs, out=lambda s: None) == "parked"
    assert "claude-code" in json.loads((tmp_path / "state" / cli_worker.QUOTA_FILE).read_text())
    step, lane = {"step": "1"}, {"id": "b"}
    cli_worker.route(tmp_path, lane, step, "", ["b"])
    assert "routed_role" not in step  # [cli_workers] is not in this harness.toml: the switch is off


def test_the_console_counts_tokens_per_provider():
    day = time.strftime("%Y-%m-%d")
    rows = [{"event": "cost", "ts": f"{day}T10:00:00", "provider": "codex", "tokens": 100, "usd": 0},
            {"event": "cost", "ts": f"{day}T11:00:00", "provider": "codex", "tokens": 50, "usd": 0},
            {"event": "cost", "ts": f"{day}T11:00:00", "provider": "claude-code", "tokens": 7, "usd": 1.5},
            {"event": "cost", "ts": "2000-01-01T11:00:00", "provider": "codex", "tokens": 9, "usd": 0}]
    assert cli_worker.provider_usage(rows) == [{"provider": "claude-code", "sessions": 1, "tokens": 7, "usd": 1.5},
                                            {"provider": "codex", "sessions": 2, "tokens": 150, "usd": 0.0}]
    assert watcher.refusals(watcher.Spend(day_usd=5), "codex", "efficient-codex", "codex") == []


def test_a_run_that_ends_gone_leaves_no_cli_log_behind(tmp_path, monkeypatch):
    monkeypatch.setattr(cli_worker, "LINGER", 0)  # the CLI is reported gone on the first read after it exits
    end, _, _, rows = _go(tmp_path, monkeypatch, 'echo "tokens used: 5"\n')
    assert end == "gone" and [r["tokens"] for r in rows if r["event"] == "cost"][-1] == 5
    assert list((tmp_path / "logs").iterdir()) == [], "the gone end removes the log with no stop call"
