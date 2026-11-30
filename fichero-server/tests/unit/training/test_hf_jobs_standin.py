"""#5398: `HfJobsTarget` against a local stand-in for the Hugging Face Jobs service, driven by the real `huggingface_hub`
client: check the token, price the hardware, send, submit, poll, read the log, fail, cancel, fetch. No network, no spend."""
from __future__ import annotations

import pytest

from fichero_server.training import hf_jobs
from tests.unit.training.test_hf_jobs_server_stand_in import ACCOUNT, StandIn, StandInApi


@pytest.fixture
def hub(tmp_path, monkeypatch):
    from huggingface_hub import constants

    monkeypatch.setattr(constants, "HF_HUB_OFFLINE", False)  # the suite sets offline; the stand-in is on this machine
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    standin = StandIn()
    api = StandInApi(standin.endpoint, tmp_path / "buckets")
    yield standin, hf_jobs.HfJobsTarget(token="hf_test", api=api), tmp_path
    standin.close()


def _submit(target, key="job-1"):
    return target.submit(key, script_args=["--x", "1"], flavor="t4-small", timeout="1h")


def test_the_token_names_the_account_and_the_hardware_has_a_price(hub):
    standin, target, _ = hub
    assert target.check_token() == ACCOUNT
    assert target.price_per_hour("t4-small") == pytest.approx(0.167 * 60 / 1000, abs=1e-3)
    assert target.price_per_hour("nope") is None


def test_a_token_that_may_not_run_jobs_is_refused_with_what_it_lacks(hub):
    standin, target, _ = hub
    standin.whoami["auth"] = {"accessToken": {"role": "fineGrained", "fineGrained": {"global": [], "scoped": []}}}
    with pytest.raises(hf_jobs.HuggingFaceTokenRejected, match="run Jobs"):
        target.check_token()


def test_a_refused_token_is_said_to_be_refused(hub):
    standin, target, _ = hub
    standin.whoami_status = 401
    with pytest.raises(hf_jobs.HuggingFaceTokenRejected):
        target.check_token()


def test_a_job_is_sent_submitted_polled_and_finishes(hub):
    standin, target, tmp = hub
    (tmp / "pkg").mkdir()
    (tmp / "pkg" / "work.txt").write_text("pages")
    assert target.send(tmp / "pkg", "job-1").endswith("/job-1/data")
    far = _submit(target)
    body = standin.started[0]
    assert body["flavor"] == "t4-small" and body["timeoutSeconds"] == 3600 and body["labels"]["fichero-job"] == "job-1"
    assert target.statuses("job-1")[far].state == hf_jobs.RUNNING
    assert target.statuses("other-job") == {}
    standin.finish(far, "COMPLETED")
    assert target.status(far).state == hf_jobs.DONE and target.statuses("job-1")[far].state == hf_jobs.DONE


def test_the_log_comes_back_and_a_failed_job_says_why(hub):
    standin, target, _ = hub
    far = _submit(target)
    standin.finish(far, "ERROR", message="exit code 1", log=["Traceback", "CUDA out of memory"])
    status = target.status(far)
    assert status.state == hf_jobs.FAILED and status.message == "exit code 1"
    lines = target.last_lines(far)
    assert "starting" in lines and hf_jobs.ran_out_of_gpu_memory(lines)


def test_a_job_is_cancelled(hub):
    standin, target, _ = hub
    far = _submit(target)
    target.cancel(far)
    assert target.status(far).state == hf_jobs.CANCELLED


def test_the_result_folder_comes_home(hub):
    standin, target, tmp = hub
    out = tmp / "buckets" / ACCOUNT / hf_jobs.BUCKET_NAME / "job-1" / "out"
    out.mkdir(parents=True)
    (out / "model.mlmodel").write_text("weights")
    got = target.fetch("job-1", tmp / "home")
    assert (got / "model.mlmodel").read_text() == "weights"


def test_a_job_without_a_time_limit_is_refused_before_anything_is_sent(hub):
    standin, target, _ = hub
    with pytest.raises(ValueError, match="time limit"):
        target.submit("job-1", script_args=[], timeout="")
    assert standin.started == []


def test_a_dry_run_says_what_would_start_and_starts_nothing(hub):
    standin, target, _ = hub
    plan = target.dry_run("job-1", script_args=["--x", "1"], flavor="t4-small", timeout="1h")
    assert plan["flavor"] == "t4-small" and plan["timeout"] == "1h" and plan["script_args"] == ["--x", "1"]
    assert plan["price_per_hour_usd"] and ACCOUNT in plan["mount"]
    assert standin.started == [] and standin.jobs == {}
    with pytest.raises(ValueError, match="time limit"):
        target.dry_run("job-1", script_args=[], timeout="")


def test_no_credits_refuses_the_send_and_starts_nothing(hub):
    standin, target, _ = hub
    standin.create_refusal = (402, "no credits")
    with pytest.raises(Exception, match="402"):
        _submit(target)
    assert standin.jobs == {}


def test_a_job_that_ran_out_of_time_reads_as_failed_with_the_services_words(hub):
    standin, target, _ = hub
    far = _submit(target)
    standin.finish(far, "ERROR", message="Job timeout")
    status = target.status(far)
    assert status.state == hf_jobs.FAILED and "timeout" in status.message


def test_a_lost_connection_mid_run_raises_and_the_job_is_still_there_afterwards(hub):
    standin, target, _ = hub
    far = _submit(target)
    standin.drop_connection = True
    with pytest.raises(Exception):  # noqa: B017 -- the client's own transport error
        target.statuses("job-1")
    standin.drop_connection = False
    assert target.statuses("job-1")[far].state == hf_jobs.RUNNING
