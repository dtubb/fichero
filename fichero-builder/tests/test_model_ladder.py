"""#8216, #8188: the smallest model that lands a step starts it, one model up after a red or two empty rounds, never down; a per-kind report."""
from __future__ import annotations

from fichero_builder import journal, models, queue


def test_a_step_is_sized_by_what_its_brief_asks():
    assert models.kind_of("Fix the failing test in fichero-builder/tests/test_x.py") == "test-fix"
    assert models.kind_of("Add a guard scripts/check_foo.py") == "guard"
    assert models.kind_of("Rename load_rows to read_rows everywhere") == "rename"
    assert models.kind_of("Update docs/contributor_manual/specs/a.md bullet b") == "doc-spec"
    assert models.kind_of("Change fichero-builder/fichero_builder/run.py to nudge") == "builder-code"
    assert models.kind_of("Add a page export to fichero-server/src/x.py and fichero-server/src/y.py") == "feature"


def test_small_kinds_start_on_haiku_only_on_the_default_sonnet_builder_and_a_big_brief_is_not_small():
    guard = "Add a guard scripts/check_foo.py"
    assert models.sized_start(guard, "sonnet", []) == "haiku"
    assert models.sized_start(guard, "opus", []) == "" and models.sized_start(guard, "claude-fable-5-2[1m]", []) == ""
    assert models.sized_start("Add a page export to fichero-server/src/x.py", "sonnet", []) == ""
    assert models.sized_start(guard + "\n" + "x" * 7000, "sonnet", []) == ""


def _done(kind, n, green):
    return [{"kind": kind, "sized": "haiku", "ran_on": "haiku", "state": "landed", "fix_rounds": 0 if i < green else 1} for i in range(n)]


def test_a_kind_under_60_percent_first_time_green_over_10_steps_starts_one_model_up():
    guard = "Add a guard scripts/check_foo.py"
    assert models.sized_start(guard, "sonnet", _done("guard", 10, 6)) == "haiku"
    assert models.sized_start(guard, "sonnet", _done("guard", 10, 5)) == ""
    assert models.sized_start(guard, "sonnet", _done("guard", 9, 0)) == "haiku", "fewer than 10 steps: no verdict yet"
    assert models.sized_start(guard, "sonnet", _done("rename", 10, 0)) == "haiku", "another kind's record does not count"


def test_the_model_goes_up_after_a_red_or_two_rounds_with_no_commit_and_never_down():
    s = {"sized": "haiku", "fix_rounds": 0, "rounds": 1, "head": ""}
    assert models.step_model(s, "sonnet") == "haiku"
    assert models.step_model({**s, "fix_rounds": 1}, "sonnet") == "sonnet"
    assert models.step_model({**s, "rounds": 2}, "sonnet") == "sonnet"
    assert models.step_model({**s, "rounds": 2, "head": "abc"}, "sonnet") == "haiku"
    assert models.step_model({"sized": "sonnet", "fix_rounds": 5}, "sonnet") == "opus"
    assert models.step_model({"sized": "opus", "fix_rounds": 5}, "opus") == "opus"
    assert models.step_model({"fix_rounds": 3}, "sonnet") == "sonnet", "an unsized step runs on its lane's model"


def test_the_report_gives_each_kind_and_model_its_rate_rounds_time_cost_and_reading():
    steps = [{"kind": "guard", "ran_on": "haiku", "state": "landed", "fix_rounds": 0, "rounds": 1, "seconds": 100, "usd": 0.2, "tokens_first": 1000},
             {"kind": "guard", "ran_on": "haiku", "state": "landed", "fix_rounds": 1, "rounds": 2, "seconds": 300, "usd": 0.6, "tokens_first": 3000},
             {"kind": "guard", "ran_on": "sonnet", "state": "landed", "fix_rounds": 0, "rounds": 1, "seconds": 50, "usd": 1.0, "tokens_first": 500},
             {"kind": "feature", "ran_on": "sonnet", "state": "queued"}]
    rows = {(r["kind"], r["model"]): r for r in models.report(steps)}
    assert set(rows) == {("guard", "haiku"), ("guard", "sonnet")}
    h = rows[("guard", "haiku")]
    assert (h["steps"], h["first_green"], h["rounds"], h["seconds"], h["usd"], h["tokens_first"]) == (2, 0.5, 1.5, 200, 0.4, 2000)


def test_a_queued_step_carries_its_kind_and_size(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    b = tmp_path / "b.txt"
    b.write_text("Add a guard scripts/check_foo.py\n")
    queue.add("m1", str(tmp_path), "1.1", str(b), [7])
    s = queue.load()[0]["steps"][0]
    assert (s["kind"], s["sized"]) == ("guard", "haiku")
    queue.add("m2", str(tmp_path), "1.1", str(b), [7], role="opus-builder")
    assert queue.load()[1]["steps"][0]["sized"] == "", "a role that asks for its model is never sized down"


def test_a_sized_steps_fix_round_after_a_red_goes_to_a_new_session_on_the_model_up(tmp_path, monkeypatch):
    monkeypatch.setattr(queue.journal, "STATE", tmp_path)
    def run():
        lane = {"id": "a", "seq": 0, "feed": ""}
        s = {"step": "1.1", "rounds": 0, "brief": str(tmp_path / "b"), "head": "abc", "sized": "haiku", "ran_on": "haiku"}
        (tmp_path / "b").write_text("brief")
        sent, moves = [], []
        procs = queue.Procs(start=None, alive=lambda h: True, send=lambda ln, t: sent.append(t), rebase=None, row=None, chain=None, landed=None, end_of=None, stop=None)
        queue.send_fix(lane, s, "fix it", "f", "red", procs, {"a": "live"}, lambda x, st, why: moves.append(st))
        return sent, moves
    sent, moves = run()
    assert sent == [] and moves == ["queued"], "a red check moves the sized step one model up: a new session"


def test_an_unsized_step_on_a_non_sonnet_lane_gets_its_fix_round_in_the_live_session(tmp_path, monkeypatch):
    monkeypatch.setattr(queue.journal, "STATE", tmp_path)
    (tmp_path / "b").write_text("brief")
    lane = {"id": "a", "seq": 0, "feed": ""}
    s = {"step": "1.1", "rounds": 0, "brief": str(tmp_path / "b"), "head": "abc", "ran_on": "opus"}
    sent, moves = [], []
    procs = queue.Procs(start=None, alive=lambda h: True, send=lambda ln, t: sent.append(t), rebase=None, row=None, chain=None, landed=None, end_of=None, stop=None)
    queue.send_fix(lane, s, "fix it", "f", "red", procs, {"a": "live"}, lambda x, st, why: moves.append(st))
    assert sent == ["fix it"] and moves == ["sent"]


def test_small_step_starts_on_pi_role_and_escalates_to_builder_after_first_red(tmp_path):
    """local.models.small-start-role-and-pi-prompt: with [models].small_builder declared a small kind starts on that role (a Pi session
    with the assembled system prompt and the worktree's git author); the first red or two empty rounds move it to the builder role.
    Undeclared, a small step starts on haiku as before."""
    import json
    import sys

    from fichero_builder import pi_rpc
    guard = "Add a guard scripts/check_foo.py"
    assert models.sized_start(guard, "sonnet", [], small=True) == "small_builder"
    assert models.sized_start(guard, "sonnet", []) == "haiku"
    assert models.sized_start("Add a page export to fichero-server/src/x.py", "sonnet", [], small=True) == ""
    s = {"sized": "small_builder", "fix_rounds": 0, "rounds": 1, "head": ""}
    assert models.step_role(s) == "small_builder"
    assert models.step_role({**s, "fix_rounds": 1}) == "" and models.step_role({**s, "rounds": 2}) == ""
    assert models.step_role({**s, "rounds": 2, "head": "abc"}) == "small_builder"
    assert models.step_role({"sized": "haiku"}) == "" and models.step_role({}) == ""
    assert models.step_model(s, "sonnet") == "sonnet", "the model comes from the role, not the ladder"
    green = [{"kind": "guard", "sized": "small_builder", "ran_on": "qwen", "state": "landed", "fix_rounds": 0} for _ in range(10)]
    assert models.sized_start(guard, "sonnet", green, small=True) == "small_builder", "first-time-green by fix rounds, not by the ladder's model name"

    out, fake = tmp_path / "out.json", tmp_path / "fake_pi"
    fake.write_text(f"#!{sys.executable}\nimport json, os, sys\nopen({str(out)!r}, 'w').write(json.dumps({{'argv': sys.argv, "
                    "'author': os.environ.get('GIT_AUTHOR_NAME'), 'email': os.environ.get('GIT_COMMITTER_EMAIL')}))\n")
    fake.chmod(0o755)
    pi = pi_rpc.start(tmp_path, root=tmp_path, scratch=tmp_path / "scratch", model="qwen", provider="omlx", session_dir=tmp_path / "s", pi_bin=str(fake))
    pi.proc.wait(timeout=30)
    pi.stop()
    got = json.loads(out.read_text())
    prompt = got["argv"][got["argv"].index("--append-system-prompt") + 1]
    assert "Written-By: qwen using Pi using" in prompt and "Fichero builder worker" in prompt
    assert "jcodemunch" not in prompt, "Pi has no MCP servers: the prompt must not name them"
    assert (got["author"], got["email"]) == ("Claude", "noreply@anthropic.com")


FEATURE = "Add a page export to fichero-server/src/x.py and fichero-server/src/y.py and fichero-server/src/z.py and fichero-server/src/w.py"


def test_writer_ladder_first_session_uses_haiku_a_named_model_wins(tmp_path, monkeypatch):
    """local.models.writer-ladder (#8216): with [loop].writer_ladder, any step of a Sonnet lane starts on ladder[0]; a brief that names a model keeps it."""
    monkeypatch.setattr(journal, "STATE", tmp_path)
    (tmp_path / "harness.toml").write_text('[loop]\nwriter_ladder = ["haiku", "sonnet"]\n')
    for name in ("WRITER_LADDER", "TEST_PYTHON", "PER_STAGE"):  # load_cfg writes these module lists: no state leaks to other tests
        monkeypatch.setattr(queue, name, list(getattr(queue, name)))
    monkeypatch.setattr(queue, "CFG", dict(queue.CFG))
    queue.load_cfg(tmp_path)
    assert queue.WRITER_LADDER[0] == ("haiku", "sonnet")
    ladder = queue.WRITER_LADDER[0]
    assert models.sized_start(FEATURE, "sonnet", [], ladder=ladder) == "haiku"
    assert models.sized_start(FEATURE, "sonnet", [], ladder=()) == "", "no ladder: the lane's model"
    assert models.sized_start(FEATURE + "\nModel: sonnet\n", "sonnet", [], ladder=ladder) == "", "a named model wins"
    assert models.sized_start(FEATURE, "opus", [], ladder=ladder) == ""
    small = "Fix the guard in scripts/check_x.py\nModel: sonnet\n"
    assert models.sized_start(small, "sonnet", [], ladder=ladder) == "" and models.sized_start(small, "sonnet", [], small=True) == "", "a named model wins over the small kinds too"
    b = tmp_path / "b.txt"
    b.write_text(FEATURE)
    queue.add("m1", str(tmp_path), "1.1", str(b), [7])
    s = queue.load()[0]["steps"][0]
    assert (s["sized"], s["ladder"]) == ("haiku", ["haiku", "sonnet"])


def test_writer_ladder_next_session_after_a_send_back_or_restart_uses_sonnet_and_stays():
    s = {"sized": "haiku", "ladder": ["haiku", "sonnet"], "fix_rounds": 0, "rounds": 1, "head": "", "restarts": 0}
    assert models.step_model(s, "sonnet") == "haiku"
    assert models.step_model({**s, "fix_rounds": 1}, "sonnet") == "sonnet"
    assert models.step_model({**s, "restarts": 1}, "sonnet") == "sonnet"
    assert models.step_model({**s, "fix_rounds": 4, "restarts": 2}, "sonnet") == "sonnet", "never back down, never past the ladder's top"
    assert models.step_model({**s, "ran_on": "sonnet"}, "sonnet") == "sonnet", "a reset of restarts and rounds does not send it back down"


def test_the_landed_journal_row_carries_the_model_that_wrote_the_step(tmp_path, monkeypatch):
    from test_queue_verb import Fake, lane, run, steps
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "b1.1").write_text("brief")
    (tmp_path / "b1.2").write_text("brief")
    lane(tmp_path)

    class Haiku(Fake):
        def start(self, ln, st):
            st["ran_on"] = "haiku"
            return super().start(ln, st)
    fake = Haiku()
    run(fake, push=True)
    rows = [r for r in journal.read() if r["event"] == "queue" and r.get("state") == "landed" and r.get("step") == "1.1"]
    assert steps()["1.1"]["state"] == "landed" and rows and rows[0]["model"] == "haiku"


def test_writer_ladder_climbs_the_configured_list():
    s = {"sized": "haiku", "ladder": ["haiku", "opus"], "fix_rounds": 1}
    assert models.step_model(s, "sonnet") == "opus", "the configured ladder, not the fixed one"
    assert models.step_model({**s, "fix_rounds": 0}, "sonnet") == "haiku"


def test_without_the_ladder_a_restart_or_a_higher_ran_on_keeps_the_old_step_model():
    """local.pace.smallest-model-starts-the-step: with no writer ladder only a red or two empty rounds move a sized step up, so the
    findings of a restarted small-kind step still go to its live Haiku session (queue.py loop-tell)."""
    s = {"sized": "haiku", "fix_rounds": 0, "rounds": 1, "head": "", "restarts": 1, "ran_on": "haiku"}
    assert models.step_model(s, "sonnet") == "haiku"
    assert models.step_model({**s, "ran_on": "sonnet", "restarts": 0}, "sonnet") == "haiku"
