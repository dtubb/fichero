# Recipes run — a recipe started on 20 to 100+ pages finishes, every time — Design Spec (#6212)

> Milestone: recipes-run
> Manual: docs/contributor_manual/guide/08-workflows-activity-and-curation.md (the contributor page; the
> researcher-facing "Running your recipe" section is the maintainer's, in the user manual: what Start
> does, where to watch it, what the waiting lines mean, what happens on a quit, a sleep or a crash, Stop,
> Pause, Run again on what was missed, the summary; the facts are the behaviour lines below).
> **Status: APPROVED 2026-10-26 by the maintainer (rulings below).** Written from the owner's direction
> of 2026-10-26 (paraphrased): what matters most is that recipes RUN, reliably: the engine does not
> crash, memory does not leak, a run on 20 to 100+ pages finishes, and the recipe runner was never
> properly finished as a spec. Facts read from the code of origin/integration at 2e6e62c8a and from the
> dogfood run of 2026-10-26 (the dogfood brief of that day: one 20-page run
> wedged three times). Milestone `recipes-run` created on approval; its description points here.
>
> **Owns / Does not own (2026-11-18, one owning spec per area).** This spec OWNS a recipe run from Start to the summary: the
> journey, batches and order, resume after a quit or crash, Stop, Pause and Run again, memory bounded for a run, per-step timings,
> a step running only on pages whose inputs are there. It does NOT own: how any run fails, pauses and goes on, the failure kinds,
> the one alert and the bug report (`source/recipes-run.md`); the Activity pane and window and the one job model, lanes
> and throttle (`ui/activity-pane.md`); designing the recipe and the Set Up screens (`source/recipe-designer.md`); every model
> and place with its account (`ui/models-and-compute-window.md`); which model runs where (`ai/where-models-run.md`).

Tags: [OK] built and pinned · [PARTIAL] exists, partly wired or unpinned · [GAP] not built · [BROKEN] the
code contradicts the intent. This spec does **not** replace `source/recipe-designer.md` (how a recipe is
designed), `source/models-chains-and-projects.md` (the run's engine behaviours, `source.recipe.*`) or
`ui/activity-pane.md` (lanes, throttle, durability, the Activity window). It walks the one
journey **from Start to the summary** and states the RELIABILITY behaviours as testable lines, each with
its honest tag, its test and its issue. Where an existing id already says it, this spec cites it (the
owning spec stays the place to change it) and adds a `recipes-run.*` line only for what no spec said.
Under "Exists", an id with no mark is [OK]; **(P)** marks PARTIAL, **(G)** GAP, **(B)** BROKEN.

## The parts

This is one spec in one file, built from `recipes-run`, `recipes-run-by-themselves`, `recipe-steps-at-scale` and `runner-reliability` (#8514);
every line id, tag and test is unchanged, and `specs/_moved.yaml` maps each old path to this file. The milestone is `recipes-run`.
The order of work is the milestone's issue order in the GitHub Project, not this file. A reference to an old file name is to its section below.

| Section | Was |
|---|---|
| "Intent (the design)" to "Open questions for the owner" | `recipes-run` |
| "Recipes that run by themselves" | `recipes-run-by-themselves` |
| "A recipe's steps at scale" | `recipe-steps-at-scale` |
| "Runner reliability" | `runner-reliability` |

## Intent (the design)

A person presses Start on a project of 20, 100 or 400 pages, goes to make tea, and comes back to a project
that is read, named and searchable, with Activity saying what happened in words. Nothing they do in the
meantime (quit the app, let the Mac sleep, open another project, use the Mac hard) and nothing the engine
suffers (a crash, a kill, a full disk, a Mac with 65 MB free and 6 GB of swap) loses work or does it twice.
The engine never dies of memory: it knows what a model needs before loading it, runs one heavy model at a
time, holds new pages while the Mac is paging, caps its database, and gives memory back between steps.
A restart takes every unfinished claim up again and frees every lane; one wedged project never blocks
another. Pages finish in the order the sidebar shows them; search, names and vectors run once at the end
of the reading, not after every step; and the run records how long each step took, so the next recipe can
be designed from measured numbers.

It lives in the recipe runner (`fichero-server/src/fichero_server/recipes/runner.py`: `_batches`,
`_run_batch`, `_run_embed`, `BATCH_PAGE_LIMIT`, `OUTRIGHT_IN_A_ROW`), the job scheduler and lanes
(`fichero-server/src/fichero_server/execution/jobs.py`: `resume`, `settle_made_thumbnails`,
`FIRST_REASON`, `READING_FIRST_REASON`, `release_idle_models`, `_wait_for_lane_blocking`), the throttle
(`fichero-server/src/fichero_server/execution/throttle.py`: `memory_short`, `paging_now_on_this_mac`,
`footprint_bytes`, `peak_rss_bytes`, `decide`), Kraken's page gate (`fichero-server/src/fichero_server/llm/kraken_runtime.py`:
`pages_at_once`, `page_fan_out`, `PAGES_AT_ONCE_GATE_5929`, `MODEL_IDLE_GRACE_SECONDS`), the DuckDB budget
(`fichero-server/src/fichero_server/core/duckdb_session.py` `apply_memory_limit`), the derivative queue
(`fichero-server/src/fichero_server/importers/derivatives.py` `EMBED_KIND`, `NLP_KIND`) and the run's
account (`fichero-server/src/fichero_server/workflows/run_account.py` `engine_peak_memory_bytes`). The
app only shows what the engine says (`fichero/fichero/Views/Activity/`); no rule lives in Swift.

## Prior art / best practices (don't invent from scratch)

- **Spotlight and Photos indexing.** Long background work that never gets in the way, survives every
  quit and crash, and resumes where it was; the activity spec adopts this as its north star
  (`ui/activity-pane.md` "Intent"). We add nothing; this spec makes the recipe run honour it.
- **Durable queues: claim with a lease, transactional outbox, exactly-once effect.** The pattern of every
  job queue that survives its workers (Sidekiq, Celery with acks-late, Postgres `SKIP LOCKED` queues): a
  `running` row whose lease lapsed goes back to `waiting`, never to `failed`
  (`activity.durable.lease-not-fail` (P), `activity.durable.queue-is-rows` (P)). The dogfood wedge is
  exactly the failure this pattern exists for: a claim held by a dead process.
- **Checkpointed pipelines (LangGraph).** Resume from the last checkpoint after a restart; Fichero
  persists checkpoints to DuckDB already (`workflows/checkpointer.py`, `activity.durable.paused-stays-paused`).
- **Memory budgets in ML serving (vLLM, llama.cpp, Ollama).** Declare the model's resident need before
  loading, admit only what fits, one model resident per device by default, unload on idle
  (`ai.where.one-memory-number`, `compute.memory.reads-follow-memory`, `activity.lane.idle-unload`). The
  DuckDB side is DuckDB's own `memory_limit` and `temp_directory` (its documented spill design).
- **Load testing by running, not by registration** (Testing Constitution article 4, #4634): a model is
  proven by a run on a real page under a time and memory bound. This spec's load leg (#6212) is that
  article applied to the whole recipe.
- **What we do differently.** No setting for any of it (dead-simple UX): the engine measures the Mac
  and decides; the person sees one grey line of why in Activity.

## The journey, as the app does it today

Numbered in the order a person meets them. "Exists" cites the owning specs.

### 1. Set Up, and a stage's Try on a few pages

**Exists.** Set Up walks the stages and each page tries its result on 3 to 5 of the person's pages
(`source.onboard.stages.samples-proposed` (P), `source.onboard.stages.sample-result` (P),
`source.try.never-over-existing` (P), `source.try.kept-and-rerunnable` (P)); a try is watched work and
goes ahead of a bulk run (`activity.throttle.try-ahead-of-bulk`); a try's row counts its pages and says
why it waits (`source.onboard.stages.try-waiting-says-why` (P), `test_a_waiting_try_says_why_5837.py`).

- `recipes-run.journey.try-is-not-the-work` — **[OK]** (#5668; `source.onboard.stages.samples-are-not-the-work` (P)
  owns the wording; pinned by `fichero-server/tests/unit/recipes/test_stage_try_does_not_wait_or_hide_5806.py`)
  a stage's Try runs on the sample pages only, as a person-started job on the lanes, and never starts
  the recipe; what it made is kept and shown as the try's, never counted as the run's.

### 2. Start: on the project, or on one folder

**Exists.** Start is the first yes and shows the plan first (`source.project.automatic-after-first-yes` (P),
`source.recipe.start-runs-the-steps`); a step Start cannot run is skipped and says why
(`source.recipe.step-skipped-says-why`); Start can be given one folder (`source.recipe.folder-scoped-start` (P);
the engine done, the app not seen in a build); a started recipe does not redo what is done
(`source.recipe.done-is-not-redone`); a project with no pages says so and queues nothing.

- `recipes-run.journey.start-on-project-or-folder` — **[PARTIAL]** (#5540; `source.recipe.folder-scoped-start` (P)
  owns it) Start on the project, "Run the Recipe on This Folder…" on a folder or on any selection (#7223: "… on This Item…", "… on These N
  Items…"), and an import's own run are one loop (`runner.enqueue`); the folder's plan covers only its live pages. *Left:* the app's folder Start
  seen in a build; Set Up… shows the whole project's plan when a folder's refusal is the reason.
- `recipes-run.journey.start-opens-the-run` — **[OK]** (#5576) pressing Start closes Set Up and opens the
  run in Activity (the window, the run's row selected), so the person sees where the work went. Built at every
  Start: Set Up's (`FirstRunWindow.showStartedRun`), the Project menu's and Run the Recipe on This Folder…
  (`FocusedCommandButtons+Recipe.swift`), each through `FirstRunWindow.startedRunSelection`. Test:
  fichero/Tests/Unit/general/Models/RecipeRunVisibleTests.swift (`testStart_landsOnTheRecipeRunItQueued`).
- `recipes-run.journey.cloud-by-default-per-step` — **[PARTIAL]** (#6233) per the owner's ruling (2026-10-27), a
  recipe step's model is a cloud one by default where the person has a provider, and the person can choose local or
  cloud for any step; Start's plan shows each step's cost, and a provider with a Batch API is sent its pages as a
  batch. Built: each step's cost beside its seconds (#6234, closed; `recipes-run.timing.cost-per-step`) and the
  batch path. Built 2026-11-02 (#6233): the cloud default (`assemble.CLOUD_DEFAULT_JOBS`: Translate, Names, Statements, Catalogue; Read by the reader choice; lines stay local), see `activity.run.cloud-batch`. Open: the Batch API path and the lane width at the provider's limit. Parked 2026-11-02 (open question): the Batch API for the text steps (Translate, Names, Statements, Catalogue) is not built. Page reads batch today (`llm/provider_batch.py`'s seam sits in `llm.vision` only). A text step's capture run answers calls with stand-ins and relies on `is_capturing()` guards that exist only in `vision_base` and `observability/episodes`, so capturing a text step would save junk readings unless every text tool's write path is guarded first; its calls go through `chat` / `chat_structured` / `translate_text` (structured outputs need their own stand-ins). Unverified: all of it, and cost and replay against a real provider key. Order when taken up: guard sweep, seam on the text entry points, Translate, then the structured steps, then a real-key run. A Mac with no provider key (the M4 test machine) runs every step locally.

### 3. The run: batches, order, progress

**Exists.** A run goes a batch at a time (one folder, or 50 pages of it), every step finishing on a batch
before the next batch starts, folders in the order of the material (`source.recipe.batch-at-archive-scale`);
within a batch a page goes on to its next step as soon as the step it needs has finished on that page, never
after the step has finished on every page (section 15, `recipes-run.speed.pages-flow-between-stages`); each heavy
model is loaded once a run and shared by the pages in flight (`recipes-run.speed.model-loaded-once-per-run`).
*Today (until section 15's steps land):* the steps are step-major, Kraken's cards, then the readers, then spaCy,
then the embedder, each heavy model loaded once a batch (`activity.run.step-major-per-batch`,
`fichero-server/tests/unit/recipes/test_recipe_runs_step_major_per_batch.py`, `test_one_mlx_load_per_batch.py`);
pages are queued in Finder order (`source.recipe.pages-in-finder-order`); every finished batch is a
checkpoint (`source.recipe.batch-checkpoint`); a step that fails on a batch does not end the run, three
outright failures in a row do (`source.recipe.batch-at-archive-scale`, `OUTRIGHT_IN_A_ROW`); a step counts
its pages (`source.recipe.step-counts-its-pages`); the run's status is Activity's
(`source.recipe.run-status-is-activity`); a run still waiting says what for (`activity.lane.thumbnails-first` (P),
`activity.throttle.one-heavy-when-memory-tight`, `test_a_waiting_run_says_what_it_waits_for_5818.py`).

- `recipes-run.journey.progress-in-words` — **[PARTIAL]** (#6091, #5960) the run's row and the opened run
  say the stage in words ("Find lines and Read each line · stage 1 of 5", never `find-lines`), pages done
  of total with the time left from measured pages, and one grey line of why when it waits. Built: the stage
  bar, page grid and `up_next` (`activity.window.open-a-run` (P), `activity.summary.up-next` (P)); the
  job-id wording is #6091. *Seen in the dogfood:* "Finding regions: 0 of 1 pages" on a find-lines stage
  (fixed: Find Lines runs Detect Segments (Kraken), whose node ran the region loop a page at a time and said its
  count on the workflow's row; that node now says only the throttle, and the stage counts the pages;
  `test_find_lines_says_its_own_progress.py`), and `start_project` saying 95 pages while the run took 58 with no reason shown (the blank-verso and
  already-done counts belong on the row; `source.recipe.done-is-not-redone` has the numbers). Built (engine): each stage
  of the run carries Start's own count as `note` ("already done on 37 of 95 pages; runs on the other 58"), so the row can
  say why it runs on fewer pages than the project has (`test_step_rerun_on_folder.py`,
  `test_a_run_on_fewer_pages_than_the_project_says_why`); Activity's stage row shows it as sent
  (`ActivityStageReadersTests.aStageCarriesStartsCountOfWhatWasDone`, Swift compile owed). Left: the Names step's
  spaCy call is not a row of its own, so a page waiting on it says nothing in words (#5359).

**Each step: ran, or why not.** Every recipe step either runs and finishes with its result recorded on the run
(the step's state and the pages it ran on, `source.recipe.step-counts-its-pages`), or does not run and says why on
the plan and the summary's skipped list: a step with no model says "<step> has no model" with Choose a model; a
step that takes what a model-less step would have made says "<step> waits for <that step>, which has no model yet"
and does not run (`source.onboard.no-model-step-kept`). A step that takes and gives the same kind (Leave Out's
lines, Translate's readings) never meets its own take (#6212; was: with Find Lines model-less, Leave Out ran on no
lines and Read met its lines off it). Not-run side for every step: `fichero-server/tests/unit/recipes/test_every_step_says_why_it_did_not_run.py`.
Run side for every step at once: one Start runs all ten over three pages in three folders, each step's own result
asserted from the rows, the models stubbed at the functions the steps really call (#6222).

- `recipes-run.steps.find-lines` — **[OK]** (#6212; in one run with every other step, #6222: `fichero-server/tests/unit/recipes/test_a_run_through_every_step.py`) runs to done and resumes after a Stop (`fichero-server/tests/unit/recipes/test_every_stage_resumes_after_a_stop_1134.py`); with no model
  it is skipped saying so, and Leave Out and Read wait for it.
- `recipes-run.steps.leave-out` — **[OK]** (#6212; in one run with every other step, #6222: `fichero-server/tests/unit/recipes/test_a_run_through_every_step.py`) runs to done, each page noted with the pass it judged (`fichero-server/tests/unit/recipes/test_every_stage_resumes_after_a_stop_1134.py`);
  with Find Lines model-less it waits for Find Lines and does not run.
- `recipes-run.steps.read-a-line` — **[OK]** (#6212; in one run with every other step, #6222: `fichero-server/tests/unit/recipes/test_a_run_through_every_step.py`) runs to done line by line (`fichero-server/tests/unit/recipes/test_every_stage_resumes_after_a_stop_1134.py`); with no model it is skipped
  saying so and Names, Statements, Documents, Translate, Catalogue and Search wait for it.
  *Built:* (#7086) the card carries the reader the step chose (PP-OCRv6 is `kraken` + `kraken-zenodo-21788410`, set as the Kraken
  node's `kraken_model`), a pin no workflow can run refuses Start naming it, and Activity says "Reading each line with PP-OCRv6
  (medium)", not the reader's id (`fichero-server/tests/unit/recipes/test_run_uses_the_chosen_reader_7086.py`). *Not built:* a
  vision-model step's Activity row still shows the model's repository name, not a display name.
- `recipes-run.steps.translate-transliterate-normalise` — **[OK]** (#6212; in one run with every other step, #6222: `fichero-server/tests/unit/recipes/test_a_run_through_every_step.py`) runs to done, a page done when it holds
  the step's reading by its model (`fichero-server/tests/unit/recipes/test_every_stage_resumes_after_a_stop_1134.py`); with no model it is skipped saying so; with the reader model-less it waits.
- `recipes-run.steps.find-names-tag-words` — **[OK]** (#6212; in one run with every other step, #6222: `fichero-server/tests/unit/recipes/test_a_run_through_every_step.py`) runs and its names are counted by kind on the summary
  (`fichero-server/tests/unit/recipes/test_run_visible_to_spec.py`); with no model it is skipped saying so, and Work out dates waits for it.
- `recipes-run.steps.work-out-dates` — **[OK]** (#6212; in one run with every other step, #6222: `fichero-server/tests/unit/recipes/test_a_run_through_every_step.py`) runs and the summary says the pages it dated, "0 pages
  dated" when it ran and dated none, no line when the run had no dates stage (`fichero-server/tests/unit/recipes/test_run_visible_to_spec.py`, `fichero-server/tests/unit/recipes/test_every_step_says_why_it_did_not_run.py`); with Names
  model-less it waits for Names.
- `recipes-run.steps.find-documents-in-a-folder` — **[OK]** (#6212; in one run with every other step, #6222: `fichero-server/tests/unit/recipes/test_a_run_through_every_step.py`) runs and the summary says the documents and
  groups proposed (`fichero-server/tests/unit/recipes/test_run_visible_to_spec.py`); with the reader model-less it waits for Read.
- `recipes-run.steps.find-statements` — **[OK]** (#6212; in one run with every other step, #6222: `fichero-server/tests/unit/recipes/test_a_run_through_every_step.py`) runs and the summary counts its statements (`fichero-server/tests/unit/recipes/test_run_visible_to_spec.py`); with
  no model it is skipped saying so; with the reader model-less it waits.
- `recipes-run.steps.make-a-vector` — **[OK]** (#6212; in one run with every other step, #6222: `fichero-server/tests/unit/recipes/test_a_run_through_every_step.py`) runs once at the end and clears each page's pending embed
  (`fichero-server/tests/unit/recipes/test_embed_once_after_reading_6186.py`); with no model it is skipped saying so; with the reader
  model-less it waits.
- `recipes-run.steps.describe-for-the-catalogue` — **[OK]** (#6212; in one run with every other step, #6222: `fichero-server/tests/unit/recipes/test_a_run_through_every_step.py`) runs to done, each folder described deepest
  first (`fichero-server/tests/unit/recipes/test_every_stage_resumes_after_a_stop_1134.py`, `fichero-server/tests/unit/recipes/test_catalogue_stage_6087.py`); with no model it is skipped saying so; with the reader
  model-less it waits.

### 4. Finish: the summary

**Exists.** The run's summary counts what it made and lists failed pages with Read Again
(`source.onboard.auto.results-summary`, `fichero-server/tests/unit/recipes/test_run_summary_counts_6001.py`);
a summary that raises never fails the tree (`activity.summary.never-fails-the-tree` (B), #6001); a run with
failures ends "Done with failures", each cause said once (`source.recipe.batch-at-archive-scale`,
`test_one_failure_one_line.py`).

- `recipes-run.journey.finish-summary` — **[OK]** (#5577) when a run ends the project shows the
  summary once, in words: pages read, names by kind, dates, documents proposed, failed pages with Read
  Again, skipped steps with their fix; a run whose steps had failed pages never reads a bare "Done". Built: the
  engine's summary lines (`RecipeRunSummary.lines`) on the run's Activity details and the project window's run
  strip ("Recipe run finished", "failed" or "stopped", never a bare finished; a summary the person closed stays
  closed across a relaunch); a run with failed pages ends "Done with failures", each cause once. Tests:
  fichero-server/tests/unit/recipes/test_run_summary_counts_6001.py,
  fichero-server/tests/unit/recipes/test_one_failure_one_line.py,
  fichero/Tests/Unit/general/Models/ProjectRunStripTests.swift,
  fichero/Tests/Unit/general/Models/RecipeRunVisibleTests.swift.

### 5. Resume: after a quit, a sleep, a crash, a Stop

**Exists.** A quit pauses every live run with a checkpoint and the next open resumes it
(`activity.run.quit-pauses`, `activity.durable.paused-stays-paused`,
`fichero-server/tests/unit/jobs/test_durable_5357.py`); when the engine dies mid-job the next open puts
every queued job back to waiting, "Interrupted; carries on", and takes it up from its checkpoint
(`activity.durable.dies-with-the-engine`, `jobs.resume`,
`fichero-server/tests/unit/jobs/test_a_job_that_dies_with_the_engine.py`); a recipe run that was stopped
or lost is started again and skips every step and page it finished
(`source.recipe.done-is-not-redone`, `fichero-server/tests/unit/recipes/test_start_stop_restart_resumes.py`,
`test_every_stage_resumes_after_a_stop_1134.py`); Stop on the run's row stops the run and its waiting
pages (`activity.recipe-run.stop-reaches-its-step`, `fichero-server/tests/unit/jobs/test_cancel_recipe_run_5609.py`).

- `recipes-run.journey.resume-after-quit` — **[OK]** (#5357; `activity.run.quit-pauses` owns it; pinned by
  `fichero-server/tests/unit/workflows/test_quit_pauses_runs_5357.py`, `fichero-server/tests/unit/workflows/test_quit_paused_runs_resume_5357.py`
  `test_launch_resumes_nothing__continue_resumes_only_the_chosen_runs_the_quit_paused`, and for no page twice
  `fichero-server/tests/unit/jobs/test_durable_5357.py`) a quit mid-run leaves the run paused with its
  checkpoint; the next open lists it paused and Resume carries on without a page done twice.
- `recipes-run.journey.resume-after-crash` — **[PARTIAL]** (#5357, #6203) a crash or kill mid-run: the
  recipe run itself carries on from its checkpoint on the next open (built, `activity.durable.dies-with-the-engine`);
  its step's run the stop cut off now says "Interrupted: the engine stopped at HH:MM, before this run finished; its
  recipe run carries on from its checkpoint" and offers no Read Again of its own, the recipe run reading the pages
  not done itself (`fichero-server/tests/unit/jobs/test_run_account_5555.py`, the resume-after-crash test). Left:
  the dead process's thumbnail claims (#6203, section 8 below). The step run resumed from its LangGraph checkpoint
  rather than ended is built since #6732 (below; `jobs.continue_after_quit`).
  *Seen in the dogfood (23:26Z):* the interrupted run resumed itself at once and fanned its 58 pages out
  again (ruling 2: resume at once, gently; `recipes-run.restart.resumes-at-once-gently`).
  **Since #6584 (owner 2026-11-13) the open starts nothing:** the run is paused, "Stopped when Fichero quit", and carries on
  when the person presses Continue (`activity.launch.nothing-starts-one-alert`). *Checked 2026-11-20 on real pages:* killed
  with 4 of 5 pages' lines found, the run came back paused, its step run ended "Interrupted … its recipe run carries on
  from its checkpoint", and Continue found lines on the 1 page left and went on to Read; a QUIT mid-step did the step
  twice (`recipes-run.restart.continue-adopts-the-paused-step`, section 14).
  *Was red on 2026-11-20:* the two restart tests pressed Retry on a row the open paused; both now press the launch
  alert's Continue (`/api/activity/stopped-at-quit/continue`) after `jobs.resume`: `test_start_stop_restart_resumes.py`
  (`test_lost_with_the_engine_then_resumed_skips_what_is_done_and_finishes`) and `test_every_stage_resumes_after_a_stop_1134.py`
  (`test_catalogue_lost_with_the_engine_then_resumed_describes_each_folder_once`); not run here.
  *Changed 2026-11-21 (#6732, owner: interrupted runs resume from the launch alert; replaces ruling 2's "at once"):* the
  open holds the recipe run and its step run paused, starts nothing, and the launch alert lists the recipe run once;
  its Continue lets the recipe's row go, and the recipe adopts the held step run (`awaiting`) and resumes it from its
  checkpoint, so the same run ends done and no page is read twice. A step run whose resume fails ends failed, and the
  recipe does not wait on it. *Test:* `fichero-server/tests/unit/recipes/test_held_recipe_continues_from_the_alert_6732.py`
  (`test_continue_on_a_held_recipe_resumes_its_step_run_and_the_recipe_goes_to_waiting`,
  `test_a_step_run_that_cannot_resume_is_failed_so_the_recipe_does_not_park_for_ever`),
  `fichero-server/tests/unit/recipes/test_every_stage_resumes_after_a_stop_1134.py`.
- `recipes-run.journey.run-again-on-what-was-missed` — **[PARTIAL]** (#6170; `source.recipe.run-again-on-what-was-missed` (P)
  owns it) after a restart, a crash or a Stop the recipe says what it did not finish and offers one action,
  Run again on what was missed, which runs only what is not done. *Built (engine):* a finished run's summary carries
  `missed` (each stage's pages not done, in words, a failed page included; the offer; the run's `folder_id`), and the
  action is plain Start on that `folder_id`, which reads only the missed pages
  (`fichero-server/tests/unit/recipes/test_step_rerun_on_folder.py`). *Built (app, compile owed):* the offer
  beside the ended run in Activity's summary and on the project's run strip, the engine's words as given, pressing it the
  project's own Start on that folder (`LibraryManager.runAgainOnMissed`; `RecipeRunVisibleTests`, `ProjectRunStripTests`);
  the folder's menu already has Run the Recipe on This Folder…, the same Start; and beside Start on the recipe's own
  setup page (Ready), the strip's offer (`RecipeReadyFields.missed(in:)`, `ProjectRunStripTests`). A run an import
  started offers running again on its pages alone (`missed.documents`, Start's `documents`), never Start on the whole
  project, from all three places.

## Reliability: the behaviours that make a run finish

Each line is one testable statement. The test named is the one that pins it, or the one to write (red
first). The "ceiling" and "band" figures are approved as proposals (ruling 1): #6076's measured table
replaces the Kraken figure before #6212 is coded.

### 6. The engine does not crash, and a 100-page run finishes

- `recipes-run.reliability.hundred-pages-finish` — **[GAP]** (#6212) a recipe run over 100 pages on a temp
  engine (`FICHERO_BASE_PATH` a fresh directory, never the owner's app database) ends done with no step
  failed outright, the engine process alive throughout and `/api/health` answering within 1 s at every
  sample; it is the M4 gate's load leg (#4634), marked slow and skipped on the Pro. Nothing today runs a
  whole recipe at that size: the owner's 20-page runs wedged three times (dogfood on a test box) and a Dev Local
  engine was SIGKILLed at 14.9 of 16 GB of swap (#6075). The load leg is written (skipped unless
  `FICHERO_LOAD_LEG_PAGES` names a folder of 100+ pages) and not yet run on the M4. Test: fichero-server/tests/perf/test_recipe_run_100_pages.py.
- `recipes-run.reliability.a-page-never-spins-silently` — **[PARTIAL]** (#6236) no page holds a step without a
  word: the names step (Extract Entities) gives each page a time limit (300 s; a page takes 1-4 s) for its model or
  spaCy call, and again for writing its names, checked between names so the writing really stops and holds no core or
  DB writer past it. Past it the page is left out of the step's summary with "names on page X took over 300 s;
  skipped, as spaCy (or the names model, or writing its names) did not finish in that time, so Run again on what was
  missed offers it", the log carries every thread's stack, the page is not noted done, and the step goes on to the
  next page; a step whose every page stalled fails in those words. And a new name costs about the same on page 87 as on
  page 1: the fuzzy match keeps each stored name's keys and skips a stored name its cheap bounds rule out (one name
  against 5000 stored entities: 0.31 s before, under 0.04 s now). Was: on the M4 106-page run (864293bd3) Extract
  Entities read pages 1-86 in 1-4 s each, then held one core at 100% for 20+ minutes on page 87, logging nothing; the
  spin was the names' writing against the grown entity table, which ran after the timed call. A new name's vector is
  written once, by its save, off the page's thread; it was also written a second time on the page's thread (a read,
  an embed and a LanceDB write per name), where the M4 rerun stalled on page 77 past the limit. A vector table's
  compaction also drops versions older than 5 minutes (it kept 7 days: 1906 versions for 940 entities). A page's names
  are written in one short transaction, and each name's vector is embedded once after it commits; it was two or three
  autocommitted saves and embeds per name (40 names against 400 stored: 744 ms a page before, 429 ms now), and a step is
  never one transaction (55k new rows in one ran an 8 GB Mac out of memory). A statement that runs over 10 s logs its
  SQL, its thread and every thread's stack. A new name compares against the stored names of its type, read as names
  only, and reads whole just the one it matches: it read every stored entity whole, mentions and all (40 names against
  3000 stored: 5.0 s a page before, 0.59 s now, the same names and proposals); the names read derive `aliases` as the
  entity's validator does (every name's text and romanized form), so an older row's romanized form still matches
  exactly (test_names_match_romanized_forms_6236.py). Left: that comparison is still one scan
  per new name, a spaCy call past the limit can't be stopped
  (one page's pipeline, under 0.1 s), and the other per-page steps have no such limit yet. Tests:
  fichero-server/tests/unit/workflows/test_names_page_never_spins_silently_6236.py,
  fichero-server/tests/unit/workflows/test_names_upsert_stays_flat_6236.py,
  fichero-server/tests/unit/workflows/test_names_vectors_off_the_page_6236.py,
  fichero-server/tests/unit/workflows/test_names_page_in_one_transaction_6236.py,
  fichero-server/tests/unit/db/test_slow_statement_watchdog_6236.py,
  fichero-server/tests/unit/db/test_db_batch_and_compaction.py.
- `recipes-run.engine.answers-while-a-run-goes` — **[PARTIAL]** (#6178, #6001) while a run goes, every
  Activity poll, the run's status and `/api/health` answer within 1 s and never hold the event loop:
  every database read of a poll runs on a worker thread, and a poll under a held writer answers with what
  it has rather than waiting. Ann's engine log shows 754 `loop_lag` warnings up to 16.9 s in
  `get_job_tree -> run_account -> execute_fetchone` and polls of 14 to 21 s; the dogfood engine's
  `/api/health` timed out for 9 minutes. `activity.summary.off-the-loop` (B) is the recipe summary's half.
  Built: the run status, the list of runs, Activity's recipe-run node and the gate reading read on a worker thread
  (the Activity list, job tree and run account already did, #5843, #5860, #6176). Built: the run status, the list of
  runs, Activity's list and Activity's job tree read what was committed (`Database.reading_committed`, the READ cursor
  of #4523, carried to the poll's worker threads; SQL reads and `query`/`get` reads alike, never a write), so under a
  held writer they answer at once with what they have (`test_the_run_status_answers_under_a_held_writer`,
  `test_activitys_job_tree_answers_under_a_held_writer`, `test_activitys_list_answers_under_a_held_writer`), for a
  queued run and for a RUNNING one (its step's child, the step run's record and log, its failed pages' names, what its
  page waits for, the queue rows, the timings and the list's parents read committed too; review b20). Left: the
  M4 run sampling `/api/health` within 1 s. Test: fichero-server/tests/unit/core/test_loop_lag_activity_polls.py.
- `recipes-run.engine.embedder-child-knows-its-model` — **[OK]** the search model's child registers a custom model
  (bge-m3) itself before loading it, since the seed it forks from never saw the engine's registration. A model this
  build cannot load (fastembed does not know it, onnxruntime says its file is missing or broken) is said once at error;
  the embed job waits with that sentence as its reason and comes back after an hour, and the load is not tried again
  sooner unless a download finishes. Any other load failure (out of memory, a lock, a child that died) backs off 120 s
  and the embed job comes back. Was: the Air logged 31,385 "not supported" lines in 3 h.
  Test: `fichero-server/tests/unit/db/test_embedder_child_knows_bge_m3.py`.
- `recipes-run.engine.poll-shared-within-one-loop` — **[OK]** the UDS and sharing servers run on separate event loops,
  so a poll shares an in-flight answer only with polls on its own loop. Was: 8 run-status polls answered 500 ("attached
  to a different loop"). Test: `fichero-server/tests/unit/core/test_single_flight_per_loop.py`.
- `recipes-run.engine.embedder-child-never-downloads` — **[PARTIAL]** (#6218) the search model's forked child never
  fetches the model: a model not in the cache is refused before any fork ("The search model is not downloaded yet"),
  the embed job (the import's, or Search's make-a-vector) waits and comes back while the app's download job fetches it
  in the engine, then embeds; the child always loads offline. Was: on the M4 run the forked child began fetching from
  the Hub, a LanceDB thread died with "Bad file descriptor" after the fork, make-a-vector failed 10 of 10 and the run
  ended failed. "In the cache" means every file the model loads from is in a snapshot (its ONNX file, the weights beside
  it, the tokenizer), not the folder: a partial folder a dead download left is not cached, so the app's download job
  completes it and the embed waits; a batch that meets a missing model waits as a whole instead of failing each page.
  Was (M4 rerun at 7337332c2): a partial bge-m3 folder passed the folder check, the child failed to load it offline, no
  download was queued and make-a-vector failed 10 of 10. The refusal holds under the tests' fake model load too.
  Unverified on the M4 (rerun owed on that partial folder). The child stops the LanceDB loop thread that lancedb's
  after-fork hook starts in it before it closes the engine's files (`engine.orphan-child-lets-go`), so no thread in it
  dies with "Bad file descriptor" (#6237). Was: on the M4 106-page run (864293bd3) the log showed "Exception in thread
  LanceDBBackgroundEventLoop -> selectors.select -> OSError: [Errno 9] Bad file descriptor" twice, as that loop's kqueue
  was among the files closed. The child never uses LanceDB; the engine writes the vectors.
  Tests: fichero-server/tests/unit/search/test_embedder_child_downloads_before_fork.py,
  fichero-server/tests/unit/db/test_embedder_cache_names.py,
  fichero-server/tests/unit/db/test_embedder_child_stops_lancedbs_loop_6237.py.
- `recipes-run.engine.open-migrations-serialised` — **[OK]** (#6220) opens of one library in one engine run their
  open-time migrations one at a time: a second open waits for the first, then finds every step done, so a fresh
  library records no migration failure; two embedding threads share one worker connection; an open inside an open of
  the same library on one thread goes through (the lock is re-entrant), never waits on itself. Was: on the M4 run two
  embedding threads each opened the worker connection at once and `migrate_document_table` rolled back on a catalog
  write-write conflict on idx_documents_parent_id. Test: fichero-server/tests/unit/db/test_open_migrations_serialised.py.
- `recipes-run.engine.fresh-library-opens-lean` — **[PARTIAL]** (#6221) a fresh library's open does not read back
  the tables it has just created from the models (no column read, no int widening on them), reads an existing table's
  columns once (not once to add and again to widen), and seeds its built-in link types, reading kinds, levels,
  prototypes and node classes one statement a kind. Was: POST /api/library made 617 statements (the query ratchet's
  best is 197); now 303. Left: the ratchet is still over its best, from ~50 more tables and 15 legacy migrations that
  also create tables; the owner decides between cutting the open further and a written baseline change. Test:
  fichero-server/tests/unit/db/test_fresh_library_open_statements_6221.py.
- `recipes-run.engine.empty-kraken-lines-are-named` — **[OK]** (#6219) a Kraken read of a page's working lines that
  came back empty on most or every line leaves each of those lines unread with the reason in words ("most lines came
  back empty: the reader may not suit this hand"), so the read step ends partial naming the page, the summary gives that
  reason and the next reader in the chain is offered. A few blank lines on a page that read stay 'no writing'. Was: on
  the M4 run 26 of 49 lines on one page came back empty, the step said done and the summary said no reader had answered
  for them. Test: fichero-server/tests/unit/recipes/test_empty_kraken_lines_are_named.py.
- `recipes-run.engine.local-call-judged-by-progress` — **[OK]** (#5537; `compute.memory.local-call-judged-by-progress`
  owns it; pinned by `fichero-server/tests/unit/jobs/test_local_no_progress_retry_5537.py`) a page whose
  local model stopped answering is read once more before it fails, with the model's output in the log;
  the run carries on past it.

- `recipes-run.engine.failure-in-words` — **[SUPERSEDED]** by `recipes-run.engine.failure-in-words-no-raw-text` — **[PARTIAL]** (#6212) a failing page or job says why in words, never the
  exception's text: a step whose body raises KeyError('x') reads "<kind> could not finish: ...". Built: a failed
  job's reason (`execution/jobs.failed_reason`) names a slip in Fichero's own code (KeyError, TypeError,
  AttributeError and the like) as "<kind in words> could not finish: an error in Fichero (KeyError: 'x')", keeps a
  failure's own words, and is never blank (`core/failure_text`); the names step's time limit and stalled-page lines
  above. Left: a workflow node's failure on its page row still carries the tool's own text.
  Test: fichero-server/tests/unit/execution/test_failure_in_words_6212.py.
- `recipes-run.engine.failure-in-words-no-raw-text` — **[PARTIAL]** (#6212, #6597) a failing page or job says why in
  words, and its row shows none of the exception's text: a slip in Fichero's own code (KeyError, TypeError and the like)
  reads as the same plain words whatever its message, at most eight words with no full stop, and its type and message are
  the row's detail for Copy Details (`activity.failure.no-raw-text-ever`); a failure's own words are kept, and the reason
  is never blank. Left: a workflow node's failure on its page row still carries the tool's own text.
  Test: fichero-server/tests/unit/execution/test_failure_in_words_6212.py.

### 7. Memory is bounded

- `recipes-run.memory.peak-ceiling-per-model-kind` — **[GAP]** (#6212, #6076, #4987) the engine tree's
  peak resident memory during a run stays under a ceiling per model kind in use: for Kraken the card's
  `memory_gb` plus 1.5 GB a page in flight (`kraken_runtime.page_fan_out`'s own constant); for a served
  MLX model its card's one memory number (`ai.where.one-memory-number`, `test_one_memory_number_5537.py`);
  for the embedder its measured size; a run that would pass the ceiling holds its next page and says so,
  never loads another model. Built: the run's account records `engine_peak_memory_bytes`
  (`workflows/run_account.py`, `throttle.peak_rss_bytes`) and the throttle's one decision
  (`throttle.decide`); not built: a ceiling the run is held to, and the measured figures (#6076 is the
  20-page measurement). The load leg records the engine tree's peak footprint (`load_leg_report.json`) and
  asserts no ceiling until the table exists. Test (to write, the ceiling): fichero-server/tests/perf/test_recipe_run_100_pages.py.
- `recipes-run.memory.flat-over-pages` — **[GAP]** (#6212, #5529) resident memory does not grow page over
  page: over a 100-page run the engine tree's RSS sampled on pages 80 to 100 is within 10% of pages 20 to
  40 (sampled every 2 s, `throttle.footprint_bytes`). The 2026-10-06 leak (8,418 compiled MPS graphs,
  18 GB in 25 minutes) is pinned at its seam by `fichero-server/tests/unit/jobs/test_engine_memory.py`;
  the whole-run assertion is written in the load leg and not yet run on the M4. Test: fichero-server/tests/perf/test_recipe_run_100_pages.py.
- `recipes-run.memory.duckdb-cap-applies` — **[OK]** (#6177) every open DuckDB instance runs under its
  share of the budget (10% of physical memory, never under 1 GiB; the engine's own app and global databases take a
  slice, 5% of the budget or twice their file, in 32 MiB steps, 64 MiB at least and an equal share at most; the
  libraries split the rest, 256 MiB at least; below 12 GB of memory each instance runs 2 threads,
  `fichero-server/tests/unit/core/test_duckdb_memory_budget.py::test_four_open_databases_on_16_gib_stay_within_the_budget`); a refused spill-directory switch
  ("Cannot switch temporary directory after the current one has been used") is logged once and never
  skips the cap. Was: `apply_memory_limit` set the spill directory first, the instance that had already
  spilled refused, the exception skipped the cap, and the instance ran at DuckDB's default of 80% of RAM
  (Ann's log: the warning 6,671 times); fixed in ef6ffa17e, the refusal now said at debug. Test:
  `fichero-server/tests/unit/core/test_duckdb_memory_budget.py::test_a_refused_spill_directory_does_not_stop_the_cap_from_applying`. Built (#8291): `core/duckdb_session.py` remembers the newest connections of one file, so a file reopened more than four times keeps its cap; test `fichero-server/tests/unit/core/test_duckdb_memory_budget.py::test_a_file_reopened_more_times_than_the_remembered_connections_stays_capped`.
- `recipes-run.memory.fits-a-small-mac-at-scale` — **[OK]** on an 8 GB Mac with four instances open, a library of about
  70,000 documents answers the document view, the Trash, the Start plan and a recipe's writes at once, with no
  out-of-memory and a median view under the test's bound. Those reads ask for the columns they use: the Trash reads the
  deleted rows and the folders above them, and the plan names its columns, so it reads no line boxes, with every step
  option on (a certainty bar, cloud over its cap) as well as without. The legacy canvas fields are copied once per library
  (a settings-row marker), so an open no longer parses every row's metadata; a row changed later shows through the canvas
  read's fallback. One press of Start reads the library's pages once and outside the writer gate, so the views go on; the
  setup, the jobs, the caps and the spending are read again inside the transaction just before the run is queued, so
  the spending check and the queuing stay one step. The pages and lines in that press's figures may be as old as the first
  plan plus any wait for the gate; a page arriving in that window is in the next plan's count. Two callers of the plan at once share one plan. The answer aims to arrive inside
  the app's 60 s request deadline: measured, not held by a test, 31 s for the whole library and 21 s for a box on a loaded
  M1 Pro. The tests bound memory and what is read, not time. Was: the Air (2026-10-30) at 256 MiB per instance and 8
  threads: 55 document views and two recipe starts answered 500, one page was lost. Unverified on the Air until a build
  with this runs there. Tests: `fichero-server/tests/unit/db/test_air_scale_memory.py`,
  `fichero-server/tests/unit/db/test_db_migrations_schema.py`,
  `fichero-server/tests/unit/recipes/test_start_plan_does_not_grow_with_pages.py`,
  `fichero-server/tests/unit/recipes/test_catalogue_reads_no_line_boxes.py`,
  `fichero-server/tests/unit/api/test_trash.py::test_a_trash_poll_reads_the_trash_and_the_folders_above_it_not_the_library`.
- `recipes-run.memory.no-onnx-telemetry-thread` — **[OK]** a process that starts with the engine has no onnxruntime
  telemetry thread: `fichero_server/__init__.py` sets `ORT_DISABLE_TELEMETRY` before anything can import onnxruntime,
  because `disable_telemetry_events()` leaves the worker running. Test:
  `fichero-server/tests/unit/core/test_onnx_telemetry_off.py`. **Built:** (#7197) the telemetry-thread count is a macOS-only check, skipped elsewhere with its reason.
- `recipes-run.memory.out-of-memory-says-so` — **[OK]** a request DuckDB cannot fit in its share answers 503 with
  `Retry-After: 5` and a sentence, never a 500 and a stack trace; the log says it once per route. Test:
  `fichero-server/tests/unit/api/test_out_of_memory_answers_503.py`.
- `recipes-run.memory.one-heavy-model` — **[OK]** (#6000, #6167; `activity.lane.small-mac-one-heavy-model` (B)
  and `designer.model.one-resident-local-model` (G) own it) on a Mac of 16 GB or less the model lane never
  keeps two heavy models loaded: before a Kraken load it stops the served MLX model and before a served
  model it frees Kraken, whatever the free-memory reading says; the run's row says which model it swapped
  for and why. Built: one heavy job at a time while memory is tight (`activity.throttle.one-heavy-when-memory-tight`,
  `fichero-server/tests/unit/jobs/test_one_heavy_when_memory_tight.py::test_two_heavy_lanes_run_one_job_between_them_while_memory_is_busy`), the idle release of Kraken after
  120 s and the embedder after 600 s (`activity.lane.idle-unload`), the memory hold freeing idle models
  (`fichero-server/tests/unit/jobs/test_memory_gate_frees_idle_models_6129.py::test_a_memory_hold_asks_for_the_idle_models_to_be_freed_on_the_next_claim`). The release of the served model
  before a Kraken load (`_stop_local_model_server`, since 2026-10-21) and of Kraken before a served model are pinned at the
  lane by `fichero-server/tests/unit/jobs/test_one_heavy_when_memory_tight.py::test_a_small_mac_frees_the_loaded_heavy_model_before_another_loads_whatever_memory_reads`
  and at the server by `fichero-server/tests/unit/api/test_served_model_released_for_kraken.py::test_stop_served_models_stops_the_engine_started_running_servers_only`.
- `recipes-run.memory.hold-when-paging` — **[PARTIAL]** (#6075; `activity.throttle.hold-when-swapping` (P)
  owns it) new heavy work is held, and Kraken reads one page at a time, while this Mac is paging NOW under
  memory pressure at warn or above (pageouts or swap grown by 64 MB within the last minute); static swap
  never holds. Built and pinned by `fichero-server/tests/unit/jobs/test_kraken_holds_under_swap_and_pressure_6075.py`;
  the popover's paging line is built (Swift unrun); left: the owner's check that the Test 13 run finishes on the 16 GB Mac.
- `recipes-run.memory.pages-at-once-bounded` — **[PARTIAL]** (#5931, #5929) the pages a step reads at once
  are the Mac's performance cores held down by memory, never below 1, gated at 2 until the exit-time MPS
  crash (#5929) closes; one for every automatic run and one whoever asked while the Mac is paging
  (`kraken_runtime.pages_at_once`, `PAGES_AT_ONCE_GATE_5929`, `source.read.pages-at-once-scales` (P),
  `fichero-server/tests/unit/jobs/test_kraken_page_gate_two_at_once.py`). *Seen in the dogfood:* a try of 5
  pages launched all 5 in the same millisecond and the engine peaked at 2.9 GB; whether the gate held them
  to 2 is not shown anywhere a person reads (ruling 3, the next line).
- `recipes-run.memory.gate-shown` — **[PARTIAL]** (#6217; ruling 3) the run's row says how many pages it
  reads at once in its grey line ("reading 2 pages at once"; "one page at a time: the Mac is paging";
  "one page at a time: resuming after a restart"), the figure and its reason served as fields of the run
  status from `kraken_runtime.pages_at_once` and the throttle's reason, never parsed from a sentence;
  the app renders them as sent; no setting. Built: the run status's `pages_at_once` and `pages_at_once_reason`
  (`kraken_runtime.pages_at_once_and_why`), in the contract; the project window's run strip words them on its line as
  sent ("reading 2 pages at once", "one page at a time: the Mac is paging"; `RecipeRunPagesAtOnce`, Swift compile owed).
  The Activity window's opened run says them in its grey line while it runs (`ActivityDetails.subheading`; Swift test
  `ActivityOpenedRunTests.pagesAtOnceOnTheOpenedRun`, compile owed). Test: fichero-server/tests/unit/recipes/test_run_says_pages_at_once.py.
- `recipes-run.memory.fan-out-does-not-decode-ahead` — **[OK]** (#5846; `activity.lane.same-model-pages-together` (P))
  a fan-out node hands the lane at most `pages_at_once` pages, and a page waiting for the lane holds no
  decoded image: 58 pages queued is 58 rows, not 58 bitmaps (58 × 32 MB RGB ≈ 1.9 GB before any model).
  The lane admits pages by the gate and a page's work reads its image only once admitted (the node hands a path,
  never a bitmap). Test: fichero-server/tests/unit/workflows/test_fan_out_decodes_only_admitted_pages_5846.py.
- `recipes-run.memory.threads-fill-the-cores` — **[PARTIAL]** (#6229) a page's torch threads are the performance cores
  given to the run divided by the pages the plan lets in at once (set once per plan, `activity.lane.torch-threads-set-once-per-plan`), served on the run status beside `pages_at_once` ("2 pages at
  once, 2 threads each"). Per the owner's ruling (2026-10-27): half the cores while the Mac is in use; the gate itself
  is sized from the machine once #5929 is fixed (`ui/activity-pane.md`). Built: `RecipeRunStatus.threads_each`
  is what the pages read on now, torch's one pool as the Kraken seam last set it (`kraken_runtime.threads_reading_now`),
  and null while no Kraken page is inside the gate (a step on another engine, or between pages; #6240). Left: the app's grey line says it
  (Swift). *Test:* `fichero-server/tests/unit/recipes/test_run_says_pages_at_once.py`.

### 8. A restart requeues unfinished work and releases every lane

- `recipes-run.restart.requeues-unfinished` — **[PARTIAL]** (#6203; `activity.lane.no-wait-on-a-job-that-will-not-run`
  is the file-exists half) after a kill and restart, every claim a dead process left (a thumbnail with no
  file, a page half-read, an embed) goes back to waiting within one claim cycle and runs; `Make thumbnails`
  reaches N of N and the thumbnails-first hold lifts. Today the recipe run and the import's pages do
  (`activity.durable.dies-with-the-engine`), but a thumbnail claim whose file does NOT exist is neither
  run nor released, so `activity.lane.thumbnails-first` held every Kraken, embed and spaCy job forever
  across three restarts (dogfood on a test box: 81 of 95 thumbnails, the 14 missing pages never made).
  Built: the reopen puts every claim no live thread runs back to waiting, and a running thumbnail row no thread runs is
  requeued by the next scan (`requeue_orphaned_first`), so the hold lifts. Left: the real kill-and-restart run on the M4
  that shows `Make thumbnails` reaching N of N. Tests: fichero-server/tests/unit/jobs/test_thumbnail_claims_requeued_after_crash.py,
  fichero-server/tests/unit/jobs/test_thumbnail_claims_requeued_6203.py
  (`test_a_running_claim_no_thread_runs_goes_back_to_waiting_without_a_reopen`, `test_the_scan_that_holds_heavy_work_requeues_the_claim_nobody_runs`).
  **SUPERSEDED in part (owner 2026-11-13 night, #6584):** the claims a dead process left go back to PAUSED ("Stopped when Fichero
  quit"), not to waiting, and run when the person says so in the launch alert (`ui/activity-pane.md`
  `activity.launch.nothing-starts-one-alert`, open question 3 on exempting the automatic kinds); the file-exists half and
  `requeue_orphaned_first` for a LIVE engine's orphaned claim stand.
- `recipes-run.restart.releases-lanes` — **[OK]** (#6213; `activity.durable.reopen-leaves-live-jobs` is
  the live half) a lane holder is a RUNNING row with a live worker thread of this engine; a row left
  running by a dead process holds no lane after the restart, so the next job of that kind in any project
  starts within one claim cycle. Test: fichero-server/tests/unit/jobs/test_lanes_released_per_project.py.
- `recipes-run.restart.resumes-at-once-gently` — **[PARTIAL]** (#6216, #6584; ruling 2) **the "by itself" half is superseded
  (owner 2026-11-13, #6584): the open pauses what was left and the person's Continue starts it; the gentle minute stands**
  (seen 2026-11-20: "Waiting: resuming after a restart: one page at a time for a minute" after Continue). As written: an interrupted run resumes
  by itself on the next open (nothing waits for a person), and for the first minute after an engine
  start every lane admits ONE page at a time whatever the gate would allow, so a Mac that has just
  recovered from paging or a kill is not thrown back into it; the grey line says "resuming after a
  restart: one page at a time for a minute"; a person who wants it stopped presses Stop. The minute starts when an open
  finds rows a dead engine left running (`jobs.resuming_gently`); an open with nothing interrupted is not gentle.
  Test: fichero-server/tests/unit/jobs/test_resume_gently_after_restart.py.
  *Changed 2026-11-21 (#6732, owner: interrupted runs resume from the launch alert):* "by itself" is withdrawn: the open
  holds the interrupted run paused and nothing runs until the person presses Continue in the launch alert
  (`activity.launch.nothing-starts-one-alert`). The gentle minute still starts at that open, so a Continue within it
  reads one page at a time.
- `recipes-run.restart.retry-reaches-a-kind-row` — **[OK]** (#6203) Retry on a kind row (`waiting:thumbnail`)
  requeues that kind's set-aside and dead claims for the project; today it answers 404 (the kind row is not
  a job id), so there was no way from Activity to restart the thumbnail work. Test:
  fichero-server/tests/unit/jobs/test_thumbnail_claims_requeued_after_crash.py.

### 9. One project never blocks another

- `recipes-run.isolation.one-project-never-blocks-another` — **[PARTIAL]** (#6213) the lanes are shared,
  the holds are not: a project whose rows are wedged (running with no worker) never holds the thumbnail,
  model or embed lane against another project; a fresh project's import makes its first thumbnail within
  a minute whatever another project's rows say. Dogfood on a test box 23:50Z: a fresh project sat at 0 of 20,
  "Waiting for the thumbnail lane: work in another project is running", on the wedged project's phantom
  rows. Built: an images-lane job running past `STUCK_IMAGE_JOB_SECONDS` (60 s) holds no slot, no one-heavy hold and no
  waiting row's reason, and the lane starts a thread beside it (at most `slots` more); its row stays running. The one-slot
  model lane tells stuck from slow: a job that has shown no progress (no words on its row) for `STUCK_MODEL_JOB_SECONDS`
  (60 s) lets the slot go, while one that still says how it goes, or a model call still waiting on its answer (#5938),
  keeps it. Silence counts only for a kind that says how it goes at every page or item (`says_per_item`: Check lines,
  Evaluate models, Compare the line finders); any other kind (Train a reader on this Mac, whose words come at an epoch's
  end) keeps the slot and the one-heavy hold however long it is silent, and is let go only by a dead claim, so no reader
  or Kraken page starts beside training (#6000); the trainer also tells the lane it is alive at every batch. Left: the
  M4 run with a wedged project beside a fresh one. ponytail: a handed-in model call that hangs keeps its slot for good,
  as before (no deadline on a live call); a deadline per call when one is seen to hang.
  Test: fichero-server/tests/unit/jobs/test_lanes_released_per_project.py.
- `recipes-run.isolation.release-never-refused-by-a-phantom` — **[OK]** (#6213) releasing a library
  refuses only for a run with a live thread of this engine, naming the run and its state; with every thread
  terminal it releases. dogfood on a test box: `fichero_library_release` answered 409 "1 workflow run(s) are going"
  with `list_threads` empty and every thread terminal. Test: fichero-server/tests/unit/jobs/test_lanes_released_per_project.py.

### 10. A run can be stopped, paused and resumed

- `recipes-run.control.stop` — **[OK]** (#5609; `activity.recipe-run.stop-reaches-its-step` owns it; pinned
  by `fichero-server/tests/unit/jobs/test_cancel_recipe_run_5609.py`) Stop on the run's row ends the run
  after its current unit, its waiting pages withdrawn, a page mid-read finishing and recorded; the row says
  who stopped it (`test_a_stopped_run_says_who_stopped_it.py`).
- `recipes-run.control.pause-and-resume` — **[PARTIAL]** (#5933; `activity.recipe-run.pause-reaches-its-step` (G)
  owns it) Pause on the run's row pauses the recipe at its next step and its step's run in flight, saying
  so; a paused step is waiting, never failed; Resume carries on from the checkpoint. Built, its 14 tests green on
  build/recipes-run (`fichero-server/tests/unit/recipes/test_recipe_pause_5933.py`); left: Pause and Resume on a real
  run on the M4.
- `recipes-run.control.start-again-redoes-nothing` — **[OK]** (#5390; `source.recipe.done-is-not-redone` owns
  it; pinned by `fichero-server/tests/unit/recipes/test_start_stop_restart_resumes.py` and
  `test_every_stage_resumes_after_a_stop_1134.py`) Start after a Stop or a crash skips every step and page
  it finished (lines not found again, lines not read again, pages not split again) and the run ends done.

### 11. Order of completion, and search once at the end

- `recipes-run.order.folders-then-pages-queued` — **[OK]** (#5849; `source.recipe.pages-in-finder-order` owns
  it; pinned by `fichero-server/tests/unit/recipes/test_pages_in_finder_order_5849.py::test_the_material_comes_in_natural_name_order`) a run queues and
  starts its pages folder by folder in sidebar order, pages in no folder first, each page in its natural
  name order. One exception, by design: a hosted reading step runs beside a local one when neither takes what the
  other gives (`_beside`, `recipes/runner.py`), so the two overlap, and the summary's timings count them as
  overlapping, not one after the other.
- `recipes-run.order.done-in-order-shown` — **[PARTIAL]** (#6186) with pages read side by side they finish out
  of order; the run's progress is shown as done-in-order: the first N consecutive pages done in sidebar
  order, so the page grid and the pages list read alphanumerically, a page finished ahead counted when
  the gap before it closes (a failed page closes its gap: it is settled and listed). Built: each stage's run
  account serves `pages_done_in_order` (`workflows/run_account.py`, in the contract); a stage's counts say
  "first N in order" while a page finished ahead of a gap (`ActivityDetails.countsWords`, Swift compile owed); the page
  grid's read (`GET /api/activity/jobs/{id}/pages`) serves the pages in sidebar order (`Database.unit_of_work_ids`), so
  the dots read in that order (fichero-server/tests/unit/api/test_run_page_states_5960.py). Test: fichero-server/tests/unit/recipes/test_pages_done_in_order_6186.py (`test_a_page_finished_ahead_waits_for_the_gap_before_it`).
- `recipes-run.order.search-entities-once-at-the-end` — **[OK]** (#6186; `activity.run.stages-before-search-do-not-embed`
  and `activity.lane.embed-after-reading` are its halves) for a recipe run, the search embedding and
  the names draft run ONCE after the last reading step of the batch, in batches of 64, and Activity says
  "Search and names run once at the end"; they never compete with the readers for the model lane.
  **Ruling 5:** a project with a started recipe queues NO per-page embed and NO names draft at import;
  the recipe does both once at the end of each batch; a project with no started recipe keeps today's
  import-time behaviour. Built: an import whose recipe run has a Search stage queues no embed, and one with a
  names stage no names draft (`runner.stages_the_run_takes`; thumbnails still queue; a refused run or a run
  without the stage keeps today's import); What runs by itself says "Search and names run once at the end of the
  recipe's reading"; Search's embed clears the page's pending (a run stopped before Search leaves its pages
  pending, and the next open embeds them, `db/manager.py`'s stranded pages); inside a run no stage before Search
  queues a page's embed (`test_stages_before_search_do_not_queue_embeds_6126.py`); background embeds wait for the
  reading and run off the heavy lane (`test_embed_after_reading.py`, `test_embed_off_the_reading_lane.py`).
  Test: fichero-server/tests/unit/recipes/test_embed_once_after_reading_6186.py.

### 12. Per-step timings are recorded

- `recipes-run.timing.per-step-recorded` — **[OK]** (#6215, #6178) the run's record carries, per step
  and per batch, started, ended, seconds, pages done and seconds a page (the median of its pages' own
  times), and the run's total; a page's time is its own, never the job's cumulative figure; the figures
  survive a restart; the summary names the slowest step in words. Built: each step of the run status
  (`GET /api/recipes/project/runs/{id}`, the list of runs) carries `timing` (started_at, ended_at, seconds,
  pages_done, seconds_per_page: the median of its pages' own times, each page's nodes added) and the run its
  `seconds`, all read from the rows (the jobs table, the workflow run's stored timeline), so a restart reads the
  same; the summary's last line is "Slowest step: <stage>: N s a page on M pages"; a file's time counts from its
  slot (c5bfcf65d); a page inside a document is timed as itself (its `page_id`), never under its parent's id (the
  86-page run on this Mac read "Read each line: 6832.3 s a page on 1 page", every page summed into one). Per batch: the run's checkpoint keeps each batch's job on its step (`batch_jobs`, by folder),
  so a step is timed from its first batch's start to its last's end, its pages' median over all of them, and lists
  each batch's own figures (`timing.batches`, each with its folder and job; was: the last batch only); the Activity
  tree's stage rows (`GET /api/activity/jobs/{id}`, one row a batch's job) carry the same `timing`. Tests:
  fichero-server/tests/unit/recipes/test_step_timings_recorded.py,
  fichero-server/tests/unit/recipes/test_recipe_batches_to_spec.py. Swift compile owed (new optional fields).
- `recipes-run.timing.cost-per-step` — **[OK]** (#6234) each step of the run status (`steps[].timing`) carries
  `cost_usd` beside its `seconds` and `seconds_per_page`: its model calls' dollars over all its batches, read from the
  step's job rows as the Activity tree rolls them up (`activity.jobs-are-a-tree`, `jobs.cost_under`); null unless every
  call under it is priced, and null for a step with no paid calls, so a local step says its time and a cloud step its
  money, never a bare "$0". The summary's last lines name the slowest step in seconds a page and the dearest in dollars
  ("Dearest step: <stage>: $N"). Per batch: the step's figure only (a batch's own cost is its row in the Activity
  tree). Test: fichero-server/tests/unit/recipes/test_step_timings_recorded.py (two priced calls carry their sum; one
  unpriced call makes it null; no calls, null). Swift compile owed (new optional field).
- `recipes-run.timing.slow-path-logged` — **[PARTIAL]** (#6236) what goes slow or grows over a long run says so in
  the engine log, one line once it passes its threshold, so a 100k-page grind is read from its log, not guessed at:
  a slow statement and transaction memory (section 6), a step's per-page time that climbs, a model loaded again, the
  engine's RSS that grows, and the spill size. Built: a step's per-page time climbing logs "per-page time climbing:
  <workflow> (<node>) now takes N s a page (median of its last 10), M s at its start" once the last ten pages' median
  passes three times the first ten's and is a second or more slower; one slow page is not a climb; the node then takes
  a new baseline; kept per node for the process, so a run in folder batches is one series. A model load (Kraken's
  segmenter and reader, the search embedder, a spaCy pipeline) logs "model-lane: loaded <model> in N s (load K in this
  engine)", and the first time a model is loaded again within 10 minutes of its last load, "model loaded again: ...:
  something let it go mid-run" at WARNING (past that it is an idle release and a fresh load). The engine's peak RSS
  logs "engine RSS reached N GiB, past P% of this Mac's M GiB" once for each of a quarter, a half and three quarters
  of its memory; a library's DuckDB spill past 1 GiB logs "DuckDB spilled N MiB to disk for <library>" once, again
  only after it fell back under (read off its temp folder: DuckDB's own table waits behind a running statement). The
  held old row versions (transaction memory) are read only while a statement is past the slow threshold: a
  duckdb_memory() read beside a writer made a CHECKPOINT fail ("other write transactions active", 184 of 300); with
  no slow statement, held versions that grow show as the spill and the climbing page time. Nothing the watchdog reads
  on its every-second tick touches a table (test_watchdog_never_fails_a_checkpoint_6236.py).
  Left: the real 100-page run read from these lines. Tests:
  fichero-server/tests/unit/activity/test_page_time_climbing_is_logged.py,
  fichero-server/tests/unit/core/test_model_load_logged.py,
  fichero-server/tests/unit/db/test_rss_and_spill_logged_6236.py,
  fichero-server/tests/unit/db/test_watchdog_never_fails_a_checkpoint_6236.py.
- `recipes-run.timing.watchdog-checks-stand-alone` — **[OK]** (#6236; 9bb7c0381) each of the watchdog's checks on
  its every-second tick runs on its own: one failing (a DuckDB error or any other) does not stop the others, and its
  warning names the check that failed, never another. *Test:*
  `fichero-server/tests/unit/db/test_watchdog_reads_held_versions_once_6236.py`.
- `recipes-run.engine.thumbnails-cheap-and-off-the-lane` — **[PARTIAL]** (#6193) a thumbnail of a 10.7 MP TIFF
  costs under 2 s with a reduced-size decode and a bounded peak, and thumbnails never take the model lane,
  so the thumbnails-first hold is short by construction (dogfood: 1.6 s a page alone, 60 to 120 s a page
  beside a Kraken fan-out). Built: the page is shrunk before it is turned upright (`db/storage.py`
  `_generate_image`), so the EXIF turn never copies the full-resolution image and a JPEG decodes reduced;
  thumbnails run on the images lane (`test_lanes_released_per_project.py`). Left: a reduced-size TIFF decode
  (Pillow decodes a TIFF whole) and the time beside a Kraken fan-out measured on the M4.
  Test: fichero-server/tests/unit/importers/test_thumbnail_cost_bounded_6193.py (`test_the_page_is_shrunk_before_it_is_turned`, `test_a_ten_megapixel_tiff_thumbnails_in_under_two_seconds`).

### 13. A step runs on a page only when what it needs is there (owner 2026-11-17, #6673)

The owner's run of 2026-11-17 (39 pages, Kraken lines, then reading, correcting, statements): Kraken did not
fail on its own, but the run still came apart. The engine log shows, in order:

1. `Transcribe (Kraken)` failed at once on every page: "The Kraken reader McCATMuS is not on this Mac yet".
   The start plan named the reader but did not fetch it before the step.
2. Kraken found lines on all 39 pages. Its polygonizer failed on one line on each of 3 pages
   (`TopologyException: side location conflict`); Kraken stores `None` for that line's polygon, and the
   line is dropped with nothing said.
3. Reading those lines (`read-a-line`, a cloud vision model) failed on 5 pages, and the page read failed on
   30 of 37, all with OpenRouter's HTTP 402 `in_flight_budget_exhausted` (#6671), shown as "quota/limit hit".
4. The later steps went on regardless. `tie-text-to-lines` did not run (no page reading). `correct` and
   `find-statements` ran on pages that had no reading, and the run read "Done with failures" with steps
   that finished on nothing.

The behaviours:

- `recipes-run.steps.models-fetched-before-the-step` — **[OK]** (#6673) every model a run's steps name (a
  Kraken segmenter or reader, a local vision model) is on this Mac before the first step that uses it starts:
  the run's first stage fetches what is missing, with its progress in the run's row. A fetch that fails does
  not end the run (`source.recipe.download-failure-waits`: other steps run): the steps that need that model wait,
  each page "waiting for <model> to download", with Retry on the download; never a step failing on every page with
  "not on this Mac yet". Tests: `fichero-server/tests/unit/recipes/test_models_fetched_before_the_step_6673.py`.
- `recipes-run.steps.a-page-waits-for-its-inputs` — **[OK]** (#6673) a step runs on a page only when every
  step it needs has finished on THAT page. A page the earlier step really lost is held, not passed on; a page it worked but whose check then failed is passed on, and the later
  steps run on it. A held page is reported by the later
  steps as "waiting for <step>" (never done, never failed for a cause that is not theirs).
  Pages that have their inputs go on: one page's failure never stops the others. Tests: `fichero-server/tests/unit/recipes/test_a_page_waits_for_its_inputs_6673.py`.
- `recipes-run.steps.a-failed-page-stops-only-that-page` — **[PARTIAL]** (#7334; built: a step that ends failed but has pages done, or already done, no longer blocks the steps after it, the failed pages are held and the others go on; a failed job's served failure carries the exception type and text its row kept; `test_a_page_waits_for_its_inputs_6673.py`, `test_failed_page_names_its_exception_7334.py`; left: a Read stage whose every page is already done shows Done in the Activity panel, the run ends "done, N pages need you" with Retry, the Log shows the type and text, and the panel says what the recipe lane is waiting for and when) a page that fails one stage stops only that page; the run ends done with the failed pages named and Retry on them.
- `recipes-run.steps.retry-flows-through` — **[OK]** (#6673) Retry on the run redoes only the failed pages
  of the earliest failed step, and each page that then succeeds flows on through every later step it was
  waiting for, in order; pages already done are not redone (`recipes-run.journey.run-again-on-what-was-missed`). Tests: `fichero-server/tests/unit/recipes/test_a_page_waits_for_its_inputs_6673.py`.
- `recipes-run.steps.no-empty-done` — **[OK]** (#6673) a step that had nothing to work on for a page (no
  lines to tie, no reading to correct) never counts the page as done; the summary gives each step's done,
  waiting and failed pages with the cause of each failure in words. Tests: `fichero-server/tests/unit/recipes/test_a_page_waits_for_its_inputs_6673.py`.
- `recipes-run.kraken.no-silent-line-loss` — **[PARTIAL]** (#6673) a line whose polygon Kraken cannot build keeps
  its baseline with a box drawn round it, so it is still read; the count of such lines is kept on the page's
  run and shown in the summary ("3 lines had no outline; boxed from their baselines"). No line Kraken found
  is dropped without a word. Tests: `fichero-server/tests/unit/llm/test_kraken_line_without_outline_is_boxed_6673.py`. Built: the line is boxed and read, and the count is on the page's call log and the geometry's `lines_without_outline` (`llm/kraken_runtime.py` `boxed_lines`, `_say_boxed`). Owed: the run's summary does not carry the count (`recipes/run_view.py` reads no call-log note).
- `recipes-run.kraken.line-cap-said` — **[OK]** (#6752) Kraken's line finder drops skeletons past 400 endpoints, so a
  dense page comes back with 181-202 lines whatever its height. A page that comes back with 180 or more lines says so on
  its call log ("202 lines found; Kraken stops at about 200 per page, so a dense page may have lost lines"). Tests:
  `fichero-server/tests/unit/llm/test_kraken_line_cap_is_said_6752.py`.
- `recipes-run.kraken.dense-pages-cut-first` — **[GAP]** (#6752) a dense page is cut into regions or tiles before its
  lines are found, so the cap is not reached; until then the note above is all there is.
- `recipes-run.kraken.reliability-measured` — **[GAP]** (#6673) Kraken's own reliability is measured, not
  assumed: a trial of 100 pages (the test corpora) on the M4 overnight, Kraken steps only, records per page
  the time, lines found, lines without an outline and any failure; the numbers go in this section.
- `recipes-run.memory.one-heavy-model-in-sequence` — **[OK]** (#6673) a run's stages go one heavy model at a time,
  in sequence, not all at once. Today the search embedder has a lane of its own so it runs BESIDE Kraken
  (`execution/jobs.py`, the "embed" lane), and when memory is tight the engine frees Kraken's resident models
  (`release_idle_models`) to make room, so on a Mac short of RAM a mid-stage embed pushes Kraken out and it reloads
  page after page. The rule: while a run's Kraken (or local-model) stage has pages queued, the embed lane takes no
  embed for that run's pages (they wait for the end, `recipes-run.order.search-once-at-the-end`), and Kraken's
  resident models are never released for an embed or a thumbnail while that stage has pages left. Other projects'
  embeds wait the same way on a Mac with 16 GB or less.
  Tests: `fichero-server/tests/unit/execution/test_one_heavy_model_in_sequence_6673.py`. Built: the embed lane waits while any Kraken page is in flight, on every Mac (the page gate names no library).
- `recipes-run.memory.recorded-per-step` — **[OK]** (#6673) each step of a run records the Mac's RAM, the engine's
  peak memory, swap used and the memory-pressure level while it ran, and model loads and unloads, in the run's
  record and in Save Logs for Support, so a run that failed on another person's Mac (2026-11-17: Ann's) can be read
  afterwards: "Kraken reloaded 31 times; swap 6 GB; memory pressure high".
  Tests: `fichero-server/tests/unit/recipes/test_memory_recorded_per_step_6673.py`. Built: each step's `memory` in the run's detail, and one `run step <name>:` line in engine.log, which Save Logs for Support carries.
- A provider's in-flight or rate limit pauses the run, never fails pages: `ai.where.one-retry-policy`, #6671. From
  2026-11-18 the same holds for every PAUSING kind of the one contract (`source/recipes-run.md` §1: no credit, a
  refused key, the network, memory past its hold, the project closed): the run pauses through the one path and asks, never
  fails pages for it (#6675, `runner.kinds.pause-or-fail-is-the-tables`); the recipe parks on the paused step and Continue
  takes it up from the first page not done (`runner.pause.continue-from-first-not-done`, #6569).
- `recipes-run.credit.out-of-credit-pauses-and-asks` — **[OK]** (owner 2026-11-18, #6675) when a provider is
  out of credit, or a credit limit (a key's or an account's spending cap) is reached, the run stops there and
  asks; it does not carry on and break things. Out of credit or at a limit means OpenRouter's HTTP 402
  "insufficient credits" or "credit limit", or the quota-exhausted answer of OpenAI, Anthropic or Google. It is
  not a rate limit and not the in-flight budget (#6671): those wait and resume by themselves and raise no
  dialogue.
  1. The whole run pauses at once: no further call to that provider, no step marked failed, no later step run
     on the missing output, nothing written that a retry would have to undo.
  2. The app shows one dialogue box: which provider, which key or account, out of credit or credit limit, the
     provider's own words, and what is paused (the run, the step, the pages done and the pages waiting). Its
     buttons are **Open provider page** (the provider's top-up or limits page), **Continue** (checks the provider
     again and resumes from the first page not done) and **Stop run**.
  3. One dialogue per provider per run, never one per page; the pause is also listed in Activity on the
     paused run.
  Tests: a 402 credit answer pauses the run (not fails it) and raises the one prompt; Continue resumes from the
  first page not done; the rate-limit path still resumes by itself. Tests:
  `fichero-server/tests/unit/workflows/test_credit_stop_6675.py`, `fichero/Tests/Unit/general/Models/CreditPausePromptTests.swift`.
  Built: `llm/retry.py` `_pause_the_run_for_credit`, `ProviderCreditStopError`, `ActivityStore.askAboutCredit`.
  Built (#7039): each of OpenRouter's, Anthropic's, OpenAI's, Google's and Mistral's own out-of-credit answer holds the run once;
  the held run's failure carries the provider's billing page (`failure.BILLING_URLS`, in its fix text) and offers a model on this Mac
  (`choose-model`, `open-settings` on the local models). Not built: a button that opens the billing link (the link is text in the
  fix; an `open-url` action would change the generated API schema), a choice limited to installed local models.
  Tests: `fichero-server/tests/unit/workflows/test_credit_alert_7039.py`.

### 14. Measured on real pages (review 2026-11-20): what a run says must match what it did

Thirteen public test-corpus pages (medieval Spanish and Old French manuscripts, JPEG, 0.5 to 3 MB) in three folders
of a fresh project, on a 16 GB Apple-silicon laptop that other work was loading at the time, engine driven
through the HTTP surface the CLI uses, Kraken's line finder and two Kraken readers, nothing sent anywhere. Eight
recipe runs: a whole-folder Start with a Pause and a Resume, a kill of the engine mid-step, a quit mid-step, a
Stop mid-step, the Read step run again on chosen pages and on two folders at once, and a reader swapped on the step.

What held: Pause landed in 2 to 5 s and Resume carried on in the same step run without finding a page's lines
twice; Stop landed inside 5 s and kept the 2 pages read; after a kill, Continue found lines on the 1 page not
done and nothing else; a second Start waited for the first in words; a page read by another reader counted as not
done for the new one; the reader Set Up picked read 4 pages at 2.4 to 3.6% character error against the
corpus's own transcriptions (published: 3.9%).

What the figures were, beside what the run said:

| Step (5 pages unless said) | Wall | Its page jobs, median | The run's `seconds_per_page` |
|---|---|---|---|
| Find lines | 44 s unpaused | 13.0 s | 11.2 (3 of the 5 pages counted, after a pause) |
| Read each line, reader A, small pages | 90 to 127 s | 22.6 s | 59.0 to 88.2 |
| Read each line, reader A, large two-column pages | 203 to 208 s | 22.6 s | 125.9 to 139.6 |
| Read each line, reader B (6 to 8% error) | 97 s | 5.3 s | 68.9 |
| Make vectors for search | 25 s, 44 s, 132 s, 394 s (3 pages) | 5.6 s | none recorded |

The behaviours this adds:

- `recipes-run.restart.continue-adopts-the-paused-step` — **[OK]** (#6584, → #6807) after a quit, the launch
  list names a recipe run ONCE: its step's run that the quit paused is part of it, never a second row, and the
  embeds the recipe will do at its end are not listed beside it; Continue resumes that step's run from its
  checkpoint and the recipe adopts it, as a person's Resume does (`_adopt_step_run`). Measured: the list held 5
  rows for one run (the recipe, its Find Lines run, 3 embeds); Continue on all of them resumed the paused Find
  Lines run AND the recipe started Find Lines again, so each of the 3 pages got two passes of lines (24+24,
  43+43, 39+39); the reader read one pass, and the run ended `done` saying "Read 0 of 3 pages · 106 lines have
  no reading", with no `missed` offer. Code: `execution/jobs.py` `stopped_at_quit`, `continue_after_quit`;
  `api/routes/system/activity.py` `list_stopped_at_quit`, `continue_after_quit` (adds the paused workflow runs);
  `recipes/runner.py` records the run a recipe waits on (`awaiting`) only in `_park`, a person's pause; a quit leaves none.
  *Built:* `fichero-server/tests/unit/recipes/test_continue_adopts_the_paused_step_6807.py`.
- `recipes-run.restart.run-row-counts-pages-after-restart` — **[PARTIAL]** (#6584, → #6807) after a restart the
  run's row and its live row keep the page count they had: measured, the run's row read "4 of 5" before the
  kill and "5 of 11" after Continue (every step run's total added up), the live row "0 of 0", and the run's step
  list said Find Lines `running` while the run was paused.
  *Built:* the step list ties the step to the run the quit paused and says `paused`, in the status and in Activity's tree (`fichero-server/tests/unit/recipes/test_continue_adopts_the_paused_step_6807.py`, `test_a_recipe_run_the_quit_stopped_names_its_paused_step_run_and_says_the_step_is_paused`). *Owed:* no test pins the run's row reading N of N pages after Continue (never the sum of its step runs' totals) or the live row's count.
- `recipes-run.order.embed-waits-for-kraken-never-fails` — **[OK]** (#6186, #6808;
  `fichero-server/tests/unit/execution/test_embed_waits_for_kraken.py`) a page's embed that meets
  Kraken reading waits and runs afterwards; it never ends failed. Measured before the fix: 6 of 22 `make-a-vector`
  jobs, each queued by a fresh reading of a page, ended `failed` with the row words "Something went wrong in Fichero"; the log
  says "Kraken is reading a page; the search model waits for it to finish". `llm/kraken_runtime.py`
  `release_for_the_embedder` raises `MemoryShortError` so the lane tries again later; the embed outcome now names it
  `memory_short` and `actions/page_text_cache.py` `_reembed` raises it again, which the lane turns into waiting.
- `recipes-run.timing.page-time-is-the-page-job` — **[OK]** (#6215, #6809;
  `fichero-server/tests/unit/recipes/test_step_timings_across_a_pause.py`) a step's `seconds_per_page` is
  the median of its pages' own work, the time their jobs ran, not the time they stood in the fan-out waiting
  for the one model lane; the summary's "Slowest step" line uses the same figure. Measured before the fix: 59 to
  140 s a page said, 5.3 to 22.6 s a page done (the table above); five pages said to take 88.2 s each finished in
  127 s. Code: `recipes/run_view.py` `_timings` reads each step's page jobs from the jobs table
  (`execution/jobs.py` `work_under`) and sums a page's done jobs; the workflow timeline is no longer read.
- `recipes-run.timing.survives-pause-and-restart` — **[OK]** (#6215, #6809;
  `fichero-server/tests/unit/recipes/test_step_timings_across_a_pause.py`) a step's `pages_done`,
  `seconds` and the run's `seconds` cover the whole step across a Pause, a kill and a Continue: pages done before
  count, time paused or dead does not. A step's seconds is the union of its page jobs' run spans, the run's the
  union over its steps. Measured before the fix: Find Lines read "3 pages, 75.5 s" for 5 pages and 44 s of work
  around a 31 s pause; after a kill, "1 page, 22.1 s" for 5 pages; the run's `seconds` read 177.6 and 275.3
  against 208 and 317 s of running.
- `recipes-run.timing.every-step-timed` — **[OK]** (#6215, #6809;
  `fichero-server/tests/unit/recipes/test_step_timings_across_a_pause.py`) every step that ran carries `timing`,
  Leave Out and Make vectors for search included, and the row says its pages while it runs. Measured: Search took
  25 to 394 s with no `timing` and the row words "Running step make-a-vector: 0 of 1 folder done" throughout
  (a step id, which `recipes-run.journey.progress-in-words` forbids, #6091). Code: Search is timed by its embed
  jobs (`embed_jobs` on the step) and `recipes/runner.py` `_run_embed` says "Making vectors for search: 2 of 3
  pages" on the run's row; Leave Out, which makes no job, keeps each run on the step (`spans`, from
  `recipes/leave_out.py` `run_step`) and `recipes/run_view.py` `_timings` times it from them.
- `recipes-run.timing.plan-says-time-from-measured-pages` — **[PARTIAL]** (#4951, #6052, → #6810) Start's plan says
  how long each step will take on these pages once this Mac has finished pages of that step's model
  (`estimate.runs[].seconds`, with its basis), and the run keeps that figure beside what it measured
  (`designer.run.predicted-then-measured`). Today the plan carries cost alone (`recipes/start.py`); the run says
  "about 2 min left" in its words only (`estimate_seconds_left` is null on the step's account). Measured: after 5
  pages read by the step's reader, `GET /api/recipes/routes` still said the time on this Mac was unknown:
  `recipes/routes.py` `default_models` passes the reader as the plan names it (`kraken-…`) and the job rows
  store it with its runtime (`kraken:kraken-…`), so `measured_seconds_per_page` finds no row.
  *Built:* the routes read a reader named without its runtime (`execution/jobs.py` `finished_seconds` matches `model` or
  `…:model`; `fichero-server/tests/unit/recipes/test_routes_for_the_volume.py`, `test_a_reader_named_without_its_runtime_finds_this_macs_measured_pages`).
  *Built:* Start's plan carries `estimate.runs[].seconds`, `seconds_basis` (`measured` or `unknown`) and `seconds_words` for each
  local step: this Mac's median seconds a page for the step's model times the pages, or null and `unknown` when the model has no
  finished page here (`recipes/routes.py` `measured_speeds`; `fichero-server/tests/unit/recipes/test_plan_says_time_6810.py`).
  *Left:* the plan gives no time for a cloud step or the Catalogue step, and the run does not keep the figure beside what it
  measured (`designer.run.predicted-then-measured`).
- `recipes-run.journey.run-one-step-on-a-folder-or-file` — **[PARTIAL]** (#7036) the historian picks one step of the
  recipe and runs only that step on the selected folder or on one file; the steps before it are not run again (what they
  wrote is what the step reads) and Activity shows the run as that one step. *Built (engine):* Start with `steps` and
  `folder_id` or `documents` runs only those steps on those pages
  (`fichero-server/tests/unit/recipes/test_run_one_step_on_a_folder_or_a_file_7036.py`; a step the recipe lacks is refused
  in words). *Built (app, compile owed):* "Run a Step Again on This Folder" and "Run a Step Again on the Selection" in the
  folder and file context menus send that Start (`RunRecipeOnFolderMenuItem`, `RunStepAgainOnSelectionMenu`). *Not built:*
  a control in the recipe's own step row in Set Up. *Built (#7087, Swift uncompiled):* the menu is named Run Step ▸ and acts
  on exactly what is selected, a folder meaning its pages: in the Items list the pages come from the pane's own rows as well
  as the sidebar's loaded ones, and an outline row counts as its document; the sidebar's folder and page rows carry it
  (`RecipeFolderScope.runStepTargets`, `knownDocuments`; `RedoScopeTests`). *Also not built:* each step's model and Choose
  Model… in the menu; the menu in the Source, the Reader, the segment editor and the menu bar; a key to run the last step
  again; Activity naming how many items a run covers.
- `recipes-run.journey.start-on-pages-answers-for-those-pages` — **[OK]** (#6744, #6170, → #6811) a Start on
  chosen pages (`documents`) answers with those pages' counts and the run's steps carry those pages' notes.
  Measured: a Start on 4 pages answered `pages: 10` and "runs again on all 10 pages"; while it read 3 pages its
  step's note said "already done on all 10 pages; nothing to run". `api/routes/system/recipes.py`
  `_action_start` plans the whole project (`_start_plan(db, params.folder_id, …)`) and hands the pages to
  `runner.enqueue` alone.
  *Built:* Start on `documents` plans over those pages (`fichero-server/tests/unit/recipes/test_start_on_chosen_pages.py`).
- `recipes-run.journey.stopped-redo-says-what-it-left` — **[OK]** (#6170, → #6811) a run that ran a step
  AGAIN and was stopped counts its own work: the summary says how many pages this run read again, and `missed`
  names the pages it did not reach, with an offer that reads them again. Measured: stopped after 2 of 4 pages,
  the summary said "Read 4 of 4 pages" (the older readings counted), `missed.words` "1 page not done" (2 were
  not), `missed.documents` all 4 pages, and the offer is a plain Start, which finds every page done and reads
  nothing.
  *Built:* a redo's summary counts its own pages and `missed` carries `documents` and `redo` (`fichero-server/tests/unit/recipes/test_start_on_chosen_pages.py`).
- `recipes-run.journey.start-with-nothing-to-run-is-refused` — **[OK]** (#6744, → #6811) a Start whose plan
  has nothing to run is refused in one sentence (the plan's own "already done on all N pages; nothing to run"),
  as the route's contract says; it queues no run. Measured: a Start on the Read step alone, all pages read,
  answered 200 and listed a run that ended `done` in 0.1 s.
  *Built:* a Start with nothing to run answers 422 and queues no run; a redo is not refused (`fichero-server/tests/unit/recipes/test_start_on_chosen_pages.py`).
- `recipes-run.control.waiting-names-the-run-in-words` — **[OK]** (#6091, → #6811) a run that waits for
  another says which in a person's words (its folder or its start time). Measured: "Waiting for the recipe
  run <the run's id> to finish: recipe runs go one at a time".
  *Built:* the waiting words name the run by folder or start time (`recipes/runner.py` `_run_in_words`; `fichero-server/tests/unit/recipes/test_a_step_with_no_job_does_not_borrow_a_download_2026_10_20.py`, `test_a_run_still_waiting_says_what_it_waits_for`, `test_a_run_waiting_for_a_folders_run_names_the_folder`).
- `recipes-run.engine.runs-list-answers-while-a-run-goes` — **[PARTIAL]** (#6178, → #6812) the list of runs and one
  run's status answer inside a second while a run reads. Measured over 20 polls during a 5-page reading, 7 runs
  in the project: `GET /api/recipes/project/runs` median 1.3 s, a tenth of them 14 s or more, the worst 20.2 s;
  `GET /api/activity/jobs` 0.13 s, 0.39 s at worst; the engine logged "slow poll recipes.recipe_runs" up to
  20,153 ms. `recipes/run_view.py` `_timings` reads every run's stored timeline on every poll. Seen with it,
  once: the loop held 14.1 s by `get_document` waiting for the transaction gate on the loop
  (`api/routes/document/documents.py`), and once 30 s or more while Kraken's models were let go for the embedder
  (`release_resident_models`, the collection).
  *Built:* an ended run's timeline is read once and cached (`recipes/run_view.py` `_ENDED_TIMINGS`; `fichero-server/tests/unit/recipes/test_runs_list_stays_fast.py`). *Not built:* `get_document` off the loop.
- `recipes-run.engine.quits-when-asked` — **[OK]** (#5357, → #6813) the engine ends within 10 s of a
  terminate signal whatever it holds. Measured: once in 6 s mid-step ("2 job thread(s) still finishing"), and once
  not at all after 45 s, idle after a run, with a forked child of 1.6 GB still there; both had to be killed.
  *Built:* teardown arms a 10 s deadline that kills children and exits 70 (`api/main.py` `_arm_quit_deadline`; `fichero-server/tests/unit/api/test_engine_quits_when_asked_6813.py`).
- `recipes-run.engine.not-sure-does-not-starve-the-import` — **[PARTIAL]** (#6078, #6193, → #6814) Set Up's "Not
  sure" (the language worked out from three pages by a quick read, `recipes/language_guess.py`) answers in
  seconds, or is a job with a row and words, and the import's thumbnails go on beside it. Measured: the assemble
  call took 169 s with nothing shown; the 10 thumbnails queued at the same moment took 107 s each for the first
  two and 3 min 13 s in all (1.2 to 5 s each later), and Activity warned "Processing imported pages stalled at 0
  of 10" (`importers/derivatives.py`, no completion in 60 s). The guess itself was right.
  *Built:* the quick read works on a 1600 px picture and gives up after 20 s a page (`recipes/language_guess.py` `_quick_read`; `fichero-server/tests/unit/recipes/test_not_sure_guess_is_bounded.py`). *Not built:* the guess as a job row with words.

Left by the review and the 2026-11-19 runner measure, filed by the audit of 2026-11-21:

- `recipes-run.memory.kraken-in-its-own-child` — **[PARTIAL]** (#6861; after #6860's figures) Kraken reads in a
  seed-forked child of the engine, as the search model does (`db/embed_process.py`), so its memory leaves when a run
  ends and a page that runs away (the line vectoriser is unbounded on a noisy page, kraken issue #765) is killed with its
  child, failing that page in words, never the engine. A smaller search model (fp16 or int8, up to 1 GB less) is the
  same issue's second half; it costs a re-embed of every library, so it waits for the owner's choice on #6861.
  Source: `docs/contributor_manual/reviews/2026-11-19-runner-measured.md`, issues 4 and 5.
  *Built:* the first half. With the engine's seed (`db/embed_process.start_seed`) and without `FICHERO_KRAKEN_IN_PROCESS=1`,
  `kraken_runtime`'s three raw reads run in a seed-forked child (`llm/kraken_child.py`), one page at a time per child; the
  engine imports no Kraken model. `release_resident_models` (idle, the embedder's load, another model's load) ends the
  children; a page past `kraken_child.PAGE_TIMEOUT_SECONDS` (10 min) kills its child and fails in words, and the next page
  starts a new child. A page's own error crosses back as itself, or as its words when the engine could not rebuild it
  (`kraken_child._sendable`), and the child stays. Without a seed (tests, a dev server without `main`) pages read in the
  engine as before. The child does
  not yet report its own peak memory to the guard. *Not built:* the smaller search model.
  Test: `fichero-server/tests/unit/llm/test_kraken_in_its_own_child.py`.
- `recipes-run.timing.search-step-measured-on-a-quiet-mac` — **[GAP]** (#6863) the Search step's time a page is
  measured on a Mac with nothing else running, so the figure belongs to the code and not the machine. Measured under
  load (section 14): 25 s for 5 pages on one run, then 132 s and 394 s for 5 and 3 pages, with the embedder's runtime
  still starting after minutes. Acceptance: the step's `timing` from three runs of the same 5 pages on a quiet Mac,
  written into section 14's table.
- `recipes-run.journey.reader-candidates-fit-the-script` — **[GAP]** (#6863) Set Up lists as reader candidates for a
  project only the readers for its script: a fresh Latin-script project on the review's Mac listed about 60, Hebrew,
  Arabic, Kuzushiji and a segmentation model among them (bug 5 of the 2026-11-19 report, still there on 2026-11-20).
- `recipes-run.control.paused-reads-one-word` — **[GAP]** (#6863) after a person's Pause the recipe run and its step's
  run say the same state. Today `runner-reliability.md` section 2 has the step settle `paused` while the recipe run
  reads `waiting`. Which of the two words both use is not ruled; the lane that owns the pause path proposes it.

### 15. Speed: the Mac's cores are used (owner, 2026-12-08; numbered 15 because 8 is taken)

A run is as fast as the Mac allows: every core busy, no model loaded twice, no page waiting for pages it does not
need. Baselines are the table at the end of this section; a cell there marked "not measured" is owed from
`scripts/soak_run.py --limit 30` and `scripts/runtime_matrix.py` on the iMac over the 30 public fixture pages, never
the owner's library. The one-heavy-model memory rule (section 7) stays for a Mac of 16 GB or less: batching pages through one model satisfies it. Above that, section 15 sizes to the machine (`recipes-run.speed.scales-to-the-machine`); the 6 to 8 pages of Kraken's behaviour is the 16 GB laptop's figure, not a cap.

- `recipes-run.speed.kraken-pages-at-once` — **[GAP]** (#7335, #7329) Kraken segments and reads 6 to 8 pages at once on one
  shared model, the count taken from the Mac's cores and free memory, lines batched through one forward pass by similar
  width across pages, line extraction and post-processing on a thread pool, one `torch.set_num_threads` split across the
  workers. On an 8-core Mac the engine tree sits at 500% CPU or more and pages a minute are at least 4 times the
  baseline. Baseline (owner's M1 Pro, 8 cores): 110% CPU, about 1 page a minute, 29 of 108 pages in the find-regions step;
  causes read in `kraken_runtime.py`: 1.5 GB a page in flight (`_PAGE_BYTES`), `_INFERENCE_LOCK`, `num_line_workers=0`,
  reader batch size 1, accelerator CPU. MPS for the segmenter and the reader is measured first and used only if faster.
  Test (to write): test_kraken_pages_at_once_7335 (N pages in flight on one model load,
  outputs equal to one at a time) and the soak's `runner.speed.kraken-cpu` row on the iMac.
- `recipes-run.speed.kraken-built-where-kraken-runs` — **[GAP]** (#7335; answers the question of 2026-12-14 from the
  kraken-batch-7335 step) the Kraken speed step (`recipes-run.speed.kraken-pages-at-once`, `recipes-run.speed.same-as-serial`,
  `recipes-run.speed.threads-for-cpu-work` for Kraken) is built on a Mac whose engine interpreter imports `kraken` and has the
  blla and reader models: the iMac, the measuring machine of this section. A worker that cannot import `kraken` stops with
  WAITING and changes nothing; it never stubs Kraken's forward pass to claim the step, because the landing rule below needs
  the same results as serial on the real fixture pages and pages a minute from `scripts/soak_run.py --limit 30` on the iMac.
  The step's tests import the real `kraken` and FAIL when it is missing, never skip. The pool after the network is the
  thread pool of `recipes-run.speed.threads-for-cpu-work` (cores minus one); the issue's "process pool" is read as that pool,
  and processes come in only by `recipes-run.speed.processes-only-if-threads-short`. Test (to write): the three tests the
  issue names: test_batched_equals_serial_7335 (3 fixture pages) and test_kraken_pages_at_once_7335 (one model load counted
  for a 3-page run), which need Kraken, and test_sizing_scales_with_the_machine_7335 (the batch shrinks under the memory
  signal, a fake machine, no Kraken).
- `recipes-run.speed.same-as-serial` — **[GAP]** (#7335, #7329, #7336) a batched, threaded or flowing run gives the same results as
  the serial path on the fixture pages: the segments, the readings and their order identical. It is the first of the three conditions
  of the landing rule below and is checked by every speed step before its speed is. Baseline: the serial path is the reference; no
  comparison exists. Test (to write): test_batched_equals_serial_7335 (the fixture pages through the batched path and through the
  serial one, compared segment by segment and reading by reading).
- `recipes-run.speed.gpu-first` — **[GAP]** (#7335, #7329) torch models (Kraken's segmenter and reader, YOLO through ultralytics
  `device=mps`) run on the GPU (MPS) when the Mac has one, with pages batched so the GPU is worth it; the CPU is only a fallback,
  and the reason for it is recorded on the run (no MPS, an op MPS lacks, memory). A Core ML export of YOLO for the Neural Engine is
  measured and used if it is faster. Baseline: MPS 11 s against CPU 13 s a page at batch 1 (measured 2026-10-03), so the batch
  size is the lever; the engine's Kraken accelerator defaults to CPU. The pages a minute and the GPU and CPU use before and after
  are in the baseline table at the end of this section. Test (to write): test_torch_models_use_mps_when_present_7335 (the device chosen and the
  fallback reason recorded, with a fake device) and the soak's GPU and CPU columns in the real app, not only the dev engine.
- `recipes-run.speed.threads-for-cpu-work` — **[GAP]** (#7335, #7329) parallel CPU work (line extraction, post-processing) runs on a
  thread pool of cores minus one, because torch, numpy, OpenCV and shapely release the GIL; this works inside the sandbox, which
  refuses multiprocessing. Baseline: `num_line_workers=0`, one core. Test (to write): test_cpu_work_runs_on_a_thread_pool_7335
  and the soak's CPU column in the real app.
- `recipes-run.speed.processes-only-if-threads-short` — **[GAP]** (#7335) worker processes are used only where threads measure
  short. The sandbox refuses multiprocessing because the semaphore names start with `/mp`; an app-group-prefixed `semprefix`
  (`process.current_process()._config["semprefix"]`, 31 characters at most) or workers that talk over pipes only may pass. In the
  shipped bundle `sys.executable` is the sandboxed stub and spawned children hang, so any child is the real Python with the
  inherit entitlement. Each path is tested in the real app. Test (to write): test_worker_processes_run_in_the_sandboxed_app_7335.
- `recipes-run.speed.scales-to-the-machine` — **[GAP]** (#7335, #7329, #7336) every size comes from the measured cores, GPU and free
  memory, with no fixed constant: the batch size from the GPU's memory, the thread pool from the performance cores, the pages in
  flight from free memory, and cloud requests in flight at the provider's limit. Above 16 GB the one-heavy-model rule does not
  apply and, when memory allows, several model copies or steps run at once, Kraken, YOLO, MLX and the embedder side by side
  (on an Ultra of 24 to 32 CPU cores, 60 to 80 GPU cores and 96 to 512 GB, the runner uses all of it). The same code scales down: on an 8 GB M1 it runs one
  model with a small batch picked from the measured free memory (likely 2 pages), the GPU still used and the threads still on,
  the app and the desktop staying responsive, slower than an Ultra and still faster than today. On 16 GB or less the sizing
  stays safe and the rule holds. Acceptance also includes a 30-page soak on the 8 GB M1 Air (runner m1air) with pages a minute
  before and after, with the app and the desktop responsive (the hitch probe of `recipes-run.speed.mac-stays-responsive`). Baseline: the sizes are constants today (`_PAGE_BYTES`, one page in flight on a 16 GB Mac
  with 4.5 GB free); no Ultra measured. Test (to write): test_sizing_scales_with_the_machine_7335 (a fake 32-core, 192 GB machine
  picks more pages, threads and models at once than an 8-core, 16 GB one, and an 8 GB machine stays at one heavy model in
  flight), then the soak on a big Mac.
- `recipes-run.speed.mac-stays-responsive` — **[GAP]** (#7329; owner, 2026-12-08: swap is allowed, lag is not) while a run uses the
  machine flat out the app and the desktop stay responsive: a main-thread hitch probe reads under 100 ms, and new heavy work is
  held only under heavy swap with lag. Baseline: not measured. Test (to write): test_main_thread_hitch_probe_during_a_run_7329 and the
  soak's probe column on the iMac and the 8 GB M1 Air.
- `recipes-run.speed.kraken-knobs-measured` — **[GAP]** (#7335) each Kraken knob is measured on the fixture pages, seconds a page and
  accuracy recorded in the baseline table at the end of this section, and set to the fastest value that keeps the readings equal or better: device
  `mps`; the recognition `batch_size`, with lines bucketed by width; the segmentation input size from the model's `hyper_params`
  (a big scan is not upscaled first); `no_legacy_polygons` (the faster polygon extractor); `num_line_workers` against the thread pool
  (`recipes-run.speed.threads-for-cpu-work`). Baseline: device CPU, reader batch size 1, `num_line_workers=0`; not measured per knob.
  Test (to write): test_kraken_knobs_keep_the_readings_7335.
- `recipes-run.speed.yolo-knobs-measured` — **[GAP]** (#7335) each YOLO knob is measured the same way and set to the fastest value that
  keeps accuracy: `device=mps`, `half=True`, `batch=N`, `imgsz` as small as keeps accuracy, the model size, and a Core ML export.
  Baseline: not measured. Test (to write): test_yolo_knobs_keep_the_detections_7335.
- `recipes-run.speed.calibrated-per-place` — **[GAP]** (#7335, #7329; owner, 2026-12-08: measured, not guessed) each place has its
  own settings, found by measurement. A Mac: MPS against CPU against Core ML and the Neural Engine (and MLX where a model has it),
  the sandbox rules (threads, no multiprocessing), unified memory. Hugging Face Jobs and a cluster: CUDA, larger batches, fp16 or
  bf16, worker processes allowed (no sandbox), Kraken `num_line_workers` above 0. On the first use of a model on a place, a short
  calibration runs a few fixture pages through each candidate device and batch size, records the time and peak memory, compares
  the results with the reference, and picks the fastest setting that gives the same results. The choice is saved per machine, model
  and Kraken version and run again when any of them changes. Activity and the run's record show the setting and why ("MPS,
  batch 6, 4.1 pages a minute"). It covers Kraken's segmenter, Kraken's reader, YOLO and the MLX readers, and it is where the
  knobs of `recipes-run.speed.kraken-knobs-measured` and `recipes-run.speed.yolo-knobs-measured` are chosen. Baseline: constants
  today; no calibration. Test (to write): test_calibration_picks_the_faster_candidate_7335 (a fake timer),
  test_calibration_rejects_a_candidate_whose_output_differs_7335, test_calibration_reuses_the_saved_choice_7335.
- `recipes-run.speed.pages-flow-between-stages` — **[GAP]** (#7329) a page starts a step as soon as the step it needs has
  finished on that page, and a page with its reading goes to the cloud steps (review, normalise, translate) in batches while Kraken
  reads the next pages, local and cloud work running at the same time: Find Lines on a page once its regions are done, a cloud review once its local read is done, the
  embedder on a page without waiting for Kraken on the others. The gap between two steps on a run is under 5 seconds
  while any page is ready. Baseline: step-major per batch (section 3), so each step waits for the step before on every
  page; idle gaps between stages not measured. Test (to write):
  test_pages_flow_between_stages_7329 (a page's second step starts before the
  last page's first step ends).
- `recipes-run.speed.model-loaded-once-per-run` — **[PARTIAL]** (#7329; one load a batch is built, `test_one_mlx_load_per_batch.py`)
  each heavy model stays loaded for the whole run, across stages, folders and steps, never loaded or unloaded per page or per step, released only when the run ends or memory truly needs it, and the loads of a run are counted at the loader (target: 1 a model); load time is under
  10% of the step's time. Baseline: 65 s of wall time for 8.7 s of work on one step (the owner's run). Test (to write):
  test_one_model_load_per_run_7329.
- `recipes-run.speed.cloud-in-flight` — **[PARTIAL]** (#7336; built: default 8 per provider, the network lane 8 wide, a 429 or 529 halves the cap once per 2 s and answers raise it again; `test_cloud_in_flight_7336.py`; left: measured pages a minute on a real provider) a cloud step has 8 pages in flight per provider by default, adjusted to
  the provider's limits; on a 429 or 529 it backs off with jitter and lowers the number in flight, then raises it again;
  results are written in page order and a failed page fails only itself. Baseline: one page at a time, 19.7 s a page,
  about 12.8k tokens a page, 92 pages in about 30 minutes. Cloud review is at least 5 times faster at the same or lower
  cost. Test (to write): test_cloud_in_flight_7336 (8 requests in flight against a fake
  provider; a 429 lowers the number and every page still finishes).
- `recipes-run.speed.cloud-prompt-cached` — **[PARTIAL]** (#7336; built: the shared instructions open every page's prompt and `vision` marks them `cache_control` for Anthropic and OpenRouter, `test_cloud_prompt_cache_marker_7336.py`; left: Cost shows the cached tokens' saving for a run measured on a real provider) the instructions, glossary and examples shared by every page are
  sent as a cacheable prefix (Anthropic `cache_control`; OpenRouter passes it through; Gemini's implicit caching keeps the
  prefix first), and the cached tokens and their saving show in Cost. Baseline: the same instructions are resent on every
  page, nothing cached. Test: test_cloud_prompt_cache_marker_7336 (the marker is
  on the shared prefix, never on the page's own part).
- `recipes-run.speed.one-call-many-outputs` — **[PARTIAL]** (#7336; built: on a cloud model the levels of Normalise and Translate are read in one request per page returning JSON keyed by level, each level's run taking its own, a missing key fails that page, `test_one_call_four_outputs_7336.py`; left: several short pages or lines packed to a request up to a token budget) the four Normalise and Translate outputs (expanded, regularised,
  modernised, English) come from one request per page, or per few pages, returning all four as structured fields; short
  pages and line-level jobs are packed several to a request up to a token budget. Baseline: four steps, each reading all
  92 pages. Test: test_one_call_four_outputs_7336.
- `recipes-run.speed.cloud-batch-api` — **[PARTIAL]** (#7336; built: a step setting `cheaper_later` sends its runs to the provider's batch at any size, Normalise and Translate included, `test_cloud_batch_api_7336.py`; left: Activity's waiting-on-the-provider row and the cap counting the batch price for these runs, not checked) a run may choose the provider's batch API (Anthropic Message
  Batches, OpenAI Batch, about half the price, results within hours) as "cheaper, later" (a step set to "faster, now", `faster_now`, is never batched by the automatic page threshold; #8214); Activity shows the step as waiting
  on the provider, and the cap counts the batch price. Baseline: no batch path. Test:
  test_cloud_batch_api_7336.
- `recipes-run.speed.reruns-only-what-changed` — **[PARTIAL]** (#7329 until its own issue is filed; built: Tie Text to Lines is in `KNOWS_DONE`, a page whose best reading is already tied to its working lines is done, `test_tie_text_skips_unchanged_pages`; left: the embedder's wait on Kraken) Tie Text to Lines runs only on pages whose lines or text
  changed, and the embedder does not wait for Kraken on other pages. Baseline: Tie Text to Lines re-runs every page; its
  time a page is not measured. Test (to write): test_tie_text_skips_unchanged_pages.
- `recipes-run.speed.activity-window-cheap` — **[GAP]** (#7329) the Activity window takes under 2% of a core while a run updates,
  with updates coalesced to one a second and no full table reload. Baseline: the app at 68% of a core while showing Activity
  (the owner's M1 Pro). Test (to write): a Swift test that 100 updates in one second redraw once, and the soak's
  `runner.speed.activity-cpu` row from the app's CPU, measured on the iMac.
- `recipes-run.speed.progress-counts-done-work` — **[GAP]** (#7334) a step's count rises as its pages finish, never "0 of N" while
  pages are done, and a failure carries its detail in words (`run.fail.kinds-table`). Baseline: 0 of N shown while work was
  done, failures with no detail (the owner's run). Test (to write):
  test_progress_counts_done_work_7334.
- `recipes-run.speed.perf-record` — **[GAP]** (#7329; owner, 2026-12-08: the logs the manager reads to improve Fichero) every run writes a
  structured perf record per step and per page, kept with the run: seconds, CPU and GPU %, memory and swap, model loads, the device and
  batch setting and why it was chosen, tokens in, out and cached, USD, and each wait with its cause. The inspector of the selected
  Activity row shows it (`activity-pane.md`), Save Logs for Support exports it, and it is read over MCP (`fichero_recipes_run_perf`, or
  the run summary of `fichero_recipes_run_status`). The goal machine is a Mac Ultra: the record shows whether it is used flat out
  (cores and GPU busy, no wait with no cause). Baseline: memory per step and one `run step <name>:` line exist (section 7); no per-page
  record, no GPU, token, wait or cause columns, no MCP read. Test (to write): test_run_perf_record_has_every_column_7329 (a fake run
  writes one record per step and page with every column, the MCP read returns it, Save Logs carries it).

Baseline table (the owner's M1 Pro, 8 cores, plugged in, as reported in the issues named; a cell marked "not measured" is owed from
`scripts/soak_run.py --limit 30` and `scripts/runtime_matrix.py` on the iMac over the 30 public fixture pages, never the owner's
library; no cell is an estimate). The row's cells are replaced by measured ones in the commit that builds the behaviour:

| Slow spot | Step | Pages a minute | CPU of the engine tree | Idle gap between stages | Model loads | Load vs work | Peak RSS | Cloud: in flight, tokens a page, cached | Source |
|---|---|---|---|---|---|---|---|---|---|
| Kraken one page at a time | find regions | about 1 (29 of 108 pages) | 110% (one core of 8) | not measured | not measured | not measured | not measured | n/a | #7329, #7335 |
| The stage barrier | find lines after find regions | not measured | not measured | step-major per batch: waits for every page | not measured | n/a | n/a | n/a | `recipes-run.md` 3 |
| Model load per step or folder | one step | not measured | not measured | not measured | one a step or folder | 65 s wall time for 8.7 s of work | not measured | n/a | #7329 |
| Cloud pages one at a time | review | about 3 (19.7 s a page; 92 pages in about 30 min) | n/a | n/a | n/a | n/a | n/a | 1 in flight, about 12.8k tokens, 0 cached | #7336 |
| Four outputs, four steps | normalise and translate | each step reads all 92 pages | n/a | n/a | n/a | n/a | n/a | 4 reads of each page | #7336 |
| Tie Text to Lines re-runs every page; embedding waits on Kraken | tie text, make a vector | not measured | not measured | not measured | not measured | not measured | not measured | n/a | to file |
| Activity window | the app, not the engine | n/a | the app at 68% of one core while Activity shows | n/a | n/a | n/a | n/a | n/a | #7329 |
| Progress and failures | every step | shows 0 of N while pages are done | n/a | n/a | n/a | n/a | n/a | n/a | #7334 |

Owed: the iMac run of `python scripts/soak_run.py <fixture folder> --limit 30` and `python scripts/runtime_matrix.py`, per step the columns
above; an issue for the Tie Text to Lines and embed-wait row, filed by `fichero-builder-imac[bot]` with the label `filed-by-claude`
(a worker has no GitHub token).

Each behaviour's baseline cell in the table above is replaced by a measured one in the commit that
builds it; no step flips to [OK] without the target met on the iMac's 30 fixture pages.
The order for all runner speed work is spec, diagnose, test, fix (owner, 2026-12-08): the behaviours are written here and in
`runner-reliability.md` D first; where the cause is not known it is diagnosed with measurements (`scripts/soak_run.py`,
`scripts/runtime_matrix.py`, py-spy or the torch profiler on a real run) and the evidence is recorded in the behaviour's line; each
later step writes the behaviour's test first and shows it failing at the base, then fixes until it passes, and its commit names the
behaviour id it closes. No fix lands without its spec line and its test.

A speed step lands only when all three hold, and its commit message shows them (owner, 2026-12-08): (1) the same results
as the serial path on the fixture pages, segments, readings and order identical (`recipes-run.speed.same-as-serial`); (2) `scripts/soak_run.py` on 30 pages with
no page lost or done twice, no failure, memory flat, and the app and the desktop responsive (the main-thread hitch probe under 100 ms); (3) pages a minute at the target. Faster but wrong, or right
but not faster, is not done.

### 16. A run says the step's name, and Translate runs as its own step (design review 2026-12-10; DRAFT until the owner rules)

The names are generated when the recipe is assembled and written into it (`processing-model.md`, section F); when a
page is done is its section E. This section is
the run's half of `recipe-designer.md`'s "The names a person sees" and section 6b (asked for by the owner on
2026-12-10, paraphrased: the same step has different names from one screen to the next, and no translation
workflow was designed). Read from the code at a6114b99b2. Nothing below is built.

- `recipes-run.names.every-run-answer-carries-the-step-name` — **[BROKEN]** (#6212, #6052) what a run's answers name a
  step by today is the shipped workflow: Start's plan (`workflow` on each card), `redo_steps[].name`, the stored
  run's `workflow_name`, the job tree's step row and the estimate's rows all read "Transcribe (Kraken)",
  "Modernización (Spanish)" or "Extract Entities", and a run's status steps carry no name at all, so the failure of a
  step is named by its workflow. Proposed: each of those answers carries `name`, the step's one name
  (`designer.names.one-name-per-step`), and for a run per target the target's
  (`designer.names.a-run-per-target-is-named-by-its-target`); the workflow's name stays beside it in a field named
  `workflow`, for the detail views. Acceptance: a run of Read, Modernise and Find Names on three pages answers
  `name` "Read Each Line", "Modernise" and "Find Names" in the plan, `redo_steps`, the status and the job tree.
  *Tests (to write):* `test_a_runs_answers_carry_the_step_name` in fichero-server/tests/unit/recipes/.
- `recipes-run.names.sentences-say-the-step-in-words` — **[BROKEN]** (#6212, #5685) three sentences name a step by an id.
  The line that says what is running has words for eleven jobs and says "Running translate-transliterate-normalise
  with <model>" for the others (`runner.doing_words`); "did not run" and "Running step …" sentences list step ids;
  Up Next lists a run that translates as "Normalise" (its page is looked up without the run's `translation`).
  Proposed: every one of them says the step's name, and the running line is the name with "…" and the model
  ("Modernise… with <model>") for any job with no words of its own. Acceptance: no sentence a run serves holds a job
  id or a step id, and a translating run waits in Up Next as "Translate into English". *Tests (to write):*
  `test_a_runs_sentences_hold_no_step_id` in fichero-server/tests/unit/recipes/.
- `recipes-run.translate.runs-to-a-reading-in-a-recipe-run` — **[GAP]** (#6212, #6452) no test runs a translation
  through a recipe run: the run through every step asks Normalise for one level and no language, and the 6452 file
  pins the plan only. Proposed, with `designer.translate.is-its-own-step`: a recipe with Read and Translate (English)
  run on three pages with a stub model ends with each page holding one translation reading in English made from its
  reading, the step done, and the summary counting the pages translated. *Tests (to write):*
  `test_a_recipe_run_translates_to_a_reading` in fichero-server/tests/unit/recipes/.
- `recipes-run.translate.done-is-per-language-and-source` — **[BROKEN]** (#6212, #6452) a page counts as translated when
  it holds any `translation` artifact by the step's model (`recipes/done.py`), so after English is done a run asked
  for French skips every page, and a page whose reading was corrected since is never translated again. Proposed: a
  page is done for a language when it holds a translation reading in that language, by the step's model, made from
  the reading the step would read now. Acceptance: with English done, adding French runs every page for French and
  none for English; correcting one line of one page leaves that page, and no other, to run again. *Tests (to
  write):* `test_translate_done_is_per_language_and_source` in fichero-server/tests/unit/recipes/.
- `recipes-run.translate.out-of-date-is-said-and-never-paid-unasked` — **[GAP]** (#6212, #6069) a translation whose
  source reading changed is marked out of date on the page and in the run's summary ("4 pages have a translation
  older than their text"); Run again on what was missed includes them when the step's model is free on this Mac,
  and offers them with their cost when it is paid, as `segment-actions.rerun-never-pays-unasked` does for a line.
  Acceptance: after an edit on a page translated by a cloud model, nothing runs by itself and the summary offers the
  page with its price. *Tests (to write):* `test_an_out_of_date_translation_is_offered` in
  fichero-server/tests/unit/recipes/.

### 17. Remote runs on CPU as well as GPU (owner 2026-12-20, #8292; DRAFT until the owner rules)

The owner's direction, paraphrased: Fichero works on CPU as well as GPU. A research cluster's allocation gives
thousands of CPU core-hours, a Hugging Face CPU flavour costs cents an hour, and a `t4-small` GPU is $0.40 an hour.
Today the remote runner asks for a GPU: its device defaults to `cuda:0` (`remote_read/runner.py:218`), the Slurm read
asks for one GPU unless told otherwise (`remote_read/slurm.py:40`), and on a Hugging Face CPU flavour every page fails
(#8290, item 5). A CPU place is a place like any other: slower for some steps, free or nearly free, and often idle.

Which place a run goes to is not the person's question to answer. Fichero measures each place on a pilot and picks
inside the person's cost cap and deadline, by the same rule as the choice of a model
(`ai.choice.route.by-size-deadline-and-cap` in `ai/choosing-and-running-models.md`, #8278): the person need not
choose, sees why in one line, and can change it. The Models and Providers window shows the places and their measured
figures (`ui/models-and-compute-window.md`, section I).

| Step | CPU | GPU |
|---|---|---|
| Find lines with Kraken | yes | yes |
| Read with Kraken | yes | yes |
| Read with a small vision model | only where a pilot on that place measured it | yes, first |
| LoRA training | only where a pilot on that place measured it | yes, first |

- `recipes-run.remote.step-declares-its-devices` — **[GAP]** (#8292) every step that can run remotely declares what it
  can run on, as data on the step, by the table above: Kraken line finding and reading on CPU or GPU; small vision
  model reading and LoRA training GPU-first, CPU allowed for a place only when a pilot measured it there. A plan that
  places a step on a device it does not declare is refused before anything is sent, naming the step and the place.
  Acceptance: a Kraken read placed on a CPU flavour is accepted; a vision-model read placed on a CPU place with no
  measurement is refused with both named, and accepted once a measurement for that place exists. *Tests (to write):*
  `test_remote_step_declares_devices` in the engine's remote-read unit tests.
- `recipes-run.remote.runner-uses-the-device-it-finds` — **[GAP]** (#8292, #8290) the remote runner uses CUDA when the
  machine has it and the CPU when it does not, with no flag needed, and writes the device it used in the job's row
  ("on CPU, 8 cores" or "on GPU, T4"). A run on CPU is never a failure for being on CPU. Acceptance: a fake runner
  with no CUDA reads a 3-page package on CPU, lands 3 pages and its row says CPU; the same package with CUDA says GPU.
  *Tests (to write):* `test_runner_without_cuda_uses_cpu_and_lands_pages` in the engine's remote-read unit tests.
- `recipes-run.remote.pilot-measures-each-place` — **[GAP]** (#8292) before a run of more than 200 pages is placed,
  each place the person has that has no measurement for this step newer than 30 days reads a pilot of 20 of the run's
  pages: each Hugging Face CPU flavour and GPU flavour in use, and each cluster's CPU and GPU partitions. The pilot
  records pages an hour and cost per page for that step, place and device, with the date; pilot pages that landed are
  kept and not read again. Acceptance: with two fake places, the pilot leaves two measurements and the run that
  follows skips the 20 pages each already landed. *Tests (to write):* `test_pilot_measures_each_place_once` in the
  engine's remote-read unit tests.
- `recipes-run.remote.place-chosen-within-cap-and-deadline` — **[GAP]** (#8292, #8278) from the pilot's figures the
  engine picks the place: among the places whose estimate meets the deadline, the cheapest that fits the cost cap;
  with no deadline, the cheapest; when no place meets both, it says so and names the cheapest and the fastest. The
  pick is served with one line that states the pick and the alternative ("CPU cluster: free under your allocation,
  about 3 h for 2,000 pages; GPU: $1.20, 25 min"), and the person's change of place is kept for the run and can be
  undone. Acceptance: with fake measurements, a $0 cap and a deadline the CPU place meets, the CPU place is picked;
  with the same cap and a deadline it misses, the answer says no place meets both; with a $5 cap and a 1-hour
  deadline, the GPU place is picked. *Tests (to write):* `test_place_chooser_picks_cpu_at_zero_cap_else_gpu` in the
  engine's remote-read unit tests.
- `recipes-run.remote.cpu-partitions-are-first-class` — **[GAP]** (#8292) a cluster's CPU partitions are places of
  their own: the job asks for cores and memory per shard and no GPU, runs as an array job, and the cluster's row
  carries the allocation's remaining core-hours as the scheduler reports them. Acceptance: the Slurm script written
  for a CPU partition has no GPU request line and no `--nv`, and passes `--device cpu`; for a GPU partition it has
  both. *Tests (to write):* `test_slurm_script_for_cpu_partition_has_no_gpu_request` in the engine's remote-read
  unit tests.
- `recipes-run.remote.shards-sized-from-the-pilot` — **[GAP]** (#8292) a shard holds the pages the pilot says that
  place reads in 30 minutes, at least 1 and at most 500, so a CPU shard is smaller than a GPU shard of the same run
  and a failed shard costs at most half an hour. Acceptance: with pilots of 40 and 800 pages an hour, shards are 20
  and 400 pages. *Tests (to write):* `test_shards_sized_from_pilot_speed` in the engine's remote-read unit tests.

### 18. Two readers read; a third reviews only where they disagree (issue #8434)

- `recipes.two-readers-review-disagreements` — **[PARTIAL]** (#8434) a recipe that reads with two readers and
  reviews with a third does so end to end on PDF and image pages: the two readers each write their own reading of a
  page; the disagree step compares those stored readings and never re-reads a page; the review runs only on the lines
  where the two readings differ; a long page whose reader output is cut off is detected and continued, with the output
  limit derived from the page's length; resuming a paused job does not re-queue the steps it already finished.
  Acceptance: a run on one PDF page and one image page reaches the review, and the review step does not fail with
  `'NoneType' object has no attribute 'read'`. *Tests:* the engine's recipes unit tests for #8434 (node ids to be
  recorded here when they land); the Recipes window's app half is not yet built.
  Built note (#8434): item 2 is built: the disagreement route compares the stored readings, lists a line with fewer than two
  in `not_compared` with its reason, and calls no model; test: `fichero-server/tests/unit/api/test_where_the_readers_disagree_5665.py`
  `test_two_stored_readings_that_differ_on_one_line_are_the_only_disagreement_and_no_model_is_called`. Not built: item 1 (the PDF
  review failure, no traceback to reproduce it), item 3 (truncated page reads continued) and item 4 (resume re-queues), so the
  tag stays PARTIAL.

## Changes to existing behaviours

1. **Resume after a crash resumes in place.** `activity.durable.lease-not-fail` (P) and
   `compute.run.interrupted-on-start` describe a crashed workflow step flipped to failed and offered as a
   new run. This spec asks that the step resume from its checkpoint like a paused one
   (`recipes-run.journey.resume-after-crash`); the owning spec is edited on approval.
2. **The import's embed and NLP draft wait for the run.** `activity.lane.embed-after-reading` holds a
   background embed for the reading; this spec asks that a project with a started recipe queue its
   search and names once at the end of each batch (`recipes-run.order.search-entities-once-at-the-end`),
   so nothing is queued at import for a page the recipe will read.
3. **Thumbnails-first is bounded.** `activity.lane.thumbnails-first` (P) holds heavy work for a project's
   thumbnails; with `recipes-run.restart.requeues-unfinished` and `recipes-run.engine.thumbnails-cheap-and-off-the-lane`
   that hold is at most a minute after a restart and never a deadlock.
4. **A step's time a page is its job's time.** `recipes-run.timing.per-step-recorded` reads the median from the workflow
   timeline's file entries; section 14 measured those at three to six times the page's own job, so
   `recipes-run.timing.page-time-is-the-page-job` moves the figure to the job rows, and
   `recipes-run.timing.survives-pause-and-restart` makes it cover the whole step. The summary's "Slowest step" line follows.
5. **Continue after a quit is the recipe's Resume.** `activity.launch.nothing-starts-one-alert` lists and continues the
   recipe run and its paused step run as two rows; `recipes-run.restart.continue-adopts-the-paused-step` makes them one.

Not changed: the batch loop and its checkpoints (`source.recipe.batch-at-archive-scale`,
`source.recipe.batch-checkpoint`); the step-major order inside a batch; the one throttle rule
(`throttle.decide`); no setting is added for any of it.

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | the opened run renders the engine's stage words, done-in-order progress and timings as served; no rule in Swift | `fichero/Tests/Unit/general/Models/ActivityOpenedRunTests.swift` |
| Availability (Swift) | y | Start opens the run in Activity; Run the Recipe on This Folder… reachable | `fichero/Tests/Unit/general/Models/RecipeSetupStoreTests.swift` |
| Backend (pytest) | y | dead claims requeue and release lanes; one project never blocks another; a release refuses only a live run; the DuckDB cap applies; one heavy model; fan-out decodes only admitted pages; polls answer within 1 s; search and names once at the end; done-in-order; per-step timings; resume in place; pause | the unit files named per behaviour above (`fichero-server/tests/unit/jobs/`, `fichero-server/tests/unit/recipes/`, `fichero-server/tests/unit/core/`) |
| MCP | y | `fichero_recipes_start_project`, `fichero_recipes_run_status`, `fichero_activity_*` drive the load leg and read the timings | `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | y | the load leg starts and watches the run through the CLI, never curl | `fichero-cli/tests/` |
| Click-around (XCUITest, Mac) | n | Activity's own spec owns the window's UI test | — |
| iPhone (iOS) | n | — | — |
| iPad | n | — | — |
| Load (#4634) | y | a 100-page run on a temp engine finishes; peak RSS under the ceiling; flat over pages; the engine answers throughout | fichero-server/tests/perf/test_recipe_run_100_pages.py (the M4 gate's load leg, skipped on the Pro; the ceiling assertion waits on #6076) |

Hard-gate: the cross-surface invariant (the run's status, Activity's rows and the MCP tools are one
account of the same job rows) + the load leg green on the M4 before the spec is marked finished.

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | y | `docs/user_manual/guide/` "Running your recipe" (TBD; the facts are the behaviour lines above) |
| Contributor | developer docs | y | `docs/contributor_manual/architecture/` recipes and jobs + this spec |
| AI / agent | MCP tool description | y | `fichero-mcp/**` (`fichero_recipes_start_project`, `fichero_recipes_run_status`, `fichero_activity_retry_job`: what Retry on a kind row does) |
| Scripter | CLI `--help` | y | `fichero-cli/**` (start, status, stop, resume of a recipe run) |
| Reference | capability/endpoint reference | y | generated (`check_capability_reference_current`) |

## Preview harness

None of its own: the run is shown by Activity's opened run (`activity.window.open-a-run`), whose preview
renders from recorded served data. This spec adds to that recording a run with per-step timings and a
done-in-order progress, so the manual's screenshot shows both.

## Accessibility identifiers

Activity's (`ui/activity-pane.md`). This spec adds none.

## UX completeness

No new control: every behaviour is engine-side or shown through Activity's existing rows. The waiting
lines this spec names ("Search and names run once at the end", a swapped model's reason, the paging
line) are String Catalog keys of the engine's `why` text, passed through as sent.

## Rulings (the maintainer, 2026-10-26 night)

The spec is approved to build in the build order. The five questions put to the owner are ruled as
follows (paraphrased; each is a rule, not a proposal):

1. **The ceilings and the band** stand as proposals: Kraken's ceiling is the card's `memory_gb` plus
   1.5 GB a page in flight, the no-growth band is 10% between pages 20–40 and 80–100, the poll bound is
   1 s; #6076's measured table replaces the Kraken figure before #6212 is coded
   (`recipes-run.memory.peak-ceiling-per-model-kind`, `recipes-run.memory.flat-over-pages`).
2. **Resume at once after a crash, gently:** an interrupted run resumes by itself, one page at a time for
   the first minute after an engine start (`recipes-run.restart.resumes-at-once-gently`, #6216).
   **Superseded in its "by itself" half** (owner 2026-11-13, #6584; ruled again 2026-11-21): an interrupted run is
   held at open and offered in the launch alert; Continue there starts it, and the gentle first minute stands.
   *Replaced 2026-11-21 (#6732, owner):* an interrupted run is held at the open and resumes from the launch alert;
   only the gentle minute stands.
3. **Show the gate:** the run's grey line says how many pages read at once and why, from the engine, no
   setting (`recipes-run.memory.gate-shown`, #6217).
4. **Its own milestone:** the spec is APPROVED under `recipes-run`, created on approval; #6212, #6213,
   #6215, #6186, #6203, #5846 and #6193 moved to it, so the reliability work burns down apart from the
   designer's screens.
5. **Nothing per page at import for a started recipe:** a project with a started recipe queues no
   per-page embed and no names draft at import; the recipe does them once at the end of each batch
   (`recipes-run.order.search-entities-once-at-the-end`, #6186).

### A folder has its own recipe (owner 2026-12-21, #8351; DRAFT)

- `recipes.folder.own-recipe` **[GAP]** (#8351) — a folder can have its own recipe, or a variant of the project's (another reader, profile or languages), set in the folder's Info or in the Recipes window under "This Folder"; sub-folders and items inherit it unless they set their own. Inherit is a choice, as for language (#8350), and clears the override. Test (to write): test_folder_recipe_inherits_and_inherit_clears_override_8351.
- `recipes.folder.run-uses-each-items-recipe` **[GAP]** (#8351) — a run on a selection uses each item's effective recipe and says which ("3 folders, 2 recipes"). Test (to write): test_run_on_selection_uses_each_folders_recipe_8351: a project with two folders and two recipes.
- `recipes.folder.designer-proposes` **[GAP]** (#8351) — the Recipe Designer can propose a folder recipe from the folder's settings (languages, scripts, material) and its measured readers (the cards of #8342). Test (to write): test_designer_proposes_folder_recipe_from_settings_and_cards_8351.
- `recipes.folder.harness-set-recipe` **[GAP]** (#8351) — the corpus harness (#8335) gives each test set its folder recipe from `set.yaml`. Test (to write): test_harness_set_takes_its_folder_recipe_from_set_yaml_8351.
- Build steps it needs, in this order: the folder recipe field and its inheritance; the run's per-item choice and wording; the Info and Recipes window controls; the Designer proposal; the harness.

## Decisions

- 2026-12-20 owner (#8273 #8267): Every step is audited, and pages are split properly: a step audit and the page splitter. (moved from the master plan of 2026-11-28, §0.4 (2), #8514)
- 2026-12-20 owner (#8268 #8269 #8270): The PDF refusal and the setup and Start bugs are fixed. (moved from the master plan of 2026-11-28, §0.4 (3), #8514)
- 2026-12-08 owner: Tier 2 (recipes-run and activity) is worked beside tier 1 from 2026-12-08, not after it, so Alpha 1 (Find Regions, Find Lines and Read on 200 pages) can be met; tier 1 keeps its lanes; source-model stays in tier 1 and does not hold Alpha 1; tiers 3 to 7 keep the one-finished-before-the-next rule. (moved from the old build order, §Header, #8514)
- undated manager: recipes-run: speed first in its lane (pages flow, Kraken in batches on one model, cloud calls in flight; #7335, #7336, #7329, #7334); Run Step's list of steps (#7327) after audited-action-layer. (moved from the old build order, §In order, #8514)

## Open questions for the owner

None open.

## Recipes that run by themselves

> Was the spec `source/recipes-run-by-themselves`.

### Rulings (owner, 2026-12-10; paraphrased)

1. **Schedules and triggers stay as a capability.** They need a UX of their own and a spec; this is the spec.
2. **Batches retire.** A recipe run over a selection is the batch, so nothing here starts a batch.
3. **Every write goes through the one action route**, audited.
4. **The words** are recipe, step, tool, instructions and ingredients, and what a person opens is a Project.

### The four positions, accepted (owner, 2026-12-13; Runs-by-itself questions 1 to 4)

| Question | The position this spec is written to | Where it is written |
|---|---|---|
| 1 | "Runs by itself" is the one name. No screen says Schedules, Triggers or cron. | `recipes.auto.words.runs-by-itself-is-the-one-name` |
| 2 | A trigger on a bare folder of the disk goes. A file starts a recipe only after it is a page, through the synced folder's intake and the importer. | `recipes.auto.record.scope-is-never-a-path`, `recipes.auto.app.a-disk-folder-is-not-chosen-here` |
| 3 | A set time missed while the project was closed runs once at open, at background priority, and waits for a yes only where it would spend money. | `recipes.auto.at.a-missed-time-runs-once-at-open` |
| 4 | "When another recipe finishes" is not in the first cut. It is the last step here and is built only when a project needs it. | `recipes.auto.after.another-recipe-finishes` |

### Intent

A historian who photographs a box every week wants the recipe to read the new pages without being asked, and to find
the work done in the morning. Fichero Server already does most of that through the job queue: the recipe runs on what
an import brings, a synced folder's files come in as pages, and a corrected line is read again. Beside it sits an
older system of schedules and file triggers, with its own scheduler and its own folder watcher, never released and
not on the action route. This spec keeps the capability and one idea on screen: **when a recipe runs by itself**. A
recipe in a project has a short list of "whens". Each is stored in one small record and run by the one job queue and
the one folder watcher. The older engine is removed in a later step.

### What exists today (checked 2026-12-11)

**The older system: schedules and file triggers.** Counted in the tree on 2026-12-11.

| Part | Where | State |
|---|---|---|
| Schedules, 9 operations under `/api/schedules` | `fichero-server/src/fichero_server/api/routes/workflow/schedules.py`, `workflows/scheduler.py` (on APScheduler), `models/schedules.py` | Works when called. Cron, interval or once. |
| File triggers, 8 operations under `/api/triggers` | `api/routes/workflow/triggers.py`, `workflows/file_watcher.py` (on watchdog), `models/file_triggers.py` | Works when called. Watches a folder of the disk and hands the recipe a file path; it does not import the file. |
| Start-up | `init_scheduler` and `init_file_watcher` are defined and nothing calls them | After Fichero Server restarts nothing fires until a client calls a schedules or triggers route for the project. |
| Action route, audit, undo | The action registry registers no schedule or trigger action | Against ruling 3 (`automation.audit-trail`, #4739). |
| Running on chosen pages | A schedule that names pages is refused with 422 | `automation.schedule.runs-on-chosen-documents`, #5410. |
| How a run starts | One file: the runner a person's run uses, with `started_by` "schedule" or "trigger". Several files: the batch manager | The batch path is the one ruling 2 retires. |
| The app | `fichero/fichero/Views/Library/Automation` (ten files), four `Automation*` files under `Services`, sidebar rows, Add menu items, menu verbs, a part of Settings | All behind one feature flag, off by default (`automation.feature-gated`). |
| MCP and the command line | None | |

**The newer system: what a project's recipe does by itself.**

| Part | Where | State |
|---|---|---|
| The recipe runs on what an import brings | `recipes/runner.py`, `material_arrived`, one job with `started_by` "import" | Built; gated by Set Up's Start and its "What runs by itself" answer. |
| A refused automatic run says why | `recipes/runner.py`, `refused`: one failed row in Activity with the reason | Built. |
| The project says what runs by itself | `GET /api/recipes/project/automatic` (`activity.auto.what-runs-by-itself`) | Built in Fichero Server; the app does not show it. |
| After a line is edited | The app collects edited lines and asks for a re-read (`SegmentRereadScheduler`; `segment-actions.automatic-rerun-after-an-edit`) | Partial; the app holds the rule. |
| A watched folder | The synced folder, all actions (`sync.tie`, `sync.intake`), read in through the importer | Built for the made folder (`synced-folder.md`). |
| Later, not sooner | Every job of the queue has `run_after` | Built. |

Run when pages are added, run on files that land in a watched folder and re-read after an edit already happen
through the job queue. Run at a set time exists only in the older system.

### What the person sees

The group on a recipe's Inspector in the Recipes window, and the same group on a step:

```
┌ Recipes ──────────────────────────────────────────────────────────────────────────┐
│ THIS PROJECT        │  Parish Registers          In Use  │ Parish Registers       │
│  ▾ Parish Registers●│                                    │                        │
│     Find Regions    │   Step             Ingredients     │ RUNS BY ITSELF         │
│     Find Lines      │  ☑ 1 Find Regions  Pages           │ ☑ When pages are added │
│     Read Each Line  │  ☑ 2 Find Lines    Regions         │     to this project    │
│     …               │  ☑ 3 Read Each …   Lines           │ ☑ Every night at 2:00  │
│                     │                                    │     on what is new     │
│ MY RECIPES          │                                    │     Next: tonight      │
│ BUILT-IN            │                                    │ ☐ When a line is       │
│ STEPS               │                                    │     corrected (paused) │
│ TOOLS               │                                    │ [+]  [−]  [Run Now]    │
│                     │                                    │ Last run: today 2:00,  │
│                     │                                    │ 212 pages  Show Runs   │
└─────────────────────┴────────────────────────────────────┴────────────────────────┘
```

The sheet behind [+] is one sentence with pop-ups, as a Mail rule is:

```
┌ Run by Itself ───────────────────────────────────────────────┐
│  Run   [ the whole recipe            ▾]                      │
│  when  [ pages are added             ▾]                      │
│          pages are added                                     │
│          a reading or a line is corrected                    │
│          at a set time…                                      │
│  in    [ this project                ▾]  (or a folder)       │
│                                                              │
│  [ at a set time: ]  Every [ day ▾]  at [ 2:00 ]             │
│                      ☑ Only what it has not done yet         │
│                                                              │
│  This will read about 40 pages a night on this Mac.          │
│  Cloud steps stay under the project's cap (CA$5 a week).     │
│                                        [Cancel]  [  Add  ]   │
└──────────────────────────────────────────────────────────────┘
```

- **Where it opens.** The group is on the Inspector of a recipe or a step selected under This Project. Project ›
  Recipe › Runs by Itself… opens the Recipes window on it. A folder's context menu has Run a Recipe When Pages Are
  Added…, which opens the sheet with the folder filled in. The main window's sidebar shows nothing of it.
- **Empty.** A recipe with no when shows "This recipe runs only when you run it" and the [+] button. A recipe under
  My Recipes or Built-in shows one line: "A recipe runs by itself in a project. Select it under This Project."
- **Loading.** The group draws from one read; the next time and the last run appear with it, and a running row
  updates from Activity's stream.
- **Error.** A when that Fichero Server refuses shows the server's sentence under the pop-ups and Add stays dimmed. A
  when that paused itself says why on its row ("Paused after three failures: the model is not installed").
- **Acceptance.** In a project whose recipe has been started and that has two hundred pages: the group lists "When
  pages are added to this project", ticked. Adding "at a set time, every day at 2:00, only what it has not done yet"
  shows the estimate before Add, then the row with "Next: tonight", and Activity lists "Parish Registers, waiting
  until 2:00". Run Now starts one run that Activity names with the when in its Started By column. Unticking the row
  removes the waiting row from Activity; ticking it puts it back. Quitting and reopening after 2:00 runs it once.
  Undo after Add removes the row. No label says schedule, trigger or cron.

### Behaviours

Every test named is owed. Fichero Server tests go in its `tests/unit/recipes/`, Swift tests in the app's
`Tests/Unit/general/Views/RecipesWindow/` and, for Activity, `Tests/Unit/general/Views/Activity/`.

#### A. Fichero Server: the record

- `recipes.auto.record.one-per-recipe` — **[GAP]** (#4739; Fichero Server) a project keeps one "runs by itself"
  record for each of its recipes: the list of that recipe's whens. It replaces the schedule records and the trigger
  records. An entry has an id; a name made from its parts ("Parish Registers, every night at 2:00") unless a person
  typed one; what it runs; its scope; its kind of when; whether it is on, and who paused it when it is not; the job
  of its last run; and the time of its next. *Test (to write):* test_runs_by_itself_record, an entry set on a recipe
  reads back with a name made from its parts.
- `recipes.auto.record.what-it-runs` — **[GAP]** (#4739; Fichero Server) an entry runs the whole recipe, one step of
  it, or one tool. A tool is run as `recipes-window.tools.one-tool-runs-alone` runs it, and an entry that names a
  tool is refused until that exists. *Test (to write):* test_runs_by_itself_record, an entry that names a step runs
  that step alone.
- `recipes.auto.record.scope` — **[GAP]** (#5410; Fichero Server) an entry's scope is the project, one folder of it
  or a saved selection, with "only what this has not done yet", on by default. The run takes the scope as its own
  typed input, so a when on chosen pages runs on exactly those. *Test (to write):* test_runs_by_itself_scope, a when
  on one folder runs on that folder's pages and no other.
- `recipes.auto.record.scope-is-never-a-path` — **[GAP]** (#7174; Fichero Server; ruled 2026-12-13, Runs-by-itself question 2) a scope never names a path of the disk. A file starts a recipe only after it is a page:
  a folder tied to the project with intake on brings its files in through the importer
  (`synced-folder.md`), and the kind "pages are added" covers them. *Test (to write):* test_runs_by_itself_scope, an
  entry whose scope is a path is refused in words.
- `recipes.auto.record.kinds-of-when` — **[GAP]** (#7174; Fichero Server) an entry's kind is one of: pages are
  added (`added`), a reading or a line is changed by a person (`changed`), at a set time (`at`). A set time is every
  day, chosen weekdays, monthly or once, with the time and the time zone it was set in; the record holds no cron
  text. *Test (to write):* test_runs_by_itself_record, a set time on chosen weekdays reads back with its time zone.
- `recipes.auto.reads.list-one-and-runs` — **[GAP]** (#4739; Fichero Server) three reads, under the recipes area: a
  project's entries, bounded and paged; one entry; and an entry's runs, which are Activity's jobs filtered by the
  entry's id. There is no second history table. *Test (to write):* test_runs_by_itself_reads, an entry's runs are the
  jobs that carry its id.
- `recipes.auto.reads.what-runs-by-itself-lists-them` — **[GAP]** (#5362; Fichero Server) the project's one answer
  of what runs unasked (`activity.auto.what-runs-by-itself`) gains these entries, each with its next time, so one
  read still says everything that runs by itself. *Test (to write):* test_what_runs_by_itself_lists_the_entries.

#### B. Fichero Server: five actions on the one action route

- `recipes.auto.actions.set` — **[GAP]** (#4739; Fichero Server) `recipes.auto.set` makes or changes an entry. It
  refuses a recipe that cannot run, in the recipe check's words, and a person who may not set one
  (`recipes.auto.refusal.who-may-set-one`). Undo restores the entry as it was, or removes a new one. *Test (to
  write):* test_runs_by_itself_actions, undo of a change restores the earlier time.
- `recipes.auto.actions.remove` — **[GAP]** (#4739; Fichero Server) `recipes.auto.remove` removes an entry and
  cancels its waiting job; undo puts both back. *Test (to write):* test_runs_by_itself_actions, undo of a remove
  restores the entry and its next time.
- `recipes.auto.actions.pause-and-resume` — **[GAP]** (#4739; Fichero Server) `recipes.auto.pause` switches an
  entry off and cancels its waiting job; `recipes.auto.resume` switches it on and queues the next. Both can be
  undone. *Test (to write):* test_runs_by_itself_actions, a paused entry has no waiting job.
- `recipes.auto.actions.run-now` — **[GAP]** (#4739; Fichero Server) `recipes.auto.run_now` starts the entry's run
  at once, at a person's priority since someone is waiting. It has no undo; the run is cancelled as any run is.
  *Test (to write):* test_runs_by_itself_actions, run now starts one job at a person's priority.
- `recipes.auto.actions.audited-and-in-every-door` — **[GAP]** (#4739; Fichero Server) the five actions are
  registered on the one action route, each call is one audit row, and MCP and the command line gain them by
  generation. No route writes an entry any other way. *Test (to write):* test_runs_by_itself_actions, each of the
  five writes one audit row.
- `recipes.auto.run.carries-its-entry` — **[GAP]** (#4739, #4740; Fichero Server) a run an entry starts carries
  `started_by` and the entry's id, runs at background priority, obeys the cloud spending caps, and writes its audit
  rows with the entry as the actor. *Test (to write):* test_runs_by_itself_run, a run's audit rows name the entry.

#### C. Fichero Server: how each when runs

- `recipes.auto.added.the-import-reads-the-record` — **[GAP]** (#7174; Fichero Server) when pages arrive, the
  importer's call (`material_arrived`) reads the entries whose scope holds them, in place of the single Set Up
  answer. Set Up's "What runs by itself" becomes the recipe's first entry, written by Start. *Test (to write):*
  test_runs_by_itself_added, pages added to a folder start the entry on that folder and no other.
- `recipes.auto.changed.the-server-queues-the-re-read` — **[GAP]** (#6069; Fichero Server) the action that changes
  a reading or a line queues the re-read itself, with the quiet period as the job's `run_after`. Fichero Server
  holds the rule; the app's collector of edited lines goes (`segment-actions.automatic-rerun-after-an-edit` is that
  spec's line to reword when this is built). *Test (to write):* test_runs_by_itself_changed, two edits inside the
  quiet period queue one re-read.
- `recipes.auto.at.one-waiting-job` — **[GAP]** (#7174; Fichero Server) a set time is one waiting job of the
  queue, of a kind named "Runs at a set time", with `run_after` set to the next time. When it comes due it starts
  the run as its child and queues the next one. It is a row in Activity ("Waiting until 2:00"), so the queue's
  pause, the launch alert and the recovery after a restart apply to it as to any job. The kind joins the table of
  job kinds in `../ui/activity-pane.md`. *Test (to write):* test_runs_at_a_set_time, a due job starts one child run
  and queues the next time.
- `recipes.auto.at.armed-when-the-project-opens` — **[GAP]** (#7174; Fichero Server) opening a project queues the
  waiting job of every entry that is on and has none. Nothing waits for a client to call a route first. *Test (to
  write):* test_runs_at_a_set_time, a project opened after a restart has its waiting job.
- `recipes.auto.at.a-missed-time-runs-once-at-open` — **[GAP]** (#7174; Fichero Server; ruled 2026-12-13, Runs-by-itself question 3) a set time that passed while the project was closed runs once at open, at background
  priority, never once per missed time. Where that run would spend money it waits for a yes in Activity. *Test (to
  write):* test_runs_at_a_set_time, three missed nights start one run.
- `recipes.auto.after.another-recipe-finishes` — **[GAP]** (#7174; Fichero Server and the app; ruled 2026-12-13, Runs-by-itself question 4: not in the first cut) a fourth kind, `after`: the queue's finish of a recipe's
  run starts the entries that name that recipe, on the same pages, and the sheet's pop-up gains "another recipe
  finishes…". A step finishing is not a when: steps in order are what a recipe is. *Test (to write):*
  test_runs_by_itself_after, a finished run starts the entry that names its recipe.

#### D. Fichero Server: refusals, each a sentence in Activity and on the entry

- `recipes.auto.refusal.the-recipe-cannot-run` — **[GAP]** (#4739; Fichero Server) a model that is not installed
  or a place that cannot be reached is one failed row in Activity with the fix, as `refused` writes for an import
  today, and the same sentence on the entry. *Test (to write):* test_runs_by_itself_refusals, a missing model is
  one failed row that names it.
- `recipes.auto.refusal.a-paid-step-waits-at-the-cap` — **[GAP]** (#4739; Fichero Server) a run whose paid step
  would pass the project's cap waits and says so; nothing is spent unasked. *Test (to write):*
  test_runs_by_itself_refusals, a run at the cap waits and spends nothing.
- `recipes.auto.refusal.nothing-new-writes-no-row` — **[GAP]** (#4739; Fichero Server) with nothing new to do, an
  entry writes no row in Activity; its "last checked" time moves. *Test (to write):* test_runs_by_itself_refusals,
  a due time with nothing new adds no job.
- `recipes.auto.refusal.who-may-set-one` — **[GAP]** (#4739, #6325; Fichero Server) in a shared project only the
  owner or an editor may set, pause, resume, remove or run an entry; a when on a folder tied to the owner's disk is
  the owner's alone; a viewer reads the list. A recipe whose source names no page is refused at set for a person
  whose reads differ page by page. *Test (to write):* test_runs_by_itself_refusals, a viewer's set is refused and
  the list still reads.
- `recipes.auto.refusal.the-last-run-is-still-going` — **[GAP]** (#4739; Fichero Server) when an entry comes due
  and its last run has not ended, the new one is skipped, with a line on the entry. *Test (to write):*
  test_runs_by_itself_refusals, a second due time during a run starts nothing.
- `recipes.auto.refusal.three-failures-pause-it` — **[GAP]** (#4739; Fichero Server) after three failed runs in a
  row an entry pauses itself and says why; a person resumes it. *Test (to write):* test_runs_by_itself_refusals,
  the third failure switches the entry off with its reason.

#### E. The app: the Inspector group, the sheet, Activity

- `recipes.auto.app.inspector-group` — **[GAP]** (#494; app) the Inspector of a recipe selected under This
  Project in the Recipes window has a group, Runs by Itself: one row per entry with its sentence, its next time and
  a checkbox that is pause and resume; add, remove and Run Now; the last run with its count and Show Runs, which
  opens Activity filtered to that entry. A step's Inspector has the same group for entries that run that step. The
  app computes no time and no count; it draws Fichero Server's read. *Test (to write):* RunsByItselfGroupTests,
  theCheckboxPausesAndShowRunsFiltersActivity.
- `recipes.auto.app.outside-a-project-says-so` — **[GAP]** (#494; app) a recipe under My Recipes or Built-in shows
  one line in place of the group: "A recipe runs by itself in a project. Select it under This Project." *Test (to
  write):* RunsByItselfGroupTests, aRecipeOutsideTheProjectShowsTheOneLine.
- `recipes.auto.app.sheet-is-one-sentence` — **[GAP]** (#494; app) the sheet behind add is one sentence with
  pop-ups: what runs (the whole recipe, a step, a tool), when (pages are added, a reading or a line is corrected,
  at a set time…), and in what (this project, a folder, a saved selection). A set time is chosen as every day,
  weekdays, monthly or once, with a time; "Only what it has not done yet" is ticked. Before Add the sheet shows the
  recipe plan's estimate and the project's cap, both from Fichero Server. *Test (to write):* RunsByItselfSheetTests,
  theSheetShowsTheEstimateBeforeAdd.
- `recipes.auto.app.a-refused-when-shows-the-servers-sentence` — **[GAP]** (#494; app) a when that Fichero Server
  refuses shows the server's sentence under the pop-ups, and Add stays dimmed until the sentence clears. *Test (to
  write):* RunsByItselfSheetTests, aRefusalIsShownAndAddIsDimmed.
- `recipes.auto.app.a-disk-folder-is-not-chosen-here` — **[GAP]** (#494; app; ruled 2026-12-13, Runs-by-itself question 2) the sheet offers no folder of the disk. Its scope pop-up lists the project's folders, a
  synced folder among them like any other; tying a folder to the project is the synced folder's control. *Test (to
  write):* RunsByItselfSheetTests, theScopeListsProjectFoldersAndNoOpenPanel.
- `recipes.auto.app.menus` — **[GAP]** (#494; app) Project › Recipe › Runs by Itself… opens the Recipes window on
  the group; a folder's context menu has Run a Recipe When Pages Are Added…, which opens the sheet with the scope
  filled. Nothing is added to the main window's sidebar. *Test (to write):* RunsByItselfMenuTests,
  theFolderItemOpensTheSheetWithItsFolder.
- `recipes.auto.app.activity-lists-them` — **[GAP]** (#5362; app) Activity's list of what runs by itself shows
  every entry with its next time, Pause and Run Now. Fichero Server answers the list
  (`recipes.auto.reads.what-runs-by-itself-lists-them`); the app half is not built. *Test (to write):*
  ActivityRunsByItselfTests, eachEntryHasItsNextTimePauseAndRunNow.
- `recipes.auto.app.activity-words` — **[GAP]** (#5362; app) a waiting time is a row named by its entry and time
  ("Parish Registers, waiting until 2:00"); a run an entry started says the entry's sentence in its Started By
  column ("Every night at 2:00"); a failure is an ordinary failed row. *Test (to write):* ActivityRunsByItselfTests,
  aWaitingRowAndAStartedByNameTheEntry.
- `recipes.auto.app.small-screens-read-and-pause` — **[GAP]** (#494; app) on iPhone and iPad the project's recipe
  screen lists the entries, read-only with pause and resume. Making one is on the Mac only for the first release.
  *Test (to write):* RunsByItselfSmallScreenTests, theListPausesAndOffersNoAdd.
- `recipes.auto.words.runs-by-itself-is-the-one-name` — **[GAP]** (#494; app; ruled 2026-12-13, Runs-by-itself question 1) every label for this says "runs by itself", the phrase Set Up and Activity use. "Schedule",
  "trigger", "automation" and "cron" appear in no string the person reads. *Test (to write):* RunsByItselfWordsTests,
  noLabelSaysScheduleTriggerOrCron (a check over the string keys).

#### F. What goes: the older schedules and file triggers (a later step)

Removed in Stage 5, after the record, the set time and the app's group exist. The feature was never released, so
the removal changes no behaviour a released build has. Counted on 2026-12-11.

| Goes | Size | Replaced by |
|---|---|---|
| The 17 operations under `/api/schedules` (9) and `/api/triggers` (8) | | the five actions and three reads |
| `workflows/scheduler.py`, `workflows/file_watcher.py`, `api/routes/workflow/schedules.py`, `api/routes/workflow/triggers.py`, `models/schedules.py`, `models/file_triggers.py` | 2,616 lines | the record and one job kind |
| The batch path inside the scheduler and the watcher | | a recipe run over a scope |
| The `apscheduler` dependency | | none; `watchdog` stays, the synced folder uses it |
| `fichero/fichero/Views/Library/Automation` (ten files) | 1,578 lines | the Inspector group and one sheet |
| `AutomationAPIService`, `AutomationService`, their mappers and types | 916 lines | the generated client |
| The sidebar rows for schedules and triggers, the Automation view modes, New Schedule and New Trigger, the verbs under Project › Workflows, two View menu items, the part of Settings, the `automation` flag | | Project › Recipe › Runs by Itself… |
| `SegmentRereadScheduler` in the app | 28 lines | `recipes.auto.changed.the-server-queues-the-re-read` |

- `recipes.auto.removal.the-apps-surface-goes` — **[GAP]** (#494; app) the app's rows above are deleted in one
  step: the Automation views and services, the sidebar rows, the view modes, the Add menu items, the menu verbs, the
  part of Settings and the `automation` flag. After it the app calls no schedules or triggers operation. *Test (to
  write):* SchedulesAndTriggersAreGoneTests, noMenuSidebarRowOrSettingNamesAScheduleOrTrigger.
- `recipes.auto.removal.the-servers-surface-goes` — **[GAP]** (#7174; Fichero Server) the server's rows above are
  deleted in one step, with the contract, the generated client, the command line and MCP regenerated in it, and the
  lines of `../ui/automation.md` that describe the older surface deleted with it. Before any table is dropped the
  step counts the schedule and trigger rows in the owner's projects and reports them; a row found is carried into an
  entry or listed, never dropped unseen. *Test (to write):* test_server_api_shape, no path says schedules or
  triggers.
- `recipes.auto.removal.unblocks-batches` — **[GAP]** (#7174; Fichero Server) the scheduler and the watcher are
  the only callers that tie schedules and triggers to the batch manager. With the record, the set time and this
  removal landed, nothing here calls a batch, which is what `server-api.names.batches-go-schedules-run-as-jobs`
  waits on to retire batches. *Test (to write):* test_server_api_shape, no module under recipes imports the batch
  manager.

### What it replaces: `../ui/automation.md`, mapped

| Line there | Here |
|---|---|
| `automation.schedule.crud`, `automation.trigger.crud`, `automation.schedule.pause-resume`, `automation.run-now`, `automation.run-history.backend`, `automation.timezone-correctness`, `automation.feature-gated`, `automation.creation-affordance`, `automation.run-history.rendition`, `automation.sidebar-node.dead-end` | Describe the older surface. They stay there, with their tests, until Stage 5 deletes both. |
| `automation.audit-trail` (#4739) | Section B. |
| `automation.unattended-throttle` (#4740) | `recipes.auto.run.carries-its-entry`. |
| `automation.schedule.runs-on-chosen-documents` (#5410) | `recipes.auto.record.scope`. |
| `automation.run.history-inspector-tab` (#1474) | Not this spec's: removing a run's results is #1832. |
| The two `automation.applescript.*` lines | Not this spec's. They stay there until scripting has a spec of its own. |

### Accessibility identifiers

`recipes.auto.group` · `recipes.auto.row.<id>` · `recipes.auto.row.<id>.on` · `recipes.auto.add` ·
`recipes.auto.remove` · `recipes.auto.run-now` · `recipes.auto.show-runs` · `recipes.auto.sheet` ·
`recipes.auto.sheet.what` · `recipes.auto.sheet.when` · `recipes.auto.sheet.scope` · `recipes.auto.sheet.time` ·
`recipes.auto.sheet.only-new` · `recipes.auto.sheet.estimate` · `recipes.auto.sheet.add`.

### Decisions

- 2026-12-11 manager: automation is placed in tier 5 after recipes-window as the review asks, not by its counts; ui/automation.md, which the new spec supersedes, is the line's Also until the older schedules and file triggers are removed. (moved from the old build order, §Milestone audit (2026-12-03), #8514)

### Open questions for the owner

None. The four questions were ruled by the owner on 2026-12-13 (paraphrased), each as the position written above:

1. "Runs by itself" is the one name; no screen says Schedules or Triggers.
2. A trigger on a bare folder of the disk gives way to the synced folder's intake.
3. A set time missed while the project was closed runs once at open, in the background, and asks only where it would
   spend money.
4. "When another recipe finishes" is out of the first cut; it stays Stage 6 here.

## A recipe's steps at scale

> Was the spec `compute/recipe-steps-at-scale`.

> **Choosing and running models (#8278):** `ai/choosing-and-running-models.md` owns the ranked choice of a model and its place for each step, comparing two of them, the router, and what a model call does under failure, load and a budget; this spec keeps a recipe's steps on a provider's batch API, Hugging Face Jobs and a cluster.

### Intent

The owner's north star (2026-10-27, ordered 2026-10-28): the engine grinds through 100,000 images over time, alone
or with cloud models and HPC; batches; stop and start cleanly (resume, nothing redone); a logical order; and the app
shows which steps are done on each folder, kept current while it runs. Each step solid before the next, with real
runs and slow-path logs. The order is: **cloud batch first** (the providers' own batch APIs: cheaper, made for big
jobs, and no machine of ours to keep up), **Hugging Face Jobs second** (it exists for one step today), **ACEnet
third** (a rehearsal on a local Slurm container first).

Today `remote_read/job.py` ships ONE step (read at scale) to Hugging Face Jobs or a Slurm cluster, shard by shard. A
cloud model is called one page at a time (`llm/__init__.py:1636-1646`, the network lane). A recipe is several steps
(find the lines, read them, find the names, embed), and the steps that are not reading still run on this Mac.

### What exists (read 2026-10-28)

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

### The design

#### Units: a batch × a run of steps at one place

A recipe run is already cut into batches (a folder, or up to about 50 pages; `source.recipe.batch-checkpoint`).
Each step has a place (`activity.run.cloud-batch`: local, a cloud model, Hugging Face Jobs, a cluster). Consecutive
steps of a batch that share a remote place are FUSED into one remote stage: the images go once, the task runs those
steps one after another on each of its pages, and returns every step's result files together. A step whose place is
this Mac runs here as today. So a recipe "lines (Kraken) → read (VLM) → names (spaCy) → embed" with lines and read
on ACEnet and the rest local is, per batch: one remote stage (lines + read), then two local steps on the landed text.
A step on a cloud model is its own kind of remote stage: one provider batch per recipe batch (next section).

#### Order: step-major inside a batch, batches pipelined

> Owner, 2026-12-08: inside a batch a page goes on to its next step as soon as the step it needs has finished on that page, not after the step has finished on every page (`recipes-run.speed.pages-flow-between-stages`); the step-major text below is the order until that lands.

Inside a batch the order is the recipe's (a step never starts on a page before the step it needs has landed for that
page), and each model loads once per task (`activity.run.stage-by-stage-no-model-juggling`). Across batches the
stages pipeline: while batch b's remote stage is queued or running, batch b-1's local steps run here, so neither the
cluster nor the Mac waits on the other. At most two batches are in flight per cluster or Hugging Face place (one
running, one queued), so a stop leaves little half-done; a cloud batch place is wider (open question 2).

#### State: what is done is what has landed

The plan (batches, stages, places, K and S per stage) is stored on the run's row when it starts. A page's step is done
when its result has LANDED in the library (`recipes/done.py`'s state, the same rule the local steps use), never when a
task said so. A task's result is landed in one batched pass per task, as it returns (`compute.land.idempotent`), so a
partial return counts. On Start again, Resume, an engine restart (`catch_up`), or a new run over the same folder, the
plan is made again from the done state: a page whose step has landed is not sent, and a task still running remotely
is adopted by its id, not submitted twice. Same input and same model reuse the result (`never rerun a model pass`, #6127).

#### Stop and start

Stop cancels the queued and running tasks (`scancel` on the array, HF's cancel, the provider's cancel) and keeps
everything landed; a task's files that arrive after a Stop are still landed (they are paid for). Pause leaves running
tasks to finish and submits nothing new. Both say so on the run's row in words ("Stopped: 3,400 of 6,000 pages read
on ACEnet; nothing read is lost").

#### Cloud batch: a recipe step on a provider's batch API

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

#### Shown

Activity's run row draws one strip per remote stage (`activity.lane.scale-out-batches-and-result-files`), and each
folder shows which steps are done on it (the counts from the done state, kept current as tasks land). The one sheet
before anything is sent covers the whole recipe: per stage its place, pages, tasks, time and cost, and the local
estimate beside it.

#### Slow-path logs at scale

Each task's compute record (per page: time per step, the model load count and time, peak RSS) is landed with its
results; the run logs one line when a stage's per-page time climbs across tasks, or a task loads a model more than
once, the same thresholds as a local run. A provider batch's record is its wait (submitted to answered), its answered
and failed counts, and its billed cost against the sheet's estimate; the run logs one line when a batch waits past
twelve hours or costs more than its estimate.

### Behaviors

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
  `fichero-server/tests/unit/remote_read/test_read_at_scale_job.py`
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

### Test matrix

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

### Rulings (2026-10-28; were the open questions, each answered with its recommendation)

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

#### The Read… sheet: choose the reader, the place and the hardware, and be asked first (#8392)

Owner 2026-12-21: everything tested from the CLI must be choosable in the app, with wise defaults, and the app must ask when a choice needs the person's yes, never fail silently. Code today: Activity (`RemoteRunInspector`, `RemoteRunService`) shows, cancels and re-sends a Hugging Face Jobs reading; nothing in the app starts one; the CLI does it with `fichero reading-at-scale start --card --reader --target --flavor --pages-may-leave`. One **Read…** sheet is opened on a page, a selection or a folder, and from the recipe step's own settings (the same sheet, the same code). It reads its choices from the engine (one plan route, the pure rule in the engine, never in the view) and starts the run through the route the CLI uses.

- `compute.read-sheet.pages-are-named-with-their-source` — **[GAP]** (#8392, #8350, #8352, #8353) the sheet's first block says what the pages are: language, script and direction as the source model resolves them (`source.lang.*`), each with where it came from (folder, page, import, detected), edited here with the one chooser (`source.lang.one-chooser-everywhere`); an edit is saved to the source model, not kept in the sheet. *Acceptance:* a folder whose pages say Mongolian, Mong, top-to-bottom shows those three with "from the folder"; changing the script here changes the page's value and the readers listed. *Test (to write):* `test_read_sheet_plan_8392.py`, `ReadSheetModelTests`.
- `compute.read-sheet.readers-follow-the-script` — **[GAP]** (#8392, #8373, #8383) the readers listed are those the search finds for that script and language from every source (local MLX, Kraken and Zenodo, Hugging Face models, cloud APIs), each with its measured score on checked pages (or "not measured"), its speed and its price; the default is the best measured for this script, else the best general reader the person can run. A reader that cannot read the script is not offered as a default. *Acceptance:* for Mong the default is the best-scoring reader that declares Mong; with no measured reader it is the best general one and the row says "not measured on this script". *Test (to write):* same plan file, `test_defaults_follow_the_script`.
- `compute.read-sheet.place-and-hardware-with-price` — **[GAP]** (#8392) the sheet offers this Mac (CPU or GPU, automatic), Hugging Face Jobs (a flavor, each with its price per hour and the estimate for these pages), a Slurm cluster, and the cloud API. Default: this Mac when a capable local reader exists, else the cheapest place that can read the script. Places the person cannot use now (no token, no cluster) are listed with the reason and a way to set them up. *Test (to write):* same plan file, `test_default_place_is_this_mac_else_cheapest`.
- `compute.read-sheet.questions-before-start` — **[GAP]** (#8392) every condition that would otherwise fail or surprise later is asked in the sheet, and Start is disabled until each is answered: (a) pages will leave this Mac (yes / no); (b) the model has no listed price (accept an assumed price / pick another reader); (c) the run would pass the cap (raise the cap / stop at the cap); (d) the model is not downloaded (download now). Each question appears only when its condition holds; each answer takes effect (a no on (a) leaves only places on this Mac; "stop at the cap" is the run's cap; "download now" starts the download and Start waits for it); each answer is remembered for the project and shown in the run's detail. *Acceptance:* no run started from the sheet ends failed for a reason one of these questions covers. *Test (to write):* `test_read_sheet_questions_8392.py` (each question's condition, its answer's effect, its remembering), `ReadSheetQuestionTests`.
- `compute.read-sheet.summary-line-and-start` — **[GAP]** (#8392) above Start one sentence says what will happen, for example "Read 25 pages of Mongolian (Mong, top-to-bottom) with X on Hugging Face Jobs t4-small, about $0.03, about 5 min."; its money and time come from the same estimate as the plan. Start creates the same run the CLI's `reading-at-scale start` with the same arguments creates (same `pages_may_leave`, card, reader, target and flavor on the run's row). *Acceptance:* the run started from the sheet and the one started by the CLI with the same choices have equal rows apart from id and time. *Test (to write):* `test_read_sheet_start_equals_cli_8392.py`, `ReadSheetSummaryTests`.

## Runner reliability

> Was the spec `compute/runner-reliability`.


> "Issue triage" below is done; this spec names no milestone of its own on purpose)

### Intent (the design)

A person starts work and can leave. Anything that goes wrong is one of a fixed set of kinds; each kind has words a
person can read, a fix they can do, and a rule: the engine fixes it by itself (retry, back off, wait for a download,
free a model), or it PAUSES the work and asks, or, for a thing that cannot mend (a bug, a bad request), it FAILS that
item and goes on with the others. Nothing is ever silent: no page is counted done that holds nothing, no step runs on a
page whose inputs are missing, no line found is dropped without a word, no model is swapped for another without asking.
A paused run keeps what it did, says why it waits in one place (its Activity row, and one alert per cause), and goes
on from the first item not done when the person presses Continue. The same words reach the app, the CLI and MCP from the
engine; no client classifies. And automatic work never makes the Mac unusable: one heavy model at a time, pages held
while the Mac pages, half the cores while the person works.

### Prior art / best practices (don't invent from scratch)

- **Job queues that survive their workers** (Sidekiq, Celery acks-late, Postgres `SKIP LOCKED`): a failure is a typed
  reason on the row, a retry is bounded, a dead lease returns the row to waiting. The former Activity spec
  adopts this; this spec adds the rule that a failure the person can mend pauses rather than fails.
- **Circuit breakers and retry budgets** (Hystrix, Google SRE's "retry budgets"): classify by status, honour
  `Retry-After`, bound the sends per item. Built in `workflows/circuit_breaker.py` and `llm/retry.py`; this spec makes the
  classification the one table's and the budget's end a pause, not a failed page.
- **Spotlight and Photos**: background work that holds back while the Mac is in use and never dies of memory
  (`activity.throttle.*`). We add no setting; the engine measures and says why in one grey line.
- **Slurm's own states** (`sacct`: TIMEOUT, OUT_OF_MEMORY, NODE_FAIL, PREEMPTED): the cluster's failure words map onto the
  one table (`compute.hpc.failure-states-in-words`), never a second vocabulary.
- **What we do differently.** No fallback ladder: a different model is never substituted mid-run (owner ruling
  2026-09-07, `ai.where.fallback-free-and-asked`); the only fallback is the same model at a place the person accepted at
  Start, and a failure otherwise pauses and asks.

### The contract

#### 1. One table of failure kinds, with three more columns

The kinds are those `llm/failure.py` serves today (the seventeen below); the section "The words, fixes and actions of each
kind" below keeps the words and the fixes. This spec adds, per kind, **pause-or-fail**, **retryable by the engine**, and **which runners can raise it**. The
engine owns all three; the app shows only what the row says.

| kind | pause-or-fail | engine retries first | raised by |
|---|---|---|---|
| `no-credit` | **pauses the run**, asks (one dialogue per provider per run, #6675) | no (fatal at the provider) | cloud providers, HF router |
| `key-refused` | **pauses**, asks | no | cloud providers, HF Jobs (token), a cluster (key, second factor) |
| `rate-limited` (a 429, or OpenRouter's in-flight budget #6671) | backs off (Retry-After, jitter, capped) then **pauses**, Continue when the wait is up; no dialogue | yes, bounded | cloud providers, HF router |
| `cap-refused` | **pauses**, the refusal's fixes | no | any cloud step (Fichero's own cap) |
| `images-refused` | refused before Start, or **pauses** mid-run | no | any cloud or remote step (the egress gate) |
| `network` | backs off then **pauses** ("Could not reach …"), Continue | yes, bounded | cloud, another Mac, a cluster, HF Jobs, a model download |
| `model-missing` | the page is **blocked** under the download; the run goes on with other steps | the download is retried on Retry | Kraken, spaCy, embedder, MLX, Whisper, YOLO |
| `model-broken` | **blocked** under its blocker, fix "Download again" | no | embedder (bge-m3 #6591), Kraken, MLX |
| `runtime-unavailable` | **fails the step** before it runs, fix "Choose a model that runs another way" | no | MLX/Whisper in a sandboxed build, Apple on an unsupported Mac, Kraken without its runtime |
| `memory` | **holds** (the throttle), then **pauses** if the hold gives up; never kills the engine | yes (the hold) | Kraken, MLX, embedder, YOLO, a thumbnail |
| `gpu-memory` | **fails the job** with "Too big for this GPU (<hardware>) at batch N" (`compute.tune.kraken-batch-fits-the-gpu`); a far GPU is not this Mac's memory to wait for (#8121, manager ruling 2026-12-18) | no | a Hugging Face training Job |
| `model-error` | **fails the page**, the run goes on; the step's summary names it | one page retry (`page_retry`), except a page the provider declined (`[refusal]`, `finish reason: content_filter`), which is not retried (#8268) | cloud, MLX, Apple (a refused page, an empty answer) |
| `files-unavailable` | **fails the page**, the run goes on; "Reconnect" when a volume or grant is the cause (#6306) | no | every runner that reads an original |
| `library-closed` | **pauses** ("the project closed") | no | every job of that project |
| `export-folder-gone` | **pauses** the export, "Choose a folder" | no | the exporter's kept export |
| `interrupted` | **is held at open** and offered in the launch alert (owner 2026-11-13, #6584; ruled again 2026-11-21); Continue there resumes it, gently (`recipes-run.restart.resumes-at-once-gently`); never counted as an attempt | yes | every job (the engine stopped) |
| `unexpected` | **fails the item**; the run goes on with the others; a bug report is offered | no | anything (a slip in Fichero) |

A remote runner's own states map onto these and add no kind but `gpu-memory` (a training Job's GPU ran out): Slurm `TIMEOUT`/`OUT_OF_MEMORY` → `memory` with a
smaller slice on Retry, `NODE_FAIL`/`PREEMPTED` → `interrupted`, `CANCELLED` → stopped; a Hugging Face Job that cannot
start for want of a token → `key-refused`; a Job the account cannot pay for → `no-credit`; a provider batch line
`errored`/`expired` → `model-error` for that page.

#### 2. One pause path, one Continue

A pause for a cause is the same state as a person's Pause: the run settles `paused` at its next boundary with
`failure` set (`RunFailure`, the kind above), its done items kept and counted, its row reading "Paused: <row words>" with
the fix button, and nothing of it sent anywhere until Continue. Continue re-checks the cause (a dead provider mark, a cap,
a download) and takes up the first item not done; it never redoes a done item and never re-reads a done page. A pause
survives a relaunch as paused (`activity.relaunch.only-running-work-resumes`); the open never continues it. One pause
per cause per run: a second page meeting the same cause joins the pause, it does not fail.

A run the engine's death or stop cut off takes the same path (owner 2026-11-21, #6732, #6863 item 3): the next open holds
it `paused`, never failed and never "stalled"; the launch alert lists it, one item per run, with Continue, which takes up
the first item not done, and Leave Paused. Only a Continue whose resume cannot proceed fails the run, with the reason. A
run with no checkpoint has nothing to resume from and is failed at the open, as `compute.run.interrupted-on-start` says.

#### 3. One place it is shown

The Activity row (the states table of `ui/activity-pane.md`: paused with its cause as its line, blocked under its
blocker, failed with its ≤ 8 row words and the fix button) and, for a pause or failure of the whole run, ONE alert per
attempt (`run.fail.alert-on-a-failed-run`), coalesced by cause and provider. The CLI and MCP read the same `failure`
(`run.fail.cli-says-the-fix`, `run.fail.mcp-says-the-fix`). No client classifies; no raw exception text reaches a row.

### The words, fixes and actions of each kind (carried from the former failure-alerts spec, merged 2026-11-18)

The former failure-alerts spec (#6354, DRAFT 2026-11-05) was the spec of the failure kinds table, the bug report and the one
alert. On 2026-11-18 (owner: one owning spec per area) its decisions, its table and its eighteen `run.fail.*` behaviours
moved here unchanged (ids, tags, citations and issue numbers intact); the old path is a pointer. Its "What exists today"
survey of 2026-11-05 was not carried (a code survey, nothing normative; the review of 2026-11-18 supersedes it).

#### Decisions (overrule any in one line)

1. **One mapping, in the engine, on the run.** `_classify_provider_error` moves to `llm/failure` and answers a
   served model, `RunFailure`; the runner stores it on the run row when the run ends failed (or pauses for a cause), and
   every client reads it. The per-page classification keeps using the same function, so a page's reason and the run's
   reason never disagree.
2. **A failed run is one that ends `failed`, or pauses for a cause the person must act on (a cap, the images rule, and,
   amended 2026-11-18 per the owner's rulings of 2026-11-13 and 2026-11-18, #6675: no credit, a refused key, the network
   and memory).** Which kinds pause and which fail is the contract's column (`source/recipes-run.md` §1,
   `runner.kinds.pause-or-fail-is-the-tables`); a pausing kind settles the run `paused` with its `failure` and raises the
   alert, and its words say "paused", never "stopped" (the `no-credit` and `key-refused` rows below were amended to match;
   the acceptance text of those two rows changed). A run that ends partial ("Done with failures: 3 of 203 pages")
   FINISHED: Activity's Partial line and Retry cover it, no alert (question 1). A run paused by a person or by the
   engine's own stop raises nothing. A page's failure is not the run's.
3. **Unknown falls to `unexpected`, never to silence.** There is no `unknown` kind. What the table does not name is a
   bug in Fichero, said so, with the exception's type and an offer to report it.
4. **One alert per failed run attempt.** The key is the run's id and its `failed_at` (the key `ActivityErrorLedger`
   already uses): a retry that fails again is a new attempt and alerts again; a relaunch never alerts again for a
   failure already seen; a failure older than an hour at launch is in Activity, not an alert.
5. **The cap and images kinds ARE the existing refusal alert.** `RunFailure.refusal` carries the typed `CloudRefusal`;
   the app hands those kinds to `CloudRefusalAlert`, whose buttons resume the paused run with the once flags (the half
   of `ai.cloud.alert-on-hand-run-paths` that is not built). Nothing is respecified.
6. **The bug report is built by the engine** (`POST /api/activity/jobs/{id}/bug-report`), so the app, the CLI and an
   agent send the same report and the redaction is tested once. Where it goes is question 2; until ruled, the route
   answers the report and the app offers to save it (the Send Logs path can attach it the day the address exists).
7. **Actions are typed, in one vocabulary with `CloudRefusalFix`** (`retry`, `resume`, `open-settings` with a control id,
   `choose-model`, `report-bug`, `reconnect`, plus the refusal's own), so the app's one switch grows by cases, not
   by alerts.
8. **A pause for a cause survives a relaunch, and a failed run is never re-run by itself** (owner 2026-11-13, night;
   #6584). Decision 2 pauses the run; the relaunch must not undo it: the recipe run's pause is stored on its row at the
   open (`activity.relaunch.only-running-work-resumes` in the former Activity spec), so the run still reads
   paused with its alert's cause, and only Resume (the alert's or Activity's) carries it on. A run that ended failed
   stays failed with its reason and its Retry.
9. **A rate limit backs off, then pauses; every failure carries its solution; no codes** (owner 2026-11-13, 22:25–23:15;
   #6584, #6354). The `rate-limited` kind is a pause kind like `no-credit` and `cap-refused`: after the bounded back-off
   (Retry-After honoured, jitter, capped) the run PAUSES with "<Provider> is limiting how fast you can send" and the fix
   "Wait N minutes, then Continue" (no automatic Continue: the back-off is the automatic retrying; the review 2026-11-13 night),
   never a tight loop, never a failed page per 429 (`ui/activity-pane.md` `activity.limits.rate-limit-backs-off-then-pauses`). Every kind in the table has a
   non-empty sentence AND a fix (a typed action with a label, or an exact instruction); a kind with neither is a spec gap listed
   under Open questions, never shown bare. The sentence names no HTTP status, error code, exception type, traceback or the
   provider's raw reason text; those are the bug report's and Copy Details' (`activity.pane.failure-with-its-fix-in-the-row`);
   `unexpected` says "Something went wrong in Fichero, not in your files." Every kind also has ROW WORDS of at most eight
   whitespace tokens for the table (the "row words" column below), never a sentence cut at a word boundary. Test:
   `fichero-server/tests/unit/llm/test_every_failure_kind_has_a_fix_6354.py` (built, with the row-words column: `RunFailure.row_words`,
   `failure.row_words(kind)`, ≤ 8 tokens per kind; the no-raw-text rule for the provider's reason is still to add).

#### The table (`run.fail.kinds-table`)

The engine's one mapping. "Judged by" is the exception's type first, its status code or words only when it has no type
of its own (today's `_typed_failure` rule). `<Provider>` and `<Model>` are display names (`circuit_breaker.provider_display`),
never ids or internals; `N`/`M` are the run's pages done and total.

Row words (≤ 8 tokens, for the table; the review's column): `no-credit` "Out of credit at <Provider>" · `key-refused` "<Provider>
refused the key" · `rate-limited` "<Provider> is limiting how fast you send" (the run PAUSES) · `cap-refused` "Paused at the
spend cap" · `images-refused` "Pages stay on this Mac" · `model-error` "<Model> could not do this step" · `model-missing`
"<Model> is not downloaded" · `runtime-unavailable` "No runtime for this step" · `memory` "Not enough memory for <Model>" · `gpu-memory` "Too big for this GPU" ·
`network` "Could not reach <Provider>" · `files-unavailable` "Some pages' files could not be opened" · `unexpected`
"Something went wrong in Fichero".

| kind | judged by | words (what happened) | fix (what to do) | actions |
|---|---|---|---|---|
| `no-credit` | `ProviderQuotaExhaustedError`; `fatal_cause == "quota"`; 402, `insufficient_quota`, a key limit | "<Provider> has no credit left, or this key's limit is reached, so the run is paused at page N of M. The N pages done are kept." (PAUSES, #6675; was "stopped") | "Add credit at <Provider>, or give Fichero a different key or provider, then continue the run." | `open-provider-page`, `open-settings` (`settings.ai.providers`), `choose-model`, `resume` |
| `key-refused` | `ProviderKeyRefusedError`; `fatal_cause == "key"`; 401, `KEY_REFUSED_WORDS`; today's `auth` | "<Provider> refused the key Fichero has for it, so the run is paused at page N of M." (PAUSES, #6675; was "stopped") | "Check the key in Settings › AI › Providers (paste it again, or make a new one), or switch this step to another provider, then continue the run." | `open-settings` (`settings.ai.providers`), `choose-model`, `resume` |
| `rate-limited` | `ProviderRateLimitedError` with the retries spent; 429 past the retry policy | "<Provider> asked Fichero to slow down more often than the run could wait, so it stopped at page N of M." | "Wait a few minutes and run it again. A higher plan at <Provider>, or another provider, avoids it." | `retry` (with `retry_after_seconds` when the provider gave one), `choose-model` |
| `cap-refused` | `CloudSpendRefusedError` (the run PAUSES at the cap; `refusal` carried) | the refusal's own `words` | the refusal's own `fixes` | the refusal's `fixes[]`, then `resume` |
| `images-refused` | `EgressRefusedError` (the run is refused or paused; `refusal` carried) | the refusal's own `words` | the refusal's own `fixes` | the refusal's `fixes[]`, then `resume` |
| `model-error` | 404 / `model_not_found`; a 400 the provider blames on the request; `StructuredDecodeError`, `StructuredCallEmptyError`, a capability miss; a page whose text says the provider declined it (`[refusal]`, `finish reason: content_filter`, #8268) | "<Model> at <Provider> could not do this step: <the provider's one-line reason>." For a declined page: "<Provider> declined to read a page with <Model> while it ran <step>. The text already on the page is unchanged." | "Choose another model for this step, then run it again." | `choose-model`, `retry` |
| `model-missing` | `LocalModelNotInstalledError` | "<Model> is not downloaded to this Mac." | "Download it in Settings › AI › Local models, or choose another model." | `open-settings` (`settings.ai.localModels`), `choose-model` |
| `runtime-unavailable` | `LocalInferenceRuntimeMissingError`, `AppleUnavailableError`, `KrakenRuntimeMissingError` | "<the runtime> is not available in this build or on this Mac." | "Choose a model that runs another way." | `choose-model` |
| `memory` | `MemoryShortError`, `LocalModelMemoryUnavailableError` | "This Mac did not have the memory for <Model> while this ran, so it stopped at page N of M." | "Close other work, or choose a smaller model, then run it again." | `choose-model`, `retry` |
| `gpu-memory` | a far training Job that failed with an out-of-memory line in its log (`training/job.py`, `ran_out_of_gpu_memory`) | "The GPU this training ran on did not have the memory for it." (the job's reason keeps "Too big for this GPU (<hardware>) at batch N") | "Try a smaller batch or a larger GPU, then train it again." | `retry` |
| `network` | `transient` after the retries; DNS, connection, timeout words; 5xx (today's `network` and `server`) | "Fichero could not reach <Provider> (<the one-line cause>), so the run stopped at page N of M." | "Check the connection and <Provider>'s status, then run it again." | `retry` |
| `files-unavailable` | today's `file_unavailable` (iCloud eviction, a missing original) | "N pages' files could not be opened (<the one-line cause>)." | "Reconnect the folder, or download the pages from iCloud, then run it again." | `reconnect`, `retry` |
| `unexpected` | everything else (a provider-declined page is `model-error`), including today's `unknown` | "Something went wrong inside Fichero while it ran <step> (<ExceptionType>), so the run stopped at page N of M." | "This is a bug in Fichero, not something you did. Send a bug report so it can be fixed; you can also try the run again." | `report-bug`, `retry` |

A run paused by a person, or by the engine's own stop, has no kind and no alert (`activity.durable.paused-stays-paused`).

### Behaviours

#### A. The table and the path (shared by every runner)

- `runner.kinds.one-table` — **[OK]** (#6354, #6597) every runner's failure is classified by `llm/failure.classify`
  and nothing else: the recipe runner, the workflow runner, the lane (`execution/jobs.failed_reason`), the remote-read loop
  (`remote_read/job.py`), the cloud-batch loop, the training job and the download job. Built: `failure.py` with seventeen
  kinds; `jobs.failed_reason` writes the kind's row words; the workflow run row carries `failure`. the per-page `error_category`, hint and action are
  its kind's row (`llm/failure.page_reason`). The remote-read, cloud-batch, training and download paths classify through `failure.classify`. *Test:* `fichero-server/tests/unit/llm/test_run_failure_kinds_6354.py`, `fichero-server/tests/unit/llm/test_runner_failure_paths_6354.py`
  (extend: each runner's failure path through a stub yields a `RunFailure`, never a bare string).
- `runner.kinds.pause-or-fail-is-the-tables` — **[OK]** (#6675, #6569, #6354) each kind's pause-or-fail rule (section 1)
  is a column of the table (`pauses: bool`, `engine_retries: bool`) served on `RunFailure`, and the runner acts on it: a
  pausing kind settles the run `paused` with its `failure`; a failing kind fails the item and goes on. Built: `llm/failure.PAUSES`
  and `ENGINE_RETRIES` served as `RunFailure.pauses`/`engine_retries`; `no-credit` and `key-refused` pause through
  `llm/retry._pause_the_run_for_credit` and settle with `failure.credit_pause_failure` in `execution/runner.py`. *Test:*
  `fichero-server/tests/unit/llm/test_pause_or_fail_is_the_tables_6675.py` (`::test_a_402_with_no_credit_pauses_the_run_with_no_credit_and_sends_nothing_more`,
  `::test_a_401_pauses_the_run_with_key_refused`, `::test_a_bug_fails_that_page_and_the_run_ends_partial`,
  `::test_continue_after_the_provider_recovers_reads_the_missing_pages_only_and_ends_done`): a 402 with no in-flight reason on page 4 of 10
  leaves the run paused with `failure.kind == "no-credit"`, three pages kept, nothing sent to that provider; Continue after
  the stub recovers reads pages 4 to 10 only; a bare `RuntimeError` fails that page and the run ends partial.
- `runner.pause.one-path` — **[PARTIAL]** (#6675, #5933) every pause for a cause goes through
  `execution/cancellation.request_pause` and settles in `_finish_as_paused` with `failure` set; no runner keeps a second
  paused state. Built: a person's Pause, the cap (`spend._ask_run_to_pause`), a rate limit (`retry._pause_the_run_for`), a dropped
  connection (`retry._pause_the_run_for_network`, `failure.network_pause_failure`; manager ruling 2026-11-30, the owner may change it:
  network is a pausing kind, never a failed run; *test:* `fichero-server/tests/unit/llm/test_a_dropped_connection_pauses_the_run_6354.py`),
  `no-credit` and `key-refused` (`retry._pause_the_run_for_credit`, `failure.credit_pause_failure`), `memory` after the hold gives up
  (`retry.pause_the_run_for_memory`, `failure.memory_pause_failure`; *test:* `test_pause_or_fail_is_the_tables_6675.py::test_a_run_paused_for_memory_settles_paused_with_a_memory_failure_and_continue_first`),
  the recipe run parking on the paused step (`recipes/runner.py::_park`; *test:* `fichero-server/tests/unit/recipes/test_recipe_parks_on_a_paused_step_6354.py`).
  Not built: `library-closed` and `export-folder-gone` pause job rows outside `request_pause` (`execution/jobs.py::_pause_for_close`,
  `_PAUSED_NOT_FAILED`), a second paused state. *Test:* `fichero-server/tests/unit/llm/test_rate_limit_backs_off_then_pauses_6584.py`
  (extend to each pausing kind).
- `runner.pause.continue-from-first-not-done` — **[PARTIAL]** (#6569, #6331, #6332) Continue on a paused run re-checks the
  cause, forgets the pause (`forget_provider_pause`: `forget_rate_limit_pause`, `forget_cap_stop`, `forget_credit_pause`), and takes up the first item not done; done pages
  are never re-read; Retry inside a run redoes only the failed pages and the step list updates. Built for the rate limit, the
  cap, no credit or a refused key, memory and network (`llm/retry.forget_provider_pause`; a plain run's Continue, `resume_workflow`, and the recipe row's,
  `recipes/runner.py`, both call the helper; *test:* `test_recipe_pause_5933.py::test_resume_on_a_recipe_parked_for_no_credit_forgets_the_pause_so_the_first_call_is_a_probe_6569`,
  `test_pause_or_fail_is_the_tables_6675.py::test_continue_after_the_provider_recovers_reads_the_missing_pages_only_and_ends_done`); owed for
  `library-closed` and `export-folder-gone` (job rows, not the run's pause); Retry inside a run redoing only the failed pages is cited by no test here
  (a batch's `execution/batch.py::retry_failed_items` exists). *Test:* `fichero-server/tests/unit/recipes/test_recipe_pause_5933.py`,
  `fichero-server/tests/unit/recipes/test_a_page_waits_for_its_inputs_6673.py` (extend: a continued run makes only the missing calls).
- `runner.pause.survives-relaunch` — **[PARTIAL]** (#6584; app half owed) a run paused for a cause is still paused after a relaunch, with its
  cause; the open continues only work that was running when the app quit. *Test:*
  `fichero-server/tests/unit/jobs/test_durable_5357.py`, the tests cited by `activity.relaunch.only-running-work-resumes`.
- `runner.ask.one-dialogue-per-cause` — **[PARTIAL]** (#6675, #6354) a pausing kind that needs the person (`no-credit`,
  `key-refused`, `cap-refused`, `images-refused`, `export-folder-gone`) raises ONE dialogue per cause and provider, whatever number of runs it pauses (Continue and Stop run act on all of them), from
  the one alert (`run.fail.alert-on-a-failed-run`): the provider, the key or account, the kind, the provider's own words
  (redacted), what is paused (run, step, pages done of total), and the buttons the table names (Open provider page,
  Continue, Stop run). A `rate-limited`, `network`, `memory` or `interrupted` pause raises no dialogue: the row says it and
  Continue enables when the wait is up. *Test:* `fichero/Tests/Unit/general/Views/RunFailureAlertTests.swift` (extend: a `no-credit`
  pause builds one prompt with those buttons; two pages meeting it build one prompt), `fichero/Tests/Unit/general/Models/CreditPausePromptTests.swift`
  (`oneDialoguePerCause`, `dialogueHoldsEveryRun`). Built for `no-credit` (`CreditPausePrompt.isCreditPause` reads `kind == "no-credit"` only); the other pausing kinds raise no dialogue yet.
- `runner.surface.page-failure-keeps-provider-diagnostics` — **[OK]** (#8268) a page that fails empty or declined keeps the facts that tell a provider's
  refusal from a fault of Fichero's own page rendering, in the failure's detail: OpenRouter's native finish reason, the upstream provider, the page
  (file and number) and the sent image's size and byte count. Only those named facts, each cut to one short line; never the image's data nor the
  model's text. *Test:* `fichero-server/tests/unit/workflows/test_pdf_provider_diagnostics_8268.py` (mocked OpenRouter metadata).
- `runner.surface.one-row-one-alert` — **[PARTIAL]** (#6354, #6597, #6599) the failure is shown in the Activity row (the
  kind's ≤ 8 row words and its fix button; `activity.pane.failure-with-its-fix-in-the-row`), in the opened run, and as the
  one alert; a job row never carries exception text (`activity.failure.no-raw-text-ever`). Built: `failed_reason` writes row
  words; the row's fix button has words; `failure` on every failed single job row, downloads and remote rows included
  (`GET /api/activity/jobs`). Not built: the generic prompt for a pausing kind other than `no-credit`.
  *Test:* `fichero-server/tests/unit/execution/test_failure_in_words_6212.py` (`test_the_jobs_list_serves_a_failed_row_with_its_failure`), `ActivityErrorRow` tests.
- `runner.no-fallback-without-asking` — **[OK]** (#5592, #6269) no runner substitutes a different model or reader for the
  one the step names: a step whose model cannot run says so and is skipped or blocked; the only fallback is the same card at
  a place the person accepted at Start (`ai.where.fallback-free-and-asked`). Built: the plan's `use-instead`; the read-a-page
  override honoured (#6269's model-choice half). *Test:* `fichero-server/tests/unit/recipes/test_fallback_free_and_asked.py::test_ai_where_fallback_free_and_asked_offers_a_free_place_and_applies_it_only_on_the_press`, `::test_a_paid_or_unpriced_place_is_never_offered`.
- `runner.cli-mcp.same-words` — **[OK]** (#6354, #6350) the CLI and MCP print the run's `failure` words, fix and
  actions; a refusal or a pause carries its typed shape intact. Built for a failed workflow run and a cloud refusal. *Test:* `fichero-cli/tests/test_cli_run_failure_words_6354.py`,
  `fichero-server/tests/unit/mcp/test_mcp_run_failure_6354.py`.
  Built: a job row paused for a cause (its way on is Continue) and a failed remote job, in `fichero activity jobs` and the MCP
  jobs answer.
  Built: a paused recipe run's cause. A recipe run parked on a step paused for a cause names it in its reason and carries the
  step run's `failure` on its live block (`LiveBlock.failure`); `fichero activity jobs` prints it with the command that
  continues it. *Test:* `fichero-server/tests/unit/recipes/test_recipe_parks_on_a_paused_step_6354.py`,
  `fichero-cli/tests/test_cli_run_failure_words_6354.py::test_a_parked_recipe_runs_cause_is_said_with_continue_as_its_command`,
  `fichero-server/tests/unit/mcp/test_mcp_run_failure_6354.py::test_a_parked_recipe_runs_block_reaches_the_caller_with_its_failure_intact`.

#### B. Inputs, models and empty results (the recipe's half, owned by `recipes-run.md` §13)

- `runner.inputs.page-waits` — **[OK]** (#6673; `recipes-run.steps.a-page-waits-for-its-inputs` owns it) a step runs on a
  page only when every step it needs finished on that page; a later step never "completes" on nothing. *Test:*
  `fichero-server/tests/unit/recipes/test_a_page_waits_for_its_inputs_6673.py`.
- `runner.models.fetched-first` — **[OK]** (#6673; `recipes-run.steps.models-fetched-before-the-step` owns it) every model a
  run's steps name is on this Mac before its step starts; a failed fetch blocks that step's pages under the download, the
  other steps run. *Test:* `fichero-server/tests/unit/recipes/test_models_fetched_before_the_step_6673.py`.
- `runner.models.blocked-never-polled` — **[OK]** (#6593; `activity.pane.blocked-under-its-blocker` owns it) work that needs
  a missing or broken model is `blocked` under the blocker's row and never picked and re-deferred. *Test:*
  `fichero-server/tests/unit/jobs/test_blocked_work_waits_on_its_blocker_6593.py::test_a_missing_model_blocks_the_embeds_on_one_download_and_the_lane_picks_none`, `::test_a_failed_download_keeps_them_blocked_and_a_finished_one_lets_them_run`.
- `runner.results.no-silent-loss` — **[OK]** (#6673, #6271, #4420) no runner drops an item it found without a word: Kraken's
  line without an outline is boxed and counted (`recipes-run.kraken.no-silent-line-loss`, built); a page a step skipped is
  counted and named with its reason on the step (#6271: 545 pages never segmented and counted done, built); a names run
  counts its "left out: no text" pages on its row (`engine.silent.pages-left-out-of-a-names-run`, built). *Test:*
  `fichero-server/tests/unit/llm/test_kraken_line_without_outline_is_boxed_6673.py`, `fichero-server/tests/unit/recipes/test_left_out_is_not_done_6271.py`.
  Built: #6271's skipped pages are counted and named on the step (`left_out`), never "already done".
  Built: a finished names run's row says the count and the reason ("Partial: 997 pages left out: no text", `run_account.done_row_words`); *test:* `fichero-server/tests/unit/workflows/test_entities_only_left_out_is_counted.py`. Both parts the text calls owed are built.
- `runner.results.a-vision-call-fails-with-its-cause` — **[OK]** (#8113) a reading or review step's vision call gets an answer or
  an error that names the cause: an empty image is refused before the model is called ("the image is empty (0 bytes)"), a
  401/403 says the provider refused the API key, and an empty answer carries the model, the provider and the raw finish reason; one
  log line per call records the model, the provider, whether a key was found and the image bytes. A failed step never takes the
  reading before it away: the page's text and its earlier transcription stay as they were. *Test:*
  `fichero-server/tests/unit/workflows/test_review_step_precise_errors_8113.py`.
- `runner.results.counted-done-only-with-a-result` — **[OK]** (#6271, #6673; `fichero-server/tests/unit/recipes/test_left_out_is_not_done_6271.py::test_a_page_with_no_lines_and_no_judgement_is_not_done_for_read_a_line_and_is_not_dropped`, `::test_find_lines_is_done_only_on_a_page_that_has_lines_and_a_page_without_them_stays_to_do`, `::test_every_page_left_out_as_blank_is_not_said_to_be_already_done`, `fichero-server/tests/unit/recipes/test_unread_lines_not_read_5758.py`) a page is done for a step only when the
  step's result is there (lines on the working pass, a reading on each line, a judgement "blank"); a page with no result and
  no judgement is neither done nor silent. Built for the steps §13 covers and for `read-a-line`'s done check against pages
  Kraken never saw (#6271).
  Built: `read-a-line`'s done check for a page with no lines (`test_left_out_is_not_done_6271.py`).

#### C. Each runner (what each must do; the owning spec is named)

- `runner.local.kraken` — **[PARTIAL]** (#6673, #6587, #6351; `ai/local-runtimes.md`, `recipes-run.md` §7 and §13 own the
  details) Kraken's segmenter and reader: a missing model is `model-missing` (blocked under the download), a model that
  will not load `model-broken`, a page that does not fit `memory` (shrunk and said, #6351), a line without an outline boxed
  and counted, an empty read named ("most lines came back empty"), an exception on a page `unexpected` for that page only;
  resident models are released only when idle or before another heavy model, never under a run's own stage. Built: the
  outline fix, the empty-lines words, the fetch before the step, one heavy model in sequence. Owed: Kraken's own
  reliability measured (`recipes-run.kraken.reliability-measured`); the unit tests that need a downloaded model (#6587).
- `runner.local.spacy` — **[PARTIAL]** (#5359, #6236; `runtime.spacy.*` in `ai/local-runtimes.md`) a pipeline not on this
  Mac is `model-missing` (blocked, downloaded as data), a pinned pipeline is never swapped, a page past its time limit is
  left out with its reason and the step goes on (`recipes-run.reliability.a-page-never-spins-silently`). Owed: the names
  step's spaCy call as a row of its own, so a waiting page says what for (#5359).
- `runner.local.embedder` — **[PARTIAL]** (#4395, #6591, #6593; `engine.silent.embedding-fails-every-write`,
  `recipes-run.engine.embedder-child-*` own it) the search model that cannot load is said ONCE (`model-broken`, health
  `degraded`, the embed job blocked with "Download again"), never a warning per write; a model not downloaded is fetched by
  the app's download job while the embed waits; the embed lane waits while a run's Kraken stage has pages. Built: the ledger
  entry, the blocked state, the lane wait; no embedding while a recipe run is going (owner ruling 2026-11-30, #7187): the reader stays
  loaded between pages and the one bulk embed follows the run (`fichero-server/tests/unit/llm/test_kraken_and_embedder_never_resident_together_perf1.py::test_a_recipe_run_between_pages_keeps_kraken_and_the_embedder_waits_7187`).
  Owed: the Activity row's "waits for" reason for the held embed; the Swift rows for `degraded`; `installed` only after a load check in
  Settings (#6591).
- `runner.local.embedder-yields-to-the-run` — **[PARTIAL]** (#7187, #7208; extends `runner.local.embedder`; answers the
  question of 2026-12-14 from the runner-solid step) "embedding in the background, at a lower priority" while a recipe
  reads means the embed YIELDS to the run, never that it runs beside it: the owner ruling of 2026-11-30 (#7187, above),
  Ruling 5 of `recipes-run.order.search-entities-once-at-the-end` and `runner.memory.one-heavy-model` all keep the search
  model from loading while a recipe run is going, on every Mac. The lowest priority is the embed lane waiting for the run
  and its one bulk embed after it. Kraken and the embedder never take turns: the reader is never released for an embed
  while a run is going, and an embed in flight when a run's page wants Kraken (a hand-started embed with no run going, which
  runs at once) holds that page for at most 5 s, after which the page is deferred as before. A page waits on the embedder
  only in that case. Built: the run predicate on the release (`jobs.py` `_kraken_pages_in_flight`) and the 5 s wait in the
  Kraken load (`kraken_runtime.py`). Owed: the #7208 speed figure for real Kraken, `fichero-server/scripts/bench_runner_kraken.py`
  over a 100-image fixture before and after, on the real Mac (the figure of 2026-12-05 used a stub reader). *Tests:*
  `fichero-server/tests/unit/llm/test_kraken_and_embedder_never_resident_together_perf1.py::test_a_recipe_run_between_pages_keeps_kraken_and_the_embedder_waits_7187`,
  `::test_a_hand_started_embed_with_no_run_going_runs_at_once_7187`, `::test_kraken_loads_the_moment_an_embed_lets_go_of_the_embedder_7208`,
  `fichero-server/tests/unit/scripts/test_bench_runner_kraken_7208.py`.
- `runner.local.embed-once-the-run-settles` — **[OK]** (#8112; owner rulings 2026-12-18; extends `runner.local.embedder-yields-to-the-run`) the unit that triggers an embed is the whole recipe or workflow run, never a step. While a run is writing text, the embeds of the documents it covers are collected, not queued. They are queued once, one per document, on its final text, when the run's LAST step has finished, or when the run stops without completing (it fails, is cancelled or is paused), for each document that has settled text by then. A step's output is never embedded: Read is several steps (find regions, find lines, recognise with Kraken, correct), and none of them queues an embed. This holds for every run, a hand-started Kraken workflow as much as a recipe with a Search stage. *Tests:* `fichero-server/tests/unit/execution/test_embed_once_the_run_settles_8112.py`: `test_a_multi_step_reading_run_over_n_documents_queues_n_embeds_after_its_last_step_and_none_during`, `test_a_twenty_page_run_queues_one_embed_per_document_after_it_ends_not_twenty`, `test_a_run_that_fails_at_step_3_of_5_queues_one_embed_per_settled_document_after_it_stops`, `test_a_cancelled_or_paused_run_queues_the_embeds_of_its_settled_documents`. Built: a workflow save passes its run id to `derivatives.queue_embedding`; a page saved by a recipe step is held under the recipe's run (`recipe_run` on the step's state) and queued when `end_search_watch` ends the recipe, a hand-started workflow's under its own run, queued by the run's `finally`; a failing release is logged and never skips the run's cleanup. A recipe with a Search stage still leaves its covered pages to Search (`runner.leave_embed_to_search`, #6126). Recipe-level case: `test_a_recipe_without_a_search_stage_holds_its_steps_pages_until_its_last_step`. **Built (#8220):** a line a step writes (`representation.create` under the run's id) holds its page's re-embed AND its names re-read the same way, both queued once as background work when the run ends, not as a person's `correction` 5 s after each write; a person's edit with no run queues at once (`fichero-server/tests/unit/execution/test_a_recipe_line_write_queues_no_reembed_until_the_run_ends_8220.py`: 3 writes of 5 pages queue 0 jobs while live, 5 embeds and 5 names re-reads after; before, 15 re-embeds and 15 names re-reads were queued during the run). **Not built (needs the owner's change to the 2026-11-19 rule and its tests):** Kraken and the embedder evicting each other only under memory pressure.
- `runner.local.mlx` — **[PARTIAL]** (#5267, #4973, #5221; `ai/local-runtimes.md` §C, `settings.local-model-refused-before-it-loads`)
  a served MLX or oMLX model is refused BEFORE it loads when this Mac cannot hold it (`memory`, with smaller models that fit
  named), is `runtime-unavailable` in a build that cannot install it, is loaded once per engine and released before Kraken;
  a page the model answers empty or malformed is `model-error` for that page. Owed: the end-to-end smoke that proves each
  runtime works (#5267); the honest runtime status the app reads (`runtime.status-from-the-endpoint`, BROKEN).
- `runner.local.apple` — **[PARTIAL]** (#6288, #5859, #4629; `ai/local-runtimes.md`, `source/models-chains-and-projects.md`)
  Apple Vision, Apple Intelligence and Foundation Models: an unsupported Mac or a model not ready is `runtime-unavailable`
  before the step; a worker that stops on a page is `model-error` for that page and is said ONCE per run, never 13 times;
  the plan never routes handwriting to a print reader (#5451). Owed: the root cause of the stopped worker (#6288).
  Built: a stopped worker's failure names the signal or exit code when the engine forked the worker itself; a seed-forked
  worker's end is not visible to the engine, so it names none.
- `runner.local.whisper-yolo-opencv` — **[PARTIAL]** (#4628, #5525, #6592; `ai/local-runtimes.md`) Whisper, YOLO and the
  OpenCV steps (image preparation) raise the same kinds: a missing model `model-missing` with a download that reports its
  bytes (#6592), a build that cannot install it `runtime-unavailable`, a page that fails `model-error` for that page. Today
  their failures reach the row as text. Built: their downloads report bytes as they come (`llm/local_models.py::_run_download`,
  `_watching_growth`; *test:* `fichero-server/tests/unit/llm/test_every_download_reports_bytes_6592.py::test_a_stub_download_writing_ten_chunks_reports_rising_bytes`).
- `runner.cloud.provider` — **[PARTIAL]** (#6675, #6671, #5944, #6569; `ai/where-models-run.md` `ai.where.one-retry-policy`,
  `ui/activity-pane.md` `activity.limits.*` own the numbers) one retry layer (`llm/retry.resilient` over
  `circuit_breaker.call_with_breaker`): a 429 or in-flight budget backs off honouring Retry-After and pauses after
  `RATE_LIMIT_PAUSE_AFTER` spent calls; a 402 with no credit, a 401 and a key limit PAUSE and ask (the pause built, the ask for `no-credit` only, #6675); a 5xx or a
  dropped connection backs off then pauses as `network` (built for a dropped connection; a 5xx is not a network pause); a 404 or a refused request fails the page as `model-error`;
  one cap of calls in flight per provider across every run; LangChain's own retries off behind the breaker (built, #5944).
  Built: LangChain's own retries off (`max_retries=0`) with a call sent at most 5 times by the breaker, the classification, the in-flight budget as a slow-down, the per-provider cap, the rate-limit pause,
  the credit and key pause (`llm/retry._pause_the_run_for_credit`), the dropped-connection pause (`llm/retry._pause_the_run_for_network`). *Test:*
  `fichero-server/tests/unit/workflows/test_in_flight_budget_6671.py`, `test_rate_limit_backs_off_then_pauses_6584.py`, `test_pause_or_fail_is_the_tables_6675.py`,
  `test_a_dropped_connection_pauses_the_run_6354.py` (`::test_a_server_error_is_not_a_network_pause` pins that a 5xx does not pause).
- `runner.cloud.batch` — **[PARTIAL]** (#5940, #6251; `source/recipes-run.md` owns it) a provider batch's
  errored or expired lines fail only their pages (`model-error`), a batch the account cannot pay for pauses as `no-credit`,
  a batch id the provider forgot replans its pages; Stop cancels at the provider and keeps what came back. Built against
  fakes; no real run yet.
- `runner.remote.mac` — **[GAP]** (#5951, #5592; `ai/where-models-run.md` §2.2, `compute/targets-and-connection.md`) another
  Mac is an endpoint place with an account state from a real probe; a Mac that stops answering mid-run is `network` for the
  pages it held (they pause, not fail), and the row names the Mac. Nothing today pauses for it.
- `runner.remote.cluster` — **[PARTIAL]** (#5457, #5740; `compute/hpc-runner-acenet.md` `compute.hpc.failure-states-in-words`
  owns it) a Slurm task's `sacct` state is said in words and mapped onto the table; a failed task fails only its pages;
  NODE_FAIL/PREEMPTED retry once, OUT_OF_MEMORY and TIMEOUT retry with a smaller slice, a task that fails twice is set aside
  and offered as "Read these pages again"; a login that lapses (MFA) pauses the watch and says so. Built: the words from
  `sacct`; owed: the retries, the pause on a lapsed session, the row under its recipe step (#5740).
- `runner.remote.hf-jobs` — **[PARTIAL]** (#5398, #5412, #5740; `training/hf_jobs.py`, `remote_read/job.py`) a Job that
  cannot start for want of a token is `key-refused`, one the account cannot pay for `no-credit`, a Job killed mid-way
  `interrupted` with its shard resent once; a cancel before submit sends nothing (#5412, owed); the row sits under its
  recipe step with far-side state, shards and cost (#5740, owed).
- `runner.download` — **[PARTIAL]** (#6592, #5649, #6591) every model download is a `download-model` job that reports its
  bytes and time left, resumes at launch whichever project started it (#5649, owner's ruling owed), and marks a model
  `installed` only after a load check; a failed download is `network` (Retry) or `model-broken` (Download again), never
  silent. Built: bytes on every download (`llm/local_models.py::_run_download`; *test:* `test_every_download_reports_bytes_6592.py`), a download that
  gave up is `network` (`KindedFailure`; *test:* `test_runner_failure_paths_6354.py::test_a_download_that_gave_up_classifies_as_network`).
  Owed: the resume at launch whichever project started it (#5649), `installed` after a load check (#6591).
- `runner.security.yolo-weights-pinned` — **[OK]** (#6697; `fichero-server/tests/unit/llm/test_yolo_pinned_and_hashed_6697.py::test_a_file_whose_hash_differs_is_refused_and_never_reaches_yolo`, `::test_the_download_names_a_commit_revision`) the YOLO
  layout weights are a pickle: the download names a commit revision, and a file whose sha256 differs from the pinned one is
  refused as `model-broken` and never reaches `YOLO()`.
- `runner.security.socket-and-keychain` — **[OK]** (#6704, #4818; `fichero-server/tests/unit/security/test_keychain_write_and_socket_mode_6704.py::test_the_uds_socket_is_0600_after_bind`, `::test_the_secret_goes_on_stdin_never_argv`, `::test_security_is_called_by_absolute_path`, `::test_httpx_and_httpcore_do_not_log_request_urls_at_info`)
  the engine's Unix socket is mode 0600 right after bind; the keychain write passes the key on stdin (`security -i`), never
  argv, and `security` is run as `/usr/bin/security`; the engine's `httpx` and `httpcore` loggers sit at WARNING so no request
  URL is logged at INFO.

#### D. Memory, and the Mac staying usable

- `runner.memory.one-heavy-model` — **[OK]** (#6000, #6673; `recipes-run.memory.one-heavy-model`,
  `recipes-run.memory.one-heavy-model-in-sequence` own it) one heavy model resident at a time on a Mac of 16 GB or less;
  the embed lane waits while a run's Kraken stage has pages; Kraken's models are never released for an embed or a thumbnail
  while its stage has pages left. *Tests:* `fichero-server/tests/unit/jobs/test_one_heavy_when_memory_tight.py`,
  `fichero-server/tests/unit/execution/test_one_heavy_model_in_sequence_6673.py`.
- `runner.memory.background-embed-never-unloads-a-user-run` — **[OK]** (#8112; owner 2026-12-18, build 2026.12.17.2) background embedding never runs while a run a person started with a heavy model (Kraken, a local reader) is going, and never makes that run's model unload: the run's model is loaded once for the whole run, and the embed jobs wait, are shown waiting with the reason (`activity.lane.held-embed-says-why`), and run after it (`runner.local.embed-once-the-run-settles`). This holds whatever the memory budget: an embed never takes a running run's memory, even on a Mac where both would fit. Built: the embed lane is held while a page is in Kraken's gate or a recipe run is running (`jobs._kraken_pages_in_flight`, `runner.local.embedder-yields-to-the-run`). Cause found: a hand-started Kraken workflow is not a recipe run, so between two of its pages the gate was empty and the embed queued by each page's save took the gap. *Test:* `fichero-server/tests/unit/execution/test_background_embed_never_unloads_a_user_run_8112.py`, `test_with_a_fake_kraken_and_a_fake_embedder_under_a_small_budget_kraken_loads_once_and_the_embeds_run_after`. The test drives the real scheduler with a fake Kraken runtime whose resident model is evicted by the lane's release path and by the fake embedder's load, and asserts one load, no eviction while the run's pages go, and the embeds after the last page. Built: each page's embed is collected until the run settles, so none is queued in the gap between two pages.
- `runner.memory.vision-renders-one-page` — **[OK]** (#8268) a cloud vision read of one page of a PDF draws only that page (Quartz, 300 dpi) and keeps no
  other: a 153-page A4 manuscript used to hold every page's bitmap at once (about 5 GB) before the model saw one. *Test:*
  `fichero-server/tests/unit/workflows/test_vision_data_uri_off_the_loop.py::test_a_requested_page_is_the_only_page_rasterized` (a generated 153-page
  PDF, page 117 asked, one page drawn, the page 117 marker comes back).
- `runner.memory.region-of-a-pdf-page-is-drawn-from-its-book` — **[OK]** (#8268) a region (band) of a PDF page child, which has no picture file, is cut from the page drawn out of its book, and only the band is drawn (200 dpi), never the whole page. *Test:* `fichero-server/tests/unit/media/test_region_crops.py::TestAPdfPageParent::test_a_band_of_page_two_carries_only_its_own_marker`.
- `runner.surface.a-declined-pdf-page-keeps-the-others` — **[OK]** (#8268) a whole-PDF vision read keeps the pages that were read when one is declined: the result carries `page_failures` naming the failed page, with a note and a warning, so two successes and one actionable failure come back. *Test:* `fichero-server/tests/unit/workflows/test_review_step_precise_errors_8113.py::test_a_declined_middle_page_keeps_two_successes_and_one_actionable_failure`.
- `runner.import.a-pdf-is-every-one-of-its-pages` — **[OK]** (#8268) importing a PDF makes one page child for every page pdfium counts, whether or not text
  extraction worked: a scan with no text layer used to stay one document and setup counted "Pages 1" for 153. An extractor that returns fewer pages than
  pdfium is filled with blank children, and the pages created announce a library change so the cached Start plan counts them. *Test:*
  `fichero-server/tests/unit/importers/test_pdf_import_page_count.py` (image-only PDF with failed extraction, a short split, the generation moving).
- `runner.memory.hold-not-kill` — **[PARTIAL]** (#6075, #4987; `activity.throttle.hold-when-swapping`,
  `recipes-run.memory.hold-when-paging` own it) new heavy work is held while the Mac pages; a hold that outlasts its
  patience becomes a `memory` pause with the row saying so, never a killed engine. Built: the hold; a page of a run held
  for memory for `throttle.MEMORY_HOLD_PATIENCE_SECONDS` (ten minutes) asks its run to pause, and the paused run records a
  `memory` failure with Continue first (`retry.pause_the_run_for_memory`, `failure.memory_pause_failure`; *tests:*
  `fichero-server/tests/unit/jobs/test_kraken_holds_under_swap_and_pressure_6075.py` for the pause at patience,
  `fichero-server/tests/unit/llm/test_pause_or_fail_is_the_tables_6675.py` for the paused run's `memory` failure with Continue
  first and for Continue forgetting the pause). Owed: the first paging reading
  reading the previous sample from the run's record, the popover's paging line beside the pause, the measured ceilings
  (`recipes-run.memory.peak-ceiling-per-model-kind`).
- `runner.memory.recorded` — **[OK]** (#6673; `recipes-run.memory.recorded-per-step` owns it) each step records the Mac's
  RAM, the engine's peak, swap, pressure and model loads and unloads, in the run's record and in Save Logs for Support.
  *Test:* `fichero-server/tests/unit/recipes/test_memory_recorded_per_step_6673.py`.
- `runner.measured.runtime-matrix` — **[PARTIAL]** (#6675) every runtime the engine has is measured on the real Mac, not stubbed:
  `scripts/runtime_matrix.py` runs a fixed sample of 5 public test-fixture page images through each runtime's own entry
  point (Kraken segment, Kraken read, MLX vision read, the embedder, spaCy names, YOLO, OpenCV preprocessing, Whisper,
  Apple on macOS 27+), twice in a row, on a scratch state dir and library (never the app's). Per runtime it records: ran
  ok or failed (the failure kind and words from the kinds table), seconds per page with the first page (cold load)
  separate, peak RSS, and how many times the model was loaded across the two passes (1 is right; 2 or more means it
  unloads between pages), plus the Mac's chip, RAM, macOS and free memory at the start. `--remote hf-jobs|cluster` is a
  dry-run only, never a paid job. Output: one JSON file and a Markdown table on stdout; exit 0 even when runtimes fail.
  *Acceptance:* with every runtime stubbed (one ok, one failing, one loading twice) the table and JSON name each result.
  Built: the script, with every runtime stubbed in its test; the MLX model is loaded once per process, and the embedder row runs with `FICHERO_EMBED_IN_PROCESS=1` so its peak RSS includes the model. Owed: Apple (no Python entry in the engine), and counted loads for MLX (read through `mlx_vlm` directly) and Whisper.
  *Test:* `fichero-server/tests/unit/scripts/test_runtime_matrix.py`. `Spec-change: owner, the runtime matrix`.
- `runner.soak.drives-the-real-engine` — **[PARTIAL]** (#6732) a run of 5000 pages finishes overnight, whichever place does each step.
  `scripts/soak_run.py FOLDER [--limit N] [--steps segment|regions|read] [--place local|mlx|google-dry] [--kill-at N]` starts the
  real engine on a socket with a scratch state dir and library (never the app's), imports the images, starts the recipe and polls
  the run, recording per minute pages done, pages/hour, the RSS of the engine and its children, swap, failures by kind and model
  loads, into one JSON and a Markdown summary. `--kill-at N` kills the engine once N pages are done, starts it again and checks no
  page fewer is done. `--place google-dry` never starts the run: it prints the plan's cost per 1000 pages. Files with the same
  name from different folders are uploaded under unique names, so none is dropped. Exit 1 when a page is
  lost or done twice (counted from the run's per-step account, as the API names no page ids), the run ends failed or cancelled,
  no page is done for 5 minutes (the report is written first, the soak never polls on), memory grows past 100 MB/hour after
  warm-up or the peak passes 5500 MB, or 5000 pages would take over 10 hours. Owed: the manager's run on the iMac and the 8 GB M1
  over 5000 real pages; a per-page ledger. *Test:* `fichero-server/tests/unit/scripts/test_soak_run_6732.py`.
- `runner.soak.google-reading-efficiency` — **[OK]** (#6732) the cloud line reader, with a fake Gemini client and no spend, sends
  16 lines a request, never a line picture twice, at most four requests at once for a page and no more at once than the provider's
  slot cap across the engine, retries a 429 after at least its wait (the Retry-After header, or Gemini's `retryDelay` in the error body) and a 5xx with a growing back-off, and does not retry a
  400; a page already read is not sent again (`source.recipe.done-is-not-redone`). *Tests:*
  `fichero-server/tests/unit/llm/test_google_reading_efficiency_soak.py`,
  `fichero-server/tests/unit/recipes/test_start_stop_restart_resumes.py`.
- `runner.soak.mlx-reading` — **[OK]** (#6732) the local MLX reader's model server is started once for a run of many pages (and once
  more after a crash), pages stream through the read slots one at a time on an 8 GB Mac, and the weights plus the reads in flight
  stay inside half the Mac's memory. *Test:* `fichero-server/tests/unit/llm/test_mlx_reading_loads_once_and_streams.py`.
- `runner.mac.stays-usable` — **[PARTIAL]** (#5819, #6230, #6263; `activity.throttle.use-means-slower`,
  `activity.throttle.in-use-slows-to-half` own it) automatic work goes on while the person uses the Mac, at half the
  performance cores and background QoS; a run the person started begins at once, throttled, never waits for Run now
  (#6263). Built: the one in-use rule; a started run's step is never held for use or battery, only for memory or heat (*test:*
  `fichero-server/tests/unit/execution/test_started_run_begins_at_once_6263.py`); an import's automatic Kraken reads on half the
  performance cores at utility QoS. Owed: other automatic work in use still drops to the lowest QoS class (#6230), and the
  Air's step hold of #6263, not reproduced.

- `runner.speed.kraken-cpu` — **[GAP]** (#7335, #7329; `recipes-run.speed.kraken-pages-at-once` owns it) on an 8-core Mac a Kraken step
  holds the engine tree at 500% CPU or more and does at least 4 times the baseline's pages a minute, in one model load.
  Baseline: 110% CPU, about 1 page a minute (the owner's M1 Pro). *Test (to write):* the soak (`runner.soak.drives-the-real-engine`)
  records the engine tree's CPU % per minute and fails below 500% on 8 cores; test_soak_run_cpu_7329
  for the recording.
- `runner.speed.gpu-use` — **[GAP]** (#7335; `recipes-run.speed.gpu-first` owns it) the soak records, per torch step, the device used, the
  reason when it is the CPU, and the GPU and CPU use of the engine tree over time, in the real app as well as the dev engine; a step
  that runs on the CPU with no reason recorded fails the soak. Baseline: MPS 11 s against CPU 13 s a page at batch 1. *Test (to
  write):* test_soak_run_device_columns_7335.
- `runner.speed.calibration-per-place` — **[GAP]** (#7335; `recipes-run.speed.calibrated-per-place` owns it) a Mac, Hugging Face Jobs and a
  cluster each run the model's calibration on first use and keep the choice per machine, model and Kraken version; the run's
  record carries the device, batch size, pages a minute and the reason, and a run on a place with no saved choice calibrates before
  its first page. *Test (to write):* test_run_record_names_the_calibrated_setting_7335.
- `runner.speed.stage-gap` — **[GAP]** (#7329; `recipes-run.speed.pages-flow-between-stages` owns it) the soak records, per step,
  the seconds with no page of the run working between one step and the next, and the report names a gap over 5 seconds while a page was
  ready. Baseline: not measured. *Test (to write):* test_soak_run_stage_gap_7329.
- `runner.speed.load-vs-work` — **[GAP]** (#7329; `recipes-run.speed.model-loaded-once-per-run` owns it) the soak and
  `scripts/runtime_matrix.py` record, per step, the seconds of model load against the seconds of work, and the model loads of the
  run; more than one load of a heavy model in a run fails the soak. Baseline: 65 s of wall time for 8.7 s of work. *Test (to write):*
  test_soak_run_load_vs_work_7329.
- `runner.speed.cloud-pages-a-minute` — **[GAP]** (#7336; `recipes-run.speed.cloud-in-flight` owns it) the soak records, per cloud
  step, requests in flight, tokens a page and cached tokens, and a cloud review runs at least 5 times the baseline's pages a minute
  at the same or lower cost. Baseline: 19.7 s a page, about 12.8k tokens a page, none cached. *Test (to write):*
  test_soak_run_cloud_columns_7336.
- `runner.speed.perf-log` — **[GAP]** (#7329; `recipes-run.speed.perf-record` owns it) the soak reads the run's perf record (per step and
  per page: seconds, CPU and GPU %, memory and swap, model loads, device and batch with the reason, tokens in, out and cached, USD, waits
  and their cause) and fails a run whose record lacks a column or has a wait with no cause; the same record is in Save Logs for Support
  and over MCP. Baseline: no per-page record. *Test (to write):* test_soak_run_reads_the_perf_record_7329.
- `runner.mac.stays-usable-while-fast` — **[GAP]** (#7329; extends `runner.mac.stays-usable`) while the cores are in use by a run the app
  takes under 2% of a core for its Activity window (`recipes-run.speed.activity-window-cheap` owns it) and the person's own throttle
  (half the performance cores, background QoS) still applies when the Mac is in use. Swap is allowed; lag is not: the soak's main-thread hitch probe reads under 100 ms while the run uses the machine flat out (`recipes-run.speed.mac-stays-responsive`). *Test (to write):* the soak's
  `runner.speed.activity-cpu` row.

#### E. The hand-run paths (the context menus, the workflow bar, the recipe runner)

- `runner.hand-run.same-contract` — **[PARTIAL]** (#6349, #6354, #4961, #4963) a run started from a context menu
  ("Run the Recipe on This Folder…", Read, Find Lines, Read Again, Retry, Describe, Translate), from the workflow bar or
  from the selection runner goes through the same lane, the same table and the same pause path as a recipe's step; a
  refusal before Start is the typed refusal alert; a failure mid-run is the one alert; a start that resolves to nothing says
  so in words (never "resolved to 0 processable files" from the workflow row itself, #4961); the bar sends no model override
  a workflow cannot take (#4963). Built (uncompiled): the typed refusal on the hand-run paths; Start and the folder's run show
  the engine's refusal where pressed; a workflow that cannot start is titled for a run, never "Import Error"; a chain the app
  cannot follow says so; a batch run with an empty scope, no project or a workflow not in the library says so; a Stop or a
  Continue the engine refuses is shown; the workflow row is no scope (#4961); the bar sends no model override to a workflow
  that takes none (#4963); the bar says when a pinned model is not sent to a workflow that takes none (#4963). Owed:
  the mid-run alert, the bar's model control disabled with its reason.
- `runner.hand-run.redo-selection` — **[PARTIAL]** (#6744, #6602) "Run a Step Again on the Selection" in a library row's
  context menu (`RunStepAgainOnSelectionMenu`) runs the chosen step on the selected folders and items as one run: the pages
  are the selection with each folder expanded to its files (`RecipeFolderScope.redoPages`, once, no duplicates). The menu
  shows when more than one row is selected or the clicked row is not a folder. A redo start sends its chosen steps as
  `steps` (`RecipeSetupStore.start`), so the engine runs those steps alone; `save` reloads `redoSteps` after a successful
  save. A refused Start, or a refused folder run, shows the engine's words in `RunRefusalAlert`. Tests:
  `RedoScopeTests`, `RunRefusalAlertTests` (the words), the `steps` expectation in `RecipeSetupStoreTests`
  (uncompiled); owed: a test of the menu's visibility rule and of `RunRefusalAlert.show` (a platform alert, no seam).
- `runner.hand-run.run-on-pages-from-three-places` — **[PARTIAL]** (#7112, owner 2026-11-28) a recipe or one step can be run on the current page, on the selected pages, and on the selected documents or items of the Items pane, the sidebar and the page strip, from the Page and Item menus (with a shortcut), from the context menu on pages and items, and from a labelled Run… button in the Source and Reader panes' bar. All open the same sheet as the segment outline's (`segment-actions.run-sheet-from-the-outline`): recipe or step, model, input reading, and the cost of a cloud model. It sends `POST /api/recipes/project/start` with `documents` (and `steps`, `model`) through the existing recipe runner, as an Activity job; a refusal or failure shows the alert. *Tests:* `test_run_step_input_reading_7112.py::test_a_run_on_pages_is_scoped_to_them_and_uses_the_chosen_model` (a run scoped to pages with the chosen model), `RunSheetScopeTests` (each entry point opens the sheet with its scope). *Built:* the sheet from Run Step… in the library, sidebar and page right-click menus and Page › Run Step… (on the key window's selected pages); pages send `redo` and `documents` with `model`. *Not built:* the current-page entry, the Source and Reader panes' Run… button and the page strip menu.
- `runner.hand-run.never-swallowed` — **[PARTIAL]** (#3931, #6602) no hand-run path drops the engine's error body: every
  `.undocumented(statusCode, _)` site that starts work reads the engine's `detail` and shows its words (182 sites drop it,
  #3931); a refused grant shows the engine's reason (#6602). Built (uncompiled): Start, the folder's run, the batch service
  (`BatchServiceError.engineRefused`), a provider that fails to add and a model that fails to delete. Owed: the remaining
  run-starting `.undocumented` sites.

**What makes each hand-run path unreliable, and the fix** (folded from the 2026-11-18 plan; the line numbers are
those of 2026-11-18, and the behaviours above say what has been built since):

**The context menus that run things.** "Run the Recipe on This Folder…" and "Run a Step Again on This Folder"
(`FocusedCommandButtons+Recipe.swift:190-232`) open Set Up when the start is refused and say nothing at the menu; Project
› Start's refusal is a silent `guard` (`:145`); Find the Documents writes the error to a store nobody traced to a view
(`:304-305`); Run Workflow on Selection labels a start failure "Import Error" (`ContentViewModifiers.swift:135-141`); a batch
run with an empty scope logs and returns (`LibraryView+BatchWorkflow.swift:76-80`); Duplicate and Make Alias log only
(`LibraryView+ContextMenu.swift:183, 206`); Translate shows no progress (`isTranslating` never read). What is right: Run
Workflow's submenu says "Models unavailable" and "needs API key" in place (`RunWorkflowSubmenuItems.swift:46-74`); Stop and
Read Again report the engine's words (`FocusedCommandButtons+Activity.swift:38-52`); a cloud refusal before Start is the
typed alert. Fix: Step 3.2 (every start path shows the engine's refusal; every failure mid-run is the one alert of Step 1.3).

**The workflow bar.** The chain's start says the right things (`Models/ChainRunWords.swift`), but a step that cannot be
realised just turns its chip red (`ContentView+WorkflowChainEngine.swift:299`), the poll swallows errors and ends silently
at four hours (`:389-425`), Stop's failures are logged (`:277`), auto-save failures are logged (`ContentView+WorkflowActions.swift:155`),
and a model pin the tool cannot take is dropped so the sentence shows a different model (`:27-97`). A run started while a
workflow row is selected takes the workflow as its scope (#4961); the bar sends an override to workflows with no
language or vision node (#4963). What is right: the step chip's "This step failed — double-click to see why" and its
popover (`WorkflowBar+ChainRail.swift:374`, `WorkflowStepInspectPopover.swift:184-208`); Compare's failed capsules with their
reasons (`WorkflowBar+Compare.swift:159-182`). Fix: Step 3.2 for the scope and override bugs and the silent paths; Step
1.3 for the alert.

**The recipe runner.** The engine's half is the most solid: batches, checkpoints, resume, pause, a page waits for its
inputs, models fetched first, memory recorded (all §13 [OK]). What breaks it is the failure kinds that still fail the run
(no credit, a key), the zero-output page (#6271), the vision path's own breaker, and the app: the summary's words exist but
the alert is unwired, the Start guard is silent, "Done with failures" is a `Partial` glyph with no words in the table when
the reason runs past eight words. Fix: Steps 1.1 to 1.3 and 2.2; the load leg (`recipes-run.reliability.hundred-pages-finish`)
run on the M4 with a provider stub that runs out of credit at page 40.

#### F. The engine: one failure, on the run (carried from the former failure-alerts spec, 2026-11-18)

- `run.fail.kinds-table` [OK] (#6354; `fichero-server/tests/unit/llm/test_run_failure_kinds_6354.py`; the page's category is its kind's row in `llm/failure.page_reason`, `::test_a_pages_category_is_its_kinds`, `::test_the_typed_reading_is_the_tables_and_none_without_a_type`) — `llm/failure` holds `RunFailure` (`kind`, `words`, `fix`, `actions[]`
  of `{kind, control?, usd?, retry_after_seconds?}`, `provider`, `model`, `step`, `pages_done`, `pages_total`,
  `exception_type`, `detail` (the error's first line, redacted as in C), `refusal: CloudRefusal | None`) and one function
  `classify(exc, text, *, step, provider, model, done, total) -> RunFailure` that is the table above. `_typed_failure` and
  `_classify_provider_error` call it (the per-page `error_category`/`error_hint`/`error_action` stay as they are, now
  from the same table, so a page's reason and the run's agree). Tests:
  `fichero-server/tests/unit/llm/test_run_failure_kinds_6354.py` (each row of the table from its exception; a 401
  under `httpx` words is `key-refused`; a bare `RuntimeError("boom")` is `unexpected` with `exception_type` `RuntimeError`;
  no answer is ever `unknown`; the words name the provider's display name, never the breaker's internals).
- `run.fail.run-carries-its-failure` [OK] (#6354; `fichero-server/tests/unit/workflows/test_run_carries_its_failure_6354.py::test_a_stub_provider_raising_each_kind_leaves_the_row_the_status_route_and_the_jobs_list_agreeing`, `::test_a_run_that_was_paused_by_a_person_has_no_failure`, `fichero-server/tests/unit/recipes/test_recipe_run_carries_step_failure_6354.py`) — when a run ends `failed` the runner stores `failure` (the
  `RunFailure`, JSON) on the run row beside `error` (the words stay `error`, so nothing that reads `reason` changes);
  `GET /api/workflow-execution/threads/{id}/status` serves `failure`; `GET /api/activity/jobs` serves it on the failed
  `BackgroundJob` (`failure: RunFailure | None`); a recipe run whose step's run failed carries that run's `failure`
  with `step` filled, its `reason` stays `outcome_why`'s words. A run paused at a cap or by the images rule carries the
  `cap-refused`/`images-refused` failure with its `refusal`, state `paused`. A run paused by a person or by shutdown
  carries none. An OpenAPI regen. Tests:
  `fichero-server/tests/unit/workflows/test_run_carries_its_failure_6354.py` (a stub provider that raises each kind;
  the row, the status route and the jobs list agree; a paused-by-person run has `failure: null`),
  `fichero-server/tests/unit/recipes/test_recipe_run_carries_step_failure_6354.py`.
- `run.fail.one-failure-per-attempt` [OK] (#6354; `fichero-server/tests/unit/workflows/test_run_carries_its_failure_6354.py::test_three_failing_calls_leave_one_failure`, `::test_a_retried_run_is_not_failed_and_a_second_failure_is_a_new_one`) — the retry layer's own retries (`llm/retry.py`, `page_retry`) and a
  page's failure write no `failure`; only the run's end does, once; a run retried through Retry / Read them again that
  fails again gets a new `failure` and a new `failed_at`, so the attempt is told apart by `id@failed_at`
  (`activity.jobs.failed-at`). Tests: `fichero-server/tests/unit/workflows/test_run_carries_its_failure_6354.py`
  (three calls fail, one `failure`; a retried run has two attempts, each with its own `failed_at`).
- `run.fail.failed-stream-event` [OK] (#6354; `fichero-server/tests/unit/workflows/test_failed_event_carries_failure_6354.py`; `workflow_failed` is the activity stream's event, its `failure` JSON text in `metadata.failure`; the `error` and `systemic_error` events and the `complete` event of a run whose every file failed carry it too) — the execution stream's `workflow_failed` event (and `systemic_error`)
  carries `failure`, so a client on the stream need not poll; the `refused` event stays for the cap pause as built.
  Tests: `fichero-server/tests/unit/workflows/test_failed_event_carries_failure_6354.py`.
- `run.fail.unexpected-is-logged-whole` [OK] (#6354) — an
  `unexpected` failure writes the full traceback to the engine log at ERROR, once, with the run id, so the bug report
  can quote it; the served `detail` is the exception's first line only. Tests:
  `fichero-server/tests/unit/workflows/test_run_carries_its_failure_6354.py` (`caplog`: one ERROR with the run id).

#### G. The bug report (carried from the former failure-alerts spec, 2026-11-18)

- `run.fail.bug-report-route` [PARTIAL] (#6354; app half owed; owner 2026-11-08: the route builds the report, the app saves it on this Mac and the owner sends it, nothing leaves the Mac automatically, `run.fail.bug-report-destination`) — `POST /api/activity/jobs/{id}/bug-report` builds and answers the report
  for a failed run: `{title, body, attachments: [{name, text}]}` where `title` is "<kind>: <words' first sentence>",
  `body` is plain text and `attachments` are `run.json` (the fields in C) and `log.txt` (the run's Problems log lines,
  `activity.log.problems-first`, redacted). A run that is not failed answers 409 in words. Tests:
  `fichero-server/tests/unit/api/test_bug_report_route_6354.py`.
- `run.fail.bug-report-contents` [PARTIAL] (#6354; built, engine: every field the line names, the place the run ran and the app's version and build when the caller names them in the route's optional body, `fichero-server/tests/unit/api/test_bug_report_route_6354.py`; not built: the app sending its version and build, with `run.fail.report-shows-then-sends`, and its Swift test) — the report carries: the app version, build and tier, the engine version,
  macOS and the Mac model, the failure (kind, words, `exception_type`, `detail`), the redacted traceback of an
  `unexpected` failure (from the engine log, by run id), the workflow's name and the step's, the provider's and model's
  display names, where it ran (`activity.summary.where-and-model`'s words), pages done and total, the run's start and
  end, its duration, and the run's Problems lines. Tests: `fichero-server/tests/unit/api/test_bug_report_route_6354.py`
  (every named field present for a stubbed `unexpected` run).
- `run.fail.bug-report-excludes-the-private` [PARTIAL] (#6354; built: paths, keys, bearer headers, key-shaped values, document and page ids by their names, and a long quoted string in an error message, through `llm/failure.redact`; a person's name, from the project's knowledge-graph person entities and the macOS account's full name only, never a network lookup (manager ruling 2026-11-30, the owner may change it; `fichero-server/tests/unit/api/test_bug_report_is_redacted_6354.py`); not built: a page's text that an error message carries unquoted, and the real engine-log fixtures held to more than their timestamps surviving) — the report never carries: a file path (every `/…/` run is
  replaced by `<path>`, the home folder by `~`, before anything else), a library or project path, a page's text or a
  model's answer, a prompt, a key, token or bearer header (anything matching a key shape or the words `key`, `token`,
  `secret`, `password`, `authorization` with a value), a person's name from the account chain, or a document id. The
  redaction is one function (`llm/failure.redact`) used by `detail`, the traceback and the log lines, and it is tested
  against the real log fixtures in `tests/fixtures/engine_logs/`. Tests:
  `fichero-server/tests/unit/api/test_bug_report_is_redacted_6354.py` (a traceback with a home path, an API key in a
  URL, a bearer header and a page's text in an exception message: none of them in the report; the fixtures' lines).
- `run.fail.bug-report-destination` [GAP] (#6354; question 2 RULED by the owner 2026-11-08) — the report is SAVED on this Mac and the owner sends it: Save Bug Report… writes the `.zip` of the three parts through the Save panel (default name `fichero-bug-<date>-<kind>.zip`, in the folder the person chooses), and the alert then offers Reveal in Finder and the maintainer's address to attach it to; nothing leaves the Mac automatically, no upload, no mail composed without the person, no telemetry; the engine route stays the one source of the report. Tests: `RunBugReportTests` (the zip is written where chosen and nothing is sent; the reveal shows the file; a run with no network behaves the same).

#### H. The app: an alert that says what happened and what to do (carried from the former failure-alerts spec, 2026-11-18)

- `run.fail.alert-on-a-failed-run` [GAP] (#6354) — when a run the app shows ends with a `failure`, the app raises ONE
  alert, `RunFailureAlert` (the `CloudRefusalAlert` pattern: a `.alert` on `ContentView` from an observable prompt):
  the title "Fichero stopped this run" (the cap alert's title) or "<Workflow> stopped", the message `words` then `fix`,
  and a button per action in the engine's order, titled: `retry` "Run It Again", `resume` "Resume", `open-settings`
  "Open Settings…", `choose-model` "Choose a Model…", `report-bug` "Send a Bug Report…", `reconnect` "Reconnect…", then
  "Show in Activity" and "Not Now". No raw string, no "Server error". `cap-refused` and `images-refused` are handed to
  `CloudRefusalAlert` with the run to resume (decision 5). Tests:
  `fichero/Tests/Unit/general/Views/RunFailureAlertTests.swift` (buttons from each served kind in the engine's order;
  a cap kind builds a `CloudRefusalPrompt` whose resend resumes the run; an `unexpected` failure offers the report first;
  no kind ever shows the raw `detail` in the message).
- `run.fail.one-alert-per-attempt` [GAP] (#6354) — the app alerts once per `id@failed_at` (`ActivityErrorWindow.seenKey`),
  records the key as seen when the alert is dismissed or acted on, keeps the seen set across launches with the ledger's,
  and never alerts for a failure older than an hour at launch or already seen; a retry that fails again alerts again.
  Tests: `fichero/Tests/Unit/general/Models/RunFailureLedgerTests` (the same failure listed by two polls alerts
  once; a relaunch with the key seen alerts nothing; a new `failed_at` alerts).
- `run.fail.alerts-coalesce-by-cause` [GAP] (#6354) — several runs failing within a minute for one cause and provider
  (`no-credit`, `key-refused`, `rate-limited`, `network`) raise one alert naming them ("3 runs stopped: <Provider> has no
  credit left…") with the same buttons; `retry` retries them all. Tests:
  `fichero/Tests/Unit/general/Models/RunFailureLedgerTests` (three `no-credit` failures, one alert, three ids).
- `run.fail.alert-reaches-a-background-app` [GAP] (#6354; question 3) — when the app is not active the same words go
  out as a user notification (`UNUserNotificationCenter`, asked for once, the first time a run fails); pressing it
  opens the Activity window on the run and raises the alert. With permission refused, the alert waits for the app to
  come to the front. Tests: `fichero/Tests/Unit/general/Models/RunFailureNotificationTests` (the notification's
  text is the alert's; one per attempt; pure content, no `UNUserNotificationCenter` in the test).
- `run.fail.actions-act` [GAP] (#6354) — `retry` calls the run's Retry (`activity.window.one-button`'s), `resume` its
  Resume with the once flags when the refusal asked for them, `open-settings` opens the control the action names
  (`settings.ai.providers` is new: the provider's row, its key field focused), `choose-model` opens the step's model
  choice (Set Up's step for a recipe run, the workflow's model for a hand run), `reconnect` runs
  `engine.silent.originals-one-press-reconnect`'s picker, `report-bug` the flow in D. Tests:
  `fichero/Tests/Unit/general/Views/RunFailureAlertTests.swift` (each action calls its one route on a stub client).
- `run.fail.activity-says-the-kind` [PARTIAL] (#6354; built: `ActivityJob.failureLine` in the popover's error line and tooltip, `ActivityRowFailureWordsTests`; not built: the DONE TODAY line, the opened run's heading and its action buttons) — a failed row in Activity (DONE TODAY's line, the popover's error
  line, the opened run's heading) says the failure's `words` first and its `fix` under them, from `failure`, falling back
  to `reason` for a row with none (an engine from before this); the opened run has the same action buttons as the
  alert. Tests: `fichero/Tests/Unit/general/Models/ActivityRowFailureWordsTests`.

#### I. Sending the bug report (carried from the former failure-alerts spec, 2026-11-18)

- `run.fail.report-shows-then-sends` [GAP] (#6354) — "Send a Bug Report…" asks the engine for the report, shows its
  title, body and the names of its attachments, says in one line what is left out (paths, keys, your pages' text), and
  only then saves it (owner 2026-11-08: Save Bug Report…, a `.zip` of the three parts, through the Save panel; the
  owner sends it, nothing leaves the Mac by itself). Tests: `fichero/Tests/Unit/general/App/RunBugReportTests` (the preview text is the engine's;
  nothing is sent before Continue; the zip holds exactly the three parts).

#### J. CLI and MCP (carried from the former failure-alerts spec, 2026-11-18)

- `run.fail.cli-says-the-fix` [OK] (#6354, #8377; `fichero-cli/tests/test_cli_run_failure_words_6354.py`; the retry and key commands are the generated ones, `fichero activity-api retry-job` and `fichero providers set-api-key`) — `fichero workflow run --wait`, `fichero workflow status` and
  `fichero activity jobs` print a failed run's `words`, then `Fix: <fix>`, then each action as the command that does it
  (`fichero workflow retry <id>`, `fichero ai providers set-key <provider>` or the regen's name, `fichero activity
  bug-report <id> --out <file>`); exit 1 for a failure, 3 for a cloud refusal as built; an `unexpected` failure says
  "a bug in Fichero" and the bug-report command first; never a traceback. Tests:
  `fichero-cli/tests/test_cli_run_failure_words_6354.py`.
- `run.fail.paused-says-who` [OK] (#8377; `fichero-server/tests/unit/workflows/test_a_pause_says_who_paused_8377.py`, `fichero-cli/tests/test_cli_run_failure_words_6354.py`) — a paused run's log line and
  activity row say who or what paused it: "waiting: all runs paused (Continue All lets them go)" while Pause All or the global
  pause holds, "paused: <the failure's words>" when a failure kind paused it, "paused for a person's answer" at a review or
  breakpoint, and "paused by user" only when a person paused it. A `--wait` that times out on a paused run adds
  "Paused: `fichero workflow threads resume <thread>` resumes it, `fichero activity-api continue-all` lets every held run go"
  (both are the generated commands).
- `run.fail.mcp-says-the-fix` [OK] (#6354; `fichero-server/tests/unit/mcp/test_mcp_run_failure_6354.py`; the regen's tools are `fichero_activity_retry_job` and `fichero_activity_post_job_bug_report`) — `fichero_workflow_status` and `fichero_activity_jobs` return `failure`
  intact; `fichero_workflow_run` with `wait` returns it on a failed run as `EngineError` with `detail.failure`, the
  message naming the tool for each action (`fichero_workflow_retry`, `fichero_activity_bug_report` from the regen).
  Tests: `fichero-server/tests/unit/mcp/test_mcp_run_failure_6354.py`.

#### K. The failure on a run, carried from the former Activity spec section J (2026-11-18)

Section J (owner 2026-11-13, #6354) owned the alert before this contract existed. Its table of thirteen kinds was superseded by
section 1 above (`runner.kinds.one-table`, `run.fail.kinds-table`) and is gone. Its three behaviours that still stand are below,
unchanged. Nine were deleted as superseded, each by the id that now says it: `activity.failure.never-silent` by
`run.fail.alert-on-a-failed-run` and `runner.ask.one-dialogue-per-cause`; `activity.failure.kind-is-typed-in-the-engine` by
`run.fail.run-carries-its-failure`; `activity.failure.fixed-table` by `run.fail.kinds-table` and `runner.kinds.one-table`;
`activity.failure.app-only-displays` and `activity.failure.row-says-the-same` by `run.fail.activity-says-the-kind` and
`runner.surface.one-row-one-alert`; `activity.failure.one-alert-per-run` by `run.fail.one-alert-per-attempt` and
`run.fail.alerts-coalesce-by-cause`; `activity.failure.alert-names-the-fix` by `run.fail.actions-act`;
`activity.failure.reaches-the-person-off-window` by `run.fail.alert-reaches-a-background-app`;
`activity.failure.unknown-offers-a-report` by `run.fail.bug-report-route`, `run.fail.bug-report-contents` and
`run.fail.report-shows-then-sends`. Where the carried words below name the old kinds (`out-of-credit`, `cap-reached`,
`provider-down`, `disk-full`, `unknown`), read the contract's (`no-credit`, `cap-refused`, `network`, `unexpected`; `disk-full` is
open question 3). No test cited any of the twelve ids.

- `activity.failure.cancelled-is-not-a-failure` — **[PARTIAL]** (#6354; #6005, #4402; engine +
  app) a run, step or page the person stopped ends `cancelled` with "Stopped by you"
  (`activity.run.stop-reaches-in-flight-calls`), carries no `failure`, lights no glyph, raises no
  alert and no notification; so does a run paused by the person or by the engine's own shutdown
  (`activity.run.quit-pauses`). A page a Stop skipped is not counted as failed. *Built:* the
  `cancelled` state and its words. *Not built:* the rule that an alert never fires for it (there is
  no alert yet). *Tests (to write):* in `test_failure_kind_is_typed_6354.py`, a stopped run has
  `failure` null; in `ActivityFailureAlertTests.swift`, it raises nothing.
- `activity.failure.credit-exhausted-pauses` — **[PARTIAL]** (#6354, the pause half needs an issue of
  its own under #6354; #5933, `recipes-run.control.pause-and-resume`; engine; owner 2026-11-13) a
  failure the person can mend, or that mends itself, without losing the run (`out-of-credit`,
  `cap-reached`, `rate-limited`, `key-refused`, `provider-down`, `network`, `disk-full`, `memory`)
  PAUSES the run instead of failing it, and the alert is raised for the pause: the step's run settles `paused` at its
  checkpoint with `failure` set (the same path a review step takes, `activity.run.review-step-pauses`,
  and the one the engine's shutdown takes), the pages already read are kept and counted
  (`activity.failure.partial-results-kept`), the recipe run parks on the paused step
  (`recipes/runner.py` `ParkedOnStepRun`, #5933) and its row reads "Paused: <words>" with Resume,
  and Resume carries on from the failed step over the pages that were not done, never re-reading a
  done page (`activity.retry.one-row`, `activity.durable.idempotent`). The breaker stays open for
  its 30 s, so a Resume pressed before credit is added fails fast again and the alert updates
  rather than repeats. A failure of the other kinds ends the run `failed` as today, with the
  partial results kept. The engine, not the app, decides which kinds pause: `pauses: true` on the
  table's row. *Built:* a quota error is not page-retried (`builder.py:2192-2196`), pause at a
  checkpoint (#5933), park on a paused step. *Not built:* settling `paused` on a fatal provider
  error (today `SystemicErrorDetected` → `failed`, `runner.py:2710`), the recipe parking on it,
  the `failure` on a paused row. *Tests (to write):*
  `test_out_of_credit_pauses_the_run_6354.py` (a 402 on page 4 of
  10 leaves the run `paused` with `failure.kind == "out-of-credit"`, three pages done and kept,
  and Resume after the stub recovers reads pages 4 to 10 only and ends `done`);
  `test_recipe_parks_on_a_paused_step_6354.py` (the recipe row
  reads paused with the step's words and takes the step up again on Resume).
  *Built:* a 402 or a 401 settles the run `paused` with its `failure`, the done pages kept, and Continue reads the rest
  (`fichero-server/tests/unit/llm/test_pause_or_fail_is_the_tables_6675.py`,
  `fichero-server/tests/unit/llm/test_out_of_credit_pauses_the_run_6354.py`); the recipe run parked on that step says the
  cause and carries the failure (`fichero-server/tests/unit/recipes/test_recipe_parks_on_a_paused_step_6354.py`), and its
  Continue forgets the pause (`fichero-server/tests/unit/recipes/test_recipe_pause_5933.py`). *Not built:* the pause
  for `network` (a provider that is down) and `disk-full`, which is not a kind of the table (open question 3).
- `activity.failure.partial-results-kept` — **[OK]** (#6354; #5937, #5758, #4315) whatever a
  run finished before it failed or paused is kept and shown: the pages read stay read, their
  entities and claims stay, the run's account counts them, and the row says how many ("The run is
  paused; the 212 pages it finished are kept"). A failed run reverts only the pages it was in the
  middle of to pending (`runner.py:2773`, `_finalize_documents("failed")`), never the done ones.
  *Built:* the account's done count on a failed run (`activity.run.partial-said-on-a-done-row`,
  `activity.run.step-honest-about-lost-pages`); the revert of in-flight pages (#4315); the count in a paused run's
  words and on its `failure` (`failure.with_pages_kept`). *Tests:*
  `fichero-server/tests/unit/jobs/test_partial_is_said_on_a_done_row_5937.py`,
  `fichero-server/tests/unit/llm/test_out_of_credit_pauses_the_run_6354.py` (a 402 on page 4 of 10: the three done pages
  are still read, the account counts them and the words say so),
  `fichero-server/tests/unit/workflows/test_finalize_run_documents.py` (the revert).

### Changes to existing behaviours (made in the integration of 2026-11-18)

1. The former Activity spec §J's table of thirteen kinds (`out-of-credit`, `cap-reached`, `provider-down`,
   `model-not-found`, `disk-full`, `engine-crashed`, `input-unreadable`, `refused-by-a-rule`, `unknown`, …) is superseded by
   the seventeen kinds of section F (`run.fail.kinds-table`, carried from the former failure-alerts spec) and `llm/failure.py`; §J's three
   live behaviours (`activity.failure.credit-exhausted-pauses`, `activity.failure.partial-results-kept`,
   `activity.failure.cancelled-is-not-a-failure`) are section K here since 2026-11-18, the rest deleted as superseded (section K says
   by which id). `disk-full` is a wanted kind the code lacks (listed under "New issues to file" in "Issue triage").
2. The former failure-alerts spec decision 2 ("a failed run is one that ends `failed` … the run stopped at page N of M") is
   amended: `no-credit`, `key-refused`, `network` and `memory` PAUSE and ask (owner 2026-11-13 and 2026-11-18, #6675); the
   words of those rows say "paused", not "stopped". Decision 9 and the `rate-limited` row already pause.
3. `source/recipes-run.md` section 13's last line ("a provider's in-flight or rate limit pauses the run") grows to every
   pausing kind, by pointer to section 1 here.
4. `ai/where-models-run.md` `ai.where.fallback-across-places` stays [GAP] and now says the fallback is never silent and
   never a different model (it already did); it points here for what happens instead (a pause that asks).
5. `source/engine-silent-failures.md`'s "needs attention" row and `compute/hpc-runner-acenet.md`
   `compute.hpc.failure-states-in-words` point at the one table for their kinds.

Not changed: the lanes, the throttle rule, the batch loop, the alert's shape, the bug report.

### Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | one alert per cause; the row's words and fix from `failure`; no raw text | `fichero/Tests/Unit/general/Views/RunFailureAlertTests.swift` |
| Availability (Swift) | y | the alert modifier mounted; the hand-run paths reach it | the same |
| Backend (pytest) | y | every kind's pause-or-fail; Continue from the first item not done; each runner's failure a `RunFailure` | `fichero-server/tests/unit/llm/`, `fichero-server/tests/unit/recipes/`, `fichero-server/tests/unit/remote_read/` |
| MCP | y | `failure` intact on a paused recipe run | `fichero-server/tests/unit/mcp/test_mcp_run_failure_6354.py` |
| CLI | y | words, fix and the Continue command | `fichero-cli/tests/test_cli_run_failure_words_6354.py` |
| Click-around (XCUITest, Mac) | later | a stub provider's 402 pauses a run; the dialogue's buttons | — |
| Load (#4634) | y | the 100-page run with a provider that runs out of credit at page 40 pauses once and finishes after Continue | `fichero-server/tests/perf/test_recipe_run_100_pages.py` (extend) |

### Accessibility identifiers (carried from the former failure-alerts spec)

`runFailure.alert` · `runFailure.alert.action.<kind>` (`retry`, `resume`, `openSettings`, `chooseModel`, `reportBug`,
`reconnect`) · `runFailure.alert.showInActivity` · `runFailure.alert.notNow` · `runFailure.report.preview` ·
`runFailure.report.continue` · `activity.row.<jobId>.failure` (the words and fix on the row) · `settings.ai.providers`.

### UX completeness (carried from the former failure-alerts spec)

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| `runFailure.alert.action.retry` | Run It Again | Starts the same run again from where it stopped | `runFailure.action.retry` | test |
| `runFailure.alert.action.reportBug` | Send a Bug Report… | Shows what the report holds before anything is sent | `runFailure.action.reportBug` | test |
| `runFailure.alert.action.openSettings` | Open Settings… | Opens the setting the failure names | `runFailure.action.openSettings` | test |
| `runFailure.alert.action.chooseModel` | Choose a Model… | Opens this step's model choice | `runFailure.action.chooseModel` | test |
| `runFailure.alert.showInActivity` | Show in Activity | Opens the run in the Activity window | `runFailure.showInActivity` | test |

### Open questions for the owner

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: the run pauses; local steps on pages already read go on. **Does `network` pause the whole run, or only the pages of the provider that is unreachable?** Recommended: the
   run pauses (the next pages would fail the same way); local steps on pages already read go on.
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: ten minutes with no page admitted, then a pause that asks. **How long does a `memory` hold wait before it becomes a pause that asks?** Recommended: ten minutes of holding with no
   page admitted, then "Paused: not enough memory for <model>" with Continue and "Choose a smaller model".
3. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: add it, as its own issue. **A `disk-full` kind.** The §J table named it; the code has none. Recommended: add it (pauses, fix "Free disk space",
   the volume named), filed as its own issue (the plan lists it).

Carried from the former failure-alerts spec (its questions 1 to 6, unanswered when it merged here):

4. **Ruled** (manager 2026-11-30; the owner may change it): no, as Decision 2 says. No share-of-pages threshold is added; `SystemicErrorDetected` already ends a run that fails throughout. **Is a partial run a failed run?** Decision 2 says no: "Done with failures: 3 of 203 pages" finished, and Activity's
   Partial line with Retry is the surface; only a run that ENDS failed, or pauses at a cap or the images rule, alerts. If
   the owner wants an alert when more than some share of pages fail (say a quarter), that is one threshold in the
   runner's `SystemicErrorDetected`, which already ends such a run failed.
5. **Where does the bug report go?** (a) a GitHub issue on the public repo, opened from the app by the person's own
   account (the app has no token; it would open a prefilled new-issue page in the browser, body length capped); (b) a
   mail to the maintainer through the Send Logs path (needs the address that `help.send-logs-to-the-maintainer` still
   lacks); (c) a local file the person attaches by hand (what the spec does until ruled); (d) a maintainer-run endpoint.
   The route builds the same report whichever is chosen.
6. **Ruled** (manager 2026-11-30; the owner may change it): as the spec line has it: `run.fail.alert-reaches-a-background-app` asks for notification permission the first time a run fails; a person who refuses gets the red Activity pill and the alert on return. **A notification when the app is in the background?** `run.fail.alert-reaches-a-background-app` asks for
   notification permission the first time a run fails. The alternative is no system notification: the alert waits for the
   app to come to the front, and the Activity pill shows red meanwhile.
7. **Ruled** (manager 2026-11-30; the owner may change it): it stops the later cloud steps, which would fail the same way, and alerts once at that step; local steps on pages already read go on, as question 1 has it. `source/recipes-run.md` carries the recipe line. **Does a recipe stop at a step whose failure will fail every later cloud step** (`no-credit`, `key-refused`,
   `cap-refused`, `network`), or carry on to the next step as it does today and alert once at the end? The spec alerts at
   the step's failure and leaves the recipe's own behaviour to `source/recipes-run.md`.
8. **Ruled** (manager 2026-11-30; the owner may change it): yes: the project's and the library's names stay out of the report, the default written here. **Is the project's name private?** The bug report leaves out every path and document id; it keeps the workflow's and
   step's names. Whether the project's name and the library's name are in it is the owner's call (default here: out).
9. **Ruled** (manager 2026-11-30; the owner may change it): as the table has it: it alerts with "wait a few minutes", and only when the run still ends failed after the retry layer's waits. **Does `rate-limited` alert at all?** The retry layer already waits; a run that still fails is rare. The table alerts
   with "wait a few minutes"; the owner may prefer it silent in Activity with Retry.

