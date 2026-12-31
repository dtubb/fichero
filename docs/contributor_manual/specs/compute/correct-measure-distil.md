# Correct, measure, distil — the contract every machine step fills — Design Spec (#5336, #5941)

> Milestone: read-any-hand
> Manual: TBD — a "Teaching Fichero as you work" section, written for a historian: that every fix you make (a line's
> reading, a name, a link, a yes or no on a passage) is kept as your word, apart from the machine's; that a small share
> is set aside to measure with and never taught from; what "N corrected, error now X% (range)" means; and that a
> better model takes over a step only when it measures better on your own material.
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-11-22** (from the owner's direction of 2026-11-22; the owner
> approves). Nothing here is built unless tagged [OK] or [PARTIAL]. This file is CROSS-CUTTING and owns ONE thing: the
> contract a machine step fills so that its output can be corrected, measured and taught from, and the rules every
> correction surface and every loop display follows. It does NOT own, and only cites:
> the loop's six stages and the one gate (`compute/distillation.md`, `distill.*`); the scorers, the Train sheet and the
> bake-off (`compute/training-and-evaluation.md`, `training.*`); what ground truth is and how it is marked
> (`source/ground-truth.md`, `truth.*`); verdicts (`source/checking.md`, `source.check.*`); the held-out draw and
> calibration (`source/read-any-hand.md`, `hands.heldout.*`, `hands.calib.*`); the check set of decisions
> (`kg/reconstruct-the-record.md`, `record.check.*`); the sets and scorers for names, statements and links
> (`kg/kg-confidence-and-provenance.md`, `kg.teach.*`); the review surface (`kg/review-names-and-statements.md`,
> `review.*`); the Models window's loop rows (`ui/models-and-compute-window.md`, `models.loop.*`); and Activity
> (`ui/activity-pane.md`, `activity.*`). The milestone is `read-any-hand` because the shared core lands with the first
> flagship lane; each flagship spec holds its own steps (see "Steps in the flagship specs").
> Tags: **[OK]** built and pinned · **[PARTIAL]** exists in part · **[GAP]** designed, not built. Every non-[OK] line
> cites an issue.

## Intent (the design)

The flagship work rests on machine steps: reading a hand, finding names, linking mentions to one person, extracting
statements and relations, finding passages for a concept, grouping spellings. Each step is wrong some of the time. So
each step must be three things. **Correctable:** the historian fixes what the step produced, where they see it, in one
gesture. **Measured:** each fix is ground truth, kept apart from the machine's output and attributed to the person; a
share is held out, and from it comes an error rate per step, per hand and per project. **Distillable:** the same ground
truth teaches a small local model, and the small model takes over only when it measures better on the held-out share.
The historian sees one line while working ("212 corrected, error now 6.1% (4.8 to 7.6)") and one row per step in
Models and in Activity. A step that cannot say how it is corrected and measured cannot be added to a recipe.

## Prior art (what we adopt)

- **Active learning** (Settles, *Active Learning Literature Survey*; Prodigy; Label Studio): ask about the items the
  model is least sure of first, one decision a keystroke. We adopt uncertainty sampling for the queue, and keep a
  random held-out draw apart from it, because a queue chosen by the model is a biased sample and cannot measure.
- **Transkribus and eScriptorium:** correct in place on the page; ground truth is a status a person sets; a model is
  trained from it and its CER on a validation set is shown. We adopt all three, and add the gate
  (`distill.gate.one-rule`).
- **Knowledge distillation** (Hinton, Vinyals and Dean, 2015) and its use for labelling: a large teacher labels, a
  person corrects, a small student learns. Already this project's loop (`compute/distillation.md`).
- **Evaluation practice:** a test set never trains (Hastie, Tibshirani and Friedman, ch. 7); a rate is reported with
  an interval (Wilson's interval for a share; a bootstrap over pages for CER). CER and WER, precision, recall and F1,
  pairwise and B-cubed scores are each field's standard figure; none is invented here.
- **Photos' People album:** one face at a time, yes or no, undo. The model for the link and name queues
  (`kg.confidence.review-least-sure-and-most-used-first`).

What we do differently: one contract for every kind of step, so a new step is correctable and measured from its first
day; and figures that stay on the historian's machine.

## What exists today (read 2026-11-22, from the specs named above; nothing run)

- **The loop** is specified for every step in `compute/distillation.md` (the six stages, the one table, the one gate).
  Built for reading a line; not for names, statements, links or normalising.
- **Ground truth** has one rule (`truth.rule.one-function`, [PARTIAL]): built for a page's pass and a corrected line;
  the reading and region grains, and the sidebar folders, are not built.
- **Correcting a line** is built in the engine (`source.reading.correct-a-line`, [OK]). Name and statement verbs exist
  in part (`review.verbs-in-place`, [PARTIAL]); the keyboard flow and the progress line are not built
  (`review.keyboard-flow`, `review.progress-line`).
- **The held-out draw** (one in ten, silently, by a hash) is specified for pages (`hands.heldout.one-in-ten-silently`)
  and for decisions (`record.check.one-in-ten-held-out`); neither is built.
- **Scorers:** one CER and WER ([OK], `training.eval.one-scorer`). The names, statements and linking scorers are
  specified, not built (`kg.teach.names-scorer`, `kg.teach.statements-set-and-scorer`, `kg.teach.linking-set-and-scorer`).
- **The loop's display** is specified as one engine answer (`distill.loop.one-answer-per-step`) and the Models
  window's rows (`models.loop.steps-are-rows`); neither is built.
- **Missing everywhere:** a declared contract per step; one queue rule; the progress line with the error and its
  range; an error figure per step, per hand and per project in one shape; the loop in Activity; a rule that refuses a
  step with no contract; correction and measurement for concept passages and for spelling groups as steps.

## The design

### The step contract

Every machine step declares six things, as one typed record beside its entry in the job registry
(`source.recipe.jobs-are-a-registry`, `source/recipe-designer.md`):

1. **Output unit.** The smallest thing the step produces that can be right or wrong: a line's reading, a mention, a
   link between two mentions.
2. **Correction gestures and surface.** What the historian can do to one unit, each as one audited, undoable action,
   and where in the app they do it.
3. **Ground-truth store.** Where a person's correction is kept: always a record of its own with who and when, beside
   the machine's output and never over it.
4. **Held-out unit.** What the one-in-ten draw is made over: the page, for anything read from a page's pixels; the
   decision, for names, pairs, statements, marks and groupings.
5. **Error measure.** The figure, its scorer, and what it is cut by (hand, project, kind).
6. **Teachable.** Whether the step can be distilled from a teacher, trained from corrections, both, or neither with
   the reason in words.

### The one table

One row a flagship step. The teacher, the small model and the neutral check of each step stay in the table of
`compute/distillation.md`; this table adds what the historian does and what is measured.

| Step | Output unit | Correction gestures (surface) | Ground truth kept as | Held-out unit | Error measure | Distil or train |
| --- | --- | --- | --- | --- | --- | --- |
| Read handwriting | a line's reading | confirm the line as read; type a fix in place; mark not readable (the Reader and the segment editor, on the line) | a person's reading naming the one it corrects (`source.reading.correct-a-line`, `truth.mark.on-a-reading`) | the page, 1 in 10 (`hands.heldout.one-in-ten-silently`) | CER and WER by the one scorer, per hand and per project (`training.eval.one-scorer`) | both: a per-hand Kraken adapter trained from corrections (`hands.adapter.per-hand-on-the-measured-base`); a student distilled from a hosted reader |
| Find entities | a mention: a stretch and its kind | confirm; delete (not a name); mark its kind; fix its ends (the review surface and on the page, `review.marks-on-the-page`) | a person's ruling on the span, and the page marked checked for names (`kg.teach.page-is-checked-for-names`) | the decision, 1 in 10; a page checked through for names is drawn whole (`record.check.one-in-ten-held-out`) | precision, recall and F1 per kind (`kg.teach.names-scorer`); recall only from pages checked through | both: a tagger trained here (`kg.teach.spacy-trained-on-this-mac`); a hosted model as teacher |
| Link mentions to one person | a link between two mentions or two persons | accept (same); reject (different); cannot tell; cut an accepted link; undo (the stitch bench, the biography page, the Inspector) | the link's state with who and when (`people.record.person-decides`, `kg.confidence.decision-is-a-state`) | the decision, 1 in 10 | pairwise precision and recall and B-cubed (`record.measure.pairs-and-clusters`); beside them the accept rate and the undo rate | train: the matcher's weights and line fitted from decisions (`kg.teach.linking-set-and-scorer`); a hosted model may propose, never accept |
| Extract claims and relations | a statement (subject, relation, object) on its stretch | accept; reject; fix a part; open its line (the review surface and the biography page) | the statement's curation state, and a correction held as the person's (`source.check.correction-names-the-first`) | the decision, 1 in 10 | the share supported by their stretch, and precision per relation (`kg.teach.statements-set-and-scorer`, `record.measure.statements-stand-on-their-stretch`) | both: a small language model by adapter (`kg.teach.extractor-lora-on-this-mac`); a hosted model as teacher |
| Find concept passages | a candidate passage for one concept | yes; no; unsure (the concept sheet, on the passage, `concepts.marks.yes-no-unsure`) | the mark, by the person, on the concept's version | the mark, 1 in 10 (`concepts.marks.sharpen-the-search-locally`) | of held-out yes marks, the share found in the first hundred; beside it the yes-rate of what was offered | train: a small ranker fitted on this machine; no teacher, and no model proposes a concept (`concepts.never-proposed-by-a-model`) |
| Group spellings | a grouping of two written forms | accept the grouping; cut one form out; undo (the attestation sheet's Forms part, `terms.forms.variants-are-proposals`) | the grouping's state with who and when | the decision, 1 in 10 | pairwise precision and recall of proposed groupings against decided ones | both: the grouping method's line fitted from decisions; a normaliser by adapter where a hosted model taught (`compute/distillation.md`, "Normalise spelling") |
| Any new step | declared | declared | declared | declared | declared | declared, or "neither" with why |

Three notes on the table.

- **A rate of decisions is not an error.** The accept rate, the undo rate and the yes-rate count what the person did
  with what was offered. They are shown and named as rates. The error figure of a step comes only from held-out
  ground truth.
- **Unsure teaches nothing.** "Cannot tell" and "unsure" are kept and counted, are in no training set, and are scored
  as neither right nor wrong (`record.check.seeded-with-hard-cases`, `concepts.marks.yes-no-unsure`).
- **A step that cannot be trained is still corrected and measured.** Its row says "neither" and why, as Apple Vision's
  does in `compute/distillation.md`.

### The correction UI rules

Four rules hold on every surface where a step's output is corrected.

1. **One gesture.** A correction is one keystroke or one click where the unit allows it: confirm, reject, cut, yes,
   no, unsure, mark the kind. Only a fix that needs words (a reading, a name's text) needs typing, and then Return
   saves and moves on. The keys are the same on every surface: Return or Y confirms, N rejects, U is unsure or cannot
   tell, E edits, ⌘Z undoes, and the arrows move (`review.keyboard-flow`).
2. **In place, on the page.** The historian corrects where they are reading: the line in the Reader, the mark on the
   page, the stitch on the biography page, the passage on the concept sheet. No surface asks them to leave the page
   to fix what is on it. A queue surface always shows the unit's own picture or stretch.
3. **Least sure first.** Each step has one queue: the items whose answer the step is least sure of, weighted by how
   much rests on them, so each minute teaches most (`kg.confidence.review-least-sure-and-most-used-first`,
   `hands.calib.four-bands-in-the-reader`). The queue says how it is ordered and can be reordered. Whether a unit is
   held out never changes its place.
4. **Progress in one line.** The surface says "N corrected, error now X% (a to b)" for the step and the scope: N from
   the ground truth, X from the report half of the held-out share, the range at the app's one level. Below the minimum
   it says "N corrected, not enough checked yet" and shows no figure (100 held-out decisions, or 5 held-out pages in each half). It never says which units were held out.

### The loop's state, in Activity and in Models

The loop is the one of `compute/distillation.md`: (1) the big model reads; (2) the historian corrects; (3) a model is
trained or distilled; (4) it is measured on held-out material; (5) it takes over only when it measures better. The
engine's one answer per step (`distill.loop.one-answer-per-step`) carries its state, and two places show it.

- **Models** (the step's row, `models.loop.steps-are-rows`): the data so far, in the step's unit and by trust level;
  the last measurement (the figure, its range, how many held-out units, when, and per hand where the step has hands);
  whether a better model is ready, with the gate's verdict in words; and the switch rule in one sentence.
- **Activity:** each teach, train and measure job of a step is a row under one group named for the step, in the one
  job model (`activity.one-job-model`). When a candidate passes the gate, a standing line says "A better reader for
  this hand is ready" and opens the step's row. Nothing switches from Activity.

**The switch rule.** A model takes over a step only when the one gate passes on the report half
(`distill.gate.one-rule`): better than the current model by more than the project's noise band, or within the bar of
a hosted teacher. Then the person presses Use for This Step, or it switches by itself only where automatic training
was chosen in setup (`source.recipe.train-never-automatic`). The switch is one audited, undoable action for a scope
(the project, a folder, a hand). The earlier model is kept. With too few held-out units there is no verdict and no
switch.

Rulings in force that this design keeps, each owned elsewhere: a held-out unit never trains, fits or prompts
(`hands.heldout.every-builder-refuses`); a model is never run again on the same input (`activity.read.page-read-once`);
per-hand adapters may be reused across projects, and lines are shared only from openly licensed material
(`hands.share.adapters-by-consent`); a project's figures stay on its machine
(`people.quality.nothing-is-published-or-compared`).

### The step rule

A model-capable job cannot be added to the registry, and so to a recipe, without a filled contract. The engine refuses
it in words that name the missing part. A test walks the registry, as the model-chooser walk does
(`source/recipe-designer.md`), and fails for any model-capable job with none.

## Behaviours

Tests to write sit in `fichero-server/tests/unit/training/` unless a path says otherwise.

### A. The contract

- `stepcontract.every-step-declares-six` — **[GAP]** (#5941, #5337, #8125) every model-capable job in the job registry
  carries one typed contract with six parts: its output unit; its correction gestures, each naming the audited action
  and the surface; where its ground truth is kept; its held-out unit (page or decision); its error measure and the
  scorer that computes it; and whether it can be distilled, trained, both, or neither with the reason in words. One
  read returns every step's contract. *Test (to write):* test_step_contract.py (each of the six flagship steps reads
  back with six filled parts; "neither" without a reason is refused). **Built** (#8125): the two pilot steps, Names and Modernize, declare theirs in `recipes/jobs.py` with the missing pieces named. **Not built**: the other steps.
- `stepcontract.recipe-refuses-a-step-without-one` — **[GAP]** (#5941) a model-capable job with no contract, or with a
  part left empty, cannot be registered or added to a recipe: the engine refuses in words that name the job and the
  missing part, and a test walks the registry and fails for any such job. *Test (to write):*
  test_step_contract_walk.py (a planted job with no held-out unit is refused; the walk names it).
- `stepcontract.table-matches-the-registry` — **[GAP]** (#5941) the table in this spec and the registry agree: every
  row names a registered step and every model-capable step has a row, or the walk fails naming the difference.
  *Test (to write):* test_step_contract_walk.py.

- `stepcontract.every-stage-and-workflow-is-trainable` — **[GAP]** (#5941, #5337; owner 2026-11-26) every stage or
  workflow can be distilled or fine-tuned: each model-capable stage of a recipe and each model-capable node of a
  workflow, run inside a recipe or alone, enters the one loop through its contract, by distillation from a teacher, by
  fine-tuning on a person's corrections, or both; the engine's one answer per step (`distill.loop.one-answer-per-step`)
  is given for a workflow's node as for a recipe's step; and no surface has a training mechanism of its own (the canvas
  recognizers, `ui/canvas-organize.md`, are the first to rely on this). A stage that cannot be trained says "neither"
  with its reason, as the contract already requires. *Test (to write):* test_every_stage_and_workflow_is_trainable.py
  (a recipe stage and a node of a workflow run alone each read back a loop answer from the same function; a job that
  trains by a path of its own is refused by the walk).

### B. Ground truth, kept apart

- `correct.truth.apart-and-attributed` — **[PARTIAL]** (#5404, #4947) for every step, a person's correction is a record of
  its own with the person, the time, the unit it corrects, the step and the model that was wrong (owner, 2026-12-08, the learning loop); the machine's output it corrects is left as it was; and
  no model call, check or run writes one (`truth.mark.never-by-a-model`). Built for a line's reading
  (`source.reading.correct-a-line`, fichero-server/tests/unit/api/test_correct_a_line.py), for verdicts
  (`source.check.verdict-recorded`, fichero-server/tests/unit/check/test_check_to_spec.py
  `test_source_check_verdict_recorded`), and for link decisions, read with who and when and with a machine actor's
  decision left out (`check_set.py` `check_set`, `is_a_person`; fichero-server/tests/unit/knowledge/test_check_set_from_decisions.py
  `test_a_machine_actors_accept_is_not_in_the_set`). Owed: concept marks and spelling groupings, and the one test across
  steps. *Test (to write):* test_corrections_are_apart.py (one correction per step: the
  machine's row is byte-equal after it; a machine actor's write is refused).
- `correct.truth.one-reader-per-step` — **[PARTIAL]** (#5404, #5545) one function returns a step's ground truth for a
  project, cut by hand where the step has hands, with each unit's held-out half or none. Every scorer, every set
  builder, the queue and the progress line call it; it reads the states and audit rows a person's actions leave, and
  no second store (`record.check.is-read-from-decisions`, `truth.rule.one-function`). Built for one step, linking:
  `knowledge/check_set.py` `check_set` reads the match-candidate states and merge audit rows, and `split_check_set`
  cuts them into train, fit and report (fichero-server/tests/unit/knowledge/test_check_set_from_decisions.py,
  fichero-server/tests/unit/knowledge/test_check_set_held_out.py); its other kinds (name, statement, event) are refused by
  name. Owed: the same function for readings, names, statements, concept marks and spelling groupings, the cut by
  hand, and the guard. *Test (to write):*
  test_step_ground_truth_reader.py (six steps, one function; a builder that reads another path fails a guard).
  Built also for modernizing: `training/modernization_set.py` `build_modernization_set` pairs a page's source reading with
  the reading a person marked ground truth, for one target (fichero-server/tests/unit/training/test_modernization_set.py);
  it reads `ground_truth_at` and `retracted_at` off the rows itself, a second path until the one function exists.
- `correct.truth.unsure-teaches-nothing` — **[GAP]** (#5545, #4692) for every step, "cannot tell" and "unsure" are
  kept and counted, are in no training set and no fit, and are scored as neither right nor wrong. *Test (to write):*
  test_unsure_teaches_nothing.py.

### C. The correction UI rules

- `correct.ui.one-gesture` — **[GAP]** (#4794) on every correction surface a correction that needs no words is one
  keystroke or one click, and the same keys mean the same thing everywhere: Return or Y confirms, N rejects, U is
  unsure or cannot tell, E edits, ⌘Z undoes the last correction, the arrows move; after a correction the focus moves
  to the next item of the queue. Each is one audited action with undo. *Test (to write):* CorrectionKeysTests.swift
  (one key table; every correction surface reads it; no surface binds a second meaning).
- `correct.ui.in-place` — **[GAP]** (#4794, #5417) every unit a step produced can be corrected on the surface that
  shows it on the page: a line in the Reader, a name's mark on the page, a link where it is drawn, a passage on the
  concept sheet, a form in the Forms part. A queue row shows the unit's own picture or stretch, and opens its page in
  one gesture. *Test (to write):* CorrectionInPlaceTests.swift (each contract's surface offers each of its gestures).
- `correct.ui.least-sure-first` — **[GAP]** (#6280, #5338) each step has one queue from one engine function: items
  ordered by how unsure the step is (the calibrated probability nearest the step's line; the raw figure, labelled,
  where no fit exists), weighted by how many pages and statements rest on the item. The queue states its order and
  the person can change it. A unit's held-out status never changes its place, and an item resting on words read in
  the unsure band is held back and counted (`record.confidence.unsure-readings-seed-nothing`). *Test (to write):*
  test_correction_queue.py (planted confidences give the order; flipping held-out leaves it unchanged).
- `correct.ui.progress-line` — **[PARTIAL]** (#6283, #5441) every correction surface shows one line for the step and the
  scope: "N corrected, error now X% (a to b)", where N is the count of ground-truth units, X the step's error on the
  report half and (a to b) its range. Below the minimum of held-out units (100 decisions, or 5 pages in each half) it reads "N corrected, not
  enough checked yet" and shows no figure. The line updates as corrections land, and no response says which units were held out.
  Built: the engine's minimum for link decisions only (`knowledge/check_set.py` `held_out_figure`, 100 held-out
  decisions, "not enough checked yet"; fichero-server/tests/unit/knowledge/test_check_set_held_out.py
  `test_under_a_hundred_held_out_shows_no_figure`). Owed: the line itself with N, X and its range, the page minimum,
  every other step, and every surface. *Test (to write):*
  test_progress_line.py; CorrectionProgressLineTests.swift (the wordings from a stub answer).

### D. The measure

- `measure.heldout.unit-is-declared` — **[PARTIAL]** (#5441, #5545) the held-out draw is made over the unit the step's
  contract declares, by the one hash and the one function: one in ten pages for a step that reads a page's pixels
  (`hands.heldout.one-in-ten-silently`), one in ten decisions for names, pairs, statements, marks and groupings
  (`record.check.one-in-ten-held-out`). A page checked through for names is drawn whole. Built: both draws on one hash
  and the project's salt in `training/held_out.py` (`falls_held_out`; pages by `draw_on_correction`, decisions by
  `decision_draw`), pinned by fichero-server/tests/unit/training/test_held_out_one_in_ten.py and
  fichero-server/tests/unit/knowledge/test_check_set_held_out.py. Owed: the unit read from each step's contract (none exists,
  `stepcontract.every-step-declares-six`), and the whole-page draw for names. *Test (to write):*
  test_held_out_unit_per_step.py (each step draws over its declared unit; the same unit draws the same way twice).
  Built also: the modernization set splits by page from the kept draws (`held_out.drawn`)
  (fichero-server/tests/unit/training/test_modernization_set.py).
- `measure.error.per-step-hand-project` — **[GAP]** (#5441, #5545) one engine answer gives, for a step, its error by
  the contract's scorer on the report half: for the project, and per hand where the step has hands, each with its
  range, the number of held-out units behind it, the reference's kind (a person's, or a model's and then called
  agreement, `hands.truth.every-figure-says-its-reference`) and the date. Under the minimum the answer is "too few to
  say" with the count. *Test (to write):* test_step_error_answer.py (two hands, one under the minimum: one figure
  with a range, one "too few").
  Built also for modernizing: `training/modernization_score.py` `score_candidates` gives each candidate's pooled CER on
  the same held-out pairs of the modernization set under a named policy (fichero-server/tests/unit/training/test_modernization_score.py);
  no range, hand split or minimum yet.
- `measure.inventory.every-step-shows-its-measure` — **[GAP]** (#9425) every recipe stage and job shows its measure,
  or names the piece it lacks (the checked set, the scorer or the fixture); the list is readable by MCP and CLI and is
  shown in the Recipes window. A step with no computed measure cannot take experiments (`mql.factory.*`). *Test (to
  write):* test_step_measure_inventory.py (each stage id answers a measure or a named lack).
- `measure.steps.each-has-a-scorer` — **[PARTIAL]** (#9425) each step that lacked a measure has one, with a fixture and
  a test, and "not measured" is never zero. Language, script and hand are data, not code. Built: find regions, region
  IoU/F1 against checked regions (`recipes/step_measures.py` `region_scores`;
  fichero-server/tests/unit/recipes/test_step_measures_9425.py). Owed, each with its own fixture and test: find lines
  (baseline detection F1 with the ICDAR/cBAD tolerance); reading order (Kendall tau); find documents and split into
  entries (boundary precision, recall, F1); organising pages (page-join precision against a checked assembly);
  names and entities (span P/R/F1 by kind, linking accuracy, "not sure" counted apart); objects and the taxonomy
  (mention P/R/F1, placement accuracy); statements (triple P/R/F1 with the quote on the page); dates (exact and
  within-range accuracy); citations (extraction P/R, resolution accuracy, citing-purpose accuracy); normalise and
  translate (chrF); speech (WER/CER on held-out speakers).
- `measure.error.range-is-stated` — **[GAP]** (#5441, #6763) every error figure carries a range at the app's one
  level: Wilson's interval for a share, a bootstrap over held-out pages for CER and WER. A figure is never shown
  without it. *Test (to write):* test_error_range.py (known counts give the known interval; a single page gives "too
  few to say").
- `measure.rates-are-not-errors` — **[GAP]** (#5545) the accept rate and the undo rate of links and the yes-rate of
  concept passages are computed from the person's decisions on what was offered, are labelled as rates, and are never
  shown as an error or used by the gate. *Test (to write):* test_rates_are_not_errors.py.
- `measure.stays-on-this-machine` — **[GAP]** (#5545) a project's error figures, rates and held-out sets are computed
  on the person's machine and are in no export, publish, shared file or telemetry; no surface ranks a project or a
  person by them. *Test (to write):* test_step_figures_in_no_export.py.

### E. The loop's state

- `loopstate.answer-carries-the-measure` — **[GAP]** (#5941) the engine's one answer per step
  (`distill.loop.one-answer-per-step`) also carries: the last measurement (`measure.error.per-step-hand-project`);
  whether a better model is ready, with the gate's verdict in words; and the switch rule as one sentence. Models and
  Activity read this answer and compute none of it. *Test (to write):* test_step_loop_answer.py (extended: a candidate
  that passed reads "ready"; one with too few held-out units reads "not measured").
- `loopstate.models-row-shows-four` — **[GAP]** (#5941, #6588) a step's row in Models shows four things from that
  answer: the data so far; the last measurement with its range and date; whether a better model is ready; and the
  switch rule. *Test (to write):* ModelLoopRowTests.swift (extended: the four parts from a stub answer).
- `loopstate.activity-groups-the-loop` — **[GAP]** (#5359, #5941) Activity shows each teach, train and measure job of
  a step as a row under one group named for the step, and a standing line when a candidate has passed the gate; the
  line opens the step's row in Models. Nothing switches a model from Activity. *Test (to write):*
  ActivityLoopGroupTests.swift; test_loop_jobs_are_grouped.py.
- `loopstate.correction-rate-falls` — **[GAP]** (#5941; owner, 2026-12-08, the learning loop) after a trained or distilled model is
  used, the correction rate per page for its step, before and after the switch, is logged with the run (a page's corrections divided by
  its units, over the pages read since) and shown in the step's Models row beside the held-out error; the loop is working when it falls.
  Its logs sit beside the run's perf record (`recipes-run.speed.perf-record`), so the manager can read whether a model made the step
  better. *Test (to write):* test_correction_rate_before_and_after_5941.py (pages read before and after a switch give two rates; a
  step with no switch has one).
- `loopstate.switch-only-when-measured-better` — **[GAP]** (#4951, #5337) a trained or distilled model takes over a
  step, for a scope, only after the one gate passed on the report half (`distill.gate.one-rule`), and then by the
  person's Use for This Step, or by itself only where automatic training was chosen in setup. The switch is one
  audited, undoable action; the earlier model is kept; with no verdict there is no switch. *Test (to write):*
  test_switch_rule.py (a better, a too-close and an unmeasured candidate: only the first can be switched to; undo
  restores the earlier model).

### F. Errors and languages: the contract's seventh and eighth declarations (#8125)

Written from the review of 2026-12-19 (owner's addition of the same day). Today a failure is typed (17 kinds,
`llm/failure.py`), shown on the page's row with its fix, retried or paused, and Read Again redoes failed pages; nothing
is measured over time, and wrong output that is not an exception (a repetition loop, an invented passage, an answer in
the wrong language or script, an empty answer, a refusal written as the answer) is not found by any step but reading,
whose gate stops a run only when every page is garbage. The step contract of section A grows from six declarations to
eight: **errors** (which generic checks apply to the step's output, which only warn and which fail the page) and
**languages** (which language families the step is tested in, and the generic profile it falls back on). The measure
declaration is the one section D already owes. Language-specific rules are never a check: each check is a pure function
over the source and the output with no language list, and returns a named warning. The test spec for this work,
`test-errors-langs`, is named in the build order and does not exist in this tree yet; this section does not duplicate it
and the owner's questions say so.

- `stepcontract.errors.declared` — **[GAP]** (#8125) every model-capable step kind declares, in its contract, its
  `errors` (the checks of the table below that apply, each marked warn or fail) and its `languages` (the families of
  the matrix below it is tested in); the walk of `stepcontract.recipe-refuses-a-step-without-one` refuses a step
  that declares neither. *Test (to write):* test_step_contract_errors.py (a planted step with no `errors` is refused,
  the walk names it).
- `stepcontract.errors.ledger` — **[GAP]** (#8125) one table, one row per step run per page, written by one function
  every step calls when it finishes a page: step kind, tool, model, place, language, script, the outcome (done, failed
  with a kind, done with a warning and which check) and the score where a truth exists. *Test (to write):*
  test_step_outcome_ledger.py (a done, a failed and a warned page each leave one row; a re-read leaves a second).
- `stepcontract.errors.generic-checks` — **[GAP]** (#8125) a small set of generic output checks (empty, repetition,
  script mismatch, refusal text, anchoring to the source segment, length ratio), each a pure function that takes the
  source and the output and returns a named warning or nothing, with no language list. *Test (to write):*
  test_generic_output_checks.py (each fires on a bad output and stays silent on a good one, in every family below).
- `stepcontract.errors.rate-over-time` — **[GAP]** (#8125) the error rate and the warning rate per step kind, model and
  language over a window are shown beside the step in the Recipes window and on Activity's Recipes tab, with a sentence
  when a rate rises past a set amount; nothing is invented where the ledger is empty. *Test (to write):*
  test_step_error_rate.py (rows over two weeks give two rates; a rise past the amount gives the sentence).
- `stepcontract.errors.every-family-tested` — **[GAP]** (#8125) each step kind below has one parametrised test over the five
  families below, which needs no model and which fails, not skips, where a fixture is missing; a guard fails when a step
  kind's count of families falls. *Test (to write):* the 17 tests of the second table, in
  a new `languages` folder in the server's unit tests.

**By step kind: how each step finds, reports, measures and recovers from an error.** "Check to add" is a generic check on
the output, not a rule about any language. "Measure to add" is the score the contract should name.

| Step kind | Found today | Reported today | Measured today | Recovery today | Check to add | Measure to add |
|---|---|---|---|---|---|---|
| Prepare the image, split pages | exceptions; a missing or unreadable file | page row | none | Read Again | output image exists, has a size, is not blank; split count is plausible against the page's shape | share of pages a person re-split or re-rotated |
| Find lines, find regions | exceptions; zero lines is accepted | page row | region overlap for YOLO at training time only | Read Again; choose another segmenter | zero lines on a page with ink; lines outside the page; overlap above a limit | line and region F1 on corrected pages; share of lines a person moved |
| Find the script | exceptions | page row | none | none | answer must be a registry script; low confidence says "unknown" | agreement with corrected pages |
| Read a line, read a page, review | the quality gate (all pages garbage); typed provider errors | page row; a "garbage" reason | character and word error rate, in the model's card only | one re-read; Read Again; another reader | empty reading; repetition loop; script of the reading differs from the script found; length far from the line's width; refusal text | character error rate per run and per week; word error rate only where the script separates words |
| Transcribe speech | exceptions | page row | none | Read Again | empty; repetition; language mismatch | word or character error rate on corrected segments |
| Clean up, reflow | none | none | none | none | output keeps at least a set share of the input's letters; no script change | share of edits a person reverted |
| Normalise (every level) | none | none | none | none | every output line anchors to one source line; line count equal; edit distance to the source within the level's bound; same script unless the level is transliteration | character error rate against corrected normalisations; share of lines changed by a person |
| Translate | none | none | none | none | target is the language asked (script check, then a language check where one exists); not a copy of the source; one output segment per source segment; length ratio within bounds; refusal text | chrF against corrected translations; share of segments a person edited; back-translation agreement as a warning only |
| Find names | a typed failure for no model; otherwise none | page row | none | Read Again | every name's span is found in the source text at its offsets; type is in the taxonomy | precision, recall and F1 on corrected pages, by type |
| Find statements | `extraction_invariants`, logged only | none | none | none | make the invariants a warning on the row; subject and object resolve to names on the page | F1 on corrected statements |
| Work out dates | parse failures dropped | none | none | none | a date is a real calendar date and falls inside the project's period, else a warning | exact-match rate on corrected dates |
| Place in a gazetteer, link to authorities | not run | "by hand" sentence | none | none | the id resolves in the authority; coordinates are on Earth | accuracy at 1 on corrected links |
| Describe for the catalogue, write an abstract, summarise | exceptions | page or document row | none | Read Again | required fields present; language is the one asked; every name and date in the description occurs in the source | share of fields a person edited |
| Extract to a table | `consistency-check` on sums | a warning in the output | none | none | make the sum check a row warning; row and column counts are stable across a document | cell accuracy on corrected tables |
| Check, find where readers disagree | its own result | a list | none | none | none needed | share of flagged lines a person changed (is the flag useful) |
| Export, publish | exceptions; a missing folder pauses | row | none | continue after the folder returns | the file exists, opens and holds as many records as were sent | none beyond the failure rate |
| Train a model | exceptions; the gate | row; the card | the gate's score | run again | the held-out set shares no page with the training set; the score is on at least the minimum lines | the gate's score over rounds |
| The runner itself | 17 kinds; systemic abort; quit recovery | rows; the pause sentence | none over time | pause, resume, retry | the reliability gaps listed in `compute/runner-reliability.md` | runs finished without a person's help, of runs started; mean pages between failures |

**What exists for every step already:** an exception in a tool is one of the 17 failure kinds; the page's row says failed
with the kind's sentence and its fix; a call is retried with backoff; one automatic re-read happens for passing causes;
outside causes pause the run; Read Again redoes the failed pages; done pages are not redone. Reading accuracy is
written only into a model's card when someone runs an evaluation.

**The multilingual matrix.** Five families stand for the writing systems a step meets: Latin, left to right (with
stacked diacritics and MUFI characters, as in medieval and early modern Latin and Spanish); right to left; no spaces;
vertical; abugida. As counted in the review of 2026-12-19, of 22,842 engine test functions 67 hold any non-Latin text,
nothing tests translation or cataloguing, and no test holds Ethiopic, Bengali, Tamil, Khmer or Lao text. The fixtures are
one shared folder, a new `languages` folder in the server's test fixtures, with a sub-folder per family and a `PROVENANCE.md` giving
source and licence; public or synthetic text only.

| Family | Languages to carry | Text source | Page images |
|---|---|---|---|
| Latin, left to right | Spanish, English, Latin, Nahuatl, Vietnamese (stacked diacritics) | the Universal Declaration of Human Rights in Unicode; Tatoeba sentence pairs (CC BY) | already vendored under `tests/unit/formats/fixtures/`; HTR-United sets with open licences |
| Right to left | Arabic, Hebrew, Syriac, Persian; one mixed-direction line with numerals | the Declaration; Tatoeba | the vendored Arabic and Syriac pages; rendered pages otherwise |
| No spaces | Chinese, Japanese, Thai, Khmer, Lao | the Declaration; the Universal Dependencies GSD treebanks for Chinese and Japanese (CC BY-SA) give names and sentences | rendered with Noto fonts (OFL) |
| Vertical | Chinese and Japanese set vertically, traditional Mongolian | the same text, set vertically | the 2 vendored vertical pages; rendered otherwise |
| Abugida | Devanagari (Hindi), Bengali, Tamil, Tibetan, Ethiopic (Amharic) | the Declaration | the vendored Tibetan, Hindi, Malayalam and Newa pages; rendered for the rest |

Each family folder holds ten lines of plain text; the same lines as a small page image with line boxes, rendered by a
script kept beside it; a three-sentence parallel text into two other languages; five tagged names and three dates; and
one short document for the catalogue and abstract steps.

One parametrised test per step kind over the five families, each asserting things that need no model:

| # | Step kind | The test asserts, for each family |
|---|---|---|
| 1 | Prepare, split | the page image comes out with its size and orientation; a vertical or right-to-left page is not rotated or mirrored |
| 2 | Find lines | line boxes come back in reading order for that direction |
| 3 | Find the script | the fixture's script is named, by registry code |
| 4 | Read a line or page (a fake reader returns the fixture text) | the reading is stored byte for byte, normalised to NFC, tied to its line, with its direction |
| 5 | Review | a correction to one character changes that character only; cursor offsets are in grapheme clusters |
| 6 | Clean and reflow | no letter is lost; no space is added where the script has none; a wrapped line joins correctly |
| 7 | Normalise | the generic profile returns the text unchanged with its anchors; no Latin-only rule fires |
| 8 | Translate (a fake model) | a two-hop chain makes two readings, each with its language, each tied to the source line; the second hop read the first |
| 9 | Names | spans are at the right offsets in code points; a two-character name is kept |
| 10 | Statements | subject and object point at the fixture's names |
| 11 | Dates | a date in the family's digits and calendar words is parsed, or returned as unparsed with a warning, never dropped |
| 12 | Places | a place name survives matching without being folded to ASCII |
| 13 | Catalogue and abstract | the output language is the one asked; fields hold the fixture's names intact |
| 14 | Export | every format round-trips the text and its direction |
| 15 | Training and evaluation | character error rate is computed on grapheme clusters; word error rate is skipped where there are no spaces |
| 16 | Set Up's defaults | for the family's script and language a reader is chosen and a reason given, or "nothing fits" is said |
| 17 | The runner and the error checks | each generic check of `stepcontract.errors.generic-checks` (empty, repetition, script mismatch, refusal, anchoring, length ratio) fires on a bad output and is silent on a good one |

Tests 6, 9, 11 and 12 are expected to fail today where the code assumes a language
(`processing-model.md`, section L); they are written first as strict expected failures naming the line to fix, so each
fix turns one green.

## Steps in the flagship specs

Each flagship spec fills its steps' contract rows and builds its own surfaces, in its own build order and milestone:

| Milestone | Spec | Steps added 2026-11-22 |
| --- | --- | --- |
| `read-any-hand` | `source/read-any-hand.md` | Step 1.5 (correct a line in place, the unsure queue, the progress line), Step 2.6 (the better reader takes over when it measures better) |
| `reconstruct-the-record` | `kg/reconstruct-the-record.md` | Step 0.4 (the error per step with its range), Step 2.4 (names and statements corrected in one gesture) |
| `people-and-lives` | `kg/people-and-lives.md` | Step 3.4 (a link accepted, cut or undone where it is drawn; the progress line), Step 5.2 (the matcher refitted from decisions, behind the gate) |
| `concepts-and-terms` | `explore/concepts-and-terms.md` | Step 1.6 (spelling groups corrected and measured), Step 3.7 (the concept sheet's progress line) |

## Build order

The shared core, in the `read-any-hand` milestone. Engine before app. Each step is 25 files or fewer.

### Stage 1 — The contract and the ground truth

#### Step 1.1 — Every step declares its contract; a step without one is refused
- Behaviours: `stepcontract.every-step-declares-six`, `stepcontract.recipe-refuses-a-step-without-one`, `stepcontract.table-matches-the-registry`, `stepcontract.every-stage-and-workflow-is-trainable`
- Tests: test_step_contract.py, test_step_contract_walk.py, test_every_stage_and_workflow_is_trainable.py
- Size: M

#### Step 1.2 — One reader of a step's ground truth; corrections apart; unsure teaches nothing
- Behaviours: `correct.truth.apart-and-attributed`, `correct.truth.one-reader-per-step`, `correct.truth.unsure-teaches-nothing`
- Tests: test_corrections_are_apart.py, test_step_ground_truth_reader.py, test_unsure_teaches_nothing.py
- Depends on: 1.1
- Size: M

### Stage 2 — The measure

#### Step 2.1 — The held-out unit per step, the error per step, hand and project, with its range
- Behaviours: `measure.heldout.unit-is-declared`, `measure.error.per-step-hand-project`, `measure.error.range-is-stated`
- Tests: test_held_out_unit_per_step.py, test_step_error_answer.py, test_error_range.py
- Depends on: 1.2
- Size: M

Needs the draw of `source/read-any-hand.md` Step 1.1 or `kg/reconstruct-the-record.md` Step 0.2, whichever landed.

#### Step 2.2 — Rates are not errors; the figures stay on this machine
- Behaviours: `measure.rates-are-not-errors`, `measure.stays-on-this-machine`
- Tests: test_rates_are_not_errors.py, test_step_figures_in_no_export.py
- Depends on: 2.1
- Size: S

### Stage 3 — The correction rules

#### Step 3.1 — The queue and the progress line, in the engine
- Behaviours: `correct.ui.least-sure-first`, `correct.ui.progress-line`
- Tests: test_correction_queue.py, test_progress_line.py, CorrectionProgressLineTests.swift
- Depends on: 2.1
- Size: M

#### Step 3.2 — One key table, and every unit corrected in place
- Behaviours: `correct.ui.one-gesture`, `correct.ui.in-place`
- Tests: CorrectionKeysTests.swift, CorrectionInPlaceTests.swift
- Depends on: 3.1
- Size: M

### Stage 4 — The loop's state

#### Step 4.1 — The answer carries the measure; the switch rule
- Behaviours: `loopstate.answer-carries-the-measure`, `loopstate.switch-only-when-measured-better`
- Tests: test_step_loop_answer.py, test_switch_rule.py
- Depends on: 2.1
- Size: M

Needs `compute/distillation.md` Steps 2.2 and 2.3 (the one gate, the one answer per step).

#### Step 4.2 — The loop in Models and in Activity
- Behaviours: `loopstate.models-row-shows-four`, `loopstate.activity-groups-the-loop`
- Tests: ModelLoopRowTests.swift, ActivityLoopGroupTests.swift, test_loop_jobs_are_grouped.py
- Depends on: 4.1
- Size: M

### Stage 5 — Errors and languages (#8125)

#### Step 5.1 — The ledger, the generic checks and the contract's `errors` and `languages`
- Behaviours: `stepcontract.errors.declared`, `stepcontract.errors.ledger`, `stepcontract.errors.generic-checks`
- Tests: test_step_contract_errors.py, test_step_outcome_ledger.py, test_generic_output_checks.py
- Depends on: 1.1
- Size: L

#### Step 5.2 — The rate over time, and every family tested
- Behaviours: `stepcontract.errors.rate-over-time`, `stepcontract.errors.every-family-tested`
- Tests: test_step_error_rate.py, the 17 tests of the matrix in a new `languages` folder in the server's unit tests
- Depends on: 5.1
- Size: L

## Decisions

- 2026-12-18 owner: Every step can be done by a specialised model: a step that runs a model gets a small local model for its own job, with a measure, a teacher and a trainer. Entities and modernization are named first. 'Cannot be taught yet' becomes a state a step leaves, with the piece it lacks named, not a 1.0 answer. Supersedes answer 5 of section 0. (moved from the master plan of 2026-11-28, §0.2 (1), #8514)
- 2026-12-19 owner: All of them get a specialised model; go systematically. Every step that runs a model gets its own small local model with a measure, a teacher and a trainer; entities and modernization are not a first batch the others wait behind. (moved from the master plan of 2026-11-28, §0.2 (ruling Q54, Q55), #8514)
- 2026-12-19 owner: Every step that runs a model gets its own specialised model, worked through systematically. (moved from the master plan of 2026-11-28, §0.3 (4), #8514)
- 2026-12-18 owner: Teaching order item 2: a measure for every step (#5545 for the extraction steps). A step with no measure gets no Distil and no Fine-tune button that ends in a score, so this gates items 3 to 5 step by step. (moved from the master plan of 2026-11-28, §4.7, #8514)
- 2026-12-19 owner: Per-step table of 21 model-running jobs (measure, teacher, student family, trainer) was recorded from the code on 2026-12-19: 3 of 21 have a computed measure, 4 a trainer, 1 a wired teacher. Rows 7, 10 and 11 (Make a Vector, Check, Tie Text to Lines) are listed because they run a model; whether each gets a student is question 57. (moved from the master plan of 2026-11-28, §4.7.1, #8514)

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | the one key table; the progress line's wordings; the loop row's four parts | `fichero/Tests/Unit/general/` (to write: CorrectionKeysTests.swift, CorrectionProgressLineTests.swift) |
| Availability (Swift) | y | every contract's surface offers each of its gestures | CorrectionInPlaceTests.swift (to write) |
| Backend (pytest) | y | the contract and the walk; one ground-truth reader; the held-out unit; the error with its range; the queue; the switch rule | `fichero-server/tests/unit/training/` (to write, the files named above) |
| MCP | y | a step's contract, its error answer and its queue read back | `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | y | the same three reads | `fichero-cli/tests/` (to write) |
| Click-around (XCUITest, Mac) | y | correct three queue items by key; the line counts up | to write |
| iPhone (iOS) | y | one card per queue item, the same gestures by tap | to write |
| iPad | y | as the Mac, with touch | to write |
| Load (#4634) | y | the queue and the error answer over 100,000 units, bounded and timed | `fichero-server/tests/perf/` (to write) |

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | y | the maintainer's manual; Manual: TBD above |
| Contributor | developer docs | y | this spec |
| AI / agent | MCP tool description | y | `fichero-mcp/` (the three reads) |
| Scripter | CLI `--help` | y | `fichero-cli/` |
| Reference | capability/endpoint reference | y | generated |

## Preview harness

`CorrectionProgressLinePreview` renders the line's wordings, and `ModelLoopRowPreview` a step's row in its
states (data only, measured, a better model ready, switched), each from stub answers.

## Accessibility identifiers

| Id | What it is |
|---|---|
| `correct.progress-line` | the progress line on a correction surface |
| `correct.queue.next`, `correct.queue.previous` | the queue's moves |
| `correct.queue.order` | the control that says and changes the queue's order |
| `models.loop.row.<step>.measure` | the last measurement on a step's row |
| `models.loop.row.<step>.ready` | the "better model ready" line |
| `activity.loop.group.<step>` | the step's group in Activity |

## UX completeness

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| `correct.progress-line` | "N corrected, error now X% (a to b)" | "Measured on the share of your corrections set aside. It never trains a model." | `correct.progress.line` | [MISSING] |
| `correct.queue.next` | Next Unsure | "Go to the next item Fichero is least sure of" | `correct.queue.next` | [MISSING] |
| `correct.queue.order` | Order | "Least sure first. Change the order." | `correct.queue.order` | [MISSING] |
| `models.loop.row.<step>.ready` | A Better Model Is Ready | "It measured better on your held-out material. Choose Use for This Step to switch." | `models.loop.ready` | [MISSING] |

## Rules set by the owner's answers

- **Entity recall.** One in ten per decision measures precision. Recall for names is measured apart: now and then a
  held-out page is drawn whole and checked for every name, so the names the step missed are counted.
- **No public board.** The open manifest stays as a test fixture and no score board is published
  (`hands.share.open-manifest-is-a-fixture-no-board` in `source/read-any-hand.md`).
- **One range level.** Ranges use one 90% level across the app, as `explore/concepts-and-terms.md` states.
- **Enough to show a figure.** A figure is shown only after 100 held-out decisions, or 5 held-out pages in each half.
  Below that the line says "not enough checked yet" and shows no number.
- **Milestone.** The shared core sits in the milestone `read-any-hand`; there is no new milestone.

## Open questions

- Whether 'every single step' reaches the 12 jobs with needs_a_model=False (Prepare the Image, Split Pages, Leave Out, Put in Order, Find Documents in a Folder, Work Out Dates, Link to Authorities, Place in a Gazetteer, Pull Out Passages, Train a Model, Export and Publish; Put in Order and Link to Authorities are the likely ones) and the four steps marked 'nothing to distil' (Tie Text to Lines, Find Where Readers Disagree, Make a Vector, Check) is question 57, awaiting the owner. (asked 2026-12-18 in the master plan of 2026-11-28, §3.6 (Q57); moved #8514)
