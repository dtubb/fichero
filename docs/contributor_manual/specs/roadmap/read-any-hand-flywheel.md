# Read any hand: the flywheel that ties readers, review, teachers, students, ground truth and the nightly harness into one loop — Umbrella Engineering Spec (#8302)

> Milestone: read-any-hand
> Manual: TBD — a "How Fichero gets better at a hand" section: what the agreement and review preset does, what the
> flagged sample is and how to check it, how a hand's reader is chosen and why, and what a run costs before and after
> Spec: this file is the umbrella. `source-model/hands.md` (#8276) owns finding the hands and the evidence per hand;
> `source/read-any-hand.md` owns teaching a reader for a hand; `compute/correct-measure-distil.md` owns the shared
> contract correct, measure, distil; `compute/distillation.md` and `compute/training-and-evaluation.md` own training and
> its scores; `compute/recipe-steps-at-scale.md` owns running a recipe's steps at scale; `reading/hallucination-trust.md`
> (#8305) owns the trust record and the warnings; `harness/usage-harness.md` (#8302) and `harness/stress-corpus.md`
> (#8300) own the nightly users and the pages; `compute/model-quality-loop.md` (#8125) owns the search over models.
> Three specs named in the owner's direction are not in the tree yet and are written here as plain names:
> agree-review-recipe, review-prompt-generic and language-per-folder. This file adds no second hand record, reading,
> teacher, scorer, runner, corpus or report. It orders the pieces, names what each hands the next, and cuts the work
> into small builder steps.

> **Status: DRAFT — written 2026-12-20 by the manager's order of that day (#8302, #8305, #8276, #8293), for the
> manager's approval; Codex and agy review it.** Tags: [OK] built and tested by name · [PARTIAL] exists, not wired or
> not complete · [GAP] not built. Paths of files this spec proposes are written as plain text, never as code paths,
> until they exist. Every behaviour below is [GAP] here; the spec that owns it tags it [OK] or [PARTIAL] where it is.

## Intent

The owner, 2026-12-20: "this is clearly how to proceed. This is all a spec to work on. It has implications for recipes,
for running, for the harness for working in Fichero. Maybe fine-tuning MLX models will work better than Kraken, and
maybe their combination."

What the person and the builder observe when this is done:

1. For each hand of a project, Fichero reads with more than one reader, shows where they disagree, has a measured
   reviewer settle the lines where they disagree, and puts a sample of those lines in front of a person to check.
2. What the readers, the reviewer and the person agreed on is a teacher set. Students (Kraken, a small vision-language
   model, or a combination) are trained on it, and checked on pages held out and checked by a person.
3. Every stage is scored against that ground truth, so the person sees which reader, review and student is best for
   this hand, and what it costs in money, time and memory.
4. The winner becomes the default for that script and hand: on the model's card and in the recipe's defaults.
5. The same loop runs every night on the stress corpus across scripts, so a regression or a better recipe shows up
   without anyone asking.

## What exists (read 2026-12-20 from the specs; each owner file has the line-by-line state)

- Hands, their evidence and the route to a reader: `source-model/hands.md` (draft).
- Teaching a reader, measuring it blind, switching to it: `source/read-any-hand.md`; the shared contract and the
  distillation targets: `compute/correct-measure-distil.md`, `compute/distillation.md`.
- A recipe's steps run as batches, in the cloud's batch API, on Hugging Face Jobs: `compute/recipe-steps-at-scale.md`.
- The trust record and the warnings on a model-written reading: `reading/hallucination-trust.md` (draft).
- The nightly users and the corpus with truth: `harness/usage-harness.md`, `harness/stress-corpus.md` (drafts).

This spec adds the order between them and the comparison of students (section 4). It writes no engine code of its own.

## 1. The loop, per hand

The loop runs once per hand (`source-model/hands.md`: a hand is one script and one scribe's way of writing, found by
clustering and edited by the person). One pass is nine stages. Each stage is its own recipe pass (section 2) and writes
its result as a record that names the stage, the hand, the model and the date.

| # | Stage | Takes | Gives | Owner |
|---|---|---|---|---|
| 1 | Read | the hand's line pictures | one reading per reader (two or more readers) | recipes |
| 2 | Agree | the readings | per-line agreement: a score and the disputed words | agree-review-recipe |
| 3 | Review | the low-agreement lines, with the readings and the picture | one reviewed reading per line, from a reviewer whose accuracy on this hand was measured | review-prompt-generic |
| 4 | Check | a sample of the lines the review flagged | lines a person accepted or corrected | `reading/hallucination-trust.md`, review state |
| 5 | Teacher set | agreed lines, reviewed lines, checked lines | the teacher set: the agreed and reviewed reading per line, with where each came from | `compute/correct-measure-distil.md` |
| 6 | Students | the teacher set | one or more trained students (section 4) | `compute/distillation.md` |
| 7 | Score | held-out pages whose ground truth a person checked | CER and speed, memory and cost, per stage and per hand | `compute/training-and-evaluation.md` |
| 8 | Update | the scores | the model cards and the recipe defaults for the hand | `compute/model-quality-loop.md`, cards (#8293) |
| 9 | Route | the hand and the cards | the reader (or the reader plus reviewer) the hand's next page uses | `source-model/hands.md` route |

Rules that hold at every stage:

- **Ground truth is never in the teacher set.** The held-out pages are chosen before stage 5 and are not read by stage
  3 or 6. The score at stage 7 is the only number a card may show as accuracy.
- **A person's line outranks a model's.** A checked or corrected line replaces the agreed or reviewed one in the teacher
  set and is marked as a person's.
- **A reviewer may make a line worse.** Stage 3 records, per hand, how many reviewed lines are worse than the agreed
  reading on the checked sample. A reviewer with a rate above its stated ceiling is not used for that hand (evidence,
  section 6: one reviewer made 6 of 26 lines worse).
- **Cost is proportional to hands, not pages.** Stages 3, 4, 6 and 7 work on a sample per hand (section 3); only stages 1
  and 9 touch every page.

Behaviours:

- `flywheel.loop.nine-stages-per-hand` [GAP] (#8302) — a hand shows the stage it is at and each finished stage's record.
- `flywheel.loop.ground-truth-held-out` [GAP] (#8302) — no held-out line is in a teacher set, a prompt example or a review.
- `flywheel.loop.person-line-outranks` [GAP] (#8302) — a person's check replaces the model's line in the teacher set.
- `flywheel.loop.reviewer-worse-rate` [GAP] (#8302) — the share of reviewed lines worse than the agreed reading is recorded per
  hand and reviewer, and a reviewer above its ceiling is not offered for that hand.

## 2. Recipes

The loop is a recipe, not a new engine. What it needs from the recipe system:

- **A preset, "Read with agreement and review"** (agree-review-recipe): readers, the agreement step, the review step on
  low-agreement lines, the flagged sample for a person. The person can change any step; the preset is a starting recipe.
- **A review prompt written from the source model** (review-prompt-generic): the prompt for stage 3 is built from what
  the source model says about the page (language, script, hand, period, the readings, the dispute), not written per
  language by hand.
- **Language, script and hand at every level** (language-per-folder, `source-model/hands.md`): a folder, a source, a
  page and a line can each say its language, script and hand, and a recipe step picks its reader and prompt from the
  nearest one that does.
- **Every stage is its own pass** (#8304): reading, agreement, review, sample and training are separate passes with their
  own records, so one can be run again, scored or replaced alone, and a failed one is named (section 3).
- **A trust record and warnings** (#8305): a line a model wrote that is not on the page carries the record, and the
  warnings follow it into names, statements, search and exports. The review stage writes the record's check.

Behaviours:

- `flywheel.recipe.agree-review-preset` [GAP] (#8302) — the preset exists, runs on a hand and gives stages 1 to 4 of the loop.
- `flywheel.recipe.review-prompt-from-source-model` [GAP] (#8302) — the review prompt is built from the source model's facts for
  the page, and the run records the prompt it used.
- `flywheel.recipe.language-script-hand-nearest` [GAP] (#8302) — a step takes language, script and hand from the nearest level
  that states them; no step carries a language of its own that a level above contradicts.
- `flywheel.recipe.every-stage-its-own-pass` [GAP] (#8302) — each stage is a pass with its own record, run again without the
  others.
- `flywheel.recipe.trust-record-written` [GAP] (#8302) — stage 3 and stage 4 write the trust record of `reading/hallucination-trust.md`.

## 3. Running

Where each stage runs is a recipe step's place (`compute/recipe-steps-at-scale.md`, `compute/remote-compute.md`):

| Stage | Cloud API (batch where it exists) | This Mac (Apple silicon, MLX) | Hugging Face Jobs | A runner of the fleet |
|---|---|---|---|---|
| Read | yes: strong readers | yes: Kraken, a small VLM | yes: open readers | yes |
| Agree | no model: runs where the data is | yes | no | yes |
| Review | yes: the strong reviewers | yes: a small VLM | yes | yes |
| Students: train | fine-tuning where the provider allows | yes: Kraken, LoRA on MLX | yes: LoRA and Kraken | yes |
| Score | no model for CER; yes for a judge | yes | yes | yes |

Rules:

- **Cost and time are shown before and after.** Before a run: pages, lines, the stage, the place, the estimated money
  and time, from the card's measured speed and price. After: the same, measured. The two sit side by side so an estimate
  that was wrong is seen. (The cloud spend cap and its consent are `compute/recipe-steps-at-scale.md`'s.)
- **A failure is named, never silent.** A reader that fails on its environment (the Hugging Face open readers did, #8290),
  a provider that refused or invented text outside the script (#8297), a step that timed out: each is a named failure on
  the pass, with the line count affected, and the stage continues on the lines that did not fail. A reader that failed
  every line is not scored as 100% CER; it is "did not run".
- **Per-hand sampling.** Stage 3 reviews the low-agreement lines of a hand, capped at a sample size per hand; stage 4
  shows a fixed-size flagged sample per hand; stages 6 and 7 train and score on a sample per hand with a floor (too few
  lines is "not enough to say"). The sample is chosen by the hands spec's rule (centre, edge, several pages) and repeats
  from a seed.

Behaviours:

- `flywheel.run.cost-time-before-and-after` [GAP] (#8302) — a run shows estimated and measured money and time per stage.
- `flywheel.run.failure-named-with-count` [GAP] (#8302) — a failed reader, provider or step is named with the lines it touched;
  a reader that did not run has no CER.
- `flywheel.run.per-hand-sample-with-floor` [GAP] (#8302) — cost grows with hands: a run on twice the pages of the same hands
  costs the same for stages 3 to 7.
- `flywheel.run.place-per-stage` [GAP] (#8302) — each stage can be placed on the cloud, this Mac, Hugging Face Jobs or a runner;
  the chooser says what a place cannot do.

## 4. Students: training and distillation

The question the owner asks: do fine-tuned MLX models beat Kraken, and does a combination beat both? The answer is
measured, not assumed. All candidates train on the same teacher sets and are scored on the same held-out ground truth
(stage 7).

**Candidates.**

- (a) **Kraken, fine-tuned per script.** The built path (`compute/training-and-evaluation.md`).
- (b) **A small vision-language model, fine-tuned with LoRA**, a Qwen-VL class model of 2 to 4 billion parameters:
  locally on Apple silicon with MLX, and on Hugging Face Jobs.
- (c) **Combinations:**
  1. Kraken for line finding and a fast first read; the VLM as reviewer and corrector of the low-confidence lines.
  2. The VLM reading Kraken's line crops (the segmentation is Kraken's, the reading is the VLM's).
  3. Kraken's per-line confidence routes lines to the VLM: confident lines stay, the rest go.
  4. Ensembles with agreement: Kraken, the VLM and a cloud reader read, stage 2 agrees, stage 3 reviews.

**Distillation targets.** The target is the agreed and reviewed reading (stage 5), not any one model's output, so a
student does not learn one teacher's mistakes. A line with no agreement and no review is not a target.

**The other lever.** Fine-tuning a strong cloud reader where its provider allows it, and tuning the prompt and the
recipe (the number of review passes, the crop, lines or pages), are measured against the same ground truth and are
candidates for the default beside the students.

**What is measured, for each candidate, per script and per hand:**

| Measure | How |
|---|---|
| CER and WER | on the held-out ground truth of that hand |
| Speed | seconds per page on a stated Mac, cold and warm |
| Memory | peak, on the same Mac |
| Cost | money per 1,000 lines to train and to read, on each place |
| Gain per hand | the difference to the best single reader on that hand, with the variance over repeats |
| Worse lines | lines worse than the agreed reading, for the reviewer candidates |

**Choosing the default.** By evidence, per script and per hand: the default for a hand is the candidate with the lowest
CER whose speed, memory and cost the person's settings allow; where the difference to the next candidate is inside the
variance of the repeats, the cheaper or faster one wins and the card says "no measured difference". No default is chosen
from a sample below the floor. The default is a card field (#8293) with its evidence, never a constant in code.

Behaviours:

- `flywheel.students.same-teacher-same-heldout` [GAP] (#8302) — every candidate for a hand is trained on one teacher set and
  scored on one held-out set; the comparison records both.
- `flywheel.students.kraken-per-script` [GAP] (#8302) — candidate (a) is run by the comparison on a script's teacher set.
- `flywheel.students.vlm-lora-mlx-and-hf` [GAP] (#8302) — candidate (b) trains on this Mac with MLX and on Hugging Face Jobs
  from the same teacher set and gives the same record.
- `flywheel.students.combinations-scored` [GAP] (#8302) — each combination of (c) is a recipe the loop can run and score.
- `flywheel.students.distil-target-is-agreed-reviewed` [GAP] (#8302) — a student's training lines are the stage 5 reading, with
  its source recorded.
- `flywheel.students.measures-recorded` [GAP] (#8302) — CER, speed per page on a Mac, memory, cost and per-hand gain are recorded
  per candidate, with repeats.
- `flywheel.students.default-by-evidence` [GAP] (#8302) — the default for a script or hand is set from the comparison and shows
  its evidence; a tie inside the variance picks the cheaper and says so.

## 5. The harness

`harness/usage-harness.md` runs this loop every night on the stress corpus (`harness/stress-corpus.md`) across scripts:

- For each script and hand of the corpus: stages 1 to 3 and 5 to 7 run; stage 4 uses the corpus's checked ground truth
  in place of a person, and says so.
- Each stage's score goes to the history file of `harness/test-and-benchmark-system.md` and the nightly report.
- A defect (a failed reader, a stage that did not finish, a score worse than last week's by more than the variance, a
  hand with no reader) is filed as an issue with the commands that reproduce it. The usage harness owns filing.
- A winning candidate updates the card and the recipe default through the search of `compute/model-quality-loop.md`,
  with its evidence; a loser is kept as a recorded run.
- **Reproducible.** The pages are a pinned set, the sampling and training take a seed, and a score is the mean and the
  spread of repeats (at least three for anything a card may show). The same night run twice on the same pins gives the
  same pages, the same samples and a score inside the stated spread.
- Public pages only, a cloud spend cap per night, and only keys the owner has given (`harness/usage-harness.md`).

Behaviours:

- `flywheel.harness.nightly-loop-per-script` [GAP] (#8302) — the night runs the loop on each script of the stress corpus.
- `flywheel.harness.scores-in-history` [GAP] (#8302) — each stage's score is a row in the history, per hand and candidate.
- `flywheel.harness.regression-filed` [GAP] (#8302) — a score worse beyond its spread, or a stage that failed, becomes an issue
  with its repro.
- `flywheel.harness.cards-updated-with-evidence` [GAP] (#8302) — a better candidate changes the card and the default and keeps
  the evidence; the old default stays in the history.
- `flywheel.harness.reproducible-pins-seeds-repeats` [GAP] (#8302) — pinned set, seeds, at least three repeats, spread reported.

## 5a. Measure before optimise (owner plan 2026-12-30, #9353)

The loop's scores are measured on the audit sample of `source/read-any-hand.md` section P, never on the lines a
student trained on. This section adds only what the loop itself must show; the sampling, the statistics and the
metrics are owned by that spec and are cited here, not copied.

- `flywheel.measure.confirm-queue-blind` — **[GAP]** (#9353) the confirm queue hides which reader drafted a line and
  rotates the drafts, so a person's check is not steered by the reader's name. *Tests (to write):* test_confirm_queue_blind.py.
- `flywheel.measure.three-thresholds` — **[GAP]** (#9353) the loop has three thresholds, for exploring, reporting and
  promoting a candidate; a promotion needs the confirmation on the sealed report half. *Tests (to write):* test_flywheel_thresholds.py.

## 6. Evidence so far (2026-12-20; public sets, small samples)

These numbers are a reason to build the loop, not a result a card may show: the samples are small and the ground truth
is not yet checked by a person on every set. All are CER on public pages, from the manager's runs of that day.

| Set | Reading | CER |
|---|---|---|
| Arabic, Maghrebi | single readers | 14% to 23% |
| Arabic, Maghrebi | agreement of three readers | 13.5% |
| Arabic, Maghrebi | agreement of three, then review by Fable | 12.5%, 0 lines worse |
| Arabic, Maghrebi | a weak reading, then review by Fable | 23.1% to 14.2% |
| Arabic, Maghrebi | review by Opus | 6 of 26 lines made worse |
| Hebrew | agreement, then review | 17.4% to 16.5% |
| Ottoman | agreement | 14.8% |
| Syriac | agreement | 83.5%: to investigate, either the ground-truth convention or the crops |
| Kraken student from Muharaf, 217 Opus lines | validation accuracy about 0.80 against the teacher | base Muharaf model 49% CER on the test pages; the held-out score is pending |

Also seen: the Hugging Face open readers mostly failed on their environment, not on the writing (#8290); GPT-5.4 nano
invents text outside the Latin script (#8297).

What they suggest, to be tested and not assumed: agreement beats the single readers; a review adds a little on top and
helps a weak reading most; the choice of reviewer matters per hand; a small student can learn a teacher set but its
real score needs held-out ground truth. The Syriac figure blocks a claim for that script until it is explained.

## 7. Steps

Each step is one PR, engine before app, and names its tests. The owning spec's own steps are not repeated: where a step
here says "uses", the owner's step has landed first. Issue numbers are added once filed.

### Stage 1 — The loop in the engine

#### Step 1.1 — The loop's records: a stage record per hand, the held-out rule (#8302)
- Behaviours: `flywheel.loop.nine-stages-per-hand`, `flywheel.loop.ground-truth-held-out`, `flywheel.loop.person-line-outranks`
- Tests: test_stage_record_names_stage_hand_model, test_held_out_line_never_in_teacher_set, test_person_line_replaces_model_line
- Depends on: `source-model/hands.md` Step 1.3
- Size: M

#### Step 1.2 — The agree-and-review preset and the review prompt from the source model (#8302)
- Behaviours: `flywheel.recipe.agree-review-preset`, `flywheel.recipe.review-prompt-from-source-model`, `flywheel.recipe.every-stage-its-own-pass`
- Tests: test_preset_runs_stages_one_to_three, test_review_prompt_built_from_source_model_facts, test_stage_runs_again_alone
- Depends on: 1.1
- Size: M

#### Step 1.3 — Language, script and hand from the nearest level (#8302)
- Behaviours: `flywheel.recipe.language-script-hand-nearest`
- Tests: test_step_takes_nearest_level_language, test_contradicting_level_is_refused
- Depends on: 1.1
- Size: S

#### Step 1.4 — The reviewer's worse-line rate and the trust record (#8302, #8305)
- Behaviours: `flywheel.loop.reviewer-worse-rate`, `flywheel.recipe.trust-record-written`
- Tests: test_worse_rate_recorded_per_hand_and_reviewer, test_reviewer_above_ceiling_not_offered, test_review_writes_trust_record
- Depends on: 1.2, `reading/hallucination-trust.md` record step
- Size: M

#### Step 1.5 — Cost and time before and after, named failures, per-hand sample with a floor (#8302, #8290, #8297)
- Behaviours: `flywheel.run.cost-time-before-and-after`, `flywheel.run.failure-named-with-count`, `flywheel.run.per-hand-sample-with-floor`
- Tests: test_estimate_and_measured_side_by_side, test_failed_reader_has_no_cer, test_cost_flat_when_pages_double_hands_same
- Depends on: 1.2
- Size: M

#### Step 1.6 — Place per stage (#8302)
- Behaviours: `flywheel.run.place-per-stage`
- Tests: test_each_stage_placeable, test_chooser_names_what_a_place_cannot_do
- Depends on: 1.5
- Size: S

#### Step 1.7 — The confirm queue hides the drafter; the three thresholds (#9353)
- Behaviours: `flywheel.measure.confirm-queue-blind`, `flywheel.measure.three-thresholds`
- Tests: test_confirm_queue_blind.py, test_flywheel_thresholds.py
- Size: S
- Files: engine confirm queue and threshold code (new, named by its Tests line)
- Done when: the confirm queue shows no drafter's name, and a candidate is promoted only with its confirmation on the report half.

Engine. Waits for `source/read-any-hand.md` Steps 0.6 and 0.7, which build the audit and the paired statistics this step
reads. Measurement only: it changes no default and promotes nothing.

### Stage 2 — Students and the comparison

#### Step 2.1 — The comparison record and the teacher set from agreed and reviewed lines (#8302)
- Behaviours: `flywheel.students.same-teacher-same-heldout`, `flywheel.students.distil-target-is-agreed-reviewed`, `flywheel.students.measures-recorded`
- Tests: test_candidates_share_teacher_and_heldout, test_teacher_lines_carry_their_source, test_measures_recorded_with_repeats
- Depends on: 1.1, 1.5
- Size: M

#### Step 2.2 — Candidate (a): Kraken per script in the comparison (#8302)
- Behaviours: `flywheel.students.kraken-per-script`
- Tests: test_kraken_candidate_trains_on_script_teacher_set
- Depends on: 2.1
- Size: S

#### Step 2.3 — Candidate (b): a small VLM with LoRA on MLX and on Hugging Face Jobs (#8302)
- Behaviours: `flywheel.students.vlm-lora-mlx-and-hf`
- Tests: test_vlm_lora_trains_from_same_teacher_set, test_mlx_and_hf_give_same_record_shape
- Depends on: 2.1
- Size: L, split before approval into the MLX run and the Hugging Face Jobs run

#### Step 2.4 — Candidate (c): the combinations as recipes (#8302)
- Behaviours: `flywheel.students.combinations-scored`
- Tests: test_kraken_first_vlm_corrects_low_confidence, test_vlm_reads_kraken_crops, test_confidence_routes_lines, test_ensemble_agreement_recipe
- Depends on: 2.2, 2.3, 1.2
- Size: L, split before approval into one step per combination

#### Step 2.5 — The default by evidence per script and hand (#8302, #8293)
- Behaviours: `flywheel.students.default-by-evidence`
- Tests: test_default_is_lowest_cer_within_settings, test_tie_inside_variance_picks_cheaper, test_no_default_below_floor
- Depends on: 2.2, 2.3
- Size: M

### Stage 3 — The harness

#### Step 3.1 — The nightly loop per script and its scores in the history (#8302)
- Behaviours: `flywheel.harness.nightly-loop-per-script`, `flywheel.harness.scores-in-history`, `flywheel.harness.reproducible-pins-seeds-repeats`
- Tests: test_night_runs_each_script, test_scores_are_history_rows, test_same_pins_same_samples_score_in_spread
- Depends on: 1.5, 2.1, `harness/usage-harness.md` night runner
- Size: M

#### Step 3.2 — Regressions filed and cards updated with evidence (#8302)
- Behaviours: `flywheel.harness.regression-filed`, `flywheel.harness.cards-updated-with-evidence`
- Tests: test_worse_beyond_spread_files_issue_with_repro, test_better_candidate_updates_card_keeps_old_default
- Depends on: 3.1, 2.5
- Size: M

### Stage 4 — The app

Each engine piece above has its app half; the app halves ship after their engine step and are listed so none is lost.

#### Step 4.1 — A hand's loop: the stage it is at, the flagged sample to check, the reviewer's worse lines (#8302)
- Behaviours: `flywheel.view.hand-shows-stage-and-flagged-sample`
- Tests: HandLoopViewTests
- Depends on: 1.4, `source-model/hands.md` Step 2.1
- Size: M

#### Step 4.2 — The recipe: the preset in the chooser, the place per stage, cost and time before and after (#8302)
- Behaviours: `flywheel.view.recipe-preset-place-cost`
- Tests: RecipePresetPlaceTests
- Depends on: 1.2, 1.6, 1.5
- Size: M

#### Step 4.3 — The comparison: candidates side by side per hand, the default and its evidence on the card (#8302)
- Behaviours: `flywheel.view.comparison-and-default-on-card`
- Tests: StudentComparisonViewTests
- Depends on: 2.5
- Size: M

Behaviours added by Stage 4:

- `flywheel.view.hand-shows-stage-and-flagged-sample` [GAP] (#8302) — the hand view shows the stage and the flagged sample with
  accept and correct, and says how many reviewed lines were worse.
- `flywheel.view.recipe-preset-place-cost` [GAP] (#8302) — the chooser offers the preset, the place of each stage and the cost
  and time before and after.
- `flywheel.view.comparison-and-default-on-card` [GAP] (#8302) — a hand shows the candidates' measures side by side, and the card
  shows the default with its evidence.

## Test matrix

| Leg | This spec? | Pins | File |
|---|---|---|---|
| Pure rule (Swift) | y | stage, default and floor rules shown in the app | `FicheroTests/` the views' tests above |
| Backend (pytest) | y | the records, the preset, the comparison, the harness rows | `fichero-server/tests/` the tests above |
| MCP | y | the loop's commands where `source-model/hands.md` adds them | generated |
| CLI | y | the same commands | generated |
| Click-around (Mac) | y | check a flagged line; read a comparison | owner specs' UI files |
| Load | y | cost flat as pages double | `fichero-server/tests/perf/` |

## Open questions for the manager

1. Which reviewers are offered at first, and what is the ceiling for worse lines (a number the owner sets)?
2. The floor of lines per hand below which no default is chosen.
3. Whether the nightly stage 4 may use the corpus's checked truth in place of a person without a person's sign-off on
   each set.
4. Syriac: the ground-truth convention or the crops. A step to investigate belongs on the stress corpus, not here.
