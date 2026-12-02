"""A Slurm cluster stand-in that the REAL `SshShell` talks to (#5457: `compute.hpc.slurm-target`, `status-from-sacct`).

No Slurm and no network: `ssh` is a script that runs the remote command in a local `sh` whose PATH has `sbatch`,
`sacct`, `squeue` and `scancel` wrappers. They call this file's `__main__`, which keeps the cluster's state in a
folder (`FAKE_SLURM_DIR`). Each `sacct` moves every task one step (PENDING, RUNNING, then its planned end); a task that
ends COMPLETED runs Fichero's real runner on the package that was put there and tars its results, as the site's job does.
"""
from __future__ import annotations

import json
import os
import sys
import tarfile
from pathlib import Path

SERVER = Path(__file__).resolve().parents[3]  # fichero-server/


# --- the stand-in cluster (runs as a child process of the fake ssh) -------------------------------------------------

def _state_file() -> Path:
    return Path(os.environ["FAKE_SLURM_DIR"]) / "state.json"


def _load() -> dict:
    return json.loads(_state_file().read_text())


def _save(state: dict) -> None:
    _state_file().write_text(json.dumps(state))


def _tasks(script: str) -> list[int]:
    line = next(line for line in script.splitlines() if line.startswith("#SBATCH --array="))
    out: list[int] = []
    for part in line.split("=", 1)[1].split("%")[0].split(","):
        low, _, high = part.partition("-")
        out += range(int(low), int(high or low) + 1)
    return out


def _read_shard(workdir: Path, shard: int) -> None:
    from tests.unit.remote_read.test_read_at_scale_job import fake_iiif, fake_reader

    from fichero_server.remote_read import runner

    runner.run_shard(workdir, shard, workdir / "out", reader=fake_reader, get=fake_iiif)
    name = f"shard-{shard:05d}"
    with tarfile.open(workdir / "out" / f"{name}.tar", "w") as tar:
        tar.add(workdir / "out" / name, arcname=".")


def _sbatch(args: list[str]) -> int:
    state = _load()
    path = Path(args[-1])
    script = path.read_text()
    if state["config"].get("bad_account") and f"--account={state['config']['bad_account']}" in script:
        print("sbatch: error: Batch job submission failed: Invalid account or account/partition combination specified",
              file=sys.stderr)
        return 1
    job_id = str(state["next"])
    state["next"] += 1
    tasks = {str(n): {"polls": 0} for n in _tasks(script)}
    state["jobs"][job_id] = {"tasks": tasks, "workdir": str(path.parent.parent), "first": len(state["jobs"]) == 0}
    state["calls"].append(["sbatch", *args])
    _save(state)
    print(f"{job_id};cluster")
    return 0


def _sacct(args: list[str]) -> int:
    state = _load()
    wanted = args[args.index("-j") + 1].split(",")
    plan, hold = state["config"].get("plan", {}), state["config"].get("hold", False)
    rows = []
    for job_id in wanted:
        job = state["jobs"].get(job_id)
        for shard, task in (job["tasks"].items() if job else []):
            if task.get("state") is None:
                task["polls"] += 1
                if task["polls"] == 1:
                    shown = "PENDING"
                elif task["polls"] == 2 or hold:
                    shown = "RUNNING"
                else:
                    end = plan.get(shard, "COMPLETED") if job["first"] else "COMPLETED"
                    if end == "COMPLETED":
                        _read_shard(Path(job["workdir"]), int(shard))
                    task["state"] = shown = end
            else:
                shown = task["state"]
            rows.append(f"{job_id}_{shard}|{shown}")
    state["calls"].append(["sacct", *args])
    _save(state)
    print("\n".join(rows))
    return 0


def _scancel(args: list[str]) -> int:
    state = _load()
    for job_id in args:
        for task in state["jobs"][job_id]["tasks"].values():
            task["state"] = task.get("state") or "CANCELLED"
    state["calls"].append(["scancel", *args])
    _save(state)
    return 0


def _squeue(args: list[str]) -> int:
    state = _load()
    state["calls"].append(["squeue", *args])
    _save(state)
    return 0


if __name__ == "__main__":
    sys.exit({"sbatch": _sbatch, "sacct": _sacct, "squeue": _squeue, "scancel": _scancel}[sys.argv[1]](sys.argv[2:]))


# --- the tests -------------------------------------------------------------------------------------------------------

import pytest  # noqa: E402

from fichero_server.execution import jobs  # noqa: E402
from fichero_server.remote_read import job as read_job  # noqa: E402
from fichero_server.remote_read.job import ReadAtScaleRequest  # noqa: E402
from fichero_server.remote_read.slurm_target import SlurmReadTarget, SshShell  # noqa: E402
from fichero_server.workflows.remote_jobs import HpcClusterConfig  # noqa: E402
from tests.unit.remote_read.test_read_at_scale_job import _copies, archive, fake_iiif, isolated  # noqa: E402,F401,F811

pytestmark = pytest.mark.usefixtures("project_says_yes")


class Stand:
    """The stand-in cluster for one test: its folders and the knobs."""

    def __init__(self, root: Path, monkeypatch) -> None:
        self.root, self.state_dir, self.bin = root / "login", root / "slurm", root / "bin"
        self.base = self.root / "project"
        for folder in (self.base, self.state_dir, self.bin):
            folder.mkdir(parents=True)
        self.config: dict = {}
        self.flush()
        for name in ("sbatch", "sacct", "squeue", "scancel"):
            self._script(name, f'exec "{sys.executable}" "{__file__}" {name} "$@"\n')
        self._script("ssh", 'for last; do :; done\n'
                            f'case "$last" in *sacct*) if [ -s "{self.state_dir}/drop" ]; then\n'
                            f'  n=$(cat "{self.state_dir}/drop"); echo $((n - 1)) > "{self.state_dir}/drop"\n'
                            '  [ "$n" -gt 0 ] && { echo "Connection closed by remote host" >&2; exit 255; }\n'
                            'fi;; esac\n'
                            f'exec env PATH="{self.bin}:$PATH" sh -c "$last"\n')
        monkeypatch.setenv("FAKE_SLURM_DIR", str(self.state_dir))
        monkeypatch.setenv("PYTHONPATH", f"{SERVER}/src:{SERVER}")
        (root / "key").write_text("not a real key\n")
        (root / "control").mkdir()
        self.cluster = HpcClusterConfig(cluster_id="r", name="Rorqual", host_alias="rorqual", username="u",
                                        remote_base_dir=str(self.base), account="def-lab")
        self.shell = SshShell(self.cluster, root / "key", root / "control", ssh=str(self.bin / "ssh"))

    def _script(self, name: str, body: str) -> None:
        path = self.bin / name
        path.write_text("#!/bin/sh\n" + body)
        path.chmod(0o755)

    def flush(self) -> None:
        _file = self.state_dir / "state.json"
        old = json.loads(_file.read_text()) if _file.exists() else {"next": 101, "jobs": {}, "calls": []}
        _file.write_text(json.dumps({**old, "config": self.config}))

    def drop_ssh(self, times: int) -> None:
        (self.state_dir / "drop").write_text(str(times))

    def calls(self, name: str) -> list[list[str]]:
        state = json.loads((self.state_dir / "state.json").read_text())
        return [c for c in state["calls"] if c[0] == name]

    def run_folder(self, job_id: str) -> Path:
        return self.base / "fichero" / "runs" / job_id


@pytest.fixture
def stand(tmp_path, monkeypatch):
    return Stand(tmp_path, monkeypatch)


def _run(db, archive, stand, **kw):  # noqa: F811
    target = SlurmReadTarget(stand.cluster, stand.shell, get=fake_iiif)
    request = ReadAtScaleRequest(scope_ids=[archive.id], reader="vlm", card="fichero-trained/sergio", shard_size=2,
                                 pages_may_leave=True, target="r", **kw)
    started = read_job.start(db, request, started_by="owner", target_factory=lambda: target)
    subject = db.execute_fetchone("SELECT subject FROM jobs WHERE id = ?", [started["job_id"]])[0]
    return started["job_id"], subject, target


def _shards(db, job_id):
    return json.loads(jobs.read_job(db, job_id)["detail"])["shards"]


def test_a_full_run_over_the_real_ssh_shell_lands_every_page_and_the_run_folder_is_removed(db, archive, stand):  # noqa: F811
    """WHY (`compute.hpc.slurm-target-behind-read-at-scale`): the real `SshShell` sends the package, one sbatch array runs,
    sacct says COMPLETED, the results come home as tars, every page lands, and nothing stays on the cluster."""
    _copies(db, may_stay=False)
    job_id, subject, target = _run(db, archive, stand)
    counts = read_job.run(db, subject, target=target, sleep=lambda s: None)
    assert counts == {"pending": 0, "submitted": 0, "landed": 4, "failed": 0}
    assert read_job.status(db, job_id)["landing"]["landed"] == 7
    assert len(stand.calls("sbatch")) == 1 and "--parsable" in stand.calls("sbatch")[0]
    assert not stand.run_folder(job_id).exists()


def test_mixed_failures_are_said_per_shard_and_only_those_are_resent_as_one_sparse_array(db, archive, stand):  # noqa: F811
    """WHY (`compute.hpc.failure-states-in-words`, `compute.job.sparse-resubmit`)."""
    stand.config["plan"] = {"1": "FAILED", "2": "TIMEOUT", "3": "NODE_FAIL"}
    stand.flush()
    job_id, subject, target = _run(db, archive, stand)
    first = read_job.run(db, subject, target=target, sleep=lambda s: None)
    assert first["landed"] == 1 and first["failed"] == 3
    why = {k: s["why"] for k, s in _shards(db, job_id).items() if s["state"] == "failed"}
    assert "ran out of time" in why["2"] and "node failed" in why["3"] and "failed" in why["1"]
    assert all(w.startswith("Rorqual: ") for w in why.values())
    db.execute("UPDATE jobs SET state = 'failed' WHERE id = ?", [job_id])
    assert read_job.resend_failed(db, job_id) == 3
    assert read_job.run(db, subject, target=target, sleep=lambda s: None)["landed"] == 4
    assert len(stand.calls("sbatch")) == 2
    assert sorted(json.loads((stand.state_dir / "state.json").read_text())["jobs"]["102"]["tasks"]) == ["1", "2", "3"]


def test_stop_is_one_scancel_and_the_row_shows_the_far_state_and_its_step(db, archive, stand):  # noqa: F811
    """WHY (`compute.recipe.cloud-batch-stop-cancels`, `activity.remote-under-its-step`)."""
    stand.config["hold"] = True
    stand.flush()
    step = jobs.enqueue_remote(db, "recipe", "step-1", target="this-mac", detail="{}", reason="r", started_by="owner")
    job_id, subject, target = _run(db, archive, stand, parent_job_id=step)
    db.execute("UPDATE jobs SET state = 'running' WHERE id = ?", [job_id])
    seen = []

    def stop(_s):
        status = read_job.status(db, job_id)
        seen.append((status["far_state"], read_job.remote_row(status)["far_state"]))
        read_job.request_cancel(db, job_id)

    with pytest.raises(jobs.JobCancelled):
        read_job.run(db, subject, target=target, sleep=stop)
    assert stand.calls("scancel") == [["scancel", "101"]]
    assert seen[0][0] == seen[0][1] and seen[0][0] != "done"
    assert db.execute_fetchone("SELECT parent_id FROM jobs WHERE id = ?", [job_id])[0] == step


def test_a_lost_connection_mid_run_leaves_it_running_and_it_carries_on_when_back(db, archive, stand):  # noqa: F811
    """WHY (`compute.hpc.status-from-sacct`): ssh exiting 255 is the real shell's own failure, not the array's."""
    job_id, subject, target = _run(db, archive, stand)
    stand.drop_ssh(1000)
    with pytest.raises(jobs.JobOutOfReach, match="may still be running"):
        read_job.run(db, subject, target=target, sleep=lambda s: None)
    assert {s["state"] for s in _shards(db, job_id).values()} == {"submitted"}
    stand.drop_ssh(0)
    assert read_job.run(db, subject, target=target, sleep=lambda s: None)["landed"] == 4


def test_an_account_the_cluster_refuses_is_said_by_name_and_nothing_is_left_running(db, archive, stand):  # noqa: F811
    """WHY (`compute.hpc.failure-states-in-words`): sbatch exits 1 with `Invalid account`; the words reach the row."""
    stand.config["bad_account"] = "def-lab"
    stand.flush()
    job_id, subject, target = _run(db, archive, stand)
    with pytest.raises(Exception, match="Invalid account"):
        read_job.run(db, subject, target=target, sleep=lambda s: None)
    assert stand.calls("sbatch") == []
