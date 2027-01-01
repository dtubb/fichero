# Remote Compute — Jobs, engines, fine-tuning and publishing — Design Spec (#TBD)

> **Choosing and running models (#8278):** `ai/choosing-and-running-models.md` owns the ranked choice of a model and its place for each step, comparing two of them, the router, and what a model call does under failure, load and a budget; this spec keeps the training job, the one trainer and a model's card.

> Milestone: remote-compute
> Manual: TBD — "Sending work away, and training your own model": choosing where a run
> happens; what queued, running and finished mean on a cluster; cancelling; training Kraken on
> pages you corrected, and seeing whether it helped; training a language or vision model; what
> comes back to your Mac; publishing a model or a dataset, and what cannot be taken back.
>
> Design-led (Testing Constitution). **Status: DRAFT — first pass 2026-09-20; revised
> 2026-10-03 against the maintainer's rulings (`remote-compute.md`, "Ruled 2026-10-03";
> the review appendix in `remote-compute.md`).** A slice of the compute set: read `remote-compute.md` first. Each
> behaviour carries its own tag and issue; the parts built since 2026-10-03 (training here and on
> Hugging Face Jobs, reading at scale) are tagged where they are (corrected 2026-10-04). **VERIFIED / INFERRED** for our code; **CITED / UNVERIFIED** for
> outside services, with S-numbers from "Sources" in `remote-compute.md`.

## Intent

Wherever a researcher can run a workflow, they can choose where it runs. A job is shown the
same way whatever the target: waiting to send, sending, queued there, running, fetching, done;
or failed, with the reason in words. On a cluster, large work is cut into pieces that run side
by side and can be re-sent piece by piece when some fail. Fine-tuning is a kind of job: a
training set goes out, a model and its scores come back, and the model appears as a card in
the one catalogue, already measured against the researcher's own ground truth, so the first
thing they learn is whether it helped. Publishing is separate, deliberate and honest about
what cannot be undone.

## What exists today

- **The Slurm job describer** and its tests: script, array jobs, sparse re-submit, throttle,
  state mapping, submitter seam, scripted fake (VERIFIED
  `workflows/remote_jobs.py:92-118`, `:310-344`, `:246-302`, `:361-374`, `:458-491`).
- **The submitter that does nothing**: `SshCliSubmitter` builds commands; `enabled` is False;
  with it True every method raises `NotImplementedError` (VERIFIED `:504-553`).
- **A runner that was never written**: the default command is
  `python runner/run_task.py --manifest … --index …` (VERIFIED `:435-442`; absent by search).
- **Run states**: the canonical `RunStatus` that Slurm states map onto (VERIFIED `:17`,
  `:246-263`).
- **The provider list** with local-server rows that speak the OpenAI-style protocol: Ollama,
  LM Studio, oMLX (VERIFIED `llm/providers.py:48-51`); and rows for Kraken, spaCy, Whisper and
  Apple as peers (`:35-47`), as `ai/ai-settings.md` ratified.
- **Kraken on the Mac** now runs inside the engine's own process, loaded once and used one
  operation at a time (VERIFIED `llm/kraken_runtime.py:512-519`; the subprocess of the first pass
  is gone), and fetches readers by DOI from its repository (#4951). Since 2026-10-04 a reader is also trained: on Hugging
  Face Jobs (`training/hf_kraken_train.py`) and on this Mac (`training/local.py`); the line finder is not.
- **The step is registered, not built**: `train-a-model` (line readings and lines in, a model card
  out) is in the job registry (VERIFIED `recipes/jobs.py:143-146`). Its description still says it
  runs "on a cluster, a GPU service or a large Mac", which the 2026-10-03 ruling corrects: Kraken
  and YOLO train on a 16 GB Mac.
- **The one CER is reachable** through `POST /api/documents/{id}/readings/compare`
  (`workflows/transcription_accuracy.py`; VERIFIED `api/routes/document/compare_readings.py:88`),
  labelled `agreement` unless a person checked the reference.
- **What trains today (read 2026-11-19; the list of 2026-10-03 said nothing did):** a Kraken reader on Hugging Face
  Jobs and on this Mac (`training/job.py`, `training/hf_jobs.py`, `training/local.py`); a vision LoRA on Hugging Face
  Jobs (`training/hf_vision_lora_train.py`), converted for MLX on landing (`training/mlx_landing.py`); a YOLO region
  detector on this Mac from a person's regions (`training/yolo_local.py`); a resumable Slurm wrapper, tested with a stub
  trainer (`training/resumable.py`). Not built: Kraken's line finder, YOLO off the Mac, spaCy, a text model, a full
  fine-tune, vLLM, and any publishing of a model.
- **Training sets, scores and cards are designed elsewhere and unbuilt**: `source.train.*`
  (#4947), `source.model.*` and `source.find.*` (#4948). That spec says a Kraken training spec
  "is not written" (`formats-and-training.md:133-135`). For the *running* of training, this is
  it.
- **The Hugging Face dataset bundle is designed and unbuilt** in the exporter
  (`export.huggingface-dataset-ready-bundle`; #4069, #2181, #1806), on the DuckDB Parquet writer
  that is built (`export.duckdb-parquet-not-pyarrow`, [OK]).
- **Open issues this slice answers or serves:** #31 (look into Blackfish), #4621 (Kraken
  capability, including fine-tuning), #4642 (distil a small palaeography vision model).

## Which engine for which work

The maintainer asked for whatever is most efficient on Linux under Slurm, and whether that is
Blackfish or loading the models directly. The honest answer differs by kind of work.

### The evidence

- **A serving engine beats a plain loop by about ten times or more** for language-model
  throughput. vLLM's own measurement was up to 24 times Hugging Face `transformers` (CITED,
  S17; a 2023 figure: trust the order of magnitude, not the number). vLLM and SGLang are within
  the same order of each other; published comparisons are vendors' and are treated as noise.
- **vLLM is slow to start**: about three minutes for an 8B model, most of it compiling and
  warming up, not loading weights (CITED, S17). So it must be started **once for a whole batch
  or a whole session**, never once for a page.
- **vLLM runs with no web server at all**: its offline mode takes a list of prompts and returns
  a list of answers inside one Python process, and its documentation calls that its simplest
  use (CITED, S17). When the work and the model are in the same job, a web server between them
  adds a port, a client and a failure for no gain.
- **vLLM serves one base model with many small adapters**, loaded while it runs (CITED, S17).
  That is exactly the shape of "one 8B model, and an adapter for each researcher's hand". Its
  documentation warns that loading adapters at run time is for trusted settings only, which a
  person's own session is.
- **vLLM under Apptainer on Slurm is an established pattern** with public reference scripts
  (CITED, S17).
- **Hugging Face's TGI is finished**: in maintenance, its repository archived in March 2026,
  its makers pointing to vLLM and SGLang (CITED, S17).
- **llama.cpp** runs the same model file on a Mac, a CPU and a GPU. It is the fallback for a
  Linux machine with no NVIDIA GPU. It is slower than vLLM on a GPU.
- **Kraken has no server.** It is a command and a Python library over PyTorch. The unit of
  parallel work is the process. No figure for pages a second on a GPU has been published
  (UNVERIFIED; to be measured on the maintainer's own pages before any is quoted).
- **Layout detection needs no server.** It is one pass over each image with nothing shared
  between images, which is the only thing a serving engine exists to share.
- **Fine-tuning is never served.** No serving engine trains. It is a batch job.
- **Blackfish** (CITED, S13) is a launcher around the above: it keeps a profile for each
  cluster, caches Apptainer images and models there, submits a job that runs vLLM, waits, and
  opens an SSH forward. It is MIT-licensed, from Princeton, a beta (v1.0.0b2), about a hundred
  open issues. It does inference and batch jobs; no fine-tuning was found. Services started
  from its interface have no authentication (its #534), and its templates rely on vLLM
  listening on every interface (its #537). It needs Python 3.12 and its own server process
  beside ours.
- **PyTorch on Apple silicon** is real and improving (PyTorch 2.14, September 2026, added native
  linear algebra there), but for generating text it is reported several times slower than MLX,
  and the whole model must fit in memory (CITED, S17). PyTorch in the Mac bundle buys *the same
  code on Mac and Linux*, not speed.

### One default for each kind of work

| Kind of work | On the Mac | On Linux with a GPU | Why |
|---|---|---|---|
| **Watched work**: trying a language or vision model on a page, chat | MLX, as today | **vLLM, as a session**, reached as a provider row | the one case with a person waiting; a server is right; adapters load while it runs |
| **Batch reading with a vision model** over a project | MLX, as today (slow for thousands of pages; that is why it is sent away) | **vLLM inside the job's own process**, no web server; large work cut into array pieces | highest throughput, fewest parts; one start-up for each piece |
| **Batch Kraken** (finding lines, reading) | Kraken as today | **Kraken in the job's own process**, array pieces | the only shape Kraken has |
| **Layout detection** | in process (`prep.yolo-detectors-run-and-train`) | **in the job's own process** | nothing for a server to share |
| **Fine-tuning Kraken** | **in the engine's process, in the local ML lane, on a 16 GB Mac** (ruled 2026-10-03; Apple's GPU if Kraken allows it, else the CPU; #5397. Measured
2026-10-04: it does not, Kraken's CTC loss has no MPS kernel, so the CPU) | **`ketos train` / `ketos segtrain` as a job**, Hugging Face Jobs first, then a cluster | batch by nature |
| **Fine-tuning a YOLO detector** | **in the engine's process, in the local ML lane, on a 16 GB Mac** (#5397) | the same trainer as a job | a few dozen to a few hundred boxed pages |
| **Fine-tuning a language or vision model** (for example Qwen2.5-VL 3B with LoRA) | runs, quantised, on a 16 GB Mac; small training runs through MLX are a later slice | **`trl` + `peft` as a job**, Hugging Face Jobs first; LoRA by default, QLoRA when memory is short | batch by nature; one 40 GB GPU is enough for 8B |
| A Linux machine with **no GPU** | | llama.cpp for language models; Kraken on CPU | the honest fallback; the row says "No GPU" |

**Blackfish: learn, do not use, do not wrap** (ruled 2026-10-04, #5458: Fichero's own headless
engine comes first, and a server Blackfish starts is just another endpoint). What it solves, we need: a cache of images and
models on the cluster, submit-then-forward, batch work that resumes. We take those ideas; they
are in `targets-and-connection.md` and below. We do not depend on it because: it would be a
second server, a second job runner and a second list of clusters beside ours, which is the
maintainer's standing worry made real; it covers inference only, and we need fine-tuning and
our own workflows; it is a beta; and two of its open issues run against Fichero's transport
rules. Its licence would allow any of the three choices. Issue #31 can close with this finding.

**All of it behind the one provider list.** A workflow step names a job ("read this line") and
the cascade resolves it to a card (`source.resolve.one-cascade`, #4949). A card says which
engines can run it. On the Mac that resolves to MLX; in the Linux image, to vLLM; for Kraken,
to Kraken on both. The workflow does not change when it is sent away. One new kind of provider
row, `vllm`, is added as a peer of `omlx`. Nothing else about providers is new.

## The design (proposed)

### One runner

The image's "run a package" mode (`compute.image.run-a-package-mode`) runs the **same workflow
code** the Mac runs, over the package's inputs, with providers resolved as above. There is no
`runner/run_task.py`. A training job runs a training recipe through the same entry point.

### Job kinds

| Kind | Input | Output | Array? |
|---|---|---|---|
| `workflow` | a workflow and the selected sources' objects | new passes and readings | yes: one piece for each shard of sources |
| `train-kraken-recognition` · `train-kraken-segmentation` | a training set (#4947) and a base model card, or none | a `.mlmodel`, its training log, scores on the held-out part | no |
| `train-layout` | a training set of checked boxes (YOLO labels) and a base detector card | a detector, its log, precision and recall per region kind on the held-out part | no |
| `train-lora` | a training set, a base model card, a recipe | an adapter, its log, scores; optionally a merged model | no |
| `session` | a base model card, adapter cards | a provider row while it lasts | no |

A **shard** is a fixed number of sources, not one source: one process start (and, with vLLM,
one three-minute warm-up) for each page would waste the allocation.

### One state machine, inside the one job model

A compute job is **a row in the one `jobs` table** of `ui/activity-pane.md`
(its question 9, ruled 2026-10-01): `kind` is what it does (`workflow`, `train-a-model`), its
target is named, a job sent away runs in lane `remote`, and a training job on this Mac runs in
the local ML lane. There is no `compute_jobs` table. The phases below are that row's `state`
(`waiting`, `running`, `done`, `failed`, `cancelled`) with its `waiting_reason` and `progress`
saying which phase, in words:

`preparing` → `waiting-for-yes` → `sending` → `staging-models` → `submitted` → `queued` →
`running` → `finished-there` → `fetching` → `landing` → `done`.

Side phases: `waiting-for-sign-in` (the cluster connection dropped; the job there is
unaffected), `failed` (with a reason from a fixed list and the far side's last lines of
output), `cancelled`, `done-with-problems` (landed, with lines set aside or pieces failed).

Slurm's states fill `queued` and `running` through the existing mapping. Array pieces are child
jobs. A job is `done` only when landed. Global pause stops new sends and polling and never
cancels a job already running on a cluster or on Hugging Face (that costs allocation or money).

### Controlling Slurm

Fichero runs the cluster's own commands for the person, over the one in-process SSH connection
to the login node (`compute.connect.ssh-in-process`), with the person's own account:

| Step of the job | Command | What Fichero records on the job row |
|---|---|---|
| submit | `sbatch --parsable` (an array for many shards) | the scheduler's job id; phase `submitted` |
| watch | `squeue` while queued (with `--start` for the estimate), `sacct` for every open job | phase `queued` or `running`; the estimated start; on the end, state and exit code |
| cancel | `scancel <id>` (or the listed pieces) | phase `cancelled`, once the scheduler confirms it |
| fetch | the SSH carrier (`compute.transfer.ssh-carrier`) from the job's folder | phases `fetching`, `landing`, `done` |

The commands are built by the existing pure builders (`remote_jobs.py`) and shown on request as
"what will run". There is no second way: no shelling out to the system's `ssh`, no script the
person runs by hand, no cluster-side daemon.

### Surviving a time limit

A cluster ends a job at its time limit. Training that takes longer than one limit must carry
on from where it stopped. The pattern is standard (CITED, S18): the job asks Slurm for a signal
some minutes before the limit and for a re-queue; on the signal the trainer saves a checkpoint;
the re-queued job, which keeps its job id, finds the checkpoint and carries on. Workflow pieces
do not need this: a piece that was cut short is simply re-sent, which the sparse re-submit
already supports.

### A model coming back

- **Kraken**: the `.mlmodel` lands as a model file and a card. Kraken on the Mac uses it
  directly. `_SEGMENT_SCRIPT` today always uses Kraken's built-in line finder
  (INFERRED from the fine-tuning plan's reading of `kraken_runtime.py`; to be VERIFIED when the
  slice is cut), so using a trained *segmentation* model needs that one small change.
- **An adapter** (tens to hundreds of megabytes) always comes back. On Linux it is used as it
  is, by vLLM, beside its base model.
- **For MLX on the Mac**, the documented route is: merge the adapter into the base model where
  it was trained; bring the merged model home (about 16 GB for an 8B model at 16 bits, by the
  resumable transfer); convert and quantise it on the Mac with `mlx_lm.convert`, which only
  runs on Apple silicon (CITED, S19). Whether MLX can load a PyTorch adapter without merging is
  UNVERIFIED, so this set assumes it cannot. **This route is called nowhere in Fichero today,
  so it is its own slice, with its own test, and is not promised until that test is green.**
- Every model that comes back is **scored at once** against the project's ground truth
  (`source.train.measured`, #4947) and its card names the training set it came from
  (`source.train.model-lineage`). A model whose scores are worse than its base is shown as
  worse, not hidden.

### Where a trained model lives, and sharing it (ruled 2026-10-06, #5539)

Ruled by the maintainer 2026-10-06: a trained model lives inside its project, its card and its
weights both, in the project's package (not kept once in the machine's store and referenced by
checksum); an audited action makes it global; a model trained on data that may not be released
(the notebook corpus's) is never publishable, wherever it is copied. Training, fine-tuning and distilling are recipe
steps like any other (the guided path in `source/models-chains-and-projects.md`), run by the job runner
under the memory rules below and where the compute is (Hugging Face Jobs, ACENET or another Alliance
cluster, a bigger Mac).
- `compute.model.lives-in-project` — **[PARTIAL]** (#5539) *Built (engine) for Kraken readers, vision
  students and YOLO layout models: a training job lands the model in `<project>.fichero/models/` (a reader's
  `.mlmodel` and `fichero-card.json`; a student's `mlx/` build, `adapter/` and, when kept, merged `hf/`
  weights; a YOLO model's weights and card, `training/yolo_local.py`),
  with paths on the card relative to the model's folder; the resolvers look in the engine's global store,
  then in every open project, so a reader or step names the model by the same id as before, and a model
  landed before the ruling keeps working from the global store. The project's Models node shows where
  each model lives (`lives`: `project`, `global`, `both`). Tested in
  `fichero-server/tests/unit/training/test_models_live_in_the_project.py` and
  `fichero-server/tests/unit/training/test_yolo_regions_training.py`. Not built: spaCy pipelines (no
  training lands them yet).* A model made for a project lives in it: its card and its
  weights (a Kraken `.mlmodel`, a 4-bit vision student, a spaCy pipeline, YOLO weights), so a project
  copied or moved to another Mac carries its models. (On 2026-10-06 a project copied to the M1 Air
  showed its vision student as not here and lost its Kraken fine-tunes, #5535.)
- `compute.model.backed-up-with-project` — **[OK]** (#5539) *Built: every snapshot of a project
  (`storage_snapshots.snapshot_library`, the safety net before risky operations included) copies its
  `models/` folder, cards copied and weights hard-linked (weights are written once); a restore brings
  back any model the project lost and never overwrites or removes one trained since. Tested in
  `fichero-server/tests/unit/db/test_snapshot_keeps_project_models.py`.* A backup of a project keeps
  its trained models; a backup that loses one is a defect.
- `compute.model.make-global` — **[OK]** (#5539) *Built: `POST
  /api/training/models/make-global`, one audited action (`training.make_model_global`), copies a
  project's model, card and weights, into the engine's global store; the project keeps its copy; 404 when
  the project holds no such model, 409 when the global store already has one by that id (never
  overwritten); CLI and MCP from the OpenAPI. The app's command on the model node, "Make Available in
  Every Project" (`FocusedCommandButtons+Train.swift` `MakeModelGlobalMenuItem`, through
  `TrainedModelsStore.swift` `makeGlobal`). Tested in
  `fichero-server/tests/unit/training/test_models_live_in_the_project.py`,
  `fichero/Tests/Unit/general/Models/TrainedModelNodeActionsTests.swift` and
  `fichero/Tests/Unit/general/App/ProjectTrainMenuTests.swift`.* "Use in all projects" puts the model in the app's model
  store; every project's discovery and bake-off can then offer it.
- `compute.model.never-publishable-stays-so` — **[OK]** (#5539) *Built: Make Global copies the card
  unchanged, `not_for_release` included, and reports `may_publish` from it. Tested in
  `fichero-server/tests/unit/training/test_models_live_in_the_project.py::test_make_global_keeps_a_model_that_may_not_be_released_unreleasable`.* A model that may not be
  released (the notebook corpus's: trained on data that may not be released) stays so wherever it is copied.
- `compute.model.publish` — **[GAP]** (#5539) To Hugging Face or Zenodo with its card, its base's
  licence, the training data's consent (refused where the data may not be released) and its scores with
  the sets they were measured on (`compute/distillation.md`, best practice).
- `compute.model.training-is-a-recipe-step` — **[PARTIAL]** (#5539) *Built: an assembled recipe carries a
  `train-a-model` step (`recipes/assemble.py`, `recipes/jobs.py`), and under `here` the runner asks after each step
  whether training is due and starts it (`recipes/runner.py` through `train_offers.start_when_ready`). Tested in
  `fichero-server/tests/unit/recipes/test_training_starts_by_setting_5440.py`. Not built: the step is not run by the
  runner's own step loop like the others (it is started beside it as a `train-a-model` job), and fine-tune and
  distil steps have no recipe job.* a train, fine-tune or distil step is a
  recipe step like any other, run by the job runner; today training starts from its own routes.
- `compute.model.one-id-one-model` — **[GAP]** (#5539) two open projects holding different models under the
  same id (a vision student's id is its name, `fichero-trained/<name>`) each resolve to their own; today
  the resolver takes the global store's, else the first open project that holds one.

### Models in memory: loading, unloading, never leaking (maintainer 2026-10-06, #5537)

The engine runs beside the person's own work on a Mac that may have 8 GB (`user-machine-always-useful`),
so every model it loads is held on purpose, counted, and let go. One rule set for every runtime
(Kraken, MLX vision and text, spaCy, embedding models, Whisper, YOLO, any torch model):

1. **One owner per runtime.** Each runtime has one model cache, keyed by the model's identity; no job,
   page or candidate loads its own copy. A second request for a loaded model reuses it.
2. **A budget, not luck.** The engine keeps the sum of what its loaded models hold under a memory
   budget derived from the machine (and the person's Settings); loading a model that would cross it
   unloads the least recently used first. A model that cannot fit at all is refused before the job
   starts, in words, with the model that would fit (never a text-only model offered to read images).
3. **Unload when idle and when a project closes.** A model idle for a short period (Kraken: 120 s) is
   released with its helper processes; closing a project releases what only it used; engine shutdown
   releases everything. A page being processed is never interrupted.
4. **One memory check.** The job throttle and every runtime's guard ask one function with one margin
   (`throttle.memory_short`); a job that does not fit **waits** (paused, resumable, its progress kept),
   it does not fail.
5. **No orphan processes.** A model server the engine starts is watched and ends with the engine,
   and stops after an idle period (#5529).
6. **Known traps are designed out.** Kraken reads on the CPU by default: on Apple's GPU, torch caches
   a compiled graph per new line shape and never frees it (measured 2026-10-06: ~6 GB of an 8.7 GB
   engine). Any runtime with such a cache gets the same treatment.
7. **Measured, not assumed.** Each runtime has a leak test the gate runs: the same model reading many
   pages of varied shape keeps its footprint within a bound, and its cache evicts when idle. Activity
   shows what each loaded model holds and why a job is waiting.

8. **Plan the run for the smallest Mac.** The target is an **8 GB M1**: a recipe with many steps using
   different models is scheduled so the Mac never holds two big models at once — steps that share a
   model run together across the volume (all pages through the line reader, then all through names,
   rather than every model per page), a model is loaded once per run, and the plan states the peak
   memory before Start. Training and distilling go where the compute is — Hugging Face Jobs, ACENET or
   another Alliance cluster (Rorqual), or a bigger Mac — and the model comes home sized to run on the
   8 GB Mac (4-bit for vision models, CPU for Kraken).

9. **Order of operations at archive scale (#5540).** A run over a few hundred pages runs step by step across
   all its pages (one model load per step). A run over an archive — e.g. 800 folders of 100–500
   images, 80,000–400,000 pages — runs in **batches**: a batch is a folder (or about 50 pages, whichever
   is smaller); within a batch the steps run one after another, each model loaded once for the batch;
   batches run one after another, so finished folders appear early and can be read, checked and
   corrected while the rest runs. Batches go in the order the person is likely to need them: the
   folder they are working in first, then the order of the project's tree; a person can move a folder
   to the front. Every batch is a checkpoint: a stop, quit or crash resumes at the next unfinished page,
   never redoing finished ones. A batch where a step fails on some pages does not stop the run: those
   pages are recorded as failed (by step and folder) and the run carries on, ending "done with failures"
   with Read Again for just those pages; a step that fails outright on 3 batches in a row stops it
   (provisional, #5540, awaiting the maintainer's ruling). The plan states, before Start, the number of batches, pages, the time
   per batch measured on this Mac, the whole run's estimate, disk it will use, and peak memory; Activity
   shows progress per folder, not one bar for 400,000 pages. Background throttling and the memory rules
   apply between pages and between batches. A cheap step that every later step needs (finding lines,
   splitting pages) may run a batch ahead, so the next batch never waits for it.
   Behaviours (`source/models-chains-and-projects.md`): `source.recipe.folder-scoped-start` (Start on one
   folder), `source.recipe.batch-at-archive-scale` (a folder or 50 pages a batch, every step on a batch
   before the next), `source.recipe.batch-checkpoint` (each batch a checkpoint; resume redoes nothing) and
   `activity.run.progress-per-folder` ("N of M folders"). Not built from this rule: the person's folder
   first and moving a folder to the front, the plan's per-batch time, disk and batch count, and a cheap
   step running a batch ahead.

Built (#5529, 54c493940): rules 4, 5, 6, and 3 for Kraken. Not built (#5537): the budget (2), the per-runtime
owners and idle/close unloading for MLX, spaCy, embeddings, Whisper and YOLO (1, 3), the leak test per
runtime (7), and Activity's memory view.

What the memory check does for a local model's load (#5537), each pinned in
`fichero-server/tests/unit/llm/test_memory_waits_5537.py` with injected readings:

- `compute.memory.measured-free` — **[OK]** (#5537) "free" is what macOS can hand out: its own
  free percentage (`kern.memorystatus_level`, the number `memory_pressure` prints; the kernel keeps it
  from the Mach free, active, inactive and speculative pages — everything not wired or compressed)
  times physical memory, never only the free + inactive + speculative pages, which leave out what
  the compressor frees. On the 8 GB Air at 2.2 GB raw free and 64% free by pressure, a 3B vision
  model loads. The job throttle and every guard read this one number (rule 4). *Built in
  `llm/kraken_runtime.py` (`kern.memorystatus_level`); tested in
  `fichero-server/tests/unit/llm/test_memory_waits_5537.py`.*
- `compute.memory.need-is-weights` — **[OK]** (#5537) a local model's need is its resident weights
  (its 4-bit download, or a trained model's own weight files) plus a 1 GB margin for reading a page
  — 3.9 GB for the 3B; `FICHERO_MLX_MEMORY_NEED_MB` overrides it on one machine. The margin is set
  from evidence (the 3B read pages on the 8 GB Air), not yet from a profile; the run's peak memory
  (below) is how it is re-measured.
- `compute.memory.too-big-refused-up-front` — **[OK]** (#5537) a model whose need is above three
  quarters of the Mac's memory (6 GB on 8 GB: the 7B and 8B 4-bit vision models) is refused before
  the job starts, with a vision model that would fit (rule 2); it never waits.
- `compute.memory.short-waits` — **[OK]** (#5537) a model that fits the Mac but not the memory free
  right now waits: first the engine lets go of its own idle models (Kraken's readers unless a page is
  reading with them, idle embedding models; a switch stops the other model's server), then the page
  waits, its row saying "Waiting: memory is tight: <model> needs about X GB …, this Mac has about Y
  GB free", and looks again every 5 s; it fails only after 5 minutes, with that reason. Pressure
  CRITICAL refuses the load the same way. Stop and Pause on the run end the wait. *Built:
  `llm/local_inference.py` (`MEMORY_LOOK_AGAIN_SECONDS`, `MEMORY_WAIT_LIMIT_SECONDS`); tested in
  `fichero-server/tests/unit/llm/test_memory_waits_5537.py` and
  `fichero-server/tests/unit/jobs/test_memory_gate_frees_idle_models_6129.py`.*
- `compute.memory.decided-before-start` — **[OK]** (#5537) the wait and the refusal are decided
  before the model server starts, so a refusal costs no start (it was ~50 s a page). A model already
  loaded is not checked again. *Tested in `fichero-server/tests/unit/llm/test_memory_waits_5537.py`.*
- `compute.memory.run-peak` — **[OK]** (#5537, #5555) a run's account (`run_usage`, in the run's status)
  carries the engine's and the model servers' peak memory (physical footprint, sampled each second).
  Since #5555 the run's account (`activity.run.account`) carries the peaks, the peaks so far while the
  run runs, and Activity's run row shows them
  (`fichero-server/tests/unit/jobs/test_run_account_5555.py`,
  `fichero-server/tests/unit/llm/test_memory_waits_5537.py`, and in the app
  `fichero/Tests/Unit/general/Models/ActivityDetailsTests.swift` "Peak memory, Fichero Server" / "Peak memory, model
  server"). Before Start, see `compute.memory.plan-states-need`.
- `compute.memory.reads-follow-memory` — **[OK]** (#5537) how many reads (pages, or a page's line
  batches) the engine's local model server is asked at once is decided from the model's need and the
  Mac's memory, in one place (`local_inference.local_reads_at_once`), and held at the call
  (`llm.model_call_slot`) whoever asks — a page, a line reader's batches, a batch call — across every
  run: (half the Mac's memory − the weights) ÷ the 1 GB per-read margin, at least 1, at most 4. On an
  8 GB Mac a 3B vision model reads one page at a time; on 16 GB it reads four, an 8B two. Cloud models
  keep their parallelism. On the 8 GB Air (2026-10-06) four pages at once, each line reader asking
  four batches, ran the server out of memory mid-read. Pinned in
  `fichero-server/tests/unit/llm/test_reads_follow_memory_5537.py` with injected memory. The rule is
  set from that evidence, not a profile; the run's peak memory is how it is re-measured.
  **SUPERSEDED in part (owner 2026-11-13 night, #6584):** cloud models no longer keep an unbounded parallelism: the one
  cap per provider across every run holds them (`ui/activity-pane.md` `activity.limits.one-cap-per-kind-across-everything`,
  3 at once by default); the test's cloud case now pins that cap.
  **[OK]** (#5654) the model lane runs that same number: in a project's work each call is a job on the
  model lane, which runs one job at a time, so the review read one page at a time while the plan said "reads
  4 pages at once" (2026-10-10 demo). Calls to the engine's own model server for the model the lane has
  running share the lane, as many at once as `local_inference.reads_at_once_for_model` (the number the plan
  states, the read slot holds and the server batches); any other job (a Kraken page, an embed, another
  model) waits for them all to end. Pinned through the real lane in
  `fichero-server/tests/unit/jobs/test_model_lane_reads_what_the_plan_says_5654.py`.
- `compute.apple-vision.bounded-and-deadlined` — **[PARTIAL]** (#5392, #5537) every Apple Vision call in
- `compute.apple-vision.worker-recycles-itself` — **[PARTIAL]** (#5392 and its 2026-10-25 comment; owner ruling A, Test 17) Apple Vision runs in ONE forked child process (`workflows/tools/apple_vision_worker.py`), one call at a time. A call that does not return within its deadline makes the engine KILL that child and start a new one for the next call: nothing is left stuck (`stuck` stays 0, the child's memory returns), the page that timed out fails in words ("Apple Vision did not finish this page within 300 s, so its worker was stopped; a new one starts for the next page and this page can be read again"), and no message ever asks the person to restart the engine. A child that dies fails its page and is started again. Forked, not exec'd (the shipped engine has no Python of its own, as `db/embed_process.py` says); the parent loads the ObjC runtime already (its packages import Quartz), so the child is forked with OBJC_DISABLE_INITIALIZE_FORK_SAFETY set and the parent never imports the `Vision` framework itself; `FICHERO_APPLE_VISION_START=spawn` execs a child on a dev engine; `FICHERO_APPLE_VISION_IN_PROCESS=1` keeps the old thread path for tests and bare tools. Tests: `fichero-server/tests/unit/workflows/test_apple_vision_worker_recycles_5392.py` (a call that never returns, the respawn, many stuck pages never closing the gate, the call's own error, a dead child, the parent importing no Vision). *Part 2 is built here too: a page failed by a stopped or dead worker names a passing cause (`workflows/page_retry.py`), so the per-page retry reads that page once more in the new worker; only that page is read (the done pages are untouched, the never-rerun rule), and a second failure is the page's own, offered by the run's Read them again. Not verified: real Vision surviving the fork, and a real run's retry (the M4 / builder, on the Owner checks list).* *Built / Not built (#7084): not built as written above. The engine no longer forks the child on an M1 (SIGSEGV in Vision); it runs Apple Vision on its own threads behind the gate and deadline, `FICHERO_APPLE_VISION_START=spawn` starts an exec'd child, and any other value is refused. This text keeps the ruled behaviour until an owner or manager ruling rewrites it; the test file `test_apple_vision_not_forked_7084.py` pins what is built instead.*
  the engine (a Transcribe page, a PDF page, a node on the apple provider through `llm.vision`, Economy
  HTR, the page splitter's outline) passes one engine-wide gate (`vision_base._apple_vision_call`, and
  `_apple_vision_call_sync` off the event loop): at most the smaller of two pages at once (the bound
  for correctness) and what memory allows — one at a time while `throttle.memory_short` finds less
  than the 1 GB per-read margin free or pressure critical, asked again while a page waits. Each call
  has a deadline (300 s, `FICHERO_APPLE_VISION_TIMEOUT`) that also covers waiting for the gate; a page
  stuck in Apple's recogniser fails "Apple Vision did not finish this page within … s" and the run goes
  on; a page whose deadline or Stop came before its turn never starts. Evidence (2026-10-03, 104
  notebook photos): the fan-out started all 104 at once and four threads deadlocked in
  `VNRecognizeTextRequest` (0% CPU, the run "running" forever). The first gate (30e7038a6) missed
  the apple-provider route, Economy HTR and the splitter's own detection. Pinned through the real
  fan-out (`process_vision`, every file at once) with a stub that deadlocks when entered beyond the
  bound, memory short → one at a time, a stuck page failing by name, in
  `fichero-server/tests/unit/workflows/test_apple_vision_is_gated.py`. Stop ending a run whose page
  is inside a native call is `activity.run.stop-reaches-in-flight-calls` (#4402).
  *Built, unrun until an M4 pass (manager, 2026-10-21, P1):* a call that times out inside the recogniser FREES its gate slot at once (`_AppleVisionGate.give_up`, also on a Stop that cancels the page) and its page fails by name (`AppleVisionTimeout`); later reads go on normally, so a recogniser that holds calls for ever no longer closes the gate. The abandoned calls are counted until they return; at `APPLE_VISION_STUCK_CEILING` (4) a new call fails at once with `AppleVisionStuck` ("Apple Vision is stuck … Restart the engine to clear it"), a timeout subclass, so its handlers still catch it. *Not built:* the app does not yet offer the restart on that error; a freed slot lets more calls into a recogniser that is already holding some, which is the cost of the ceiling being 4 rather than 0. *Test:* `fichero-server/tests/unit/workflows/test_apple_vision_stuck_5392.py` (a recogniser that never returns: its page fails within the timeout, the next call gets a slot and succeeds, past the ceiling a call fails fast with the named error).
- `compute.memory.server-death-said` — **[OK]** (#5537) when the engine's model server dies under a
  request, the page's cause is "The local model server stopped while reading: <its last output>" (e.g.
  Metal's "Insufficient Memory"), never "An error occurred during streaming"; the server's last output
  is written to the engine log when the engine finds it exited (once per process; also a server whose
  run's event loop has ended, found by its pid); and the page counts as a passing failure, read once
  more after the server restarts (`page_retry`, #5555). Pinned with a real server process that dies
  mid-answer.
  **[OK]** (#5606) the reason is words, never the server's own output: "The local model server
  stopped while reading this page" when it died on its own, "Stopped: the engine was shutting down"
  when the engine stopped it as it ended; the server's last output goes to the job's log
  (`GET /api/activity/jobs/{id}/log`, on the page's model-call row). Before: a page's reason was the
  MLX server's log ("The local model server stopped while reading: 2026-10-07 23:47:43,151 - INFO -
  Decode progress: …"), though the engine had stopped the server as it shut down. Built: the engine
  marks the servers it stops as it ends (`shutdown_managed_local_inference_services`), and
  `llm._local_server_stopped` words the reason and keeps the output on the call's row
  (`jobs.note_call_log`), which the job log reads (`jobs.logged_lines`). Tested through the tree and
  the log routes with a real model-lane slot under a real run (`fichero-server/tests/unit/jobs/test_activity_one_truth_5606.py`); the real dying server's
  reason in `fichero-server/tests/unit/llm/test_reads_follow_memory_5537.py`.
- `compute.memory.local-call-judged-by-progress` — **[OK]** (#5537) a call to a model served on this
  Mac (the engine's MLX server, Ollama, LM Studio; vision, chat, structured and batch alike) streams its
  answer and is judged by progress, not wall time: while tokens arrive it runs on (the answer's length
  is bounded by its token ceiling), and it fails only when nothing new has arrived for the no-progress
  window (`local_inference.LOCAL_NO_PROGRESS_SECONDS`, 120 s, which also covers reading the prompt
  before the first token), with the cause "the model stopped answering for 120 s" — never a bare
  "ReadTimeout" or "exceeded 75.0s — provider hang". That cause is a passing one: the page is read once
  more (`page_retry`) before it fails. Cloud calls keep their wall-clock cap. Evidence: 16 GB MBP,
  2026-10-07, the Paleographer Review's long prompt failed 9 pages "ReadTimeout" under normal memory
  pressure; the 8 GB Air failed slow pages "vision exceeded 75.0s — provider hang" while swapping.
  Pinned against a stub OpenAI-shaped server on 127.0.0.1 (a steady answer past the old cap succeeds,
  a quiet one fails after the window with the worded cause, a quiet answer then a good one) in
  `fichero-server/tests/unit/llm/test_local_no_progress_5537.py`, and the page's one retry through a
  real run in `fichero-server/tests/unit/jobs/test_local_no_progress_retry_5537.py`. Not yet seen on a
  real MLX server; the 120 s window is a choice, not a measurement.
- `compute.memory.plan-states-need` — **[PARTIAL]** (#5537, rule 8) the start plan's estimate states,
  for each run pinned to a model on this Mac's model server, the model's need, how many pages at once
  it reads on this Mac and the peak that comes to ("… needs about 3.9 GB; on this Mac (8.0 GB) it reads
  one page at a time, about 3.9 GB at most"). Not yet: a run on the workflow's own default local model
  (no pin), Kraken's and the other runtimes' share, the run's peak across its steps, and the app
  showing it.

### Publishing

Publishing is the exporter's work and the model-card spec's; this set asks for it and states
what a compute job adds. The field has two homes, and they serve different things (CITED, S14):

- **Zenodo and the HTR-United catalogue** are where palaeographers publish Kraken models and
  transcription ground truth. A deposit gets a citable DOI. Kraken has its own publish command
  and metadata scheme for it.
- **The Hugging Face Hub** suits adapters, merged models and datasets. It offers private
  repositories (100 GB free), **gated** repositories where each request is approved by a named
  person and can be asked custom questions, fine-grained tokens limited to chosen repositories,
  resumable uploads, and Parquet datasets that its viewer reads directly.

What publishing must ask first, every time, whatever was agreed for sending:

1. Who may get this: *only me* (private), *people I approve* (gated), *anyone* (public).
   **Private is the default.**
2. For a dataset or a model trained on the project: the community question of
   `transfer-and-results.md`, asked **again**, in its publishing form, because a model can
   carry what it was trained on.
3. The licence, from the card or the training set's own description.
4. One sentence, before the first upload to a given place: **taking something down afterwards
   is slow and may be incomplete.** On the Hub it takes several steps, storage is freed over
   about a day and a half, and anyone who already fetched it keeps it (CITED, S14).

The default for anything that may be community-held is *restricted until agreed*, not *open
until someone objects*.

## Behaviors

All [GAP]: designed, not built.

### Jobs

- `compute.job.choose-where` — **[GAP]** (#5240) wherever a workflow can be run, the person can choose a target
  from those that are green and able to run it; the default is this Mac. The choice can be
  saved as a project's default only after a yes for that project and target
  (`compute.leave.yes-is-recorded-and-scoped`). *Data:* `capabilities` of each target against
  the workflow's model cards. *Test:* a workflow needing an MLX-only model offers only this Mac,
  and says why the others are absent. The time, cost and greenhouse gas shown beside each
  target are owned by `activity.run.where-and-estimate`; this line is the chooser.
- `compute.job.one-runner` — **[BROKEN]** (#5240; `remote_read/runner.py` is a second runner, its crop and parsing mirrored from `llm/line_reader.py`) a `workflow` job runs the same workflow code, with the same step
  semantics, as a run on the Mac. No separate runner exists. The rule for runs on the Mac (every way a run starts goes through the
  runner) is owned by `activity.run.one-way-to-run`; this line adds only that the image runs the
  same runner. *Existing data:* the default
  `runner_command` in `build_remote_run_spec` (`workflows/remote_jobs.py` `build_remote_run_spec`) is replaced by the
  image's "run a package" command. *Test:* the same three-page workflow on this Mac and in the
  cpu image yields identical readings.
- `compute.job.one-state-machine` — **[PARTIAL]** (#5240, #5353) *Built for training (#5398): a `train-a-model` job is a row in the one `jobs` table, lane `remote`, with `target` and `detail` (request, far-side id, phase history) columns; workflow runs are rows too since 2026-10-04 (`activity.jobs-are-a-tree`); a remote job a run sends is not yet under its step (`activity.remote-under-its-step`), and `job.updated` broadcast on every phase is not built. The one job model is owned by `activity.one-job-model`; this line owns only the remote phases.* every compute job, on every target, is a row in
  the one `jobs` table (`activity.one-job-model`), moves through the phases above and no others,
  and each change is stored and broadcast as `job.updated`. *Data:* the `jobs` row, plus what a
  remote job adds to it: target id, package manifest hash, far-side ids, phase history. No
  `compute_jobs` table. *Existing data:* none. *Test:* pure transitions; illegal ones raise; a
  remote job appears in `/api/jobs` beside local ones.
- `compute.job.done-means-landed` — **[GAP]** (#5240) see `compute.land.completed-means-landed`.
- `compute.job.array-by-shard` — **[PARTIAL]** (#5240; built for reading at scale (#5398, #5457): `remote_read/job.py` (one Hugging Face Job a shard, one row; on a cluster every shard still to send as ONE array, `remote_read/slurm_target.py` `SlurmReadTarget.submit_all`) and `remote_read/slurm.py` `describe_slurm_read` (`--array=0-19` for 1,000 at 50); tested in `fichero-server/tests/unit/remote_read/test_read_on_slurm.py` and `fichero-server/tests/unit/remote_read/test_read_at_scale_job.py`; not yet for a `workflow` job) a `workflow` job over many sources is one Slurm array job, one
  piece for each shard of a fixed number of sources; the number is a setting on the job with a
  default that amortises start-up. Built as a pure rule for one piece for each *file*
  (`api/routes/ai/hpc.py` `dry_run_submit`); this changes the unit to a shard. *Test:* 1,000
  sources at 50 to a shard yields `--array=0-19`. Built (#8391): a Hugging Face read is refused at start under a $0 or unset cap (`fichero-server/tests/unit/remote_read/test_read_at_scale_job.py`).
- `compute.job.sparse-resubmit` — **[PARTIAL]** (#5240; built for reading at scale (#5398): `remote_read/job.py` `resend_failed` re-sends only the failed shards, on a cluster as one sparse array; `describe_slurm_read(shards=[3, 7])` gives `--array=3,7`; tested in `fichero-server/tests/unit/remote_read/test_read_on_slurm.py` and `fichero-server/tests/unit/remote_read/test_read_at_scale_job.py`; not yet for a `workflow` job) when some pieces fail, "Send the failed pieces again" submits
  only those indices. Built as a pure rule (`workflows/remote_jobs.py` `build_array_directive`, `_compress_indices`). *Test:* fixture:
  pieces 3 and 7 of 10 fail; the re-submit names `3,7`; the other eight are not re-run and
  their results are landed once.
- `compute.job.live-submit` — **[PARTIAL]** (#5240) *Built for reading at scale and training on a cluster (#5457,
  #5769): `remote_read/slurm_target.py` `SlurmTarget` / `SlurmReadTarget` send the package, `sbatch`, poll with
  `sacct`, `scancel` and fetch results over the person's own SSH connection (`SshShell`), each a phase of a
  `read-at-scale` row in the one job table, behind the pages-leave yes. Tested in
  `fichero-server/tests/unit/remote_read/test_slurm_target.py` and
  `fichero-server/tests/unit/remote_read/test_read_at_scale_job.py`. Not built: `SshCliSubmitter`
  (`workflows/remote_jobs.py`) still carries the `enabled` flag and stays disabled, so a `workflow` job is not
  submitted; the two paths are separate code.* Fichero controls Slurm itself: `SshCliSubmitter`'s `submit`
  (`sbatch`), `poll` (`squeue`, `sacct`), `cancel` (`scancel`) and the fetch of results are
  implemented over the in-process SSH connection with the person's own account, each a step of a
  row in the one job table (`compute.job.one-state-machine`), and the `enabled` flag goes away: the guard
  against accidental submission is now the consent sheet and the owner role, not a constant.
  *Existing data:* `DryRunSubmitter` stays as the test fake; the dry-run route stays as "show
  me what will run". *Test:* fixture: submit returns the scheduler's job id; poll follows it to
  COMPLETED; cancel ends it.
- `compute.job.poll-is-gentle` — **[PARTIAL]** (#5240; built for Hugging Face (#5398): one `list_jobs` call a round for every shard of a run (`HfJobsTarget.statuses`); built for a cluster read (#5457): one `sacct` call a round for every array of one run (`remote_read/slurm_target.py` `SlurmReadTarget.statuses`), tested in `fichero-server/tests/unit/remote_read/test_slurm_target.py`; not built: one call across all of a person's open jobs on a cluster, and the stated interval) polling a cluster is one `sacct` call for all of a person's
  open jobs on that cluster, no more often than a stated interval (default 60 seconds), and
  stops when none are open. *Test:* three open jobs produce one call for each interval on the
  fixture's log.
- `compute.job.queued-says-so` — **[GAP]** (#5240) a job waiting in a cluster's queue reads "Queued on *name*",
  with the scheduler's estimated start (`squeue --start`) if it gives one; it never reads "running". *Data:* the
  existing `QUEUED_SLURM_STATES` (`workflows/remote_jobs.py`), and a cluster read's PENDING shard already reads
  "waiting in the queue" (`remote_read/slurm_target.py` `_WORDS`), without the cluster's name or the estimated
  start. *Test:* pure.
- `compute.job.fails-with-a-reason` — **[PARTIAL]** (#5240) *Built for a cluster read (#5457): a failed shard's
  Slurm state is said in words from a fixed table (`remote_read/slurm_target.py` `_WORDS`: ran out of time, ran
  out of memory, the node failed, pre-empted, cancelled) and `SlurmTarget.last_lines` fetches the far side's
  last lines; tested in `fichero-server/tests/unit/remote_read/test_slurm_target.py`
  (`test_sacct_rows_become_one_status_per_task_in_words`). Not built: *a model was missing* and *the step
  refused*, the package's exit record, and a `workflow` job.* a failed job carries a reason from a fixed list (*out of
  time*, *out of memory*, *node failed*, *a model was missing*, *the step refused: …*,
  *cancelled by the cluster*) and the last lines of the far side's output, fetched before the
  job folder is cleaned. *Data:* Slurm's state (`TIMEOUT`, `OUT_OF_MEMORY`, `NODE_FAIL`…;
  mapping in `workflows/remote_jobs.py` `map_slurm_state`) and the package mode's exit record. *Test:* one for each reason.
- `compute.job.cancel-everywhere` — **[PARTIAL]** (#5412, #5240) *Built for reading at scale: Stop cancels the
  running shards on Hugging Face and a cluster's whole array in one `scancel` (`remote_read/job.py`,
  `remote_read/slurm_target.py` `SlurmReadTarget.cancel_all`), lands the shards the far side had finished and
  cancels only the rest; tested in `fichero-server/tests/unit/remote_read/test_read_at_scale_job.py`. Not built:
  training jobs, a `workflow` job, and a test for each state.* cancelling a job stops sending, cancels it on the target,
  fetches nothing more, cleans the far side, and lands nothing that was not already landed.
  *Test:* cancel in each state.
- `compute.job.survives-the-app-quitting` — **[GAP]** (#5240) a job on a target carries on while the Mac sleeps
  or Fichero is closed; on next launch the state is caught up by one poll, and fetching and
  landing resume. *Test:* stop the server in `running`; restart; the job reaches `done`.
- `compute.job.resources-from-the-card` — **[GAP]** (#5240) the GPU, memory and time a job asks for come from the
  model cards it uses and its size, shown and changeable before sending; they are never silent
  constants. On Alliance clusters the GPU is asked for by its model name (CITED, S7). *Data:*
  `SlurmJobConfig` (`workflows/remote_jobs.py` `SlurmJobConfig`), filled from cards. *Test:* an 8B LoRA
  recipe proposes one GPU of at least 40 GB.
- `compute.job.costs-shown-where-known` — **[PARTIAL]** (#5240) *Built for training (#5398): the price per hour is read from `list_jobs_hardware` and returned when the job starts, and the time limit is always sent; no app sheet shows it yet.* for Hugging Face Jobs, the price for each hour of the
  chosen hardware is shown before sending, read from its API, and a time limit is always set
  explicitly because the service's default is 30 minutes (CITED, S12). *Test:* recorded API.
- `compute.job.everywhere` — **[GAP]** (#5240) jobs can be listed, started, watched and cancelled from the app,
  MCP and the command line, with one exception: only a person in the app can say yes
  (`transfer-and-results.md`). *Test:* cross-surface invariant.
- `compute.job.recipe-is-a-slurm-chain` — **[GAP]** (#5458) a recipe run on a cluster is a chain
  of Slurm jobs, one per recipe step, each submitted with a dependency on the step before, and
  each its own row in Activity. (Ruled 2026-10-04.)
- `compute.job.own-projects-own-allocation` — **[GAP]** (#5458) Fichero runs only the person's own
  projects on their own allocation; it never runs work for other people from one person's
  allocation, and the docs say how someone else sets up their own. (Ruled 2026-10-04.)

### A run on this Mac: stopped, failed pages, reading them again (#5555)

Found on the 8 GB Air (2026-10-06): after an engine restart a ten-page run said "running" for good; three
pages failed while a model loaded and nobody read them again. Each pinned in
`fichero-server/tests/unit/jobs/test_run_account_5555.py` through the execute route, the run's status, Activity's
routes and a project opened through the database manager.

- `compute.run.interrupted-on-start` — **[OK]** (#5555) when the engine opens a project, every run it did not
  finish (running, waiting to start or paused, with no worker in this engine) is marked interrupted: its
  record and its row in Activity say "Interrupted: the engine stopped at HH:MM, before this run finished",
  the time being the last work the run recorded (its pages' rows), in this Mac's time. Its checkpoint is
  kept, so its account still counts the pages done and left, and it offers "Read the N pages not done"
  (`compute.run.read-failed-again`). This is done on every open, not left to the activity tracker's sweep,
  which was skipped whenever the tracker was first made off an event loop: the ghost run. Stored jobs go
  back to waiting and carry on, as before (`activity.durable.poison-item`); a recipe run carries on and
  skips the pages its steps already did. Not built: the interrupted run is not resumed in place from its
  checkpoint (`activity.durable.lease-not-fail`); its pages not done are read by a new run.
  *Changed 2026-11-21 (#6732, owner: interrupted runs resume from the launch alert):* only a run with no checkpoint is
  marked interrupted as above. A run with a checkpoint is held: its record and rows `paused`, "Paused: the engine stopped
  at HH:MM; Resume carries on from its last finished page", its documents not settled; the launch alert lists it and its
  Continue resumes the same run in place (`activity.launch.nothing-starts-one-alert`). A resume that cannot proceed ends
  it failed with the reason. *Test:* `fichero-server/tests/unit/api/test_interrupted_run_held_at_open_6732.py`.
- `compute.run.interrupted-on-close` — **[OK]** (#5608) a project closed while one of a recipe's step runs is in flight
  (its pages waiting for a lane, or reading) ends that run as interrupted, said with when: on the project's
  next open its record, its row and its steps' rows in Activity, and its account say "Interrupted: the
  project was closed at HH:MM, before this run finished", by the same open-time marking as
  `compute.run.interrupted-on-start`. At the close the run leaves the engine's live set (so the open does not
  take it for a run still going), is asked to stop, and its own later writes do not end it otherwise; a page
  still waiting for a lane in a closed project stops waiting at once (never waits for a lane that no longer
  looks at its project). A recipe run never waits on a dead child: its wait on a step's run returns when the
  project closed or when the run's row has ended (any end: done, failed, cancelled), and the recipe run then
  carries on with its next step or ends saying why; a recipe run in flight at the close is resumed on the next
  open ("Interrupted; carries on", `activity.durable.poison-item`) and its step reads the pages not done. Seen
  on the demo engine (2026-10-08): the pages failed "The engine closed every project", the run's record stayed
  running and the recipe run waited on it for an hour after the project was open again. A page stopped with
  its run (a Stop, or the close) while it waited counts as not done, not as a page that failed. Built:
  `run_account.closing_runs` (called as the database manager stops a library's jobs, one project or every
  one), `jobs._wait_for_lane`, `recipes/runner._until_ended`. Tests:
  `fichero-server/tests/unit/jobs/test_closed_mid_run_5608.py` (a recipe run closed mid-step carries on at the
  next open; a recipe run whose step's row ended otherwise moves on and says why). *Changed 2026-11-16 (#6596):*
  a run on its own is no longer ended interrupted by the close: it is paused (`activity.engine.close-pauses-running-work`),
  with the project closed and every project closed in
  `fichero-server/tests/unit/execution/test_close_pauses_running_work_6588.py`.
- `compute.run.retry-passing-cause-once` — **[OK]** (#5555) a page that fails for a passing cause — its model
  server still loading, starting or not ready, a memory wait that ran out, a dropped connection — is read
  once more, 10 s later, before it counts as failed (`workflows/page_retry.py`). Never for a cause another
  try cannot change (a model too big for this Mac, not installed, a refusal). A second failure is the
  page's failure, with its reason, and the page is marked "retried"; the run's account counts the pages
  read again.
- `compute.run.read-failed-again` — **[OK]** (#5555) when a run ends with pages failed (or, interrupted, with
  pages not done), its account offers "Read the 3 pages that failed" (or "Read the 4 pages not done") as one
  action: `POST /api/workflow-execution/threads/{id}/read-again` starts one new run of the same workflow,
  with the same model, over those pages only. It is in the generated MCP tools and command line, and on
  the run's row in Activity. A run still going, or one that did every page, refuses (409).

### Engines

*Deferred* (2026-10-03): vLLM, sessions and batch vision-model jobs come after the first
training path (Kraken and YOLO on Hugging Face Jobs, this Mac, then ACENET). Nothing in that path
needs them.

- `compute.engine.vllm-is-a-provider-row` — **[GAP]** (#5240) `vllm` is a provider kind, a peer of `omlx`, in the
  one provider list; it is *available* only where a CUDA GPU is. *Routed:* its row's look is
  `ai/ai-settings.md`'s. *Test:* on the Mac and the cpu image it reads unavailable with the
  reason.
- `compute.engine.batch-runs-in-process` — **[GAP]** (#5240) inside a `workflow` job, a language or vision model
  step runs through vLLM's offline mode in the job's own process: no port is opened, and the
  engine is started once for the piece, not once for a page. *Test:* the job's process list and
  sockets, read during the fixture run on a GPU machine (a named-machine test, see
  `compute.image.gpu-path-is-tested-somewhere-named`).
- `compute.engine.kraken-and-layout-in-process` — **[GAP]** (#5240) Kraken and layout models are loaded directly
  in the job's process, on the GPU when there is one. *Test:* cpu image: Kraken reads one page.
- `compute.engine.same-card-resolves-by-platform` — **[PARTIAL]** (#5240) *Built for trained vision models (#5398): a landed student's card names two builds, `mlx` (4-bit, this Mac) and `hf` (merged bf16 weights and adapter in the job's bucket, for transformers or vLLM on a Linux GPU); resolving a run to one by platform is not built.* a card names the engines that can run it;
  the same workflow resolves to MLX on the Mac and vLLM in the gpu image with no change to the
  workflow. A card no engine on the target can run refuses the job before sending.
  *Routed:* the card's fields are → #4948's. *Test:* resolution table, pure.
- `compute.engine.session-adds-and-removes-a-row` — **[GAP]** (#5240) a `session` job that reaches *ready* adds
  one provider row of kind `vllm`, named for the target and the model, addressed at the local
  end of the forward; it is removed when the session ends. It is not saved as a setting.
  *Test:* fixture with a stub OpenAI-style server in place of vLLM.
- `compute.engine.session-serves-adapters` — **[GAP]** (#5240) a session can serve its base model with any of the
  person's adapters for that base, chosen as models of that row. *Test:* named-machine.
- `compute.engine.session-passes-the-gate` — **[GAP]** (#5240) every request to a session's row passes the one
  egress gate like any model that is not on this Mac, so a project marked "may not leave"
  cannot use it. *Test:* such a project is refused with the project's rule.
- `compute.engine.no-gpu-fallback-is-named` — **[GAP]** (#5240) on a Linux machine with no GPU, language models
  run through llama.cpp and the row and every result say so; nothing silently runs on a CPU
  when a GPU was asked for. *Test:* a job asking for a GPU on the cpu image is refused.

### Fine-tuning

- `compute.tune.one-trainer-three-places` — **[PARTIAL]** (#5119, #5397) *Built: `training/one_trainer.py` `run_package` (trainer, held-out score, log, model), runnable in this process or as the image's package entry with `hf_jobs.py` `package_args`; a stub trainer gives byte-identical logs apart from timings and the same CER both ways; tested in `fichero-server/tests/unit/training/test_hf_trainer_in_the_image.py`. Not built: the Kraken trainer behind it; the run in the cpu image; any caller: the Job `training/job.py` sends still runs `hf_kraken_train.py` with `hf_jobs.py` `kraken_args`, training on this Mac runs `ketos` from `training/local.py`, and `package_args` is called only by the test.* a `train-a-model` job runs one engine
  code path wherever it runs: in the engine's process on this Mac, and in the image's "run a
  package" mode on Hugging Face Jobs or a cluster. The same training set gives a model, a log and
  a held-out score of the same form in all three. *Test:* a tiny Kraken set for two epochs on
  this Mac's CPU and in the cpu image yields loadable models and scores of the same shape.
- `compute.tune.where-cheapest-first` — **[PARTIAL]** (#5119, #4950; built: `training/tune_places.py` `choose_place` with the reason, evidence shown for a costlier place; tested in `fichero-server/tests/unit/training/test_hf_trainer_in_the_image.py`. Not built: any caller (nothing in the engine, the start sheet or a route calls `choose_place`, so no train step is placed by it); no training defaults to this Mac, so its answer is shown, never applied, `compute.tune.local-mlx-shown-never-default`) a train step runs on this Mac when its card's
  measured memory fits this Mac beside the resident embedder; otherwise on the project's bound
  `gpu-service` target, then its `cluster` target (`source.recipe.runs-on-binds-to-a-target`). A
  costlier place is chosen only when the A/B evidence on the project's pages (error rate, cost,
  speed, carbon, trainability) is shown for it. *Test:* a Kraken recipe on a 16 GB Mac resolves to
  this Mac; a 3B LoRA recipe resolves to the bound Hugging Face target, with the reason. Narrowed 2026-10-04: no training defaults to this Mac (`compute.tune.local-mlx-shown-never-default`).
- `compute.tune.start-sheet` — **[PARTIAL]** (#5440) fine-tuning and distilling start from one sheet,
  opened from the recipe or onboarding (what the person is trying to do) or from a model's node
  (`source.model.node-actions`). It shows every place the work can run (this Mac, Hugging Face,
  ACENET's cluster, a cloud service), each with its time, cost and greenhouse gas marked measured,
  estimate or unknown (`activity.run.where-and-estimate`, `activity.ghg.estimate-with-its-basis`),
  and the base the recipe picked (`source.recipe.picks-the-tuning-base`). Today the training routes
  have no caller in the app; the notebook corpus's runs are made by API and CLI. The estimate covers the whole
  archive before anything starts (`recipe.distil.whole-archive-estimate-first`). Built: `training/start_sheet.py` `build` lists this Mac, Hugging Face and the cluster with cost, time and the set's size and says, in words, why a place the app does not allow is refused; `measured_figures` gives each place the minutes and cost of the project's newest finished training job there (Hugging Face and a cluster whose id is `acenet`), null where it never trained there; tested in `fichero-server/tests/unit/training/test_training_start_sheet.py`. `GET /api/training/start-sheet` serves it as `StartSheet`; tested in `test_trained_model_cycle_section.py`. In the app, Fine-tune… on a trained model (Project › Train, the Models node's row menu, the model Inspector) opens the sheet (`TrainingStartSheet`); tested in `fichero/Tests/Unit/general/Models/TrainedModelCycleTests.swift`. Not built: the sheet opened from the recipe or onboarding; a figure for this Mac or for a place the project never trained at (an estimate); measured or estimate marks; greenhouse gas; a cloud service as a place.
- `compute.tune.local-mlx-shown-never-default` — **[GAP]** (#5440, #5240) fine-tuning a vision or
  language model with MLX on this Mac is offered with its estimated time, because it is slow, and is
  never the default route; only the person chooses it. Ruled 2026-10-04: nothing trains on this Mac by
  default, Kraken included; Kraken trains on Hugging Face or on Rorqual. This narrows
  `compute.tune.where-cheapest-first` and `compute.tune.on-this-mac`.
- `compute.tune.proven-on-huggingface-first` — **[PARTIAL]** (#5398; built: `training/tune_places.py` `record_proof` and `cluster_offer`, called only by the test; tested in `fichero-server/tests/unit/training/test_hf_trainer_in_the_image.py`. Not built: the two real Hugging Face runs that fill a recipe's record, and the cluster offer reading it) a training recipe is first run on Hugging Face
  Jobs and counts as proven when two runs reach the same held-out CER within a stated noise
  band; the proof (dates, image digest, hardware, CER) is recorded on the recipe before it is run
  on a cluster. *Test:* the recipe file carries the proof record; a cluster run of an unproven
  recipe is offered with "not yet proven on Hugging Face".
- `compute.tune.on-this-mac` — **[PARTIAL]** (#5397) *Built for Kraken recognition (2026-10-04,
  `training/local.py`, `POST /api/training/kraken/here`): `ketos train` runs inside the engine (a child of the
  sandboxed engine cannot start, `llm/kraken_runtime.py`), on the CPU (Kraken's CTC loss has no Apple GPU
  kernel: `-d mps` fails, measured), at utility QoS with `embed_threads()` threads and no worker processes,
  as one heavy model on the local-model lane. A Lightning callback at every batch holds training while the
  Mac is in use, hot or on battery, and stops it (memory let go, job back to waiting) when memory is tight,
  background work is paused, a person waits for other work, or it is cancelled; it resumes from
  `last.ckpt` without repeating a finished epoch (`fichero-server/tests/unit/jobs/test_training_on_this_mac.py`, including a run of Kraken itself).
  Segmentation and YOLO are not built.* Kraken recognition, Kraken segmentation and a YOLO detector
  train on a 16 GB Mac in the local ML lane: the trainer holds the lane as one heavy model, no
  reader runs beside it unless both fit (`activity.lane.co-run-only-if-it-fits`), it runs at
  utility QoS with bounded threads, it waits on battery, heat, memory pressure and active use
  (`activity.throttle.power-heat-memory`), and pause resumes from its last checkpoint. *Test:* a
  tiny set trains under the lane with a fake memory-pressure signal: it waits, then resumes
  without repeating an epoch. Ruled 2026-10-04: training on this Mac stays offered, with its time, and is never the default; Kraken's default is Hugging Face or Rorqual (`compute.tune.local-mlx-shown-never-default`).
- `compute.tune.measured-on-16gb` — **[PARTIAL]** (#5397) *Built for training on this Mac: the job and the
  landed card carry `measured` (peak resident memory, what training added, device, threads, batch size,
  epochs, seconds), sampled from the run (`fichero-server/tests/unit/jobs/test_training_on_this_mac.py`). The reading measurement of an adopted model is not
  built.* every training run records its peak memory and what it
  used (CPU, GPU, Neural Engine) on the job and on the resulting card, and every adopted model
  carries a measurement of reading on a 16 GB Mac (speed per page, peak memory). *Test:* the card
  of a trained model has those fields filled from the run, never typed by hand.
- `compute.tune.input-is-a-training-set` — **[PARTIAL]** (#5240) *Built for distillation (#5398): `training/kraken_set.py` writes the teacher's line passes as PAGE XML beside each photograph, held-out pages left out; the person-checked split of #4947 is not built.* a training job's only data input is a training set
  as `source.train.*` defines it, made by that spec's code; this slice adds no second way to
  cut line pictures. *Routed:* → #4947. *Test:* a training package holds exactly the training
  set's objects and its description.
- `compute.tune.kraken-schedule-is-fixed` — **[OK]** (#5448; built: `training/hf_kraken_train.py` passes `-N 50 --schedule constant`; tested in `fichero-server/tests/unit/training/test_kraken_schedule_to_spec.py`, and a local ketos 7.1.1 run from the PP-OCRv6 base got past `configure_optimizers`, where the Job had stopped) a Kraken fine-tune runs with the same
  learning-rate schedule (constant) and a ceiling on epochs (50, early stopping inside it) whatever
  schedule its base reader carries, so every base trains alike and none starts with no end. Until 2026-10-04 the
  trainer passed `-q early` with no ceiling and no schedule; the PP-OCRv6 base brings a cosine schedule,
  whose step count was then infinite, and ketos stopped at once (`OverflowError: cannot convert float
  infinity to integer`, the notebook corpus HF Job 6ac26009…, 72 s); the McCATMuS base trained.
- `compute.tune.hf-token-checked-first` — **[OK]** (#5526; built: `training/hf_jobs.py` `HfJobsTarget.check_token` (whoami; a `fineGrained` token needs `job.write` and `repo.write`, a `read` one is refused) and `rejected`, called by `training/job.py` in `start` and before preparing in `run`, and for a 401/403 at sending; tested in `fichero-server/tests/unit/training/test_hf_training_preflight_to_spec.py`; the old jobs' reasons of #5526 item 4 are not rewritten) training on Hugging Face asks the service who the
  token belongs to, and whether it may run Jobs and write to the person's repositories and buckets, BEFORE
  anything is queued and again before the training set is prepared, so a token that cannot do the work is
  refused in seconds, not after ten minutes of preparing. The refusal says which token was used (the one the
  app supplied, or the one in the Keychain) and what it lacks; a token the service refuses (while checking,
  sending or submitting) ends the job with "Hugging Face rejected the token …", never as a failed Job. When
  the app-supplied token is refused and the Keychain holds a different one that the service accepts, the
  refusal says so and names both; Fichero never quietly uses the other token instead. The notebook corpus's two runs of
  2026-10-06 prepared for ~9.6 min each and then failed at sending with "Invalid user token." from a stale
  app-supplied key while the Keychain token was valid.
- `compute.tune.kraken-batch-fits-the-gpu` — **[OK]** (#5527; built: `TrainKrakenRequest.batch_size`, `training/hf_jobs.py` `KRAKEN_BATCH_BY_FLAVOR` and `kraken_batch`, `hf_kraken_train.py --batch`, the row's and the start answer's `batch_size`; tested in `fichero-server/tests/unit/training/test_hf_training_preflight_to_spec.py`; the plan saying which GPU a base needs before it starts is not built) a Kraken training on Hugging Face takes an
  optional batch size, as training on this Mac does; without one the trainer picks it from the hardware's GPU
  memory, from a small table of measured values only (a 16 GB T4 with the PP-OCRv6 medium base ran out of
  memory at 16 lines a step, so 8 there; elsewhere ketos's 16), and the chosen batch is on the job's row. A
  Job that runs out of GPU memory ends with "Too big for this GPU (<hardware>) at batch N: try a smaller batch
  or a larger GPU", with the service's reason and the log's last lines after it; the job FAILS with the kind
  `gpu-memory`, never the pausing `memory` of this Mac (`compute/runner-reliability.md` `run.fail.kinds-table`; #8121).
- `compute.tune.set-excludes-flagged-lines` — **[PARTIAL]** (#5446) *Built (2026-10-05): `training/kraken_set.py` leaves out a line whose reading is empty or `null` and one whose standing check verdict (a person's or Fable's) rejects it, where a person's verdict outranks a model's whatever the order and otherwise the newest stands (`checking.verdicts.standing`; tested in `fichero-server/tests/unit/training/test_person_reject_outranks_model_confirm_6327.py`); the manifest and the job's `training_set` count them by flag with each line's segment, say whether the check had run (`check_ran`), and `GET /api/training/set` (`fichero_training_preview_set`) counts the same set without sending it; tested in `fichero-server/tests/unit/training/test_set_excludes_flagged_lines.py`. The teacher-line check's flags (a neighbour's reading, below the set score; `source.lines.reading-checked-against-the-page`) are its reject verdicts, so they leave the set counted under `rejected`; tested in `fichero-server/tests/unit/check/test_line_against_page.py`. Not built: the set's count split by the check's own flag.* a training set leaves out every line the
  reading check flagged (`source.lines.reading-checked-against-the-page`: a reading that belongs to a
  neighbour, a null or empty reading, one below the set score) and every line a person rejected, and
  records on the set and on the job's card how many it left out and why, by flag. A set built before
  the check ran says so. The notebook-corpus teacher set of 2026-10-04 (55 photos, 4,793 lines) had no such
  check and carried shifted lines; both trainings on it were cancelled to retrain on a checked set. **Preview and start agree (#5699):** the set finds a page's photograph where every step does
  (`resolve_source`: a copy-imported page's stored path is inside the package), never the stored path as it
  stands; the checks, the reasons and text extraction likewise. A start whose set would be empty (on this Mac,
  on Hugging Face, or the vision card) is refused up front (422) with the preview's own whys counted ("nothing
  to train on: none of the 86 pages in scope can teach: 86 pages: no pass read by …"), and nothing is queued;
  the job's refusal says the same. The whys come first (#5710: an opening that named the pass made two pages
  whose photographs were not found look like a scope that missed subfolders). A folder in scope reaches the
  pages in its subfolders. *Built note (#8310):* the start's empty-set check stops at the first page that can teach and skips photograph hashing (`kraken_set.build_training_set(first_page_only=True)`); the full build is unchanged.
  *Test:* `fichero-server/tests/unit/training/test_copied_pages_train_5699.py`,
  `fichero-server/tests/unit/training/test_training_scope_5710.py`.
  *Built note (#9372):* `GET /api/training/set` builds the set in a worker thread, so a large preview never blocks the event loop or `/api/health`; tested in `fichero-server/tests/unit/training/test_set_excludes_flagged_lines.py`.
- `compute.tune.kraken-recognition` — **[PARTIAL]** (#4621, #5240) *Built on Hugging Face Jobs (#5398): `training/hf_kraken_train.py` (`ketos train -f page`, `-N 50 --schedule constant`, `compute.tune.kraken-schedule-is-fixed`) from a base reader card, best model returned; built on this Mac (`training/local.py`, `POST /api/training/kraken/here`, `compute.tune.on-this-mac`; tested in `fichero-server/tests/unit/jobs/test_training_on_this_mac.py`). Not built: the run in the cpu image, and character and word error rates on the held-out part returned with the model.* a `train-kraken-recognition` job runs `ketos train` on the
  training set, from a base model card or from nothing, and returns the best model, its log,
  and character and word error rates on the held-out part. *Data:* the training set's split
  (`source.train.split-by-manuscript`). *Test:* a tiny set in the cpu image for two epochs
  yields a loadable `.mlmodel`.
- `compute.tune.kraken-segmentation` — **[GAP]** (#5240) the same with `ketos segtrain`, and Kraken's line finder
  on the Mac can then be told to use that model rather than its built-in one. *Existing data:*
  pages segmented before are untouched; the trained model makes new passes. *Test:* as above,
  plus one page segmented on the Mac with the returned model.
- `compute.tune.yolo-layout` — **[PARTIAL]** (#5240, #5397, #5525) *Built for regions on this Mac
  (`prep.yolo.fine-tune-from-corrected-regions` in `source/image-preparation.md` owns that path: `training/yolo_set.py`,
  `training/yolo_local.py`, `POST /api/training/regions/here`,
  `fichero-server/tests/unit/training/test_yolo_regions_training.py`). Not built: the page detector and lines, training
  on Hugging Face Jobs or a cluster, and the held-out gate.* a `train-layout` job trains a YOLO-family detector
  for the page (`prep.yolo-detectors-run-and-train`), regions (by kind) or lines from a training
  set of the project's checked boxes or outlines (exported as YOLO, which Fichero already writes,
  `source.format.yolo-out`), on this Mac where it fits (offered, never the default:
  `compute.tune.local-mlx-shown-never-default`), on Hugging Face Jobs, or on a cluster; the trained detector comes back
  as a model card and passes the one gate on held-out pages (`distill.gate.one-rule`, `training.eval.layout-overlap`)
  before a recipe may use it. *Existing data:* earlier passes are untouched; the detector makes new passes. *Test:* a
  tiny set trains, returns, and finds boxes on one held-out page.
- `compute.tune.lora` — **[PARTIAL]** (#5240) *Built for a vision model on Hugging Face Jobs (#5398): `hf_vision_lora_train.py` (transformers + peft, bf16, loss on the answer alone) on line pairs cut by the line reader's own crop with its own instruction; a recipe file (`training/lora_recipe.py`: rank, learning rate, epochs, prompt form) drives the Job's arguments through the request's `recipe_file` (tested in `fichero-server/tests/unit/training/test_hf_jobs_target.py`). Not built: QLoRA, and the CPU tiny-model test.* a `train-lora` job fine-tunes a base model named by card with LoRA
  (QLoRA when the card and the target's memory call for it), from a recipe file that names
  rank, learning rate, epochs and the prompt form, and returns the adapter, its log and scores.
  A recipe is a shareable file in the sense of `source.recipe.is-a-file` (→ #4950). *Test:* a
  tiny model and a tiny set, in automation on CPU for a few steps, yields an adapter that
  loads; the full path is a named-machine test. The base is the recipe's pick from the catalogue (`source.recipe.picks-the-tuning-base`, about 3B, #5442); today the request defaults to `Qwen/Qwen3-VL-8B-Instruct`. An adapter is the default for a vision or language model; training every weight instead is `distill.train.lora-or-full` (`compute/distillation.md`). Built note (#8314): a send puts the page images in one shared bucket prefix that later jobs skip, tested in `fichero-server/tests/unit/training/test_hf_jobs_target.py`.
- `compute.tune.survives-the-time-limit` — **[PARTIAL]** (#5240; the wrapper and sbatch are `training/resumable.py`, tested with a stub trainer that checkpoints on SIGUSR1 in `fichero-server/tests/unit/training/test_resumable_training.py`: two parts, steps 1..12 once each, `scontrol requeue` once; the LoRA trainer now checkpoints on SIGUSR1 (`last.ckpt`) and `--resume` skips the steps done, tested in the same file; not yet wired to a real `ketos train` run or a cluster, and `resumable.note_part` puts "running (part 2)" on a row but nothing calls it from a cluster's restart count yet) a training job longer than its time limit saves a
  checkpoint on the scheduler's warning signal, is re-queued under the same job id, and resumes
  from the checkpoint; the job's row reads "running (part 2)". *Test:* fixture with a
  two-minute limit and a trainer stub: the run completes across two parts with no repeated
  steps. Whether `ketos train` resumes by itself was UNVERIFIED (S18); checked 2026-10-04 on Kraken 7.1.1:
  `ketos train --resume <checkpoint>` restores the run and trains the next epoch only (`fichero-server/tests/unit/jobs/test_training_on_this_mac.py`).
- `compute.tune.model-comes-back-as-a-card` — **[PARTIAL]** (#5240) *Built for Kraken and for a vision model (#5398): `training/landing.py` lands `kraken-trained-<job>`, `training/mlx_landing.py` lands `fichero-trained/<name>`, each with a card (base, teacher, set, held-out pages, job, target, release) listed in its catalogue; scores on landing are not built.* a returned model lands as a model file and a card
  in the one catalogue, naming its base, its training set, the job, the target, the recipe and
  its scores (`source.train.model-lineage`). It is a row under its provider like any downloaded
  model (`source.find.download-is-a-provider-row`). *Test:* after landing, the catalogue lists
  it with those fields.
- `compute.tune.scored-against-your-own-pages` — **[PARTIAL]** (#5240, #4947) on landing, the model is scored
  against the project's held-out ground truth beside its base model, and the card shows both. A
  reader's score is the one CER (`workflows/transcription_accuracy.py`, through
  `POST /api/documents/{id}/readings/compare`), named *CER* only where a person checked the
  reference and *agreement* otherwise; no second scorer is written. A detector's score is
  precision and recall per region kind, and the CER of reading the pages it prepared. A model
  that is worse is shown as worse. *Routed:* the scoring is `source.train.measured`. *Test:* a
  deliberately bad model lands with a worse score displayed; a reference that no person checked
  is labelled agreement. Built: `training/cycle.py` `score_landed` writes the error per step with its range beside the base's on the card; tested in `fichero-server/tests/unit/training/test_trained_model_cycle.py`. Not built: calling it when a model lands, and the detector's score. In the app the score with its range is the Model Cycle section's Error per Step line (`ModelCycleFacts`).
- `compute.tune.not-default-until-chosen` — **[OK]** (#5240) a returned model is never made a project's
  default by landing; the person chooses it (`source.find.try-before-default`). *Test:* defaults
  unchanged after landing. Built: landing writes no recipe or default; tested in `fichero-server/tests/unit/training/test_trained_model_cycle.py`.
- `compute.tune.adopted-by-the-recipe` — **[PARTIAL]** (#5337, #4950) a trained model that beats the current step
  on the project's held-out checked pages enters the recipe as a **new card for that step**, in
  the project's next recipe version, offered to the person with the A/B table (error rate, cost,
  speed, carbon, trainability); a model that does not beat it is kept as a card and not offered.
  Training and adoption run by themselves only if the person chose automatic training in setup
  (`source.recipe.train-never-automatic`). *Test:* a better tiny model yields a proposed recipe
  version pinning its card; a worse one yields none. Built: the evaluation's one rule (`training/evaluation.py` `adopt_trained`) writes the offer with the A/B table (`training/cycle.py` `write_offer`) when a trained reader beats, past the noise band, the reader the person chose; `take_offer` sets it on the step and bumps the recipe version only when the person takes it. Both save through `cycle.set_trained_on_step`, which writes the step and the project override saying who set it. An offer is open while its step does not read with the offered model, so a recipe put back as it was before the take (what Undo of the save does) has the offer open again; tested in `fichero-server/tests/unit/training/test_trained_model_cycle.py` and `test_adopt_past_the_noise_band_5700.py`. Not built: the table has no cost, speed or carbon; a trained vision model is not offered (Kraken readers only).
- `compute.tune.loop-is-one-visible-cycle` — **[PARTIAL]** (#5941; owner vision 2026-10-20; after `compute.tune.adopted-by-the-recipe`, the `distill.licence.*` gates and `ai.where.one-egress-gate` #5368, since training sends pages out) the fine-tuning loop is one visible cycle in the recipe: a step shows, in one section, its teacher (local, cloud or batch), the training set made from its reads (lines, checked trust level), where it trains (Hugging Face first, ACENet later), the card that came back with its scores on landing, and whether the recipe adopted it. It runs both ways: a model trained locally can go up to Hugging Face (published or served there) and a model trained there comes back to run here. Test (to write): a recipe step with a fake teacher, set, training job and landed card reads back one cycle section with each stage's state, in order.
  Built: `training/cycle.py` `cycle_facts` answers the six facts from one node and `GET /api/training/cycle` serves them with the waiting offer, `POST /api/training/offers/take` takes it with the caller's own context; tested in `fichero-server/tests/unit/training/test_trained_model_cycle.py` and `test_trained_model_cycle_section.py`. The screen is ui/training-window.md's Model cycle section (`training-window.stage.model-cycle-section`); its first home in the app is the trained model's Inspector (`ModelCycleSection`), tested in `fichero/Tests/Unit/general/Models/TrainedModelCycleTests.swift`. Not built: the round trip (a local model going up to Hugging Face, a model trained there coming back to run here); the section on the Training window's stage pane, which is not built.
- `compute.tune.training-runs-in-activity-with-perf` — **[GAP]** (#5941, #7329; owner, 2026-12-08) a training or distillation run is an Activity run
  like any other and writes the perf record (`recipes-run.speed.perf-record`: seconds, CPU and GPU, memory, device and batch with the
  reason, cost), so the logs show whether the Mac Ultra trains flat out. *Test (to write):* test_training_run_writes_perf_record_5941.py.
- `compute.tune.adapter-always-returns` — **[OK]** (#5240; built: the trainer always writes the adapter and the merged model only with `--merged`, `lora_recipe.result_package` lists both choices; tested in `fichero-server/tests/unit/training/test_hf_jobs_target.py`. The vision card asks for the merged model because the MLX conversion needs it. Not built: needs a decision — landing an adapter-only vision model with no MLX conversion) a `train-lora` job always returns the adapter. A
  merged model is returned only when asked for, because it is as large as the base. *Test:*
  result package contents for both choices.
- `compute.tune.convert-for-mlx` — **[PARTIAL]** (#5240) *Built, not yet run on a real model (#5398): `training/mlx_landing.py` runs `mlx_vlm.convert -q --q-bits 4` in the MLX runtime's Python on this Mac, on the local ML lane, and lands `fichero-trained/<name>` in the MLX store; the named-machine test (a merged model converts, loads and answers) is the maintainer's run.* a merged model fetched to the Mac can be converted and
  quantised for MLX, and then appears as a model of the MLX row. The convert step runs on the
  Mac only. **Its own slice; not promised until its test is green.** *Test:* a tiny merged
  model converts, loads in the MLX runtime, and answers one prompt.
- `compute.tune.licence-carries` — **[PARTIAL]** (#5240) *Built in part (#5398): the vision student's card carries its base's licence (`base_licence`, Apache-2.0 for Qwen2.5-VL 7B); the training set's licence and licence classes are not.* a fine-tuned model's card carries its base model's licence
  and licence class, and the training set's; publishing reads them. *Routed:*
  `source.model.licence-class`. *Test:* an adapter on a base with a bespoke licence is marked
  so.
- `compute.tune.bootstrapped-data-is-marked` — **[PARTIAL]** (#5240) *Built (#5398): `training/kraken_set.py` writes `lines_read_by_a_model` and `lines_checked_by_a_person` on the set's manifest, carried on the job's `training_set` and the landed card (`training/landing.py`); tested in `fichero-server/tests/unit/training/test_kraken_training_set.py` and `fichero-server/tests/unit/training/test_trained_reader_lands.py`. No app view shows it yet.* if a training set includes readings made by a
  model rather than checked by a person, which `source.train.human-checked-by-default`
  allows only by a deliberate choice, the job's record and the card say how many, so a model
  taught by another model is never mistaken for one taught by a person. *Test:* counts on the
  card.

### Publishing (offered to the exporter and model-card specs)

- `compute.tune.bakeoff-reads-become-training-lines` — **[PARTIAL]** (#5894; the training step of the bake-off, `source.recipe.reader-variants-measured`) the bake-off harness (`fichero-server/scripts/ab_kraken_cloud.py`) leaves `lines.json`, which names its `arms` and holds, for every line of Kraken's, each arm's reading and, with three or more readers, whether they agree. A **winner** (the arm the bake-off crowned, named by the person; never chosen silently) turns those lines into training pairs (`training/bakeoff_lines.py` `winning_lines`): the winner's text for each line where every reader that answered agrees (`agreement == "agree"`) and the text is not empty; a line where the readers split, or that fewer than two read, is left out and counted (the split lines are the owner's spot-check sheet, not training data). A pair is marked as a model's reading, never a person's check (`compute.tune.bootstrapped-data-is-marked`: `read_by` is the winner's arm name, `checked_by_person` false). A winner that is not a column of the file is refused in words. The picture of a pair is the line cut by `llm/line_cut.py` `crop_line` (re-exported by `llm/line_reader.py`), the very cut the teacher read (`compute.tune.input-is-a-training-set`); `training/bakeoff_lines.py` `stage_dataset` writes the crops and `pairs.jsonl` (picture, text, read_by, agreed_by) into a folder the caller names, and a dataset card (`README.md`: a model's readings, not checked by a person, not ground truth, private, for training only); it REFUSES a folder that already holds anything (so only what was staged can be sent) and a folder inside ANY git work tree, this checkout or another: material from the owner's test pages is never written where `git add` could take it. *Tests (red first, no network, no model, tiny drawn pages):* `fichero-server/tests/unit/training/test_bakeoff_dataset_5894.py`. Built: each staged line carries its check level and `bakeoff_lines.as_trainer_set` writes a set the vision trainer reads; tested in `fichero-server/tests/unit/training/test_training_start_sheet.py`. Not built: the harness calling it.
- `compute.tune.training-data-goes-only-to-a-private-dataset` — **[PARTIAL]** (#5894, owner 2026-10-20: train yes, release no; Hugging Face, not the Macs; built: `training/bakeoff_lines.py` `push_private_dataset` with every refusal below, tested in `fichero-server/tests/unit/training/test_bakeoff_dataset_5894.py`; not built: any caller (no route, CLI or script sends a staged folder), and the training Job reading the dataset as a volume) the staged lines go up only to a **private Hugging Face dataset** of the person's own account (`training/bakeoff_lines.py` `push_private_dataset`; the repository is public, so nothing of the test pages is committed). It is refused, before any byte leaves, when: local-only mode is on, or the app's places do not include `huggingface` (`core/egress.check_egress`, the first refusal, `source.egress.every-call-site`, ## 985; `fichero-server/tests/unit/training/test_bakeoff_dataset_5894.py::test_a_push_meets_the_egress_gate_before_any_hub_call`); there is no Hugging Face token (`NoHuggingFaceToken`, in words); the token may not write repositories (`HfJobsTarget`'s own check, `_lacks`: a read token or a fine-grained one without `repo.write`); the dataset is not under the token's own account (`NotYourNamespace`); the named dataset already exists and is **public** (`dataset_info(...).private` is not true); the repository comes back from creation not private; or the person's yes does not name the number of lines about to go (an outward-facing step is confirmed with its count). The dataset is created with `private=True` and there is no argument that makes it public. No token, or no confirmation, and the Hub is not called at all; a token that may not write, or a public dataset, and nothing is created. The upload is its own step after those checks, never chained to them; it sends only the files `stage_dataset` listed (`allow_patterns` by name: the crops, `pairs.jsonl`, `README.md`), so a stray file in the folder does not leave and the number the yes named is the number that goes; a test never uploads (`HfApi` is replaced at the boundary). GPU time on Hugging Face and the bulk cloud reads that make more lines are separate spends and each needs the owner's own cap: nothing in this entry starts a Job or a paid read. The training Job reads the dataset as a Jobs volume of type `dataset`; that wiring, and the first run, are the owner's go. *Tests:* `fichero-server/tests/unit/training/test_bakeoff_dataset_5894.py`.
- `compute.publish.good-models-released-by-fichero` — **[GAP]** (#5240) a model that cleared its project's bar,
  whose training data's rights and whose base model's licence allow it, can be released on
  Hugging Face as part of Fichero, with its card stating its data, hand, period, held-out CER and
  licence. Release is a person's act and is asked on its own (`compute.publish.is-separate-and-asked-again`).
  *Test:* a model whose project has no rights answer is refused release with that reason.

- `compute.publish.is-separate-and-asked-again` — **[GAP]** (#5240) publishing a dataset, adapter, model or card
  is always its own act with its own sheet (the four things above); a yes to *sending* never
  covers it. *Test:* a project with a recorded send yes still gets the publish sheet.
- `compute.publish.private-by-default` — **[GAP]** (#5240) a new repository is private unless the person chooses
  gated or public. *Test:* the create call's visibility.
- `compute.publish.gated-is-offered` — **[GAP]** (#5240) "people I approve" makes a gated repository with manual
  approval, and requests can be seen and answered from Fichero. *Test:* recorded API.
- `compute.publish.builds-on-the-exporter` — **[GAP]** (#5240) a dataset is published by uploading the exporter's
  Hugging Face bundle (`export.huggingface-dataset-ready-bundle`); no second emitter exists.
  *Test:* a guardrail: nothing under `compute/` writes Parquet.
- `compute.publish.card-is-the-card` — **[GAP]** (#5240) the model card published is the catalogue's card
  rendered in the Hub's form, with base model, training set, licence and the adapter library
  named as the Hub expects (CITED, S14); no second card is written by hand. *Test:* round trip
  of the rendered fields. For a model trained in Fichero the card states: the base model and its licence; the training data (kind, number of lines, its rights answer, never the text); the script and language; the period and hand where the project knows them; the held-out CER and WER with the project's noise band; the model's licence; and that it was made in Fichero (version, recipe step). A figure with no held-out measurement says "not measured" (#5971). *Test (to write):* a rendered card for a trained Kraken model carries every one of these, and a model with no held-out result says "not measured".
- `compute.publish.card-says-what-it-beat` — **[GAP]** (#5971) the published card of a model trained for a recipe step
  states, beside the fields of `compute.publish.card-is-the-card`: the step it was made for; how it was trained (whole,
  adapter or full fine-tune, `distill.train.lora-or-full`); its teacher, if any; where its training data came from as
  counts by trust level (a person's corrections, a model checker's, unchecked teacher output), never the pages or the
  text; and the gate's verdict: its score and the score of the step's previous model on the same held-out pages, the
  number of pages, the noise band, and the date. A model published without a verdict says "not measured against the
  model it replaced". *Test (to write):* test_published_card_says_what_it_beat.py in
  fichero-server/tests/unit/training/ (a rendered card for a reader that beat its base carries both figures and the
  counts; nothing on it is a line of text).
- `compute.publish.found-on-another-mac` — **[GAP]** (#5971, #5539) a published model reaches the person's other Macs
  and other people's Fichero by its repository id: the model finder (`models.search.is-the-finder`) finds it, a private
  or gated one with a token that may read it; it lands as a card pinned to the published revision, with the published
  scores shown as "measured elsewhere" until it is scored on that project's own held-out pages, and it passes the one
  gate there before it replaces a step's model. *Test (to write):* test_published_model_found_elsewhere.py in
  fichero-server/tests/unit/training/ (a recorded Hub: the card lands pinned, its scores labelled, and it is not a
  step's model until chosen).
- `compute.publish.dry-run-first` — **[GAP]** (#5971; owner 2026-10-20) a publish can be rehearsed: the dry run builds
  the repository's files (the model, its card) in a scratch folder and shows what would be sent and to which repository
  and visibility, with nothing sent and no token read. A real publish is a second, separate step built by the SAME builder as the dry run (one code path), and it requires a matching dry run: one made for the same files, repository and visibility, still current; without it nothing is sent. *Test (to write):* a publish with no matching dry run is refused in words. *Built:* nothing:
  there is no publish code; the Hub is reached only for jobs (`training/hf_jobs.py`) and nothing uploads a model.
  *Test (to write):* a dry run makes no network call (recorded) and leaves the card on disk.
- `compute.publish.public-needs-the-owners-yes-each-time` — **[GAP]** (#5971; owner 2026-10-20) a repository is PRIVATE
  unless the person chooses otherwise (`compute.publish.private-by-default`), and making anything public needs the
  owner's yes for that publish, asked each time and never remembered, never inferred from an earlier yes to send or
  to publish privately. Until the yes, a private repository is the only thing that can be created. *Test (to write):*
  a publish asking for public visibility without a fresh yes is refused in words and creates nothing.
- `compute.publish.zenodo-for-kraken` — **[GAP]** (#5240) a Kraken model or a ground-truth set can instead be
  deposited on Zenodo, with the metadata Kraken's own repository expects, and gets a DOI that
  the card then carries. *Test:* against Zenodo's sandbox.
- `compute.publish.is-audited-and-says-what-cannot-be-undone` — **[GAP]** (#5240) a publish is an audited action
  recording what, where, visibility and the answers given; "unpublish" is offered and described
  honestly as slow and possibly incomplete. *Test:* the audit record; the wording is present.
- `compute.publish.token-is-narrow` — **[GAP]** (#5240) the Hugging Face token Fichero asks for is fine-grained,
  limited to the person's own repositories, and lives in the one key store. *Test:* a broad
  token is accepted with a warning naming what is wider than needed.

- `jobs.place.per-project-setting` — **[GAP]** (#9353) where a project's material may go (cloud, Hugging Face Jobs, ACENET)
  is a setting of that project, taken from the existing places and cloud permissions; no global setting decides it.
  *Tests (to write):* test_job_place_per_project.py.
- `jobs.stage.private-package-behind-egress-gate` — **[GAP]** (#9353) a remote training run stages a private package of
  its lines and configuration behind the existing egress gate (`source.egress.one-gate`), and nothing leaves the project
  before the gate passes it. *Tests (to write):* test_job_stage_behind_egress.py.
- `jobs.train.confirmed-lines-are-ours` — **[GAP]** (#9353) a line the owner has confirmed is training data whatever model
  drafted it; the training set records the confirmation and not the drafter. *Tests (to write):*
  test_job_confirmed_lines_train.py.

## Accessibility identifiers

- `compute.run.where` — **[GAP]** (#5240) the target chooser where a workflow is run; `compute.run.where.<id>`
- `compute.jobs.list` — **[GAP]** (#5240) `compute.job.row.<id>`, `compute.job.<id>.state`
- `compute.job.<id>.cancel`, `.resend-failed`, `.show-output`, `.undo`
- `compute.tune.start` — **[OK]** (#5240) `compute.tune.recipe`, `compute.tune.base-model` Built: `start_sheet.start` takes the recipe, base model and place; tested in `fichero-server/tests/unit/training/test_training_start_sheet.py`. Built: on the dev tier the Fine-tune… sheet's Start button posts the engine's training action (`training.start`, `training.start_here`, `training.start_vision_lora`) with the model card's taught and held-out pages; Activity shows the job, Stop cancels it, and the Held-Out Score is read from the new model's card; tested by `fichero/Tests/Unit/general/Models/TrainingRunFromTheSheetTests.swift` and `fichero-server/tests/unit/training/test_teach_from_the_start_sheet.py` (#5941).
- `compute.publish.start` — **[GAP]** (#5240) `compute.publish.visibility.<private|gated|public>`

## Build order (written 2026-11-07 for milestone 5, HF: the fine-tune half; Jobs, Engines and Publishing are placed in later stages when their milestone is cut)

### Stage 1 — fine-tune on Hugging Face Jobs: one trainer, Kraken and YOLO on edited images, the model back as a card the recipe adopts

#### Step 1.1 — one trainer in three places, proven on Hugging Face first, the token checked first (#5119, #5397, #5398)
- Behaviours: `compute.tune.one-trainer-three-places`, `compute.tune.proven-on-huggingface-first`, `compute.tune.where-cheapest-first`
- Tests: fichero-server/tests/unit/training/test_hf_jobs_target.py, fichero-server/tests/unit/training/test_hf_training_preflight_to_spec.py, test_hf_trainer_in_the_image.py
- Size: M

Built: Hugging Face Jobs as a place to train (`training/hf_jobs.py`: a private bucket of the person's account, the Job runs `hf_kraken_train.py` from the mounted bucket, the token passed to the client and nowhere else, an explicit time limit and the hardware price read first; `compute.tune.hf-token-checked-first` OK); Kraken training on this Mac (`training/local.py`, `POST /api/training/kraken/here`). Left: the `train-a-model` job as ONE code path wherever it runs (the engine's process here; the image's "run a package" mode on Hugging Face or a cluster) giving the same model, log and scores from the same set; the proof record on the recipe after two Hugging Face runs land within the noise band of each other; the place chosen cheapest-first (this Mac when the card's measured memory fits beside the resident embedder, else Hugging Face, else the cluster). Acceptance: the same training set run here (stub trainer) and through the fake Job gives byte-identical logs apart from timings and the same held-out CER; a recipe with two Hugging Face runs within the band carries the proof record (dates, image digest, hardware, CER) and one without is offered to a cluster as "not yet proven on Hugging Face"; a card whose memory fits this Mac trains here and one that does not goes to Hugging Face, each saying why.

- test (to write): `test_hf_trainer_in_the_image.py` in fichero-server/tests/unit/training/ (one path two places; the proof record; cheapest first with reasons)

#### Step 1.2 — Kraken recognition with held-out scores, Kraken segmentation, YOLO on EDITED images (#4621, #5240, #5397, #6296)
- Behaviours: `compute.tune.kraken-recognition`, `compute.tune.kraken-segmentation`, `compute.tune.yolo-layout`, `compute.tune.set-excludes-flagged-lines`
- Tests: fichero-server/tests/unit/training/test_kraken_training_set.py, fichero-server/tests/unit/training/test_set_excludes_flagged_lines.py, fichero-server/tests/unit/training/test_yolo_regions_training.py, test_yolo_trains_on_edited_images.py (not yet written)
- Depends on: 1.1
- Size: M

Built: `ketos train -f page -q early` from a base reader card on Hugging Face Jobs, best model returned (`compute.tune.kraken-recognition` PARTIAL); the YOLO regions fine-tune on this Mac from corrected regions (`training/yolo_set.py`, `training/yolo_local.py`, `prep.yolo.fine-tune-from-corrected-regions`); flagged lines left out of a set. Left: held-out character and word error rates returned with the Kraken model, here and in the image; `ketos segtrain` as `train-kraken-segmentation`, and the line finder told to use the trained model; the YOLO `train-layout` job for the page, regions and lines from the project's checked boxes, trained on the EDITED image of each page (the rendition the readers use since #6296, `image.enhance.rendition-records-its-steps`, never the raw file), on this Mac or Hugging Face through the one trainer. Acceptance: a tiny Kraken set run two epochs in the cpu image yields a loadable model with CER and WER on its held-out part; a segmentation set yields a segmenter the line finder loads by card; a YOLO set built from a project whose pages carry edited renditions reads the edited image for every page (a counting seam on the raw path sees 0 reads) and trains on this Mac and through the fake Job to the same label set.

- test (to write): `test_yolo_trains_on_edited_images.py` in fichero-server/tests/unit/training/ (edited rendition read, raw never; the same set both places; the held-out scores on the Kraken model)

#### Step 1.3 — a LoRA that survives the time limit and always returns its adapter (#5240)
- Behaviours: `compute.tune.lora`, `compute.tune.survives-the-time-limit`, `compute.tune.adapter-always-returns`, `compute.tune.convert-for-mlx`
- Tests: fichero-server/tests/unit/training/test_resumable_training.py, fichero-server/tests/unit/training/test_hf_jobs_target.py
- Depends on: 1.1
- Size: M

Built: a vision LoRA on Hugging Face Jobs (`hf_vision_lora_train.py`, rank and epochs on the request), the adapter always returned beside the MLX model, the resumable wrapper with a stub trainer (`training/resumable.py`). Left: the recipe file naming rank, learning rate, epochs and the prompt form (QLoRA when the card and memory call for it); the wrapper wired to the real `ketos` and LoRA trainers so a Job near its limit checkpoints, re-queues under the same id and resumes ("running (part 2)"); the merged model only when asked. Acceptance: a LoRA recipe file drives the fake Job's arguments; a stub trainer killed at the limit resumes from its checkpoint with steps 1..12 run once each and the row reading part 2; the adapter returns with no merged model unless asked.

#### Step 1.4 — the model comes back as a card, scored on the project's own pages, never the default until chosen, adopted by the recipe as one visible cycle (#5240, #4947, #5337, #5941)
- Behaviours: `compute.tune.model-comes-back-as-a-card`, `compute.tune.scored-against-your-own-pages`, `compute.tune.not-default-until-chosen`, `compute.tune.adopted-by-the-recipe`, `compute.tune.loop-is-one-visible-cycle`
- Tests: fichero-server/tests/unit/training/test_models_live_in_the_project.py, fichero-server/tests/unit/training/test_evaluation_job.py, fichero-server/tests/unit/training/test_adopt_past_the_noise_band_5700.py, test_trained_model_cycle.py, test_trained_model_cycle_section.py, fichero/Tests/Unit/general/Models/TrainedModelCycleTests.swift
- Depends on: 1.2
- Size: M

Built: landing as a card in the project (`training/landing.py`, `training/mlx_landing.py`, `compute.model.lives-in-project`), the evaluation job and the noise band. Left: the score against the project's held-out ground truth beside the base on landing, both on the card; defaults unchanged by landing; the trained model that beats the step's current card past the band entering the recipe as a new card for that step in the next recipe version, offered with the A/B table; the loop as one visible section on the stage page (teacher, set, place, cost, score, the switch; `ui/training-window.md`'s `training-window.stage.model-cycle-section` is its screen). Acceptance: a landed model's card carries its score and its base's; the project's defaults are unchanged; a model past the band appears as a new card on the step with the table and the recipe version bumps only when the person takes it; the stage page shows the cycle's six facts from one answer.

- test: `test_trained_model_cycle.py` in fichero-server/tests/unit/training/ (the card's two scores; defaults untouched; the offer past the band; the version bump on taking)

**What the person sees (Step 1.4).** The cycle's screen is ui/training-window.md's Model cycle section (`training-window.stage.model-cycle-section`, its Step 2.3). This step builds it in the one place a trained model already has a pane, the model's Inspector; the Training window's stage pane takes the same section when that window is built.

- **Where it opens.** Select a trained model in a project's Models node (the sidebar): the Inspector shows it, and Model Cycle is its third section.
- **What it shows.** Six lines from one answer (`GET /api/training/cycle`): Teacher, Training Set, Trained On, Cost, Error per Step (the error with its range, then the base's), Switch. When a model is offered: the offer's words, the two-row table (the step's current reader, the trained one) and Take It. Then Fine-tune….
- **Controls.** Take It (`training-window.cycle.take`; help: "Use this model for the step; the recipe's version goes up by one, and you can undo it") sends `POST /api/training/offers/take` and reads the cycle again. Fine-tune… opens the start sheet (Step 1.5).
- **Empty.** A fact the card does not hold reads "Not recorded"; a model never scored reads "Not evaluated yet"; with no offer, Switch reads "Not offered" and no table or Take It is drawn. A project with no trained model has no Models node, so no section: the Training window's "No trained model yet" is that window's.
- **Loading.** A spinner in the section until the one answer arrives; Take It is disabled while a take is under way.
- **Error.** The engine's words (or the HTTP status) under the section, beside the last answer and the time it was read; the last answer is kept.
- **Tested by.** `TrainedModelCycleTests.swift`: `theModelCycleSectionShowsTheSixFactsAndTakingBumpsTheVersion` (the six lines, the offer, the take, the empty offer after it), `aFailedReadKeepsTheLastAnswer` (error); the loading state has no test (the spinner is one branch of the section, drawn by the Inspector's previews).
- **Acceptance.** In a project with a trained reader that beat the person's chosen reader past the noise band, selecting the model shows the six lines and the offer with its table; Take It makes it the step's reader, the recipe's version is one higher, the section then reads Not offered, and Undo brings the offer back.

#### Step 1.5 — the start sheet, the private dataset, the bake-off's reads as training lines (#5440, #5894)
- Behaviours: `compute.tune.start-sheet`, `compute.tune.training-data-goes-only-to-a-private-dataset`, `compute.tune.bakeoff-reads-become-training-lines`, `compute.tune.start`
- Tests: fichero-server/tests/unit/training/test_bakeoff_dataset_5894.py, fichero-server/tests/unit/training/test_line_pairs.py, test_training_start_sheet.py, fichero/Tests/Unit/general/Models/TrainedModelCycleTests.swift
- Depends on: 1.4
- Size: M

Built: `training/bakeoff_lines.py` `push_private_dataset` (the staged lines to a private dataset of the person's account; the owner's rule: train yes, release no). Left: one start sheet from the recipe, onboarding or a model's node showing every place with its cost and time and the set's size; the bake-off's `lines.json` (every arm's reading per line) becoming the training lines with each line's check level; `compute.tune.start`'s two parameters (recipe, base model). Acceptance: the sheet lists this Mac, Hugging Face and the cluster with figures and refuses a place the app does not allow; the dataset pushed is private and holds the lines with their check levels; a bake-off's lines land as a set the trainer reads.

- test: `test_training_start_sheet.py` in fichero-server/tests/unit/training/ (the places with figures; the refusal; the private push; the bake-off lines as a set)

**What the person sees (Step 1.5).** The start sheet, opened from a model's node (`compute.tune.start-sheet`); the Training window's Fine-tune… (`training-window.actions.distil-fine-tune-evaluate`) is the same item when that window is built.

- **Where it opens.** Fine-tune… (`training-window.action.fine-tune`; help: "Train this stage's model on your corrections") in Project › Train for the model selected in the Models node, in a model row's context menu, and in the model Inspector's Model Cycle section. It opens a sheet over the project's window.
- **What it shows.** Recipe, Base Model and Training Set (pages and lines) from the model's node, then Where It Can Train: this Mac, Hugging Face and the cluster, each with Time and Cost from one answer (`GET /api/training/start-sheet`), and, for a place the app's places do not allow, a lock and the engine's reason.
- **Controls.** Done closes it. On the dev tier each allowed place that has an engine action (this Mac and Hugging Face for a Kraken reader, Hugging Face for a vision model) has a Start button: it posts that action with the pages the model's card names as taught and as kept back, its teacher and its base; Hugging Face asks "Send these pages to Hugging Face?" first. A Training section then shows the engine's words for the run (the same job is in Activity), a Stop button while it goes, and, once it is done, the Held-Out Score read from the new model's card ("Not measured yet" until the engine's evaluation lands). Tested by `TrainingRunFromTheSheetTests.swift` and, for the engine's side, `test_teach_from_the_start_sheet.py`.
- **Empty.** A place the project never trained at reads "Not measured yet" for Time and Cost, never a figure. Fine-tune… is disabled, with the reason under it in the menu, when no model is selected or the model's card names no base.
- **Loading.** A spinner until the one answer arrives.
- **Error.** The engine's words (or the HTTP status) at the top of the sheet, over the last answer when there is one.
- **Tested by.** `TrainedModelCycleTests.swift`: `fineTuneOpensTheStartSheet` (the opener, the query, the places, the empty figures, the refusal), `fineTuneReasons` (disabled reasons, a model with no base asks the engine nothing). The loading and error states of the sheet have no test.
- **Acceptance.** With a trained reader selected, Project › Train › Fine-tune… opens a sheet naming its base and set and listing this Mac, Hugging Face and the cluster; Hugging Face shows the time and cost of the project's last training there; with the cluster not among the app's places, its row says why.

### Stage 2 — publish a trained model, and find it on another Mac (written 2026-11-19; the model loop's last stage, `compute/distillation.md` Stage 2)

#### Step 2.1 — the rehearsal and the card: what would be sent, private, with what it beat (#5971)
- Behaviours: `compute.publish.dry-run-first`, `compute.publish.card-is-the-card`, `compute.publish.card-says-what-it-beat`, `compute.publish.private-by-default`, `compute.model.publish`
- Tests: test_publish_dry_run.py (not yet written), test_published_card_says_what_it_beat.py (not yet written)
- Size: M

Built: nothing uploads a model; the Hub is reached for jobs and for one private dataset
(`training/bakeoff_lines.py` `push_private_dataset`). No network in this step: the dry run builds the files and the card
in a scratch folder. A model whose training data may not be released is refused here, in words
(`compute.model.never-publishable-stays-so`).

#### Step 2.2 — the publish itself, asked each time, audited, and the model found from another Mac (#5971)
- Behaviours: `compute.publish.is-separate-and-asked-again`, `compute.publish.public-needs-the-owners-yes-each-time`, `compute.publish.is-audited-and-says-what-cannot-be-undone`, `compute.publish.token-is-narrow`, `compute.publish.found-on-another-mac`
- Tests: test_publish_needs_a_matching_dry_run.py (not yet written), test_published_model_found_elsewhere.py (not yet written)
- Depends on: 2.1
- Size: M

Against a recorded Hub. The first real publish is a private repository in the person's own account, from the named
machine, after the dry run was read by the person.

### Stage 3 — Per-project places and the egress gate (#9353)

#### Step 3.1 — Each project sets its own place; a remote run stages behind the gate; confirmed lines train (#9353)
- Behaviours: `jobs.place.per-project-setting`, `jobs.stage.private-package-behind-egress-gate`, `jobs.train.confirmed-lines-are-ours`
- Tests: test_job_place_per_project.py, test_job_stage_behind_egress.py, test_job_confirmed_lines_train.py
- Files: the job start sheet and the staging code in the engine's training package (named by its Tests line)
- Depends on: 2.2
- Size: M
- Done when: a project whose material may not leave this Mac is never staged to a remote place, and a remote run's package is refused unless the egress gate has passed it.

Waits for `source/read-any-hand.md` Step 0.9, which sets the publishing and training-ownership rules this step applies.

## Test matrix

| Leg | This slice? | Pins | File |
|-----|-------------|------|------|
| Pure rule (Swift) | y | a job row's wording for each state; which targets are offered for a workflow | a new `compute` group under the Swift unit tests |
| Availability (Swift) | y | "where" is reachable wherever a workflow is run; jobs list reachable | same |
| Backend (pytest) | y | state machine; shards and array lines; sparse re-submit; reasons; resolution by platform; resources from cards; this-Mac job loop end to end | `fichero-server/tests/unit/workflows/`, marker `remote_compute` |
| Fixture (continuous integration) | y | live submit, poll, cancel; gentle polling; time-limit survival; session row with a stub server | `.github/workflows/` with the Slurm-and-SSH containers |
| Image (continuous integration) | y | Kraken training for two epochs on CPU; a few LoRA steps on a tiny model on CPU | same |
| Named machine (a person, recorded) | y | vLLM in process; a real 3B LoRA; adapters in a session; MLX convert | recorded in the release record, never claimed by automation |
| MCP / CLI | y | jobs everywhere; an agent cannot say yes | `fichero-mcp/tests/`, `fichero-cli/tests/` |
| Click-around (Mac) | y | run three pages on the local container; see the pass; undo the job | `fichero/Tests/UI/` |

## Decisions

- 2026-11-28 owner: q.25 Training on a cluster or Hugging Face Jobs in 1.0? Answer: this Mac, Hugging Face Jobs and a cluster, all in 1.0 (with their tiers set in features.yaml). (moved from the questions list, #8514)
- 2026-12-18 owner: Teaching order item 1: the privacy fix for Hugging Face Jobs uploads comes first, because every later item sends more pages out. The project's own rule must allow pages to leave; the app-wide gate core/egress.check_egress was not found on that path by git grep on 2026-12-18 (only the bake-off's dataset push calls it). The fix also covers a Distil teacher that is a cloud model. No issue number was given. (moved from the master plan of 2026-11-28, §4.7, #8514)
- 2026-12-18 owner: An Ultra Mac for training on this Mac's side of the wall (private archives whose pages may not go to Hugging Face Jobs) and for Swift builds: considered, not bought, the owner's call (question 59). For a collection that must stay local (question 56) this Mac is the only trainer place, and 3.6's table puts the MLX students and the vision LoRA there. (moved from the master plan of 2026-11-28, §8.1, #8514)

## Open questions

1. **Answered** (design lead 2026-10-04, applying the spec's lean): Agreed as in the table. **One default engine for each kind of work, as in the table.** *Proposal: agreed.*
2. **Blackfish: learn, not use.** *Answered 2026-10-04 (#5458): Fichero's own headless engine
   (Apptainer, the recipe package through Slurm) comes first; Blackfish is just another endpoint.
   See `remote-compute.md`, "Ruled 2026-10-04".*
3. **Answered** (design lead 2026-10-04, applying the spec's lean): 50 sources by default (the request's `shard_size` already defaults to 50), a setting on the job, re-set after measuring the maintainer's own pages. **Shard size.** *Proposal: 50 sources by default, a setting on the job; to be re-set from a
   measurement on the maintainer's own pages.*
4. **Answered** (this spec, answered and revised 2026-10-03): A choice on the request, Qwen3-VL 8B by default, after Kraken and YOLO. **Base model for the first language or vision fine-tune.** *Answered 2026-10-03: a small
   Qwen-VL-class model (for example Qwen2.5-VL 3B) with LoRA; the choice is a card, so nothing is
   hard-wired. It comes after the Kraken and YOLO path.* *Revised 2026-10-03 (maintainer): the base is a
   choice on the request, Qwen3-VL 8B (Apache-2.0) by default, Qwen2.5-VL 7B or another family after a
   bake-off of the untrained readers; trained in bf16 and landed as MLX 4-bit and as Hugging Face
   weights; the 3B's licence is research-only.*
5. **Ruled** (manager 2026-11-30; the owner may change it): as built (#5398): the MLX conversion runs on this Mac, so the merged weights come down, and this Mac's copy is deleted after the 4-bit build lands unless `keep_merged_here`. Converting in the Job is not built. **Does the merged model come home by default?** It is about 16 GB for an 8B model.
   *Proposal: no. The adapter always; the merged model only when the person wants it on the
   Mac.* **As built (#5398):** the merged model IS downloaded, because the MLX conversion runs on
   this Mac (MLX is Apple's, and the spec puts `compute.tune.convert-for-mlx` here), and
   `mlx_vlm.convert` needs the merged bf16 weights. Once the 4-bit MLX build lands, this Mac's copy
   of the merged weights is deleted unless `keep_merged_here`; the bucket keeps the merged weights
   and adapter as the Hugging Face build a Linux GPU reads with. Converting in the Job instead would
   avoid the ~17 GB download but put an Apple-only step on a Linux GPU; open.
6. **Answered** (design lead 2026-10-04, applying the spec's lean): Yes, the eight publishing behaviours move once their owners agree, keeping only `compute.publish.is-separate-and-asked-again` here. **Publishing lives in the exporter and model-card specs.** *Proposal: move the eight
   `compute.publish.*` behaviours there once their owners agree, keeping only
   `compute.publish.is-separate-and-asked-again` here.*
7. **Answered** (design lead 2026-10-04, applying the spec's lean): Yes, it stays its own design issue and is a customer of this slice through `train-lora`. **Distilling a small palaeography vision model (#4642)** is a customer of this slice, not
   part of it. *Proposal: it stays its own design issue and names `train-lora` as its means.*
- May a collection be marked 'train on this Mac only', so that neither its training sets nor a Distil teacher's pages leave (Hugging Face Jobs and cloud teachers refused for it, local teachers and this Mac the only choices)? Recommended: yes, and a sensitive collection starts that way. (asked 2026-12-18 in the master plan of 2026-11-28, §13 q56; moved #8514)

## Triaged from the backlog (2026-10-04)
- `compute.job.another-engine-never-fails-what-it-cannot-reach` **[OK]** (#5449; built: `execution/jobs.py` `JobOutOfReach`, `training/job.py` and `remote_read/job.py`; tested in `fichero-server/tests/unit/training/test_training_job.py` and `fichero-server/tests/unit/remote_read/test_read_at_scale_job.py`; a vision LoRA send carries only `pairs.jsonl`, the manifest and the line crops, never the page scans, #8314) an engine that opens a library and cannot reach a running job's target (for example it cannot read the Hugging Face token) leaves the job as it is and says it cannot follow it here, never marks it failed; cancelling a job whose remote run may still be going cancels it on the target.
  As built: the row stays `running` (no new state), keeps the Job's id, and its reason in Activity begins "Needs attention: this engine can't read the Hugging Face token"; a refused token (HTTP 401/403) counts the same as a missing one; the attempt is not counted, and a row watching a Hugging Face Job is never set aside as "Interrupted N times". A cancel on an engine with the token reaches Hugging Face at once for a row nothing here follows (out of reach, waiting to be taken up again, or already failed while its Job may still run) and ends it `cancelled`; a cancel on an engine without the token is kept on the row and carried out by the next engine that can reach the Job. *Default taken 2026-10-04, awaiting ruling: no separate "needs attention" state (the row stays `running` with the reason), and an out-of-reach row is looked at again only when the library next opens, not when the token is added.*
