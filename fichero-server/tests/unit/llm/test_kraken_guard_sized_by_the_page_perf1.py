"""Kraken's memory guard is sized by the page's network megapixels, not a flat 2.5 GB (runner.measured, perf-1)."""
import pytest

from fichero_server.llm import kraken_runtime as kr

GIB = 1024**3


def test_network_megapixels_scale_the_page_to_1800_rows():
    assert kr.network_megapixels(1272, 1800) == 1272 * 1800 / 1e6
    assert abs(kr.network_megapixels(2480, 3508) - 1272 * 1800 / 1e6) < 0.01  # A4 at 300 dpi, the review's portrait page


def test_a_portrait_page_needs_about_1_9_gb_and_a_spread_about_3_4_gb(monkeypatch):
    monkeypatch.delenv(kr._MEMORY_NEED_ENV_VAR, raising=False)
    monkeypatch.setattr(kr, "_RESIDENT", {})
    token = kr._PAGE_MEGAPIXELS.set(kr.network_megapixels(2480, 3508))
    try:
        portrait = kr.kraken_need_bytes() / GIB
        kr._PAGE_MEGAPIXELS.set(kr.network_megapixels(4960, 3508))
        spread = kr.kraken_need_bytes() / GIB
    finally:
        kr._PAGE_MEGAPIXELS.reset(token)
    assert 1.8 < portrait < 2.0 and 3.1 < spread < 3.6


def test_no_page_known_keeps_the_flat_figure_and_the_env_override_wins(monkeypatch):
    monkeypatch.setattr(kr, "_RESIDENT", {})
    monkeypatch.delenv(kr._MEMORY_NEED_ENV_VAR, raising=False)
    assert kr.kraken_need_bytes() == int(2.5 * GIB)
    monkeypatch.setenv(kr._MEMORY_NEED_ENV_VAR, "1000")
    token = kr._PAGE_MEGAPIXELS.set(5.0)
    try:
        assert kr.kraken_need_bytes() == 1000 * 1024 * 1024
    finally:
        kr._PAGE_MEGAPIXELS.reset(token)


def test_segment_lines_sets_the_page_size_for_the_guard(tmp_path):
    from PIL import Image

    path = tmp_path / "p.png"
    Image.new("L", (360, 500)).save(path)
    seen = []

    def stop(op):
        seen.append(kr._PAGE_MEGAPIXELS.get())
        raise RuntimeError("stop")

    try:
        kr.segment_lines(path, run_call=stop)
    except Exception:  # noqa: BLE001 -- the call is stopped after the guard's figure is read
        pass
    assert seen == [kr.network_megapixels(360, 500)]
    assert kr._PAGE_MEGAPIXELS.get() is None  # restored


def _need_with_reader(monkeypatch, reader_gb, resident):
    monkeypatch.delenv(kr._MEMORY_NEED_ENV_VAR, raising=False)
    monkeypatch.setattr(kr, "_RESIDENT", {"segment": ("blla", object()), "read": ("/m/r.mlmodel", object())} if resident else {})
    monkeypatch.setattr("fichero_server.recipes.cards.reader_peak_bytes", lambda path: int(reader_gb * GIB) if path == "/m/r.mlmodel" else None)
    token = kr._WANTED.set({"segment": "blla", "read": "/m/r.mlmodel"})
    size = kr._PAGE_MEGAPIXELS.set(kr.network_megapixels(2480, 3508))
    try:
        return kr.kraken_need_bytes() / GIB
    finally:
        kr._PAGE_MEGAPIXELS.reset(size)
        kr._WANTED.reset(token)


def test_the_guard_counts_the_readers_measured_peak(monkeypatch):
    """`readers.memory.guard-knows-the-reader`: a reader that peaks at 5.7 GB asks 5.7 GB, loaded or not; a reader
    whose peak is smaller than the line finder's figure leaves it as it was."""
    assert _need_with_reader(monkeypatch, 5.7, resident=False) == pytest.approx(5.7)
    assert _need_with_reader(monkeypatch, 5.7, resident=True) == pytest.approx(5.7)
    assert 1.8 < _need_with_reader(monkeypatch, 1.0, resident=False) < 2.0


def test_readers_memory_guard_knows_the_reader_a_big_reader_raises_the_need(monkeypatch):
    """`readers.memory.guard-knows-the-reader`: the page's need counts the reader's measured peak (its card's
    `memory_gb`), cold or loaded; a reader the cards do not name leaves the figure as it was."""
    from fichero_server.recipes.cards import kraken_reader_for

    mccatmus = "kraken-mccatmus"
    assert kraken_reader_for({"zenodo": "10.5281/zenodo.13788177"}) == mccatmus
    monkeypatch.delenv(kr._MEMORY_NEED_ENV_VAR, raising=False)
    monkeypatch.setattr(kr, "_RESIDENT", {})
    monkeypatch.setattr(kr, "recognition_model_path",
                        lambda model_id, home=None: "/models/mccatmus.mlmodel" if model_id == mccatmus else None)
    token = kr._WANTED.set({"read": "/models/mccatmus.mlmodel"})
    try:
        cold = kr.kraken_need_bytes()
        monkeypatch.setattr(kr, "_RESIDENT", {"read": ("/models/mccatmus.mlmodel", object())})
        loaded = kr.kraken_need_bytes()
        kr._WANTED.set({"read": "/models/unknown.mlmodel"})
        monkeypatch.setattr(kr, "_RESIDENT", {})
        unknown = kr.kraken_need_bytes()
    finally:
        kr._WANTED.reset(token)
    assert cold == loaded == int(5.7 * GIB)
    assert unknown == int(2.5 * GIB)
