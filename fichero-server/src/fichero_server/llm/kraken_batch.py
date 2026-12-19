"""Kraken's page batcher (#7335, owner priority: Kraken must be fast): find regions, find lines and read lines work on 6 to
8 pages at once on ONE loaded model, and the CPU post-processing of a page runs in a pool beside it.

The model sits behind `KrakenModel`, so the mechanism is tested with a stub that has the same call shape; the Kraken
adapter that implements it is measured separately on a Mac with Kraken installed.

* One model object per run: `load_model` is called once, when the run starts, and the object is kept for every batch.
* A batch is `batch_size` pages: the performance cores clamped to 6..8, held down by the memory the Mac has free (a page
  holds `PAGE_BYTES` beyond the model), halved while memory is under pressure. It is sized again before each batch, so a
  run that meets pressure shrinks mid-way. The last batch is whatever pages are left.
* A batch goes regions -> lines -> read, each stage over the whole batch in one call; the pages' post-processing then goes
  to a pool of `cores - 1` threads while the model starts on the next batch.
"""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any, Callable, Protocol, Sequence, TypeVar

_T = TypeVar("_T")

BATCH_MIN = 6
BATCH_MAX = 8
#: What a page in a batch holds beyond the model: its image, the segmenter's maps, the lines' crops (the figure
#: `kraken_runtime` measured, #5758).
PAGE_BYTES = 1536 * 1024**2


class KrakenModel(Protocol):
    """The loaded model's three calls, each over a batch of page image paths; each answer is in the batch's order."""

    def find_regions(self, pages: Sequence[str]) -> list[Any]: ...

    def find_lines(self, pages: Sequence[str], regions: Sequence[Any]) -> list[Any]: ...

    def read_lines(self, pages: Sequence[str], lines: Sequence[Any]) -> list[Any]: ...


def pages_at_a_time_words(count: int) -> str:
    """How many pages go through at once, for the run's line in Activity."""
    return "1 page at a time" if count == 1 else f"{count} pages at a time"


def batch_size(cores: int, free_bytes: int | None, under_pressure: bool) -> int:
    """Pages in the next batch: the cores clamped to `BATCH_MIN..BATCH_MAX`, never more than the free memory holds
    (never below one), halved under memory pressure. Unknown free memory reads one page, as `kraken_runtime.page_fan_out`."""
    if free_bytes is None:
        return 1
    size = min(BATCH_MAX, max(BATCH_MIN, cores))
    size = min(size, max(1, free_bytes // PAGE_BYTES))
    return max(1, size // 2) if under_pressure else size


def post_workers(cores: int) -> int:
    """Threads for the CPU post-processing: the cores minus the one the model's batch runs on, never below one."""
    return max(1, cores - 1)


def _machine_cores() -> int:
    from fichero_server.core.cores import cores_available

    return cores_available()[0]


def _machine_free_bytes() -> int | None:
    from fichero_server.llm import kraken_runtime

    available = kraken_runtime._available_memory_bytes()
    return (
        None
        if available is None
        else max(0, available - kraken_runtime.kraken_need_bytes())
    )


def _machine_pressure() -> bool:
    from fichero_server.execution.throttle import memory_is_busy

    return memory_is_busy()


class PageBatcher:
    """One run's batcher. Readings of the machine are injectable; the defaults read this machine."""

    def __init__(
        self,
        load_model: Callable[[], KrakenModel],
        *,
        cores: int | None = None,
        free_bytes: Callable[[], int | None] = _machine_free_bytes,
        under_pressure: Callable[[], bool] = _machine_pressure,
    ) -> None:
        self._load_model = load_model
        self.cores = cores if cores is not None else _machine_cores()
        self._free_bytes = free_bytes
        self._under_pressure = under_pressure
        self.pool_size = post_workers(self.cores)

    def next_batch_size(self) -> int:
        return batch_size(self.cores, self._free_bytes(), self._under_pressure())

    def run(self, pages: Sequence[str], post: Callable[[str, Any], _T]) -> list[_T]:
        """Every page through regions, lines and read, in `pages`' order; `post(page, read)` is the page's CPU
        post-processing, run in the pool. `read` is the page's answer from `read_lines`. A failure in the model or in a
        page's post-processing raises here; nothing is skipped."""
        if not pages:
            return []
        model = self._load_model()  # once for the run
        pending: list[Future[_T]] = []
        with ThreadPoolExecutor(
            max_workers=self.pool_size, thread_name_prefix="kraken-post"
        ) as pool:
            start = 0
            while start < len(pages):
                batch = list(pages[start : start + self.next_batch_size()])
                start += len(batch)
                regions = model.find_regions(batch)
                lines = model.find_lines(batch, regions)
                read = model.read_lines(batch, lines)
                pending += [
                    pool.submit(post, page, answer)
                    for page, answer in zip(batch, read, strict=True)
                ]
            return [future.result() for future in pending]
