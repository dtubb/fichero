"""vlm_reader asks the model for many line pictures in one generate call and keeps the lines' order (#8314)."""
from __future__ import annotations

import sys
import types

from fichero_server.remote_read import runner


class _Tensor:
    def __init__(self, rows):
        self.rows = rows
        self.shape = (len(rows), 3)

    def __getitem__(self, key):
        return [row[3:] for row in self.rows]


class _Inputs(dict):
    def to(self, _device):
        return self


def test_lines_are_read_in_batches_and_keep_their_order(monkeypatch):
    generate_sizes: list[int] = []

    class Processor:
        tokenizer = types.SimpleNamespace(padding_side="right")

        @classmethod
        def from_pretrained(cls, *a, **k):
            return cls()

        def apply_chat_template(self, *a, **k):
            return "T"

        def __call__(self, text, images, return_tensors, padding):
            assert padding and len(text) == len(images)
            return _Inputs(input_ids=_Tensor([[0, 0, 0, img] for img in images]))

        def batch_decode(self, rows, skip_special_tokens):
            return [f"line {row[0]}" for row in rows]

    class Model:
        device = "cpu"

        @classmethod
        def from_pretrained(cls, *a, **k):
            return cls()

        def generate(self, input_ids, **k):
            generate_sizes.append(len(input_ids.rows))
            return input_ids

    torch = types.SimpleNamespace(bfloat16=1, no_grad=lambda: __import__("contextlib").nullcontext())
    tf = types.SimpleNamespace(AutoProcessor=Processor, AutoModelForImageTextToText=Model)
    monkeypatch.setitem(sys.modules, "torch", torch)
    monkeypatch.setitem(sys.modules, "transformers", tf)
    monkeypatch.setattr(runner, "VLM_BATCH", 4)
    monkeypatch.setattr(runner, "crop_line", lambda image, polygon, orientation=None: polygon[0][0])
    monkeypatch.setattr(runner, "parse_answer", lambda answer, n: [answer] if answer != "line 5" else [])

    read = runner.vlm_reader(None, {"model": "m", "prompt": "p"}, "cpu")
    lines = [{"polygon": [[i, 0]]} for i in range(10)]
    kept = read(object(), lines)

    assert generate_sizes == [4, 4, 2]
    assert [k["text"] for k in kept] == [f"line {i}" for i in range(10) if i != 5]
