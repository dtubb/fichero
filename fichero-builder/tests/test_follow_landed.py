"""local.loop.follows-landed-code: 2026-11-25 16:41-18:05 every check refused "harness.toml [check]: unknown keys ['swift_tests']"
(alerts 1902-1909): a landing added the key, the loop re-pinned the new rules, and its own checkout still ran the older code."""
from __future__ import annotations

import re
import subprocess
import tomllib
import types
from dataclasses import fields
from pathlib import Path

import pytest

from fichero_builder import check_tool, journal, queue

MSG_1642 = "rules file refused: harness.toml: harness.toml [check]: unknown keys ['swift_tests']"


def g(d, *a):
    return subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def repos(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    eng, live = tmp_path / "engine", tmp_path / "live"
    eng.mkdir()
    g(eng, "init", "-q", "-b", "integration")
    g(eng, "config", "user.email", "t@t"), g(eng, "config", "user.name", "t")
    rules = f'[check]\nengine_repo = "{eng}"\n[land]\nbranch = "integration"\n'
    (eng / "harness.toml").write_text(rules)
    (eng / "fichero-builder" / "fichero_builder").mkdir(parents=True)
    (eng / "fichero-builder" / "fichero_builder" / "x.py").write_text("old = 1\n")
    g(eng, "add", "."), g(eng, "commit", "-qm", "a")
    g(tmp_path, "clone", "-q", str(eng), str(live))
    g(live, "checkout", "-q", "--detach")
    (eng / "harness.toml").write_text(rules.replace("[land]", "future_key = 1\n[land]"))  # the landing adds a [check] key this code does not know
    (eng / "fichero-builder" / "fichero_builder" / "x.py").write_text("new = 2\n")
    g(eng, "commit", "-qam", "b: a new [check] key")
    return eng, live, rules


def _alerts():
    return [r for r in journal.read() if r["event"] == "alert"]


def test_with_follow_on_the_loop_checkout_goes_to_the_landed_tip_and_keeps_its_own_rules(repos):
    eng, live, rules = repos
    mine = rules + "[loop]\nfollow_landed = true\n"
    (live / "harness.toml").write_text(mine)  # the loop's own edits
    assert queue.follow_landed(live, out=lambda s: None).startswith("followed")
    assert g(live, "rev-parse", "HEAD") == g(eng, "rev-parse", "integration")
    assert (live / "fichero-builder" / "fichero_builder" / "x.py").read_text() == "new = 2\n", "the new code is on disk: the code-mark re-exec runs it"
    # #8091: the loop's own edits ride on the tip's rules (the landed [check] key arrives too), never the old file whole
    assert (live / "harness.toml").read_text() == mine.replace("[land]", "future_key = 1\n[land]")
    assert g(live, "diff", "--cached", "--name-only") == "", "the index is left clean"
    assert [r["state"] for r in journal.read() if r["event"] == "loop"] == ["followed"] and not _alerts()
    assert queue.follow_landed(live, out=lambda s: None) == "", "once per tip"


def test_with_follow_off_rules_this_code_refuses_are_one_alert_naming_the_cause(repos):
    eng, live, _ = repos
    assert "unknown keys ['future_key']" in queue.follow_landed(live, out=lambda s: None)
    (a,) = _alerts()
    assert a["what"].startswith(f"the loop runs older code than the landed rules at {g(eng, 'rev-parse', 'integration')[:9]}")
    assert "follow_landed" in a["what"] and g(live, "rev-parse", "HEAD") != g(eng, "rev-parse", "integration"), "not updated"
    queue.follow_landed(live, out=lambda s: None)
    assert len(_alerts()) == 1, "one alert per tip"


def test_a_checkout_with_other_local_changes_is_not_updated_and_says_so(repos):
    eng, live, rules = repos
    (live / "harness.toml").write_text(rules + "[loop]\nfollow_landed = true\n")
    (live / "fichero-builder" / "fichero_builder" / "x.py").write_text("a person's edit\n")
    assert "local changes" in queue.follow_landed(live, out=lambda s: None)
    assert (live / "fichero-builder" / "fichero_builder" / "x.py").read_text() == "a person's edit\n"


def test_an_unknown_check_key_that_the_pinned_package_declares_names_older_code_as_the_cause(tmp_path):
    """The 16:42 refusal said only "unknown keys": the pinned copy's own package declared the key."""
    (tmp_path / "harness.toml").write_text('[check]\nfuture_key = ["xcodebuild"]\n')
    pkg = tmp_path / "fichero-builder" / "fichero_builder"
    pkg.mkdir(parents=True)
    (pkg / "check_tool.py").write_text("class Config:\n    future_key: tuple = ()\n")
    with pytest.raises(ValueError) as e:
        check_tool.load(tmp_path)
    assert str(e.value).startswith("harness.toml [check]: unknown keys ['future_key']: a NEWER builder knows them")
    (pkg / "check_tool.py").write_text("class Config:\n    other: int = 0\n")
    with pytest.raises(ValueError, match=r"unknown keys \['future_key'\]$"):
        check_tool.load(tmp_path)
    assert queue.RULES_NEWER.search(MSG_1642), "the re-exec onto the new code retries a step blocked by the 16:42 refusal"


MSG_2130 = "harness.toml [check].auto: unknown rules ['red-on-base-pure-move'] (known: [...])"


def test_after_a_follow_the_loop_re_execs_at_once_with_chains_running_and_only_a_dev_build_holds_it(repos):
    """2026-11-25 21:2x-21:39, alerts 1938-1948: the loop followed 7ab1780 and waited for a quiet tick that nine busy lanes never
    gave; every check meanwhile refused "[check].auto: unknown rules ['red-on-base-pure-move']". The chains' steps go again from
    queue.json, so after a follow only a dev build's thread holds the re-exec; and a step blocked on that refusal is retried."""
    eng, live, rules = repos
    (live / "harness.toml").write_text(rules + "[loop]\nfollow_landed = true\n")
    assert queue.follow_landed(live, out=lambda s: None).startswith("followed")
    mark = ("older code",)  # code_mark reads the running package: the followed checkout's code differs from it
    busy = types.SimpleNamespace(done=lambda: False)
    chains = {"pool": object(), **{f"lane{i}": busy for i in range(9)}}
    assert not queue.restart_due(mark, live, chains), "without a follow: a running chain still holds it, as before"
    assert queue.restart_due(mark, live, chains, followed=True), "after a follow: at once, nine chains running"
    assert not queue.restart_due(mark, live, chains, [types.SimpleNamespace(is_alive=lambda: True)], followed=True), "a dev build holds it"
    assert queue.RULES_NEWER.search(MSG_2130), "the re-exec retries the steps those refusals blocked"


def test_verify_after_a_landing_runs_in_a_clean_tree_of_the_land_tip_never_the_loops_checkout(repos):
    """2026-11-25 21:37, alert 1950: verify-all after a landing ran in the loop's own checkout (its local harness.toml) and four
    guards and a test went red there that are green on a clean tree of the landed 7ab1780."""
    eng, live, rules = repos
    (live / "harness.toml").write_text(rules + "local_only = 1\n")
    seen = {}

    def run(argv, **k):
        tree = argv[argv.index("--root") + 1]
        seen.update(tree=tree, rules=(Path(tree) / "harness.toml").read_text(), head=g(tree, "rev-parse", "HEAD"), status=g(tree, "status", "--porcelain"))
        return types.SimpleNamespace(returncode=0, stdout="VERIFIED\n", stderr="")
    assert queue.verify_landed(eng, "integration", live, run=run) == (0, "VERIFIED\n")
    assert seen["head"] == g(eng, "rev-parse", "integration") and seen["status"] == "", "the land branch's tip, clean"
    assert "local_only" not in seen["rules"] and "future_key" in seen["rules"], "the landed rules, never the loop's local copy"
    assert str(live) not in seen["tree"] and not Path(seen["tree"]).exists(), "its own tree, removed after"
    assert "verify-landed-" not in g(eng, "worktree", "list")
    rc, out = queue.verify_landed(eng, "no-such-branch", live, run=run)
    assert rc == 1 and out.startswith("NOT VERIFIED")


def test_the_committed_rules_file_loads_and_every_auto_rule_the_code_reads_is_registered():
    """2026-11-25 21:40-21:58: 7f54c6a read "red-on-base-pure-move" in cfg.auto and 7ab1780 listed it in harness.toml, but nothing
    registered it in AUTO_RULES, so the parser refused [check].auto and every check stopped (registered by hand in 30f9d63)."""
    root = Path(__file__).resolve().parents[2]
    c = tomllib.loads((root / "harness.toml").read_text()).get("check", {})
    assert not set(c.get("auto", ())) - set(check_tool.AUTO_RULES), "every [check].auto name is a registered rule"
    assert not set(c) - {f.name for f in fields(check_tool.Config)} - {"test_env"}, "every [check] key is a Config field"
    check_tool.load(root)  # and the parser itself accepts the committed file
    src = "\n".join(p.read_text() for p in (root / "fichero-builder" / "fichero_builder").glob("*.py"))
    read = set(re.findall(r'"([a-z0-9-]+)" (?:not )?in [a-z_.]*auto\b', src))
    assert read and not read - set(check_tool.AUTO_RULES), f"rules the code reads that the parser refuses: {sorted(read - set(check_tool.AUTO_RULES))}"


def test_a_live_check_key_that_differs_from_the_pinned_copy_is_named(tmp_path):
    """local.rules.which-file: [check] is read from the pinned commit copy, so a live-only edit is named at start, one line per key."""
    from fichero_builder import check_tool
    pins = tmp_path / "pins" / "pinned-abcdef1"
    pins.mkdir(parents=True)
    (tmp_path / "harness.toml").write_text(f'[land]\npinned_dir = "{tmp_path / "pins"}"\n[check]\nswift_test_target = "FicheroTests"\nparallel = 2\n')
    (pins / "harness.toml").write_text('[check]\nparallel = 2\n')
    (w,) = check_tool.live_vs_pinned(tmp_path, "abcdef1234")
    assert w.startswith("[check].swift_test_target differs from the pinned pinned-abcdef1") and '"FicheroTests"' in w and "pinned null" in w
    (pins / "harness.toml").write_text('[check]\nswift_test_target = "FicheroTests"\nparallel = 2\n')
    assert check_tool.live_vs_pinned(tmp_path, "abcdef1234") == [] and check_tool.live_vs_pinned(tmp_path, "0000000") == []


def test_a_landing_of_rules_or_docs_alone_is_never_followed(repos):
    """2026-11-27 12:14:55: a config-only commit landed, the loop followed it and re-execed, and train 120535 was lost."""
    eng, live, rules = repos
    (live / "harness.toml").write_text(rules + "[loop]\nfollow_landed = true\n")
    assert queue.follow_landed(live, out=lambda s: None).startswith("followed")
    (eng / "harness.toml").write_text(rules + "# a config-only change\n")
    (eng / "docs.md").write_text("words\n")
    g(eng, "add", "."), g(eng, "commit", "-qm", "config and docs only")
    assert queue.follow_landed(live, out=lambda s: None) == "" and g(live, "rev-parse", "HEAD") != g(eng, "rev-parse", "integration")


def test_the_loop_neither_follows_nor_re_execs_while_a_train_runs(monkeypatch):
    import threading
    stop = threading.Event()
    t = threading.Thread(target=stop.wait, daemon=True)
    t.start()
    monkeypatch.setattr(queue, "TRAIN_THREAD", [t])
    monkeypatch.setattr(queue, "FOLLOWED_AT", [0.0])
    monkeypatch.setattr(queue, "code_mark", lambda root: ("new",))
    assert queue.train_running() and not queue.follow_due()
    assert not queue.restart_due(("old",), "/r", {}, (), followed=True), "after the train's result, not during it"
    stop.set()
    t.join()
    assert queue.follow_due() and queue.restart_due(("old",), "/r", {}, (), followed=True)


def test_a_checkout_moved_by_hand_to_the_landed_tip_counts_as_followed_so_running_chains_never_hold_the_re_exec(repos):
    """2026-11-27 16:51-18:00: the manager moved builder-live to the landed tip by hand. No `followed` was set, so the re-exec waited
    for a tick with no chain running; with steps always in their checks it never came, and the drain held new chains for an hour."""
    eng, live, rules = repos
    g(live, "fetch", "-q", "origin"), g(live, "checkout", "-q", "--detach", "origin/integration")  # the hand move
    assert queue.follow_landed(live, out=lambda s: None).startswith("followed")
    assert [r["state"] for r in journal.read() if r["event"] == "loop"] == ["followed"]
    assert queue.follow_landed(live, out=lambda s: None) == "", "once per tip"
    busy = {"c": types.SimpleNamespace(done=lambda: False)}  # a chain in its check
    assert queue.restart_due(("old",), live, busy, followed=True), "followed: a running chain does not hold the re-exec"


def test_a_follow_within_follow_min_s_of_the_last_waits_for_its_time_and_follow_now_forces_it(repos):
    """Manager 2026-11-27: four follows in 24 min each reset every check queue. One follow per [loop].follow_min_s from the last; a
    held tip is followed once the time is up; `follow.now` forces it."""
    import os
    eng, live, rules = repos
    (live / "harness.toml").write_text(rules + "[loop]\nfollow_landed = true\nfollow_min_s = 1800\n")
    (journal.STATE / "follow.at").touch()  # a follow ten seconds ago
    assert queue.follow_landed(live, out=lambda s: None) == "", "too soon: held"
    assert g(live, "rev-parse", "HEAD") != g(eng, "rev-parse", "integration") and not (journal.STATE / "follow.tip").exists()
    old = (journal.STATE / "follow.at").stat().st_mtime - 1801
    os.utime(journal.STATE / "follow.at", (old, old))
    assert queue.follow_landed(live, out=lambda s: None).startswith("followed"), "the time is up: the held tip is followed"
    (eng / "fichero-builder" / "fichero_builder" / "x.py").write_text("newer = 3\n")
    g(eng, "commit", "-qam", "c")
    assert queue.follow_landed(live, out=lambda s: None) == "", "the follow just now holds the next landing"
    (journal.STATE / "follow.now").touch()
    assert queue.follow_landed(live, out=lambda s: None).startswith("followed") and not (journal.STATE / "follow.now").exists(), "forced, once"


def test_follow_before_refuse_one_followed_row_with_why_rules_newer_and_the_checkout_at_the_tip(repos, monkeypatch):
    """local.safe.follow-before-refuse (#7762): a pinned [check] key only the landed code knows: one `followed` row with
    why = "rules-newer", whatever [loop].follow_min_s says, and a second refusal follows nothing more."""
    eng, live, rules = repos
    (live / "harness.toml").write_text(rules + "[loop]\nfollow_landed = true\nfollow_min_s = 99999\n")
    (journal.STATE / "follow.at").touch()  # a follow just happened: follow_min_s would hold an ordinary one
    monkeypatch.setattr(queue, "FOLLOW_BEFORE_REFUSE", [True])
    monkeypatch.setattr(queue, "FOLLOWED", [False])
    monkeypatch.setattr(queue, "FOLLOWED_AT", [0.0])
    e = ValueError("harness.toml [check]: unknown keys ['future_key']: a NEWER builder knows them (...)")
    assert queue.rules_newer_follow(e, live)
    assert queue.rules_newer_follow(e, live)
    (row,) = [r for r in journal.read() if r["event"] == "loop"]
    assert row["state"] == "followed" and row["why"] == "rules-newer" and not _alerts()
    assert g(live, "rev-parse", "HEAD") == g(eng, "rev-parse", "integration")


def test_a_rollback_pin_moves_the_checkout_holds_it_against_newer_tips_and_release_follows_the_tip(repos, monkeypatch):
    """local.safe.known-good-sha: `builder rollback --to <sha>` writes follow.pin; the follow moves the checkout to it with one
    `loop-rolled-back` alert, follows no newer tip while it stands, and `--release` follows the tip again."""
    from fichero_builder import safety
    eng, live, rules = repos
    (live / "harness.toml").write_text(rules + "[loop]\nfollow_landed = true\n")
    old = g(live, "rev-parse", "HEAD")
    assert queue.follow_landed(live, out=lambda s: None).startswith("followed")
    assert g(live, "rev-parse", "HEAD") == g(eng, "rev-parse", "integration")
    rc, msg = safety.rollback(live, to=old)
    assert rc == 0 and safety.pin()["sha"] == old
    assert queue.follow_landed(live, out=lambda s: None).startswith("followed")
    assert g(live, "rev-parse", "HEAD") == old
    (a,) = [x for x in _alerts() if x["step"] == "loop-rolled-back"]
    assert old[:9] in a["what"]
    (eng / "fichero-builder" / "fichero_builder" / "x.py").write_text("newer = 3\n")
    g(eng, "commit", "-qam", "c: newer still")
    assert queue.follow_landed(live, out=lambda s: None) == "" and g(live, "rev-parse", "HEAD") == old, "held at the pin"
    assert len([x for x in _alerts() if x["step"] == "loop-rolled-back"]) == 1
    assert safety.rollback(live, release=True)[0] == 0 and not safety.pinned()
    assert queue.follow_landed(live, out=lambda s: None).startswith("followed")
    assert g(live, "rev-parse", "HEAD") == g(eng, "rev-parse", "integration")


def test_while_rolled_back_an_unknown_check_key_is_one_rules_row_not_a_refusal(tmp_path, monkeypatch):
    from fichero_builder import safety
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(check_tool, "_IGNORED_ROLLED_BACK", set())
    (tmp_path / "harness.toml").write_text('[check]\nparallel = 3\nfuture_key = 1\n')
    with pytest.raises(ValueError, match="unknown keys"):
        check_tool.load(tmp_path)
    (tmp_path / "s").mkdir()
    safety._write(safety.PIN_FILE, {"sha": "abc"})
    assert check_tool.load(tmp_path).parallel == 3
    check_tool.load(tmp_path)
    (row,) = [r for r in journal.read() if r["event"] == "rules"]
    assert row["state"] == "ignored-while-rolled-back" and row["key"] == "future_key"


def test_with_follow_before_refuse_a_running_train_does_not_hold_the_follow(monkeypatch):
    """Live 2026-12-14: trains back to back kept follow_due false from 18:25; follow.now was never read."""
    monkeypatch.setattr(queue, "FOLLOWED_AT", [0.0])
    monkeypatch.setattr(queue, "train_running", lambda: True)
    monkeypatch.setattr(queue, "FOLLOW_BEFORE_REFUSE", [False])
    assert not queue.follow_due(), "unset: today, the train holds it"
    monkeypatch.setattr(queue, "FOLLOW_BEFORE_REFUSE", [True])
    assert queue.follow_due()
    assert not queue.restart_due(("old",), ".", {}, followed=True) or queue.check_tool.runner_waiting(), "the re-exec still waits for the train"


def test_the_loop_asks_follow_landed_at_every_due_tick_even_after_a_follow(monkeypatch):
    """Live 2026-12-18: a hand restart onto a moved checkout made the first follow "followed (already there)"; `FOLLOWED[0] or
    follow_landed(...)` then never called follow_landed again, so follow.tip stayed at 08885b714, a touched follow.now was never read,
    and 9fc90a80f waited for a hand restart (00:13-06:00 the same, after 6f88aead8). The call comes first; FOLLOWED only accumulates."""
    import ast
    import inspect
    src = inspect.getsource(queue.run)
    (node,) = [n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "FOLLOWED[0]"]
    first = node.value.values[0] if isinstance(node.value, ast.BoolOp) else node.value
    assert "follow_landed(" in ast.unparse(first), "follow_landed is evaluated before FOLLOWED[0], so `or` never skips it"


def test_a_follow_with_no_edits_of_its_own_takes_the_tip_rules_as_landed(repos):
    """#8091 (12-18: the committed [train] never ran because a follow kept the loop's file whole): no hand edit = the landed rules."""
    eng, live, rules = repos
    (eng / "harness.toml").write_text(rules + "[loop]\nfollow_landed = true\n")
    g(eng, "commit", "-qam", "b2: the rules the loop runs")
    g(live, "fetch", "-q", "origin"), g(live, "checkout", "-q", "--detach", "origin/integration")  # live == committed: nothing to carry
    (eng / "fichero-builder" / "fichero_builder" / "x.py").write_text("newer = 3\n")
    (eng / "harness.toml").write_text(rules + "[loop]\nfollow_landed = true\n[train]\nmin_steps = 2\n")
    g(eng, "commit", "-qam", "c: [train] changes")
    assert queue.follow_landed(live, out=lambda s: None).startswith("followed")
    assert (live / "harness.toml").read_text() == (eng / "harness.toml").read_text()
    assert g(live, "status", "--porcelain", "--untracked-files=no") == "" and not _alerts()


def test_edits_that_clash_with_the_landed_rules_keep_the_old_file_whole_and_are_one_alert(repos):
    eng, live, rules = repos
    mine = rules.replace('branch = "integration"', 'branch = "integration"  # the loop\'s own note') + "[loop]\nfollow_landed = true\n"
    (live / "harness.toml").write_text(mine)
    (eng / "fichero-builder" / "fichero_builder" / "x.py").write_text("newer = 3\n")
    (eng / "harness.toml").write_text(rules.replace("[land]", "future_key = 1\n[land]").replace('"integration"', '"integration"  # landed note'))
    g(eng, "commit", "-qam", "c: the same line changed")
    assert queue.follow_landed(live, out=lambda s: None).startswith("followed"), "the code still moves"
    assert g(live, "rev-parse", "HEAD") == g(eng, "rev-parse", "integration")
    assert (live / "harness.toml").read_text() == mine, "a patch that does not apply keeps the old file whole, no conflict markers"
    assert g(live, "diff", "--cached", "--name-only") == "", "the index is left clean"
    got = _alerts()
    assert len(got) == 1 and "loop-rules" in got[0]["id"] and "do not apply" in str(got[0])
    assert queue.follow_landed(live, out=lambda s: None) == "" and len(_alerts()) == 1, "one alert a tip"
