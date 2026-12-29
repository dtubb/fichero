"""Kraken's line finder runs on the node's device, not the CPU of a billed GPU node (#8314)."""
import sys
import types
from pathlib import Path

from fichero_server.remote_read import runner


def _fake_kraken(monkeypatch):
    seen = []
    blla = types.ModuleType("kraken.blla")
    blla.segment = lambda image, **kwargs: seen.append(kwargs) or types.SimpleNamespace(lines=[])
    kraken = types.ModuleType("kraken")
    kraken.blla = blla
    monkeypatch.setitem(sys.modules, "kraken", kraken)
    monkeypatch.setitem(sys.modules, "kraken.blla", blla)
    monkeypatch.setattr(runner, "_segmenter", lambda: "segmenter")
    return seen


def test_find_lines_hands_the_device_to_the_segmenter(monkeypatch):
    seen = _fake_kraken(monkeypatch)
    runner.find_lines(object(), "cuda:0")
    assert seen == [{"model": "segmenter", "device": "cuda:0"}]


def test_the_kraken_reader_segments_on_the_device_too(monkeypatch, tmp_path: Path):
    seen = _fake_kraken(monkeypatch)
    tasks = types.ModuleType("kraken.tasks")
    tasks.RecognitionTaskModel = types.SimpleNamespace(load_model=lambda path: types.SimpleNamespace(
        predict=lambda image, segmentation, config: []))
    configs = types.ModuleType("kraken.configs")
    configs.RecognitionInferenceConfig = lambda **kw: kw
    monkeypatch.setitem(sys.modules, "kraken.tasks", tasks)
    monkeypatch.setitem(sys.modules, "kraken.configs", configs)
    read = runner.kraken_reader(tmp_path, {"model_file": "m.mlmodel"}, "cuda:0")
    read(object())
    assert seen == [{"model": "segmenter", "device": "cuda:0"}]
