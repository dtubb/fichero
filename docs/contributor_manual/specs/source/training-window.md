# The training window: train and judge a specialised model per step — Design Spec (#8330)

> Milestone: training-window
> Manual: TBD — "Training a model for a step": what it learns from, what it costs, how it scored against the current model, and how to adopt or undo it.
>
> **Status: DRAFT 2026-12-23** (owner 2026-12-21: "I think we need a training window worked on."). Written from the code:
> `fichero-server/src/fichero_server/training/` (`model_nodes.py`, `project_models.py`, `held_out.py`, `kraken_set.py`,
> `line_pairs.py`, `evaluation.py`, `start_sheet.py`, `landing.py`, `mlx_landing.py`), `api/routes/training.py`, `api/routes/evaluation.py`.
> Every behaviour is tagged **[PARTIAL]** or **[GAP]**. No code in this step.
> Related: `../ui/training-window.md` (the 2026-12-10 ruling that training sits in a step's Teach tab in the Recipes window, and
> the surfaces that stay), `../ui/recipes-window.md` (section D), `../testing/test-corpus.md` (#8327), `loove-coverage.md` (#8329),
> `formats-and-training.md`, `../compute/training-and-evaluation.md`, `../compute/distillation.md`.
>
> **Reconciliation to settle first.** `../ui/training-window.md` records that there is no separate Training window: teaching is a step's
> tab. The owner's 2026-12-21 request asks for "a training window". This spec treats the window as one place in the app, the **training
> tree**, that lists every trainable step and its models; whether it opens as its own window or as the Recipes window's Teach view
> is for the owner (section 9, question 1). The rows, states, actions and engine are the same either way, and nothing here repeats
> the loop, gate or scorers owned by the specs above.
>
> **The training tree (#7712).** The brief names it as existing server-side. In the code it is: the trained models of the open project as
> nodes (`model_nodes.model_nodes`, kind `kraken-reader` or `vision-lora`, each with its card, size, latest scores and set counts), the
> step contracts, and the start sheet's places. No single route returns the step -> model -> versions shape yet (section 3, **[GAP]**);
> the window's first engine step builds that read from the pieces.

## 1. What can be trained

A model is trained **for a recipe step** (find lines, read a line, correct, entities, modernisation, ...), and where the step's material
is script- or hand-specific, **for a script and a hand** (`recipes/hands.py` `HANDS`; ISO 15924 scripts).

- `training.what.per-step` — **[PARTIAL]** (#8330) a step is trainable when its contract says so (`stepcontract.every-step-declares-six`). Built
  paths: Kraken line reader (`start_kraken_training`, here and on Hugging Face), regions (`start_regions_training_here`), vision LoRA
  reader (`start_vision_lora_training`), modernisation student (`modernization_set`, `modernization_student`). Other steps: **[GAP]**.
- `training.what.per-script-and-hand` — **[GAP]** (#8330) a run names a step, a script and optionally a hand; the set is drawn from lines of that
  script and hand (the line's script and hand attributes, `languages-scripts-signs.md`, `read-any-hand.md`). Today a set is drawn by
  pages and language.
- `training.data.checked-only` — **[PARTIAL]** (#8330) a line is a lesson only when it is *checked*: its counting reading was made or chosen by
  the owner (`kraken_set.PERSON`, `source.reading.correct-a-line`, `reading.choose`), or an open model's reading that a person or a
  checker has confirmed (`check.verdict`). A closed (hosted) model's reading that nobody checked is **never** a lesson. Built: the
  person-only set (`PERSON_FLAGS`, `not_by_a_person`) and the left-out flags (`empty`, `null`, `rejected`); **[GAP]**: the open-model-checked
  path, and the explicit refusal of closed-unchecked lines with a count in the manifest (the same refusal the test corpus makes,
  `test-corpus.md` rule 3).
- `training.data.origin-recorded` — **[PARTIAL]** (#8330) each line in a set records its origin: `person` (owner), `open-model-checked` (model id
  and who checked), never `closed-unchecked`. The manifest counts lines per origin (built for model vs person,
  `lines_checked_by_a_person`); the per-line origin and the open-model-checked count are **[GAP]**. The model's card carries the counts
  (`model_nodes._set_counts`).
- `training.data.split-is-stable` — **[PARTIAL]** (#8330) engine built, app part **[GAP]**: the held-out split is by page: `held_out.falls_held_out(page_id, salt)`, one page in
  `SHARE` (10), drawn once at the page's first correction and kept in `recipe/held-out.json`. A page a card's `held_out` names stays
  held out; a page an adopted model trained on is never held out. Adding lines never moves a page across the split. A hand or script
  with too few held-out pages is shown as "not measurable yet" (section 2), never padded from training pages.

## 2. The window

One row per step; under it, one row per model of that step; under it, one row per version. All read from engine state; the app keeps
no copy (`../ui/training-window.md`, one mechanism).

- `training.window.tree-read` — **[GAP]** (#8330) `GET /training/tree` returns step -> model -> versions for the open project, built from
  `model_nodes.model_nodes`, the step contracts and the recipe's adopted ids (`{"trained": id}`). Same shape to the app, MCP and CLI.
- `training.window.row-data` — **[PARTIAL]** (#8330) each model row shows the data it would train on, counted by the engine: lines, pages,
  hands, languages, and the held-out split (pages held out, lines held out). Built: `/training/preview` (`preview_training_set`) and
  the card's `training_set` counts; hands and languages per row **[GAP]**.
- `training.window.score-vs-current` — **[PARTIAL]** (#8330) the measured score of the model against the step's current model on the same held-out
  lines, CER per script and hand with its range (`measure.error.per-step-hand-project`). Built: `evaluation.py` scores trained against
  out-of-the-box readers on held-out pages under every normalisation policy and appends to the card's `evaluations`, read by
  `GET /api/evaluation/scores`. Per script and hand: **[GAP]**.
- `training.window.cost-time` — **[PARTIAL]** (#8330) cost and time estimate before the start, per place. Built: the start sheet
  (`start_sheet`: `PLACES` this Mac, Hugging Face, the cluster, minutes measured from past jobs). Money for Hugging Face: shown from the
  sheet; never invented when no job has run (a dash).
- `training.window.where-it-runs` — **[PARTIAL]** (#8330) engine built, app part **[GAP]**: the row names the place: this Mac, the cluster (`acenet`), Hugging Face (`huggingface`).
  Nothing leaves the Mac until the person starts a run that needs it (`training.place.nothing-leaves-until-train`).
- `training.window.states` — **[GAP]** (#8330) a row is in exactly one state, each with its words: *no data* (no checked lines, dash score);
  *too little data* (below the step's minimum, with the count); *ready* (data and an estimate, Train enabled); *training* (phase, elapsed,
  Stop); *trained, not measured* (a card, no evaluation); *measured* (score vs current, with the verdict); *adopted* (a recipe step names
  it); *failed* (the reason from `training_job_status`). No other state, no blank row.
- `training.window.loove-prior` — **[GAP]** (#8330) a base model with no measurement shows the Loove coverage band for the project's languages
  as a prior, labelled "tokenizer coverage, not how well it reads" (`loove-coverage.md`, section 1). A measurement replaces it; the two
  are never shown as one number.

## 3. Actions

- `training.act.train` — **[PARTIAL]** (#8330) engine built, app part **[GAP]**: start a run from the start sheet; progress is one Activity row (`training.run.one-row-in-activity`).
- `training.act.stop` — **[PARTIAL]** (#8330) engine built, app part **[GAP]**: `POST /training/jobs/{id}/cancel` (cancels the Hugging Face Job too). The run leaves no half-landed
  model: a cancelled run writes no card.
- `training.act.compare` — **[PARTIAL]** (#8330) two versions of a model (or a model and the current one), scored on the same held-out lines:
  CER per script and per hand, and the **lines that changed** (line id, before, after, reference), best and worst first. Built: the
  evaluation job's scoring and the A/B table for readers (`training.ab.*`); the per-line changed list and per-script/hand cut: **[GAP]**.
  A version trained on a page that is in the compared set is refused with the page named (`evaluation.py` already refuses it).
- `training.act.adopt` — **[GAP]** (#8330) put a model into a recipe step as `{"trained": id}`, only when measured and the gate allows it
  (`loopstate.switch-only-when-measured-better`); one audited, undoable action that records the old model.
- `training.act.roll-back` — **[GAP]** (#8330) restore the step's previous model from the audit record. The trained model stays in the project.
- `training.act.in-every-surface` — **[GAP]** (#8330) each action is an engine route and an MCP tool; the app, MCP and the command line share it.

## 4. Where models live

- `training.store.in-the-project` — **[PARTIAL]** (#8330) engine built, app part **[GAP]**: a model trained for a project lands in its package: `models/<folder_name(id)>`
  (`project_models.model_folder`; Kraken record via `kraken_record`, MLX build via `mlx_dir`, the LoRA adapter beside it), so the model
  travels with the project and shows in it (`ids` listed by `kraken_ids`, `mlx_ids`).
- `training.store.shared-downloads` — **[PARTIAL]** (#8330) engine built, app part **[GAP]**: downloaded readers and base models are in the engine's model store (Settings), not in
  the project, and have no training card; the window lists them only as a step's current model or a base.
- `training.store.make-global` — **[PARTIAL]** (#8330) engine built, app part **[GAP]**: `project_models.make_global` copies a project model, card and weights, into the global store;
  the project keeps its copy; an existing global id is never overwritten (`FileExistsError`); the card gains `made_global_from`.
- `training.store.export-with-card` — **[PARTIAL]** (#8330) a model leaves as weights plus its card (what it trained on by count and origin, the
  held-out set, the scores, the licence, the place). Only a card saying `not_for_release: false` may be published
  (`project_models._may_publish`); training asks and defaults to not for release. The export action in the window and the packaged
  card file: **[GAP]**. Lines of the owner's private sources never go into an exported card, only counts.

## 5. Test-corpus link and Loove

- `training.corpus.heldout-benchmark` — **[GAP]** (#8330) a set of the test corpus with `split: test` (`test-corpus.md`, `set.yaml`) can be the
  benchmark of a step: the compare action takes "the project's held-out lines" or "corpus set X", and the score says which. A corpus
  set is never trained on unless `use: train` and `checked: true` (`test-corpus.md`, rule 7); a set used as benchmark is never a
  source of lessons for the model it measures.
- `training.corpus.set-matches-step` — **[GAP]** (#8330) the window offers the corpus sets whose `suits` (languages, scripts, material, hands)
  match the step's script and hand (the same keys as recipes).
- `training.corpus.loove-prior` — **[GAP]** (#8330) see `training.window.loove-prior`; the prior is for choosing a base before any
  measurement, never a score.

## 6. Tests

All through the real route or action, not the helper alone.

- View-model tests (app, `FicheroTests/`), one per row state of `training.window.states`: no data, too little data, ready, training,
  trained-not-measured, measured, adopted, failed; each asserts the words, the enabled buttons and the dash where nothing is measured.
- Engine tests (`fichero-server/tests/unit/training/`):
  - `test_training_data_checked_only`: a library with owner-corrected, open-model-checked, open-model-unchecked and closed-unchecked
    lines yields a set with the first two only; the manifest counts the others as left out, by reason.
  - `test_training_data_origin_recorded`: every line in the set's pairs carries its origin; the manifest's counts equal the pairs'.
  - `test_training_split_stable`: after adding corrected pages, no page that was held out becomes training and no trained-on page
    becomes held out; the same salt and page id give the same side across runs.
  - `test_training_tree_route`: `GET /training/tree` returns step -> model -> versions for a project with two versions of a reader.
  - `test_training_compare_changed_lines`: two versions on the same held-out lines return CER per script/hand and the changed lines;
    a version trained on a compared page is refused.
  - `test_training_adopt_and_roll_back`: adopt names `{"trained": id}` in the recipe step; roll back restores the previous model.
  - `test_training_export_card_refuses_unreleased`: a card with `not_for_release` true or missing is not exported for sharing.

## 6a. What the person sees

- **Opens:** the Training window, from the Window menu and from a recipe step's "Train a model" button; it opens on the training tree.
- **Empty:** a project with no checked lines shows an empty tree with one line: "No checked lines yet. Check lines to train on them." Scores are a dash.
- **Loading:** rows show "Loading" until the tree route answers; a row never shows a zero for a score not yet measured.
- **Error:** a failed tree read or run shows the error words and a Retry button on that row only; other rows stay usable.
- **Acceptance:** the person opens the window, sees each step's models and versions with data counts, score against the current model, cost and place; can train, stop, compare, adopt and roll back; every row state of `training.window.states` has its words, tested in `FicheroTests/`.

## 7. Build steps

Each is one step, engine before app, tests first.

1. **Spec** (this file).
2. **Data selection (engine).** Checked-only selection with origins (`kraken_set`, `line_pairs`): the open-model-checked path, closed-unchecked
   refusal with counts, per-line origin in the manifest and pairs, per script and hand filters. Extends `kraken_set`; no second builder.
   Tests: `test_training_data_*`, `test_training_split_stable`. (`training.data.*`, `training.what.per-script-and-hand`)
3. **The tree (engine).** `GET /training/tree` and the row states, from `model_nodes`, the step contracts, `held_out` and the start sheet;
   OpenAPI, MCP and capability reference regenerated. (`training.window.tree-read`, `.row-data`, `.states`)
4. **Compare (engine).** Per-script/hand CER and changed lines on a held-out set or a corpus set, on `evaluation.py`.
   (`training.act.compare`, `training.corpus.*`)
5. **Adopt and roll back (engine).** The audited switch on the recipe step, behind the gate. (`training.act.adopt`, `.roll-back`)
6. **Export and share (engine).** Weights plus card export; `make_global` from the window. (`training.store.export-with-card`)
7. **The window (app).** The tree as rows, the states, the actions, the compare view, the Loove prior; view-model tests for each state;
   iPad as the Mac's, iPhone as a list (`../ui/training-window.md`, `training-window.small-screens`).
8. **Loove prior (engine + app).** After `loove-coverage.md` build step 1 (cache) lands. (`training.window.loove-prior`)
9. **Manual page** "Training a model for a step".

## 8. What is reused, not rebuilt

`held_out.py` (the split), `kraken_set.py` and `line_pairs.py` (the sets), `evaluation.py` (the one CER and the refusal of trained-on
pages), `start_sheet.py` (places and estimates), `model_nodes.py` (the nodes and cards), `project_models.py` (where a model lives,
`make_global`), `landing.py` and `mlx_landing.py` (cards), `loove-coverage.md` (the prior).

## 9. Questions for the owner

1. Is the training tree its own window, or the Recipes window's Teach view (`../ui/training-window.md` records the second, ruled
   2026-12-10)?
2. Is an open model's reading, confirmed by a person's "check" click, a lesson on a par with the owner's own corrections, or weighted or
   labelled apart in the card?
3. The minimum checked lines and held-out pages for a step to show a score, per step kind.
