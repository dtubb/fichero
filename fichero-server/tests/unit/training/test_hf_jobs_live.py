"""Opt-in live check of Hugging Face Jobs (#5398): set FICHERO_LIVE_HF=1 with a token in the key store and the manager runs it by
hand. It only reads (who the token is, whether it may run jobs, the listed hardware price); it starts no job and spends nothing."""
from __future__ import annotations

import os

import pytest

from fichero_server.training import hf_jobs

live = pytest.mark.skipif(os.environ.get("FICHERO_LIVE_HF") != "1", reason="live Hugging Face test: set FICHERO_LIVE_HF=1")


def test_the_dry_run_the_live_check_is_followed_by_starts_nothing_and_needs_no_network():
    """Always runs (no token, no network): the dry run the manager reads before a live run names the hardware and the time limit."""
    class _Api:
        def __getattr__(self, name):
            raise AssertionError(f"a dry run called the service: {name}")

    target = hf_jobs.HfJobsTarget(token="t", api=_Api())
    target._namespace = "acct"
    target.price_per_hour = lambda flavor: 0.6
    plan = target.dry_run("job-1", script_args=["--x", "1"], flavor="t4-small", timeout="1h")
    assert plan["flavor"] == "t4-small" and plan["timeout"] == "1h" and plan["price_per_hour_usd"] == 0.6


@live
def test_the_token_names_an_account_that_may_run_jobs_and_the_default_hardware_has_a_price():
    target = hf_jobs.HfJobsTarget()
    assert target.check_token()
    assert target.namespace
    price = target.price_per_hour(hf_jobs.DEFAULT_FLAVOR)
    assert price is not None and price > 0
