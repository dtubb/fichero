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
> the one alert and the bug report (`compute/runner-reliability.md`); the Activity pane and window and the one job model, lanes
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
  `fichero-server/tests/unit/core/test_onnx_telemetry_off.py`.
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
  Pages that have their inputs go on: one page's failure never stops the others. A chain hop (Normalise, Translate) is held by the step right before it that gives its input, never met by an earlier one (`processing.chain.a-hop-reads-the-hop-before`, #8187). Tests: `test_chain_hops_8187.py`, `fichero-server/tests/unit/recipes/test_a_page_waits_for_its_inputs_6673.py`.
- `recipes-run.scoped.a-project-holds-a-recipe-per-language` — **[PARTIAL]** (#8323; built: the engine and its API, `recipes/scoped.py`, `GET`/`PUT /api/recipes/project/scoped`, `GET /api/recipes/project/scoped/plan`, the CLI and MCP tools generated from them; left: the app's Recipes list and the Inspector line, a line's stored origin) a project holds several recipes besides its own, each with a scope rule naming a language and/or script, optionally a hand or a folder. Each page gets the recipe whose rule matches its resolved language and script, the most specific rule first (a folder, then a hand, then a language, then a script; the earlier of two equals); a page set by hand to a recipe keeps it; a page no rule matches uses the project's own recipe and is listed as "no recipe for this language". The plan of a Start on a mixed set says how many pages go to each recipe before it starts. Saving is one audited, undoable step; a scope that names nothing, or a page set to a recipe the project lacks, is refused. A Start plans each recipe on its own pages: a run that names `page_ids` works on those alone. A recipe is made from a comparison's winner for a scope (`scoped.from_winner`, not saved). Tests: `test_scoped_recipes_8323.py`, `test_scoped_recipes_routes_8323.py`.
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
  2026-11-18 the same holds for every PAUSING kind of the one contract (`compute/runner-reliability.md` §1: no credit, a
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

- `recipes-run.memory.kraken-in-its-own-child` — **[GAP]** (#6861; after #6860's figures) Kraken reads in a
  seed-forked child of the engine, as the search model does (`db/embed_process.py`), so its memory leaves when a run
  ends and a page that runs away (the line vectoriser is unbounded on a noisy page, kraken issue #765) is killed with its
  child, failing that page in words, never the engine. A smaller search model (fp16 or int8, up to 1 GB less) is the
  same issue's second half; it costs a re-embed of every library, so it waits for the owner's choice on #6861.
  Source: `docs/contributor_manual/reviews/2026-11-19-runner-measured.md`, issues 4 and 5.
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
- `recipes-run.speed.one-call-many-outputs` — **[PARTIAL]** (#7336; built: on a cloud model the levels of Normalise and Translate are read in one request per page for the levels only, returning JSON keyed by level, each level's run taking its own, a missing key fails that page, `test_one_call_four_outputs_7336.py`; left: several short pages or lines packed to a request up to a token budget) the independent Normalise outputs (the levels) come from one request per page, or per few pages, returning them as structured fields; a translation is never one of them, it is asked on its own after the level before it, reading that level as a person left it (`processing.chain.a-hop-reads-the-hop-before`); short
  pages and line-level jobs are packed several to a request up to a token budget. Baseline: one step per level, each reading all
  92 pages. Test: test_one_call_four_outputs_7336; `test_a_translation_is_never_asked_with_the_levels_before_it` in test_chain_hops_8187.py.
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
- `recipes-run.translate.done-is-per-language-and-source` — **[PARTIAL]** (#6212, #6452, #8213) a page counts as translated when
  it holds any `translation` artifact by the step's model (`recipes/done.py`), so after English is done a run asked
  for French skips every page, and a page whose reading was corrected since is never translated again. Proposed: a
  page is done for a language when it holds a translation reading in that language, by the step's model, made from
  the reading the step would read now. Acceptance: with English done, adding French runs every page for French and
  none for English; correcting one line of one page leaves that page, and no other, to run again. *Tests (to
  write):* `test_translate_done_is_per_language_and_source` in fichero-server/tests/unit/recipes/. Built (#8213): a translation
  records its target language, and done asks for it (`chain.into_language`); a stale one is not done (#8187); the
  model, the step's workflow and the language are the key: `test_done_identity_8213.py`. Not built: the source
  revision as part of the key beyond staleness.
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

## Build order

### Stage 1 — Unwedge: a restart leaves nothing held

#### Step 1.1 — Dead claims requeue and release their lanes (#6203, #6213)
- Behaviours: `recipes-run.restart.requeues-unfinished`, `recipes-run.restart.releases-lanes`, `recipes-run.isolation.one-project-never-blocks-another`, `recipes-run.isolation.release-never-refused-by-a-phantom`, `recipes-run.restart.retry-reaches-a-kind-row`
- Tests: fichero-server/tests/unit/jobs/test_thumbnail_claims_requeued_after_crash.py, fichero-server/tests/unit/jobs/test_lanes_released_per_project.py
- Size: M

#### Step 1.2 — Resume at once, gently; the gate shown (#6216, #6217)
- Behaviours: `recipes-run.restart.resumes-at-once-gently`, `recipes-run.memory.gate-shown`
- Tests: fichero-server/tests/unit/jobs/test_resume_gently_after_restart.py, fichero-server/tests/unit/recipes/test_run_says_pages_at_once.py
- Depends on: 1.1
- Size: S

#### Step 1.3 — The engine answers while a run goes (#6178)
- Behaviours: `recipes-run.engine.answers-while-a-run-goes`, `recipes-run.engine.poll-shared-within-one-loop`
- Tests: fichero-server/tests/unit/core/test_loop_lag_activity_polls.py, fichero-server/tests/unit/core/test_single_flight_per_loop.py
- Size: S

### Stage 2 — Memory bounded

#### Step 2.1 — The DuckDB cap applies (#6177)
- Behaviours: `recipes-run.memory.duckdb-cap-applies`, `recipes-run.memory.fits-a-small-mac-at-scale`, `recipes-run.memory.out-of-memory-says-so`
- Tests: fichero-server/tests/unit/core/test_duckdb_memory_budget.py, fichero-server/tests/unit/db/test_air_scale_memory.py, fichero-server/tests/unit/api/test_out_of_memory_answers_503.py
- Size: S

#### Step 2.2 — One heavy model on a small Mac; the fan-out decodes only admitted pages (#6000, #6167, #5846)
- Behaviours: `recipes-run.memory.one-heavy-model`, `recipes-run.memory.fan-out-does-not-decode-ahead`, `recipes-run.memory.hold-when-paging`, `recipes-run.memory.pages-at-once-bounded`, `recipes-run.memory.threads-fill-the-cores`
- Tests: fichero-server/tests/unit/jobs/test_one_heavy_when_memory_tight.py, fichero-server/tests/unit/workflows/test_fan_out_decodes_only_admitted_pages_5846.py, fichero-server/tests/unit/jobs/test_kraken_holds_under_swap_and_pressure_6075.py, fichero-server/tests/unit/jobs/test_kraken_page_gate_two_at_once.py
- Size: M

#### Step 2.3 — Measure, then the ceiling and the load leg (#6076, #6212)
- Behaviours: `recipes-run.memory.peak-ceiling-per-model-kind`, `recipes-run.memory.flat-over-pages`, `recipes-run.reliability.hundred-pages-finish`, `recipes-run.reliability.a-page-never-spins-silently`, `recipes-run.engine.failure-in-words`
- Tests: fichero-server/tests/perf/test_recipe_run_100_pages.py, fichero-server/tests/unit/workflows/test_names_page_never_spins_silently_6236.py, fichero-server/tests/unit/workflows/test_names_upsert_stays_flat_6236.py
- Depends on: 1.1, 2.1, 2.2
- Size: M

#### Step 2.4 — The search model never downloads in its child; a fresh library opens lean (#6218, #6221)
- Behaviours: `recipes-run.engine.embedder-child-never-downloads`, `recipes-run.engine.embedder-child-knows-its-model`, `recipes-run.engine.fresh-library-opens-lean`
- Tests: fichero-server/tests/unit/search/test_embedder_child_downloads_before_fork.py, fichero-server/tests/unit/db/test_embedder_child_knows_bge_m3.py, fichero-server/tests/unit/db/test_fresh_library_open_statements_6221.py
- Size: S

### Stage 3 — Order, once-at-the-end, timings

#### Step 3.1 — Search and names once at the end; done-in-order progress (#6186)
- Behaviours: `recipes-run.order.search-entities-once-at-the-end`, `recipes-run.order.done-in-order-shown`
- Tests: fichero-server/tests/unit/recipes/test_embed_once_after_reading_6186.py, fichero-server/tests/unit/recipes/test_pages_done_in_order_6186.py
- Size: M

#### Step 3.2 — Per-step timings on the run; cheap thumbnails (#6215, #6193)
- Behaviours: `recipes-run.timing.per-step-recorded`, `recipes-run.engine.thumbnails-cheap-and-off-the-lane`, `recipes-run.timing.slow-path-logged`
- Tests: fichero-server/tests/unit/recipes/test_step_timings_recorded.py, fichero-server/tests/unit/importers/test_thumbnail_cost_bounded_6193.py
- Size: M

### Stage 4 — The journey's ends

#### Step 4.1 — Start opens the run; the summary at the end (#5576, #5577)
- Behaviours: `recipes-run.journey.start-opens-the-run`, `recipes-run.journey.finish-summary`, `recipes-run.journey.progress-in-words`, `recipes-run.journey.cloud-by-default-per-step`
- Tests: fichero-server/tests/unit/recipes/test_run_summary_counts_6001.py, fichero/Tests/Unit/general/Models/ActivityOpenedRunTests.swift
- Size: M

#### Step 4.2 — Resume in place after a crash; pause; run again on what was missed (#5357, #5933, #6170)
- Behaviours: `recipes-run.journey.resume-after-crash`, `recipes-run.control.pause-and-resume`, `recipes-run.journey.run-again-on-what-was-missed`, `recipes-run.journey.start-on-project-or-folder`
- Tests: fichero-server/tests/unit/jobs/test_durable_5357.py, fichero-server/tests/unit/recipes/test_recipe_pause_5933.py, fichero-server/tests/unit/recipes/test_step_rerun_on_folder.py
- Depends on: 1.1
- Size: M

### Stage 5 — What the review of 2026-11-20 measured (section 14)

#### Step 5.1 — Continue after a quit adopts the paused step; the run's row keeps its count (#6807, #6584)
- Behaviours: `recipes-run.restart.continue-adopts-the-paused-step`, `recipes-run.restart.run-row-counts-pages-after-restart`
- Tests: test_continue_after_quit_adopts_the_step_run.py (not yet written), fichero-server/tests/unit/jobs/test_durable_5357.py
- Depends on: 4.2
- Size: M

Engine only: `execution/jobs.py` (`stopped_at_quit`, `continue_after_quit`), `api/routes/system/activity.py`
(`list_stopped_at_quit`, `continue_after_quit`), `recipes/runner.py` (the quit records the awaited run as `_park` does;
the run's row counts the batch's pages, not every step run's total). Beside the runner-soak lane's fix for a run an
engine restart flips to failed: this step is the quit path and the double start, not that flip.

- test (to write): `test_continue_after_quit_adopts_the_step_run.py` in fichero-server/tests/unit/recipes/ (a recipe quit
  mid Find Lines lists one row; Continue resumes the paused step run and starts no second one; each page holds one pass
  of lines; the run's row reads N of N pages, never the sum of its step runs; the step list says paused, not running)

#### Step 5.2 — A page's embed waits for Kraken, never fails (#6808, #6862, #6186)
- Behaviours: `recipes-run.order.embed-waits-for-kraken-never-fails`
- Tests: test_embed_waits_for_kraken.py (not yet written), fichero-server/tests/unit/recipes/test_embed_once_after_reading_6186.py, fichero-server/tests/unit/jobs/test_one_model_at_a_time_on_the_lane.py
- Size: S

`actions/page_text_cache.py` `_reembed` lets `MemoryShortError` through (or defers the job itself), so the lane runs the
embed after the reading; a Read-only run ends with its pages embedded from their new text.

#6862: `test_one_model_at_a_time_on_the_lane.py::test_an_embed_during_a_kraken_run_unloads_nothing` is red at its base
and asserts the search model beside Kraken, the rule the owner reversed on 2026-11-19 (the two are never resident
together, `recipes-run.memory.one-heavy-model-in-sequence`); this step rewrites it to that rule: the embed waits.

- test (to write): `test_embed_waits_for_kraken.py` in fichero-server/tests/unit/recipes/ (Kraken resident and a page in
  flight: the embed job goes back to waiting with the reason in words, runs when the page ends, and no row reads failed)

#### Step 5.3 — Timings a person can multiply: the page's job, the whole step, every step (#6809, #6215)
- Behaviours: `recipes-run.timing.page-time-is-the-page-job`, `recipes-run.timing.survives-pause-and-restart`, `recipes-run.timing.every-step-timed`
- Tests: fichero-server/tests/unit/recipes/test_step_timings_recorded.py, test_step_timings_across_a_pause.py
- Depends on: 3.2
- Size: M

`recipes/run_view.py` (`page_seconds`, `_timings`, the "Slowest step" line) reads each page's job row; a step's
`pages_done` and `seconds` add up its step runs across a pause, a kill and a Continue; Leave Out and Search get `timing`
and the Search row counts its pages in words.

- test (to write): `test_step_timings_across_a_pause.py` in fichero-server/tests/unit/recipes/ (two pages at once on a
  one-wide lane: the figure is each job's own time; a pause in the middle: 5 of 5 pages and no paused time; a step run
  ended by a kill and a second one: both counted; Search and Leave Out carry timing)

#### Step 5.4 — Start says the time, from this Mac's finished pages (#6810, #4951)
- Behaviours: `recipes-run.timing.plan-says-time-from-measured-pages`
- Tests: fichero-server/tests/unit/recipes/test_routes_for_the_volume.py, fichero-server/tests/unit/recipes/test_start_plan.py
- Depends on: 5.3
- Size: M

First the one-line fault: `recipes/routes.py` asks `finished_seconds` for the reader as the job rows store it
(`kraken:<id>`). Then `estimate.runs[].seconds` with its basis in `recipes/start.py`, kept on the run for
`designer.run.predicted-then-measured`.

#### Step 5.5 — Start on chosen pages says those pages; a stopped redo says what it left; nothing to run is refused (#6811, #6744, #6170)
- Behaviours: `recipes-run.journey.start-on-pages-answers-for-those-pages`, `recipes-run.journey.stopped-redo-says-what-it-left`, `recipes-run.journey.start-with-nothing-to-run-is-refused`, `recipes-run.control.waiting-names-the-run-in-words`
- Tests: fichero-server/tests/unit/recipes/test_step_rerun_on_folder.py, test_start_on_chosen_pages.py (not yet written)
- Size: M

`api/routes/system/recipes.py` (`_action_start`, `start_project`: the plan over the chosen pages), `recipes/runner.py`
and `recipes/run_view.py` (a redo run's summary and `missed` from this run's own pages; the offer carries `redo`).

- test (to write): `test_start_on_chosen_pages.py` in fichero-server/tests/unit/recipes/ (4 pages of 10: the answer says 4
  and the step's note names them; a redo stopped after 2 says 2 read again, names the other 2, and its offer reads them;
  a step-only Start with every page done answers 422 with the plan's sentence; the waiting words hold no job id)

#### Step 5.6 — The runs list answers while a run reads; the engine quits when asked (#6812, #6813, #6178)
- Behaviours: `recipes-run.engine.runs-list-answers-while-a-run-goes`, `recipes-run.engine.quits-when-asked`
- Tests: fichero-server/tests/unit/core/test_loop_lag_activity_polls.py, test_runs_list_stays_fast.py (not yet written)
- Depends on: 1.3
- Size: M

- test (to write): `test_runs_list_stays_fast.py` in fichero-server/tests/unit/recipes/ (20 ended runs and one live: the
  list reads no ended run's timeline twice and answers without waiting on the writer; `get_document` does its read off
  the loop; a terminate signal with a forked embedder child ends both inside the deadline)

#### Step 5.7 — "Not sure" does not hold the import (#6814, #6078)
- Behaviours: `recipes-run.engine.not-sure-does-not-starve-the-import`
- Tests: test_not_sure_guess_is_bounded.py (not yet written), fichero-server/tests/unit/importers/test_thumbnail_cost_bounded_6193.py
- Size: S

- test (to write): `test_not_sure_guess_is_bounded.py` in fichero-server/tests/unit/recipes/ (the quick read works on a
  reduced picture with a deadline per page and says "could not tell" past it; it runs as a row a person can see; a
  thumbnail queued beside it finishes inside its bound)

#### Step 5.8 — The run's summary says how many lines were boxed from their baselines (#6673)
- Behaviours: `recipes-run.kraken.no-silent-line-loss`
- Tests: fichero-server/tests/unit/llm/test_kraken_line_without_outline_is_boxed_6673.py
- Size: S

Engine only: `recipes/run_view.py` reads the count the page's call log already carries (`llm/kraken_runtime.py`
`_say_boxed`) and puts it in the run's summary.

### Stage 6 — What the audit of 2026-11-21 filed (the 2026-11-19 runner measure and the review's leftovers)

#### Step 6.1 — Every runtime measured on each Mac; the matrix knows the Mac's memory (#6860)
- Behaviours: `runner.measured.runtime-matrix`
- Tests: fichero-server/tests/unit/scripts/test_runtime_matrix.py
- Size: M

`runner.measured.runtime-matrix` is in `compute/runner-reliability.md`. The code half: `scripts/runtime_matrix.py`
reads the Mac's memory with `/usr/sbin/sysctl` by its full path, so `ram_gb` is never `None` when `sysctl` is not on
PATH (a test with an empty PATH). The measuring half is a manager or remote-runner step, not a worker's (workers cannot
reach the measuring Macs): run the matrix with `--python` on each Mac for MLX vision, Whisper, YOLO and Kraken recognise
with a reader installed, Kraken segment on a real-size page on the 8 GB Mac, and write the figures into
`reviews/2026-11-19-runner-measured.md`.

#### Step 6.2 — Kraken in its own child; the smaller search model (#6861)
- Behaviours: `recipes-run.memory.kraken-in-its-own-child`
- Tests: test_kraken_in_its_own_child.py (not yet written)
- Depends on: 6.1
- Size: M

- test (to write): `test_kraken_in_its_own_child.py` in fichero-server/tests/unit/llm/ (a fake Kraken child: a run's
  end leaves no child holding the model; a page past its deadline kills the child, fails that page in words, and the
  next page reads in a new child; the parent imports no Kraken model)

#### Step 6.3 — Search measured on a quiet Mac; reader candidates for the project's script; one word for a paused run (#6863)
- Behaviours: `recipes-run.timing.search-step-measured-on-a-quiet-mac`, `recipes-run.journey.reader-candidates-fit-the-script`, `recipes-run.control.paused-reads-one-word`
- Tests: fichero-server/tests/unit/recipes/test_step_timings_recorded.py, test_reader_candidates_fit_the_script.py (not yet written), fichero-server/tests/unit/recipes/test_recipe_pause_5933.py
- Depends on: 5.3
- Size: M

The quiet re-measure is a manager step on a measuring Mac (the figures go into section 14's table); the reader list and
the paused word are engine work. The word waits on the pause lane's proposal (`recipes-run.control.paused-reads-one-word`).

#### Step 6.4 — owed behaviours no step listed: failure in words, one step on a folder or file, Kraken's measured reliability (#6212, #7036, #6673)
- Behaviours: `recipes-run.engine.failure-in-words-no-raw-text`, `recipes-run.journey.run-one-step-on-a-folder-or-file`, `recipes-run.kraken.reliability-measured`
- Tests: the Test line of each behaviour above
- Depends on: 6.3
- Size: M

### Stage 7 — The step's name on every answer; Translate in a run (design review 2026-12-10; DRAFT until the owner rules)

After `processing-model.md` Step 1.1 (the names) for 7.1, and `recipe-designer.md` Step 20.2 (Translate's own step) for 7.2.

#### Step 7.1 — Every run answer carries the step's name; no sentence holds a step id
- Behaviours: `recipes-run.names.every-run-answer-carries-the-step-name`, `recipes-run.names.sentences-say-the-step-in-words`
- Tests: test_a_runs_answers_carry_the_step_name, test_a_runs_sentences_hold_no_step_id (fichero-server/tests/unit/recipes/, to write)
- Size: M

#### Step 7.2 — A recipe run translates to a reading; done per language and source; out of date said
- Behaviours: `recipes-run.translate.runs-to-a-reading-in-a-recipe-run`, `recipes-run.translate.done-is-per-language-and-source`, `recipes-run.translate.out-of-date-is-said-and-never-paid-unasked`
- Tests: test_a_recipe_run_translates_to_a_reading, test_translate_done_is_per_language_and_source, test_an_out_of_date_translation_is_offered (fichero-server/tests/unit/recipes/, to write)
- Depends on: 7.1
- Size: M

### Stage 8 — Speed, measured (the issues of 2026-12-08 and after)

Each step builds the behaviour lines its issues cite in section 15; where a line names no test, the step writes the test first.

#### Step 8.1 — Kraken reads several pages at once, built where it runs (#7335, #7329)
- Behaviours: `recipes-run.speed.kraken-built-where-kraken-runs`, `recipes-run.speed.kraken-pages-at-once`, `recipes-run.speed.threads-for-cpu-work`, `recipes-run.speed.processes-only-if-threads-short`, `recipes-run.speed.same-as-serial`
- Tests: to write, with the tests those lines name
- Size: M

#### Step 8.2 — Every size comes from the measure (#7335, #7329)
- Behaviours: `recipes-run.speed.gpu-first`, `recipes-run.speed.scales-to-the-machine`, `recipes-run.speed.calibrated-per-place`, `recipes-run.speed.kraken-knobs-measured`, `recipes-run.speed.yolo-knobs-measured`
- Tests: to write, with the tests those lines name
- Depends on: 8.1
- Size: M

#### Step 8.3 — The Mac stays responsive; pages flow between stages (#7329)
- Behaviours: `recipes-run.speed.mac-stays-responsive`, `recipes-run.speed.pages-flow-between-stages`, `recipes-run.speed.model-loaded-once-per-run`, `recipes-run.speed.activity-window-cheap`, `recipes-run.speed.perf-record`
- Tests: to write, with the tests those lines name
- Size: M

#### Step 8.4 — A cloud run is fast and pays once (#7336, #7329)
- Behaviours: `recipes-run.speed.cloud-in-flight`, `recipes-run.speed.cloud-prompt-cached`, `recipes-run.speed.one-call-many-outputs`, `recipes-run.speed.cloud-batch-api`, `recipes-run.speed.reruns-only-what-changed`
- Tests: to write, with the tests those lines name
- Size: M

#### Step 8.5 — Progress counts done work; a failed page stops only that page; a dense page is cut first (#7334, #6752)
- Behaviours: `recipes-run.speed.progress-counts-done-work`, `recipes-run.steps.a-failed-page-stops-only-that-page`, `recipes-run.kraken.dense-pages-cut-first`
- Tests: to write, with the tests those lines name
- Size: M

### Stage 9 — Remote runs on CPU as well as GPU (owner 2026-12-20, #8292; DRAFT until the owner rules)

Each step is about one worker-hour and builds the lines of section 17; the window's side is Stage 8 of
`ui/models-and-compute-window.md`.

#### Step 9.1 — The runner uses the device it finds; steps declare their devices (#8292)
- Behaviours: `recipes-run.remote.runner-uses-the-device-it-finds`, `recipes-run.remote.step-declares-its-devices`
- Tests: test_runner_without_cuda_uses_cpu_and_lands_pages, test_remote_step_declares_devices (to write)
- Size: M

#### Step 9.2 — CPU partitions: no GPU request, cores and memory per shard, core-hours left (#8292)
- Behaviours: `recipes-run.remote.cpu-partitions-are-first-class`
- Tests: test_slurm_script_for_cpu_partition_has_no_gpu_request (to write)
- Size: S

#### Step 9.3 — The pilot measures each place; shards sized from it (#8292)
- Behaviours: `recipes-run.remote.pilot-measures-each-place`, `recipes-run.remote.shards-sized-from-the-pilot`
- Tests: test_pilot_measures_each_place_once, test_shards_sized_from_pilot_speed (to write)
- Depends on: 9.1
- Size: M

#### Step 9.4 — The place chooser: within the cap and the deadline, one line, kept change (#8292)
- Behaviours: `recipes-run.remote.place-chosen-within-cap-and-deadline`
- Tests: test_place_chooser_picks_cpu_at_zero_cap_else_gpu (to write)
- Depends on: 9.3
- Size: M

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
