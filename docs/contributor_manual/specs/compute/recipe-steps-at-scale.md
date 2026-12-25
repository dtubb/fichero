# A recipe's steps at scale: cloud batch, Hugging Face, ACEnet — batched, resumable — APPROVED (#5642, #5940, #6233)

> **Choosing and running models (#8278):** `ai/choosing-and-running-models.md` owns the ranked choice of a model and its place for each step, comparing two of them, the router, and what a model call does under failure, load and a budget; this spec keeps a recipe's steps on a provider's batch API, Hugging Face Jobs and a cluster.

> Milestone: remote-compute
> Manual: docs/contributor_manual/guide/08-workflows-activity-and-curation.md (the user manual's "Running on a
> university cluster" page grows a "Sending a big run to a cloud provider's batch" section as this is built)
>
> **Status: APPROVED 2026-10-28** (proposed 2026-10-27, revised 2026-10-28 on the owner's direction; the owner took
> the recommended answer to each open question, written in below as rulings). It extends `compute/hpc-runner-acenet.md` (the cluster, its rules, `SlurmTarget`),
> `ui/activity-pane.md` `activity.lane.scale-out-batches-and-result-files` (K tasks of S pages, the
> retry ladder, result files, the one sheet) and `activity.run.cloud-batch` (a place per step; a step nobody is
> waiting for goes to the provider's Batch API), and `ai/where-models-run.md` `ai.where.provider-batch-is-an-offer`
> (#5940), `ai.where.batch-results-land-once` (#5945), `ai.where.batch-stop-reaches-the-provider` (#5946). Those
> lines keep their ids and their rules; this doc adds what they leave open: a RECIPE of several steps, run at a
> remote place in a logical order, in batches, stopped and started without redoing anything, toward 100,000 pages.

## Intent

The owner's north star (2026-10-27, ordered 2026-10-28): the engine grinds through 100,000 images over time, alone
or with cloud models and HPC; batches; stop and start cleanly (resume, nothing redone); a logical order; and the app
shows which steps are done on each folder, kept current while it runs. Each step solid before the next, with real
runs and slow-path logs. The order is: **cloud batch first** (the providers' own batch APIs: cheaper, made for big
jobs, and no machine of ours to keep up), **Hugging Face Jobs second** (it exists for one step today), **ACEnet
third** (a rehearsal on a local Slurm container first).

Today `remote_read/job.py` ships ONE step (read at scale) to Hugging Face Jobs or a Slurm cluster, shard by shard. A
cloud model is called one page at a time (`llm/__init__.py:1636-1646`, the network lane). A recipe is several steps
(find the lines, read them, find the names, embed), and the steps that are not reading still run on this Mac.

## What exists (read 2026-10-28)

- `remote_read/job.py`: `start` (the consent gate `pages_may_leave`, `job.py:162`), `run` (package once; submit up
  to `max_in_flight`; one `statuses` a round; `land_shard`), `resend_failed`, `request_cancel`, `catch_up` (after a
  restart), shard states in the job's detail (`pending`, `submitted`, `landed`, `failed`).
- `remote_read/package.py` (`pack_shards`, `build_read_package`), `remote_read/runner.py` (`run_shard` on the remote
  side, PAGE XML + `_outcome.json`; a rerun skips sources already written), `land_shard` skips pages already imported
  by checksum.
- `remote_read/slurm_target.py` `SlurmReadTarget` (one single-task `sbatch --array=<n>` per shard; tested on a fake
  shell only) and `remote_read/slurm.py` `describe_slurm_read` (a true array, not yet used);
  `training/hf_jobs.py` `HfJobsTarget` (send, submit, statuses, fetch_part, cancel).
- `remote_read/sizing.size_run`; `api/routes/ai/hpc.py` (clusters, keys, second factor, dry run).
- A recipe run's checkpoint: `recipes/runner.py` `detail["batches_done"]`, `detail["batch_states"]` (a step ended on
  a batch is not run again; `BATCH_PAGE_LIMIT = 50`, `runner.py:1137`); per-page step state in `recipes/done.py`
  (`pages_with_readings`, `lines_states`).
- Cloud calls today: one request per page through `llm/__init__.py` (the OpenAI SDK imported lazily, `:1527`;
  `aiohttp` for the rest, `:2130`; one shared `httpx.AsyncClient`, `:4641`), held in `model_call_slot` (`:1461`) under
  the spend cap (`llm/spend.py`, `holding`) and the egress gate (`llm/egress.py` `require_project_yes`,
  `ai.where.batch-sends-ask-the-project` #5368). The result cache `_LLM_RESULT_CACHE` (`:200-230`) is keyed by
  provider, model, prompt and image hashes.
- **No batch client.** `workflows/validation.py:337` refuses a batch-only model before a run because "Fichero has no
  batch client"; `llm/model_types.py:431` `is_batch_only_model`; `resources/model_prices.json` already lists
  `/v1/batch` among a model's `supported_endpoints`. Hugging Face Inference Endpoints: no code.

## The design

### Units: a batch × a run of steps at one place

A recipe run is already cut into batches (a folder, or up to about 50 pages; `source.recipe.batch-checkpoint`).
Each step has a place (`activity.run.cloud-batch`: local, a cloud model, Hugging Face Jobs, a cluster). Consecutive
steps of a batch that share a remote place are FUSED into one remote stage: the images go once, the task runs those
steps one after another on each of its pages, and returns every step's result files together. A step whose place is
this Mac runs here as today. So a recipe "lines (Kraken) → read (VLM) → names (spaCy) → embed" with lines and read
on ACEnet and the rest local is, per batch: one remote stage (lines + read), then two local steps on the landed text.
A step on a cloud model is its own kind of remote stage: one provider batch per recipe batch (next section).

### Order: step-major inside a batch, batches pipelined

> Owner, 2026-12-08: inside a batch a page goes on to its next step as soon as the step it needs has finished on that page, not after the step has finished on every page (`recipes-run.speed.pages-flow-between-stages`); the step-major text below is the order until that lands.

Inside a batch the order is the recipe's (a step never starts on a page before the step it needs has landed for that
page), and each model loads once per task (`activity.run.stage-by-stage-no-model-juggling`). Across batches the
stages pipeline: while batch b's remote stage is queued or running, batch b-1's local steps run here, so neither the
cluster nor the Mac waits on the other. At most two batches are in flight per cluster or Hugging Face place (one
running, one queued), so a stop leaves little half-done; a cloud batch place is wider (open question 2).

### State: what is done is what has landed

The plan (batches, stages, places, K and S per stage) is stored on the run's row when it starts. A page's step is done
when its result has LANDED in the library (`recipes/done.py`'s state, the same rule the local steps use), never when a
task said so. A task's result is landed in one batched pass per task, as it returns (`compute.land.idempotent`), so a
partial return counts. On Start again, Resume, an engine restart (`catch_up`), or a new run over the same folder, the
plan is made again from the done state: a page whose step has landed is not sent, and a task still running remotely
is adopted by its id, not submitted twice. Same input and same model reuse the result (`never rerun a model pass`, #6127).

### Stop and start

Stop cancels the queued and running tasks (`scancel` on the array, HF's cancel, the provider's cancel) and keeps
everything landed; a task's files that arrive after a Stop are still landed (they are paid for). Pause leaves running
tasks to finish and submits nothing new. Both say so on the run's row in words ("Stopped: 3,400 of 6,000 pages read
on ACEnet; nothing read is lost").

### Cloud batch: a recipe step on a provider's batch API

This is the first place to build. The three providers Fichero already calls page by page each have a batch API with
the same shape: send many requests at once, get them answered within a day at half the price, fetch the answers by a
key you chose. Facts checked on the providers' own pages, 2026-10-28:

- **Anthropic Message Batches** (`platform.claude.com/docs/en/build-with-claude/batch-processing`): submitted INLINE,
  one `POST /v1/messages/batches` whose body is a list of requests, each a `custom_id` plus the usual Messages
  params (images allowed). Up to 100,000 requests or 256 MB per batch. Polled by id (`processing_status`:
  `in_progress` → `ended`); fetched as one `.jsonl` from `results_url`, one line per request typed `succeeded`,
  `errored`, `canceled` or `expired` (only `succeeded` is billed). Answered within 24 hours, most within an hour;
  results kept 29 days; `POST .../cancel`. Half the standard price.
- **OpenAI Batch** (`developers.openai.com/api/docs/guides/batch`): submitted as a FILE: upload a `.jsonl`
  (`purpose=batch`; one line per request with `custom_id`, `method`, `url`, `body`; one model per file), then
  `POST /v1/batches` with the file id, the endpoint (`/v1/chat/completions`, `/v1/responses`, `/v1/embeddings`, and
  more) and `completion_window=24h` (the only window). Up to 50,000 requests or 200 MB per file; image inputs as
  `image_url` in a chat body. Statuses `validating`, `in_progress`, `finalizing`, `completed`, `expired`,
  `cancelling`, `cancelled`, `failed`; answers in `output_file_id`, failures in `error_file_id`, matched by
  `custom_id` (order differs). Cancel takes up to ten minutes to settle. Half the standard price.
- **Gemini Batch Mode** (`ai.google.dev/gemini-api/docs/batch-mode`): INLINE (a list of `GenerateContentRequest`,
  suited under about 20 MB) or a FILE (a `.jsonl` through the Files API, up to 2 GB, one key per line). States
  `JOB_STATE_PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, `CANCELLED`, `EXPIRED` (48 hours waiting or running).
  Inline batches answer inline; file batches answer as a result file; results kept six weeks. Target 24 hours. Cancel
  and delete. Half the standard price. Its per-account open-job and enqueued-token limits are on the rate-limits
  page, not the batch page: read them before fixing the width (open question 2).

How a recipe step uses it:

- **Above a threshold, a batch; below it, plain calls.** A step on a cloud model whose pages in this run number at
  least the threshold (open question 4; proposed 100) goes as ONE provider batch per recipe batch; below it, or when
  a person is waiting (a Read Now press, a bake-off sample), the pages are called one by one as today. Images are
  sized for the place first (`ai.where.image-sized-for-the-place`), and a recipe batch whose bytes would pass the
  provider's cap (256 MB, 200 MB, 20 MB inline) is cut into as many provider batches as fit; Gemini goes by file for
  any batch with images. A text step (names, embed) on a cloud model batches the same way where the provider's batch
  endpoint takes it (OpenAI `/v1/embeddings` does).
- **One request per page per step, keyed to land once.** The `custom_id` is the result-cache key (provider, model,
  prompt, image hashes; `_vision_cache_key`), so a returned line lands as the same pass a plain call would have
  (`ai.where.batch-results-land-once`), and the same input and model are never sent twice (#6127): a page whose
  cache key already has an answer is left out of the batch.
- **Done is landed; resume adopts by id.** The provider's batch id (and OpenAI's file ids) are written on the run's
  row beside the recipe batch's state the moment the provider acknowledges them. A Resume, restart or new run over
  the same folder finds an open provider batch, adopts it by its id, polls and lands it; it never resubmits those
  pages. A batch id the provider no longer knows (past retention) is dropped and its unlanded pages replanned.
- **Polling, not waiting.** The run polls each open batch on the network lane at a slow cadence (a minute, then
  backing off to five), lands what has arrived, and shows the row in words ("Sent as a batch to Anthropic: 480 pages,
  answered within a day; 0 back so far"). The run's other batches and local steps carry on meanwhile.
- **Errors per request: retry only those.** A line typed `errored`/`expired` (Anthropic), a line in `error_file_id`
  or an `expired` batch (OpenAI), a failed response or `JOB_STATE_EXPIRED` (Gemini) marks that page's step failed
  with the provider's words; the pages that succeeded land regardless. Failed pages are re-sent on the retry ladder
  (`activity.lane.scale-out-batches-and-result-files`): as one smaller provider batch when there are enough of them,
  else as plain calls; a page that fails twice waits for a person's press (`ai.where.batch-results-land-once`).
- **Stop cancels the provider batch and lands what is back.** Stop calls the provider's cancel, keeps polling until
  the batch's state is terminal, lands every succeeded line (they were billed), books what was billed, and only then
  reads "Stopped" (`ai.where.batch-stop-reaches-the-provider`). Pause submits no new batch and leaves open ones to
  finish.
- **Costs on the one sheet.** The sheet before the run shows the batch price (half the listed price per token) per
  step beside the plain-call price and the local estimate; the spend cap reserves the batch's worst case at
  submission and books each line's real usage as it lands (`ai.where.cloud-spend-cap`); a provider's batch price is
  read from `model_prices.json`, and a model with no listed batch price falls back to half the listed price, said on
  the sheet.
- **Consent.** A provider batch is a package that is SENT: it needs the person's `pages_may_leave` for this request
  AND the project's own yes (`egress.require_project_yes`), the same two gates as a read at scale and a training job,
  through the one egress gate (`ai.where.one-egress-gate`). A project that keeps its pages on this Mac never sees a
  batch offered.
- **Batch-only models.** With a batch client, `validation.py:337`'s refusal relaxes for a step whose place is a
  cloud batch; a batch-only model stays refused for a plain call.

### Shown

Activity's run row draws one strip per remote stage (`activity.lane.scale-out-batches-and-result-files`), and each
folder shows which steps are done on it (the counts from the done state, kept current as tasks land). The one sheet
before anything is sent covers the whole recipe: per stage its place, pages, tasks, time and cost, and the local
estimate beside it.

### Slow-path logs at scale

Each task's compute record (per page: time per step, the model load count and time, peak RSS) is landed with its
results; the run logs one line when a stage's per-page time climbs across tasks, or a task loads a model more than
once, the same thresholds as a local run. A provider batch's record is its wait (submitted to answered), its answered
and failed counts, and its billed cost against the sheet's estimate; the run logs one line when a batch waits past
twelve hours or costs more than its estimate.

## Behaviors

- `compute.recipe.fuse-same-place-steps` — **[OK]** (#5642) consecutive steps of a batch at the same
  remote place run as one remote stage: the images are sent once and each step's result files return together.
  Built for the one pair that runs remotely today, Kraken's lines then the read: the plan's read card that carries
  its lines step says `stage: [lines, read]`, `_run_at_scale` sends that stage, `run_shard` finds each page's lines
  once (`<id>.lines.xml`) and the read reads THOSE lines, each step's end and seconds in `_outcome.json`, a rerun
  reading back the lines it found; landing lands the read, or a page's lines alone when its read failed
  (`lines_only`). A text step riding along joins this list when one runs remotely (ruling 1).
  *Test:* `fichero-server/tests/unit/remote_read/test_recipe_steps_at_scale.py`.
- `compute.recipe.step-major-batches-pipelined` — **[PARTIAL]** (#5642; built: before each batch the recipe runner
  sends the next batch's first step ahead when it is placed on a cluster or Hugging Face (`remote_read/pipeline.py`
  `send_ahead`, by the step's own send half `runner._send_at_scale`), at most two reads in flight per place; its turn
  adopts it by its pages (even with some landed), before the cap is asked; a Pause or Stop sends nothing ahead, and a
  read whose recipe stopped stops itself, sending nothing if queued and cancelling its Jobs if running; not yet: a
  later step sent ahead once its inputs have landed, the cluster's own queue limit (`%M`) when lower than two, and a
  real run; test: `fichero-server/tests/unit/remote_read/test_batches_pipelined.py`) inside a batch the steps run in the
  recipe's order, a model loading once per task; batch b's remote stage overlaps batch b-1's local steps; at most two
  batches in flight per cluster or Hugging Face place.
- `compute.recipe.failed-or-stopped-cancels-its-sent-read` — **[OK]** (#5540) a read sent ahead for a recipe's next batch is
  cancelled on the far side when its recipe ends failed (the runner's halted path leaves it out) or is Stopped; a
  recipe that is done does not cancel a read still running. A recipe whose far-side child never finishes is bounded
  only by far-side limits: the provider's ~24 h expiry, or the Hugging Face / Slurm time limits; a person's Stop ends it.
  *Test:* `fichero-server/tests/unit/remote_read/test_batches_pipelined.py`
  (`test_a_recipe_that_ends_failed_cancels_the_read_sent_ahead_for_its_next_batch`,
  `test_a_recipe_that_is_done_does_not_cancel_a_read_still_running`).
- `compute.recipe.restart-never-sets-aside-far-side-work` — **[OK]** (#5540) a restart never sets aside a cloud-batch
  row, nor a recipe run with a far-side child still out: they are picked up again, so the shards or batch it pays for
  keep being followed. *Test:* `fichero-server/tests/unit/remote_read/test_cloud_batch_job.py`
  (`test_resume_leaves_a_batch_and_a_recipe_with_one_out_running_after_every_restart`).
- `compute.recipe.failed-batch-row-with-open-batch-is-adopted` — **[OK]** (#5540) a failed batch row with a provider batch
  still open is adopted and put back to waiting, so no second batch is sent; one with nothing open is not adopted.
  *Test:* `fichero-server/tests/unit/remote_read/test_cloud_batch_job.py`
  (`test_a_batch_row_set_aside_as_failed_with_a_batch_still_open_is_followed_never_sent_twice`,
  `test_a_failed_batch_row_with_nothing_open_is_not_adopted`).
- `compute.recipe.done-is-landed` — **[PARTIAL]** (#5642, #6127) a page's step is done when its result has
  landed; a rerun, resume or restart plans from the done state, sends no landed page, and adopts a task still running
  by its id. Built: a step's pages are worked out from the done state as it runs (`split_done`); a page's lines landed
  alone count its lines step done; a resumed recipe adopts the read still out under it (`job.out_under`, a paused one
  brought back first) and never sends it again. Not yet: the plan (batches, stages, places) stored on the row at start.
  *Test:* the same file.
- `compute.recipe.stop-keeps-what-landed` — **[PARTIAL]** (#5642) Stop cancels queued and running tasks and keeps
  everything landed, landing results that arrive after it; Pause submits nothing new. *Test (to write):* the same file. Built: a Stop on a read at scale
  (`remote_read/job.py` `run`) asks the far side once more and lands every shard it had finished before cancelling the
  rest, so none is lost; shards landed earlier stay. Not built: a result that arrives after the cancel was sent is not
  fetched, and the cloud-batch and local steps are not covered. Tests:
  `fichero-server/tests/unit/remote_read/test_read_at_scale_job.py` (#8393: also a landed page's transcription artifact names where it ran)
  (`test_a_stop_lands_the_shards_the_far_side_finished_and_cancels_only_the_rest`). Also (#8391): a read on Hugging Face is refused under a $0 or unset cap, and a failed packaging is kept on the run as `package_error` and shown by status (`test_a_read_on_hugging_face_is_refused_without_a_cap_and_says_how_to_set_it_8391`).
- `compute.recipe.folder-shows-steps-done` — **[PARTIAL]** (#5642, PROPOSED) each folder shows which steps are done on it,
  current while tasks land. Built for local steps as `activity.run.folder-steps-done` (ui/activity-pane.md,
  its own test); owed here: a remote stage's landed tasks counted as they land.
- `compute.recipe.task-compute-record-landed` — **[GAP]** (#5642, PROPOSED) each task's per-page compute record lands with
  its results and feeds the run's slow-path lines. *Test (to write):* the same file. Not built: needs a decision on the record's shape and the slow-path lines it feeds; no per-task record exists in `remote_read/runner.py` beyond each shard's seconds.
- `compute.recipe.cloud-batch-above-threshold` — **[PARTIAL]** (#5940; built: `llm/provider_batch.py` `goes_as_batch`, `chunks` (built one batch at a time, cut by byte cap and request count), the Anthropic batch writes the step's shared instructions first and cache-marked, then the page's text, then its pictures, one client per API shape over the provider's own SDK, each against a fake of that SDK: Anthropic inline, OpenAI by file, Gemini by file (its inline answers come back by position, not key), `tests/unit/llm/test_provider_batches.py`; the plan places a cloud read of 100 pages or more as `batch` (`start.place_runs`), `cloud_batch.run_step` queues one row, waits and replays the step from the answers, the capture runs below the run machinery (`remote_read/capture.py`, `tests/unit/remote_read/test_capture_run.py`), and a batch-only model passes the preflight inside a batch; the recipe runner's `_run_card` sends a `batch` step there, pinned end to end through the scheduler and the replay (`test_capture_run.py`); not yet: a real run on a provider) a step on a cloud model with at least the
  threshold of pages in a run nobody is waiting for goes as one provider batch per recipe batch (cut to the provider's
  byte cap; Gemini by file when images are in it); below the threshold, or for a press a person waits on, plain calls
  as today; a page whose cache key is already answered is left out. *Test (to write):* the same file, with a fake
  provider per API shape (inline, file, inline-or-file); the builder may split the provider fakes into their own file.
- `compute.recipe.cloud-batch-adopted-by-id` — **[PARTIAL]** (built: `remote_read/cloud_batch.run` saves each batch's ids on the row as the provider acknowledges them, adopts them on a resume, drops a forgotten one (`gone`); the answers file leaves answered keys out of a rerun; a resumed step adopts its row (`cloud_batch.run_step`, reached from the recipe runner); not yet: a real run on a provider; test: `fichero-server/tests/unit/remote_read/test_cloud_batch_job.py`; #5940, #6127) the provider's batch id is on the
  run's row the moment it is acknowledged; a resume, restart or new run adopts an open batch by its id and never
  resubmits its pages; an id the provider has forgotten is dropped and its unlanded pages replanned. *Test (to
  write):* the same file.
- `compute.recipe.cloud-batch-retries-failed-requests-only` — **[PARTIAL]** (built: answered lines are kept whatever the others did; a failed line is not kept, so a rerun sends it alone and the replay asks it as a plain call; not yet: wired into the recipe runner; test: `fichero-server/tests/unit/remote_read/test_cloud_batch_job.py`; #5940) a batch's succeeded lines
  land whatever the others did; its errored or expired lines mark those pages failed in the provider's words and are
  re-sent alone, as a smaller batch or plain calls, never the whole batch again. *Test (to write):* the same file.
- `compute.recipe.cloud-batch-stop-cancels` — **[PARTIAL]** (built: `request_cancel` marks the row; the run cancels at the provider, polls each batch to its end, keeps the answered lines, then reads Stopped; not yet: wired into the recipe runner; test: `fichero-server/tests/unit/remote_read/test_cloud_batch_job.py`; #5940, #5946) Stop cancels the provider batch, polls
  it to a terminal state, lands and books every succeeded line, and only then reads Stopped; Pause submits no new
  batch. *Test (to write):* the same file.
- `compute.recipe.cloud-batch-consent-and-cost` — **[PARTIAL]** (built: `cloud_batch.start` refuses without the request's yes, the app's cloud place or the project's own yes, nothing queued; the key comes from the Keychain per send and is never stored; the cap holds each batch's worst case at the batch price from submission (`spend.reserve_batch`, the hold on the row and held again on adoption) and books its lines' cost at the price list's batch rates, else half the listed ones; a batch that would pass the cap is never sent; the sheet prices a step the plan sends as a batch at the batch price, said in words (`start.estimate`); not yet: a real batch billed and checked against the estimate (#6251); test: `fichero-server/tests/unit/remote_read/test_cloud_batch_job.py`; #5940) a provider batch needs `pages_may_leave`
  and the project's yes through the one egress gate; the one sheet shows its half price beside the plain-call and
  local estimates, the cap reserves its worst case at submission and books real usage as lines land. *Test (to
  write):* the same file.
- `compute.recipe.cloud-batch-slow-path-record` — **[OK]** (#5940, #6251; each batch's `sent_at`, `ended_at`,
  `waited_hours`, counts and billed tokens on the row, one log line past twelve hours; the row keeps the sheet's
  estimate (`estimate_usd`, by `start.estimate`'s rule) and the billed total (`cost_usd`), one log line when over; test:
  `fichero-server/tests/unit/remote_read/test_cloud_batch_job.py`) a provider batch's wait, counts and billed cost land
  with its results; a batch past twelve hours or over its estimate logs one line.

## Build order (written 2026-11-07 for milestone 5, HF; the Order of work above is its source)

The slice's acceptance, end to end (the manager for the owner, 2026-11-07): a sample is labelled with a cloud model (Gemini), a small model is distilled on Hugging Face Jobs from those labels (`compute/distillation.md` Stage 1), and the rest of the corpus runs on the distilled model here or on Hugging Face through the steps below; a model pass is never rerun, its results are reused (`activity.read.page-read-once`). Hugging Face does two things and nothing else in this milestone (ruling 3: Jobs only): it runs a whole workflow or any single step remotely, and it fine-tunes (`compute/jobs-and-fine-tuning.md` Stage 1). The first targets are distilling Kraken and training a YOLO detector on EDITED (enhanced) images; then the flow above. Milestone 6 (ACENet, step 4 of the Order of work) is `compute/hpc-runner-acenet.md`'s build order, written as the next batch, and nothing here waits on it. Build note (manager 2026-11-08, on approving the HF slice): what goes to Hugging Face, the sample for a teacher or a distil set as much as a batch of pages, is only what the project's places allow (the app's allowance, `places.may_leave_to`, and the project's own yes), and never anything marked private; a page, a line or a set marked private is left out of every package and the package says how many it left out.

### Stage 1 — the shared multi-step stage, the cloud batch, Hugging Face Jobs

#### Step 1.1 — the shared multi-step stage: a batch's same-place steps as one stage, done is landed, Stop keeps what landed (#5642, #6127)
- Behaviours: `compute.recipe.done-is-landed`, `compute.recipe.stop-keeps-what-landed`, `compute.recipe.folder-shows-steps-done`, `compute.recipe.task-compute-record-landed`
- Tests: fichero-server/tests/unit/remote_read/test_recipe_steps_at_scale.py, fichero-server/tests/unit/remote_read/test_read_at_scale_job.py
- Size: M

Built: `run_shard` runs the stage's steps per page in order with a result file per step (`compute.recipe.fuse-same-place-steps`, OK); the done state is worked out as it runs (`split_done`); a resumed recipe adopts the read still out (`job.out_under`). Left: the plan (batches, stages, places) stored on the row at start; Stop cancelling queued and running tasks while keeping and landing what arrives after it, Pause submitting nothing new; the folder's steps-done counting a remote stage's landed tasks; each task's per-page compute record landing with its results and feeding the slow-path lines. Acceptance: on this Mac with the local place standing in for a remote one, a two-step stage (lines, read) over a 3-page fake folder lands two result files per page and the folder's steps-done reads both; a Stop at the second page keeps page 1 landed, lands page 2's late result and marks page 3 unsent; a resume after a kill replans from the done state and sends no landed page; each task's record (seconds, pages, place) is on the run's slow-path lines.

- test (to write): the cases above in `test_recipe_steps_at_scale.py` (the same file, as the bullets say)

#### Step 1.2 — the cloud batch wired into the recipe runner: threshold, adopt by id, retry failed lines only, Stop, consent and the cap (#5940, #6127, #5946)
- Behaviours: `compute.recipe.cloud-batch-above-threshold`, `compute.recipe.cloud-batch-adopted-by-id`, `compute.recipe.cloud-batch-retries-failed-requests-only`, `compute.recipe.cloud-batch-stop-cancels`, `compute.recipe.cloud-batch-consent-and-cost`
- Tests: fichero-server/tests/unit/remote_read/test_cloud_batch_job.py, fichero-server/tests/unit/llm/test_provider_batches.py
- Depends on: 1.1
- Size: M

Built: one client per API shape over each provider's SDK against a fake of it (`llm/provider_batch.py`), the plan placing a cloud read of 100 pages or more as `batch`, `cloud_batch.run_step` queueing and replaying, ids saved and adopted, answered lines kept, `request_cancel`, consent and the cap's hold and booking. Left: the retry of failed lines alone and the Stop path wired into the recipe runner (today both exist in `cloud_batch` and are not reached from `runner.py`); the one sheet showing the batch's half price beside the plain-call and local estimates; a real run (one 500-page batch per provider on a project that allows cloud, then a weekend's 10,000 pages, the slow-path record read afterwards: the measured threshold replaces the guessed 100 by ruling 4). Acceptance: a recipe run of 120 pages on a cloud model that nobody waits on goes as one batch per recipe batch and 80 pages go as plain calls; a kill and resume adopts the open batch by id and resubmits nothing; a batch with 3 failed lines of 500 lands 497 and resends 3 alone; Stop cancels, polls to the end, lands the answered lines and then reads Stopped; a batch that would pass the project cap is not sent and the sheet says so with the three figures.

- test (to write): the runner-wired cases in `test_cloud_batch_job.py` (the same file); the sheet's three figures in `fichero-server/tests/unit/recipes/test_cap_refusal_offers_the_fix_6295.py`'s shape

#### Step 1.3 — Hugging Face Jobs: the stage of 1.1 on `HfJobsTarget`, batches pipelined two in flight, any step placed there from the chooser (#6173, #5398, #5717, #5976)
- Behaviours: `compute.recipe.step-major-batches-pipelined`
- Tests: fichero-server/tests/unit/remote_read/test_batches_pipelined.py, fichero-server/tests/unit/recipes/test_recipe_remote_placement.py, fichero-server/tests/unit/recipes/test_find_remote_models_5717.py, fichero-server/tests/unit/training/test_hf_jobs_target.py
- Depends on: 1.1
- Size: M

Built: `HfJobsTarget` (send, submit, statuses, fetch_part, cancel; `training/hf_jobs.py`); reading at scale on Hugging Face Jobs as one job row of many shards (`remote_read/job.py`); the next batch's first step sent ahead when placed on a cluster or Hugging Face, two reads in flight per place (`remote_read/pipeline.py`); the runner's `_send_at_scale` gated on `places.may_leave_to(..., "huggingface")` and the monthly cap; a step placed on Hugging Face (`source.recipe.step-runs-on-huggingface`, PARTIAL, `test_recipe_remote_placement.py`); remote cards in the finder saying where they run (`source.find.models-that-run-remotely`, PARTIAL). Left: a later step sent ahead once its inputs have landed; the cluster's own queue limit when lower than two (ruling 2); ANY step choosable for Hugging Face from the shared chooser's "where it runs" (this Mac, Hugging Face, cluster, cloud model, with cost and time; #6168's chooser, `recipe-designer.md` Step 16.1), find-lines and read-a-line first, a folder runnable this way from its menu (#6170); every candidate naming where it runs (#5976); a real run, one 500-page batch, then 5,000. Acceptance: with a fake Hub, a recipe over 1,000 pages placed on Hugging Face for find-lines and read-a-line runs as one stage per batch with two batches in flight, the second's first step sent ahead and adopted on its turn, results landing as page readings through the PAGE import, pages leaving only while the project allows; choosing Hugging Face for a step in the chooser writes `place: huggingface-jobs` on that step and the plan prices it; a folder's menu offers the same run; a Kraken card and a vision model each name the places they can run.

- test (to write): `test_recipe_steps_on_hf_end_to_end.py` in fichero-server/tests/unit/remote_read/ (the 1,000-page fake run; two in flight; adopt on turn; landing; the places gate)
- test (to write): the chooser's place column and the folder menu in `fichero-server/tests/unit/recipes/test_recipe_remote_placement.py` (the same file)

### The Read… sheet: choose the reader, the place and the hardware, and be asked first (#8392)

Owner 2026-12-21: everything tested from the CLI must be choosable in the app, with wise defaults, and the app must ask when a choice needs the person's yes, never fail silently. Code today: Activity (`RemoteRunInspector`, `RemoteRunService`) shows, cancels and re-sends a Hugging Face Jobs reading; nothing in the app starts one; the CLI does it with `fichero reading-at-scale start --card --reader --target --flavor --pages-may-leave`. One **Read…** sheet is opened on a page, a selection or a folder, and from the recipe step's own settings (the same sheet, the same code). It reads its choices from the engine (one plan route, the pure rule in the engine, never in the view) and starts the run through the route the CLI uses.

- `compute.read-sheet.pages-are-named-with-their-source` — **[GAP]** (#8392, #8350, #8352, #8353) the sheet's first block says what the pages are: language, script and direction as the source model resolves them (`source.lang.*`), each with where it came from (folder, page, import, detected), edited here with the one chooser (`source.lang.one-chooser-everywhere`); an edit is saved to the source model, not kept in the sheet. *Acceptance:* a folder whose pages say Mongolian, Mong, top-to-bottom shows those three with "from the folder"; changing the script here changes the page's value and the readers listed. *Test (to write):* `test_read_sheet_plan_8392.py`, `ReadSheetModelTests`.
- `compute.read-sheet.readers-follow-the-script` — **[GAP]** (#8392, #8373, #8383) the readers listed are those the search finds for that script and language from every source (local MLX, Kraken and Zenodo, Hugging Face models, cloud APIs), each with its measured score on checked pages (or "not measured"), its speed and its price; the default is the best measured for this script, else the best general reader the person can run. A reader that cannot read the script is not offered as a default. *Acceptance:* for Mong the default is the best-scoring reader that declares Mong; with no measured reader it is the best general one and the row says "not measured on this script". *Test (to write):* same plan file, `test_defaults_follow_the_script`.
- `compute.read-sheet.place-and-hardware-with-price` — **[GAP]** (#8392) the sheet offers this Mac (CPU or GPU, automatic), Hugging Face Jobs (a flavor, each with its price per hour and the estimate for these pages), a Slurm cluster, and the cloud API. Default: this Mac when a capable local reader exists, else the cheapest place that can read the script. Places the person cannot use now (no token, no cluster) are listed with the reason and a way to set them up. *Test (to write):* same plan file, `test_default_place_is_this_mac_else_cheapest`.
- `compute.read-sheet.questions-before-start` — **[GAP]** (#8392) every condition that would otherwise fail or surprise later is asked in the sheet, and Start is disabled until each is answered: (a) pages will leave this Mac (yes / no); (b) the model has no listed price (accept an assumed price / pick another reader); (c) the run would pass the cap (raise the cap / stop at the cap); (d) the model is not downloaded (download now). Each question appears only when its condition holds; each answer takes effect (a no on (a) leaves only places on this Mac; "stop at the cap" is the run's cap; "download now" starts the download and Start waits for it); each answer is remembered for the project and shown in the run's detail. *Acceptance:* no run started from the sheet ends failed for a reason one of these questions covers. *Test (to write):* `test_read_sheet_questions_8392.py` (each question's condition, its answer's effect, its remembering), `ReadSheetQuestionTests`.
- `compute.read-sheet.summary-line-and-start` — **[GAP]** (#8392) above Start one sentence says what will happen, for example "Read 25 pages of Mongolian (Mong, top-to-bottom) with X on Hugging Face Jobs t4-small, about $0.03, about 5 min."; its money and time come from the same estimate as the plan. Start creates the same run the CLI's `reading-at-scale start` with the same arguments creates (same `pages_may_leave`, card, reader, target and flavor on the run's row). *Acceptance:* the run started from the sheet and the one started by the CLI with the same choices have equal rows apart from id and time. *Test (to write):* `test_read_sheet_start_equals_cli_8392.py`, `ReadSheetSummaryTests`.

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | n | Activity's own spec draws the run's strips and counts | — |
| Availability (Swift) | n | — | — |
| Backend (pytest) | y | a stage runs its steps in order, the read reading the lines found; each step's file and seconds return; a rerun does nothing again; fusing, adopt by id, Stop, the batch clients against fakes per API shape | `fichero-server/tests/unit/remote_read/test_recipe_steps_at_scale.py` |
| MCP | n | the run is read through the existing `fichero_recipes_run_status` | — |
| CLI | n | — | — |
| Click-around (XCUITest, Mac) | n | Activity's spec owns the window's UI test | — |
| iPhone (iOS) | n | — | — |
| iPad | n | — | — |
| Load (#4634) | y | the real runs of the order of work (500 pages, then 5,000 to 10,000) with their slow-path records read afterwards | booked on the M4 through the manager, not a suite |

## Order of work (reordered 2026-10-28)

1. **The shared multi-step stage.** `run_shard` runs a list of steps per page (lines, then read), not only read, with
   result files per step; the recipe runner hands a batch's same-place steps to `remote_read/job.py` as one stage
   and waits on its landing; `done-is-landed` replans on resume; the folder's steps-done counts. Tested on this Mac
   with the local place standing in for a remote one.
2. **Cloud batch.** One batch client per provider shape (Anthropic inline, OpenAI file, Gemini inline or file) behind
   one interface (submit, status, fetch, cancel), keyed by the cache key; the threshold; adopt by id; retry failed
   lines only; Stop; the sheet and the cap; the consent gates. Real run: one 500-page batch per provider on a project
   that allows cloud, then a weekend's 10,000 pages, with the slow-path record read afterwards.
3. **Hugging Face Jobs.** The stage of step 1 on `HfJobsTarget` (send, submit, statuses, fetch_part, cancel exist);
   the pipelining of batches, two in flight. Real run: one 500-page batch, then 5,000.
4. **Slurm and ACEnet.** `SlurmReadTarget` submits one array per stage (`describe_slurm_read`), the login-node
   prefetch goes (`compute.hpc.submit-array`, `compute.hpc.nothing-heavy-on-a-login-node`); a rehearsal on a local
   Slurm container (`compute.hpc.rehearsed-before-a-cluster`), then one 500-page batch on ACEnet.

## Rulings (2026-10-28; were the open questions, each answered with its recommendation)

1. **Text steps (names, embed) on the remote too, or always here?** *Ruled:* yes when they ride along: a text
   step whose input is already at a remote place (it follows a remote read in the same stage) runs there in the same
   task, since the model loads once and nothing more leaves the Mac; a text step on its own (a local read, then
   names) stays here on the background lane; embedding runs where the project's embedder lives, and a cloud embedder
   batches like any cloud step. Nothing is shipped remotely for a text step alone.
2. **Batches in flight per place.** *Ruled:* two per cluster or Hugging Face place (one running, one queued), as
   written; the cluster's queue limit (`%M`) stays the site's rule, read from the profile, and overrides two when it
   is lower. A cloud batch place is different: a batch may take a day, so two in flight would make 100,000 pages a
   hundred days; submit every packaged recipe batch up to ten open per provider, and lower it to what the provider's
   rate-limits page allows once read.
3. **Hugging Face: Jobs only, or Inference Endpoints too?** *Ruled:* Jobs only. A model with no Job image is
   either a cloud model (it goes by the provider's batch) or stays local; an Endpoint is a server to keep up, which
   the batch APIs spare us. Endpoints are out of this doc.
4. **The cloud-batch threshold (new).** *Ruled:* 100 pages of one step on one cloud model in one run that nobody
   is waiting on; below it the plain calls finish sooner than a batch is likely to and the saving is cents. Changed
   with a measurement from step 2's real runs, not a guess.
