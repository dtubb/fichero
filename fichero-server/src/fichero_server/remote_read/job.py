"""Reading at scale off the Mac: one job row, many shards on Hugging Face Jobs (#5398 slice 2).

`compute.job.one-state-machine`, `.array-by-shard`, `.sparse-resubmit`, `.poll-is-gentle`,
`compute.land.*`. A run over 100k pages is ONE row in the jobs table (kind `read-at-scale`, lane
`remote`); its detail holds every shard's state:

    pending -> submitted (the Job's id) -> landed | failed (with the reason and the Job's last lines)

The package is made and sent once. At most `max_in_flight` shards run at a time; all of them are
looked at with ONE call per round (`HfJobsTarget.statuses`). A finished shard's results come home and
land at once, through Fichero's own PAGE import, as a new pass on each page: never over an existing
one, and a page whose results already landed is not landed again (`compute.land.idempotent`). The run is
done only when every shard has landed or failed (`compute.land.completed-means-landed`); failed shards
are re-sent only when a person asks (`resend_failed`), and only those.
"""
from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable


from fichero_server.execution import jobs
from fichero_server.models.compute_requests import ReadAtScaleRequest  # noqa: F401  (re-exported)

KIND = "read-at-scale"
TARGET = "huggingface-jobs"
POLL_SECONDS = 60.0
#: The jobs a remote run may hang under: a recipe run, a workflow run or a step of one (`activity.jobs-are-a-tree`).
STEP_KINDS = ("run-a-recipe", "workflow", "workflow-step", "batch", "recipe")
#: A vision-model reader needs these where the Job runs (the runner's own header has Kraken).
VLM_DEPENDENCIES = ["torch>=2.5", "transformers>=4.57,<5", "accelerate>=1.3"]
#: Added for a step that puts a PEFT adapter on its base model (#5977); other steps do not install it.
ADAPTER_DEPENDENCIES = ["peft>=0.14"]


def dependencies_for(step: dict[str, Any]) -> list[str] | None:
    """What the Job installs for this step: nothing for Kraken (the image has it), the vision-model set for a vlm,
    and `peft` besides for one with an adapter."""
    if step["reader"] != "vlm":
        return None
    return [*VLM_DEPENDENCIES, *(ADAPTER_DEPENDENCIES if step.get("adapter") else [])]


class PagesMayNotLeave(PermissionError):
    pass


def _project_must_agree(db: Any, what: str) -> None:
    """The request's yes is not enough: the project's own rule must say yes too (`ai.where.batch-sends-ask-the-project`,
    #5368); both must. Refused in words, with nothing queued."""
    from fichero_server.llm.egress import project_allows_leaving, project_name

    library = str(Path(db.path).parent)
    if not project_allows_leaving(library):
        raise PagesMayNotLeave(f"{what} sends pages of the project {project_name(library)}, which keeps its pages on this "
                               "Mac. Allow cloud models for it (one click, recorded) or say yes in its Set Up first.")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _work_dir(job_id: str) -> Path:
    from fichero_server.db.paths import server_state_dir

    return server_state_dir() / "remote-read" / job_id


def _row(db: Any, job_id: str) -> tuple[str, dict[str, Any]]:
    from fichero_server.execution import jobs

    row = jobs.read_job(db, job_id)
    if row is None:
        raise LookupError(f"no reading job {job_id}")
    return row["state"], json.loads(row["detail"] or "{}")


def _save(db: Any, job_id: str, detail: dict[str, Any], reason: str | None = None, *, keep_cancel: bool = True,
          keep_catch_up: bool = True) -> None:
    """Write the run's detail. A stop (or a catch-up) the person asked for meanwhile is kept, not saved over."""
    latest = _row(db, job_id)[1]
    if keep_cancel and latest.get("cancel"):
        detail["cancel"] = True
    if keep_catch_up and latest.get("catch_up"):
        detail["catch_up"] = True
    from fichero_server.execution import jobs

    jobs.save_detail(db, job_id, json.dumps(detail), reason=reason)


def resolve_step(request: ReadAtScaleRequest, *, bucket: str | None) -> dict[str, Any]:
    """The reading step, from the card: a Kraken reader's file here, or where the Job finds a vision
    model's Hugging Face weights. Refused by name when the card cannot be read off this Mac."""
    from fichero_server.llm.line_reader import prompt_for
    from fichero_server.remote_read.package import NotSendable, ReadStep

    if request.reader == "kraken":
        from fichero_server.llm.kraken_runtime import resolve_recognition_model

        path, _ = resolve_recognition_model(request.card)
        return {"reader": "kraken", "card": request.card, "model_file": path}
    if request.reader != "vlm":
        raise NotSendable(f"no reader {request.reader!r}: kraken or vlm")
    model = request.card
    if request.card.startswith("fichero-trained/"):
        from fichero_server.llm.mlx_model_store import get_mlx_model_store
        from fichero_server.training.hf_jobs import MOUNT

        hf = ((get_mlx_model_store().trained_card(request.card) or {}).get("builds") or {}).get("hf") or {}
        if not hf.get("merged") or hf.get("bucket") != bucket:
            raise NotSendable(f"{request.card} has no Hugging Face build in your bucket to read with off this Mac")
        model = f"{MOUNT}/{hf['merged']}"
    adapter, pins = None, {}
    if request.base_model:  # the card is a PEFT adapter: the base is the model, the adapter goes on it (#5977)
        adapter, model = request.card, request.base_model
        pins = _adapter_pins(adapter, model)
    ReadStep(reader="vlm", card=request.card, model=model, adapter=adapter, **pins)  # the same refusals as the package
    return {"reader": "vlm", "card": request.card, "model": model, "prompt": prompt_for(1, request.language),
            "lines_per_call": 1, "language": request.language, **({"adapter": adapter, **pins} if adapter else {})}


def hub_info(repo: str) -> dict[str, Any]:
    """The Hub's answer for a repository: its commit and files. Network; tests replace it."""
    from fichero_server.llm.trocr_runtime import hub_info as ask

    return ask(repo)


def _adapter_pins(adapter: str, base: str) -> dict[str, str]:
    """The commits of an adapter and its base, asked of the Hub here, so the Job loads exactly these and never `main`.
    Refused in words without `adapter_model.safetensors` (an `adapter_model.bin` would be unpickled in the Job, which
    holds the token and the pages) or when the Hub names no commit (review 767, #5977)."""
    from fichero_server.remote_read.package import NotSendable

    found, root = hub_info(adapter), hub_info(base)
    if "adapter_model.safetensors" not in {str(f.get("rfilename")) for f in found.get("siblings") or []}:
        raise NotSendable(f"{adapter} has no adapter_model.safetensors; a pickled adapter is never loaded in a Job")
    if not found.get("sha") or not root.get("sha"):
        raise NotSendable(f"the Hub named no commit for {adapter if not found.get('sha') else base}; it is not read at main")
    return {"adapter_revision": str(found["sha"]), "model_revision": str(root["sha"])}


def _stored_cluster(cluster_id: str) -> Any:
    """The cluster as Settings (Compute) stores it, or a refusal by name (`NoKey`)."""
    from fichero_server.db.app import get_app_db
    from fichero_server.remote_read.slurm_target import NoKey
    from fichero_server.workflows.remote_jobs import HpcClusterConfig, load_clusters

    stored = load_clusters(get_app_db()).get(cluster_id)
    if stored is None:
        raise NoKey(f"cluster {cluster_id}: it is not set up in Settings (Compute)")
    return HpcClusterConfig.from_dict(stored)


def cluster_target(cluster_id: str, target_class: type | None = None) -> Callable[[], Any]:
    """The target for a stored Slurm cluster, over the one connection `sign-in` opened (`compute.hpc.slurm-target`). A cluster
    that is not set up, or has no key, is refused by name (`NoKey`) when the target is built, never a password prompt."""
    from fichero_server.remote_read.slurm_target import SlurmReadTarget, SshShell
    from fichero_server.remote_read.ssh_prompts import cluster_key_path, control_dir

    def build() -> Any:
        cluster = _stored_cluster(cluster_id)
        return (target_class or SlurmReadTarget)(cluster, SshShell(cluster, cluster_key_path(cluster_id), control_dir()))

    return build


def _refuse_unless_it_may_go(db: Any, request: ReadAtScaleRequest, stage: tuple[str, ...]) -> None:
    """The refusals before anything is queued or built: the yes, the app's places, the project, the scope, the stage, the parent."""
    from fichero_server.remote_read.package import STAGES, NotSendable

    if not request.pages_may_leave:
        where = "Hugging Face" if request.target == TARGET else f"the cluster {request.target}"
        raise PagesMayNotLeave(f"Reading on {where} sends these pages (or their IIIF addresses) there. "
                               "Say yes for this project first (pages_may_leave).")
    from fichero_server.recipes import places

    if (no := places.refusal("huggingface" if request.target == TARGET else "acenet")):
        raise PagesMayNotLeave(no)  # the app's places cap the request's yes (#5831)
    _project_must_agree(db, "Reading on Hugging Face" if request.target == TARGET else f"Reading on the cluster {request.target}")
    if not request.scope_ids:
        raise ValueError("name the folders or pages to read")
    if tuple(stage) not in STAGES:
        raise NotSendable(f"no stage {list(stage)!r}")
    if request.parent_job_id:
        parent = jobs.read_job(db, request.parent_job_id)
        if parent is None or parent["kind"] not in STEP_KINDS:
            raise ValueError(f"parent_job_id {request.parent_job_id!r} is not a step job of this library")


def dry_run(db: Any, request: ReadAtScaleRequest, *, target_factory: Callable[[], Any] | None = None,
            stage: tuple[str, ...] = ("read",)) -> dict[str, Any]:
    """What `start` + `run` would send, with nothing queued, sent or spent: the same refusals as a start, the package built in
    a scratch folder and thrown away, then the image, the script, the inputs, the hardware, the time limit, the price and
    the longest the run could take at the shard limit. The person reads this before the real send."""
    import tempfile

    from fichero_server.remote_read.package import RUNNER, ReadStep, build_read_package
    from huggingface_hub._jobs_api import DEFAULT_UV_IMAGE  # what `run_uv_job` runs in unless told otherwise

    from fichero_server.training.hf_jobs import HfJobsTarget, job_root

    _refuse_unless_it_may_go(db, request, stage)
    on_cluster = request.target != TARGET
    if target_factory is not None:
        target = target_factory()
    elif on_cluster:  # nothing connects: the plan needs the stored cluster, not its key
        from fichero_server.remote_read.slurm_target import SlurmReadTarget

        target = SlurmReadTarget(_stored_cluster(request.target), shell=None)
    else:
        target = HfJobsTarget()
    step = resolve_step(request, bucket=getattr(target, "bucket", None))
    with tempfile.TemporaryDirectory(prefix="fichero-dry-run-") as scratch:
        made = build_read_package(
            db, job_id="dry-run", scope_ids=request.scope_ids, out_dir=Path(scratch) / "pkg", shard_size=request.shard_size,
            longest=request.longest, library_root=Path(db.path).parent, stage=tuple(stage),
            step=ReadStep(**{k: v for k, v in step.items() if k in ReadStep.__dataclass_fields__}))
        staged = sorted(f for f in (Path(scratch) / "pkg").rglob("*") if f.is_file())
        size = sum(f.stat().st_size for f in staged)
        staged = [f.relative_to(Path(scratch) / "pkg").as_posix() for f in staged]
    shards, seconds = len(made.shards), _timeout_seconds(request.timeout)
    waves = -(-shards // request.max_in_flight)
    root = job_root("<job>")
    plan = _cluster_plan(target, made, request, staged) if on_cluster else {}
    return {**plan, "target": request.target, "image": plan.get("image", DEFAULT_UV_IMAGE), "script": RUNNER.name, "reader": step["reader"], "card": request.card,
            "inputs": {"pages": len(made.sources), "shards": shards, "skipped": made.skipped, "package_bytes": size},
            "flavor": request.flavor, "timeout": request.timeout, "price_per_hour_usd": target.price_per_hour(request.flavor),
            "max_in_flight": request.max_in_flight, "longest_hours": waves * seconds / 3600,
            "script_args": ["--package", f"{root}/data", "--shard", "<n>", "--out", f"{root}/out"],
            "sent": False}


def _cluster_plan(target: Any, made: Any, request: ReadAtScaleRequest, staged: list[str]) -> dict[str, Any]:
    """What a start on a cluster would put there and submit: the image, the run's folder, the files staged and the exact
    sbatch script (the `--array` line, the allocation, the time limit). Nothing is sent (`compute.hpc.plan-before-send`)."""
    from fichero_server.remote_read.slurm import describe_slurm_read, image_path
    from fichero_server.remote_read.slurm_target import _walltime

    spec = describe_slurm_read(target.cluster, made, time_limit=_walltime(request.timeout), throttle=request.max_in_flight).spec
    return {"image": image_path(target.cluster), "remote_folder": target._dir("<job>"), "staged_files": staged,
            "sbatch_script": spec.sbatch_script}


def _timeout_seconds(text: str) -> int:
    """`2h`, `90m`, `30s` or bare seconds."""
    if not text:
        raise ValueError("the time limit is empty: say `2h`, `90m`, `30s` or seconds")
    return int(text[:-1]) * {"h": 3600, "m": 60, "s": 1}[text[-1]] if text[-1] in "hms" else int(text)


def start(db: Any, request: ReadAtScaleRequest, *, started_by: str,
          target_factory: Callable[[], Any] | None = None, stage: tuple[str, ...] = ("read",)) -> dict[str, Any]:
    """Queue the run. `stage`: the steps each page goes through where it runs (`package.STAGES`): a recipe sends its
    lines and its read placed at one place as one stage (`compute.recipe.fuse-same-place-steps`)."""
    from fichero_server.training.hf_jobs import HfJobsTarget

    _refuse_unless_it_may_go(db, request, stage)
    target = (target_factory or (HfJobsTarget if request.target == TARGET else cluster_target(request.target)))()
    # no token (or key): refused here, by name
    step = resolve_step(request, bucket=getattr(target, "bucket", None))
    detail = {"request": request.model_dump(), "step": step, "stage": list(stage), "flavor": request.flavor,
              "price_per_hour_usd": target.price_per_hour(request.flavor),
              "yes": {"by": started_by, "at": _now(), "to": request.target}, "phase": "waiting"}
    job_id = jobs.enqueue_remote(db, KIND, f"read:{uuid.uuid4()}", target=request.target, detail=json.dumps(detail),
                                 reason="Waiting to send to Hugging Face" if request.target == TARGET else "Waiting to send to the cluster",
                                 started_by=started_by)
    if request.parent_job_id:
        jobs.set_parent(db, job_id, request.parent_job_id)  # under the step that sent it
    return {"job_id": job_id, "flavor": request.flavor, "price_per_hour_usd": detail["price_per_hour_usd"]}


def out_under(db: Any, parent_job_id: str, documents: list[str] | None = None) -> str | None:
    """The read still out under a recipe's step (`compute.recipe.done-is-landed`): the newest one not ended, by its id, so a
    resumed recipe waits on it instead of sending its pages again; with `documents`, the one out for exactly those pages
    (a batch's read sent ahead lives beside the running one, `step-major-batches-pipelined`). A paused one is waited on as
    it is: every pause is a person's or the background pause, and is theirs to lift (review 2026-10-28)."""
    return live_child_for(db, parent_job_id, KIND, documents, lambda d: (d.get("request") or {}).get("scope_ids"))


def _its_recipe_stopped(db: Any, job_id: str, *, ended: bool = False) -> bool:
    """The recipe run this read is under was stopped: a read sent ahead for its next batch (`remote_read.pipeline`) is
    stopped with it, as its running step is, never left reading (and billing) alone. A recipe that ended failed counts
    (the runner's halted path leaves the next batch's read out, and it would bill to the end unadopted); restarts no
    longer set aside a recipe with a far-side child out (#5540), so a failed row is a real end. A done one does not
    stop a running read. With `ended`, a done recipe counts too: nothing has been sent yet, so there is nothing to pay for."""
    from fichero_server.execution.cancellation import cancellation_requested

    parent = jobs.parent_of(db, job_id)
    if parent is None:
        return False
    row = jobs.read_job(db, parent)
    return cancellation_requested(parent) or row is None or row["state"] in (("cancelled", "failed", "done") if ended else ("cancelled", "failed"))


def live_child_for(db: Any, parent_job_id: str, kind: str, documents: list[str] | None,
                   pages_of: Callable[[dict[str, Any]], list[str] | None]) -> str | None:
    """The newest child of `kind` under the row not ended; with `documents`, the newest whose pages (`pages_of` its
    detail) cover them: a read sent ahead whose first pages have landed is still the one out for the rest (a recipe's
    batches never share a page, so it is never another batch's)."""
    for job_id, _state, detail in jobs.children_of(db, parent_job_id, kind, ("waiting", "running", "paused")):
        if documents is None or set(documents) <= set(pages_of(json.loads(detail or "{}")) or ()):
            return job_id
    return None


def _counts(shards: dict[str, dict[str, Any]]) -> dict[str, int]:
    out = {"pending": 0, "submitted": 0, "landed": 0, "failed": 0}
    for shard in shards.values():
        out[shard["state"]] = out.get(shard["state"], 0) + 1
    return out


def _words(counts: dict[str, int], total: int, where: str = "Hugging Face") -> str:
    return (f"Reading on {where}: {counts['landed']} of {total} shards landed, "
            f"{counts['submitted']} running, {counts['failed']} failed")


def land_shard(db: Any, job_id: str, folder: Path, *, pass_name: str, actor: str) -> dict[str, int]:
    """Land one shard's PAGE files as new passes through `format.import`. A page whose file already
    landed is counted, not landed again; a page that no longer exists is set aside, not an error. A page whose read
    failed after its lines step found the lines lands those lines (`lines_only`): that step is done
    (`compute.recipe.done-is-landed`). ponytail: a later stage finds them again where it runs, as the read alone does;
    carrying the landed lines in the package is the upgrade when that time shows in the record."""
    from fastapi import HTTPException

    from fichero_server.actions.registry import ActionContext, registry
    from fichero_server.api.routes.document.format_import import existing_import, file_checksum
    import fichero_server.api.routes.document.format_import  # noqa: F401  (registers format.import)

    outcome = json.loads((folder / "_outcome.json").read_text(encoding="utf-8"))
    ctx = ActionContext(actor=actor, library_path=str(Path(db.path).parent), run_id=job_id)
    counts = {"landed": 0, "already": 0, "unread": 0, "set_aside": 0, "lines_only": 0}
    for source_id, result in sorted(outcome.get("sources", {}).items()):
        lines_only = not result.get("ok") and ((result.get("steps") or {}).get("lines") or {}).get("ok")
        if not result.get("ok"):
            counts["unread"] += 1
            if not lines_only:
                continue
        xml = folder / f"{source_id}.lines.xml" if lines_only else folder / f"{source_id}.xml"
        if existing_import(db, source_id, file_checksum(xml.read_bytes())) is not None:
            counts["already"] += 1
            continue
        try:
            registry.invoke(db, "format.import", {"document_id": source_id, "path": str(xml), "name": pass_name}, ctx)
        except HTTPException as exc:
            if exc.status_code != 404:
                raise
            counts["set_aside"] += 1  # its page was deleted while the job ran (`compute.land.orphans-set-aside`)
            continue
        counts["lines_only" if lines_only else "landed"] += 1
    return counts


def run(db: Any, subject: str, *, target: Any | None = None, sleep: Callable[[float], None] = time.sleep,
        poll_seconds: float | None = None, land: Callable[..., dict[str, int]] = land_shard,
        build: Callable[..., Any] | None = None) -> dict[str, int]:
    from fichero_server.remote_read.package import RUNNER, ReadStep, build_read_package
    from fichero_server.training.hf_jobs import HfJobsTarget, job_root

    from fichero_server.execution import jobs

    job_id = jobs.job_id_for(db, KIND, subject)
    _state, detail = _row(db, job_id)
    if "shards" not in detail and _its_recipe_stopped(db, job_id, ended=True):  # sent ahead, its recipe stopped: nothing leaves
        raise jobs.JobCancelled("Stopped with its recipe run, before anything was sent")
    request = ReadAtScaleRequest(**detail["request"])
    if target is None:
        try:
            target = HfJobsTarget() if request.target == TARGET else cluster_target(request.target)()
        except Exception as exc:
            _out_of_reach_if_running_there(db, job_id, detail, exc)
            raise
    site = getattr(getattr(target, "cluster", None), "name", None) or "Hugging Face"
    work = _work_dir(job_id)
    poll = POLL_SECONDS if poll_seconds is None else poll_seconds
    started_by = (jobs.read_job(db, job_id) or {}).get("started_by") or "owner"
    pass_name = request.pass_name or f"Read at scale ({request.card})"

    if "shards" not in detail:
        step = detail["step"]
        made = (build or build_read_package)(
            db, job_id=job_id, scope_ids=request.scope_ids, out_dir=work / "pkg", shard_size=request.shard_size,
            longest=request.longest, library_root=Path(db.path).parent,
            stage=tuple(detail.get("stage") or ("read",)),  # a row queued before stages is the read alone
            step=ReadStep(**{k: v for k, v in step.items() if k in ReadStep.__dataclass_fields__}))
        detail["package"] = {"sources": len(made.sources), "shards": len(made.shards), "skipped": made.skipped}
        detail["estimate"] = {"pages": len(made.sources), "shards": len(made.shards),
                              "gpu_hours": (len(made.sources) / request.expected_pages_per_second / 3600
                                            if request.expected_pages_per_second else None)}
        _save(db, job_id, detail, reason=f"Sending {len(made.sources)} pages in {len(made.shards)} shards")
        target.send(work / "pkg", job_id)
        detail["shards"] = {str(i): {"state": "pending", "tries": 0} for i in range(len(made.shards))}
        detail["landing"] = {"landed": 0, "already": 0, "unread": 0, "set_aside": 0, "lines_only": 0}
        _save(db, job_id, detail)

    shards: dict[str, dict[str, Any]] = detail["shards"]
    root = job_root(job_id)
    total = len(shards)
    while True:
        _state, latest = _row(db, job_id)
        if latest.get("cancel") or _its_recipe_stopped(db, job_id):
            # What the far side finished before the Stop is kept: landed first, never cancelled
            # (`compute.recipe.stop-keeps-what-landed`).
            seen = target.statuses(job_id) if any(s["state"] == "submitted" for s in shards.values()) else {}
            for key, shard in shards.items():
                if shard["state"] == "submitted" and (seen.get(shard["far_id"]) or target.status(shard["far_id"])).state == "done":
                    shard["ended_at"] = _now()
                    _land_done_shard(db, job_id, detail, target, key, work, land, pass_name, started_by)
            out = [s for s in shards.values() if s["state"] == "submitted"]
            if hasattr(target, "cancel_all") and out:  # a cluster's array: cancelled as one job
                target.cancel_all([s["far_id"] for s in out])
            for shard in out:
                if not hasattr(target, "cancel_all"):
                    target.cancel(shard["far_id"])
                shard.update(state="failed", why="Stopped by you")
            _save(db, job_id, detail)
            where = "Hugging Face" if request.target == TARGET else f"the cluster {request.target}"
            raise jobs.JobCancelled(f"Stopped by you; the running shards were cancelled on {where}")
        running = sum(1 for s in shards.values() if s["state"] == "submitted")
        pending = sorted((k for k, s in shards.items() if s["state"] == "pending"), key=int)
        if pending and hasattr(target, "submit_all"):  # a cluster: one array, the site throttling it (%N), not this loop
            fars = target.submit_all(job_id, [int(k) for k in pending], throttle=request.max_in_flight,
                                     timeout=request.timeout)
            for key in pending:
                shards[key].update(state="submitted", far_id=fars[int(key)], tries=shards[key]["tries"] + 1,
                                   submitted_at=_now(), running_at=None, ended_at=None)
            pending = []
        for key in pending:
            if running >= request.max_in_flight:
                break
            far_id = target.submit(
                job_id, script=RUNNER, flavor=request.flavor, timeout=request.timeout,
                script_args=["--package", f"{root}/data", "--shard", key, "--out", f"{root}/out"],
                dependencies=dependencies_for(detail["step"]),
                labels={"fichero-shard": key})
            shards[key].update(state="submitted", far_id=far_id, tries=shards[key]["tries"] + 1,
                               submitted_at=_now(), running_at=None, ended_at=None)
            running += 1
        _save(db, job_id, detail, reason=_words(_counts(shards), total, site))
        try:
            seen = target.statuses(job_id)  # ONE call for every shard
        except Exception as exc:
            _out_of_reach_if_running_there(db, job_id, detail, exc)
            raise
        detail.pop("out_of_reach", None)
        for key, shard in shards.items():
            if shard["state"] != "submitted":
                continue
            far = seen.get(shard["far_id"]) or target.status(shard["far_id"])  # not listed: asked by id
            if far.state == "running" and not shard.get("running_at"):
                shard["running_at"] = _now()  # queued until now (`activity.resources.everything-measured`)
            if far.state in ("waiting", "running"):
                continue
            shard["ended_at"] = _now()
            if far.state == "done":
                _land_done_shard(db, job_id, detail, target, key, work, land, pass_name, started_by)
            else:
                failure = _far_failure(far, key, total)
                shard.update(state="failed", why=f"{site}: {failure['words']}" if hasattr(target, "cluster") else failure["words"], failure=failure,
                             last_lines=target.last_lines(shard["far_id"])[-5:])
        counts = _counts(shards)
        _save(db, job_id, detail, reason=_words(counts, total, site))
        if counts["pending"] == 0 and counts["submitted"] == 0:
            break
        if _row(db, job_id)[1].get("catch_up"):  # asked to look now (after the Mac slept): skip this wait, once
            detail.pop("catch_up", None)
            _save(db, job_id, detail, keep_catch_up=False)
            continue
        sleep(poll)
    counts = _counts(shards)
    words = f"Done: {counts['landed']} of {total} shards landed, {detail['landing']['landed']} pages read"
    if counts["failed"]:
        words += f"; {counts['failed']} shards failed (re-send them)"
    elif hasattr(target, "remove"):  # a cluster; Hugging Face keeps nothing of a finished Job
        words += copies_left(db, target, job_id)
    detail.pop("catch_up", None)  # a request made as the run ended has nothing left to hurry
    _save(db, job_id, detail, reason=words, keep_catch_up=False)
    return counts


def _land_done_shard(db: Any, job_id: str, detail: dict[str, Any], target: Any, key: str, work: Path, land: Any,
                     pass_name: str, started_by: str) -> None:
    """Fetch and land one shard the far side finished, and write it into the row's counts."""
    part = f"shard-{int(key):05d}"
    detail["landing_now"] = key  # the far side ended it; its pages are not landed yet
    _save(db, job_id, detail)
    try:
        folder = target.fetch_part(job_id, part, work / "out" / part)
        result = land(db, job_id, folder, pass_name=pass_name, actor=started_by)
    except BaseException:
        detail.pop("landing_now", None)  # the run ends here: the row must not say `landing`
        _save(db, job_id, detail)
        raise
    detail.pop("landing_now", None)
    for name, value in result.items():
        detail["landing"][name] = detail["landing"].get(name, 0) + value
    detail["shards"][key].update(state="landed", landed=result, seconds=_shard_seconds(folder))


def copies_left(db: Any, target: Any, job_id: str) -> str:
    """`source.onboard.copies-may-stay-on-cluster`: the run's working copies stay for re-runs only when the project
    said so; otherwise they leave once every shard has landed (with failed shards they wait for the re-send)."""
    from fichero_server.recipes.answers import copies_may_stay
    from fichero_server.recipes.project import read_project_setup

    if copies_may_stay(read_project_setup(Path(db.path).parent)["answers"]):
        return "; the working copies stay on the cluster for re-runs"
    try:
        target.remove(job_id)
    except Exception as exc:  # the pages are read and home; a folder left behind is said, not a failed run
        return f"; the working copies could not be removed from the cluster ({exc})"
    return "; the working copies were removed from the cluster"


def _out_of_reach_if_running_there(db: Any, job_id: str, detail: dict[str, Any], exc: Exception) -> None:
    """This engine cannot reach Hugging Face for shards that may still run there: the row stays
    running with the reason, never failed (#5449). Anything else is for the caller to raise."""
    from fichero_server.remote_read.slurm_target import ConnectionLost
    from fichero_server.training.hf_jobs import cannot_reach, out_of_reach_reason

    submitted = [s for s in (detail.get("shards") or {}).values() if s.get("state") == "submitted"]
    lost = isinstance(exc, ConnectionLost)
    if not (submitted and (lost or cannot_reach(exc))):
        return
    reason = (f"Needs attention: {exc}. The {len(submitted)} shards sent there may still be running; the row follows them "
              "again when the connection is back (sign in again in Settings, Compute).") if lost else \
        out_of_reach_reason(f"its {len(submitted)} shards sent there")
    detail["out_of_reach"] = {"at": datetime.now(timezone.utc).isoformat(), "why": str(exc)}
    _save(db, job_id, detail, reason=reason)
    raise jobs.JobOutOfReach(reason) from exc


def resend_failed(db: Any, job_id: str) -> int:
    """Send the failed shards again, and only those (`compute.job.sparse-resubmit`); returns how many."""
    state, detail = _row(db, job_id)
    if state in ("waiting", "running"):
        raise ValueError("the job is still running; its failed shards are re-sent when it ends")
    failed = [k for k, s in (detail.get("shards") or {}).items() if s["state"] == "failed"]
    for key in failed:
        detail["shards"][key].update(state="pending", why=None)
    detail.pop("cancel", None)
    _save(db, job_id, detail, keep_cancel=False)
    if failed:
        jobs.requeue(db, job_id, reason=f"Re-sending {len(failed)} failed shards")
    return len(failed)


def request_cancel(db: Any, job_id: str) -> str:
    state, detail = _row(db, job_id)
    if state == "waiting":
        from fichero_server.execution import jobs

        jobs.cancel_waiting(db, job_id)
        return "cancelled"
    if state == "running":
        detail["cancel"] = True
        _save(db, job_id, detail, reason="Stopping: cancelling the running shards on Hugging Face")
    return state


def _shard_seconds(folder: Path) -> float | None:
    """How long the shard took where it ran: the runner's own record, kept for the estimate against the actual."""
    try:
        return float(json.loads((Path(folder) / "_outcome.json").read_text(encoding="utf-8")).get("seconds"))
    except (OSError, ValueError, TypeError):
        return None


def far_state(status: dict[str, Any]) -> str:
    """Where the run is, in words, on the far side (`activity.remote-under-its-step`): queued, running, landing, done, failed."""
    counts = status["counts"]
    if status.get("landing_now") is not None:
        return "landing"
    if counts.get("submitted"):
        return "running"
    if counts.get("pending"):
        return "queued"
    if counts.get("failed"):
        return "failed"
    return "done" if counts.get("landed") else "queued"


def remote_row(status: dict[str, Any]) -> dict[str, Any]:
    """What Activity's row shows for a remote run, and what it offers (Cancel, Retry failed shards, Catch up)."""
    state = far_state(status)
    done, total = status.get("shards_done", status["counts"].get("landed", 0)), status.get("shards_total") or sum(
        status["counts"].values())
    offers = {"queued": ["Cancel", "Catch up"], "running": ["Cancel", "Catch up"],
              "landing": ["Cancel", "Catch up"], "failed": ["Retry failed shards"]}
    return {"target": status.get("target"), "far_state": state, "shards": f"{done} of {total} shards",
            "pages_landed": status.get("pages_landed", 0), "offers": offers.get(state, [])}


def catch_up(db: Any, job_id: str) -> str:
    """After the Mac slept: look at the far side now. A live run skips its next wait; a run the scheduler dropped
    (paused, failed with shards still out) is queued again and carries on from its recorded shards."""
    state, detail = _row(db, job_id)
    if state in ("running", "waiting"):
        detail["catch_up"] = True
        _save(db, job_id, detail)
        return state
    out = any(sh.get("state") == "submitted" for sh in (detail.get("shards") or {}).values())
    if not (state == "paused" or (state == "failed" and out)):
        # a finished run is never brought back: resending it would be billed again
        raise ValueError(f"nothing to catch up with: the run is {state} and has no shard still out")
    jobs.requeue(db, job_id, reason="Catching up with the far side")
    return "waiting"


def times(shards: dict[str, dict[str, Any]], price_per_hour_usd: float | None,
          now: datetime | None = None) -> dict[str, Any]:
    """A remote read's time queued and time run, summed over its shards, from the moments each was sent, first seen
    running and seen ended (`activity.resources.everything-measured`, #6588): node hours are its run time (one node a
    shard), its cost the run hours at the target's price when it has one. A shard sent before these were recorded
    counts in neither; nothing measured reads None, never 0."""
    now = now or datetime.now(timezone.utc)

    def at(value: Any) -> datetime | None:
        return datetime.fromisoformat(value) if isinstance(value, str) else None

    queued = run = 0.0
    measured = False
    for shard in shards.values():
        sent, began, ended = at(shard.get("submitted_at")), at(shard.get("running_at")), at(shard.get("ended_at"))
        if sent is None:
            continue
        measured = True
        queued += max(0.0, ((began or ended or now) - sent).total_seconds())
        if began is not None:
            run += max(0.0, ((ended or now) - began).total_seconds())
    if not measured:
        return {"queued_seconds": None, "run_seconds": None, "node_hours": None, "cost_usd": None}
    hours = run / 3600
    return {"queued_seconds": round(queued, 1), "run_seconds": round(run, 1), "node_hours": round(hours, 4),
            "cost_usd": round(hours * price_per_hour_usd, 4) if price_per_hour_usd else None}


def _far_failure(far: Any, key: str, total: int) -> dict[str, Any]:
    """A shard the far side ended failed, as `llm/failure.classify` words it (`runner.kinds.one-table`, #6354): the far side's own
    message is classified and kept redacted as `detail`; it is never the row's words."""
    from fichero_server.llm import failure

    return failure.classify(None, far.message or far.stage, step=f"shard {key}", total=total).model_dump(mode="json")


def status(db: Any, job_id: str) -> dict[str, Any]:
    state, detail = _row(db, job_id)
    from fichero_server.execution import jobs

    reason = (jobs.read_job(db, job_id) or {}).get("reason")
    shards = detail.pop("shards", {}) or {}
    measured = times(shards, detail.get("price_per_hour_usd"))
    counts = _counts(shards)
    failed = {k: {"why": s.get("why"), "failure": s.get("failure"), "last_lines": s.get("last_lines")} for k, s in shards.items() if s["state"] == "failed"}
    seconds = [s["seconds"] for s in shards.values() if s.get("seconds") is not None]
    out = {"job_id": job_id, "state": state, "reason": reason, "counts": counts, "failed_shards": failed,
           "target": (detail.get("request") or {}).get("target", TARGET),
           "shards_done": counts["landed"], "shards_total": sum(counts.values()),
           "pages_landed": (detail.get("landing") or {}).get("landed", 0),
           "shards": [{"shard": int(k), "state": s["state"], "far_id": s.get("far_id"), "tries": s.get("tries", 0),
                       "why": s.get("why"), "last_lines": s.get("last_lines"), "seconds": s.get("seconds")}
                      for k, s in sorted(shards.items(), key=lambda kv: int(kv[0]))],
           "estimate": detail.get("estimate"),
           "actual": {"seconds_per_shard": sum(seconds) / len(seconds) if seconds else None,
                      "gpu_hours": sum(seconds) / 3600 if seconds else None},
           **{k: v for k, v in detail.items() if k in ("package", "landing", "landing_now", "flavor", "price_per_hour_usd", "step")}}
    out["times"] = measured
    out["far_state"] = far_state(out)
    out["hf_spend"] = _hf_spend(db) if out["target"] == TARGET else None
    return out


def _hf_spend(db: Any) -> dict[str, Any]:
    """This month's Hugging Face spend against the project's cap, for the run's Inspector (`source.onboard.spend-cap`)."""
    from fichero_server.recipes.answers import spend_cap
    from fichero_server.recipes.project import read_project_setup
    from fichero_server.recipes.train_offers import spend_this_month

    return spend_this_month(db, cap=spend_cap(read_project_setup(Path(db.path).parent)["answers"]))


def register_job_kinds() -> None:
    if KIND not in jobs.KINDS or jobs.KINDS[KIND].run is None:
        jobs.register_kind(KIND, lambda db, subject: run(db, subject), model=None, lane="remote", name="Read at scale",
                           cancel=request_cancel)  # Stop on its row cancels the running shards (#5356)
