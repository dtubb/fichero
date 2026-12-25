# Ground truth — marked by hand, shown in the sidebar, feeding training and the bake-off — Design Spec (#4947, #5404)

> Milestone: source-model (the spec set's one milestone; the training half's issues sit in `remote-compute`)
> Manual: TBD — a "Ground truth" section: what marking a line, a page or a reading as ground truth means, where the
> marked things are listed (the Ground Truth smart folders in the sidebar), and how they are used (training, the
> bake-off, measuring a model).
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-11-18** (the reviewer, from the owner's direction of 2026-11-18;
> the owner approves). Facts read from `origin/integration` d01807cd12, file and line, nothing run; the inventory is in
> `reviews/2026-11-18-runner-review-2.md` §D. A COMPANION of `source/readings-and-apparatus.md` (readings and their
> makers), `source/checking.md` (verdicts), `source/formats-and-training.md` (training sets), `compute/training-and-evaluation.md`
> (what trains and how it is scored), `ui/search.md` (smart folders) and `ui/models-and-compute-window.md` (the trained
> models' rows). This file owns ONE thing: what ground truth IS in Fichero, how a person marks it, where it shows, and the
> one rule every consumer reads.
> Tags: **[OK]** built and pinned · **[PARTIAL]** exists in part · **[GAP]** designed, not built · **[BROKEN]** built and
> contradicting the line. Every non-[OK] line cites an issue.

## Intent (the design)

A person says "this is right" once, on the thing they checked (a line's reading, a region, a whole page's pass), and
Fichero remembers it as ground truth: it is listed in the sidebar under Ground Truth, by kind (lines, regions, pages,
names, statements), so the person always knows how much truth the project holds; every training set, every bake-off
and every measurement reads the SAME rule for what counts; a model never teaches on it as if it were its own, and a
model's verdict never overrules it. Imported transcriptions (PAGE, ALTO, TEI) are not truth until a person says so.

## Prior art

- **Transkribus** and **eScriptorium**: a page or line has a "ground truth" status set by a person; training sets are
  built only from those; the count of GT pages is shown per document. We adopt the explicit mark and the per-kind count.
- **HTR-United** and the open HTR corpora: ground truth is a dataset with provenance and a licence; we keep the
  provenance (`human`, the person, the date) on the mark and export it as such (`source/formats-and-training.md`).
- **Label Studio / Prodigy**: "accepted" annotations are a filter, not a copy. The sidebar's Ground Truth folders are
  smart folders (a saved search), never a second store.

## What exists today (read 2026-11-18)

- **The rule.** `models/segments.py:666-673` `made_by_a_person`: a pass counts when `provenance_kind == "human"` or
  `SegmentPass.ground_truth` is true. The bake-off (`recipes/bakeoff.py:310-346`), the evaluation
  (`training/evaluation.py:288-312`, `checked_pass`, `trust_of`) and the person training set (`training/kraken_set.py:318`,
  teacher `PERSON`) all read it.
- **The mark.** `PUT /api/segments/passes/{pass_id}/ground-truth` → `segment.pass_ground_truth`
  (`api/routes/document/segments.py:1185-1201`, undoable): a whole PASS of a page. The app reads the flag
  (`fichero/fichero/Models/Segment.swift:315-316`) but offers no control to set it.
- **Corrections.** `POST /api/segments/{id}/correct` (`api/routes/document/segment_readings.py:992`) makes a human
  reading; `POST .../readings/choice` (`:956-960`) chooses one, a person only. A corrected or chosen line counts
  (`kraken_set.py:41-46`).
- **Verdicts.** `checking/verdicts.py:18-30`: a person's verdict outranks a model's; a model's reject leaves a line out
  of a set; a passing line gets no verdict.
- **Not truth.** Imported passes keep the file's provenance (`segments.py:1197-1199`); the markup check ✓/✓✓/✓✓✓
  (`markup.check.cycle`) is a rating, read by no training set; a teacher pick excludes `human` passes
  (`recipes/train_offers.py:207-212`).
- **Nothing lists it.** No saved search, smart folder or sidebar node filters on ground truth or provenance
  (`ui/search.md` `search.smart-folders-as-sidebar-folders` [PARTIAL] #4114; the search routes and the Swift sidebar
  builders have no such filter).

## The design

1. **One mark, three grains.** Ground truth is marked on a reading (a line: "this reading is right"), on a region or
   table segment ("this shape is right"), or on a page's pass ("every line here is right"). The line mark is the one
   people use; the page mark is a shorthand for every line of the pass; the region mark is for layout training.
   `source.reading.ground-truth-is-a-reading` ([PARTIAL] #4947) is this line grain.
2. **One rule, one function.** `made_by_a_person` grows to the reading grain and is the ONLY rule: the bake-off, the
   evaluation, every training-set builder and the sidebar's smart folders call it. A model never writes it.
3. **Shown in the sidebar.** A Ground Truth group under the project holds one smart folder per kind: Lines, Regions,
   Pages, Names, Statements, each with its count; opening one lists the marked things (the segment list for lines and
   regions, the pages list for pages, the entity and claim tables for names and statements). They are saved searches with
   a `ground_truth` filter, built in by the engine for every project (`search.smart-folders-as-sidebar-folders`).
4. **Marking by hand, where the person is.** The Reader's and the segment editor's line verbs gain "Mark as Ground
   Truth" (and its undo, "Not Ground Truth"); the page's context menu "Mark This Page's Reading as Ground Truth"; a
   region's menu the same; a chord through the command table. Correcting a line marks it (a correction IS the person's
   word, `source.reading.correct-a-line`); choosing a reading marks it; a markup check ✓✓✓ does NOT (it stays a rating,
   unless the owner rules otherwise: open question 1).
5. **Feeding training and measuring.** A training set's "person" teacher is the ground-truth set, by kind: lines →
   Kraken reader and vision LoRA; regions → YOLO; names → the names tagger (when one exists, #5536); statements → the
   statement grammar (later). The bake-off's reference and the evaluation's held-out pages are drawn from the same set;
   a model is never measured on lines it trained on (`training.set.held-out-never-trained`). The Models and Compute
   window's Trained here rows say how much ground truth each model was trained on (`models.ground-truth.counts`).
6. **Honest counts.** A smart folder's count is the count the training offer uses ("Train on your 312 corrected lines",
   `recipes/train_offers.py`), so the person sees the same number in the sidebar and in the Train offer.

## Behaviours

- `truth.rule.one-function` — **[PARTIAL]** (#4947, #5404; built: `made_by_a_person` for a pass, read by the bake-off,
  the evaluation and the person training set; not built: the reading and region grains, the sidebar reading it) every
  consumer of "is this right" calls `made_by_a_person` (or its reading-grain sibling); a grep of the engine for a second
  rule finds none. *Test:* `fichero-server/tests/unit/recipes/test_import_ground_truth.py`,
  `fichero-server/tests/unit/training/test_train_on_the_persons_corrections_5700.py` (extend: the three grains, one rule).
- `truth.mark.on-a-reading` — **[PARTIAL]** (#4947; `source.reading.ground-truth-is-a-reading` owns the data model) a person
  marks a reading as ground truth (`PUT /api/segments/{id}/readings/{reading_id}/ground-truth`, an undoable action with
  the person and the time), and a correction or a chosen reading is marked by that act. Ruled 2026-11-21 (owner): the
  person is anyone correcting as they work (the owner, a student, a research assistant), and what they started from does
  not matter: a model's transcription corrected by hand is a person's reading; no figure waits on a paid expert. The
  blind-hands benchmark reads this mark (`hands.truth.reference-is-a-persons-or-says-so`, `source/read-any-hand.md`).
  Built: the action `reading.ground_truth` and its route, which store the person and the time, clear the other marks at
  the same kind and level, refuse a model and undo to the previous mark; a marked counting line has the maker `marked` in
  `training/kraken_set.line_makers`. Not built: a correction or a chosen reading marked by that act, the app's control,
  the page's pass mark marking each of its readings. *Test:* `fichero-server/tests/unit/api/test_ground_truth_is_a_reading.py`
  (marking a reading makes the line count for the person set; a model's write never sets the flag). Not yet: (#8185, source model review 2026-12-19) the transitions, a pass mark's snapshot among them, are truth.mark.one-transition-table.
- `truth.mark.on-a-region` — **[PARTIAL]** (#5525) a region or table segment is marked ground truth the same way; the YOLO set
  (`training/yolo_set.py` `persons_regions`) reads the mark beside provenance `human`. Built: the action
  `segment.ground_truth` (#4947) and its route `POST /api/segments/ground-truth` mark one region or many (a page's regions or a
  selection), store the person and the time, refuse a model and a line, and undo to the previous marks. Not built: the
  mark on `SegmentRead`, the app's controls. *Test:* `fichero-server/tests/unit/api/test_ground_truth_is_a_region.py`.
- `truth.mark.on-a-page` — **[PARTIAL]** (#4947; built: `segment.pass_ground_truth`, the route and the undo; not built:
  the app's control) the page's pass mark exists and the Reader's page menu offers it.
- `truth.mark.imports-are-not-truth` — **[OK]** (#4947) an imported PAGE, ALTO or TEI pass keeps its file's provenance
  and counts as truth only once a person marks it; the bake-off names the unmarked imports
  (`recipes/bakeoff.py:324-333` `unmarked_import_pages`). A person marks an import in one of two ways: afterwards, with
  the pass mark, or at import, by answering that the files are corrected (`ground_truth` on the import routes, a
  certified import), which keeps `external_import` as who made the pass and sets its mark. An import without that
  answer, a reimport of a file once certified included, is an ordinary import and is unmarked; what each path marks is
  in `truth.mark.one-transition-table`. *Test:* `fichero-server/tests/unit/recipes/test_import_ground_truth.py`.
- `truth.mark.import-offers-ground-truth` — **[PARTIAL]** (#8342; built: the field; not built: the app's question) an import
  whose files brought text and was not answered as corrected says so in its answer: `ground_truth_offered` is true on the
  import response (`readings` above zero and `ground_truth` false), false when the file had no text or the import was
  already marked. The app is to ask once, for the whole set, "these are corrected: count them as ground truth", and answer
  with the import's `ground_truth` or `PUT /api/segments/passes/{id}/ground-truth`; nothing marks the pages until the
  person says yes (`truth.mark.imports-are-not-truth`). *What the person sees (not built):* after such an import, one
  question over the set with Yes and Not now. *Test:* `fichero-server/tests/unit/recipes/test_import_offers_ground_truth_8342.py`.
- `truth.mark.never-by-a-model` — **[PARTIAL]** (#5404; `source.check.model-never-a-person` owns it) no model call, check or
  recipe step sets the mark; a model's verdict never outranks a person's (`checking/verdicts.py:18-21`). *Test:*
  `fichero-server/tests/unit/training/test_person_reject_outranks_model_confirm_6327.py`. Not yet: (#8185, source model review 2026-12-19) the cited test pins verdict precedence, a different rule from who may set the mark. The pass mark (`_action_pass_ground_truth`, `api/routes/document/segments.py`) writes `SegmentPass.ground_truth` with no check of who asks, where the region mark refuses a non-person (`ChoiceNeedsAPerson`); a non-person action context reaching the pass action marks a whole pass. Built with `truth.mark.person-only-at-every-grain`. **Not built 2026-12-24 (#8185):** the segments route lists a pass through `page_segments`, in `segment_order_key` order (`source.store.one-resolver`); this behaviour is unchanged.
- `truth.mark.person-only-at-every-grain` — **[GAP]** (#8185, #4947; source model review 2026-12-19) the reading mark, the region mark and the
  pass mark each refuse a non-person in the action itself (`ChoiceNeedsAPerson`), not in its route alone, so no entry
  point (route, CLI, MCP, recipe step, agent) can set or clear a mark for a model. Acceptance: the same actor cases (a
  person, a model, a recipe step, an import, an agent) are run against all three actions; only the person's writes,
  and each refusal leaves the mark as it was. *Test (to write):*
  `test_ground_truth_person_only_every_grain_8185.py`.
- `truth.mark.one-transition-table` — **[GAP]** (#8185, #4947; source model review 2026-12-19: `truth.mark.on-a-reading` and
  `source.reading.ground-truth-is-a-reading` stated the transitions twice) the transitions of the mark are stated once, in this
  rule, and `source.reading.ground-truth-is-a-reading` points here. A person marking a reading marks it and clears
  the other marks at its kind and level; a person correcting a reading or choosing one (`reading.choose`) marks the
  corrected or chosen reading by that act; a person marking a pass marks each reading the pass holds at that moment,
  a snapshot, so a reading a model adds to the pass later is not truth until a person marks it; a later mark at the
  same kind and level supersedes the earlier; undo puts back the previous mark as it was; a person's reject of a
  marked reading clears its mark. An import is one of two paths (`truth.mark.imports-are-not-truth`, #8185
  source-ready edits 2026-12-20): a certified import, the importing person's explicit answer that the files are
  corrected, marks the pass it makes as a pass mark does, a snapshot of the readings that import wrote and no others;
  an ordinary import, a reimport of a file once certified included, writes its readings unmarked, carries no mark over
  from an earlier import of the same file, and leaves the earlier pass's marks where they were. The trainer's and the
  bake-off's person sets hold exactly the marked readings after each of these.
  Acceptance: each transition run in turn on one page, the trainer's and the bake-off's sets read after each, a correction
  that adds only a combining mark among them, a certified import (the sets gain exactly the readings it wrote), a model
  then adding a reading to that pass (not in the sets), and an ordinary reimport of the same file (the sets unchanged,
  none of its readings marked). *Test (to write):*
  `test_ground_truth_transitions_8185.py`.
- `truth.sidebar.smart-folders-per-kind` — **[GAP]** (#4114; `search.smart-folders-as-sidebar-folders` owns the
  mechanism) every project has a Ground Truth group with Lines, Regions, Pages, Names and Statements smart folders, each
  badged with its count, each a saved search with the `ground_truth` filter the engine seeds; opening one lists the marked
  things in the kind's own view. *Test (to write):* a seeded project with three marked lines shows Lines (3); marking a
  fourth updates the count through the change stream. Not built: needs the sidebar smart-folder mechanism (`search.smart-folders-as-sidebar-folders`, #4114); no engine search filter `ground_truth` exists.
- `truth.sidebar.count-is-the-offers-count` — **[GAP]** (#5440) the Lines folder's count equals the number the Train
  offer names and the bake-off's "N corrected lines on M pages" (`recipes/bakeoff.py` `MIN_LINES`, `MIN_PAGES`). Not built: needs the Lines smart folder in the sidebar; the offer's count is `bakeoff.ground_truth`.
- `truth.feeds.training-and-the-bake-off` — **[PARTIAL]** (#4947, #5894; built: the person set for Kraken, the bake-off's
  reference, the evaluation's held-out pages; not built: the bake-off's reads as training lines
  (`compute.tune.bakeoff-reads-become-training-lines` [GAP]), names and statements sets) every training set's person
  teacher and every measurement's reference are the ground-truth set of the kind, by the one rule, held-out pages never
  trained on. *Test:* `fichero-server/tests/unit/training/test_train_on_the_persons_corrections_5700.py`,
  `fichero-server/tests/unit/training/test_bakeoff_dataset_5894.py`.
- `truth.measure.every-model-scored-per-step` — **[PARTIAL]** (#6749, #4947; ruled 2026-11-30, owner: ground truth scores
  EVERY model that ran on a recipe step; built: the reading step; not built: the other steps' scorers) the engine answers,
  for one recipe step, a table with one row per model that ran on that step's ground-truth pages (the pages the one rule
  `made_by_a_person` marks, the same pages the bake-off reads). Each row has the error rate (CER, from the bake-off's own
  scorer, `recipes/bakeoff.py` `_scored_row`; there is no second scorer), the speed (pages an hour, measured) and the
  cost per 1000 pages (nothing for a model on this Mac, the price list for a hosted one). A model with no measurement on
  these pages is listed with why and never given a figure. The table NAMES the cheapest model within the project's
  noise band of the best (`recommend`, one rule; `training.regression.noise-band-one-number`) and PROPOSES it, in words;
  it never changes the recipe by itself. A step with no scorer yet is refused naming the steps that have one.
  *Test:* `fichero-server/tests/unit/recipes/test_step_table_6749.py` (a table of three models: each row's error rate,
  speed and cost per 1000 pages; the cheapest within the band proposed; an unmeasured model listed with why; an unknown
  step refused).
- `truth.export.carries-provenance` — **[GAP]** (#4946, #4947; `source/formats-and-training.md` `source.train.ground-truth`
  owns the format) an exported training set or PAGE XML says which lines are ground truth and by whom. Not built: needs the export format decision in `source/formats-and-training.md`.

## Build order

### Stage 1 — The mark and the rule

#### Step 1.1 — One rule for three grains, one transition table (#4947, #8185)
- Behaviours: `truth.rule.one-function`, `truth.mark.one-transition-table`
- Tests: fichero-server/tests/unit/recipes/test_import_ground_truth.py (extended), test_ground_truth_transitions_8185.py (to write)
- Size: S

#### Step 1.2 — Ground truth on a reading, a region and a page, marked by a person only (#4947, #5404, #8185)
- Behaviours: `truth.mark.on-a-reading`, `truth.mark.on-a-region`, `truth.mark.on-a-page`, `truth.mark.never-by-a-model`, `truth.mark.person-only-at-every-grain`
- Tests: fichero-server/tests/unit/api/test_ground_truth_is_a_reading.py (the reading grain), fichero-server/tests/unit/api/test_ground_truth_is_a_region.py (the region grain), test_ground_truth_person_only_every_grain_8185.py (to write), fichero-server/tests/unit/training/test_person_reject_outranks_model_confirm_6327.py
- Depends on: 1.1
- Size: M

### Stage 2 — The sidebar

#### Step 2.1 — Ground Truth smart folders per kind, with counts (#4114)
- Behaviours: `truth.sidebar.smart-folders-per-kind`, `truth.sidebar.count-is-the-offers-count`
- Tests: fichero-server/tests/unit/recipes/test_import_ground_truth.py (the counts the folders show; the seeded saved searches' test to write in fichero-server/tests/unit/api/)
- Depends on: 1.1
- Size: M

### Stage 3 — Feeding training, the bake-off and the export

#### Step 3.1 — One set feeds every trainer and measure; every model scored per step (#5894, #6749)
- Behaviours: `truth.feeds.training-and-the-bake-off`, `truth.measure.every-model-scored-per-step`
- Tests: fichero-server/tests/unit/training/test_train_on_the_persons_corrections_5700.py (extended), fichero-server/tests/unit/training/test_bakeoff_dataset_5894.py, fichero-server/tests/unit/recipes/test_step_table_6749.py
- Depends on: 1.1
- Size: S

#### Step 3.2 — Exports carry the ground truth's provenance (#4946)
- Behaviours: `truth.export.carries-provenance`
- Tests: fichero-server/tests/unit/remote_read/test_read_package.py
- Depends on: 1.1
- Size: S

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | the Mark as Ground Truth verbs enable on a reading, a region, a page; the folders' counts render as served | `fichero/Tests/Unit/general/Views/Sidebar/` (to write) |
| Backend (pytest) | y | one rule, three grains; imports are not truth; a model never marks; the seeded smart folders and their counts; the person set equals the marked set | the files named above |
| MCP | y | `fichero_segment_readings` carries the mark; the training set preview counts it | `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | n | — | — |

## Open questions for the owner

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: no; "Mark as Ground Truth" is its own verb. **Does ✓✓✓ (the markup check's third state) mark ground truth?** Recommended: no; it stays a reading aid, and "Mark
   as Ground Truth" is its own verb, so a count in the sidebar is never a guess.
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: yes, the same mark. **Names and statements:** is a confirmed entity or an accepted claim ground truth for the tagger and the grammar, or
   only for the knowledge graph? Recommended: yes, the same mark, so #5536's names tagger has a set the day it exists.
