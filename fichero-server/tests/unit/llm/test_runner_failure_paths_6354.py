"""`runner.kinds.one-table` (#6354): the remote-read, cloud-batch, training and download paths word a failure through
`llm/failure.classify`, never as a string of their own."""

from __future__ import annotations

from fichero_server.remote_read import job as read_job
from fichero_server.training.hf_jobs import FarStatus


def test_a_far_side_shard_failure_is_a_run_failure_not_the_services_words():
    far = FarStatus(state="failed", stage="ERROR", message="402 Payment Required: insufficient credit /srv/pat/x")
    failure = read_job._far_failure(far, "2", 4)
    assert failure["kind"] == "no-credit"
    assert failure["words"] and "402" not in failure["words"] and "Hugging Face:" not in failure["words"]
    assert "/srv/pat" not in failure["detail"]
    assert failure["step"] == "shard 2" and failure["pages_total"] == 4


def test_a_far_side_failure_with_no_message_still_says_a_kind():
    failure = read_job._far_failure(FarStatus(state="failed", stage="ERROR", message=None), "0", 1)
    assert failure["kind"] == "unexpected" and failure["words"]


def test_a_batch_the_provider_ended_with_a_reason_is_a_run_failure():
    from fichero_server.remote_read import cloud_batch

    failure = cloud_batch.batch_failure("OpenAI refused the batch: insufficient_quota", "openai", "gpt-4o")
    assert failure["kind"] == "no-credit" and failure["pauses"] is True
    assert "OpenAI" in failure["words"] and "insufficient_quota" not in failure["words"]
    assert cloud_batch.batch_failure(None, "openai") is None


def test_a_far_job_that_ran_out_of_gpu_memory_is_gpu_memory_and_fails():
    """`compute.tune.kraken-batch-fits-the-gpu`: the Job ENDS; a far GPU is not this Mac's memory to pause for."""
    from fichero_server.llm import failure

    ran_out = failure.classify(failure.KindedFailure("Too big for this GPU", "gpu-memory"))
    assert ran_out.kind == "gpu-memory" and ran_out.pauses is False and ran_out.engine_retries is False
    assert ran_out.row_words == "Too big for this GPU"
    assert failure.classify(failure.KindedFailure("boom")).kind == "unexpected"


def test_a_download_that_gave_up_classifies_as_network():
    from fichero_server.llm import failure
    from fichero_server.llm.model_downloads import DownloadInterrupted

    assert failure.classify(failure.KindedFailure("could not finish", "network")).kind == "network"
    assert failure.classify(DownloadInterrupted("PP-OCRv6")).kind == "network"
