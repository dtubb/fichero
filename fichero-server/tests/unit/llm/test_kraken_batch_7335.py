"""Kraken's batcher with a FAKE model (#7335): one load per run, batches of 6 to 8 pages through regions, lines and read,
post-processing in a pool of cores minus one, and Activity's words. The real Kraken's speed is measured on a Mac with Kraken."""

from __future__ import annotations

import threading

import pytest

from fichero_server.llm import kraken_batch
from fichero_server.llm.kraken_batch import (
    PAGE_BYTES,
    PageBatcher,
    batch_size,
    pages_at_a_time_words,
)

ROOMY = 64 * PAGE_BYTES


class FakeKraken:
    """The model's call shape; counts how it was loaded and records each call's batch."""

    loads = 0

    def __init__(self):
        self.calls: list[tuple[str, int]] = []

    @classmethod
    def load(cls):
        cls.loads += 1
        cls.last = cls()
        return cls.last

    def find_regions(self, pages):
        self.calls.append(("regions", len(pages)))
        return [f"R:{p}" for p in pages]

    def find_lines(self, pages, regions):
        assert list(regions) == [
            f"R:{p}" for p in pages
        ]  # the regions of THIS batch flow in
        self.calls.append(("lines", len(pages)))
        return [f"L:{p}" for p in pages]

    def read_lines(self, pages, lines):
        assert list(lines) == [f"L:{p}" for p in pages]
        self.calls.append(("read", len(pages)))
        return [f"T:{p}" for p in pages]


@pytest.fixture(autouse=True)
def _reset():
    FakeKraken.loads = 0


def _batcher(cores=8, free=ROOMY, pressure=lambda: False):
    return PageBatcher(
        FakeKraken.load, cores=cores, free_bytes=lambda: free, under_pressure=pressure
    )


def test_one_model_load_for_a_whole_run_and_pages_come_back_in_order():
    pages = [f"p{i}.png" for i in range(30)]
    out = _batcher().run(pages, lambda page, text: (page, text))
    assert FakeKraken.loads == 1
    assert out == [(p, f"T:{p}") for p in pages]


def test_batches_are_six_to_eight_pages_through_the_three_stages():
    pages = [f"p{i}" for i in range(30)]
    _batcher(cores=8).run(pages, lambda page, text: text)
    calls = FakeKraken.last.calls
    assert [stage for stage, _ in calls] == [
        "regions",
        "lines",
        "read",
    ] * 4  # 8 + 8 + 8 + 6
    sizes = [n for stage, n in calls if stage == "regions"]
    assert sizes == [8, 8, 8, 6] and all(6 <= n <= 8 for n in sizes)
    assert [n for stage, n in calls if stage != "regions"] == [
        n for n in sizes for _ in range(2)
    ]


@pytest.mark.parametrize("cores, size", [(2, 6), (6, 6), (7, 7), (10, 8)])
def test_the_batch_is_sized_from_the_cores(cores, size):
    assert batch_size(cores, ROOMY, False) == size


def test_the_batch_shrinks_to_what_the_free_memory_holds_and_under_pressure():
    assert batch_size(8, 3 * PAGE_BYTES + 1, False) == 3
    assert batch_size(8, 0, False) == 1 and batch_size(8, None, False) == 1
    assert batch_size(8, ROOMY, True) == 4


def test_a_run_that_meets_pressure_shrinks_its_next_batches():
    asked = []

    def pressure():  # none for the first batch, then the Mac is under pressure
        asked.append(1)
        return len(asked) > 1

    _batcher(pressure=pressure).run(
        [f"p{i}" for i in range(20)], lambda page, text: page
    )
    sizes = [n for stage, n in FakeKraken.last.calls if stage == "regions"]
    assert sizes == [8, 4, 4, 4] and sum(sizes) == 20


def test_post_processing_runs_in_a_pool_of_cores_minus_one_not_serially():
    batcher = _batcher(cores=4)
    assert batcher.pool_size == 3
    meet = threading.Barrier(
        3, timeout=10
    )  # passes only when 3 pages are in post-processing at once
    threads = set()

    def post(page, text):
        meet.wait()
        threads.add(threading.current_thread().name)
        return page

    batcher.run([f"p{i}" for i in range(9)], post)
    assert len(threads) == 3


def test_one_core_still_has_one_post_worker():
    assert _batcher(cores=1).pool_size == 1


def test_a_failing_post_raises_and_is_not_skipped():
    def post(page, text):
        raise ValueError(page)

    with pytest.raises(ValueError):
        _batcher().run(["a", "b"], post)


def test_no_pages_loads_nothing():
    assert _batcher().run([], lambda page, text: text) == [] and FakeKraken.loads == 0


def test_activity_says_how_many_pages_at_a_time():
    assert pages_at_a_time_words(8) == "8 pages at a time"
    assert pages_at_a_time_words(1) == "1 page at a time"
    assert kraken_batch.BATCH_MAX == 8
