# Remote Compute — Running on ACENET (Alliance clusters) — Design Spec (#5642)

> Milestone: remote-compute
> Manual: TBD — the user manual needs "Running on a university cluster": adding ACENET, the one-time
> key, what Fichero asks before pages leave the Mac, watching a run, results coming back.
>
> Design-led (Testing Constitution). **Status: DRAFT — first pass 2026-10-09 from a design session with
> the maintainer; critiqued 2026-10-10 (the Critique section below, folded into the design and behaviours).** A slice of the compute
> set: read `remote-compute.md` and `linux-server-image.md` first. Behaviours are **[GAP]** (#5642) unless tagged otherwise; **[BROKEN]** where today's code contradicts the line.
> Claims about our code are **VERIFIED** (with a path) or **INFERRED**; claims about the Alliance are
> **CITED** (Sources below) or **TO CONFIRM** with ACENET.
> Shareable summary and the questions for ACENET: https://claude.ai/artifact/KYaVjiLFk4r3WKUAtiUrne

## Intent

A researcher whose project is too big for the Mac (a 32B–70B model, or a million IIIF pages) sends the
heavy work to ACENET's GPUs and gets the results back into the project, without learning Slurm. Two
kinds of work: **reading** (inference: a large model reads pages) and **fine-tuning by distillation**
(a large teacher answers corrected pages; a small 3–8B student is trained on them and comes back to run
on the Mac with MLX). The project, corrections and review stay on the Mac; the cluster sees only what a
run needs.

**Ruled 2026-10-09: don't write our own where an established tool does it.** Slurm's own features,
Globus Transfer and (if supported) Globus Compute, vLLM for serving, FSDP for training. Fichero's runner
stays thin: it decides what runs, shows the plan and GPU hours, and folds results back exactly once
with provenance.

## What exists today

- Cluster profiles: `/api/hpc/clusters` (host alias, user, project folder; the person's own key)
  — VERIFIED `api/routes/ai/hpc.py`, `workflows/remote_jobs.py`.
- A reading run described as a Slurm array under Apptainer (`--nv`), one task per shard, resubmitting only
  failed shards — VERIFIED `remote_read/slurm.py`. It prefetches IIIF pages on the login node, which the
  cluster's rules below forbid at any size: that prefetch moves off the login node (Critique, 2).
- Dry run ("show me what will run") — VERIFIED `hpc/dry-run-submit`.
- Live submission is disabled (`SshCliSubmitter`, `compute.job.live-submit`) — VERIFIED. As designed it
  shells out to `ssh`/`rsync` and reads `~/.ssh`, which the sandboxed app cannot do (#4555) — INFERRED
  from the sandbox rules in `sandbox-refuses-downloaded-code`.

### Read again 2027-01-02 (origin/integration f977a53340; every line read in the code, the broken ones run against a fake login shell)

The list above is the first pass of 2026-10-09. Since then the key, the sign-in, the live check and two Slurm targets
were built. No run started from the app, the CLI or MCP reaches a cluster yet. What a run needs, in order:

| Step | Code | Today |
|---|---|---|
| Add the cluster | `api/routes/ai/hpc.py` (`/clusters`), kept in the `hpc.clusters` setting | works |
| Make the key | `api/routes/ai/hpc.py:436` `make_cluster_key`, `remote_read/ssh_prompts.py` | works; the person pastes the public half into CCDB |
| Sign in, with the second factor | `api/routes/ai/hpc.py:561` `sign_in`, `remote_read/slurm_target.py:169` `open_master`; prompts at `api/routes/ai/hpc.py:535` | works against a fake `ssh`; not yet run against a cluster |
| Check | `api/routes/ai/hpc.py:611` `check_cluster_live`, `remote_read/cluster_check.py:7` | works; it does not look for the image or the run folder |
| Build the target for a run | `remote_read/job.py:147` `cluster_target`; training asks it too (`training/job.py:161`) | **always refuses** ("the app's key and sign-in step are not built yet"); only tests pass a target in |
| Send | `remote_read/slurm_target.py:86` `send` | one `ssh` call for each file; the shard tars (`remote_read/package.py:118` `pack_shards`) have no caller |
| Submit | `remote_read/slurm_target.py:268` `submit_all` (a read), `remote_read/slurm_target.py:334` `submit` (a training) | written; a training's script folder is never made |
| Poll | `remote_read/slurm_target.py:291` `statuses`, `remote_read/slurm_target.py:110` `status` | one `sacct` call; a task not listed yet raises; the ids are kept in memory only |
| Fetch | `remote_read/slurm_target.py:298` `fetch_part`, `remote_read/slurm_target.py:359` `fetch` | one tar for a shard, one for a training |
| Land in the project | `remote_read/job.py` `land_shard` (the PAGE import), `training/landing.py` `land_trained_reader` | the same code as Hugging Face Jobs |

Two readers can be sent: a Kraken reader (PP-OCRv6 is one) and a vision model (`remote_read/package.py:177`,
`remote_read/runner.py:208`). Both find their own lines on the page where the job runs. One trainer can be sent: the
Kraken trainer (`training/hf_kraken_train.py`), which also fine-tunes PP-OCRv6. The steps that make this work end to
end are Stage 0 of the build order. They come before every other stage (owner 2027-01-02).

## The cluster's rules (CITED)

- Login nodes: light work only (about 10 CPU-minutes and 4 GB; 400% CPU, 4G memory, 4 sessions per
  user); no servers or model runs. [S1][S2]
- Compute nodes have no internet (Rorqual "designed for scientific calculations that do not require
  access to the internet"). [S3]
- SSH requires multifactor authentication; unattended workflows use **automation nodes**: CCDB-uploaded
  constrained keys only, no PTY or forwarding, access granted by support after describing the commands.
  [S4] Hostnames and the allowed-command options are TO CONFIRM.

## The design

### Flow (what the researcher sees)

1. **Set up once.** Add the cluster (host, user, project folder, allocation account). Fichero makes its
   own key; the public half goes into CCDB; the private half stays in the engine's own key folder (mode 0700, readable only by the engine), not the Keychain. Test Connection checks
   the folder, Apptainer, the GPU driver version, and that the image is there. The image is never built
   on the cluster: CI builds the Apptainer image and publishes it to a registry (an OCI/ORAS artifact); it is pulled once onto `/project` from a data-transfer node (or uploaded from the Mac), never on a login node and never inside a job (compute nodes are offline).
2. **Plan.** On a step or a recipe, Where: ACENET. Before anything leaves, the plan in words: pages, model,
   GPUs, GPU hours, time estimate, that pages leave the Mac (asked once per project, as egress already is).
3. **Stage.** Pages as tar shards and the model weights go to `/project` by Globus Transfer through the
   Alliance's endpoints (SFTP only for small sets); 140 GB of 70B weights never pass through a login node.
   Shards, not one file per page: `/project` has file-count quotas that a million pages would break. The
   image is pulled once and shared.
4. **Submit.** One Slurm job per recipe step (the chain `remote-compute.md` describes), each an array of
   batches, throttled (`--array=0-N%K`), the allocation named, a warning signal before walltime
   (`--signal=B:USR1@300`). A batch is sized to finish inside the site's shorter walltime class (jobs of
   about 3 h or 12 h are scheduled sooner; the classes are in the site profile, TO CONFIRM). Large models
   read with vLLM's offline batch inference inside each task's own process, tensor-parallel across the
   job's GPUs: no server to start and wait for. The GPU request (`--gpus=h100:1`, MIG slice names) is the
   site profile's, TO CONFIRM.
5. **Watch.** `sacct -j <id> --parsable2` at the interval `compute.job.poll-is-gentle` sets, while the app is open;
   each batch writes `done/<n>.json` or `failed/<n>.json`. One Activity row: queued, running N of M, done.
6. **Bring back.** Finished batches' results (one PAGE XML per page in each batch's tar, plus `_outcome.json`; the format `format.import` lands today; see the result-format decision below) are downloaded as they land and folded in exactly once, with provenance (job,
   node, model, image digest). Failed batches can be resent alone. The run folder is cleaned up.

### The target: SlurmTarget behind the read-at-scale loop

The read-at-scale loop (`remote_read/job.py`: package, shards, submit, poll, fetch, land, resend, cancel) already talks to its target through one small interface (`send/submit/statuses/status/fetch_part/cancel/last_lines/price_per_hour`, `training/hf_jobs.py`). A `SlurmTarget` implements that interface. The cluster gets no second runner (`compute.job.one-runner`). Bulk moves by Globus; small sets by the SSH carrier.

**Result format (A0 default, 2026-10-17; for the manager to ratify):** one PAGE XML per page, one tar per batch, plus `_outcome.json`, landed by `format.import` as a new pass. `transfer-and-results.md` still describes `records.jsonl` for clusters; that is open until reconciled.

### Who talks to the cluster

- **A. The Mac app** over SSH in the engine (`asyncssh`, bundled; not the `ssh` program). Before
  automation-node access: one MFA push at submit, the connection kept for the session; when the session
  lapses, watching stops until the person signs in again, so without automation access a run is an
  attended run. After: the automation node with a constrained key, nothing asked.
- **B. Globus Compute** (if ACENET supports endpoints): an endpoint submits Slurm jobs for us, sign-in
  through the institution; preferred over our own SSH if available. TO CONFIRM.
- **C. An always-on coordinator** (the full Linux image on a lab server) that the app pairs with: watches
  with the laptop closed, shared by a lab. Built on A or B. **Not in the first version** (Critique, 8): an
  Alliance Cloud VM needs its own cloud allocation and still needs automation access.

### Two images (`linux-server-image.md`)

- **Worker** (cluster jobs): readers (Kraken, YOLO, spaCy), vLLM, training (FSDP), the page loader, the
  runner. No API server, DuckDB, LanceDB, MCP or CLI. amd64 only (the clusters' GPU nodes); Apptainer from
  the Docker image, built in CI. CUDA build no newer than the cluster's driver.
- **Coordinator**: the full engine (#5640 for its LLM runtime).

### Model sizes (planning estimates, H100 80 GB; to be measured on Rorqual)

| Model | Reading | Fine-tuning | Weights |
|---|---|---|---|
| 3–8B | MIG slice or 1 GPU | 1 GPU | 6–16 GB |
| 32B | 1 GPU 16-bit, or 4-bit on a slice | QLoRA 1 GPU; LoRA 2–4 | ~64 GB |
| 70B | 2 GPUs 16-bit (tensor parallel), or 1 GPU 4-bit | QLoRA 1–2; LoRA a 4-GPU node (FSDP) | ~140 GB |

### At scale: 1,000,000 IIIF pages

Fetch off the cluster's login nodes (on the Mac, a lab server, or a data-transfer node ACENET recommends), politely (a few requests
a second, honour the server's limits: about 3 days at 4/s), at the reader's size (e.g. 2000 px long side:
0.5–1 TB, not several TB). The project keeps IIIF references, not copies. Roughly 300–800 GPU-hours for a
32B model (twice for 70B): a RAC-sized request; a 1,000-page pilot measures the real rate first.

### Rehearsal before ACENET (maintainer 2026-10-09: know it works before the cluster)

Three layers, cheapest first; each is a test environment for the same runner:

1. **Scheduler logic, no GPU:** Slurm in Docker in CI (submit, arrays, `sacct` states, timeout,
   requeue, failed batches). Free. Not on the M4, which is usable only when idle and on power.
2. **The GPU work itself:** the worker image on a paid GPU: Hugging Face Jobs (already used for vision
   LoRA training, #5398) or a rented GPU machine. Proves the image, vLLM serving, 32B/70B memory, LoRA
   training, and measures pages per second. Not Slurm, so it does not test the runner.
3. **A full rehearsal:** a rented GPU machine (one or a few H100s by the hour) set up like a cluster:
   Slurm and Apptainer installed, outbound internet blocked on the "compute" side, a login side with
   internet. The whole flow runs against it exactly as it would on ACENET. A few dollars an hour.

Only after layer 3 passes does the request go to a real cluster.

### Other sites (not only Canadians)

Nothing here is ACENET-only. Most university and national clusters use Slurm and Apptainer (Singularity),
Globus for data and an allocation account; they differ in MFA, automation access, internet on compute
nodes, GPU types and limits. So a cluster profile records the site's choices: scheduler (Slurm only for
now), container runtime, how unattended access works (automation node, MFA per
session, Globus Compute), transfer (Globus or SFTP), allocation, GPU types, walltime limit, and whether
compute nodes are online. ACENET (Rorqual) is the first profile; others (for example Princeton's
Research Computing clusters, Penn's, the US ACCESS resources) are added by filling a profile and running
Test Connection, each site's details CONFIRMED with that site rather than assumed.

## Critique (2026-10-10)

What holds: a thin runner over Slurm's own features; throttled arrays; the walltime warning signal;
checkpoint then a dependent job; `sacct --parsable2` with done/failed markers and failed shards resent
alone; unpacking to `$SLURM_TMPDIR`; tar shards; the rehearsal ladder; a 1,000-page pilot before a RAC
request; site profiles as data. What changed, each folded in above:

1. **No image building on a login node.** Converting a multi-GB CUDA image to a `.sif` exceeds the login
   node's limits. CI builds and publishes it; the cluster pulls.
2. **No IIIF fetching on a login node**, at any size (today's `remote_read/slurm.py` does): the Mac, a lab
   server or a data-transfer node fetches.
3. **Weights staged by Globus or a data-transfer node**, never through a login node.
4. **File-count quotas** on `/project`: shards and per-batch tars, never one file per page.
5. **Batches sized to the walltime classes** that are scheduled soonest; the classes live in the profile.
6. **vLLM offline batch inference**, not a server (as `jobs-and-fine-tuning.md` already says).
7. **MFA without automation access means attended runs.**
8. **Cut for the first version:** the coordinator on an Alliance Cloud VM, LSF and PBS, the arm64 worker
   image, and the vLLM server mode.

Adopted rather than written: Globus Transfer (Alliance endpoints), Globus Compute if ACENET runs endpoints,
vLLM offline inference, `resume_from_checkpoint` with `--requeue` for training, `sacct` as it is.

## Behaviors

- `compute.hpc.key-once` — **[PARTIAL]** (#5642) Fichero makes the key; the person pastes the public half into CCDB once; the private half is in the engine's own key folder (mode 0700), not the Keychain; no `~/.ssh` access. Built 2027-01-02 (read in the code): the engine makes the pair and keeps the private half in its own folder (`api/routes/ai/hpc.py:436`, `remote_read/ssh_prompts.py`); the public half is shown again on request; `SshShell` passes the key with `-i` and reads no `~/.ssh` (`workflows/remote_jobs.py:574`). Tests: `fichero-server/tests/unit/api/test_routes_hpc.py`, `fichero-server/tests/unit/remote_read/test_cluster_key_type.py`. Not built: the app's row that shows the public half and links CCDB.
- `compute.hpc.test-connection` — **[PARTIAL]** (#5642) checks the folder, Apptainer, the allocation and the GPU driver against the image's CUDA, and stages the image. Built 2027-01-02 (read in the code): the live check runs five steps on the login node (`remote_read/cluster_check.py:7`: hostname, storage, Apptainer, GPUs, fair share), each passed, failed with its reason or not tried. Test: `fichero-server/tests/unit/remote_read/test_cluster_check.py`. Not built: the run folder, the allocation by name, the GPU driver against the image's CUDA, and the image staged.
- `compute.hpc.plan-before-send` — **[GAP]** (#5642) pages, model, GPUs, GPU hours and that pages leave the Mac, shown and agreed before anything is sent. (#5642) `dry-run-submit` (`api/routes/ai/hpc.py`) builds one array index per INPUT FILE, right for a workflow run and wrong for a page read: it must also take the pages and show K, the pages in each task, the `--array` line, GPU-hours and the queue wait (`sinfo`) before anything is sent. Dry-run only, tested on the fake login shell; no submission, no cluster spend.
- `compute.hpc.stage-as-shards` — **[PARTIAL]** (#5457) local pages travel downscaled (longer side `fetch.longest`) as one tar per shard (`pack_shards`); the runner unpacks its tar to `$SLURM_TMPDIR` and removes it after. Not yet: the upload itself (Globus/SFTP), per-batch result tars. Test: `fichero-server/tests/unit/remote_read/test_read_package.py`. Read 2027-01-02: `pack_shards` (`remote_read/package.py:118`) is called by its test only. A real send (`remote_read/slurm_target.py:86`) puts each file of the package by itself, one `ssh` call a page image. *Built (#5239):* the same test file also pins the package's `job.json` fields (`test_the_job_file_names_its_version_step_card_and_input_ids`); this bullet's status is unchanged.
- `compute.hpc.sbatch-fits-the-site` — **[OK]** (#5457) the script names the allocation, a typed GPU (`--gres=gpu:h100:1`), `--signal=B:USR1@120` and `--requeue`, sets `HF_HUB_OFFLINE=1` (compute nodes are offline), and names a partition only when the person gave one. Test: `fichero-server/tests/unit/remote_read/test_read_on_slurm.py`.
- `compute.hpc.slurm-target` — **[PARTIAL]** (#5457) `SlurmTarget` (`remote_read/slurm_target.py`) has the surface `HfJobsTarget` has (send, submit, statuses, status, fetch_part, last_lines, cancel) over a `Shell` seam, tested against a fake login shell. `SshShell` drives the system `ssh` with one ControlMaster connection (no new dependency; asyncssh ruled out, 2026-10-17) and refuses without a key. Not yet: the second factor passed through the app (it is answered where ssh asks), the engine-held key, and a real cluster `target` (`read-at-scale` takes `target`; `SlurmReadTarget` runs the loop over a fake login shell, one single-task `sbatch --array=<n>` per shard, results home as one tar; a cluster is refused by name until the key and sign-in exist). Test: `fichero-server/tests/unit/remote_read/test_slurm_target.py`. Built 2027-01-02 (read in the code; this replaces the two missing pieces named just before): the second factor passes through the app (`api/routes/ai/hpc.py:535` lists what `ssh` asks, `remote_read/slurm_target.py:169` opens the one connection) and the key is the engine's own (`api/routes/ai/hpc.py:436`). `SlurmReadTarget` (`remote_read/slurm_target.py:223`) and `SlurmTrainTarget` (`remote_read/slurm_target.py:311`) run the read loop and the training job over a fake login shell. Not built: anything that builds the target for a real run, and four lines of it are broken; both are Stage 0 of the build order. Test: `fichero-server/tests/unit/remote_read/test_slurm_target.py`.
- `compute.hpc.training-is-a-place` — **[PARTIAL]** (#5642, #5440; owner, 2026-12-08) ACENET is a first-class place for training and big runs
  next to Hugging Face Jobs: free on the allocation but queued, so the offer shows the expected wait (from the queue, `compute.job.queued-says-so`)
  against Hugging Face Jobs' price and time (`training.place.small-mac-offers-remote` owns the default rule). A training job reuses the
  same submit, bring-back and failure-in-words path as reading on the cluster (`compute.hpc.slurm-target`, `compute.hpc.failure-states-in-words`).
  *Test (to write):* test_training_job_uses_the_read_submit_path_5642.py.
  Built 2027-01-02 (read in the code): a Kraken reader trains on a cluster through the same training job over a fake
  login shell (`remote_read/slurm_target.py:311` `SlurmTrainTarget`, `TrainKrakenRequest.target`;
  `fichero-server/tests/unit/training/test_train_on_a_cluster_5769.py`). Still missing: a run that reaches it (Stage 0),
  the expected wait on the offer, a start action on the offer (`recipes/train_offers.py:172` gives none), and a vision
  LoRA on a cluster.
- `compute.hpc.submit-array` — **[PARTIAL]** (#5642; built: a read on a cluster is ONE array for every shard still to send (`SlurmReadTarget.submit_all`, `--array=0-K%N`, the site throttling it), a re-send of failed shards an array of only those, Stop one `scancel` an array (`cancel_all`), Hugging Face unchanged (a Job a shard, refused at start under a $0 or unset cap, #8391); not yet: the allocation and walltime signal per step, vLLM offline batch inference in the task, and a real cluster; test: `fichero-server/tests/unit/remote_read/test_read_at_scale_job.py`) one Slurm job per recipe step, each a throttled array with the allocation and the walltime signal; large models read by vLLM offline batch inference inside the task, no server. (#5642; owner, 2026-10-19; plan in `briefs/speed-many-pipelines-2026-10-19.md`) A run of P pages is ONE array of K tasks, each reading its own slice with its own model load. WHAT EXISTS: `remote_read/slurm.py` DESCRIBES such an array (a task per shard, sparse resubmit `--array=3,7`), but the run path does not use it: `SlurmReadTarget` sends one single-task `sbatch --array=<n>` PER SHARD, K separate submissions. The gap is to submit the run as one array. K = ceil(P / pages per task), pages per task from `size_run` (measured rate, shortest walltime class), then clamped by the queue limits (`MaxArraySize`, most jobs one person may queue; pages per task grows until K fits) and throttled (`--array=0-K-1%T`). Not built: the one-array submit and the clamp. Read 2027-01-02: the run path now uses the one array (`remote_read/job.py:357` calls `submit_all`). The older per-shard `submit` (`remote_read/slurm_target.py:251`) is left with tests as its only callers: a second path to retire.
- `compute.hpc.nothing-heavy-on-a-login-node` — **[PARTIAL]** (#5642; built: a package's IIIF pages are fetched on this Mac before it is sent (`SlurmReadTarget.send`) and travel in it, and the run's description has no login-node step; not yet: the image pulled from CI and the weights by Globus or a data-transfer node, rather than copied in through the login node; test: `fichero-server/tests/unit/remote_read/test_slurm_target.py`) no image build, page fetch or weight copy runs on a login node; the image comes from CI by pull, pages and weights by Globus or a data-transfer node.
- `compute.hpc.batches-fit-the-walltime` — **[PARTIAL]** (#5642, #5566; the sizing rule is `remote_read/sizing.py` `size_run`, tested in `fichero-server/tests/unit/remote_read/test_sizing.py`: shortest class, 20% margin, more shards for a slow reader, GPU-hours from the rate; not yet fed by a real pilot or the plan) a batch is sized from measured pages per second to finish inside the site profile's shorter walltime class.
- `compute.hpc.shards-not-files` — **[PARTIAL]** (#5457) the package no longer copies a full-size file per image: pages are downscaled and packed as a tar per shard (`remote_read/package.py`). Results still return as one PAGE XML per page, not a per-batch tar. Test: `fichero-server/tests/unit/remote_read/test_read_package.py`. Built note (#8314): pages scale side by side and only the scaled file is hashed; on Hugging Face the images sync once to a shared bucket prefix.
- `compute.hpc.status-from-sacct` — **[PARTIAL]** (#5457) one `sacct` call covers every task of the array and is read into the job row's words (`remote_read/slurm_target.py`). Not yet: the poll every few minutes, one Activity row, picked up on reopen. Test: `fichero-server/tests/unit/remote_read/test_slurm_target.py`. (#5642) Activity shows ONE row for the run, "Reading on <cluster>: 7 of 12 tasks done, 2 running, 1 waiting in the queue, 2 failed · 3,400 of 6,000 pages", from that one `sacct` call plus the pages landed so far; a task's own line says its state and its last log lines; results land as each task finishes, not only at the end. Read 2027-01-02: a cluster run's row still says "Reading on Hugging Face" (`remote_read/job.py:246`), and its Stop says it cancels "on Hugging Face" (`remote_read/job.py:490`).
- `compute.hpc.failure-states-in-words` — **[PARTIAL]** (#5457) TIMEOUT, OUT_OF_MEMORY, NODE_FAIL, PREEMPTED, FAILED and CANCELLED are said in words from `sacct`. Not yet: TIMEOUT resumes, OUT_OF_MEMORY resizes, NODE_FAIL/PREEMPTED requeue, a batch failing twice is set aside. Test: `fichero-server/tests/unit/remote_read/test_slurm_target.py`. (#5642) A failed task fails only ITS pages ("pages 1,501 to 2,000: out of memory, 2 tries"); the run's other pages land and stay. Retry is per task (the sparse array), once automatically for NODE_FAIL/PREEMPTED, with a smaller slice for OUT_OF_MEMORY and TIMEOUT; a task that fails twice is set aside and offered as "Read these pages again". (2026-11-18) The words map onto the one failure table and add no kind of their own: TIMEOUT and OUT_OF_MEMORY → `memory` (a smaller slice on Retry), NODE_FAIL and PREEMPTED → `interrupted` (resent once), CANCELLED → stopped; a login or sign-in that drops while shards are out WAITS out of reach and says "sign in again", it never fails the run (`compute/runner-reliability.md` `runner.remote.cluster`; today `SlurmError` is not in `cannot_reach`, so the run fails with shards still running).
- `compute.hpc.resume-long-training` — **[PARTIAL]** (#5642, #5240; `training/resumable.py`, see `compute.tune.survives-the-time-limit`; test `fichero-server/tests/unit/training/test_resumable_training.py`; the continuation is the same job re-queued, not a dependent job) a fine-tune checkpoints at the warning signal and continues in a dependent job.
- `compute.hpc.results-exactly-once` — **[GAP]** (#5642) results fold in once, with job, node, model and image digest, even if downloaded twice or resubmitted.
- `compute.hpc.mfa-modes` — **[PARTIAL]** (#5642) one MFA push per session before automation-node access, and the run is attended (watching stops when the session lapses, said in words); none after. Built 2027-01-02 (read in the code): one sign-in opens one connection that every later command reuses for four hours (`workflows/remote_jobs.py:574` `build_ssh_command`), and what `ssh` asks reaches the app (`fichero-server/tests/unit/remote_read/test_ssh_second_factor.py`). Not built: the run marked attended; a lapsed session that makes the run wait. Today a dropped connection fails the run, because `SlurmError` is not one of the failures `training/hf_jobs.py:111` `cannot_reach` knows.
- `compute.hpc.slim-worker-image` — **[PARTIAL]** (#5642, #5241) the worker image carries only what jobs need, amd64, built and published by CI, Apptainer-ready. Built: `fichero-server/docker/worker.Dockerfile` (the runner's own PEP 723 dependencies, no MLX, an ordinary user) and `.github/workflows/worker-image.yml` (amd64 build, import check, publish to ghcr.io from main). Not yet: CI has not run it; vLLM/CUDA (A2); the Apptainer pull on a cluster. Test: `fichero-server/tests/unit/remote_read/test_worker_image.py`.
- `compute.hpc.rehearsed-before-a-cluster` — **[GAP]** (#5642) the runner passes Slurm-in-Docker in CI (logic), a paid GPU (the work) and a rented Slurm+Apptainer machine (the whole flow) before a real cluster.
- `compute.hpc.site-profiles` — **[GAP]** (#5642) a cluster profile holds the site's scheduler, container runtime, unattended-access mode, transfer, allocation, GPU types, walltime and compute-node internet; nothing is ACENET-only.
- `compute.hpc.iiif-at-scale` — **[GAP]** (#5642) a million-page IIIF run fetches politely at reader size off the login nodes, keeps references, and starts with a measured pilot.
- `compute.hpc.vllm-offline-reader` — **[PARTIAL]** (#5566; A2) a vision-model read step with `engine: vllm` loads the model once per task and answers every line of a page in ONE batched call (vLLM offline inference inside the task's own process, no server), tensor-parallel across the job's GPUs when the step names it; a line with no writing is dropped as in the Transformers reader. Built: `runner.py` `vllm_reader`, `ReadStep.engine`; tested with a fake `vllm` module in `fichero-server/tests/unit/remote_read/test_vllm_reader.py`. The GPU variant is `fichero-server/docker/worker-gpu.Dockerfile` (the slim worker plus a pinned vLLM, no MLX), built by `worker-image.yml` only on `workflow_dispatch`; guard-tested in `test_worker_image.py`. Not yet: CI has built it, a run on a real GPU.
- `compute.job.one-runner-line-cut` — **[PARTIAL]** (#5240, review debt) the line cut and the answer parser are ONE implementation (`llm/line_cut.py`): the line reader imports it, the package ships it beside the runner as `_fichero/line_cut.py`, and the runner uses it (it had drifted: the text "null" landed as a line's text on a cluster). Test: `fichero-server/tests/unit/remote_read/test_one_line_cut.py`. Not yet: the sbatch default `runner/run_task.py` of `build_remote_run_spec` is a second, workflow runner path that nothing runs.
- `compute.hpc.slurm-target-behind-read-at-scale` — **[PARTIAL]** (#5457, #5238) the loop runs unchanged against `SlurmReadTarget` over a fake login shell (`test_the_same_loop_reads_on_a_cluster`); not yet against a real cluster or Slurm-in-Docker. A `SlurmTarget` implements the read-at-scale target interface; the loop's package, shard, submit, poll, fetch, land and resend steps run unchanged against it. *Test:* the read-at-scale loop against Slurm-in-Docker lands its pages as a pass.
- `compute.hpc.cluster-target-is-built-for-a-run` — **[GAP]** (#5642, #5238) a read or a training whose target is a cluster's id gets a real target: the stored cluster, the engine's key for it, and the connection the sign-in opened. With no key, or no open connection, it is refused before anything is queued, in words that name the cluster and say "sign in first". Today `cluster_target` (`remote_read/job.py:147`) refuses every cluster, and training uses the same function (`training/job.py:161`), so every piece below it is reached by tests only. *Test to add:* `test_cluster_target_is_built_5642.py` in fichero-server/tests/unit/remote_read/ (a stored cluster with a key gives a `SlurmReadTarget` for a read and a `SlurmTrainTarget` for a training, both over the one shell; no key, and no open connection, are each refused by name with nothing queued).
- `compute.hpc.run-state-is-on-the-row` — **[BROKEN]** (#5642) what a target must remember about a run is on the job's row: the Slurm ids it sent and the package's shards. So a run goes on after the engine restarts, and a re-send of failed shards works. Today `SlurmReadTarget` keeps both in memory (`remote_read/slurm_target.py:233`). After a restart `statuses` answers nothing and the run fails; a re-send fails on the missing package (run 2027-01-02: `AttributeError` in `submit_all`). *Test to add:* `test_cluster_read_survives_a_restart_5642.py` in fichero-server/tests/unit/remote_read/ (a run with shards out is taken up by a NEW target and lands; failed shards are re-sent by a new target as one array of only those).
- `compute.hpc.unlisted-task-is-still-waiting` — **[BROKEN]** (#5642) a task `sacct` does not list yet is waiting, not an error. Today the loop asks `status` for every sent shard missing from the first answer (`remote_read/job.py:386`); `status` (`remote_read/slurm_target.py:110`) calls the read target's own `statuses` with an array id where that expects the run's key, gets nothing, and raises "Slurm does not know"; the run fails while its tasks are queued (run 2027-01-02). *Test to add:* in `test_cluster_read_survives_a_restart_5642.py` (an empty `sacct` answer right after the submit leaves every shard submitted and the run running).
- `compute.hpc.task-log-is-read-where-it-is-written` — **[BROKEN]** (#5642) a failed task's last lines are read from the file Slurm wrote, and a log that is not there is an empty answer. Today the read's script names no `--output` (`remote_read/slurm.py:56`), so Slurm writes the log in the folder `sbatch` was called from, the login home; `last_lines` reads the run's folder (`remote_read/slurm_target.py:123`), `tail` fails, and that error ends the whole run from the branch that records one failed shard (`remote_read/job.py:397`). The training target already names its log and answers nothing when it is missing (`remote_read/slurm_target.py:353`). *Test to add:* in `test_cluster_read_survives_a_restart_5642.py` (the read's script names its log inside the run's folder; a failed shard with no log is recorded failed, the other shards land).
- `compute.hpc.training-script-has-its-folder` — **[BROKEN]** (#5769) a training's script and its sbatch file are written into a folder that exists. Today the send makes `data/` only (`remote_read/slurm_target.py:331`, `remote_read/slurm_target.py:92`), and the submit writes into `_fichero/` (`remote_read/slurm_target.py:340`), which nothing makes; the real shell writes with `cat > file` (`remote_read/slurm_target.py:203`) and fails. The cluster training test passes because its fake login makes the parent folder on every write. *Test to add:* `test_cluster_training_makes_its_folders_5769.py` in fichero-server/tests/unit/training/ (a fake login that refuses a write into a missing folder, as `cat` does; the training still submits).
- `compute.hpc.image-is-there-before-a-job` — **[GAP]** (#5642, #5241) the image a job runs in is on the cluster, under one name, before anything is submitted, and the job loads Apptainer the site's way. Today there are three names and no staging: the code runs `<base>/fichero/images/fichero-server.sif` (`remote_read/slurm.py:26`), CI publishes `fichero-worker`, and `compute/targets-and-connection.md` says `<version>.sif`. Nothing pulls or uploads the file and the check does not look for it. The job's script calls `apptainer` with no `module load` (`workflows/remote_jobs.py:98`); TO CONFIRM with ACENET, whose own check here asks `module avail apptainer`. *Test to add:* `test_cluster_image_is_staged_5642.py` in fichero-server/tests/unit/remote_read/ (the check fails by name when the image file is missing; the image's name comes from one place; the script loads Apptainer from the cluster's setting before it calls it).
- `compute.hpc.one-check-one-submit-path` — **[BROKEN]** (#5642, #5240) there is one way to check a cluster and one way to submit to it. Today there are two of each. `POST .../test` answers `ok` with a command and never connects (`api/routes/ai/hpc.py:281`), beside the live `.../check` (`api/routes/ai/hpc.py:611`). `SshCliSubmitter` and `DryRunSubmitter` (`workflows/remote_jobs.py:523`, `workflows/remote_jobs.py:476`) stand beside `SlurmTarget`; `dry-run-submit` (`api/routes/ai/hpc.py:320`) describes a runner script, run_task in a runner folder (`workflows/remote_jobs.py:455`), that is not in the repository. The training offer's first-run steps name the dry pair (`recipes/train_offers.py:79`), and the places list still says the key and sign-in are not built (`recipes/where_it_runs.py:15`). *Test to add:* `test_one_cluster_path_5642.py` in fichero-server/tests/unit/remote_read/ (the dry Test route is gone or is the live check; "show me what will run" shows the script `SlurmReadTarget` would submit; the offer's steps name sign-in and the live check; a cluster is listed as blocked only when it has no key or no open connection).
- `compute.hpc.fine-tune-a-line-reader` — **[GAP]** (#9668, #5769) a line reader is fine-tuned on the cluster from the app, end to end: Train with the cluster chosen, the set sent, one GPU job, the model home, its held-out score on its card. First a Kraken reader, PP-OCRv6 included (the trainer is the one Hugging Face Jobs runs, `training/hf_kraken_train.py`). Then PyLaia and its language model (`source/readers.md`, Stage 4). Never on this Mac for PyLaia. Acceptance (a fake login that behaves as `ssh` and Slurm do, then one attended run on ACENET recorded in the review): the five lines above pass; a PP-OCRv6 base trains at a batch that fits the GPU the site gave; the reader lands in the project with the cluster's name and the Slurm id on its card. *Test to add:* `test_cluster_fine_tune_end_to_end_9668.py` in fichero-server/tests/unit/training/.


## Build order (written 2026-11-07 for milestone 6, ACENet: step 4 of `compute/recipe-steps-at-scale.md`'s Order of work; after milestone 5, HF)

The slice: `SlurmReadTarget` submits one array per recipe stage, nothing heavy touches a login node, the whole flow is rehearsed on a local Slurm container before a real cluster, and Activity shows the far side as one row. Real cluster runs (one 500-page batch on ACENet) come only after Step 1.2's rehearsal passes; nothing here is for the Monday build.

### Stage 0 — a Kraken read and a Kraken fine-tune run on the cluster, end to end (owner 2027-01-02: before every other stage, and before the PyLaia steps of `source/readers.md`)

The pieces exist and are tested against a fake login shell. No run reaches them, and four lines break on a real
login. These steps are small and in order. Each writes its test first. None needs a cluster until Step 0.5.

#### Step 0.1 — a run whose target is a cluster gets a real target (#5642, #5238)
- Behaviours: `compute.hpc.cluster-target-is-built-for-a-run`
- Tests: test_cluster_target_is_built_5642.py (not yet written)
- Size: S
- Done when: a read and a training whose target is a stored cluster's id get a Slurm target over the signed-in connection, and a cluster with no key or no open connection is refused by name with nothing queued.

Files: `remote_read/job.py` (`cluster_target`), `api/routes/ai/hpc.py` (the stored cluster and `_shell_for`, moved where
both can import them), `training/job.py` (`_target_for`).

#### Step 0.2 — the run's state on its row; a task not listed waits; the log is found (#5642)
- Behaviours: `compute.hpc.run-state-is-on-the-row`, `compute.hpc.unlisted-task-is-still-waiting`, `compute.hpc.task-log-is-read-where-it-is-written`
- Tests: fichero-server/tests/unit/remote_read/test_slurm_target.py, test_cluster_read_survives_a_restart_5642.py (not yet written)
- Depends on: 0.1
- Size: M
- Done when: a cluster read with shards out is taken up by a new target after a restart and lands; an empty `sacct` answer leaves the shards waiting; a failed shard with no log is recorded failed while the others land.

Files: `remote_read/slurm_target.py` (`SlurmReadTarget`), `remote_read/slurm.py` (the log's name), `remote_read/job.py`
(the row hands the target its ids and its package; the row's words name the cluster).

#### Step 0.3 — a training's folders are made; the image is staged under one name and loaded the site's way (#5769, #5642, #5241)
- Behaviours: `compute.hpc.training-script-has-its-folder`, `compute.hpc.image-is-there-before-a-job`
- Tests: fichero-server/tests/unit/training/test_train_on_a_cluster_5769.py, test_cluster_training_makes_its_folders_5769.py (not yet written), test_cluster_image_is_staged_5642.py (not yet written)
- Depends on: 0.1
- Size: M
- Done when: a training submits through a login that refuses a write into a missing folder; the check fails by name when the image is missing; the image has one name; the script loads Apptainer from the cluster's setting.

Files: `remote_read/slurm_target.py` (`SlurmTrainTarget.submit`), `remote_read/slurm.py` (`IMAGE`, `image_path`),
`remote_read/cluster_check.py` (a step for the image), `workflows/remote_jobs.py` (`build_slurm_script`, the cluster's
own lines before the command).

#### Step 0.4 — one check and one submit path; the offer starts a cluster training (#5642, #5240)
- Behaviours: `compute.hpc.one-check-one-submit-path`
- Tests: fichero-server/tests/unit/api/test_routes_hpc.py, fichero-server/tests/unit/workflows/test_remote_jobs_hpc.py, test_one_cluster_path_5642.py (not yet written)
- Depends on: 0.2
- Size: M
- Done when: one route checks a cluster and it connects; "show me what will run" shows the script the Slurm target would submit; the training offer for a cluster has a start action and names sign-in and the live check.

Files: `api/routes/ai/hpc.py` (the dry Test route, `dry-run-submit`), `workflows/remote_jobs.py` (`SshCliSubmitter`,
`DryRunSubmitter`, the default command), `recipes/train_offers.py` (`CLUSTER_FIRST_RUN`, the start action),
`recipes/where_it_runs.py` (`CLUSTER_BLOCKED`). A test that pins the removed path is changed by the owner's or the
manager's ruling, never deleted to make the step pass.

#### Step 0.5 — the rehearsal and the first attended run: a Kraken read, then a PP-OCRv6 fine-tune (#9668, #5769)
- Behaviours: `compute.hpc.fine-tune-a-line-reader`, `compute.hpc.training-is-a-place`
- Tests: test_cluster_fine_tune_end_to_end_9668.py (not yet written), fichero-server/tests/unit/training/test_train_on_a_cluster_5769.py
- Depends on: 0.3, 0.4
- Size: M
- Done when: against the strict fake login a Kraken read lands and a PP-OCRv6 fine-tune lands with its held-out score; then the same two on ACENET, attended, by the owner's go, recorded in the review.

Files: a fake login for tests that behaves as `ssh`, `cat` and Slurm do (no folder made for a write, `sacct` late,
the log where Slurm puts it), shared by the cluster tests; `training/job.py` (a batch that fits the GPU the site
gave, today `training/hf_jobs.py:40` knows Hugging Face hardware only). Then one attended run on ACENET, by the owner's
go: 20 public test pages read, one PP-OCRv6 fine-tune, both landed, recorded in the review.

### Stage 1 — the array per stage, the rehearsal, the far side shown

#### Step 1.1 — one Slurm array per recipe stage: the stage of the scale spec on `SlurmReadTarget`, sized to the walltime, shards not files (#5642, #5457, #5566)
- Behaviours: `compute.hpc.submit-array`, `compute.hpc.slurm-target-behind-read-at-scale`, `compute.hpc.batches-fit-the-walltime`, `compute.hpc.stage-as-shards`, `compute.hpc.shards-not-files`
- Tests: fichero-server/tests/unit/remote_read/test_read_at_scale_job.py, fichero-server/tests/unit/remote_read/test_read_on_slurm.py, fichero-server/tests/unit/remote_read/test_read_package.py, fichero-server/tests/unit/remote_read/test_sizing.py, test_slurm_array_per_stage.py (not yet written)
- Size: M

Built: a read on a cluster is ONE array for every shard still to send (`SlurmReadTarget.submit_all`, `--array=0-K%N`), a re-send of failed shards an array of only those, Stop one `scancel`; the loop runs unchanged over a fake login shell; `size_run` sizes a batch to the shorter walltime class with a 20 % margin; pages travel downscaled as one tar per shard; `describe_slurm_read` names the allocation, a typed GPU, the warning signal and `--requeue` (`compute.hpc.sbatch-fits-the-site`, OK). Left: the array submitted PER STAGE of the scale spec (a batch's same-place steps as one stage, `compute.recipe.fuse-same-place-steps`; the sbatch default run-task script path retired for the one runner, `compute.job.one-runner-line-cut`); the allocation and walltime signal per step from the site profile; the login-node prefetch gone (the IIIF pages fetched on this Mac before the send, as today, and the upload by Globus or SFTP, Step 1.2); per-batch result tars coming back instead of one PAGE XML per page; the cluster's own queue limit (`%M`) when lower than two batches in flight (ruling 2 of the scale spec). Acceptance (fake login shell, no cluster): a recipe of two stages over 1,000 pages placed on the cluster submits two arrays, one per stage, the second's tasks depending on the first's landing; the array's `%N` is the site profile's limit when it is under two; a failed task's re-send is an array of that task alone; each task's results come back as one tar and land through the PAGE import once; the sbatch of each stage names the step's allocation and signal from the profile.

- test (to write): `test_slurm_array_per_stage.py` in fichero-server/tests/unit/remote_read/ (two arrays for two stages with the dependency; `%M` from the profile; the per-task tar landing once; the per-step allocation and signal)

#### Step 1.2 — the rehearsal: Slurm in Docker in CI, the worker image on a paid GPU, a rented Slurm and Apptainer machine; nothing heavy on a login node; a site profile (#5642, #5241)
- Behaviours: `compute.hpc.rehearsed-before-a-cluster`, `compute.hpc.slim-worker-image`, `compute.hpc.nothing-heavy-on-a-login-node`, `compute.hpc.site-profiles`
- Tests: fichero-server/tests/unit/remote_read/test_slurm_target.py, test_slurm_in_docker_rehearsal.py (not yet written)
- Depends on: 1.1
- Size: M

Built: the worker image (`fichero-server/docker/worker.Dockerfile`, amd64, the runner's PEP 723 dependencies, no MLX, built and published by CI); a package's IIIF pages fetched on this Mac and travelling in it; `SshShell` over the system `ssh` with one ControlMaster connection. Left, the three layers cheapest first: (1) a Slurm-in-Docker rehearsal in CI (`fichero-server/tests/integration/slurm/`, a `docker compose` of one controller and two compute containers with Apptainer, outbound internet blocked on the compute side) running the runner's whole array flow: submit, `sacct` states, a timeout, a requeue, a failed task re-sent alone; free, never on the M4; (2) the worker image on a paid GPU (Hugging Face Jobs, already used for the LoRA) proving the image, vLLM offline inference and pages per second; (3) a rented Slurm and Apptainer machine for the whole flow before any real cluster; the image pulled once onto `/project` from a data-transfer node or uploaded from the Mac, the weights by Globus, never through a login node and never inside a job; a site profile (scheduler, container runtime, unattended-access mode, transfer, allocation, GPU types, walltime classes, compute-node internet) read by every step above, nothing ACENet-only. Acceptance: the CI rehearsal passes the seven flows named above against the containers; the profile for the rehearsal machine and the one for ACENet differ only in their fields, the code reading both; the run's description names no login-node step and the upload goes by the profile's transfer; the paid-GPU run reports pages per second into `size_run`'s measured rate.

- test (to write): `test_slurm_in_docker_rehearsal.py` in fichero-server/tests/integration/slurm/ (the seven flows against the containers; skipped where Docker is absent, never silently green)

#### Step 1.3 — Activity shows the far side: one row from one `sacct` call, failures in words per task, results exactly once, a long job resumes (#5642, #5457, #5240)
- Behaviours: `compute.hpc.status-from-sacct`, `compute.hpc.failure-states-in-words`, `compute.hpc.results-exactly-once`, `compute.hpc.resume-long-training`
- Tests: fichero-server/tests/unit/remote_read/test_slurm_target.py, fichero-server/tests/unit/training/test_resumable_training.py, test_far_side_in_activity.py (not yet written)
- Depends on: 1.1
- Size: M

Built: one `sacct` call for the whole array read into the row's words; TIMEOUT, OUT_OF_MEMORY, NODE_FAIL, PREEMPTED, FAILED and CANCELLED said in words; the resumable wrapper with a stub trainer. Left: the poll every few minutes at `compute.job.poll-is-gentle`'s interval while the app is open, picked up on reopen; ONE Activity row for the run ("Reading on <cluster>: 7 of 12 tasks done, 2 running, 1 waiting in the queue, 2 failed · 3,400 of 6,000 pages", the Activity spec's `activity.lane.scale-out-batches-and-result-files` names the same row), a failed task failing only ITS pages with the reason in words and retried once by itself (NODE_FAIL and PREEMPTED requeued, OUT_OF_MEMORY with a half-size slice, TIMEOUT resumed, a task failing twice set aside); results folding in exactly once with job, node, model and image digest even when downloaded twice or resubmitted; the resumable wrapper wired to the real trainers so a long job re-queues under the same id. Acceptance (fake shell): an array of 12 tasks with the states above gives exactly the row sentence quoted; a task that fails OUT_OF_MEMORY is resubmitted alone at half size and its pages alone are marked; downloading one task's tar twice lands its pages once; a job killed at the warning signal continues as the same id with "running (part 2)"; closing and reopening the app resumes the poll and the row.

- test (to write): `test_far_side_in_activity.py` in fichero-server/tests/unit/remote_read/ (the row sentence; per-task failure and retry; exactly-once landing; resume on reopen)

#### Step 1.4 — set up once and plan before send: the key, Test Connection, the plan in words, the MFA modes (#5642)
- Behaviours: `compute.hpc.key-once`, `compute.hpc.test-connection`, `compute.hpc.plan-before-send`, `compute.hpc.mfa-modes`
- Tests: fichero-server/tests/unit/remote_read/test_cluster_check.py, test_cluster_setup_and_plan.py (not yet written)
- Depends on: 1.2
- Size: M

Built: the live cluster check with each step passed, failed with its reason, or not tried (`remote_read/cluster_check.py`); `dry-run-submit` (`api/routes/ai/hpc.py`), one array index per input FILE (right for a workflow run, wrong for a page read). Left: Fichero makes the key (the public half pasted into CCDB once, the private half in the engine's own key folder, mode 0700, never the Keychain or `~/.ssh`); Test Connection checks the folder, Apptainer, the allocation and the GPU driver against the image's CUDA and stages the image; the plan before send in words (pages, model, GPUs, GPU hours, time, that pages leave the Mac, asked once per project as egress is), the dry run building one index per BATCH for a page read; one MFA push per session before automation-node access, the run attended while the session lasts and watching stopping in words when it lapses. Acceptance: the key is made and the public half shown once, no `~/.ssh` read; the check names each failed step; the plan for 6,000 pages names its six figures and refuses until agreed; a lapsed session marks the run "watching stopped: sign in again" and nothing is sent.

- test (to write): `test_cluster_setup_and_plan.py` in fichero-server/tests/unit/remote_read/ (the key's folder and mode; the check's steps; the plan's six figures and the gate; the MFA lapse)

#### Step 1.5 — IIIF at a million pages, the vLLM offline reader inside the task, the target's second factor (#5642, #5566, #5457)
- Behaviours: `compute.hpc.iiif-at-scale`, `compute.hpc.vllm-offline-reader`, `compute.hpc.slurm-target`
- Tests: fichero-server/tests/unit/remote_read/test_reading_at_scale.py, fichero-server/tests/unit/remote_read/test_vllm_reader.py, fichero-server/tests/unit/remote_read/test_slurm_target.py
- Depends on: 1.3
- Size: M

Built: `vllm_reader` with `ReadStep.engine` against a fake `vllm`; reading at scale with fakes at 10,000 pages and 1,000 IIIF canvases; `SlurmTarget` over the `Shell` seam. Left: a million-page IIIF run fetching politely at reader size off the login nodes, keeping references, starting with a measured pilot of about 20 pages; tensor-parallel across the job's GPUs when the step names it; the second factor passed through the app where ssh asks, and the engine-held key. Acceptance (fakes): a 1,000,000-canvas plan starts with the pilot and sizes the rest from its rate; the fetcher never exceeds the manifest's polite rate; a step naming two GPUs runs vLLM tensor-parallel in one task; a second-factor prompt from ssh reaches the app and the answer reaches ssh.

## Test matrix

| Leg | This surface? | Pins | File |
|---|---|---|---|
| Backend (pytest) | y | plan, sbatch script, sacct parsing, failure states, exactly-once folding | `fichero-server/tests/unit/remote_read/` |
| Integration (Slurm in Docker, in CI) | y | submit, array, sacct, timeout and requeue against a real Slurm | TBD |
| Image | y | worker image builds for amd64 in CI, passes the import check, published for `apptainer pull` | `fichero-server/tests/unit/remote_read/test_worker_image.py` |
| MCP / CLI | y | plan and submit through the generated tools | `fichero-mcp/tests/` |

## Decisions

- 2026-11-02 manager: ACENet is parked: not worked now (lead ruling 2026-11-02). (moved from the old build order, §Parked, #8514)

## Open questions (for the critique and for ACENET)

The questions sent to ACENET are on the shared page (automation nodes, Globus Compute, large-model GPU
jobs and walltimes, MIG, shared weights, image pulls, array limits, a cloud coordinator, checkpointing,
the CUDA driver, rights-restricted images, where a million downloads should happen). For the critique:
whether A, B or C comes first; whether Globus Compute replaces our SSH entirely; the exact contents of
the worker image; how results shards map onto the project's archive model.

## Sources

- [S1] https://docs.alliancecan.ca/wiki/Translations:Running_jobs/112/en — login-node exceptions.
- [S2] https://docs.alliancecan.ca/wiki/Special:MobileDiff/137397 — login-node per-user limits.
- [S3] https://alliancecan.ca/en/services/compute/rorqual — Rorqual overview.
- [S4] https://docs.alliancecan.ca/wiki/Automation_in_the_context_of_multifactor_authentication — automation nodes.
