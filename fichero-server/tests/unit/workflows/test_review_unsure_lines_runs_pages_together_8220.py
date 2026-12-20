"""#8220: the unsure-lines review asks its pages through a bounded pool, not one after another, and a hosted
model's page takes a remote slot (`vision_slot(remote=)`) so it never waits on Kraken's memory gate.

A stubbed 50 ms `re_ask` over 50 pages: one at a time takes ~2.5 s, a pool of 12 takes about five rounds.
"""
from __future__ import annotations

import asyncio
import contextlib
import time
from types import SimpleNamespace

from fichero_server.llm import LLMConfig
from fichero_server.workflows import builder
from fichero_server.workflows.tools import transcribe_review as tr

PAGES = 50
ASK_SECONDS = 0.05


def _stub(monkeypatch, provider, ask):
    import PIL.Image

    from fichero_server.api.routes.document import segment_readings
    from fichero_server.db import db_manager
    from fichero_server.llm import re_ask_lines, working_lines
    from fichero_server import models
    from fichero_server.models import segments

    class Row:
        def __init__(self, i):
            self.id = f"{i:032x}"

    class Art:
        def __init__(self, **kw):
            self.id = f"art-{kw['document_id']}"

    db = SimpleNamespace(get=lambda *_: SimpleNamespace(path="p.png", name="p"), save=lambda *_: None)
    monkeypatch.setattr(db_manager, "get_database", lambda _p: db)
    rows = SimpleNamespace(lines=[Row(1)], page_size=lambda _img: (10, 10), frame=None)
    monkeypatch.setattr(working_lines, "working_lines", lambda _db, _id: rows)
    monkeypatch.setattr(working_lines, "in_pixels", lambda *_: {"polygon": []})
    monkeypatch.setattr(segment_readings, "counting_texts", lambda *_: {})
    monkeypatch.setattr(segments, "segments_with_ancestors", lambda *_: {})
    monkeypatch.setattr(segments, "effective_orientation", lambda *_: 0)
    monkeypatch.setattr(models, "Artifact", Art)
    monkeypatch.setattr(re_ask_lines, "re_ask", ask)
    monkeypatch.setattr(PIL.Image, "open", lambda _p: contextlib.nullcontext(object()))
    monkeypatch.setattr(tr, "_answered_by", lambda *_: set())
    monkeypatch.setattr(tr, "_lines_on_current_image", lambda _db, _page, asked, frame: ("p.png", asked, frame))
    monkeypatch.setattr(builder, "_vision_fan_out_sem", None)
    monkeypatch.setattr(builder, "_remote_vision_sem", None)
    prior = [f"{1:032x} | text"] * PAGES
    docs = [{"id": str(i)} for i in range(PAGES)]
    files = [f"f{i}.png" for i in range(PAGES)]
    config = LLMConfig(provider=provider, model="m")
    return lambda: tr._review_unsure_lines(prior, docs, files, config, {"library_path": "lib"}, {})


def test_fifty_pages_are_asked_together_and_in_page_order(monkeypatch):
    peak = now = 0

    async def ask(*_a, **_k):
        nonlocal peak, now
        now += 1
        peak = max(peak, now)
        await asyncio.sleep(ASK_SECONDS)
        now -= 1
        return {f"{1:032x}": "read"}, []

    run = _stub(monkeypatch, "google", ask)
    start = time.perf_counter()
    result = asyncio.run(run())
    elapsed = time.perf_counter() - start

    assert elapsed < PAGES * ASK_SECONDS / 2, elapsed  # one at a time is 2.5 s; 12 at once ~0.3 s plus first imports
    assert peak == builder.REMOTE_VISION_FAN_OUT_CONCURRENCY
    assert [r["file"] for r in result["results"]] == [f"f{i}.png" for i in range(PAGES)]
    assert len(result["artifacts"]) == PAGES and result["lines_sent"] == PAGES


def test_a_hosted_page_never_asks_kraken_how_many_pages_fit(monkeypatch):
    from fichero_server.llm import kraken_runtime

    asked_kraken = []
    monkeypatch.setattr(kraken_runtime, "page_fan_out", lambda *a: asked_kraken.append(a) or 1)
    monkeypatch.setattr(builder, "_local_in_flight", 1)

    async def ask(*_a, **_k):
        await asyncio.sleep(0)
        return {f"{1:032x}": "read"}, []

    asyncio.run(_stub(monkeypatch, "google", ask)())
    assert asked_kraken == []
