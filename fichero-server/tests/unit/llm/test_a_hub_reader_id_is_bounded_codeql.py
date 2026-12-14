"""CodeQL py/polynomial-redos: a Hub reader id longer than a Hub name allows is refused without a long regex scan."""
import time

from fichero_server.llm import kraken_runtime, trocr_runtime


def test_a_long_hub_reader_id_is_refused_fast():
    hostile = "-" * 200_000
    start = time.perf_counter()
    assert trocr_runtime.repo_of("trocr-hf-" + hostile) is None
    assert kraken_runtime.recognition_spec("kraken-hf-" + hostile) is None
    assert time.perf_counter() - start < 1


def test_a_normal_hub_reader_id_still_reads():
    assert trocr_runtime.repo_of("trocr-hf-owner--name") == "owner/name"
    assert kraken_runtime.recognition_spec("kraken-hf-owner--name") == {"hf": "owner/name"}
