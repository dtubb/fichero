"""The benchmark datasets themselves, downloaded and run through the free tier: slow, needs the network and the spaCy models.
Left out of the default suite and the train; the nightly runs it with `-m bench_network` (#8183)."""

from __future__ import annotations

import pytest

from fichero_server.knowledge.bench import run

pytestmark = [pytest.mark.bench_network, pytest.mark.slow]


@pytest.mark.parametrize("dataset", ["ud", "wikiann"])
def test_a_dataset_runs_and_reports_per_language(dataset):
    result = run.run_dataset(dataset, limit=20, languages={"es", "en"})
    assert result["languages"] or result["skipped"]
