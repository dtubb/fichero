"""#8220: a review is shown each line by a short number (`L1`..), not a 32-hex id, and the ids are put back in the
answer before it is saved; a structured chat marks its system prompt cacheable on the providers that cache by marker."""
from __future__ import annotations

import asyncio
from unittest.mock import MagicMock, patch

import pytest
from pydantic import BaseModel

from fichero_server.llm import LLMConfig, chat_structured
from fichero_server.workflows.tools import transcribe_review as tr

LINES = 35
IDS = [f"{i * 7919:032x}" for i in range(1, LINES + 1)]
PAGE = "\n".join(f"{i} | 10 20 300 40 | kraken | 0.8{n % 10} | línea {n} del folio" for n, i in enumerate(IDS, 1))
ASKED = "\n".join(f"{i} | uncertain | línea {n} del folio" for n, i in enumerate(IDS, 1))


def _tokens(text: str) -> int:
    return len(text) // 4 + 1  # the module's own ~4 characters a token


def test_a_35_line_page_is_sent_and_answered_in_fewer_tokens_with_the_same_answer():
    short, ids = tr.short_line_ids(PAGE)
    assert not tr._HEX_ID.search(short) and short.startswith("L1 | ") and len(ids) == LINES
    answer = "\n".join(f"L{n} | uncertain | línea {n} del folio" for n in range(1, LINES + 1))
    assert tr.restore_line_ids(answer, ids) == ASKED  # outputs unchanged
    before_in, after_in = _tokens(PAGE), _tokens(short)
    before_out, after_out = _tokens(ASKED), _tokens(answer)
    print(f"input tokens {before_in} -> {after_in}; output tokens {before_out} -> {after_out}")
    assert after_in < before_in * 0.8 and after_out < before_out * 0.8


def test_ids_named_elsewhere_in_the_context_are_shortened_and_an_unlisted_number_stays_untied():
    context = f"{PAGE}\n\n- {IDS[0]}: Latin\ntheir version of {IDS[1]}: x"
    short, ids = tr.short_line_ids(context)
    assert "- L1: Latin" in short and "their version of L2: x" in short
    assert tr.restore_line_ids("L99 | certain | x", ids) == "L99 | certain | x"


def test_a_list_of_pages_is_numbered_once_across_the_pages():
    short, ids = tr.short_line_ids([PAGE, f"{'f' * 32} | 1 2 3 4 | k | - | z"])
    assert short[1].startswith(f"L{LINES + 1} | ") and ids[f"L{LINES + 1}"] == "f" * 32


pytestmark = pytest.mark.usefixtures("cloud_call_project")  # a cloud call runs under a project that said yes


class _Out(BaseModel):
    answer: str = ""


@pytest.mark.parametrize(("provider", "marked"), [("anthropic", True), ("openrouter", True), ("openai", False)])
def test_chat_structured_marks_the_system_prompt_only_where_a_marker_caches(provider, marked):
    seen: list = []

    async def capture(messages):
        seen.extend(messages)
        return _Out(answer="ok")

    structured = MagicMock()
    structured.ainvoke = capture
    base = MagicMock()
    base.with_structured_output = MagicMock(return_value=structured)
    with patch("fichero_server.llm.get_langchain_model", return_value=base):
        asyncio.run(chat_structured(prompt="p", schema=_Out, config=LLMConfig(provider=provider, model="m"),
                                    system="shared instructions"))
    content = seen[0].content
    if marked:
        assert content == [{"type": "text", "text": "shared instructions", "cache_control": {"type": "ephemeral"}}]
    else:
        assert content == "shared instructions"
