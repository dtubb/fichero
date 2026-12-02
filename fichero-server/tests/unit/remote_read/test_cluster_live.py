"""Opt-in live check of the Alliance cluster (#5457): set FICHERO_LIVE_ACENET=1 (and FICHERO_LIVE_ACENET_CLUSTER, the stored
cluster's id, default `acenet`) after `sign-in`, and the manager runs it by hand. It only reads (the key exists, the check's
steps pass); it submits nothing and spends no allocation."""
from __future__ import annotations

import os

import pytest

from fichero_server.remote_read import job as read_job
from fichero_server.remote_read.cluster_check import check_cluster
from tests.unit.remote_read.test_read_at_scale_job import _cluster_run, archive, isolated  # noqa: F401

pytestmark = pytest.mark.usefixtures("project_says_yes")
live = pytest.mark.skipif(os.environ.get("FICHERO_LIVE_ACENET") != "1", reason="live cluster test: set FICHERO_LIVE_ACENET=1")


def test_the_dry_run_the_live_check_is_followed_by_prints_the_script_and_touches_no_cluster(db, archive, tmp_path):  # noqa: F811
    """Always runs (no key, no network): the dry run the manager reads before a live run names the script and sends nothing."""
    _job, _subject, target = _cluster_run(db, archive, tmp_path)
    shell = target.shell
    plan = read_job.dry_run(db, read_job.ReadAtScaleRequest(scope_ids=[archive.id], reader="vlm", card="fichero-trained/sergio", shard_size=2,
                                                            pages_may_leave=True, target="r"), target_factory=lambda: target)
    assert plan["sent"] is False and "#SBATCH --array=" in plan["sbatch_script"]
    assert len(shell.sbatched) == 0  # `_cluster_run` queued the row only; the dry run submitted nothing


@live
def test_the_stored_cluster_has_its_key_and_the_check_passes():
    cluster_id = os.environ.get("FICHERO_LIVE_ACENET_CLUSTER", "acenet")
    target = read_job.cluster_target(cluster_id)()
    result = check_cluster(target.shell)
    assert result["ok"], result["steps"]
