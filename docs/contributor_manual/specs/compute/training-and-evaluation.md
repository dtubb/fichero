# Compute — Training, evaluating and choosing models — Design Spec (#5440)

> **Choosing and running models (#8278):** `ai/choosing-and-running-models.md` owns the ranked choice of a model and its place for each step, comparing two of them, the router, and what a model call does under failure, load and a budget; this spec keeps the scorers, the A/B table and the evaluation job.

> Milestone: remote-compute
> Manual: TBD — "Training your own model, and knowing whether it helped": Train a Model… on a
> folder; what is proposed from what you corrected; where it trains and what it costs; watching
> the run; the model's card and its error rate; comparing models on your own pages; choosing
> which model a step uses; what distilling means.
>
> Design-led (Testing Constitution). **Status: DRAFT — first pass 2026-10-10, from the wireframe
> the maintainer approved and the compute set.** This is the one spec for how a person trains,
> evaluates and chooses models. It turns the wireframe into behaviours and owns accuracy (CER and
> WER), error testing and the A/B (bake-off) that decides which model a recipe step uses. It builds
> on `compute/jobs-and-fine-tuning.md` (the job, the trainers, the landed card),
> `compute/distillation.md` (the teacher → student loop and the evaluation job),
> `compute/remote-compute.md`, `compute/targets-and-connection.md`, `compute/hpc-runner-acenet.md`,
> `ai/where-models-run.md`, `ai/local-runtimes.md` and `source/image-preparation.md`; it cites
> their behaviours and does not restate them. Claims about our code are **VERIFIED** (with a path).
> Figures that have not been measured say "to be measured".

## Intent

A researcher corrects lines, regions and names while reading. From those corrections Fichero
proposes what can be trained, says which pages will teach and which will be kept back to score the
result, names the base model and its error rate on those pages, shows where the training can run
and what each place costs, and sends nothing off the Mac until Train is pressed. While it trains,
Activity shows one row with the run's phases. When it lands, the model is a node under the
project's Models with an Inspector: its error rate on the held-out pages beside its base's, how it
was made, and what can be done with it. Every model, trained or downloaded, is judged by one scorer
on the same held-out pages; a comparison is a ranked table with cost and time beside accuracy; "Use
this" is an audited choice for a scope; a winner must beat the current choice by more than the
noise; and the person's corrections of the new model's output feed the next training.

## Ruled 2026-10-10 (the maintainer, answering this spec's questions)

- **The default place is an onboarding question**, answered from the number of pages and the cost: Hugging
  Face is the sensible recommendation when it can train every kind the recipe needs; a person who has ACENET
  (or another cluster) is offered it; this Mac and their other Macs remain the free choice.
- **Spending:** every paid run shows its price before Start, and two caps hold: one for the app and one for
  each project. A run that would pass either is refused before it starts, saying which cap and by how much.
- **The person's other Macs** (an M4 and an M4 iMac) run work only when idle.
- The noise band is measured per project; the node is Models (recorded below).

## Prior art

- **Kraken** reports character and word accuracy on a validation set after every epoch and keeps
  the best epoch (`ketos train`, `ketos test`). Fichero fixes the schedule and epoch ceiling
  (`compute.tune.kraken-schedule-is-fixed`).
- **HTR-United / eScriptorium** publish CER and WER per model with the normalisation stated; a
  score without its normalisation is not comparable. Fichero's named policies
  (`distill.eval.cer-variants`) follow that.
- **Ultralytics** reports mAP50 and mAP50-95, with per-class precision and recall and a confusion
  matrix, on a validation split; Fichero adopts those figures for layout rather than invent a score.
- **spaCy** reports precision, recall and F1 per entity label; Create ML word taggers report the
  same. Fichero adopts those for names.
- **Distillation** practice (the student checked against people, not only against the teacher;
  dev and test sets kept apart; repeat and report the spread) is in `compute/distillation.md`
  "Best practice the loop enforces" (#5538). This spec does not restate it.
- **A/B discipline:** the same test set for every candidate, a stated noise band, a fixed tie-break
  order and a kept record. The project's ruling on the notebook corpus's data is a noise band of 0.5 CER points
  (ruled 2026-10-03).

## What exists today (VERIFIED on disk 2026-10-10)

- **One scorer.** `fichero-server/src/fichero_server/workflows/transcription_accuracy.py`:
  `character_error_rate` under four named policies (`diplomatic`, `layout-insensitive` (default),
  `lenient`, `accent-blind`) with an optional abbreviation table (`with_expansions`; none shipped).
  Tested in `fichero-server/tests/unit/workflows/test_transcription_accuracy.py`. No WER there.
- **The evaluation job.** `fichero-server/src/fichero_server/training/evaluation.py`
  (`evaluate-models`, local model lane): candidates (Kraken readers on this Mac, and vision models
  through the local `omlx` provider only — a remote provider is refused in words) read the checked
  pass's lines on the held-out pages; each page and model scored under every policy by the one
  CER; a candidate that returned under a tenth of the reference's characters is "not read"
  (`READ_SHARE`), one that read under 80% of the pages is "not measured" (`MEASURED_SHARE`), and a
  sole measured candidate gets no winner (`no_winner_why`). Speed is pages an hour measured in the
  run. Scores are appended to the model's card and read back by
  `fichero-server/src/fichero_server/api/routes/evaluation.py` (`POST /api/evaluation/runs`,
  `GET /api/evaluation/runs/{id}`, `GET /api/evaluation/scores`). Tested in
  `fichero-server/tests/unit/training/test_evaluation_job.py` and
  `fichero-server/tests/unit/recipes/test_bakeoff_not_read.py`.
- **The bake-off.** `fichero-server/src/fichero_server/recipes/bakeoff.py`: the top three
  `read-a-line` readers by the rules' rank, plus Tesseract for print or typescript when its card has
  the language, scored by the evaluation job on the corrected sample pages (each page's newest pass a
  person made); readiness of 100 corrected lines on two pages, said before anything is pressed; a
  table ranked by the fixed order (accuracy in one-point bands from the best, then local, cheaper,
  faster, lower carbon, trainable, smaller, card id); kept in `recipe/bakeoffs/<id>.yaml`; `use_this`
  writes an override on the recipe for the project or a folder, with the reason in words, through the
  audited `project.save_setup`. Routes in
  `fichero-server/src/fichero_server/api/routes/system/recipe_cloud_cap.py` (`/api/recipes/project/bakeoffs`,
  list, result, `/use`); CLI and MCP generated (`fichero_recipes_start_bakeoff`,
  `fichero_recipes_use_bakeoff_choice`). Tested in
  `fichero-server/tests/unit/recipes/test_bakeoff_readers.py`. App:
  `fichero/fichero/Models/BakeoffStore.swift`, `fichero/fichero/Views/Onboarding/BakeoffSection.swift`
  (onboarding only), tested in `fichero/Tests/Unit/general/Models/BakeoffStoreTests.swift`.
- **The reasons A/B.** `fichero-server/src/fichero_server/training/reasons_ab.py`: answer-only
  against reasoning students on held-out checked pages; CER, a word edit distance (WER), seconds a
  line, errors on uncertain lines; a reasoning student is adopted only when its gain is beyond
  `NOISE_BAND = 0.005`; the verdict recorded on the cards. `POST /api/training/reasons-ab`. Tested in
  `fichero-server/tests/unit/training/test_distill_reasoning_to_spec.py`.
- **Training jobs.** `fichero-server/src/fichero_server/training/job.py` (`train-a-model` on Hugging
  Face Jobs: Kraken reader and vision LoRA; phases waiting → preparing → sending → submitted → queued
  → fetching → landing → done, or failed or cancelled; Stop cancels the Job there; the hourly price
  returned at start) and `fichero-server/src/fichero_server/training/local.py`
  (`train-on-this-mac`, Kraken reader only, CPU, gentle: holds while the Mac is in use, hot or on
  battery; resumes from `last.ckpt` without repeating an epoch). Requests in
  `fichero-server/src/fichero_server/models/compute_requests.py`: `held_out_ids` (never sent),
  `pages_may_leave` (false by default), `not_for_release` (true by default), base, epochs, rank,
  batch size, hardware flavour, time limit. Tested in
  `fichero-server/tests/unit/training/test_training_job.py` and
  `fichero-server/tests/unit/jobs/test_training_on_this_mac.py`.
- **The set.** `fichero-server/src/fichero_server/training/kraken_set.py` leaves held-out pages out
  and leaves out flagged lines (empty, null, rejected by a check), counted by flag; previewed by
  `GET /api/training/set` without sending. Tested in
  `fichero-server/tests/unit/training/test_kraken_training_set.py` and
  `fichero-server/tests/unit/training/test_set_excludes_flagged_lines.py`.
- **Landing and the node.** `fichero-server/src/fichero_server/training/landing.py`,
  `fichero-server/src/fichero_server/training/project_models.py` (the model inside the project's
  package; Make Global copies it and keeps `not_for_release`),
  `fichero-server/src/fichero_server/training/model_nodes.py` and
  `fichero-server/src/fichero_server/api/routes/training.py` (`GET /api/training/models`,
  `GET /api/training/model`, `POST /api/training/models/make-global`). App: the sidebar's
  **Models** node (was Training; `fichero/fichero/Views/Sidebar/Sections/SidebarModelsNode.swift`,
  `fichero/fichero/Models/TrainedModelsStore.swift`) and the read-only
  `fichero/fichero/Views/Inspector/Model/ModelNodeInspector.swift` (provenance, held-out CER per
  policy, size, where it runs, licence, may-publish). Tested in
  `fichero-server/tests/unit/training/test_trained_model_nodes.py`,
  `fichero-server/tests/unit/training/test_models_live_in_the_project.py` and
  `fichero/Tests/Unit/general/Models/TrainedModelsStoreTests.swift`.
- **Activity.** A training job is a row with the graduation-cap icon
  (`fichero/fichero/Views/Activity/Monitor/ActivityMonitorModel.swift`, `engineKind` containing
  "train"); no phase words beyond the job's state.
- **YOLO.** The recipe's `find-regions` step runs a YOLO layout model
  (`fichero-server/src/fichero_server/recipes/regions.py`, #5525). No YOLO training, no region
  overlap scorer. (`runtime.yolo.none-yet` in `ai/local-runtimes.md` is now stale: see
  "Requests to other specs".)
- **Not built anywhere:** a Train a Model… sheet in the app (the training routes have no caller in
  the app; runs are by API, CLI and MCP); proposals from what was corrected; a hold-out picked by
  Fichero; the base's error rate shown before Train; a place comparison; other Macs or a provider's
  fine-tuning as places; a names tagger, a text LoRA, Kraken segmentation or YOLO training; WER in
  the evaluation job; per-character confusion, worst lines, error by hand or failure modes; a gold
  regression set; a bake-off run from a model's node or re-run when a model lands; Core ML conversion.

### Read again 2027-01-02 (origin/integration f977a53340), for line readers and where they train (#9668)

The list above is the first pass of 2026-10-10. What differs in the code today:

- **The comparison's candidates** are a Kraken reader, a TrOCR reader, or a vision model
  (`models/compute_requests.py:150`): on this Mac, or at a provider when the project lets pages leave
  (`training/evaluation.py:998`). A reader that runs as a remote job is not a candidate. Each candidate reads the
  checked lines it is given, not the page (`training/evaluation.py:398`, `training/evaluation.py:411`).
- **A line reader trains in three places in code.** Hugging Face Jobs (`training/job.py`, the trainer
  `training/hf_kraken_train.py`, PP-OCRv6 bases included, batch 8 on a T4 by measurement, `training/hf_jobs.py:40`).
  This Mac (`training/local.py`, on the processor). A Slurm cluster, in tests only: no run gets a cluster target
  (`remote_read/job.py:147`; `compute/hpc-runner-acenet.md`, Stage 0).
- **The held-out score at landing** is taken for a reader trained remotely (`training/job.py:419`). A reader trained
  on this Mac lands without one (`training/local.py:322`).
- **Kraken's trainer arguments are written twice**: `training/hf_kraken_train.py:54` and `training/local.py:226`.
- **Three functions count character errors.** The one scorer; a second in `training/one_trainer.py:26`, a module no
  job calls; a third in the script `fichero-server/scripts/ab_kraken_cloud.py`, which compares readings against a
  model's reading, not a checked one.
- **No trainer for PyLaia and no n-gram language model** exist. Both are planned in `source/readers.md`, Stage 4.

## The design

### Screen 1 — Train a Model… (a folder's context menu, and Train… on a step's row in the Models and Cluster window: one sheet)

One sheet, in the engine's words, built from one `GET` plan before anything is pressed.

1. **What to train**, proposed from what the person corrected in the folder, each with its count:
   corrected lines → a Kraken reader; the same lines → a vision LoRA; corrected regions → YOLO
   layout; confirmed names → a names tagger (spaCy, or Create ML, #5556). A row below its minimum is
   greyed, with its count and how many more it needs (the bake-off's readiness sentence is the
   model). Only what the folder's corrections support is offered; nothing is invented.
2. **Which pages teach, and which are held out.** Fichero picks the held-out pages across the
   folder (stratified by hand, page kind and sub-folder where the project knows them; a stated share,
   at least two pages), never a page any candidate trained on, and lists them; the person can swap a
   page. Flagged lines are left out and counted by flag with why
   (`compute.tune.set-excludes-flagged-lines`). The three sets of #5538 (train, dev, test) are the
   held-out pages' two halves plus the training set; the sheet says which is which.
3. **The base model** the recipe picks (`source.recipe.picks-the-tuning-base`), and **its error rate
   on the held-out pages** (the evaluation job, run before Train on the base alone, so the person
   knows what the training must beat). "Not measured yet" with a Measure button when it has not run.
4. **Where it trains**, with the cost shown before Train (Screen 2); nothing leaves the Mac until
   Train is pressed; a **Not for release** badge whenever the folder's rights say the pages may not
   be released (the notebook corpus rule), carried onto the card.

### Screen 2 — Where it trains, compared

One table, every place a row, each row saying whether the job fits, estimated time, cost and what
leaves the Mac; a place that cannot run the job is greyed with why, never hidden
(`ai.where.never-dropped-silently`).

| Place | Fits | Time | Cost | Leaves the Mac |
| --- | --- | --- | --- | --- |
| This Mac (gentle) | Kraken, YOLO, spaCy, a small LoRA; by memory | slow, measured as it goes | free | nothing |
| The person's other Macs (an M4 with 16 GB, an M4 iMac with 24 GB), over Tailscale, when idle or on power | by that Mac's memory | to be measured | free | pages and the set, to a Mac the person owns |
| Hugging Face Jobs | any; GPU by flavour | estimate from measured runs | hourly price, read first (`compute.tune.hf-token-checked-first`) | pages, the set, the base |
| ACENET or any Slurm cluster | big runs | queue plus run | allocation hours (`compute.hpc.plan-before-send`) | as above, to the cluster |
| A provider's fine-tuning (OpenAI; Gemini on Vertex) | text; which accept images is TO CONFIRM | the provider's | the provider's price | pages and text; the model stays there |
| No training: call a provider (OpenRouter, Claude, Gemini) to read or to teach | always | per page | per call | every page read |

Ruled 2026-10-04: no training defaults to this Mac (`compute.tune.local-mlx-shown-never-default`);
this Mac is a row, with its time, never the default. The default row is the cheapest that fits,
by the rules of `compute.tune.where-cheapest-first`, and is explained in one sentence.

### Screen 3 — While it trains (Activity)

Activity shows **only the run**: one row, its phase in words — *set checked* → *sent* →
*training, epoch N of M* → *scored* → *back in the project* — with why it waits (queue, memory,
battery, the Mac in use), Stop at every phase, and a failure in words with the resume from the last
epoch. The model's own facts (its base, its set, its scores) are never in Activity: they belong to
the model's Inspector (`activity.jobs-are-a-tree`; Activity shows runs, Inspectors show things).

### Screen 4 — The model it made

A node under the project's Models in the sidebar, with an Inspector. The Inspector shows: its error
rate on the held-out pages **beside its base model's** on the same pages and policy; time, cost and
epochs; how it was made (pages, teacher, flagged lines left out by flag, settings, place; the card
of `distill.train.card-names-teacher`). Buttons, each one audited action: **Use it to read this
folder** (the bake-off's folder-scope override); **Compare on more pages** (an evaluation job on
named pages); **Make it available in every project** (`compute.model.make-global`); **Run it on the
Neural Engine** (a Core ML conversion, scored against the original on the held-out pages before it
replaces it, #5556).

### Screen 5 — The full flow

what you corrected (lines, regions, names, fields, documents and their kinds, normalised text,
statements) → what gets trained (Kraken reader, Kraken line finder, YOLO layout, vision LoRA, text
LoRA, names tagger, a provider's hosted fine-tune) → where (Screen 2, plus "no training: call a
provider") → what comes back (a Kraken model, YOLO weights, an MLX model, a spaCy or Create ML
model, all inside the project; or a model id that stays at the provider, where every call leaves the
Mac; plus the model's card) → checked, then used (scored on held-out pages; the bake-off; used by a
recipe step; small first and big when unsure; people correct its output) → those corrections feed
the next training.

### Screen 6 — Distilling, and where a model can run

The loop (teach, correct, train, evaluate, run anywhere, publish) and what it holds for each kind of step are
`compute/distillation.md`'s, in one table; this spec does not restate them. Restricted data trains but is never released
(`training.fit.restricted-trains-never-released`).

Where a model can run is decided by its size against that machine's memory, before it starts:

| Machine | Runs |
| --- | --- |
| This 8 GB Mac | Kraken; YOLO; spaCy; Apple's models; a 3B vision model |
| 16 GB and 24 GB Macs | the above plus 7–8B |
| Hugging Face with vLLM | 32B and above |
| ACENET with vLLM offline | 32B–70B, in batches |
| A provider API | any, every call leaves the Mac |

A model too big for a machine is refused before it starts, naming where it does fit
(`compute.memory.too-big-refused-up-front`, `runtime.mlx.offer-a-way-to-fit`).

### Evaluation: one scorer, the right metric per kind

**Readers (lines and pages).** CER = character edits (insert, delete, substitute) over reference
characters; WER the same over words, each distinct word one symbol. Both by the one function and
under a named policy, never a second implementation. The policies, each named on every figure:

| Policy | Case | Punctuation | Accents | Whitespace and line breaks | Long s, u/v, i/j | Abbreviations |
| --- | --- | --- | --- | --- | --- | --- |
| `diplomatic` | counts | counts | counts | counts | count | kept |
| `layout-insensitive` (default) | counts | counts | counts | collapsed | count | kept |
| `lenient` | folded | removed | counts | collapsed | count | kept |
| `accent-blind` | folded | removed | removed | collapsed | count | kept |
| `graphemic` (proposed) | folded | removed | removed | collapsed | ſ→s, u/v and i/j folded | kept |
| `expanded` (proposed) | as `layout-insensitive` | | | | | expanded by the project's table |

The first four are built; the last two are proposed (#5441). "Diplomatic" and "normalised" in the
manual mean `diplomatic` and `expanded`. Every table shows the default policy and offers the rest.

**Other kinds.** Layout: mAP50 and per-kind precision and recall at IoU 0.5 against corrected
regions. Names: precision, recall and F1 per kind of name against confirmed mentions (#5545).
Structured fields: exact match per field, and CER of the field's text. Document finding
(`finddocs.*`): boundary precision and recall against accepted boundaries, and the kind's accuracy.
Each is the kind's standard figure; none is invented here.

**The measures, by name (this section is their one home; owner 2026-12-13).** Every figure a person is shown is one of
these, computed by one function each, named with its policy and its range, and said in plain words beside its name.

| Measure | What it counts | Shown as | For | State |
| --- | --- | --- | --- | --- |
| CER | character edits over the reference's characters, under a named policy | "about 4 wrong characters in 100" | readers, correctors, any text against checked text | built (`transcription_accuracy.character_error_rate`) |
| WER | word edits over the reference's words, same policy; none for a script that does not space its words | "about 9 wrong words in 100" | readers | built twice, under no policy |
| chrF | character n-gram F-score (Popović 2015; n up to 6, β = 2), no tokeniser | "match with the checked translation, 0 to 100" | translation (`designer.translate.measured-with-chrf`), and a reading in a script with no word spaces, beside CER | not built |
| Lines found | precision and recall of lines at a stated overlap, and the CER of reading the lines found | "found 57 of 61 lines, 3 extra" | line finders | part built (`bakeoff.score_lines`) |
| mAP50, precision and recall per kind | Ultralytics' validation at IoU 0.5 | "found 9 of 10 regions" | layout | not built |
| Precision, recall, F1 | per kind, on start, end and kind | "found 8 of 10 names, 1 wrong" | names, statements, links (`kg.teach.*`) | not built |
| Exact match per field | a field right or wrong, and the CER of its text | "7 of 9 fields right" | structured fields | not built |
| Agreement | 1 less the CER between two readings, each way | "the two readers agree on 93 of 100 characters" | readers with no checked text | built as agreement, not as a score against truth (`samples._similar`); it is never shown as a comparison result where corrected lines exist, and never as a best label (conflict 12 of the review of 2026-12-19, #8125) |
| Seconds a page, peak memory | measured in the run | "12 s a page, 2.2 GB" | every candidate | built (`readers.bakeoff.time-and-memory-beside-error`) |
| The range | the interval a figure would fall in on other pages of the same hand (bootstrap over pages), and the project's noise band | "(between 3 and 6)" after the figure's words; "CER 4.2% (3.1 to 5.6)" in its detail | every error figure | band built, range not |

A figure with no checked text behind it is never called an error. BLEU and other word n-gram scores are not used:
they need a tokeniser per language, and the pages are in any language.

**How a score is shown: one way, on every screen (#8124; DRAFT 2026-12-18, awaits the owner's approval).** The owner's
finding, paraphrased: the scoring screens are hard to use. Scoring is comparing readers and models on a person's own
pages and choosing one. The eight rules below are the ONE home of how a score looks. They hold wherever a score is
drawn: the comparison's table and the compare views (`training.ab.*`, Stage 0 of `source/readers.md`), a step's row,
its Teach tab and the Score column of the Recipes window (`ui/recipes-window.md`, section D), a model's row and card
(`ui/models-and-compute-window.md`, section A6) and the Reader's Inspector. Those specs point here and restate none
of it. The sentences are the engine's; a figure's words are made from the engine's numbers by one Swift type
(`training.eval.figures-in-plain-words`). The app works out no figure, no winner and no verdict.

1. **The result first, in one sentence** (`training.ab.result-names-the-winner`). Above the table, one of five forms,
   and nothing else in that place: a winner ("CATMuS Medieval reads your pages best: about 4 wrong characters in 100,
   on 119 lines of 4 pages. The step uses McCATMuS now: about 6."); equals, where the cheaper is named
   (`readers.bakeoff.cheapest-among-equals-on-a-mac`: "CATMuS Medieval and McCATMuS read your pages equally well.
   CATMuS Medieval is faster: 9 s a page against 40 s."); too close to the reader in use ("Too close to call. The step
   keeps McCATMuS."); too few lines ("Too few corrected lines to call: 40 lines on 1 page. Correct 60 more lines on 1
   more page."); no winner, with why ("Only one reader could be scored: the other two are not downloaded."). The
   winning row carries a mark that does not rest on colour.
2. **Figures in words; CER is a detail** (`training.eval.figures-in-plain-words`). An error figure reads "about 4
   wrong characters in 100": the rate times 100, rounded to a whole number; "fewer than 1 wrong character in 100"
   below 1; "no wrong characters" when there is no edit. Its range follows in the same unit: "(between 3 and 6)". A
   column whose title names the measure ("Wrong characters in 100", "Wrong words in 100") holds "about 4 (3 to 6)";
   a column of mixed measures (the Recipes window's Score) holds each measure's short form ("about 4 in 100",
   "found 57 of 61") with the full words as the cell's help. The name CER or WER, the
   percentage, the policy, the lines, the pages and the date are the figure's detail (its help and the row's
   Inspector): "CER 4.2% (3.1 to 5.6), layout-insensitive, 119 lines on 4 pages, 12 December 2026". No percentage
   and no abbreviation stands in a cell, a sentence or a title. The other measures use the "Shown as" words of the
   table above the same way.
3. **The worst lines beside the truth** (`training.errors.worst-lines`). A scored row opens its ten lines with the
   most edits, worst first: the line's picture, and under it the person's corrected text and the reader's text one
   above the other, aligned, with every character that differs marked in both (a missing character shown as a gap
   mark, never by colour alone). A line opens where it is corrected. With no corrected text there are no worst
   lines: the view shows the lines the readers disagree on most and calls them that.
4. **How many lines, and whether that is enough** (`training.eval.every-figure-has-its-range`). Every figure says
   what it rests on, in one of three states counted on the pages compared: fewer than 20 corrected lines, no figure
   (rule 8); from 20 lines up to the comparison's minimum (100 lines on 2 pages, `source.onboard.bakeoff-minimum`),
   "Scored on 40 lines of 1 page: too few to trust", the figure marked provisional and no winner named; at the
   minimum and above, "Scored on 119 lines of 4 pages: enough to trust." "Enough to trust" means the minimum is met
   and the range is shown; it promises nothing more.
5. **Time and cost for each reader** (`training.ab.cost-and-time-beside`, `readers.bakeoff.time-and-memory-beside-error`).
   Each row says how long a page takes ("12 s a page", "3 min a page") and what a page costs: "No cost" for a reader
   on this Mac, "$0.02 a page", or for less than one cent a page "about $4 for 1,000 pages". A figure not measured
   in this run is marked estimated with its basis. What the whole comparison will cost is said once, before it
   starts (`training.ab.says-who-and-the-cost-first`). Peak memory is in the row's detail, and in the row itself
   only as the reason a reader cannot run on this Mac.
6. **Use This changes the step** (`training.ab.use-this-audited`). Every row that read the pages has Use This. One
   press sets the step's reader for the project (for the folder, when the comparison was started on a folder) by
   the one audited action; the place it was pressed says "Read Each Line now uses CATMuS Medieval." with Undo; the
   row reads In Use in place of the button; and the step shows the reader and why, in the words of rule 2 ("chosen
   in the comparison on your pages: about 4 wrong characters in 100, on 119 lines"; for a row with no figure,
   "chosen by you from the readings; not scored"). Where the engine refuses, the button is dimmed with the engine's
   reason as its help. A candidate taught by Fine-tune… or Distil… that passed the gate is taken by the same Use
   This, with the same line and Undo (owner 2026-12-18: two buttons, two sources of data, one score, one gate, one
   Use This and Undo). The words Use This mean this and nothing else: the button that takes one line's reading in a
   compare view is Use This Reading, and no view says Use This One.
7. **Waiting always says why** (`training.ab.waiting-says-why`). No spinner or bar is drawn without a sentence
   naming what is waited for, and Stop or Cancel beside it: "Asking which readers can take part…", "Waiting behind 2
   other jobs", "Waiting for memory: Qwen needs 6 GB and 4 GB is free", "Downloading CATMuS Medieval, 120 of 340
   MB", "Reading page 3 of 5 with CATMuS Medieval", "Scoring 119 lines". A wait with no change for 10 seconds says
   since when ("No progress for 40 s").
8. **No figure without truth** (`training.eval.no-figure-without-truth`). Where a figure would stand and the pages
   compared hold fewer than 20 corrected lines, a sentence stands, never a dash, a zero or an empty cell: "No
   corrected lines yet. Correct 20 lines to score." or "12 corrected lines. Correct 8 more to score.", with Correct
   Lines… (`training.ab.offered-on-the-step`). The readings are still shown side by side, with the agreement
   between the readers named as agreement.

**What a historian meets on the scoring screens today (read from the code 2026-12-18, #8124).**
`scripts/ux_walkthrough.py` has no journey for the comparison (its ten steps open the library, documents, a workflow
and Settings), so nothing below was photographed; each row is read from the view's source.

| # | What a historian sees | Where it fails | Evidence | Rule |
|---|---|---|---|---|
| 1 | A page from Compare on These Pages: a column a model, with its name, the page's picture with boxes, a reading and Use This One | No figure, no truth and no word about which reads better; the choice rests on reading boxes | `fichero/fichero/Views/Onboarding/Stages/StageCompareWindow.swift:85-99` | 1, 2, 8 |
| 2 | The reading under each picture | Cut at eight lines with nothing saying there is more; the columns are not aligned line to line | `fichero/fichero/Views/Onboarding/Stages/StageCompareWindow.swift:93` | 3 |
| 3 | The same window when no model has lines on the page | A title, a menu and Done; no sentence | `fichero/fichero/Views/Onboarding/Stages/StageCompareWindow.swift:19-21`, `:36` | 8 |
| 4 | The readers line by line, while the engine answers | A small spinner with no word and no way to stop | `fichero/fichero/Views/Onboarding/Stages/CompareReadersView.swift:25-27` | 7 |
| 5 | The readers' texts in columns, lines that differ tinted orange | The person's corrected text is not a column; a difference is a tint on the whole line, by colour alone, and the characters that differ are not marked | `fichero/fichero/Views/Onboarding/Stages/CompareReadersView.swift:111-131` | 3 |
| 6 | Use This under a reading in that view | It takes that one line's reading; the same two words in the table change the step's reader, and a third wording (Use This One) does so in Set Up | `fichero/fichero/Views/Onboarding/Stages/CompareReadersView.swift:123`; `fichero/fichero/Views/Onboarding/BakeoffSection.swift:204`; `fichero/fichero/Views/Onboarding/Stages/StageCompareWindow.swift:97` | 6 |
| 7 | Wipe | Each line is the start of one reader's text joined to the end of the other's, cut by a count of characters: a text neither reader wrote | `fichero/fichero/Views/Onboarding/Stages/CompareReadersView.swift:195-198` | 3 |
| 8 | The table's figures | "4.2%" under "Errors per 100 letters" (a percentage under a title that asks for a count; "letters" where this spec says characters), a dash when there is none, no range, and the minimum width of the two error columns is 44 points, narrower than their titles | `fichero/fichero/Views/Onboarding/BakeoffSection.swift:140-143`; `fichero/fichero/Models/BakeoffStore.swift:246-255` | 2, 8 |
| 9 | Under the table | "Measured on 119 corrected lines on 2 pages, ranked by error rate, then this Mac before the cloud, cost and speed": the count is there, whether it is enough is not | `fichero/fichero/Views/Onboarding/BakeoffSection.swift:226-233` | 4 |
| 10 | Time and cost | Time is the total for the sample ("3 min 20 s"), cost is for all the pages compared; neither is for a page, so neither says what the project will take | `fichero/fichero/Views/Onboarding/BakeoffSection.swift:144-149`; `fichero/fichero/Models/BakeoffStore.swift:266-271` | 5 |
| 11 | After Use This | One line, "CATMuS Medieval now reads this project.", with no Undo beside it and no change to the row | `fichero/fichero/Views/Onboarding/BakeoffSection.swift:210-223` | 6 |
| 12 | After pressing Compare Readers | A small spinner with no word until the job is listed | `fichero/fichero/Views/Onboarding/BakeoffSection.swift:93-95` | 7 |
| 13 | A row's lines | Nothing opens a row: no worst lines, no readings beside the page | `fichero/fichero/Views/Onboarding/BakeoffSection.swift:134-159` | 3 |

Rows 4, 5 and 9 of "Why it does not work today" below (the table never mounted in Set Up, hidden under the minimum,
no winner named) are the same screens and are not repeated here.

**Not read is not 100%.** A candidate that returned no text, or read fewer than the stated share of
pages, is "not read" or "not measured" with why, and never sums as a 100% error (#5531, built).

### Error testing: which errors, not only how many

Every evaluation keeps, beside its totals, the material to see what went wrong:

- **Confusions:** per-character substitution pairs (what was read as what), counted, with the top
  pairs shown; and the insertions and deletions by character.
- **Distributions:** CER per line and per page, as a histogram, so one bad page is seen as one bad
  page and not as a mean.
- **Worst lines:** the lines with the most edits, shown with the line's picture beside the reference
  and the reading, diff-marked; opening one goes to the line in the segment editor.
- **By facet:** error by hand, period, script, page kind and sub-folder, where the project records
  them (`source.train.rows-keep-context`); a model is judged where it differs.
- **Failure modes,** each flagged on the line or page it hit: hallucinated text (a reading whose
  characters far exceed the reference's, or that matches nothing on the page), repetition loops
  (#5522), truncation (the reading stops short), skipped lines (a line with no reading), wrong
  reading order (lines read but out of order; scored by Kendall tau against the page's order).
- **Regression:** a gold set per project — person-checked pages the person marks (at least the
  bake-off's minimum) — that every new model is scored on before it can be chosen; a model worse
  than the current choice on the gold set by more than the tolerance is shown as worse and is not
  proposed. The tolerance is the project's noise band.
- **The noise band** (ruled 2026-10-10: **measured per project**): each project measures its own noise from
  repeated scoring of its held-out pages (the same model run twice, and models known to be equal), per model
  kind in that kind's unit, and keeps it with the measurement; until measured, the 0.5 CER points of the
  notebook corpus ruling stands in, labelled as not yet measured. A difference smaller than it is not a win, and the table says "too close to call". The same band
  serves the bake-off's ranking bands, the reasons A/B and regression. Today the bake-off uses one
  point and the reasons A/B 0.5 (see "Contradictions").

### A/B testing (the bake-off) decides what a step uses

- **Candidates:** installed models, catalogue models not yet downloaded (named, not scored, until
  fetched), trained models, provider models, a student and its teacher — for the step's kind, from
  any place (`ai.where.bakeoff-scores-any-place`). All read the **same held-out pages**, scored by
  the **one scorer** under the same policy.
- **The table:** one row a candidate, ranked in the **fixed order** (accuracy in noise-band bands
  from the best, then local, cheaper, faster, lower carbon, trainable, smaller, card id), with cost
  per page and time per page beside accuracy, each figure marked measured or estimated with its
  basis; "not measured" rows with why; a winner only among measured rows.
- **A winner must beat the current choice** by more than the noise band; otherwise the current
  choice stays and the table says so. A sole measured candidate gets no winner.
- **Use this** writes one audited choice for a scope (the project or one folder) as an override on
  the recipe, with the reason in words, undoable; a later Use this for the same step and scope
  replaces it.
- **Kept:** the comparison is kept with its pages, candidates, policy and figures, listed and
  readable later, and can be re-run on the same pages.
- **Re-run when a model lands:** a landed or downloaded model of the step's kind is offered a re-run
  against the current choice on the kept pages; never run by itself unless the person chose
  automatic training in setup (`source.recipe.train-never-automatic`).
- **The reasons A/B:** answer-only against reasoning students, the same pages and scorer, with
  seconds a line and errors on uncertain lines beside CER and WER; adopted only beyond the band.

### The bake-off, end to end: the one flow, and why it does not work today (owner 2026-12-13)

The owner's finding, paraphrased: comparing readers on a person's own pages has never worked from start to finish in
the app, and it matters more than any single reader. This section is the ONE home of the flow a person walks and of
its acceptance test. The rules it rests on are the `training.ab.*` and `training.eval.*` lines of this file; the
look of the Set Up stage page is `designer.compare.*` (`source/recipe-designer.md`); the kinds of reader that take
part are `readers.kinds.*` (`source/readers.md`); the older `source.try.*` lines (`source/models-chains-and-projects.md`,
section 8a) keep their ids and point here. The steps that build it are Stage 0 of `source/readers.md`, in tier 4 of
the retired build order. The words Recipe, Step and Tool are `source/processing-model.md`'s: a comparison is of the
candidates for one step's tool.

**The flow, the same wherever it starts.**

1. **Where it starts.** On a step that has two or more candidates able to run: the step's page in Set Up (Compare on
   These Pages), the step in the Recipes window and in the project's Inspector (Compare Readers…), and the Models
   window (Compare… on two or more selected models, `models.compare.*`). One comparison, whatever the door.
2. **Before anything runs, a sheet says what will happen.** The pages (the sample pages proposed, or the ones the
   person picks); each reader that takes part, where it runs and what it costs on these pages, and each one that
   cannot, with why (not downloaded, with Download beside it; its licence not accepted; the pages may not leave this
   Mac); and what can be measured. With enough corrected lines on the pages, an error rate; with too few, the sheet
   says so in one sentence ("These pages have 40 corrected lines on 1 page. The readings will be shown side by side,
   with no error rate. Correct 60 more lines on one more page to get one.") and the comparison still runs. A reader
   that is paid for is never started without the person's yes to the price on the sheet.
3. **It runs as one job in Activity,** a row per reader and page beneath it; the sheet closes and the person may carry
   on. The place it was started from shows where it is and what it waits for, in words, and Stop (rule 7 of "How a
   score is shown").
4. **The result is one table, in the engine's order,** drawn by "How a score is shown" above (#8124). Above it the
   one sentence of the result (rule 1) and what the figures rest on (rule 4). A row per reader: wrong characters in
   100 with the range, wrong words in 100, time a page, cost a page, and why a row has no figure. A row opens the
   readings beside the page (See the Readings) and its worst lines (rule 3). Without truth the same table has the
   readings and the agreement between readers, and the sentence of rule 8 where the error would stand.
5. **Use This** on a row sets the step's reader for the project, says so in one line with Undo, and the step shows
   the new reader with the reason (rule 6: "chosen in the comparison on your pages: about 4 wrong characters in
   100, on 119 lines"). The next run of the step reads with it.
6. **It is kept.** The step lists its comparisons, newest first; each opens its table again and can be run again on
   the same pages, with the readers that have arrived since.

**Why it does not work today (read from the code 2026-12-13, `origin/integration` eaefbb5122).** The engine's own
route chain passes its unit test (`fichero-server/tests/unit/recipes/test_compare_in_setup_works_5727.py`), with the
reader faked and the job run by hand. What a person meets is this:

| # | Where a person is stopped | Evidence | Fixed by (`source/readers.md`) |
|---|---|---|---|
| 1 | "Compare" is two tools with two jobs, two kept records and two tables. Set Up's Compare on These Pages runs the stage's steps on copies of the sample pages (`try-a-stage`); the bake-off reads corrected lines (`evaluate-models`). The first hands over to the second only when no candidate is ticked. | `fichero-server/src/fichero_server/recipes/samples.py:345` | Step 0.1 |
| 2 | The app always ticks a candidate before the button can be pressed, so from Set Up the bake-off is never the tool that runs. | `fichero/fichero/Models/SetupStageTryStore.swift:34-38`, `fichero/fichero/Views/Onboarding/Stages/SetupStagePage.swift:217` | Step 0.1, 0.4 |
| 3 | If the hand-over does happen, the engine answers with the whole table under `comparison`; the app reads only its state and reason, and the stage page draws columns only from `candidates`, which that answer does not carry. A spinner, then nothing. | `fichero-server/src/fichero_server/recipes/samples.py:204-207`; `fichero/fichero/Models/SetupStageTryStore.swift:217-220`; `fichero/fichero/Views/Onboarding/Stages/SetupStageSamples.swift:137-139` | Step 0.1, 0.4 |
| 4 | In Set Up the bake-off's table is never mounted: the step shows one caption, "It can run now, from the Inspector." | `fichero/fichero/Views/Onboarding/RecipeStepsView.swift:71-81`; `fichero/fichero/Models/BakeoffStore.swift:79-84` | Step 0.4 |
| 5 | In the Inspector the whole block is hidden until the project has 100 corrected lines on 2 pages. Below that there is no button, no count and no word about what would make it appear. | `fichero/fichero/Models/BakeoffStore.swift:75`; `fichero/fichero/Views/Onboarding/BakeoffSection.swift:55`; `fichero-server/src/fichero_server/recipes/bakeoff.py:52-53` | Step 0.4 |
| 6 | Below the threshold the engine runs nothing at all: no readings side by side, no provisional figure. The stage Try counts the threshold on the 3 to 5 sample pages only, the Inspector on the whole project, so the two disagree about whether it is ready. | `fichero-server/src/fichero_server/recipes/bakeoff.py:399-401`; `fichero-server/src/fichero_server/recipes/samples.py:450-454` | Step 0.1 |
| 7 | Nothing says who will take part or what it costs before the button. The engine works it out (`next_run`); the app never reads it. Compare Readers sends no body, so on a project that allows the cloud, paid readers start with no price shown and no yes asked (the stage Try asks; the bake-off does not). | `fichero-server/src/fichero_server/recipes/bakeoff.py:270-296`; `fichero/fichero/Models/BakeoffStore.swift:103-113`, `:142-149`; `fichero-server/src/fichero_server/api/routes/system/recipe_cloud_cap.py:269-305` | Step 0.2, 0.4 |
| 8 | The person cannot choose the readers or the pages: `named` and `page_ids` exist on the route and are never sent. | `fichero-server/src/fichero_server/api/routes/system/recipe_cloud_cap.py:109-118`; `fichero/fichero/Models/BakeoffStore.swift:147-149` | Step 0.4 |
| 9 | The result never names a winner. The engine's `winner`, `winner_granularity` and `recommendation` are in the answer; no view reads them (only `no_winner_why` is drawn). The person must work out the result from the order of the rows. | `fichero-server/src/fichero_server/recipes/bakeoff.py:633-641`; `fichero/fichero/Views/Onboarding/BakeoffSection.swift:96-106`, `:135-159` | Step 0.5 |
| 10 | Readers the recipe can run cannot be compared: a reader Fichero trained, a TrOCR reader and a Kraken reader on the Hub belong to no family, and Tesseract, entered as the baseline for print, is always "the evaluation job cannot read with this kind of model yet". After a hand is taught, its new reader cannot be put beside the others. | `fichero-server/src/fichero_server/recipes/bakeoff.py:76-93`, `:103-107`, `:180-193` | `source/readers.md` Step 2.2 |
| 11 | A recipe whose reading step reads the page (not the line) has no comparison: the bake-off knows two steps, and the app offers it only on those. | `fichero-server/src/fichero_server/recipes/bakeoff.py:50`, `:561`; `fichero/fichero/Models/BakeoffStore.swift:23-25`; `fichero/fichero/Views/Onboarding/BakeoffSection.swift:23-29` | Step 0.2 |
| 12 | The stage Try's error figure is not the bake-off's: it scores the text of the whole page against only the lines a person corrected, so a page with ten corrected lines of forty reads as mostly wrong. | `fichero-server/src/fichero_server/recipes/samples.py:743-764`, against `fichero-server/src/fichero_server/training/evaluation.py:343-350` | Step 0.1 |
| 13 | The three bake-off routes do their work on the engine's event loop: listing counts the truth twice, exporting every corrected page as PAGE XML each time, and the app asks on every showing of the step. On a project with many corrected pages the engine stops answering anything else while it counts; until Vision's start-up check has run, Apple Vision is listed as not available. | `fichero-server/src/fichero_server/api/routes/system/recipe_cloud_cap.py:311-329`, `:269-305`; `fichero-server/src/fichero_server/recipes/bakeoff.py:274`, `:335-346`; `fichero-server/src/fichero_server/training/evaluation.py:338`, `:161-175`; `fichero/fichero/Views/Onboarding/BakeoffSection.swift:60-62` | Step 0.2 |
| 14 | A project with two languages has its readers told only the first in alphabetical order. | `fichero-server/src/fichero_server/recipes/bakeoff.py:407` | Step 0.3 |
| 15 | Use This for the line finders is refused by the app for every finder whose card id does not begin `kraken:`, where the engine accepts Apple Vision's lines; the engine applies a folder's reader at Start (`fichero-server/src/fichero_server/recipes/start.py:849`), and the app's folder scope can never be set, so Use This for one folder cannot be chosen (the comment beside it is out of date). | `fichero/fichero/Models/BakeoffStore.swift:289-292`, against `fichero-server/src/fichero_server/recipes/bakeoff.py:670`; `fichero/fichero/Views/Onboarding/BakeoffSection.swift:36`, `:107-108` | Step 0.5 |
| 16 | No test runs the flow as a person does. The engine tests replace the reader and the scheduler; the Swift tests cover the store's sentences; there is no test of the app's path from the button to a changed step, and none with a real reader. | `fichero-server/tests/unit/recipes/test_bakeoff_readers.py:53`, `:74`, `:99`; `fichero/Tests/Unit/general/Models/BakeoffStoreTests.swift` | Step 0.6 |

Two more are faults of measurement, not of the flow, and are fixed with the measures (`training.eval.one-distance`):
a second character error rate with no policy (`fichero-server/src/fichero_server/training/one_trainer.py:26-30`) and
the compare-readings route's own distances (`fichero-server/src/fichero_server/api/routes/document/compare_readings.py:280`,
`:313`); and two word error rates, neither under a policy (`fichero-server/src/fichero_server/training/evaluation.py:464`,
`fichero-server/src/fichero_server/training/reasons_ab.py:94`).

## Behaviors

### Proposing (Screen 1)

- `training.propose.from-corrections` — **[GAP]** (#5440) Train a Model… on a folder opens one sheet whose
  rows are what the folder's corrections support: corrected lines → Kraken reader and vision LoRA; corrected
  regions → YOLO layout; confirmed names → names tagger; each with its count. The plan comes from one engine
  `GET`; the app draws it (`compute.tune.start-sheet` is the sheet's home; this line is what fills it).
- `training.propose.greyed-until-enough` — **[PARTIAL]** (#5536, #5440) a row below its kind's minimum is greyed
  with its count and how many more it needs, in the readiness sentence's form (`bakeoff.readiness`); it is
  offered again when there are enough. Built: the Start plan's offers (`recipes/train_offers.py`), including the names
  offer, whose readiness is the names set's own refusal (`spacy_names_local.refusal`); tested in
  `fichero-server/tests/unit/recipes/test_train_offers_5660.py` and `test_names_train_offer.py`; the read step's threshold is 250 lines when a pretrained base is named (#9407,
  `test_train_offered_at_250_lines_with_a_base`). Not built: the sheet row.
- `training.propose.at-threshold` — **[GAP]** (#5440, #5941; owner, 2026-12-08, the learning loop) when a step has gathered its kind's
  threshold of new corrections since its last training (a number per kind, 200 lines for a Kraken reader to start; boxes for YOLO, units
  for normalise), Fichero offers "Train a better reader for this project" (named for the step), saying the time, the place (this
  Mac, an Ultra, Hugging Face Jobs, the cluster) and the cost, as the sheet does (`training.place.cost-before-train`); nothing runs until
  the person agrees. It covers Kraken's segmenter and reader, YOLO, the vision readers (an MLX LoRA on a small open model), and review,
  normalise and translate by distilling a cloud model (`distill.teacher.*`). *Test (to write):* test_proposal_appears_at_threshold_5941.py
  (199 new lines: no offer; 200: one offer with time, place and cost; after Train, the count restarts).
- `training.propose.names-tagger` — **[GAP]** (#5536, #5556) the names row trains spaCy on confirmed mentions
  on this Mac or on Hugging Face, or a Create ML word tagger, and is scored by precision and recall per kind. The set it
  trains on, the trainer and the pages that count are `kg.teach.names-set-from-corrections`,
  `kg.teach.spacy-trained-on-this-mac` and `kg.teach.page-is-checked-for-names` (`kg/kg-confidence-and-provenance.md`,
  section K); this line is the row on the sheet. Built: the Start plan's names offer starts `training.start_names_here` on
  this Mac once the names set can train a tagger and says what is missing until then (`recipes/train_offers.py`); tested in
  `fichero-server/tests/unit/recipes/test_names_train_offer.py`. Not built: Hugging Face, Create ML, the sheet row.
- `training.propose.tesseract-line-reader` — **[GAP]** (#5554; added 2026-11-30 from the milestone mapping; the prose is
  in `distillation.md`, "Best practice the loop enforces") Tesseract's line reader is fine-tuned from line images and
  their corrected text (tesstrain, starting from the language's data), on the CPU; the result is a model in the project
  like any other. Not built: `git grep -i -E 'tesstrain|tesseract.*train'` over the engine and the app finds nothing.
- `training.propose.apple-vision-given-words` — **[GAP]** (#5554; added 2026-11-30 from the milestone mapping; the same
  prose) Apple Vision cannot be trained; it is taught the project's words: the project's names, places and terms are
  passed to it as its custom-word list, the check pages measure whether the list helps, and the app says this reader is
  given words, not trained. Not built: `git grep -i -E 'customWords|custom_words'` over the engine and the app finds
  nothing.
- `training.set.held-out-picked-across-folder` — **[GAP]** (#5441) Fichero picks the held-out pages across
  the folder — stratified by hand, page kind and sub-folder where known, at least two pages, a stated
  share — lists them on the sheet, lets the person swap one, and never picks a page any candidate trained
  on. Today the person names them (`distill.eval.held-out-checked-pages`). Ruled 2026-11-21 (owner): the share is one
  in ten, drawn silently as the person corrects and never trained on; the picker is built as
  `hands.heldout.one-in-ten-silently` (`source/read-any-hand.md`, Step 1.1), and this line keeps the sheet that lists
  the pages and lets the person swap one.
- `training.set.held-out-never-trained` — **[OK]** (#5398) a held-out page is never written to the set nor
  sent. Built: `fichero-server/src/fichero_server/training/kraken_set.py` (a start's empty-set check stops at the first teaching page, #8310; the held-out rule is unchanged); tested in
  `fichero-server/tests/unit/training/test_kraken_training_set.py`
  (`test_held_out_pages_are_never_written`) and `fichero-server/tests/unit/training/test_evaluation_job.py` (the job's model and page rows: `distill.eval.job`). The bake-off ranks by the policy that fits the checked text and its rows carry `batch_size` and `line_shapes` (`readers.bakeoff.policy-follows-the-convention`, `source/readers.md`).
- `training.set.flagged-left-out-with-why` — **[PARTIAL]** (#5446) the sheet lists flagged lines left out,
  by flag, with why; the engine counts them (`compute.tune.set-excludes-flagged-lines`); the sheet is not
  built.
- `training.set.three-sets-named` — **[GAP]** (#5538) the sheet says which pages train, which are the dev
  set and which the test set, and the card records all three with who checked each.
- `training.propose.base-and-its-error` — **[GAP]** (#5441, #5440) the sheet names the base the recipe picks
  and its error rate on the held-out pages under the default policy, measured by the evaluation job on the
  base alone; "Not measured yet" with Measure until it has; a trained model's error is shown beside it later.

### Where it trains (Screen 2)

- `training.place.compared` — **[GAP]** (#5440) every place is a row with fits, time, cost and what leaves
  the Mac; a place that cannot run the job is greyed with why, never hidden; the default row is the cheapest
  that fits and says why in one sentence; this Mac is never the default
  (`compute.tune.local-mlx-shown-never-default`; a Mac that cannot train in good time and an Ultra that can follow
  `training.place.small-mac-offers-remote`).
- `training.place.this-mac-gentle` — **[PARTIAL]** (#5397) training on this Mac is a row with its time;
  Kraken readers are built (`compute.tune.on-this-mac`); YOLO, spaCy and a small LoRA on this Mac are not.
- `training.place.other-macs` — **[GAP]** (#5238) the person's other Macs reached over Tailscale (an M4 with
  16 GB, an M4 iMac with 24 GB) are places, each with its measured memory, used only when idle (ruled 2026-10-10);
  `compute/targets-and-connection.md` lists Linux machines and clusters and no Mac.
- `training.place.hf-priced-first` — **[PARTIAL]** (#5398) the Hugging Face row shows the hardware's hourly
  price and an estimated time before Train; built: the price is read at start
  (`compute.job.costs-shown-where-known`); not shown before.
- `training.place.small-mac-offers-remote` — **[GAP]** (#5440, #5642; owner, 2026-12-08) on a Mac that cannot train in good time (8 to 16
  GB, no Ultra), training and big runs are offered on Hugging Face Jobs or the cluster by default, with where, how long and the cost
  (Hugging Face Jobs is paid: its price shows and it needs the person's OK, inside the project cap, `training.cost.app-and-project-caps`);
  ACENET is free on the allocation but queued, so its row shows the expected wait beside Hugging Face Jobs' price and total time, and
  the person picks; the default is ACENET when its wait is shorter than the Hugging Face Jobs total, else Hugging Face Jobs with its
  price. The trained model comes back and runs locally. The place is chosen per Mac from the same measured calibration as the
  runner's settings (`recipes-run.speed.calibrated-per-place`). This is the one default rule; it replaces "cheapest that fits" in
  `training.place.compared` for a Mac that cannot train in good time. *Test (to write):* test_small_mac_default_place_5440.py (a fake
  8 GB Mac with a short ACENET wait picks ACENET; a long wait picks Hugging Face Jobs with its price; a 192 GB Mac picks itself).
- `training.place.slurm` — **[GAP]** (#5642) ACENET or any Slurm cluster is a row with GPU hours against the
  allocation (`compute.hpc.plan-before-send`).
  Built 2027-01-02 (read in the code): the training offers list each stored cluster as a place, with no start action
  and no hours (`recipes/train_offers.py:172`); the engine side trains a Kraken reader on a cluster over a fake login
  shell (`compute.hpc.training-is-a-place`). Not built: the row in the sheet, the GPU hours, and a run that reaches
  the cluster (`compute/hpc-runner-acenet.md`, Stage 0). *Test to add:* `test_training_place_row_for_a_cluster_5642.py`
  in fichero-server/tests/unit/training/.
- `training.place.line-readers-train-off-this-mac` — **[GAP]** (#9668; owner 2027-01-02) fine-tuning for PyLaia, its language model and PP-OCRv6 is offered on Hugging Face Jobs and on a bound cluster. PyLaia and its language model are never offered on this Mac, and a start that names this Mac is refused in words. The behaviours and their steps are in `source/readers.md` (`readers.pylaia.is-fine-tuned-remotely`, `readers.ppocr.is-fine-tuned-remotely`, Stage 4) and `compute/hpc-runner-acenet.md` (`compute.hpc.fine-tune-a-line-reader`, Stage 0). *Test to add:* `test_pylaia_fine_tune_is_remote_9668.py` in fichero-server/tests/unit/training/.
- `training.place.provider-fine-tune` — **[GAP]** (#5440) a provider's fine-tuning (OpenAI; Gemini on Vertex)
  is a row for text; which providers accept images is TO CONFIRM and the row says so; the result is a model
  id that stays at the provider and every call leaves the Mac, said on the row and the card.
- `training.place.nothing-leaves-until-train` — **[OK]** (#5398) nothing leaves the Mac until Train is
  pressed with the person's yes for these pages (`pages_may_leave`, false by default; `PagesMayNotLeave`).
  Built: `fichero-server/src/fichero_server/training/job.py`; tested in
  `fichero-server/tests/unit/training/test_training_job.py`. A vision LoRA send drops the page scans and PAGE XML
  after the line crops are written (#8314), tested in the same file.
- `training.place.default-from-onboarding` — **[GAP]** (#5440) the project's default training place is asked
  at onboarding, proposed from the number of pages and the cost (Hugging Face recommended when it trains every
  kind the recipe needs; a cluster offered when the person has one; this Mac and their other Macs as the free
  choice); the Train sheet starts there and can be changed.
- `training.cost.app-and-project-caps` — **[GAP]** (#5440) the app has a spending cap and each project has its
  own; a paid run (Hugging Face, a provider) that would pass either is refused before it starts, naming the
  cap, what is spent and what the run would add; what was spent is shown against both.
- `training.place.cost-before-train` — **[GAP]** (#5440) the sheet's total (time, money, hours of allocation,
  greenhouse gas with its basis, `activity.ghg.estimate-with-its-basis`) is shown before Train, each figure
  measured, estimated or unknown.
- `training.place.not-for-release-badge` — **[PARTIAL]** (#5539) a folder whose rights forbid release shows
  a Not for release badge on the sheet and the card carries it; built: `not_for_release` (true by default),
  the Inspector's may-publish with reason, Make Global keeps it
  (`compute.model.never-publishable-stays-so`); the badge and reading the folder's rights are not.

### While it trains (Screen 3)

- `training.run.one-row-in-activity` — **[PARTIAL]** (#5439, #5398) Activity shows only the run: one row,
  its phase in words — set checked → sent → training, epoch N of M → scored → back in the project — with
  why it waits; built: the row with the training icon and the job's phases (waiting, preparing, sending,
  submitted, queued, fetching, landing, done); not built: epoch N of M, scored, the waits in words.
- `training.run.facts-in-inspector-not-activity` — **[GAP]** (#5439) the model's base, set, scores and
  settings are never shown in Activity; the row links to the model's node once it lands.
- `training.run.stop-at-every-phase` — **[OK]** (#5398, #5397) Stop works at every phase: a waiting job
  stops at once; a running Job is cancelled on Hugging Face; a training on this Mac stops at its next step.
  Built: `fichero-server/src/fichero_server/training/job.py` `request_cancel`,
  `fichero-server/src/fichero_server/training/local.py`; tested in
  `fichero-server/tests/unit/training/test_training_job.py` and
  `fichero-server/tests/unit/jobs/test_training_on_this_mac.py`.
- `training.run.failure-in-words-resumes` — **[PARTIAL]** (#5398) a failure is a sentence from a fixed list
  (`compute.job.fails-with-a-reason`) and the run resumes from the last epoch; built on this Mac
  (`last.ckpt`, no epoch repeated); not on Hugging Face or a cluster (`compute.tune.survives-the-time-limit`,
  `compute.hpc.resume-long-training`).

### The model it made (Screen 4)

- `training.model.node-under-models` — **[PARTIAL]** (#5439) the model is a node under the project's Models
  in the sidebar with an Inspector; the node reads **Models** (ruled 2026-10-10, open question 3; was
  Training), its name and VoiceOver label from `SidebarModelsNode.name` (`source.model.node-in-sidebar`,
  `source.model.node-inspector`). Pinned by `fichero/Tests/Unit/general/Models/TrainedModelsStoreTests.swift`
  (`theNodeIsNamedModels`). *Not pinned: the drawn row.*
- `training.model.error-beside-base` — **[PARTIAL]** (#5439, #5441) the Inspector shows the model's held-out
  error rate beside its base's on the same pages and policy, and time, cost and epochs from the run. Built:
  "On the Same Pages" lists every model its newest evaluation compared it with (its base among them, when the
  evaluation added the out-of-the-box readers), each with its CER per policy from its own card's entry for that
  same job (`TrainedModelsStore.loadCompared`, `TrainedModelNodeActionsTests`). Not built: time, cost and epochs
  from the run (the card does not keep them), and WER (`training.eval.wer-beside-cer`).
- `training.model.how-it-was-made` — **[PARTIAL]** (#5439, #5538) the Inspector shows pages, teacher,
  flagged lines left out by flag, settings and place; built: base, teacher, set, job, where and when; not:
  flags by kind, settings, the three sets.
- `training.model.use-for-this-folder` — **[PARTIAL]** (#5439) Use it to read this folder writes the
  bake-off's folder-scope override; built in the engine (`bakeoff.use_this`, scope `folder`), not from the
  node.
- `training.model.compare-on-more-pages` — **[PARTIAL]** (#5439) Compare on more pages starts an evaluation
  job on named pages against the current choice; built in the engine (`distill.eval.job`), not from the node.
- `training.model.make-global` — **[OK]** (#5539) Make it available in every project is the audited
  `training.make_model_global`; built in the engine (`compute.model.make-global`) and on the node: the
  Inspector's "Where It Can Be Used" says where it lives and offers **Make Available in Every Project** while it
  lives in this project only, then says it lives in both (`TrainedModelsStore.makeGlobal`,
  `TrainedModelNodeActionsTests`). *Not pinned: the drawn button.*
- `training.model.neural-engine` — **[GAP]** (#5556) Run it on the Neural Engine converts to Core ML, scores
  the conversion against the original on the held-out pages, and replaces it only within the noise band.

### The flow and distilling (Screens 5 and 6)

- `training.flow.every-correction-is-data` — **[GAP]** (#5404) the Train sheet's rows and counts come from the
  corrections that `distill.scale.everyday-corrections-are-data` makes ground truth (that line owns the rule; also
  `finddocs.corrections-teach`); the sheet invents no count of its own.
- `training.flow.what-comes-back` — **[PARTIAL]** (#5398, #5525) what comes back lands inside the project
  with its card: built for a Kraken reader and an MLX vision model
  (`compute.tune.model-comes-back-as-a-card`); not for YOLO weights, a spaCy or Create ML model, or a
  provider's model id.
- `training.flow.provider-model-stays-there` — **[GAP]** (#5440) a provider's fine-tuned model is a card
  whose weights are not here; its row and every call say the page leaves the Mac; it is never publishable
  by Fichero.
- `training.flow.corrections-feed-next` — **[GAP]** (#5404) corrections of a model's output join the next
  training round and the dev set, never the test set (#5538 rule 6), and the sheet's counts rise with them.
- `training.distil.per-step` — **[GAP]** (#5337) each recipe step distils its own way, by the table in
  `compute/distillation.md` (#5538): what the teacher produces, what the neutral check is, what the set
  holds and what scores it; a step with no row there cannot be distilled and says so.
- `training.distil.corrections-outrank-teacher` — **[GAP]** (#5337) where a person corrected a line the
  teacher read, the person's reading is the lesson and the teacher's is dropped from the set, counted.
- `training.distil.checked-against-both` — **[PARTIAL]** (#5337, #8125) a student is scored against the person-checked
  pages and against the teacher on the same pages, both figures on the card; only the first is called
  accuracy (`distill.measure.against-people`). Built: the text-student package and trainer interface, scored against
  the checked reading only (`fichero-server/src/fichero_server/training/modernization_student.py`; tested in
  `fichero-server/tests/unit/training/test_modernization_student.py`); the teacher figure and a real trainer are not built.
- `training.fit.by-memory-before-start` — **[PARTIAL]** (#5641) where a model can run is decided by its
  resident size against the machine's memory before it starts; built for this Mac
  (`compute.memory.too-big-refused-up-front`); naming where it does fit (another Mac, Hugging Face, a
  cluster, a provider) is not built.
- `training.start.names-the-place-before-any-check` — **[OK]** (#6004) starting a training job names where it will run before it refuses a project or checks that the pages may go there, so a project whose pages may not leave gets the refusal in words, not an `UnboundLocalError` (`fichero-server/tests/unit/training/test_start_names_the_place_before_the_projects_check.py`).
- `training.fit.restricted-trains-never-released` — **[OK]** (#5539) restricted data trains and the model
  is never publishable wherever it is copied. Built:
  `fichero-server/src/fichero_server/training/project_models.py` `make_global`; tested in
  `fichero-server/tests/unit/training/test_models_live_in_the_project.py`
  (`test_make_global_keeps_a_model_that_may_not_be_released_unreleasable`).

### Evaluation

- `training.eval.one-scorer` — **[OK]** (#5441) every reader score is the one `character_error_rate`
  under a named policy; the evaluation job, the bake-off and the reasons A/B call it and no second scorer
  exists. Built: `fichero-server/src/fichero_server/workflows/transcription_accuracy.py`,
  `fichero-server/src/fichero_server/training/evaluation.py` `score_page`; tested in
  `fichero-server/tests/unit/workflows/test_transcription_accuracy.py` and
  `fichero-server/tests/unit/recipes/test_bakeoff_readers.py` *Built (#6822, #6824):* each row also carries `page_cer`, `matched_cer`, and `answers_asked`/`answers_unreadable`; an answer more than three times the reference runs on and is not read.
  (`test_every_candidate_is_scored_by_the_one_cer_on_the_same_pages`).
- `training.eval.policies-named` — **[PARTIAL]** (#5441) each figure names its policy; five policies ship
  (re-read 2026-11-20: `diplomatic`, `layout-insensitive`, `lenient`, `accent-blind` and `catmus-as-written`, which
  folds u/v and i/j and decomposes diacritics, `fichero-server/src/fichero_server/workflows/transcription_accuracy.py`
  `POLICIES`); the long s is not folded by any, `expanded` (the project's abbreviation table) is not built, and no
  table ships. Which policy RANKS is `readers.bakeoff.policy-follows-the-convention` (`source/readers.md`).
- `training.eval.wer-beside-cer` — **[PARTIAL]** (#5545) WER is reported beside CER under the same policy by
  the one word edit distance. Built (re-read 2026-11-20): the evaluation job counts a page's word errors
  (`fichero-server/src/fichero_server/training/evaluation.py` `word_errors`, `wer_over`) and the bake-off's row
  carries `wer` (`fichero-server/tests/unit/recipes/test_bakeoff_contenders_5660.py`
  `test_apple_vision_reads_the_same_pages_scored_by_cer_and_wer`); the reasons A/B has its own
  (`fichero-server/src/fichero_server/training/reasons_ab.py` `_word_edits`). Not built: the words are split on
  whitespace as written, under no named policy (so case and punctuation always count), and two word edit distances
  exist where the line asks for one.
- `training.eval.one-distance` — **[BROKEN]** (#5441, #5545) there is one character edit distance under a named
  policy and one word edit distance under the same policy, and every figure in the engine calls them. *Today:* a
  second CER with no policy scores a training package (`fichero-server/src/fichero_server/training/one_trainer.py:26-30`),
  the compare-readings route sums raw distances of its own
  (`fichero-server/src/fichero_server/api/routes/document/compare_readings.py:280`, `:313`), and the word distance
  exists twice (`training.eval.wer-beside-cer`). Acceptance: a test that walks the engine's source finds one caller
  of the raw distance outside `transcription_accuracy.py`: none; the same two strings score the same CER from the
  evaluation, the stage comparison, the compare-readings route and the training package. *Tests (to write):*
  `test_one_distance_everywhere.py`. Built note (#7225): the module loads its imports on first use, not at app import; behaviour is unchanged (`fichero-server/tests/unit/api/test_lazy_engine_imports.py`). Built note (#8430): `compare_readings.py` now drops readings marked `wrong_script`
  before the page's agreement; it adds no distance (its raw-distance lines moved to `:282`, `:315`). The route's later edits (#8466 plain `def`, #4705 contract regeneration) add no distance. Built note (#8434): `compare_readings.py` lists a line with fewer than two stored readings in `not_compared` with its reason (`NotCompared`); it adds no distance. Built note (#8594): `compare_readings.py` adds `page_level_score` (`page_score` on the route); its CER and WER come from `transcription_accuracy.character_error_rate` and the new `word_error_rate`, so it adds no distance of its own. Test: `fichero-server/tests/unit/api/test_compare_page_level_score_8594.py`.
- `training.eval.chrf` — **[GAP]** (#5545, #6052) chrF is computed by one function in `transcription_accuracy.py`
  (character n-grams to 6, β = 2, under the same named policies; no new dependency), kept beside CER on every
  evaluation row of a text step, and is the measure of a translation step (`designer.translate.measured-with-chrf`
  in `source/recipe-designer.md` names its use; this line owns the function). Acceptance: the function gives 100 for
  identical strings, 0 for strings sharing no n-gram, and the published reference values for three fixed pairs; a
  bake-off row of a page in a script with no word spaces carries chrF where its WER is absent. *Tests (to write):*
  `test_chrf.py`.
- `training.eval.every-figure-has-its-range` — **[GAP]** (#5441, #5692, #8124) an error figure is shown with the range
  it would fall in on other pages (a bootstrap over the pages scored, 1,000 draws, the 5th to the 95th percentile)
  and with the lines and pages it rests on, in the three states of rule 4 of "How a score is shown", counted on the
  pages compared by the one function of `training.ab.one-compare`: under 20 corrected lines, no figure
  (`training.eval.no-figure-without-truth`); from 20 lines up to the comparison's minimum (100 lines on 2 pages,
  `source.onboard.bakeoff-minimum`), provisional, naming no winner; at the minimum and above, enough to trust. (This
  line said "fewer than 5 pages or 100 lines" until 2026-12-18; the flow, the engine's two constants and
  `training.ab.works-end-to-end` all use 2 pages, so 2 it is.) Acceptance: a row scored on 120 lines of 4 pages
  carries `cer`, `cer_low`, `cer_high`, `lines`, `pages` and `provisional` false, and the answer's basis reads
  "Scored on 120 lines of 4 pages: enough to trust."; one scored on 40 lines of 1 page carries `provisional` true,
  the basis "Scored on 40 lines of 1 page: too few to trust." and the table's sentence "Too few corrected lines to
  call: 40 lines on 1 page. Correct 60 more lines on 1 more page."; one with 12 lines carries no `cer`. *Tests (to
  write):* `test_error_figures_carry_a_range.py`.
- `training.eval.figures-in-plain-words` — **[GAP]** (#5441, #8124; app) every surface that shows a measure shows it
  by rule 2 of "How a score is shown": the plain words ("about 4 wrong characters in 100"), the range in the same
  unit, and the name (CER), the percentage, the policy, the lines, the pages and the date only in its detail.
  Acceptance: one Swift type gives, for a rate of 0.042 with a range of 0.031 to 0.056, "about 4 wrong characters
  in 100 (between 3 and 6)", the cell "about 4 (3 to 6)" and the detail "CER 4.2% (3.1 to 5.6), layout-insensitive,
  119 lines on 4 pages" with its date; for 0.004, "fewer than 1 wrong character in 100"; for no edit, "no wrong
  characters"; for a word rate of 0.09, "about 9 wrong words in 100". The comparison's table, the Models window's
  row and card, the step's row and Teach tab in the Recipes window and the Reader's Inspector take their words and
  their column titles ("Wrong characters in 100", "Wrong words in 100") from that type, and none of them holds a
  percent sign or the letters CER or WER outside a help text or an Inspector's detail. *Tests (to write):*
  `MeasureWordsTests` in fichero/Tests/Unit/general/Models/ (the forms above; a walk of those views' source finds
  no percent format of an error rate outside the type).
- `training.eval.not-read-is-not-100` — **[OK]** (#5531) a candidate that returned no text or too little is
  "not read" with why, one that read too few pages "not measured", and neither sums as 100% error or wins.
  Built: `fichero-server/src/fichero_server/training/evaluation.py` `judge_page`, `measured`,
  `no_winner_why`; tested in `fichero-server/tests/unit/recipes/test_bakeoff_not_read.py`. *Built (#6822, #6824):* each row also carries `page_cer`, `matched_cer`, and `answers_asked`/`answers_unreadable`; an answer more than three times the reference runs on and is not read.
- `training.eval.layout-overlap` — **[GAP]** (#5525) a layout model is scored by mAP50 and per-kind
  precision and recall at IoU 0.5 against corrected regions on held-out pages, by Ultralytics' own
  validation, never a scorer of ours (`prep.yolo.fine-tune-from-corrected-regions`).
- `training.eval.lines-found` — **[GAP]** (#5441, #5240) a line finder is scored on held-out pages against the
  person's corrected lines: precision and recall of lines at a stated overlap of their outlines, and the CER of reading
  the lines it found with the step's reader against the checked text, so a finder that splits or merges lines shows in
  both. *Test (to write):* test_lines_found_score.py (a finder that merges two lines loses recall and CER).
- `training.eval.names-precision-recall` — **[PARTIAL]** (#5545, #5536) a names model is scored by precision,
  recall and F1 per kind of name against confirmed mentions on held-out pages. The scorer is ONE function, defined in
  `kg.teach.names-scorer` (start, end and kind all match; the overlap figures beside; a kind with fewer than 20 checked
  mentions is not judged), with its error table (`kg.teach.names-error-table`); statements and links are scored by
  `kg.teach.statements-set-and-scorer` and `kg.teach.linking-set-and-scorer`.
  Built: the spaCy names trainer's held-out score on landing is `knowledge/names_scorer.score_names` (`spacy_names_local._held_out`), tested by fichero-server/tests/unit/training/test_names_landing_score.py. Not built: the same score at the bake-off and for any other names candidate.
- `training.eval.fields-exact-and-cer` — **[GAP]** (#5545) a structured-fields model is scored by exact
  match per field and the CER of each field's text.
- `training.eval.boundaries` — **[GAP]** (#5550) a document-finding model is scored by boundary precision
  and recall against accepted boundaries, and its kinds by accuracy.
- `training.eval.per-facet` — **[GAP]** (#5441, #5538) scores are kept per hand, period, script, page kind
  and sub-folder where the project records them, and the table can be cut by any of them.

### Error testing

- `training.errors.confusions` — **[GAP]** (#5441) every evaluation keeps per-character substitution,
  insertion and deletion counts, and shows the top pairs (what was read as what).
- `training.errors.distributions` — **[GAP]** (#5441) CER per line and per page is kept and shown as a
  histogram beside the mean.
- `training.errors.worst-lines` — **[GAP]** (#5441, #8124; engine + app) each scored candidate keeps its ten lines
  with the most edits, worst first, each with its segment, the person's corrected text, the reading and the edits
  that turn one into the other; the app shows them by rule 3 of "How a score is shown": the line's picture, the
  corrected text and the reading one above the other, aligned, every differing character marked in both and never
  by colour alone; opening one goes to the line where it is corrected. A candidate with no corrected text has no
  worst lines. Acceptance: a comparison on 120 corrected lines returns ten lines a scored reader, ordered by edits,
  and a reading "tbe" against "the" marks the second character in both texts; a comparison with no corrected line
  returns none and the view's title is "Lines the readers disagree on". *Tests (to write):* a case in
  `test_one_compare_with_and_without_truth.py`; `WorstLinesTests` in fichero/Tests/Unit/general/Models/.
- `training.errors.failure-modes` — **[GAP]** (#5522, #5441) hallucinated text, repetition loops,
  truncation, skipped lines and wrong reading order are each detected by a stated rule and flagged on the
  line or page; counts per candidate are on the table.
- `training.regression.gold-set` — **[GAP]** (#5538) a project has a gold set of person-checked pages the
  person marks; every new model of a kind is scored on it before it can be chosen, and one worse than the
  current choice by more than the noise band is shown as worse and not proposed.
- `training.regression.noise-band-one-number` — **[PARTIAL]** (#4951, #5531) the project has one noise
  band per model kind, measured from its own held-out pages (ruled 2026-10-10) and kept with how it was
  measured (0.5 CER points stands in, labelled, until then), used by the bake-off's bands, the reasons A/B and
  regression, and shown on every table; built as two constants (bake-off one point; reasons A/B 0.005)
  and a request field on the reasons A/B.

### A/B testing (the bake-off)

- `training.ab.candidates-every-kind` — **[PARTIAL]** (#5533, #5442) the candidates are installed models,
  catalogue models (named, not scored, until fetched), trained models, provider models, a student and its
  teacher, for the step's kind, from any place; built: the top three Kraken readers by rule, Tesseract for
  print, out-of-the-box readers on this Mac, local MLX vision models; a remote provider is refused in words.
- `training.ab.same-pages-one-scorer` — **[OK]** (#4951) every candidate reads the same held-out pages and
  is scored by the one scorer under the same policy. Built:
  `fichero-server/src/fichero_server/recipes/bakeoff.py`; tested in
  `fichero-server/tests/unit/recipes/test_bakeoff_readers.py`.
- `training.ab.cost-and-time-beside` — **[PARTIAL]** (#4951, #5582, #8124) each row shows cost per page and time
  per page beside accuracy, each marked measured or estimated with its basis, in the words of rule 5 of "How a
  score is shown" ("12 s a page"; "No cost", "$0.02 a page" or "about $4 for 1,000 pages"); built: `cost_usd` with basis
  and pages an hour measured on this Mac; a remote place's time and price per page are not. Not built: the app's
  row shows the time and the cost of the whole sample, not of a page (`BakeoffStore.time`, the column "Cost for
  all pages").
- `training.ab.fixed-order` — **[OK]** (#4951) the table is ranked in the fixed order: accuracy in bands
  from the best, then local, cheaper, faster, lower carbon, trainable, smaller, card id. Built:
  `fichero-server/src/fichero_server/recipes/bakeoff.py` `_rank`; tested in
  `fichero-server/tests/unit/recipes/test_bakeoff_readers.py` (`test_the_table_is_ranked_by_the_fixed_order`).
- `training.ab.use-this-audited` — **[OK]** (#4950) Use this writes one audited, undoable override for the
  project or one folder, with the reason in words, replacing an earlier one for the same step and scope.
  Built: `bakeoff.use_this` through `project.save_setup`; tested in
  `fichero-server/tests/unit/recipes/test_bakeoff_readers.py`
  (`test_use_this_writes_an_audited_override_for_the_chosen_scope`).
- `training.ab.kept-and-readable` — **[OK]** (#4950) the comparison is kept with its pages, candidates and
  figures, listed and readable later. Built: `recipe/bakeoffs/<id>.yaml`,
  `GET /api/recipes/project/bakeoffs`; tested in `fichero-server/tests/unit/recipes/test_bakeoff_readers.py`
  (`test_the_comparison_is_kept_and_readable_later`).
- `training.ab.sole-candidate-no-winner` — **[OK]** (#5531) a sole measured candidate gets no winner and
  the sentence says why. Built: `no_winner_why`; tested in
  `fichero-server/tests/unit/recipes/test_bakeoff_not_read.py`
  (`test_a_sole_measured_reader_gets_no_winner_and_the_sentence_says_why`).
- `training.ab.beats-current-by-noise-band` — **[GAP]** (#4951) a winner must beat the step's current
  choice by more than the noise band on the same pages; within it the current choice stays and the table
  says "too close to call"; today the best measured row is the winner whatever the current choice.
- `training.ab.rerun-when-a-model-lands` — **[GAP]** (#4951, #5439) when a model of a step's kind lands or
  is downloaded, a re-run of the kept comparison against the current choice is offered, from the model's
  node and from the step; it runs by itself only when the person chose automatic training in setup.
- `training.ab.from-anywhere` — **[GAP]** (#5439, #4950) the bake-off runs from a model's node, from a
  recipe step's Inspector and from a folder's Try Another Option…, not only from onboarding
  (`source.try.bakeoff-is-the-same-tool`).
- `training.ab.reasons` — **[PARTIAL]** (#4642) answer-only against reasoning students on the same pages
  and scorer, with seconds a line and errors on uncertain lines beside CER and WER, adopted only beyond
  the band; built in the engine (`distill.reasoning.ab-decides`); not in the one bake-off table nor the app.

- `training.ab.one-compare` — **[BROKEN]** (#5727) there is one comparison of a step's candidates: one start
  route, one kind of job, one kept record and one table, whatever door it was started from. It is there for
  every reading step a recipe can hold, the step that reads a line and the step that reads a page alike. What the pages hold
  decides what it can say, not which tool runs: with enough corrected lines each reader's rows carry error figures;
  with fewer they carry the readings, the agreement between readers and a provisional figure
  (`training.eval.every-figure-has-its-range`), and the answer says how many more corrected lines give a firm one.
  The threshold is counted on the pages compared, by one function. *Today:* rows 1, 2, 3, 6 and 12 of the table
  above. Acceptance: the same request on sample pages with 0, 40 and 120 corrected lines returns the same shape,
  with readings only, then provisional figures and no winner, then figures and a winner; Set Up's stage page and
  the Inspector show the same record. *Tests (to write):*
  `test_one_compare_with_and_without_truth.py`.
- `training.ab.says-who-and-the-cost-first` — **[BROKEN]** (#5727, #5718) before a comparison starts, the person
  is shown every reader that will take part, where it runs and what it costs on these pages, and every one that
  will not, with why and the one action that would let it (Download, Accept the Licence, Allow These Pages to
  Leave); a comparison with a paid reader starts only with the person's yes to the total, and the start route
  refuses (402) without it. The person can untick a reader, add one by name and choose the pages. *Today:* rows 7
  and 8. Acceptance: on a project that allows the cloud, `POST /api/recipes/project/bakeoffs` with a cloud reader
  and no `cost_ok` answers 402 with the price and starts no job; the sheet's list is the engine's `next_run`.
  *Tests (to write):* `test_bakeoff_asks_before_a_paid_reader.py`;
  `CompareSheetTests` in fichero/Tests/Unit/general/Models/.
- `training.ab.engine-stays-answering` — **[BROKEN]** (#5779, #5727) listing, starting and reading a comparison
  never hold the engine's event loop: the three routes do their work on a worker thread as the stage Try's does,
  the count of corrected lines reads the lines' rows and exports no page, and one listing counts once. Acceptance:
  with 300 corrected pages, `GET /api/recipes/project/bakeoffs` answers in under 500 ms and a `GET /api/health`
  sent during it answers in under 100 ms; Apple Vision is listed as a reader as soon as the engine is up. *Today:*
  row 13. *Tests (to write):* `test_bakeoff_routes_leave_the_loop.py`;
  a case in `fichero-server/tests/perf/` for the 300 pages.
- `training.ab.offered-on-the-step` — **[BROKEN]** (#5727, #6048, #6051) outside Set Up, a step with two or more
  candidates always shows the comparison's one line: Compare Readers… when it can run; when the pages hold too few
  corrected lines, the same button with the sentence of what it will show ("readings side by side; an error rate
  after 60 more corrected lines on 1 more page") and Correct Lines…, which opens the unsure lines of the sample
  pages in the Reader. With no line corrected yet, the sentence says what a corrected line is. In Set Up the stage
  page's Compare on These Pages is the same comparison (the owner's ruling of #6016 stands: no second block in
  onboarding). *Today:* rows 4 and 5. Acceptance: a project with 40 corrected lines shows the button and the
  sentence in the Inspector; pressing it shows readings side by side. *Tests (to write):*
  `CompareOfferedOnTheStepTests` in fichero/Tests/Unit/general/Models/.
- `training.ab.result-names-the-winner` — **[BROKEN]** (#5727, #5922, #8124) the table is headed by the engine's one
  sentence, in one of the five forms of rule 1 of "How a score is shown" (a winner, equals with the cheaper named,
  too close to the reader in use, too few lines, no winner with why); the winning row is marked; each row's
  figures are the measures of "Evaluation" in their plain words (rule 2); and a row opens its readings beside the
  page and its worst lines (rule 3). Use This is rule 6: on every row that read the pages, one press, the line
  with Undo, the row reading In Use, the step naming the reader and why. Use This on the line finders is offered
  wherever the engine accepts it, and Use This for one folder is offered when the comparison was started on a
  folder (a run applies a folder's reader, `source.recipe.per-folder`). *Today:* rows 9 and 15, and rows 1, 6 and
  11 of "What a historian meets on the scoring screens today".
  Acceptance: a finished comparison with a winner shows its sentence, naming the reader, its figure in words, the
  lines and the pages, and a mark on that row; the engine's answer for two readers inside the noise band is the
  equals form and names the faster; the app refuses Use This only where the engine's answer says so, with that
  reason as the button's help; after Use This the row reads In Use, the line names the step and the reader with
  Undo, and Undo gives the earlier reader back; no button in the compare views is titled Use This One, and the one
  that takes a line's reading is titled Use This Reading. *Tests (to write):* `CompareResultTests` in
  fichero/Tests/Unit/general/Models/; a case for the five forms in `test_one_compare_with_and_without_truth.py`.
- `training.eval.compare-views-show-the-figures` — **[BROKEN]** (#5900, #5665; app) the views that put readings
  side by side show the figures the engine sends with them: each candidate's error rate, seconds and cost in the
  compare-readers view, and each reader's error against the person's corrections in the view of where the readers
  disagree. *Today:* the compare view reads only whether a candidate was not measured
  (`fichero/fichero/Models/CompareViewModel.swift:136`), and the disagreement model drops the engine's
  `against_corrected` (`fichero/fichero/Models/ReadingDisagreement.swift:59-63`). The route that scores one pass
  against another has no caller in the app and calls its figure an error whenever a free-text field is filled
  (`fichero-server/src/fichero_server/api/routes/document/compare_readings.py:88-129`). Acceptance: with a
  corrected page, the compare view's column head for each reader carries its wrong characters in 100 (rule 2 of
  "How a score is shown") and the person's corrected text is a column of its own, first; with none it carries the
  agreement and no error; a line that differs marks the characters that differ, not only the line; Wipe shows each
  reader's own text on its side of the handle and never one text joined from two (rows 5 and 7 of "What a
  historian meets on the scoring screens today", #8124). *Tests (to write):* `CompareViewFiguresTests` in
  fichero/Tests/Unit/general/Models/.
- `training.ab.waiting-says-why` — **[BROKEN]** (#8124; engine + app) rule 7 of "How a score is shown": every wait
  on the way to a score has a sentence naming what is waited for, with Stop or Cancel beside it, and no spinner or
  bar is drawn without one. The engine's answer for a comparison that is not done carries its phase and the reason
  it waits (listing the readers, queued behind N jobs, waiting for memory with the need and what is free,
  downloading with the bytes, reading page N of M with the reader's name, scoring), as a training run's row does
  (`training.run.one-row-in-activity`); the app draws that sentence and, when it has not changed for 10 seconds,
  since when. *Today:* rows 4 and 12 of "What a historian meets on the scoring screens today". Acceptance: a
  comparison held by the scheduler answers "Waiting behind 1 other job"; one reading its third page of five
  answers "Reading page 3 of 5 with" and the reader's name; the compare view before the engine's answer shows
  "Asking which readers can take part…" and Cancel; a walk of the compare views' source finds no `ProgressView`
  without a label. *Tests (to write):* a case in `test_one_compare_with_and_without_truth.py`;
  `CompareWaitingTests` in fichero/Tests/Unit/general/Models/.
- `training.eval.no-figure-without-truth` — **[BROKEN]** (#8124; engine + app) rule 8 of "How a score is shown": with
  fewer than 20 corrected lines on the pages compared, no error figure is computed or drawn, and where it would
  stand the engine's sentence stands, with Correct Lines…: "No corrected lines yet. Correct 20 lines to score." or
  "12 corrected lines. Correct 8 more to score." Never a dash, a zero, an empty cell or a percentage. The readings
  and the agreement between readers are still shown, the agreement named as agreement. 20 is one named constant of
  the engine beside the comparison's minimum (`source.onboard.bakeoff-minimum`). *Today:* rows 1, 3 and 8 of "What
  a historian meets on the scoring screens today". Acceptance: a comparison on pages with no corrected line
  returns no `cer` on any row and the first sentence above; with 12 corrected lines, the second; the table and the
  step's Score cell (`training-window.recipe.pane`) show that sentence or its short form "Not scored", with the
  sentence as help, and no dash; a model's row keeps a figure measured elsewhere, said as from elsewhere, or Not
  Measured with that sentence as help (`models.row.shows-what-was-measured`). *Tests (to write):* a case
  in `test_one_compare_with_and_without_truth.py`; `MeasureWordsTests` in fichero/Tests/Unit/general/Models/.
- `training.ab.works-end-to-end` — **[GAP]** (#5727) the acceptance of the whole flow, run as a person runs it.
  **Engine, with real readers:** on the open test corpus's project (four pages with 120 corrected lines), through
  the running engine's own scheduler, with a Kraken reader and Apple Vision installed on the runner Mac: the plan
  names both, the job runs to done, both rows are measured with CER, WER, seconds and memory, a winner is named,
  Use This sets the step, and a Start of the recipe on a fifth page reads it with that reader (the reading's
  provenance names it). **App:** a UI test on a seeded library presses Compare Readers… on the reading step in the
  Inspector, sees the sheet list two readers at no cost, presses Compare, sees the job in Activity, then the table
  with its sentence and the marked row, presses Use This, and sees the step name the new reader; ⌘Z gives the old
  one back. **Below the threshold:** the same UI test on a library with 40 corrected lines sees readings side by
  side and the sentence that says how many more lines give an error rate. It runs nightly on a runner Mac with a
  screen, not in the fast tier. *Tests (to write):* `test_bakeoff_real_readers_e2e.py`;
  `CompareReadersUITests` in fichero/Tests/UI/mac/. This line takes over what `source.try.compare-in-setup-works`
  left open (the live failure never reproduced).
- `training.ab.language-model-on-and-off` — **[GAP]** (#9668; owner 2027-01-02) a reader that can decode with a language model is compared with it and without it as two rows of the one comparison, on the same held-out checked lines, and the step takes the language model only when its row wins by more than the noise band. The comparison accepts a candidate that reads as a remote job (`readers.remote.comparison-scores-a-remote-reader`), because PyLaia reads nowhere else. No second scorer, no second comparison. *Test to add:* `test_pylaia_language_model_9668.py` in fichero-server/tests/unit/training/ (two rows for one reader, with and without; the choice follows the band).

## Test matrix

| Leg | This surface? | Pins | File |
| --- | --- | --- | --- |
| Backend (pytest) | y | one scorer, policies, not-read, fixed order, Use this, kept, no sole winner | `fichero-server/tests/unit/recipes/test_bakeoff_readers.py`, `fichero-server/tests/unit/recipes/test_bakeoff_not_read.py`, `fichero-server/tests/unit/training/test_evaluation_job.py`, `fichero-server/tests/unit/workflows/test_transcription_accuracy.py` |
| Backend (pytest) | y | held-out never sent, consent, stop at every phase, resume without repeating an epoch, restricted stays unreleasable | `fichero-server/tests/unit/training/test_training_job.py`, `fichero-server/tests/unit/jobs/test_training_on_this_mac.py`, `fichero-server/tests/unit/training/test_models_live_in_the_project.py` |
| Backend (pytest), to write | y | WER beside CER; noise band one number; beats-current rule; confusions, distributions, worst lines, failure modes; gold set; hold-out picked; layout, names, fields and boundary scorers | `fichero-server/tests/unit/training/` (new, named for the behaviour) |
| App (Swift Testing) | y | the sheet from the plan; place table greyed with why; Activity phases; the node's buttons | `fichero/Tests/Unit/general/Models/` (new beside `BakeoffStoreTests.swift`, `TrainedModelsStoreTests.swift`) |
| Named machine | y | a tiny Kraken set trains on this Mac and on Hugging Face and lands with the same card shape; a YOLO fine-tune on corrected regions; a Core ML conversion scored against its original | the maintainer's run; recorded on the recipe (`compute.tune.proven-on-huggingface-first`) |
| MCP / CLI | y | start, status, bake-off, Use this, evaluation, through the generated tools | `fichero-mcp/tests/` |

## Decisions

- 2026-12-18 owner: Owner 2026-12-18 (master plan 0.2): every step that runs a model gets a specialised local model, entities and modernization first; the work order is the plan's 4.7 (the privacy fix for Hugging Face Jobs uploads, a measure for every step, the loop as a recipe step, students step by step, beat Kraken), and an item may start before the phase for a step whose measure exists. (moved from the old roadmap data, §phase-4 student, #8514)
- 2026-12-19 owner: Owner answered 2026-12-19 (plan 0.2): every step gets a specialised model, none tied to a release, worked in the order of the plan's 4.7.1; one milestone per step that runs a model, `student-<job id>` (recipes/jobs.py), none yet on GitHub or in the build order (the GitHub Project's milestones; snapshot `milestones.txt`). (moved from the old roadmap data, §phase-4 student, #8514)
- 2026-12-19 owner: Planned student-* order (entities and statements first, then the steps whose measure is computed, then by how often the step runs): student-find-names-tag-words (Names / Entities; the measure's first failing case is #8183), student-find-statements (#8183), student-read-a-line, student-read-a-page, student-find-regions, student-find-lines, student-make-a-vector, student-correct, student-translate-transliterate-normalise, student-check, student-tie-text-to-lines, student-find-the-script, student-refine-shapes, student-describe-for-the-catalogue, student-split-into-entries, student-extract-to-a-table, student-find-a-tables-cells, student-transcribe-speech, student-find-signs, student-identify-signs, student-trace-a-drawing. (moved from the old roadmap data, §phase-4 student, #8514)

## Open questions (each with a recommendation)

1. **Ruled 2026-10-10: measured per project** (in each model kind's unit). Was: **One noise band or one per kind?** CER points fit readers; layout and names use precision and
   recall. *Recommend:* one band per project expressed in the kind's unit (0.5 CER points for
   readers; 1 point of F1 or mAP50 for the rest, to be measured), one setting, one sentence.
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: Fichero picks and shows, the person may swap, the pick is recorded on the card. **Who picks the held-out pages?** Fichero's stratified pick against the person's own choice.
   *Recommend:* Fichero picks and shows; the person may swap; the pick is recorded on the card so a
   later comparison uses the same pages.
3. **Ruled 2026-10-10: Models.** Was: **Models or Training as the sidebar node's name?** The maintainer corrected 2026-10-04 that
   models do not generally live in the sidebar, and the wireframe says "under the project's Models".
   *Recommend:* keep one node, named Models, holding the project's trained models and their bases;
   downloaded models stay in Settings.
4. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: text fine-tuning only until confirmed, and the row says so. **Which providers' fine-tuning accepts images?** TO CONFIRM. *Recommend:* offer text fine-tuning
   only until confirmed; the row says so.
5. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: a target of kind `mac` in the one list. **Other Macs as a place.** Over Tailscale to the person's own Macs, when idle or on power.
   *Recommend:* treat a Mac as a target of kind `mac` in the one list
   (`compute.target.one-list`), reached by the same engine over the tailnet, with the
   `activity.throttle.power-heat-memory` rules on that Mac; file the issue.
6. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: YOLO first (#5556), Kraken when measured. **Core ML conversion of Kraken.** Whether Kraken's reader converts cleanly is to be measured.
   *Recommend:* YOLO first (#5556), Kraken when measured.
7. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **Should the base's error rate run before Train by itself?** It costs an evaluation run.
   *Recommend:* yes on this Mac for Kraken (seconds); a Measure button for vision models.

## Requests to other specs (for the manager to route; nothing edited there from here)

- `ai/local-runtimes.md`: `runtime.yolo.none-yet` is stale since the `find-regions` step runs YOLO
  (`fichero-server/src/fichero_server/recipes/regions.py`, #5525); retag.
- `source/image-preparation.md`: `prep.yolo.regions-card` is at least PARTIAL for the same reason;
  `prep.yolo.fine-tune-from-corrected-regions` should point here for its scoring
  (`training.eval.layout-overlap`).
- `compute/distillation.md`: `distill.eval.cer-variants` should point to `training.eval.policies-named`
  for the two proposed policies and to `training.eval.wer-beside-cer`; the bake-off lines
  (`source.onboard.bakeoff*`) gain the beats-current rule (`training.ab.beats-current-by-noise-band`).
- `compute/jobs-and-fine-tuning.md`: `compute.tune.yolo-layout` says "on this Mac first (16 GB)";
  `compute.tune.local-mlx-shown-never-default` rules nothing trains on this Mac by default. Align
  the YOLO line with the ruling (offered, never default).
- `compute/targets-and-connection.md`: add a Mac as a target kind (`training.place.other-macs`).
- `source/models-chains-and-projects.md`: `source.model.node-actions` points here for the four buttons;
  the node is named Models (open question 3, ruled 2026-10-10).
- `ui/activity-pane.md`: a training row's phases in words
  (`training.run.one-row-in-activity`).

## Contradictions with existing specs (noted here; resolved 2026-11-19 where it says so)

- **Resolved 2026-11-19 in `compute/distillation.md`:** one gate (`distill.gate.one-rule`) replaces the three adoption
  rules (the bar, the band, must-beat); the band is the project's (`training.regression.noise-band-one-number`), with
  no figure written elsewhere; YOLO on this Mac is offered, never the default (`compute.tune.yolo-layout`, now PARTIAL);
  the floor Mac is 8 GB.

- **Noise band.** The ruling is 0.5 CER points; `recipes/bakeoff.py` bands by one point
  (`source.onboard.bakeoff-random-sample` says "within one CER point"); `reasons_ab.py` uses 0.005.
  This spec asks for one number (`training.regression.noise-band-one-number`).
- **Sidebar node.** Resolved 2026-10-10: the node is Models in the app and in
  `source.model.node-in-sidebar` (open question 3).
- **YOLO on this Mac.** `compute.tune.yolo-layout` ("on this Mac first") against the 2026-10-04 ruling
  that nothing trains on this Mac by default.
- **YOLO exists.** `runtime.yolo.none-yet` [GAP] against the built `find-regions` step.
- **Held-out pages.** `distill.eval.held-out-checked-pages` has the person name them; the wireframe has
  Fichero pick them across the folder (`training.set.held-out-picked-across-folder`).

## Issues to file

1. Train a Model… sheet: proposals from the folder's corrections, hold-out picked across the folder,
   the base's error rate before Train, the place table, cost before Train, the Not for release badge
   (`training.propose.*`, `training.set.held-out-picked-across-folder`, `training.place.compared`,
   `training.place.cost-before-train`) — or widen #5440.
2. Error testing: confusions, distributions, worst lines with pictures, per-facet scores, failure-mode
   rules (`training.errors.*`, `training.eval.per-facet`) — or widen #5441.
3. One noise band per project, the beats-current rule, re-run when a model lands, the bake-off from
   anywhere (`training.regression.noise-band-one-number`, `training.ab.beats-current-by-noise-band`,
   `training.ab.rerun-when-a-model-lands`, `training.ab.from-anywhere`) — or widen #4951.
4. A gold regression set per project (`training.regression.gold-set`) — or widen #5538.
5. Other Macs over Tailscale as training and reading places (`training.place.other-macs`).
6. A provider's hosted fine-tuning as a place and a card whose weights stay there
   (`training.place.provider-fine-tune`, `training.flow.provider-model-stays-there`).
7. WER in the evaluation job, the bake-off and the card; the `graphemic` and `expanded` policies
   (`training.eval.wer-beside-cer`, `training.eval.policies-named`) — or widen #5545 and #5441.
8. Scorers for fields and document boundaries (`training.eval.fields-exact-and-cer`,
   `training.eval.boundaries`).
