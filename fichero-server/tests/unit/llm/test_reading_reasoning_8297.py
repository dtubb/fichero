"""#8297: a reading call asks a hosted model for the least reasoning it allows, and its answer still arrives.

One place decides (`llm/reasoning_policy.py`), from OpenRouter's catalogue: off where the model allows it, the lowest effort
with a raised ceiling where reasoning is mandatory. `llm/vision_call.py` makes the call: a 400 that says reasoning is
mandatory is retried once, an empty answer at its ceiling is retried once with more room, a refusal is raised in the
provider's words, and a finish reason is said once. Every provider here is a fake.
"""
from __future__ import annotations

import asyncio
import itertools
import logging

import pytest
from langchain_core.messages import AIMessage
from PIL import Image

from fichero_server import llm
from fichero_server.llm import LLMConfig, line_reader, reasoning_policy as policy
from fichero_server.llm.failure import classify
from fichero_server.llm.vision_call import ModelRefusedError, ReasoningMandatoryError, one_reason
from fichero_server.media.ocr_geometry import OCRGeometryBox, OCRGeometryLevel, OCRGeometryResult

#: Three rows in the shape of OpenRouter's `/api/v1/models` (2026-12-20), one of each kind.
CATALOGUE = [
    {"id": "maker/must-reason", "supported_parameters": ["reasoning", "max_tokens"],
     "reasoning": {"mandatory": True, "supported_efforts": ["xhigh", "high", "medium", "low"], "default_effort": "medium"}},
    {"id": "maker/may-reason", "supported_parameters": ["reasoning", "max_tokens"],
     "reasoning": {"mandatory": False, "supported_efforts": ["high", "medium", "low", "none"]}},
    {"id": "maker/plain", "supported_parameters": ["max_tokens", "temperature"]},
]
MANDATORY_400 = RuntimeError("Error code: 400 - {'error': {'message': 'Reasoning is mandatory for this endpoint and cannot be "
                             "disabled.', 'code': 400, 'metadata': {'provider_name': None}}}")
_unique = itertools.count()


@pytest.fixture(autouse=True)
def _catalogue():
    policy.set_catalogue(CATALOGUE)
    yield
    policy.set_catalogue(None)


def _config(model: str, **kw) -> LLMConfig:
    return LLMConfig(provider="openrouter", model=model, api_key="k", **kw)


def _answer(text: str, *, finish: str = "stop", out: int = 10, refusal: str | None = None) -> AIMessage:
    return AIMessage(content=text, response_metadata={"finish_reason": finish},
                     additional_kwargs={"refusal": refusal} if refusal else {},
                     usage_metadata={"input_tokens": 100, "output_tokens": out, "total_tokens": 100 + out})


class _Provider:
    """A fake provider: each call takes the next scripted answer (an exception is raised), and the config it was built
    with is kept."""

    def __init__(self, *script):
        self.script, self.configs = list(script), []

    def model_for(self, config):
        provider = self

        class _Model:
            async def ainvoke(self, messages):
                provider.configs.append(config)
                step = provider.script.pop(0)
                if isinstance(step, BaseException):
                    raise step
                return step

        return _Model()


def _vision(monkeypatch, provider: _Provider, config: LLMConfig):
    async def ready(*a, **k):
        return None

    async def once(make_coro, config):  # the retry layer is not what is tested: one send is one send
        return await make_coro()

    monkeypatch.setattr(llm, "get_langchain_model", provider.model_for)
    monkeypatch.setattr(llm, "_ensure_managed_local_provider_ready", ready)
    monkeypatch.setattr(llm, "_enforce_local_only_provider", lambda *a, **k: None)
    monkeypatch.setattr(llm, "_resilient", once)
    prompt = f"Read the page. ({next(_unique)})"  # a prompt of its own: the content cache answers a repeated one
    return asyncio.run(llm.vision(["data:image/png;base64,AAAA"], prompt, config))


# --- the policy ------------------------------------------------------------------------------------------------------------

def test_the_catalogue_says_whether_reasoning_is_required_optional_or_absent():
    assert policy.reasoning_of(_config("maker/must-reason")).mode == policy.REQUIRED
    assert policy.reasoning_of(_config("maker/may-reason")).mode == policy.OPTIONAL
    assert policy.reasoning_of(_config("maker/plain")).mode == policy.NONE
    assert policy.reasoning_of(_config("maker/never-listed")).mode == policy.UNKNOWN


def test_a_reading_call_sends_no_reasoning_where_it_can_be_off_and_the_least_effort_where_it_is_mandatory():
    def sent(model):
        return policy.request_body(policy.reading_config(_config(model)))

    assert sent("maker/may-reason") == {"enabled": False}
    assert sent("maker/must-reason") == {"effort": "low", "exclude": True}, "the lowest effort the model lists"
    assert sent("maker/plain") is None, "a model with no reasoning is sent nothing about it"
    assert sent("maker/never-listed") == {"enabled": False}, "the safe fallback: asked off; a 400 teaches otherwise"


def test_a_mandatory_reasoner_gets_room_for_its_reasoning_on_top_of_the_answer():
    one_line = line_reader.line_call_config(_config("maker/must-reason"), 1)
    assert one_line.max_tokens == line_reader.TOKENS_PER_LINE + 32, "the line reader still cuts the ANSWER's room"
    assert policy.reading_config(one_line).max_tokens == one_line.max_tokens + policy.REQUIRED_HEADROOM
    assert policy.reading_config(line_reader.line_call_config(_config("maker/may-reason"), 1)).max_tokens == one_line.max_tokens


def test_a_step_that_asks_for_an_effort_by_name_and_a_model_elsewhere_are_left_as_they_are():
    asked = _config("maker/must-reason", reasoning_effort="medium")
    assert policy.reading_config(asked) is asked and policy.request_body(asked) == {"effort": "medium"}
    native = LLMConfig(provider="anthropic", model="claude-x", api_key="k")
    assert policy.reading_config(native) is native
    assert policy.request_body(_config("maker/may-reason")) is None, "a call that is not a reading says nothing, as before"


def test_the_request_built_for_openrouter_carries_what_the_policy_decided(monkeypatch):
    monkeypatch.setattr(llm, "_enforce_local_only_provider", lambda *a, **k: None)  # the egress gate is not what is tested

    def extra_body(model, **kw):
        return llm._build_langchain_model(policy.reading_config(_config(model, **kw))).extra_body

    assert extra_body("maker/must-reason") == {"reasoning": {"effort": "low", "exclude": True}}
    assert extra_body("maker/may-reason") == {"reasoning": {"enabled": False}}
    assert extra_body("maker/plain") is None
    # The retry that wants the answer channel ("disabled") no longer asks a mandatory reasoner to switch it off.
    assert extra_body("maker/must-reason", reasoning_effort="disabled") == {"reasoning": {"effort": "low", "exclude": True}}


def test_a_model_learned_to_be_mandatory_is_a_different_model_to_build():
    config = policy.reading_config(_config("maker/never-listed"))
    before = policy.cache_identity(config)
    policy.learn_required(config)
    assert policy.cache_identity(config) != before
    assert policy.request_body(config) == {"effort": "low", "exclude": True}


@pytest.mark.parametrize("model, refused", [("anthropic/claude-haiku-5.5", True), ("openrouter/anthropic/claude-sonnet-5.5", True),
                                            ("google/gemini-4-hydrogen", False), ("qwen/qwen3.6-plus", False)])
def test_a_model_whose_maker_refuses_written_reasoning_is_not_asked_for_it(model, refused):
    assert policy.written_reasoning_mode(_config(model), "long") == ("off" if refused else "long")
    assert policy.written_reasoning_mode(_config(model), "off") == "off"


def test_an_answer_cached_under_one_reasoning_setting_or_seed_is_not_replayed_for_another():
    images, prompt = ["data:image/png;base64,AAAA"], "Read the page."
    plain = llm._vision_cache_key(_config("maker/may-reason"), prompt, images)
    assert plain == llm._vision_cache_key(_config("maker/may-reason"), prompt, images)
    keys = {plain} | {llm._vision_cache_key(_config("maker/may-reason", reasoning_effort=effort), prompt, images)
                      for effort in ("disabled", policy.LEAST, "low", "high")}
    assert len(keys) == 5, "each reasoning setting is its own cache entry"
    seeded = {llm._vision_cache_key(_config("maker/may-reason", extra={"seed": seed}), prompt, images) for seed in (1, 2)}
    assert len(seeded | {plain}) == 3, "and so is each seed"


def test_a_cached_answer_is_not_served_to_a_call_that_asks_for_other_reasoning(monkeypatch):
    provider = _Provider(_answer("sin razonar"), _answer("razonado"))

    async def ready(*a, **k):
        return None

    monkeypatch.setattr(llm, "get_langchain_model", provider.model_for)
    monkeypatch.setattr(llm, "_ensure_managed_local_provider_ready", ready)
    monkeypatch.setattr(llm, "_enforce_local_only_provider", lambda *a, **k: None)
    prompt, images = f"Read the page. ({next(_unique)})", ["data:image/png;base64,AAAA"]

    def ask(**kw):
        return asyncio.run(llm.vision(images, prompt, _config("maker/may-reason", **kw)))

    assert ask() == "sin razonar" and ask() == "sin razonar" and len(provider.configs) == 1, "the same call is cached"
    assert ask(reasoning_effort="high") == "razonado" and len(provider.configs) == 2, "another effort misses the cache"


# --- the call --------------------------------------------------------------------------------------------------------------

def test_every_vision_call_is_sent_with_the_least_reasoning_and_the_raised_ceiling(monkeypatch):
    provider = _Provider(_answer("uno"))
    assert _vision(monkeypatch, provider, _config("maker/must-reason", max_tokens=224)) == "uno"
    (sent,) = provider.configs
    assert sent.reasoning_effort == policy.LEAST and sent.max_tokens == 224 + policy.REQUIRED_HEADROOM


def test_a_400_that_says_reasoning_is_mandatory_is_retried_once_with_the_least_effort(monkeypatch, caplog):
    provider = _Provider(MANDATORY_400, _answer("dos"))
    with caplog.at_level(logging.WARNING, logger="fichero_server.llm.vision_call"):
        assert _vision(monkeypatch, provider, _config("maker/never-listed", max_tokens=1000)) == "dos"
    first, second = provider.configs
    assert policy.request_body(first) == policy.request_body(second) == {"effort": "low", "exclude": True}, "learned"
    assert first.max_tokens == 1000 and second.max_tokens == 1000 + policy.REQUIRED_HEADROOM
    assert "reasoning is mandatory" in caplog.text and "asked once more" in caplog.text


def test_a_second_mandatory_refusal_is_named_and_is_the_models_failure_not_a_bug_in_fichero(monkeypatch):
    provider = _Provider(MANDATORY_400, MANDATORY_400)
    with pytest.raises(ReasoningMandatoryError) as raised:
        _vision(monkeypatch, provider, _config("maker/never-listed"))
    assert len(provider.configs) == 2, "one retry, not a loop"
    failure = classify(raised.value, provider="openrouter")
    assert failure.kind == "model-error" and "requires reasoning" in failure.words and "bug in Fichero" not in failure.fix
    assert classify(MANDATORY_400, provider="openrouter").kind == "model-error", "the bare 400 is not `unexpected` either"


def test_an_empty_answer_at_its_ceiling_is_asked_once_more_with_a_larger_ceiling_and_logged(monkeypatch, caplog):
    ceiling = 224 + policy.REQUIRED_HEADROOM
    provider = _Provider(_answer("", finish="length", out=ceiling), _answer('["tres"]'))
    with caplog.at_level(logging.WARNING, logger="fichero_server.llm.vision_call"):
        assert _vision(monkeypatch, provider, _config("maker/must-reason", max_tokens=224)) == '["tres"]'
    first, second = provider.configs
    assert first.max_tokens == ceiling and second.max_tokens == ceiling + policy.CEILING_STEP
    assert f"whole ceiling of {ceiling}" in caplog.text and f"ceiling of {second.max_tokens}" in caplog.text


def test_an_answer_still_empty_after_the_larger_ceiling_is_returned_as_cut_short_not_asked_a_third_time(monkeypatch):
    provider = _Provider(_answer("", finish="length", out=5000), _answer("", finish="length", out=20000))
    answer = _vision(monkeypatch, provider, _config("maker/must-reason", max_tokens=224))
    assert answer == "" and answer.finish_reason == "length" and len(provider.configs) == 2


def test_a_finish_reason_is_said_once(monkeypatch):
    assert one_reason("content_filtercontent_filter") == "content_filter" and one_reason("lengthlength") == "length"
    assert one_reason("stop") == "stop" and one_reason("") == "" and one_reason(None) == ""
    answer = _vision(monkeypatch, _Provider(_answer("texto", finish="lengthlength")), _config("maker/plain"))
    assert answer.finish_reason == "length"


def test_a_refusal_with_no_answer_is_raised_in_the_providers_words(monkeypatch):
    said = "This request was blocked as it seems to violate the provider's terms."
    provider = _Provider(_answer("", finish="content_filtercontent_filter", out=0, refusal=said))
    with pytest.raises(ModelRefusedError) as raised:
        _vision(monkeypatch, provider, _config("maker/may-reason"))
    assert raised.value.finish_reason == "content_filter" and raised.value.words == said
    assert said in str(raised.value) and "maker/may-reason" in str(raised.value)
    assert classify(raised.value, provider="openrouter").kind == "model-error"
    assert len(provider.configs) == 1, "a refusal repeats: it is not asked again"


# --- the line reader -------------------------------------------------------------------------------------------------------

def _lines(tmp_path, ids):
    path = tmp_path / "p.png"
    height = 30 * len(ids) + 20
    Image.new("RGB", (400, height), "white").save(path)

    def line(sid, y):
        poly = [[10, y], [390, y], [390, y + 20], [10, y + 20]]
        return OCRGeometryBox(text="", bbox=[0.0, y / height, 1.0, 20 / height], level=OCRGeometryLevel.LINE, provider="kraken",
                              model="m", source="working-pass",
                              metadata={"segment_id": sid, "polygon_px": poly, "baseline_px": [[10, y + 15], [390, y + 15]],
                                        "pixel_frame": {"width": 400, "height": height}})

    return str(path), OCRGeometryResult(text="", provider="kraken", model="m", source="working-pass", metadata={},
                                        boxes=[line(s, 10 + 30 * i) for i, s in enumerate(ids)])


def _read(monkeypatch, tmp_path, ids, answer_for):
    async def fake_vision(**kw):
        return answer_for(len(kw["images"]))

    monkeypatch.setattr(llm, "vision", fake_vision)
    path, geometry = _lines(tmp_path, ids)
    return asyncio.run(line_reader.read_lines(path, geometry, _config("maker/must-reason")))


def test_a_reader_that_answers_for_no_line_reports_zero_of_the_lines_found_and_a_failed_read(monkeypatch, tmp_path):
    from fichero_server.recipes.done import NOTHING_FOR_PAGE

    ids = [f"s{i}" for i in range(6)]
    out = _read(monkeypatch, tmp_path, ids, lambda n: "")  # the batch, then each line alone: nothing, every time
    assert out.text == "" and not [b for b in out.boxes if b.text]
    assert out.metadata["lines_read"] == 0 and out.metadata["lines_found"] == 6
    assert out.metadata[line_reader.PARTIAL_READ_KEY] == "maker/must-reason read 0 of 6 lines: 6 got no answer"
    assert out.metadata["lines_unanswered"] == dict.fromkeys(ids, NOTHING_FOR_PAGE), "a failed read, not 'no writing'"
    assert out.metadata[line_reader.NO_WRITING_KEY] == []


def test_a_read_that_misses_a_few_lines_says_how_many_it_read(monkeypatch, tmp_path):
    ids = [f"s{i}" for i in range(6)]
    answers = iter(["not json"] + ['["uno"]', '["dos"]', "", '["cuatro"]', '["cinco"]', '["seis"]'])
    out = _read(monkeypatch, tmp_path, ids, lambda n: next(answers))
    assert out.metadata["lines_read"] == 5
    assert out.metadata[line_reader.PARTIAL_READ_KEY] == "maker/must-reason read 5 of 6 lines: 1 got no answer"
    assert out.metadata["lines_unanswered"] == {"s2": line_reader.NO_ANSWER}


def test_a_full_read_carries_no_partial_mark(monkeypatch, tmp_path):
    out = _read(monkeypatch, tmp_path, ["a", "b"], lambda n: '["uno", "dos"]')
    assert out.metadata["lines_read"] == 2 and line_reader.PARTIAL_READ_KEY not in out.metadata


def test_a_line_the_provider_refuses_says_so_in_the_providers_words_and_the_page_goes_on(monkeypatch, tmp_path):
    def answer(n):
        if n > 1:
            return "not json"
        answer.asked += 1
        if answer.asked == 1:
            raise ModelRefusedError("openrouter", "maker/must-reason", "content_filter", "blocked by policy")
        return '["dos"]'

    answer.asked = 0
    out = _read(monkeypatch, tmp_path, ["a", "b"], answer)
    assert [b.metadata["segment_id"] for b in out.boxes if b.text] == ["b"]
    assert "refused" in out.metadata["lines_unanswered"]["a"] and "blocked by policy" in out.metadata["lines_unanswered"]["a"]


# --- what the person is told -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("said, model", [
    ("Error code: 404 - {'error': {'message': 'anthropic/claude-3-sonnet is no longer available on OpenRouter: no provider "
     "serves this model anymore. See available models at https://openrouter.ai/models', 'code': 404}}", "anthropic/claude-3-sonnet"),
    ("Error code: 404 - {'error': {'message': 'No endpoints found for google/gemini-pro-vision.', 'code': 404}}",
     "google/gemini-pro-vision"),
])
def test_a_404_for_a_retired_model_names_the_model(said, model):
    failure = classify(RuntimeError(said), provider="openrouter")
    assert failure.kind == "model-error"
    assert model in failure.words and "<text>" not in failure.words and "retired or renamed" in failure.words
    assert classify(RuntimeError("Error code: 404 - {'error': {'message': 'gone'}}"), provider="openrouter",
                    model="maker/known").words.startswith("OpenRouter has no model called maker/known")
