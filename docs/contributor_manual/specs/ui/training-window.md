# UI — Training a step: what stays of the Training window spec — Design Spec (#5941)

> Milestone: training-window
> Manual: TBD — a "Training a recipe" section: where to see what each stage of a recipe has learned
> from; what its score is and how it has moved; how a small model compares with the large or paid
> one it would replace; how to distil, fine-tune and evaluate one stage or a whole recipe; and that
> a model changes only when you say so, and can be changed back.
>
> Design-led (Testing Constitution). **Status: SUPERSEDED AS A WINDOW 2026-12-10; what stays is DRAFT, not approved.**
> The owner's rulings of 2026-12-18 on teaching a step (training is tied to the Recipes window and is of a step; the
> long results open in the editor; Fine-tune and Distil are two buttons with two sources of data; the names are
> pending) are recorded in `recipes-window.md`, under "Positions pending the owner" and in its section D.
> The owner ruled on 2026-12-10 (paraphrased) that training is part of a step: a person fine-tunes a step in the
> Recipes window, and there is no Training window. On 2026-12-11 sections A, C, D and E and the one-mechanism rule
> moved to `recipes-window.md` (its section D), with their `training-window.*` ids and tests; section B (the window and
> its sidebar), section G (the shared layout) and the line that opened this window from Models were dropped. What
> stays here: what exists today, the prior art, the two lines for small screens and for MCP and the command line, the
> controls' identifiers and help, and decisions 3 to 8. This file owns nothing of the loop itself. It cites, and
> repeats none of: the loop, its gate, the evaluation job and the bake-off (`../compute/distillation.md`,
> `distill.*`); the contract every step fills, its ground-truth reader, its measure and the switch rule
> (`../compute/correct-measure-distil.md`, `stepcontract.*`, `correct.*`, `measure.*`, `loopstate.*`); the start
> sheet, the places table, the scorers and the A/B table (`../compute/training-and-evaluation.md`, `training.*`;
> `../compute/jobs-and-fine-tuning.md`, `compute.tune.*`); what ground truth is (`../source/ground-truth.md`,
> `truth.*`); and the models themselves and their cards (`models-and-compute-window.md`, `models.*`). Ids here are
> `training-window.*`.
> Tags: [OK] built · [PARTIAL] exists in part / not wired · [GAP] not built · [BROKEN] seen fail.

## Intent

A researcher who has corrected three hundred lines wants to know four things: what has this recipe learned from, how
good is each step now, would a small model on my own Mac do as well as the paid one, and what happens if I say yes.
The answers are drawn with the step, in the Recipes window (`recipes-window.md`, section D): the step's Teach tab
holds the state, the score, the candidates and the actions, and its Teach view the long parts. This file keeps what
that section does not: the table of what exists, the prior art the design follows, the small screens, and the
generated surfaces.

## What exists today (read on disk 2026-11-26)

| Need | Where it is specified | State |
|---|---|---|
| A step's loop in one read: model, teacher runs, ground truth counted, jobs, candidates with verdicts | `distill.loop.one-answer-per-step` | gap; per recipe step only |
| Every step declares its unit, gestures, ground truth, held-out unit, measure, and whether it trains | `stepcontract.every-step-declares-six` | gap |
| Every stage or workflow trainable, one mechanism | `stepcontract.every-stage-and-workflow-is-trainable` | gap (added 2026-11-26) |
| One reader of a step's ground truth; corrections kept apart and attributed | `correct.truth.one-reader-per-step`, `correct.truth.apart-and-attributed` | gap; built for line readings |
| The error per step with its range; held-out drawn over the declared unit | `measure.error.per-step-hand-project`, `measure.error.range-is-stated`, `measure.heldout.unit-is-declared` | gap |
| Scorers: CER and WER, layout overlap, lines found, names, fields, boundaries | `training.eval.*` | CER and WER built; the rest gaps |
| Evaluations kept on the model's card | `distill.eval.stored-on-the-model-node` | partial |
| The start sheet, places compared, cost before training | `compute.tune.start-sheet`, `training.place.compared`, `training.place.cost-before-train` | gaps; Hugging Face and this Mac partly built |
| Whole, adapter or full fine-tune | `distill.train.lora-or-full` | adapter path built for one case |
| Candidates compared on the same pages, cost and time beside | `training.ab.*` | mostly built for readers |
| The one gate and its verdict in words; the bar against a hosted teacher | `distill.gate.one-rule`, `distill.adopt.within-bar` | gap; one reader path built |
| The switch: one audited, undoable action, only after the gate | `loopstate.switch-only-when-measured-better` | gap |
| The loop's UI: steps as rows, verbs, verdict | `models.loop.*`, `loopstate.models-row-shows-four` | gap; placed in Models, Recipe steps |
| A training run as one Activity row | `training.run.one-row-in-activity` | partial |
| The trained model as a node and a card | `training.model.node-under-models`, `models.trained.are-rows` | partial |
| A progress line on every correction surface | `correct.ui.progress-line` | gap |

What nothing specifies: a recipe trained as a whole, each stage fed by the trained stage before
it; the score of a whole recipe; one held-out set across a recipe's stages; a trend; a single
workflow's loop; and one window that shows these together.

## Prior art (what is adopted, what is done differently)

**Experiment trackers** (Weights & Biases, MLflow, TensorBoard): a run list, a metric as a number
and a line over runs, a table comparing runs on the same evaluation set. Adopted: the trend and
the comparison table. Different: no free-form metrics or dashboards; one measure per stage,
declared by the stage's contract, so two numbers on a row always mean the same thing.

**Hugging Face AutoTrain and model cards.** A task, a dataset, a base, an estimate, a card that
says what it was trained on and how it scored. Adopted: the card stays the record
(`distill.train.card-names-teacher`); the estimate comes before the start. Different: the dataset
is the project's own corrections, never uploaded until the person starts a run that needs it
(`training.place.nothing-leaves-until-train`).

**Transkribus and eScriptorium** (the field's own tools): training a handwriting model from
ground-truth pages, with a validation CER curve and a train/validation split chosen at start; in
eScriptorium, segmentation and recognition are trained separately on corrected pages. Adopted: CER
on held-out pages as the reading measure; segmenting and reading as separate stages each with its
own truth. Different: the split is the project's one held-out set, picked once across the folder
(`training.set.held-out-picked-across-folder`), so a later model is measured on pages no earlier
model learned from; and every stage, not only reading and layout, has the same loop.

**Distillation practice** (Hinton, Vinyals & Dean, "Distilling the Knowledge in a Neural Network",
2015; the loop in `../compute/distillation.md`): a large teacher labels, a small student learns,
and the student is judged against people, never against the teacher alone
(`distill.measure.against-people`). Adopted whole.

**Compound pipelines.** A pipeline's quality is not the product of its stages' scores: an error in
finding lines changes what the reader sees. The usual practice is to measure each stage twice, on
perfect input and on the stage before it, and the pipeline end to end. Adopted for a recipe as a
whole (below).

**Apple's own shape.** Xcode's Organizer and Activity's own window in this app: a source list, a
detail pane, an Inspector. Adopted: the window is Activity's shape
(`models.window.is-activitys-shape`).

## What the person sees

- **Where it opens.** A step's teaching opens in the Recipes window (`recipes-window.md`, "What the person sees"); on
  iPhone, from the step's row in the project's recipe.
- **Empty.** A step with no corrections shows its ground truth as zero and its measure as a dash.
- **Loading.** The list shows the state and the score at once and the candidates as they arrive.
- **Error.** A step whose answer cannot be read says so and keeps the last answer with its time.
- **Acceptance.** On iPhone, a step with a candidate that passed lists its state, score and candidates, offers
  Evaluate and Switch…, and offers no training start.

## Behaviors

The lines of sections A, C, D and E, and `training-window.one-mechanism`, are in `recipes-window.md`, section D.
Dropped on 2026-12-11 with the window: `training-window.window.opens-on-the-row`,
`training-window.sidebar.recipes-stages-workflows`, `training-window.sidebar.row-says-trainable-and-score`,
`training-window.models.recipe-steps-opens-training`, `training-window.layout.is-the-shared-layout`,
`training-window.sidebar.same-recipes-as-the-recipes-window`, `training-window.sidebar.trained-models` and
`training-window.words.step-and-tool`. A trained model is a card in Models & Providers that says where it came from
(`models.trained.says-where-it-came-from`), and a step's runs are its Runs tab.

### F. Other surfaces

- `training-window.small-screens` — **[GAP]** (#5941; app) on iPad a step's Teach tab and Teach view are the Mac's;
  on iPhone a step's teaching is a list (state, score, candidates with verdicts) with Evaluate and Switch…,
  and training starts are offered from the Mac or iPad only. Test:
  `TrainingWindowTests.swift::iPhoneOffersEvaluateAndSwitchAndNoTrainingStart`.
- `training-window.mcp-cli` — **[GAP]** (#5941; Fichero Server) the tree, a step's truth list, its trend, the
  recipe plan and its start, the end score and the switch history are MCP tools and CLI commands
  generated from the same routes. Test:
  `test_training_tree.py::test_the_tree_route_is_in_the_generated_surfaces`.
- `training-window.trained-model.shows-in-its-project-only` — **[GAP]** (#5439, #8330, #8342; Fichero Server and app;
  owner 2026-12-21; DRAFT for review) a model trained or changed in a project shows in that project and in no other
  project: the project's Models (`training.model.node-under-models` in `../compute/training-and-evaluation.md`) and a
  step's Teach tab list the models made in the open project only. Every project's trained models are listed together
  in Models & Providers alone (`models.trained.listed-with-its-project`). Test (to write):
  `test_trained_models_carry_their_project.py::test_a_projects_list_holds_only_the_models_made_in_it`.
- `training-window.runs-write-the-cards` — **[GAP]** (#5439, #8330, #8342; Fichero Server; owner 2026-12-21; DRAFT
  for review) a training run and an evaluation started from a step's Teach tab are measured runs: each writes its
  figures to the model's card and to the cards of its script and language
  (`models.cards.every-measured-run-updates-the-card`, `models.cards.script-and-language-cards`), and the Teach tab
  shows those figures from the cards, never a second copy. Test (to write):
  `test_model_card_measured_here.py::test_an_evaluation_from_the_teach_tab_updates_the_card`.
  Built (#8342): the evaluation's result carries scope, per-page seconds and cost, and a leakage warning; see `models.cards.every-measured-run-updates-the-card`.

## Build order

The steps that build teaching a step are `recipes-window.md` Stages 3 and 5. One step stays here.

### Stage 5 — Other surfaces
#### Step 5.1 — Small screens, MCP and the command line (#TBD)
- Behaviours: `training-window.small-screens`, `training-window.mcp-cli`
- Tests: TrainingWindowTests.swift, test_training_tree.py
- Work: after `recipes-window.md` Step 5.6.
- Size: S

#### Step 5.2 — A trained model shows in its project only; training and evaluation write the cards (#5439, #8330, #8342; DRAFT for review)
- Behaviours: `training-window.trained-model.shows-in-its-project-only`, `training-window.runs-write-the-cards`
- Tests: test_trained_models_carry_their_project.py (to write), test_model_card_measured_here.py (to write)
- Work: with `models-and-compute-window.md` Steps 9.1 and 9.2.
- Size: S

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | row states and their words, the measure's label by contract, the trend's marks, the switch sheet's wording | `Training*Tests.swift` |
| Availability (Swift) | y | Train… reachable from a recipe, a stage, a workflow, Activity and Models | `TrainingWindowTests.swift` |
| Backend (pytest) | y | the tree, editor truth, the recipe plan, one held-out set, the end score, the trend, the switch history | `tests/unit/training/` in the engine |
| MCP | y | tools map to routes | `test_training_tree.py` |
| CLI | y | commands wire the same routes | `test_training_tree.py` |
| Click-around (XCUITest, Mac) | y | the acceptance walk in "What the person sees" | `TrainingWindowUITests.swift` |
| iPhone (iOS) | y | a stage as a list; Evaluate and Switch | to write |
| iPad | y | the split view by touch | to write |
| Load (#4634) | y | the tree over fifty stages and a truth list of 100,000 examples, paged and timed | `test_training_tree_bounded.py` |

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | y | the maintainer's "Training a recipe" section |
| Contributor | developer docs | y | this spec |
| AI / agent | MCP tool description | y | generated from the routes |
| Scripter | CLI `--help` | y | generated from the routes |
| Reference | capability/endpoint reference | y | generated |

## Accessibility identifiers

The controls are the Teach tab's and the Teach view's in the Recipes window; the identifiers keep their names. Each identifier is `training-window.` followed by: `sidebar.row.<id>`, `stage.truth`,
`stage.truth.row.<id>`, `stage.measure`, `stage.trend`, `stage.candidates`,
`stage.candidates.row.<id>`, `action.distil`, `action.fine-tune`, `action.evaluate`,
`action.switch`, `action.switch-back`, `action.show-errors`, `recipe.end-score`,
`recipe.train`. The trend is also a table for VoiceOver (date, model, score, range), and a
candidate row is spoken as a sentence: "Student, 4.1 percent character error, range 3.6 to 4.7,
0.3 points worse than the teacher, within the bar".

## UX completeness

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| `training-window.action.distil` | Distil… | Teach a small model from this stage's large model and your corrections | `training.window.action.distil` | [MISSING] |
| `training-window.action.fine-tune` | Fine-tune… | Train this stage's model on your corrections | `training.window.action.fine-tune` | `TrainedModelCycleTests.swift::fineTuneReasons` (the item on a trained model; no String Catalog key yet) |
| `training-window.cycle.take` | Take It | Use this model for the step; the recipe's version goes up by one, and you can undo it | `training.window.cycle.take` | `TrainedModelCycleTests.swift::theModelCycleSectionShowsTheSixFactsAndTakingBumpsTheVersion` (no String Catalog key yet) |
| `training-window.action.evaluate` | Evaluate | Measure this stage's models on the examples set aside | `training.window.action.evaluate` | [MISSING] |
| `training-window.action.switch` | Switch… | Use this model for the stage; you can switch back | `training.window.action.switch` | [MISSING] |
| `training-window.action.switch-back` | Switch Back | Return to the model this stage used before | `training.window.action.switch-back` | [MISSING] |
| `training-window.action.show-errors` | Show Errors | List the examples this model got most wrong | `training.window.action.show-errors` | [MISSING] |
| `training-window.recipe.train` | Teach Recipe… | Teach every step in order, each on the step before it | `training.window.recipe.train` | [MISSING] |

## Decided by the manager, for the owner to confirm

Decisions 1, 2, 9 and 10 (a window of its own, the loop's rows moved from Models, a milestone of its own, no keyboard
chord) went with the window on 2026-12-10. Decisions 3 to 8 stand, each a default taken so no step waits and changed
by one line here.

3. **Ground truth is an editor's answer, for every step** *(manager default, owner to confirm)*: the 2026-11-26
   ruling, given for the canvas, is applied to the whole loop. An editor is the project's owner and anyone the owner
   marks as one. `correct.truth.*` in `../compute/correct-measure-distil.md` speaks of "a person's correction"; it is
   read here as an editor's, and those lines are for the owner to reword or leave.
4. **The switch margin is the project's bar** *(manager default, owner to confirm)*: against a paid or hosted
   teacher, within the bar already specified (`distill.adopt.within-bar`: one point of the step's unit until the
   project sets its own); against a local model, better past the noise band. No new number is added here.
5. **Automatic training may switch, never silently** *(manager default, owner to confirm)*: where a project chose
   automatic training in setup, the general rule still lets a passed candidate take over; the Teach tab announces it
   and keeps it undoable. A switch made by a person always needs a click.
6. **A recipe's plan does not stop at a step that fails the gate** *(manager default, owner to confirm)*: the next
   step trains on the current model's output and the result says so.
7. **Enough to train is the kind's existing minimum** *(manager default, owner to confirm)*: no per-step threshold is
   added; the count is of editor-corrected examples.
8. **iPhone starts no training** *(manager default, owner to confirm)*: it shows scores and offers Evaluate and
   Switch.

## Open questions for the owner

None of its own. The six Recipes questions of 2026-12-10 are in `windows-models-recipes-training.md`.
