"""The five canvas.* audited actions are agent tools: the chat is offered each one, and a call to one is held until the
person confirms it (#3093, #1847)."""

from __future__ import annotations

import pytest

from fichero_server.actions.chat_tools import chat_agent_tools, tool_name_for

CANVAS_WRITE_ACTIONS = [
    "canvas.layout.save",
    "canvas.arrange",
    "canvas.item.create",
    "canvas.item.update",
    "canvas.item.delete",
]


@pytest.mark.parametrize("action", CANVAS_WRITE_ACTIONS)
def test_canvas_write_action_is_offered_to_the_chat(action: str) -> None:
    import fichero_server.api.main  # noqa: F401  (registers every action)

    assert tool_name_for(action) in {t["function"]["name"] for t in chat_agent_tools()}
