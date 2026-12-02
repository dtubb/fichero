"""`cluster_target` builds the real Slurm target of a stored cluster (`compute.hpc.slurm-target`, #5457).

WHY: a cluster was always refused ("not built yet"), so no run started from the app could reach one. A cluster that is
not stored, or has no key, is refused by name; a stored cluster with its key gives a target over the one connection.
"""
from __future__ import annotations

import json

import pytest

from fichero_server.remote_read import job as read_job
from fichero_server.remote_read import ssh_prompts
from fichero_server.remote_read.slurm_target import NoKey, SlurmReadTarget
from fichero_server.workflows.remote_jobs import CLUSTERS_SETTING_KEY

CLUSTER = {"cluster_id": "acenet", "name": "ACENET", "host_alias": "login.example.org", "username": "u",
           "remote_base_dir": "/project/def-lab/u", "partition": "", "account": "def-lab"}


class FakeAppDb:
    def __init__(self, clusters):
        self.clusters = clusters

    def get_setting(self, key):
        return json.dumps(self.clusters) if key == CLUSTERS_SETTING_KEY else None


@pytest.fixture
def stored(monkeypatch, tmp_path):
    import fichero_server.db.app as app

    monkeypatch.setattr(app, "get_app_db", lambda: FakeAppDb({"acenet": CLUSTER}))
    monkeypatch.setattr(ssh_prompts, "_keys_dir", lambda: tmp_path / "hpc-keys")
    monkeypatch.setattr(ssh_prompts, "control_dir", lambda: tmp_path / "control")
    (tmp_path / "control").mkdir()
    return tmp_path


def test_a_cluster_that_is_not_stored_is_refused_by_name(stored):
    with pytest.raises(NoKey, match="nowhere"):
        read_job.cluster_target("nowhere")()


def test_a_stored_cluster_with_no_key_is_refused_by_name(stored):
    with pytest.raises(NoKey, match="no key"):
        read_job.cluster_target("acenet")()


def test_a_stored_cluster_with_its_key_builds_a_slurm_target(stored):
    ssh_prompts.store_cluster_key("acenet", "PRIVATE KEY\n")
    target = read_job.cluster_target("acenet")()
    assert isinstance(target, SlurmReadTarget)
    assert target.cluster.account == "def-lab"
