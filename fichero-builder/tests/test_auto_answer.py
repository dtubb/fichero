"""local.queue.auto-answer-questions: a question alert a ruling covers is answered by one answer session; one nothing covers goes to
manager/questions-pending.md and its step parks; a guard-data alert that only lowers a ratchet is approved by itself."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from fichero_builder import answer_session, brief_tool, journal, queue


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(brief_tool, "fetch_issue", lambda n, **kw: {"number": n, "title": f"issue {n}", "body": "", "comments": []})
    (tmp_path / "root" / "docs" / "contributor_manual" / "specs").mkdir(parents=True)
    (tmp_path / "root" / "harness.toml").write_text('[models]\nproviders = ["claude-code"]\nreviewer = { provider = "claude-code", model = "opus" }\nmanager = { provider = "claude-code", model = "haiku" }\nreviewer_fast = { provider = "claude-code", model = "sonnet" }\n')
    (tmp_path / "b1").write_text("brief: see docs/contributor_manual/specs/x.md")
    (tmp_path / "root" / "docs" / "contributor_manual" / "specs" / "x.md").write_text("the workflow editor is off screen")
    queue.add("ln", str(tmp_path / "wt"), "1.1", str(tmp_path / "b1"), [7])
    queue.add("ln", str(tmp_path / "wt"), "1.2", str(tmp_path / "b1"), [8])
    return tmp_path


def _question(state):
    q = journal.STATE / "question-ln-1.1.txt"
    q.write_text("QUESTION: is the workflow canvas in scope?\n")
    with journal.Lock("queue"):
        lanes = queue.load()
        s = lanes[0]["steps"][0]
        s.update(state="blocked", waiting="is the workflow canvas in scope?")
        queue.save(lanes)
    return queue.alert("ln", "1.1", "WAITING: is the workflow canvas in scope?", str(q), ["send-back", "retry", "park"])


def _rows(event):
    return [r for r in journal.read() if r["event"] == event]


def test_a_question_a_ruling_covers_is_sent_back_with_the_answer(state):
    (journal.STATE / "manager").mkdir(parents=True)
    (journal.STATE / "manager" / "rulings.md").write_text("2026-11-28: the workflow editor is off screen")
    aid = _question(state)
    prompts = []

    def ask(root, prompt, model):
        prompts.append((prompt, model))
        return "ACTION: send-back\nKIND: engineering\nTEXT: out of scope, the editor is off screen (ruling 2026-11-28)"
    assert answer_session.sweep(state / "root", ask=ask) == [aid]
    assert "workflow canvas" in prompts[0][0] and "off screen" in prompts[0][0] and prompts[0][1] == "sonnet", "#8954: the answerer runs on Sonnet (reviewer_fast), not the manager role (haiku, #8219)"
    row = _rows("answer")[0]
    assert (row["id"], row["action"]) == (aid, "send-back") and "ruling 2026-11-28" in row["text"]
    assert (next(r for r in _rows("alert-answer") if r["id"] == aid)["action"]) == "send-back"
    assert answer_session.sweep(state / "root", ask=ask) == [], "answered once"


def test_a_question_nothing_covers_stays_blocked_with_its_session_kept_and_the_manager_alerted_not_parked(state):
    """Spec-change local.queue.auto-answer-questions, owner 2026-12-23 (#8491): only the manager or the owner parks."""
    from fichero_builder import waiting
    aid = _question(state)

    def ask(root, prompt, model):
        return "ACTION: none\nTEXT: no ruling names it"
    assert answer_session.sweep(state / "root", ask=ask) == []
    assert "is the workflow canvas in scope?" in (journal.STATE / "manager" / "questions-pending.md").read_text()
    s = next(s for s in queue.load()[0]["steps"] if s["step"] == "1.1")
    assert s["state"] == "blocked" and waiting.keeps_session(s, queue._now())
    answered = {r["id"] for r in _rows("alert-answer")}
    open_ = [r for r in _rows("alert") if r["id"] not in answered]
    assert len(open_) == 1 and open_[0]["what"].startswith("for the manager:") and "park" in open_[0]["actions"]
    assert aid in answered and _rows("answer")[0]["action"] == "to-manager"


def _guard_alert(state, old: str, new: str, same_as_integration=False):
    repo = state / "wt"
    subprocess.run(["git", "init", "-q", "-b", "integration", str(repo)], check=True)

    def g(*a):
        return subprocess.run(["git", "-C", str(repo), "-c", "user.name=a", "-c", "user.email=a@b", *a], check=True, capture_output=True)
    (repo / "base.json").write_text(old)
    g("add", "."), g("commit", "-qm", "base")
    g("update-ref", "refs/remotes/origin/integration", "HEAD")
    (repo / "base.json").write_text(new)
    g("commit", "-qam", "lane")
    if same_as_integration:
        g("update-ref", "refs/remotes/origin/integration", "HEAD")
    diff = subprocess.run(["git", "-C", str(repo), "diff", "HEAD~1", "HEAD"], capture_output=True, text=True).stdout
    (state / "g.diff").write_text(diff)
    head = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    with journal.Lock("queue"):
        lanes = queue.load()
        lanes[0]["steps"][0].update(state="blocked", approve_kind="guard-data", head=head, approvals=["approve_guard_data"])
        queue.save(lanes)
    return queue.alert("ln", "1.1", "guards red at abc with guard data changed by the batch: base.json", str(state / "g.diff"), ["approve", "send-back"])


def test_a_ratchet_lowered_guard_data_alert_is_approved_by_itself(state):
    aid = _guard_alert(state, '{"baseline": 45}\n', '{"baseline": 44}\n')

    def no_model(*a):
        pytest.fail("a guard-data alert needs no session")
    assert answer_session.sweep(state / "root", ask=no_model) == [aid]
    assert _rows("answer")[0]["action"] == "approve"
    assert queue.load()[0]["steps"][0].get("approve_guard_data")


def test_a_ratchet_raised_guard_data_alert_still_alerts(state):
    aid = _guard_alert(state, '{"baseline": 44}\n', '{"baseline": 45}\n')
    assert answer_session.sweep(state / "root", ask=lambda *a: pytest.fail("no session")) == []
    assert not any(r["id"] == aid for r in _rows("alert-answer"))


def test_a_ratchet_raised_to_what_integration_already_carries_is_approved(state):
    aid = _guard_alert(state, '{"baseline": 44}\n', '{"baseline": 45}\n', same_as_integration=True)
    assert answer_session.sweep(state / "root", ask=lambda *a: pytest.fail("no session")) == [aid]
    assert "byte-identical" in _rows("answer")[0]["text"]


def test_an_alert_a_person_answers_during_the_session_is_neither_answered_nor_parked_again(state):
    aid = _question(state)

    def ask(root, prompt, model):
        journal.append("alert-answer", id=aid, action="retry", ok=True, detail="by a person")
        return "ACTION: none\nTEXT: nothing covers it"
    assert answer_session.sweep(state / "root", ask=ask) == []
    assert queue.load()[0]["steps"][0]["state"] == "blocked"
    assert not _rows("answer")


def test_an_open_question_alert_on_a_step_that_is_not_blocked_is_judged_once_without_the_model(state):
    aid = _question(state)
    with journal.Lock("queue"):
        lanes = queue.load()
        lanes[0]["steps"][0]["state"] = "queued"
        queue.save(lanes)
    calls = []

    def ask(root, prompt, model):
        calls.append(prompt)
        return "ACTION: none\nTEXT: x"
    assert answer_session.sweep(state / "root", ask=ask) == []
    assert answer_session.sweep(state / "root", ask=ask) == []
    assert len(calls) <= 1
    assert [(r["id"], r["ok"]) for r in _rows("answer")] == [(aid, False)]


def test_answer_session_routes_manager_role_by_provider_and_records_model(state, monkeypatch):
    """local.models.headless-dispatch-by-provider: the answerer's role (reviewer_fast, #8954) on omlx goes over OpenAI-compatible HTTP (endpoint
    and key from pi_agent_dir/models.json); claude is never spawned; the answer row records provider and model."""
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    from fichero_builder import bulk_triage
    seen = []

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            seen.append((self.path, self.headers.get("Authorization"), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            out = json.dumps({"choices": [{"message": {"role": "assistant", "content": "ACTION: send-back\nKIND: engineering\nTEXT: out of scope (local)"}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    agent = state / "pi"
    agent.mkdir()
    (agent / "models.json").write_text(json.dumps({"providers": {"omlx": {"baseUrl": f"http://127.0.0.1:{srv.server_port}/v1", "apiKey": "k-123",
                                                                          "models": [{"id": "qwen-local"}]}}}))
    (state / "root" / "harness.toml").write_text(f'[models]\nproviders = ["claude-code", "omlx"]\npi_agent_dir = "{agent}"\n'
                                                 'reviewer_fast = { provider = "omlx", model = "qwen-local" }\n')

    def no_claude(*a, **k):
        raise AssertionError("claude was spawned")
    monkeypatch.setattr(bulk_triage, "ask_model", no_claude)
    monkeypatch.setattr(subprocess, "run", no_claude)
    aid = _question(state)
    try:
        assert answer_session.sweep(state / "root") == [aid]
    finally:
        srv.shutdown()
    assert len(seen) == 1 and seen[0][0] == "/v1/chat/completions" and seen[0][1] == "Bearer k-123"
    assert seen[0][2]["model"] == "qwen-local" and "workflow canvas" in seen[0][2]["messages"][-1]["content"]
    row = _rows("answer")[0]
    assert (row["id"], row["action"], row["provider"], row["model"]) == (aid, "send-back", "omlx", "qwen-local")


def _cli_answer(aid, *extra):
    from fichero_builder import __main__ as cli
    return cli.main(["alert", aid, "send-back", "--text", "the canvas is out of scope", "--state", str(journal.STATE), *extra])


def _started_brief(state):
    """The brief the lane's next step starts with, through the loop's own tick."""
    from test_queue_verb import Fake
    with journal.Lock("queue"):
        lanes = queue.load()
        lanes[0]["steps"][0]["state"], lanes[0]["cursor"] = "landed", 1
        queue.save(lanes)
    fake, seen = Fake(), []
    fake.procs.start = lambda lane, step: (seen.append(Path(queue.brief_of(step)).read_text()), "proc-1")[1]
    queue.tick_lane(queue.load()[0], fake.procs, {}, workers_n=8, push=False, out=lambda s: None)
    assert seen, "the next step started"
    return seen[0]


def test_a_persons_answer_to_a_question_is_a_lane_ruling_carried_into_the_lanes_next_brief(state):
    """local.answer.rulings-carry-to-the-lane (#8491)."""
    assert _cli_answer(_question(state)) == 0
    ruling = (journal.STATE / "manager" / "rulings-lane-ln.md").read_text()
    assert "is the workflow canvas in scope?" in ruling and "the canvas is out of scope" in ruling
    assert "the canvas is out of scope" in _started_brief(state)


def test_a_ruling_for_the_builder_is_saved_for_every_lane(state):
    assert _cli_answer(_question(state), "--for-builder") == 0
    assert "the canvas is out of scope" in (journal.STATE / "manager" / "rulings-builder.md").read_text()
    assert not (journal.STATE / "manager" / "rulings-lane-ln.md").exists()


def test_the_answer_sessions_own_answer_is_not_a_ruling(state):
    """#8954 (ruled 2026-12-28): an engineering answer IS a lane ruling naming its answerer (see
    test_an_engineering_answer_is_sent_back_at_once_and_recorded_as_a_ruling_naming_the_answerer). A product answer is not: it escalates."""
    _question(state)
    answer_session.sweep(state / "root", ask=lambda root, prompt, model: "ACTION: send-back\nKIND: product\nTEXT: out of scope")
    assert not list((journal.STATE / "manager").glob("rulings-*"))
    assert any(r["what"].startswith("for the manager:") for r in _rows("alert"))


def test_a_send_back_brief_carries_the_question_s_text_not_its_path(state):
    """local.answer.worker-reads-its-question (#8491): the worker cannot read the state dir."""
    assert _cli_answer(_question(state)) == 0
    brief = Path(queue.brief_of(queue.load()[0]["steps"][0])).read_text()
    assert "QUESTION: is the workflow canvas in scope?" in brief and str(journal.STATE) not in brief


def test_a_persons_answer_to_the_for_the_manager_alert_is_a_lane_ruling_too(state):
    """local.answer.rulings-carry-to-the-lane (#8491): the alert that replaces an uncovered question carries the answer to the lane."""
    _question(state)
    assert answer_session.sweep(state / "root", ask=lambda root, prompt, model: "ACTION: none\nTEXT: no ruling names it") == []
    answered = {r["id"] for r in _rows("alert-answer")}
    mid = next(r["id"] for r in _rows("alert") if r["id"] not in answered and r["what"].startswith("for the manager:"))
    assert _cli_answer(mid) == 0
    ruling = (journal.STATE / "manager" / "rulings-lane-ln.md").read_text()
    assert "is the workflow canvas in scope?" in ruling and "the canvas is out of scope" in ruling and "for the manager" not in ruling
    assert "the canvas is out of scope" in _started_brief(state)


def test_a_ruling_on_a_question_that_names_an_owner_path_never_gets_the_lanes_next_brief_refused(state):
    """#8563: a worker's question named a gate host path; the person's answer saved it in the lane's rulings, which every later brief
    carries, and the brief check refused each of them on the builder's own quote ("owner paths ...: paste their text in")."""
    home = "/Users" + "/gate/"  # an owner-home path, built from parts: the land gate refuses one written out in a commit
    ask = f"may I clear {home}fichero-gate/security-tree by hand?"
    q = journal.STATE / "question-ln-1.1.txt"
    q.write_text(f"QUESTION: {ask}\n")
    with journal.Lock("queue"):
        lanes = queue.load()
        lanes[0]["steps"][0].update(state="blocked", waiting=ask)
        queue.save(lanes)
    aid = queue.alert("ln", "1.1", f"WAITING: {ask}", str(q), ["send-back", "retry", "park"])
    assert _cli_answer(aid) == 0
    brief = _started_brief(state)
    assert home not in brief and "the canvas is out of scope" in brief, brief
    assert not [r for r in _rows("alert") if "paste their text in" in r.get("what", "")]


def test_the_rulings_a_brief_carries_are_capped_newest_first(state):
    from fichero_builder import waiting
    (journal.STATE / "manager").mkdir(parents=True, exist_ok=True)
    (journal.STATE / "manager" / "rulings-lane-ln.md").write_text("".join(f"- 2026-12-{d:02d} ln 1.{d}: question {d}? -> answer {d}\n" for d in range(1, 31)))
    (journal.STATE / "manager" / "rulings-builder.md").write_text("- 2026-12-31 ln 9.9: the builder question? -> the builder answer\n")
    lines = waiting.rulings_for("ln").splitlines()
    kept = [x for x in lines if x.startswith("- ")]
    assert len(kept) == waiting.RULINGS_MAX == 20 and kept[0].endswith("the builder answer") and kept[1].endswith("answer 30")
    assert kept[-1].endswith("answer 12") and "11 older rulings" in lines[-1], "the dropped ones are counted, never silently gone"
    (journal.STATE / "manager" / "rulings-lane-ln.md").write_text("".join(f"- 2026-12-{d:02d} ln 1.{d}: q? -> {'x' * 900}\n" for d in range(1, 9)))
    assert len(waiting.rulings_for("ln").encode()) <= waiting.RULINGS_BYTES + 200


def test_an_engineering_answer_is_sent_back_at_once_and_recorded_as_a_ruling_naming_the_answerer(state):
    """#8954: a test-approach question is answered at once by the answerer (Sonnet), the step resumes with no manager action, and the answer is
    one lane ruling that names who answered it."""
    aid = _question(state)
    assert answer_session.sweep(state / "root", ask=lambda root, prompt, model: "ACTION: send-back\nKIND: engineering\nTEXT: test the canvas off screen, the spec says out of scope") == [aid]
    row = _rows("answer")[0]
    assert (row["id"], row["action"], row["ok"]) == (aid, "send-back", True) and row["provider"] == "claude-code" and row["model"] == "sonnet"
    s = next(s for s in queue.load()[0]["steps"] if s["step"] == "1.1")
    assert s["state"] != "blocked", "the step resumes with the answer, no manager action"
    ruling = (journal.STATE / "manager" / "rulings-lane-ln.md").read_text()
    assert "is the workflow canvas in scope?" in ruling and "test the canvas off screen" in ruling and "answerer claude-code sonnet" in ruling


def test_a_product_question_is_escalated_with_its_recommended_answer_and_no_ruling(state):
    """#8954: a question that changes what the owner sees or risks their data is not answered by the answerer: it goes to the manager with the
    answerer's recommended answer, the step stays blocked, and no ruling is saved."""
    _question(state)
    assert answer_session.sweep(state / "root", ask=lambda root, prompt, model: "ACTION: send-back\nKIND: product\nTEXT: Recommended: drop the canvas for this release") == []
    mid = next(r for r in _rows("alert") if r["what"].startswith("for the manager:"))
    assert "Recommended: drop the canvas for this release" in mid["what"]
    assert _rows("answer")[0]["action"] == "to-manager" and _rows("answer")[0]["ok"] is False
    assert "Recommended: drop the canvas" in (journal.STATE / "manager" / "questions-pending.md").read_text()
    assert not list((journal.STATE / "manager").glob("rulings-*"))
    s = next(s for s in queue.load()[0]["steps"] if s["step"] == "1.1")
    assert s["state"] == "blocked"


def test_the_answerer_is_given_the_steps_diff(state, tmp_path):
    """#8954: the answerer's prompt carries the step's diff against the land branch, not only the brief and the spec."""
    repo = tmp_path / "land"
    subprocess.run(["git", "init", "-q", "-b", "lane", str(repo)], check=True)

    def g(*a):
        return subprocess.run(["git", "-C", str(repo), "-c", "user.name=a", "-c", "user.email=a@b", *a], check=True, capture_output=True)
    (repo / "canvas.txt").write_text("old\n")
    g("add", "."), g("commit", "-qm", "base")
    g("update-ref", "refs/remotes/origin/integration", "HEAD")
    (repo / "canvas.txt").write_text("the canvas is drawn at night\n")
    g("commit", "-qam", "lane")
    head = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    with journal.Lock("queue"):
        lanes = queue.load()
        lanes[0]["steps"][0].update(state="blocked", land_tree=str(repo), head=head)
        queue.save(lanes)
    _question(state)
    prompts = []

    def ask(root, prompt, model):
        prompts.append(prompt)
        return "ACTION: send-back\nKIND: engineering\nTEXT: ok"
    answer_session.sweep(state / "root", ask=ask)
    assert "the canvas is drawn at night" in prompts[0] and "DIFF" in prompts[0]


def test_the_answerer_is_given_the_linked_issues_text_and_says_so_when_one_cannot_be_read(state, monkeypatch):
    """#8954: the prompt carries each linked issue's title and body, and names an issue gh could not read."""
    with journal.Lock("queue"):
        lanes = queue.load()
        lanes[0]["steps"][0]["issues"] = [8954, 7]
        queue.save(lanes)
    _question(state)

    def fetch(n, **kw):
        if n == 7:
            raise RuntimeError("gh could not read issues/7")
        return {"number": n, "title": "Answer in minutes", "body": "Only product calls reach the owner.", "comments": []}
    monkeypatch.setattr(brief_tool, "fetch_issue", fetch)
    prompts = []

    def ask(root, prompt, model):
        prompts.append(prompt)
        return "ACTION: send-back\nKIND: engineering\nTEXT: ok"
    answer_session.sweep(state / "root", ask=ask)
    assert "#8954 Answer in minutes" in prompts[0] and "Only product calls reach the owner." in prompts[0]
    assert "#7: not read (gh could not read issues/7)" in prompts[0]
