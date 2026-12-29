"""Kraken reads in a child process, so its memory leaves with it (`recipes-run.memory.kraken-in-its-own-child`, #6861).

The three raw reads (`_segment_raw`, `_recognize_raw`, `_read_given_raw`) are replaced by fakes in this process; the child
is forked from it, so it runs the fakes. The pages go through the public entry points (`segment_lines`, `read_given_lines`).
"""
from __future__ import annotations

import os

import pytest

from fichero_server.llm import kraken_child, kraken_runtime as kr

REAL_IN_USE = kraken_child.in_use


@pytest.fixture(autouse=True)
def child_mode(monkeypatch):
    monkeypatch.setattr(kraken_child, "in_use", lambda: True)
    monkeypatch.setattr(kr, "require_installed", lambda: None)
    monkeypatch.setattr(kr, "assert_memory_available_for_kraken", lambda *a, **k: None)
    monkeypatch.setattr(kr, "set_page_priority", lambda person: ("balanced", "utility", 1))
    monkeypatch.setattr(kraken_child, "cap_torch_threads", lambda threads: None)
    kr._RESIDENT.clear()
    wanted, megapixels = kr._WANTED.get(), kr._PAGE_MEGAPIXELS.get()
    yield
    kr.release_resident_models("test over")
    kr._WANTED.set(wanted)  # a page's notes live in the caller's context: leave it as found
    kr._PAGE_MEGAPIXELS.set(megapixels)


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def _page(**more):
    return {"width": 1, "height": 1, "lines": [], "regions": [], "boxed_lines": 0, "pid": os.getpid(), **more}


def test_a_page_is_read_by_a_child_and_the_run_end_leaves_no_child_holding_the_model(monkeypatch, tmp_path):
    monkeypatch.setattr(kr, "_segment_raw", lambda image_path, direction=None: _page())
    first = kr.segment_lines(tmp_path / "a.png")
    second = kr.segment_lines(tmp_path / "b.png")
    assert first["pid"] != os.getpid(), "the parent read the page itself"
    assert second["pid"] == first["pid"], "a second page started another child: the model would be loaded again"
    kr._WANTED.set({"segment": "blla"})  # what the next page of lines asks for
    assert kr.kraken_models_resident(), "the engine does not know a child holds the line finder"
    assert _alive(first["pid"])

    kr.release_resident_models("the run ended")
    assert not _alive(first["pid"]), "the child still exists after the release"
    assert not kr.kraken_models_resident()


def test_a_page_past_its_deadline_kills_the_child_fails_in_words_and_the_next_page_reads_in_a_new_child(monkeypatch, tmp_path):
    def fake_segment(image_path, direction=None):
        if "slow" in str(image_path):
            import time

            time.sleep(60)  # the runaway line vectoriser
        return _page()

    monkeypatch.setattr(kr, "_segment_raw", fake_segment)
    monkeypatch.setattr(kraken_child, "PAGE_TIMEOUT_SECONDS", 1.0)
    before = kr.segment_lines(tmp_path / "fine.png")["pid"]
    with pytest.raises(kr.KrakenSegmentationError) as failed:
        kr.segment_lines(tmp_path / "slow.png")
    assert "took more than" in str(failed.value) and "stopped" in str(failed.value), str(failed.value)
    assert not _alive(before), "the child that ran away is still there"
    assert kr.segment_lines(tmp_path / "fine2.png")["pid"] not in (before, os.getpid())


def test_a_child_that_dies_mid_page_fails_that_page_in_words(monkeypatch, tmp_path):
    monkeypatch.setattr(kr, "_segment_raw", lambda image_path, direction=None: os._exit(1))
    with pytest.raises(kr.KrakenSegmentationError, match="stopped"):
        kr.segment_lines(tmp_path / "a.png")


def test_a_refusal_in_the_child_reaches_the_caller_as_the_same_kind_of_error(monkeypatch, tmp_path):
    def fake_segment(image_path, direction=None):
        raise kr.KrakenRuntimeMissingError("Kraken is not bundled in this build")

    monkeypatch.setattr(kr, "_segment_raw", fake_segment)
    with pytest.raises(kr.KrakenRuntimeMissingError, match="not bundled"):
        kr.segment_lines(tmp_path / "a.png")


def test_the_read_lines_keep_their_certainty_across_the_child(monkeypatch, tmp_path):
    def fake_read(image_path, model_path, lines, frame=None):
        return [kr.ReadLine("abc", confidence=0.9, char_confidences=[0.9], char_positions=[0.0]) for _ in lines]

    monkeypatch.setattr(kr, "_read_given_raw", fake_read)
    line = {"id": "l1", "baseline": [[0, 0], [10, 0]], "polygon": [[0, 0], [10, 0], [10, 5]]}
    read = kr.read_given_lines(tmp_path / "a.png", "model.safetensors", [line])
    assert read == ["abc"] and read[0].confidence == 0.9 and read[0].char_positions == [0.0]


def test_without_a_seed_the_engine_reads_in_process_as_before(monkeypatch, tmp_path):
    monkeypatch.setattr(kraken_child, "in_use", REAL_IN_USE)  # the real check: no seed was made in this process
    monkeypatch.setattr(kr, "_segment_raw", lambda image_path, direction=None: _page())
    assert kr.segment_lines(tmp_path / "a.png")["pid"] == os.getpid()


class _NeedsTwoArgs(Exception):
    """Pickles, but cannot be rebuilt from its args: unpickling it in the engine would raise inside `recv`."""

    def __init__(self, what, why):
        super().__init__(f"{what}: {why}")


def test_an_error_that_cannot_be_rebuilt_in_the_engine_reaches_the_caller_in_words_and_the_child_stays(monkeypatch, tmp_path):
    def fake_segment(image_path, direction=None):
        if "bad" in str(image_path):
            raise _NeedsTwoArgs("the line finder", "a torn page")
        return _page()

    monkeypatch.setattr(kr, "_segment_raw", fake_segment)
    before = kr.segment_lines(tmp_path / "fine.png")["pid"]
    with pytest.raises(RuntimeError, match=r"_NeedsTwoArgs: the line finder: a torn page") as failed:
        kr.segment_lines(tmp_path / "bad.png")
    assert not isinstance(failed.value, _NeedsTwoArgs), "the unrebuildable error itself crossed the pipe"
    assert kr.segment_lines(tmp_path / "fine2.png")["pid"] == before, "the child was replaced after a page's own error"
