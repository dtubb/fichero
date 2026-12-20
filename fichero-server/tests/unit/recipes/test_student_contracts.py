"""`stepcontract.every-step-declares-six` (#8125), the two pilot steps: Names and Modernize each declare their truth,
their metric and their method, and every piece not built yet is named with its reason. Any other job stays unavailable."""
from __future__ import annotations

from fichero_server.recipes.jobs import STUDENT_CONTRACTS, get_job, student_contract

NAMES = "find-names-tag-words"
MODERNIZE = "translate-transliterate-normalise"


def test_both_pilots_declare_truth_metric_and_method():
    for job_id in (NAMES, MODERNIZE):
        contract = student_contract(job_id)
        assert contract is not None, job_id
        assert contract.truth and contract.metric and contract.method, job_id
        assert get_job(job_id) is not None


def test_names_is_available_and_modernize_says_what_is_missing():
    names = student_contract(NAMES)
    assert names.available and not names.missing
    modernize = student_contract(MODERNIZE)
    assert not modernize.available
    assert modernize.missing, "an unavailable pilot names each missing piece"
    for piece, reason in modernize.missing:
        assert piece and reason, modernize


def test_unsupported_jobs_remain_unavailable():
    assert set(STUDENT_CONTRACTS) == {NAMES, MODERNIZE}
    assert student_contract("find-statements") is None
    assert student_contract("no-such-job") is None
