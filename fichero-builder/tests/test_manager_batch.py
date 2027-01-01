"""#9266: each manager batch is a fresh session whose prompt opens with the script-written handoff, and whose call is one turn."""
import types

from fichero_builder import answer_session, handoff, manager_batch


def test_a_batch_prompt_opens_with_the_handoff_and_keeps_the_batch_whole():
    out = manager_batch.with_handoff("## Priorities (open steps)\n- a-1 s1: queued\n", "the question: is it green?")
    assert out.startswith("## Priorities (open steps)\n- a-1 s1: queued\n")
    assert out.endswith("the question: is it green?")


def test_the_turn_limit_is_one_turn_for_a_tool_free_batch():
    assert manager_batch.TURN_LIMIT == 1


def test_an_escalation_ask_is_sent_with_the_handoff_in_front(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(handoff, "gather", lambda root: "## Standing rulings\n- wb-9266: the handoff is by script.\n")

    def fake_ask(root, prompt, model):
        seen.append(prompt)
        return "send-back: fix it"

    answer_session.ask_role(fake_ask, tmp_path, "QUESTION: is the step green?", types.SimpleNamespace(model="the-model"))
    assert seen and seen[0].startswith("## Standing rulings\n- wb-9266: the handoff is by script.\n")
    assert seen[0].endswith("QUESTION: is the step green?")


def test_a_claude_batch_is_asked_with_the_turn_limit(tmp_path, monkeypatch):
    from fichero_builder import bulk_triage
    seen = {}
    monkeypatch.setattr(bulk_triage, "ask_model", lambda root, prompt, model, **kw: seen.update(kw) or "send-back: fix it")
    answer_session._ask(tmp_path, "the prompt", types.SimpleNamespace(provider="claude-code", model="the-model"))
    assert seen == {"max_turns": manager_batch.TURN_LIMIT}
