# Source Model — Segment actions: run a recipe step on the selected segments — Design Spec (#6069)

> Milestone: segment-editor
> Manual: the user manual's "Editing the lines" section (tracked by `segment-editor.md`) gains Run Step ▸ once built.
>
> Design-led (Testing Constitution). The owner owns this intent; tests enforce it; code makes them pass.
> **Status: DRAFT — written 2026-11-24 from the owner's scope comments on #6069 (promoted from later to now; the automatic re-run added in scope the same day).** Companion to `segment-editor.md` and `segment-editor-crud.md`, which it does not change.

## Intent

A person selects one or more regions, lines or words, in the segment editor, the Source pane, the Reader or the Segments list, and runs any recipe step that can run at that level on just the selection: Read, Re-read with another model, Translate, Find names, and the others the recipe has. The doors are the context menu (Run Step ▸ each step, with its model and Choose Model…), the menu bar, a key that runs the last step again, and an icon in the segment editor toolbar. Every door makes one call, `POST /api/recipes/project/start` with `steps` (the recipe's step ids) and `segments` (segment ids). The run is a recipe run in Activity, scoped to the selection. Each run writes a new pass and never overwrites the person's reading. After a segment is edited, the steps that read it re-run on it by themselves: local steps after a short pause, a paid cloud step never run unasked and its line marked out of date.

## Behaviors

- `segment-actions.run-step-on-selection` (#6069) [PARTIAL] — Start takes `segments` with `steps`: the recipe runs only those steps, only on those segments (the engine's `segments` selection, `workflows/selection.py`), and Activity shows the run as those steps on the pages the segments are on. *Built (engine):* `fichero-server/tests/unit/recipes/test_run_step_on_segments_6069.py` runs Read on two lines of an imported page through that exact call; the line beside them is not read; the page's text is untouched. *Not built:* the doors in the app (context menu, menu bar, key, toolbar icon), each step's model and Choose Model… in the menu, Activity naming how many segments a run covers.
- `segment-actions.step-that-cannot-run-says-why` (#6069) [PARTIAL] — a step that cannot run at the selection's level (a page-level step on a line) is refused in words before anything runs, never run on the whole page ("Find Names runs on pages, not on a line"). *Built (engine):* the same test file. *Not built:* the step shown disabled in the menu with that reason.
- `segment-actions.every-run-is-a-new-pass` (#6069) [OK] — a run on a selection writes a new reading on each segment (the working text is the person's choice); it never overwrites the reading that was there. *Built (engine):* the same test file reads the line again and finds both readings (`fichero-server/tests/unit/recipes/test_run_step_on_segments_6069.py::test_each_run_is_a_new_reading_and_the_earlier_one_stays`).
- `segment-actions.run-step-in-every-menu` (#6069) [PARTIAL] — Run Step ▸ is in the right-click menu of the segment editor canvas, the Reader's lines, the Order list and the Segments pictures, and on a sidebar/Items selection; each item names its step and the count it will run on ("Run Read on 2 segments", "Run Read on 3 pages"). *Built (app):* `RunStepOnSegmentsMenu` and `RunStepAgainOnSelectionMenu.itemTitle`, pinned by `RunStepOnSegmentsTests` (the item's words; the menu is offered on every selection, whether or not the project has steps, as on pages, with Run Step… to say why when none is listed; steps with the same name are told apart by their own steps, "Modernizacion (modernize, 1 of 2)"; the folder, page and segment menus read the steps again as they appear). *Not built:* the Inspector's segment rows and the Source list carry no Run Step; the menu bar, key and toolbar doors; each step's model and Choose Model…; the app's menu is not driven by a UI test.
- `segment-actions.run-step-lists-every-step-run` (#7327) [PARTIAL] — `redo_steps` in `GET /api/recipes/project` lists every step this project ran (from Start, the Run Step sheet, a folder or a selection), each once, in the order the recipe runs them (#8116: a step run by itself sits where the recipe runs it, not at the head), steps the recipe does not have last; the engine records them in the started record (`ran`), so Run Step ▸ on every surface runs one again in one choice, with **Run Step…** below the divider. *Tests:* `test_a_step_run_by_itself_is_listed_once_in_the_recipes_order_7327` (fichero-server/tests/unit/recipes/test_step_rerun_on_folder.py). Not yet: (#8185, source model review 2026-12-19) `_project_setup_view` (`api/routes/system/recipes.py`) joins every planned workflow with the recorded runs and then removes repeated step tuples, so the list can offer a step that never ran and can tell a grouped workflow apart from its own steps run one by one; the cited test runs the whole recipe first and misses a fresh project where one step ran alone. Built when the list is the recorded executions only, ranked by recipe order; tested with a partial first run, grouped steps, a step removed from the recipe and the same target run twice.
- `segment-actions.menus-offer-steps-in-run-order` (#8116; owner 2026-12-18) [PARTIAL] — every menu that offers steps to run (page, folder and segment context menus, Run Step ▸, the run sheet's Step menu) lists them in the order the recipe runs them, because all read the one `redo_steps` list. *Tests:* `test_the_steps_to_run_again_are_in_the_order_the_recipe_runs_them_8116` (fichero-server/tests/unit/recipes/test_step_rerun_on_folder.py), `RunStepOnSegmentsTests.namesKeepTheListsOrder`. Not yet: (#8185, source model review 2026-12-19) `RunStepOnSegmentsTests.namesKeepTheListsOrder` checks one list's order; no test opens the page, folder and segment menus, Run Step ▸ and the run sheet and compares them.
- `segment-actions.menu-names-are-the-step-names` (#6069, #6052) [BROKEN] — app and engine; design review 2026-12-10, DRAFT until the owner rules (`recipe-designer.md`, "The names a person sees"). The items of Run Step ▸ on segments, on pages and on a folder, and the Step menu of the run sheet, are named by `redo_steps[].name`, which the engine fills with the shipped workflow's name: a person who chose Normalise › Modernised and Translate › English in Set Up is offered "Run Modernización (Spanish) (translate-transliterate-normalise, 1 of 2) on 2 segments" and "… 2 of 2", and Read is offered as "Run Transcribe (Kraken)". Proposed: each item is the step's one name as Set Up shows it, a run per target its target's name ("Run Modernise on 2 segments", "Run Translate into English on 2 segments", "Run Read Each Line on 3 pages"), from the `name` the engine serves (`recipes-run.names.every-run-answer-carries-the-step-name`); the run sheet's Step menu lists the same names in the recipe's order; no item holds a workflow's name, a step id or "1 of 2", and `distinctNames` goes once names cannot collide. When built, this replaces the "told apart by their own steps" wording of `segment-actions.run-step-in-every-menu`. Acceptance: with Read, Modernise and Translate into English in the recipe, the three menus and the sheet list exactly those three names. *Tests (to write):* the item titles in `RunStepOnSegmentsTests`; `test_redo_steps_are_named_by_the_step` in fichero-server/tests/unit/recipes/.
- `segment-actions.input-reading-is-chosen-and-says-what-it-read` (#7112) [PARTIAL] — app and engine; proposed 2026-11-28, question 7 of `docs/contributor_manual/reviews/2026-11-28-view-choosers.md`, with the step as its batch 9. A step that reads a segment's TEXT (Translate, Normalise, Find names, a correcting step) run on selected segments reads, for each segment, its CURRENT reading by default: the reading that counts, at the working text's level (`source.reading.chosen-is-worked-out`; as written until `source.editor.levels-section-and-working-text` lets a person change the working text). The one-click entries of Run Step ▸ run with that default. The menu's last entry, **Run with Another Reading…**, opens a sheet with the step, the count and one line "Reads: the current reading ▾", whose menu lists the other readings the selection has, by level and by maker ("Modernised", "Kraken, Nov 7"), each with how many of the selected segments have it. Start takes the choice as `input_reading` beside `steps` and `segments` (at most 200 characters), and the workflow execute route takes it as `selection.input_reading` on a `segments` selection, refused on any other kind: `current` (the default when absent), a level, or a pass or run id. A segment that lacks the chosen reading is skipped and counted in the sheet and in Activity ("2 of 3 lines have a modernised reading"); it is never read from another reading in its place. Every reading the run writes records the reading it was made from, and the Activity row and the new reading's row say it in words ("from the modernised reading"). The sheet shows the Read choice for every step, a step that reads only the picture (Read) included; for such a step the engine still leaves out a selected segment that lacks the chosen reading, because the sheet does not yet know which steps read only the picture. *Not built:* hiding the Read choice for a picture-only step, and not filtering its segments on the reading. The input reading is a property of the run and is not a pane chooser (`panes.choosers.chips-in-the-bottom-bar`): what a pane shows never changes what a run reads (`panes.choosers.shown-is-not-what-counts`). Acceptance: with three lines selected, of which two have a modernised reading, Run with Another Reading… › Translate with Reads set to Modernised translates those two from their modernised text, says one line was skipped and why, and each new translation names the modernised reading as its source; the one-click Run Translate on 3 segments translates all three from the reading that counts. *Tests:* `test_run_step_input_reading_7112.py` (the default, a level, a skipped segment, the recorded source), `RunSheetModelTests` (the sheet's reading choices). *Built:* the engine (`input_reading` on the start, skipped segments counted, `derived_from` set) and the sheet's "Read" choice (current, then each level). *Not built:* "N of M" counts per level in the sheet, run-id and reading-id choices, and Activity's line saying what was read; a correcting step on a whole page still follows a second rule, the newest live reading of its kind and level (`_node_reading_corrected` in `fichero-server/src/fichero_server/workflows/tools/llm_base.py`). Not yet: (#8185, source model review 2026-12-19) the picture-only exception is segment-actions.picture-only-step-reads-every-selected-segment; the one meaning of the current reading is segment-actions.current-is-the-counting-reading.
- `segment-actions.picture-only-step-reads-every-selected-segment` (#8185, #7112; source model review 2026-12-19) [GAP] — the input reading
  applies only to a step that reads a segment's text: a step that reads only the picture (Read, Find Lines) runs on
  every selected segment whether or not it has the chosen reading, and the run sheet hides the Read choice for it.
  Acceptance: Read on three selected lines, one of them never read, reads all three. *Tests (to write):*
  `test_picture_only_step_ignores_the_input_reading_8185` in fichero-server/tests/unit/recipes/test_run_step_input_reading_7112.py,
  the hidden choice in `RunSheetModelTests`.
- `segment-actions.current-is-the-counting-reading` (#8185, #7112; source model review 2026-12-19: "current" had two readings in the code) [GAP] —
  the current reading of every run, on a selection or a whole page, a correcting step included, is the reading that
  counts (`source.reading.chosen-is-worked-out`); the second rule, the newest live reading of its kind and level
  (`_node_reading_corrected`), is removed. Acceptance: a page whose newest reading is not the one that counts is
  corrected from the one that counts. *Tests (to write):* `test_current_is_the_counting_reading_8185` in
  fichero-server/tests/unit/recipes/test_run_step_input_reading_7112.py.
- `segment-actions.run-sheet-from-the-outline` (#7112) [PARTIAL] — owner 2026-11-28 (continues the 2026-11-24 ruling "steps on any selection from every surface"). Selecting regions, lines or words in the segment outline and choosing Translate…, Run Step… or Run Workflow… (context menu or the Segment menu) opens ONE sheet that asks for: the step or workflow; its model (from Models and Compute); the input reading (the current one, a reading level, or a reading by run id); and, for a translation, the target language. It sends the one call of `run-step-on-selection` with `model` (`provider/model`) and `input_reading` added, so it is the existing re-run-on-selection path and no second runner. A local model runs at once; a cloud model follows the library's cloud rule and the sheet shows its cost before Start (paid runs are offered, never automatic). The results are new readings, each labelled with its step, model, input reading and date (`producer_tool`, `producer_model`, `derived_from_representation_id`, `created_at`), undoable, and shown in the line's other readings (#7111 part 3). The same call is available from the CLI (`--segments`, `--input-reading`, `--model`) and MCP. A refused or failed run shows an alert. *Tests:* `test_run_step_input_reading_7112` (a run on a selection reads the chosen reading and writes readings with provenance), `RunSheetModelTests` (the sheet's input-reading choices; a cloud model shows its cost). *Built:* `RunSheet` (one sheet, one presenter at the library window), opened from Run Step… in the segment and page menus and from Page › Run Step…; it sends `input_reading` and `model` through `RecipeSetupStore.start`. The sheet shows the model's price per million tokens, not an estimate total for the run. *Not built:* Translate… and Run Workflow… entries, the target-language question, and the cost line before a cloud start beyond the price.
- `segment-actions.automatic-rerun-after-an-edit` (#6069) [PARTIAL] — after a line is moved, resized, joined, cut or redrawn, the step that read it runs again on that line alone with the same local model, after a short pause (the app sends the edited lines 2 seconds after the last edit, so nothing runs while a drag goes on). The call is `POST /api/recipes/project/reread-edited`; each line it queues is one small run in Activity named "Read again: line on <page>"; a line already waiting to be read again is not queued twice; a line with no reading from a step is left alone, with why. Each re-read writes a new reading and never overwrites the person's. The call write-checks the lines it names: a line on a page the caller may not write is refused (403). *Built (engine):* `fichero-server/tests/unit/recipes/test_reread_edited_segments_6069.py` (an edit queues one re-read of that line with its last model and nothing else is read; the Activity name; no second run while one waits; none for a line with no step reading); the refusal, in `fichero-server/tests/unit/security/test_holds_close_6320.py::test_a_reread_of_edited_lines_is_refused_for_a_caller_denied_the_page`. *Built (app):* `SegmentReread.affectedIds` and the pause, pinned by `SegmentRereadTests`. *Not built:* a split by the Knife re-reads every line the stroke was offered to, not only the cut ones; an edit made through the API, CLI or MCP does not ask for a re-read; the per-project recipe switch "Re-read edited segments". Built note (#7230): `test_holds_close_6320.py` loses its tests of the removed agent-write routes; the re-read refusal test is unchanged.
- `segment-actions.rerun-never-pays-unasked` (#6069) [PARTIAL] — a line whose last reading came from a paid cloud model is never read again by itself: the call answers it in `stale`, and the line shows "Text may be out of date:" with a Read Again menu (Run Step on that line). *Built (engine):* the cloud case in `test_reread_edited_segments_6069.py` (the answer names the line; no model is called). *Built (app):* `SegmentRereadState` and `StaleReadingBar` under the Reader's line row. *Not built:* the note in the segment editor and the Inspector; the cost shown beside Read Again.
- `segment-actions.rerun-failure-shown-on-the-segment` (#6069) [PARTIAL] — a re-read that could not be queued says so under the line, in the engine's words. *Built (app):* `StaleReadingBar` shows the failure `SegmentStore.noteShapeEdited` records. *Not built:* a re-read that was queued and then failed in Activity does not yet mark the line.

## What the person sees

- **Where it opens:** select regions, lines or words in the segment editor, the Source pane, the Reader or the Segments list, then open the context menu: Run Step ▸ lists the recipe's steps, each with its model and Choose Model…. The same list is in the menu bar, a key runs the last step again, and a toolbar icon in the segment editor opens it.
- **Empty:** with nothing selected, Run Step is disabled and says "Select a region, line or word".
- **Loading:** a run shows in Activity as the step on the selection ("Read, 2 lines"); the selected rows show a busy mark until it ends.
- **Error:** a step that cannot run at the selection's level is disabled with the engine's words ("Find Names runs on pages, not on a line"); a refused or failed run shows its reason in Activity and leaves every reading as it was.
- **Acceptance:** with two lines selected, Run Step ▸ Read reads those two lines and no other, each gets a new reading beside the earlier one, and Activity shows the run.
- **Names, proposed 2026-12-10:** every item of Run Step ▸ and of the sheet's Step menu is the step's name as Set Up shows it ("Run Modernise on 2 segments"), never the name of the workflow that carries it out.
- **The run sheet, where it opens:** Run Step… in the right-click menu of selected segments or selected pages, and Page › Run Step… (⌥⌘P; ⌥⌘R is the Region tool) for the key window's selected pages, open one sheet titled with the scope ("Run on 3 segments", "Run on 2 pages"). It asks for the step, the model ("The recipe's own" or one from Models and Compute) and, for segments, "Read": Current reading, then each reading level. Run starts it as an Activity job and closes the sheet; Cancel closes it.
- **The run sheet, empty:** with no steps in the recipe, Run is disabled and the Step menu is empty; with no models configured, only "The recipe's own" is offered. A scope with nothing selected opens no sheet.
- **The run sheet, loading:** after a model is chosen, its price line is blank until the catalog answers; Run is not held back by it.
- **The run sheet, error:** a refused or failed start (a reading none of the selected lines has, a model that is not `provider/model`, a step that cannot run at that level) shows an alert in the engine's words, and the sheet stays open so the choice can be changed.
- **The run sheet, acceptance:** with three lines selected, two with a modernised reading, Run Step… › Translate with Read set to Modernised runs on those two; a cloud model shows its price per million tokens under the Model menu and a local one says "Runs on this Mac: no cost."; Activity shows the run.

## Build order

#### Step 1.1 — Run a step on the selected segments: the engine call (#6069)
- Behaviours: `segment-actions.run-step-on-selection`, `segment-actions.step-that-cannot-run-says-why`, `segment-actions.every-run-is-a-new-pass`
- Tests: fichero-server/tests/unit/recipes/test_run_step_on_segments_6069.py
- Size: M

#### Step 1.2 — The doors in the app (#6069)
- Behaviours: `segment-actions.run-step-in-every-menu`
- Tests: fichero/Tests/Unit/general/App/RunStepOnSegmentsTests.swift
- Depends on: 1.1
- Size: M

#### Step 1.3 — The input reading of a run on segments; a picture-only step reads every selected segment (#7112, #8185)
- Behaviours: `segment-actions.input-reading-is-chosen-and-says-what-it-read`, `segment-actions.picture-only-step-reads-every-selected-segment`, `segment-actions.current-is-the-counting-reading`
- Tests: fichero-server/tests/unit/recipes/test_run_step_input_reading_7112.py, fichero/Tests/Unit/general/App/RunSheetModelTests.swift
- Depends on: 1.2
- Size: M

Engine first: `input_reading` on the start and the recorded source; then the sheet. Waits for question 7 of the view choosers review.

#### Step 1.4 — Re-read edited segments (#6069)
- Behaviours: `segment-actions.automatic-rerun-after-an-edit`, `segment-actions.rerun-never-pays-unasked`, `segment-actions.rerun-failure-shown-on-the-segment`
- Tests: fichero-server/tests/unit/recipes/test_reread_edited_segments_6069.py, fichero/Tests/Unit/general/Models/SegmentRereadTests.swift
- Depends on: 1.1
- Size: M

#### Step 1.5 — The run sheet from the outline (#7112)
- Behaviours: `segment-actions.run-sheet-from-the-outline`
- Tests: fichero/Tests/Unit/general/App/RunSheetModelTests.swift, fichero-server/tests/unit/recipes/test_run_step_input_reading_7112.py
- Depends on: 1.3
- Size: M

#### Step 1.6 — Run a recipe or step on pages, from three places (#7112)
- Behaviours: `runner.hand-run.run-on-pages-from-three-places` (in `specs/compute/runner-reliability.md`)
- Tests: fichero/Tests/Unit/general/App/RunSheetScopeTests.swift, fichero-server/tests/unit/recipes/test_run_step_input_reading_7112.py
- Depends on: 1.5
- Size: M

#### Step 1.7 — The Run Step menus and the run sheet list the step names (#6069)
- Behaviours: `segment-actions.menu-names-are-the-step-names`
- Tests: RunStepOnSegmentsTests (the item titles, to write), test_redo_steps_are_named_by_the_step (fichero-server/tests/unit/recipes/, to write)
- Depends on: 1.2
- Size: S

After `recipes-run.md` Step 7.1, which serves the names. Design review 2026-12-10; DRAFT until the owner rules.

#### Step 1.8 — The execution history: every step run is listed, the menus offer steps in run order (#8116, #8185)
- Behaviours: `segment-actions.run-step-lists-every-step-run`, `segment-actions.menus-offer-steps-in-run-order`
- Tests: fichero-server/tests/unit/recipes/test_step_rerun_on_folder.py, RunStepOnSegmentsTests
- Depends on: 1.2
- Size: S

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | which steps are enabled for a level | `RunStepOnSegmentsTests` |
| Backend (pytest) | y | the Start call on segments | `fichero-server/tests/unit/recipes/test_run_step_on_segments_6069.py` |
| MCP | n | the generated tool takes the new field | `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | n | generated from the route | `fichero-cli/tests/test_*.py` |

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual | y | the maintainer's own |
| Contributor | this spec | y | `docs/contributor_manual/specs/source/segment-actions.md` |
| Reference | endpoint reference | y | generated |
