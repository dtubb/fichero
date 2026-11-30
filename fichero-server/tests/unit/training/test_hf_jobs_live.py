"""Opt-in live check of Hugging Face Jobs (#5398): set FICHERO_LIVE_HF=1 with a token in the key store and the manager runs it by
hand. It only reads (who the token is, whether it may run jobs, the listed hardware price); it starts no job and spends nothing."""
from __future__ import annotations

import os

import pytest

from fichero_server.training import hf_jobs

pytestmark = pytest.mark.skipif(os.environ.get("FICHERO_LIVE_HF") != "1", reason="live Hugging Face test: set FICHERO_LIVE_HF=1")


def test_the_token_names_an_account_that_may_run_jobs_and_the_default_hardware_has_a_price():
    target = hf_jobs.HfJobsTarget()
    assert target.check_token()
    assert target.namespace
    price = target.price_per_hour(hf_jobs.DEFAULT_FLAVOR)
    assert price is not None and price > 0
