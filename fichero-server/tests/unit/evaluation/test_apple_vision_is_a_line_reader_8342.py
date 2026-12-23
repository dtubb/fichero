"""Apple Vision is scored as a line reader in an evaluation, not refused as a generative model (#8342)."""
import asyncio

from fichero_server.models.compute_requests import EvaluationCandidate
from fichero_server.training import evaluation


def test_ask_vision_lets_apple_vision_recognise_without_a_prompt_answer(monkeypatch):
    seen = {}

    async def fake_vision(images, prompt, config, **kwargs):
        seen.update(kwargs)
        return "arma virumque"

    monkeypatch.setattr("fichero_server.llm.vision", fake_vision)
    c = EvaluationCandidate(model="apple-vision", reader="vision", provider="apple")
    assert asyncio.run(evaluation.ask_vision(c, ["data:image/png;base64,AA"], "p")) == "arma virumque"
    assert seen.get("recognition_only_ok") is True


def test_ask_vision_does_not_loosen_a_generative_model(monkeypatch):
    seen = {}

    async def fake_vision(images, prompt, config, **kwargs):
        seen.update(kwargs)
        return "[]"

    monkeypatch.setattr("fichero_server.llm.vision", fake_vision)
    c = EvaluationCandidate(model="some/model", reader="vision", provider="omlx")
    asyncio.run(evaluation.ask_vision(c, ["x"], "p"))
    assert not seen.get("recognition_only_ok")
