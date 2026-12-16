# Review: the runner specs, their duplicates and dead plans (runner-audit-1, 2026-12-04)

Branch `review-dup-dead-core`, the core of runner-audit-1 taken from `review-dup-dead-part2` onto `origin/integration`. Six spec commits and this review. No code changed. The re-tags of runner-reliability, activity-pane and jobs-and-fine-tuning, the build-order table and the two folds into activity-pane and runner-reliability are already on integration; this branch carries the rest. Specs read: `compute/runner-reliability.md`, `source/recipes-run.md`, `ui/activity-pane.md`, `compute/jobs-and-fine-tuning.md`, `compute/correct-measure-distil.md` (the step contract), `compute/remote-compute.md`.

## What exists

- **Five specs describe the runner**, and they overlap heavily. `runner-reliability.md` owns the one pause/Continue path and the failure classifier; `activity-pane.md` owns the job queue and its rows; `recipes-run.md` owns the recipe's journey (start, quit, crash, Continue); `jobs-and-fine-tuning.md` owns far-side jobs and training; the step contract in `correct-measure-distil.md` owns the teach/train/measure loop.
- **`compute/remote-compute.md` has no behaviours of its own.** Its behaviours live in four slice files; nothing was re-tagged there.
- **Plans folded and deleted (4):**
  - the context-menu run-workflow plan, now `workflows.bar.context-menu-runs-the-clicked-target` (`fb172f5337`);
  - the reading-levels look brief, now in `source/segment-editor-crud.md` Step 1.17's two behaviours (`94be96c45a`);
  - the compute-per-engine brief, now in activity-pane (`6eca037aa0`);
  - `reviews/2026-11-18-runner-reliability-plan.md`, now in runner-reliability (`3c5e06fc94`): its Where and Closes became `- Files:` and `- Issues:` bullets on Steps 1.1 to 3.2, plus a new "Issue triage" section.
- **Kept, with the reason:**
  - `docs/contributor_manual/design/workflow-source-node-memory.md` is the measured note behind `ui/workflows.md` Step 2.5. Code (`workflows/document_refs.py`) and a test cite it, so it is evidence, not a plan.
  - `architecture/workflow_multi_pass_engine.md` is the #2198 sub-workflow architecture record. Two architecture pages cite it; it is not a runner plan.
  - `reviews/2026-11-18-runner-*.md` and `2026-11-19-runner-measured.md` are review and measurement records.
- **Build order:** `runner-reliability.md` opens its build order with one table that ranks the open steps of runner-reliability, recipes-run and activity-pane's runner steps by the five goals (on integration). `recipes-run.md` gains Step 5.8 (`kraken.no-silent-line-loss`, `dac01d7b84`); the step contract's four PARTIAL lines are `8673c93125`.

## Measured

What was run: eleven read-only agents, each re-reading one slice of a spec against the code (cited paths with `git ls-files`, test and symbol names with `git grep`, bodies read for a subset); a script to apply their tag changes; the six spec guards after every commit. Findings were collected into one file of 156 lines.

| Measure | Count |
|---|---|
| Behaviour bullets re-read | 633 (runner-reliability 61, recipes-run 90, activity-pane 368, jobs-and-fine-tuning 94, step contract 20) |
| Spec lines removed by the re-tag (`git show --numstat`) | 132 (runner-reliability 22, recipes-run 17, activity-pane 50, jobs-and-fine-tuning 34, step contract 9) |
| Tags raised to OK | 7 (activity-pane 4, jobs-and-fine-tuning 3) |
| Tags lowered from OK | 4 (recipes-run 2, jobs-and-fine-tuning 2) |
| GAP to PARTIAL | 16 (activity-pane 6, jobs-and-fine-tuning 5, step contract 4, runner-reliability 1) |
| Plans and briefs folded and deleted | 4 |
| Bullets with no issue number | 15 (below) |

Guards on `review-dup-dead-core`, all exit 0: `check_spec_acceptance`, `check_spec_app_evidence`, `check_spec_behaviors_are_tagged`, `check_spec_broken_has_issue` (issue numbers not checked: no network), `check_spec_build_order_shape`, `check_spec_citations` (debt 208 missing files, 26 missing names), `check_spec_manual_refs`, `check_spec_milestones`, `check_spec_no_archive_names`, `check_spec_no_duplicates` (6 known).

Limits, plainly:

- **No test was run.** `python3` here has no pytest, and the venv cannot import `fichero_server`. A tag of OK means the code and a named test are on disk, not that the test passed today. No Swift test was run and the app was not started.
- About a third of the activity-pane bullets were checked for their citations only, not read line by line against the code (each agent's list is in its findings).
- Milestone membership of the issues cited could not be checked: no network.

## What is broken, slow or missing

### Against the five goals

- **Never loses work**
  - `activity.run.quit-pauses`: a step longer than `runner.BOUNDARY_GRACE_SECONDS` (1 s, `execution/runner.py` `pause_live_runs_for_shutdown`) is cut at exit; on 2026-11-20 a quit mid-step did the step twice.
  - `recipes-run.memory.kraken-in-its-own-child`: Kraken runs in-process (`llm/kraken_runtime.py` `_kraken_call`); a runaway page takes the engine and the work in flight with it.
  - `compute.tune.survives-the-time-limit`: `training/resumable.py` is not wired to a real Job; `resumable.note_part` has no caller.
  - `activity.durable.queue-is-rows`: ingest tasks, chains, downloads and reindex live in memory; a quit loses them.
  - `activity.run.stages-before-search-do-not-embed`: the search watch is in memory only; an engine death leaves those pages unembedded.
  - `recipes-run.restart.run-row-counts-pages-after-restart`: no test pins the page count after Continue (the measured "5 of 11" can come back).
  - `recipes-run.reliability.hundred-pages-finish`: the 100-page perf test is skipped unless `FICHERO_LOAD_LEG_PAGES` is set; never run on the M4.
- **Never hangs silently**
  - A handed-in model call that hangs keeps its lane slot for good: no per-call deadline (`test_a_slow_live_model_job_keeps_its_slot_past_the_deadline`; also `activity.lane.hold-limit-keeps-the-slot` for Kraken).
  - A stopped local model call is abandoned only on our side (`execution/jobs.py` `lane_slot`); the server keeps generating and the next page queues behind it, with no row saying so.
  - A lane thread stuck in the database holds its slot and the thumbnail gate (`requeue_orphaned_first` frees only jobs no thread runs).
  - `recipes-run.reliability.a-page-never-spins-silently`: only the names step has a per-page limit.
  - `api/routes/document/documents.py` `get_document` waits on the transaction gate on the event loop (measured 14.1 s).
  - The stuck DuckDB call under `app_db._lock` is unexplained; `auth.py` only bounds the wait.
  - `activity.read.get-runs-no-model`: threads from `run_in_executor` or `threading.Thread` do not inherit the GET mark, so a GET can still load a model.
  - Apple Vision runs on threads (#7084); a stuck recogniser holds a thread for good, with no restart offered.
- **Resumes after a quit or a crash**
  - `compute.job.survives-the-app-quitting`: nothing catches up a far-side `workflow` job after relaunch.
  - `activity.durable.lease-not-fail`: crash-resume from the launch alert is not seen in a live soak (#6732).
- **Pauses on network or credit and says why**
  - `library-closed` and `export-folder-gone` pause job rows through `execution/jobs.py` `_PAUSED_NOT_FAILED`, outside `request_pause`.
  - The kinds table in the spec and `llm/failure.py` disagree on `interrupted` (spec: held at open; code: `pauses=False`), on the `rate-limited` words and actions, and on `no-credit`/`key-refused` fix words. `model-broken`, `library-closed`, `export-folder-gone` and `interrupted` have no row in the spec's table.
  - A queued cluster job says "waiting in the queue" without the cluster's name or a start estimate, so a long queue reads like a hang.
  - Cloud work has three concurrency caps and the row has no "waiting for a slot" words.
  - An out-of-reach training row stays `running` until the library next opens, not when the token is added.
- **Every run shows in Activity**
  - Not job rows: conversion on open (`maintenance/conversion_on_open.py`), ingest progress (`api/routes/ingest/core.py`), downloads, installs, runtime provisioning, model loads, the language guess.
  - `GET /jobs` drops a live recipe run (`is_live_recipe_run`); CLI and MCP see it only in `activity.live`.
  - A direct `POST /execute` refused by validation answers 400 and records no run row.
  - The engine's `QueueSummary` has no consumer in the app.
  - Teach/train/measure jobs are not grouped per step (`loopstate.activity-groups-the-loop`).
  - `execution/jobs.py` drops `_ROUTING_NODES` steps, so the branch taken is not recorded.

### Duplicate code paths

1. Slurm submission twice: `workflows/remote_jobs.py` `SshCliSubmitter` (disabled) and `remote_read/slurm_target.py` `SlurmTarget` / `SlurmReadTarget` (live). Slurm state mapping twice: `remote_jobs.py` `map_slurm_state` and `slurm_target.py` `_WORDS` / `parse_sacct`.
2. The second runner, `remote_read/runner.py` (`kraken_reader`, `vllm_batch_asker`), mirrors crop and parsing from `llm/line_reader.py`; a fix in one is missing in the other (`compute.job.one-runner` [BROKEN]).
3. Three Kraken training paths: `training/one_trainer.py` `run_package` (no caller, but the one tested as "the one path"), `training/hf_kraken_train.py` via `training/job.py`, and `training/local.py`; the fixed schedule is written twice.
4. Three cloud concurrency caps: `workflows/circuit_breaker.py` `call_with_breaker`, `api/routes/workflow/batch.py` `max_concurrent`, and the `builder.py` semaphores.
5. `workflows/builder.py` `_get_vision_semaphore` / `_get_remote_vision_semaphore` (per event loop, so per run) beside the Mac-wide `execution/jobs.py` `lane_slot`.
6. Least-sure ordering twice: `api/routes/document/segments.py` `doubtful_lines` and `recipes/what_to_check.py` `least_sure`.
7. Embed-vs-Kraken gated twice: `execution/jobs.py` `_kraken_pages_in_flight` and `llm/kraken_runtime.py` `release_for_the_embedder`.
8. `failed_reason` is defined in four modules: `execution/jobs.py`, `llm/failure.py`, `llm/model_downloads.py`, `importers/derivatives.py` (by `git grep -l`; not read).
9. `slurm_target._WORDS` words cluster failures outside `failure.classify`, so a cluster failure cannot pause-or-fail by the table.
10. Five classifiers outside `failure.classify`: `workflows/circuit_breaker.py` `classify_provider_error`; `workflows/tools/vision_base.py` `classify_vision_failure` with `describe_vision_failure`; `workflows/tools/extract_all.py` `_classify_systemic_error`; `db/volume_dropped.py` `classify`; `media/image_reason.py` `classify_image_unavailable`.
11. Smaller: `training/evaluation.py` `adopt_trained` checks `NOISE_MIN_PAGES` before calling `training/gate.py` `verdict`, which takes the page count too; "Could not reach Hugging Face" is worded in `api/routes/ai/models.py` and twice inline in `recipes/discovery.py`; resume after quit is reached from `continue_after_quit` and a no-op launch call in `workflows/activity.py`; per-kind stop and pause routes still sit beside `/api/activity/jobs/{id}/…`.

### Dead or uncalled code the re-tag found

- `training/one_trainer.py` `run_package`, `training/resumable.py` `note_part`, `bakeoff_lines.push_private_dataset`, and `tune_places.choose_place` / `record_proof` / `cluster_offer` are called only by tests.

## Ranked fixes

The order is the table at the top of `runner-reliability.md` `## Build order`. In short:

1. rr 1.1 and rr 1.2: the pause-or-fail column and Continue from the first item not done (also settles the `interrupted` row and puts `library-closed` / `export-folder-gone` on `request_pause`).
2. rec 1.1, rec 1.2, rec 4.2 with rec 5.1: requeue, resume and Continue after a restart, a crash or a quit; the row keeps its count.
3. rec 2.3 and rr 3.1: a page never spins silently; a memory hold becomes a said pause.
4. rr 1.3: one dialogue per cause.
5. rr 2.1, rr 2.2 with rec 5.8, rr 2.3: typed kinds from cloud, local runtimes, Apple, Whisper, YOLO, OpenCV and the downloads; fold the five classifiers and `slurm_target._WORDS` into `failure.classify`.
6. rec 1.3, rec 5.6: the engine answers while a run goes.
7. act 11.4, act 11.5, then act 8.4, act 9.1: the durable queue and job rows for imports, conversions and the Mac's own work.
8. Then rr 3.2, rr 2.4, rr 5.x, rr 4.3, rr 3.3 with rec 6.1, and the speed and wording steps.

Not fixed in this step, and owed:

- `ui/activity-pane.md` build order: eleven steps say `Depends on: none` (the guard reads that as an unknown step); Steps 2.2 and 2.6 are Size L; twelve non-OK ids sit in no step, and `activity.pane.row-actions-on-the-table` sits in two (2.3, 2.6).
- `compute/jobs-and-fine-tuning.md`: 34 non-OK ids sit in no build-order step.
- `source/recipes-run.md` Build order: Steps 5.1, 5.2, 5.3, 5.5, 5.6 and 5.7 still say "(not yet written)" for test files that exist (`test_embed_waits_for_kraken.py`, `test_step_timings_across_a_pause.py`, `test_start_on_chosen_pages.py`, `test_runs_list_stays_fast.py`, `test_not_sure_guess_is_bounded.py`); 5.1's file was written as `test_continue_adopts_the_paused_step_6807.py`.
- Merge the duplicate code paths above, one per step, each with its callers moved.

## Issues to file

- NEW-1 One Slurm submitter and one state map: remove `remote_jobs.SshCliSubmitter` and `map_slurm_state`, or the other pair
- NEW-2 One runner: `remote_read/runner.py` reads through the recipe runner and `llm/line_reader.py`
- NEW-3 One Kraken training path: `one_trainer.run_package` is the path the Job and this Mac run, or it is deleted
- NEW-4 One concurrency cap per provider for cloud work, and the row says when it waits for a slot
- NEW-5 `builder._get_vision_semaphore` goes; vision calls take `jobs.lane_slot`
- NEW-6 Every classifier goes through `failure.classify` (five classifiers, `slurm_target._WORDS`, four `failed_reason`s)
- NEW-7 One least-sure ordering function for lines and pages
- NEW-8 One embed-vs-Kraken gate
- NEW-9 A per-call deadline for a handed-in local model call, and a stop that reaches the server
- NEW-10 The spec's kinds table and `llm/failure.py` agree (interrupted, rate-limited, no-credit and key-refused words; four kinds with no row)
- NEW-11 Activity-pane's and jobs-and-fine-tuning's build orders: place every non-OK id and fix the `Depends on: none` lines
- NEW-12 Recipes-run's Build order names the test files that now exist
- NEW-13 Run the tests the re-tag cites as OK (no test was run in this audit)
- Issue numbers for the 15 bullets that carry none:
  - `source/recipes-run.md`: `recipes-run.engine.embedder-child-knows-its-model`, `recipes-run.engine.poll-shared-within-one-loop`, `recipes-run.memory.fits-a-small-mac-at-scale`, `recipes-run.memory.no-onnx-telemetry-thread`, `recipes-run.memory.out-of-memory-says-so`
  - `ui/activity-pane.md`: `activity.lane.embed-after-reading`, `activity.persists-from-any-thread`, `activity.engine.child-counts-off-the-loop`, `activity.throttle.person-heavy-first`, `recipes.try.says-what-it-waits-for`, `activity.read.get-keeps-kraken-and-lane-refused`, `activity.lane.memory-look-again-follows-the-throttle`, `activity.durable.reopen-leaves-live-jobs`, `activity.durable.dies-with-the-engine`, `activity.change-events-patch-not-reload`
  - all 15 are tagged OK, so the guard does not ask for an issue; each still needs one for its milestone. Milestone membership was not checked (no network).

## Open questions

Only the owner can answer these. One line each, with the two sides.

1. **`loopstate.switch-only-when-measured-better`**: `training/evaluation.py` `adopt_trained` sets the trained reader on the read step by itself whenever the person has not chosen one, without reading the automatic-training choice and at any scope. (a) the code moves to the acceptance (only where automatic training was chosen, Kraken readers, project scope); (b) the acceptance moves to the code.
2. **`activity.mode.start-stop`**: its acceptance describes `ActivityModeButton`, removed in #6441 (`af1b123c94`); today's controls are `RunAutomaticallySetting`, the Project › Activity menu and `ActivityRunControlsBar`. Reword the acceptance to those?
3. **The `activity.window.*` one-bar lines** (`three-groups`, `one-row-per-run`, `one-button`, `done-today`, `up-next`, `now-upnext-done-today`, `acts-on`, `background-group`): their views were deleted in #6441 and the 2026-11-23 ruling put the flat table in their place. Retire them, or reword them to the table and the popover?
4. **`recipes-run.memory.kraken-in-its-own-child`** (and `activity.run.kraken-workers`): the acceptance asks for a forked Kraken child; `llm/kraken_runtime.py`'s docstring records fork as rejected with torch loaded and a child process as broken under the sandbox. (a) a design that works in the sandbox; (b) withdraw the line.
5. **`compute.tune.where-cheapest-first`**: the acceptance says a train step runs on this Mac when it fits; the 2026-10-04 ruling (`compute.tune.local-mlx-shown-never-default`) forbids that as a default. Reword?
6. **`recipes-run.journey.resume-after-crash`** contradicts itself: its acceptance ends the cut-off step run "Interrupted … carries on from its checkpoint"; its #6732 paragraph holds that step run paused and the recipe adopts it. Which stands? The same #6584/#6732 supersession sits unworded in `recipes-run.restart.requeues-unfinished`, `restart.resumes-at-once-gently` and `activity.run.quit-pauses`.
7. **`recipes-run.engine.failure-in-words`** carries `[SUPERSEDED]`, outside the tag set. Delete it in favour of `failure-in-words-no-raw-text`?
8. **`activity.pane.is-a-pane-kind`** says the "activity-browser" opening selection is deleted; `OpeningSelection.swift` and `SidebarStateManagers.swift` still use it. Stale sentence, or a removal owed?
9. **`activity.every-worker-is-a-row`** lists legacy chains as not yet rows; `activity.legacy-chain-retired` [OK] says they run as real runs. One is stale.
10. **`activity.lane.co-run-only-if-it-fits`** ("never, for now") against `activity.lane.one-model-at-a-time` (a VLM and Kraken stay loaded together): is two heavy models resident co-running?
11. **`activity.foreground.shown-in-activity`** contradicts the built `activity.foreground.one-glyph-not-words`. Retire it?
12. **`activity.redo.one-way-per-step`**: is the folder menu the one control, or are Set Up's stage page and the run's stage row still owed?
13. **`activity.engine.app-db-lock-names-its-holder`**: should `check_spec_app_evidence.py` ask an engine-only line for a Swift test?
14. **`compute.memory.need-is-weights`** and **`compute.memory.too-big-refused-up-front`**: the code uses weights + KV cache + 0.75 GB and memory less a 2 GB reserve; the acceptance says weights + 1 GB and three quarters of memory. Reword to the code?
15. **`compute.apple-vision.worker-recycles-itself`**: not built as written (threads, no fork, #7084), and its first line splits `bounded-and-deadlined`'s text. Rewrite?
16. **`compute.model.make-global`**: the command is named "Use in all projects" in the acceptance and "Make Available in Every Project" in the app.
17. **`compute.engine.batch-runs-in-process`** and **`kraken-and-layout-in-process`** are GAP while the second runner has both; the answer follows `compute.job.one-runner`.
18. **`recipes-run.control.paused-reads-one-word`**: the step says `paused`, the recipe `waiting`. Which word?
19. **`activity.run.pipeline-pages`**: the cited per-page streaming flag is gone from `builder.py`; whether recipe runs pipeline pages needs a reading of `recipes/runner.py`.
20. **`activity.lane.kraken-stays-while-a-run-has-pages`** names a person in its body; it sits beside the acceptance and was left for the spec owner.

## Existing issues that gained evidence

- **#6675** (pause-or-fail table): `runner.pause.one-path` is further along than the spec said (credit, key, memory and recipe parking are built); still owed are `library-closed` and `export-folder-gone` through `_PAUSED_NOT_FAILED`, and the kinds-table differences listed above.
- **#6673** (recipes-run): `kraken.no-silent-line-loss` is PARTIAL (the boxed-line count is on the call log, not in the run summary; new Step 5.8); the run row's page count after Continue has no test.
- **#6732** (crash resume): the tests press Continue, but no live soak has shown it.
- **#6584** (nothing starts by itself): four acceptance lines still describe the old automatic resume.
- **#6441** (the one-bar window removed): eight `activity.window.*` lines and `activity.mode.start-stop` still describe the deleted views.
- **#7084** (Apple Vision on threads): no restart past the stuck ceiling.
- **#6075** (engine killed at 15 GB swap): no hold on the model servers' own loads beyond `throttle.memory_short`.
- **#5641** (MLX memory need): the code's formula differs from the acceptance's.
- **#5240** (jobs and fine-tuning): the tested trainer, place chooser and private-dataset push are reached only from tests.
- **#5441** (the step contract): `adopt_trained` switches readers without a press; no range function exists for the progress line.
- **#4949** (legacy chains): two activity-pane lines disagree on whether chains are rows yet.
