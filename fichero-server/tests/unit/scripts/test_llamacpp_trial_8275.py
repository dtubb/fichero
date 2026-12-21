"""The llama.cpp-vs-MLX trial script (#8275): its measuring and scoring run offline against a fake runtime."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
_spec = importlib.util.spec_from_file_location("llamacpp_trial", REPO_ROOT / "fichero-server" / "scripts" / "llamacpp_trial.py")
trial = importlib.util.module_from_spec(_spec)
sys.modules["llamacpp_trial"] = trial  # dataclasses look their module up here
_spec.loader.exec_module(trial)

PAGE_XML = """<PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15"><Page>
<TextRegion><TextLine><Coords points="10,20 310,20 310,60 10,60"/><TextEquiv><Unicode>eine Menge von Schaluppen</Unicode></TextEquiv></TextLine>
<TextLine><Coords points="10,70 50,70 50,90 10,90"/></TextLine></TextRegion></Page></PcGts>"""


class FakeRuntime:
    """Answers each image with the text its file name says, and takes a fixed time to the first piece."""

    name = "fake"

    def __init__(self, answers: dict[str, str]):
        self.answers, self.loaded, self.closed = answers, False, False

    def load(self) -> None:
        self.loaded = True

    def generate(self, prompt, image, max_tokens):
        text = self.answers.get(image.name if image else "text", "")
        return trial.Generation(text, first_token_s=0.05, tokens=11, total_s=0.55)

    def close(self) -> None:
        self.closed = True


def test_cer_counts_edits_over_the_reference_after_folding_space_and_unicode():
    assert trial.cer("eine Menge", "eine  Menge") == 0.0
    assert trial.cer("abcd", "abxd") == pytest.approx(0.25)
    assert trial.cer("é", "é") == 0.0  # NFC


def test_page_lines_reads_a_line_with_text_and_skips_one_without():
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        xml = Path(d) / "p.xml"
        xml.write_text(PAGE_XML)
        assert trial.page_lines(xml) == [((10, 20, 310, 60), "eine Menge von Schaluppen")]


def test_measure_reports_the_medians_the_cer_and_closes_the_runtime(tmp_path):
    lines = [tmp_path / "line-00.png", tmp_path / "line-01.png"]
    runtime = FakeRuntime({"line-00.png": "abcd", "line-01.png": "wxyz"})
    result = trial.measure(runtime, "vision", lines=lines, truths=["abcd", "wxyd"], page=lines[0])
    assert runtime.loaded and runtime.closed
    assert result.first_token_ms == pytest.approx(50)
    assert result.tokens_per_s == pytest.approx(10 / 0.5)  # (11 - 1) tokens over the 0.5 s after the first
    assert result.cer == pytest.approx(0.125)  # (0 + 1/4) / 2
    assert result.page_latency_s is not None and result.outputs == ["abcd", "wxyz"]


def test_a_text_task_has_no_cer_and_repeats_the_fixed_prompt():
    result = trial.measure(FakeRuntime({"text": "fixed answer"}), "text")
    assert result.cer is None and result.outputs == ["fixed answer"] * trial.TEXT_REPEATS


def test_agreement_counts_identical_outputs_and_the_cer_between_runtimes():
    a, b = trial.Result("mlx", "vision", outputs=["same", "abcd"]), trial.Result("llama.cpp", "vision", outputs=["same", "abxd"])
    assert trial.agreement(a, b) == {"identical": 0.5, "cer_between": pytest.approx(0.125)}
