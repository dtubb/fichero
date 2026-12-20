# UI — The Recipes window — Design Spec (#6052, #4277, #5941)

> Milestone: recipes-window
> Manual: TBD — a "Recipes" section: where recipes are kept, what a Recipe, a Step and a Tool are, what a step's
> ingredients and instructions are, how to reuse a step, how to use a recipe in another project, how a step is taught
> from the project's corrections, and that built-in recipes are copied before they are changed.
>
> Design-led (Testing Constitution). **Status: DRAFT, revised 2026-12-18 — Stages 1 and 3 of the build order are
> approved to build (owner, 2026-12-18: Stage 1, the window, and Step 3.1, the first cut of the Teach tab); the rest
> stays DRAFT, not approved; the owner approves.** First
> written 2026-11-27. Revised from the owner's rulings of 2026-12-10 (paraphrased, listed under "Rulings") and the
> design review of that day. Of that review's six questions, the owner ruled question 4 and part of question 3 on
> 2026-12-18 (the table under "Positions pending the owner"); the others are not ruled, and each is written here as
> the spec's position and marked "pending owner ruling (Recipes question N)", so a ruling is a one-line edit. The
> questions are listed once, in `windows-models-recipes-training.md`.
>
> **Owns / Does not own.** This spec OWNS the Recipes window: its sidebar, the editor (a recipe's step list, a step's
> List, Canvas and Teach views, a tool's page), its Inspector, where recipes and steps are kept, teaching a step (the
> Teach tab and view, moved here from `training-window.md` on 2026-12-11 with their ids), and the main window's
> Workflows mode being hidden. It does NOT own: designing a project's recipe in Set Up
> (`../source/recipe-designer.md`); a recipe run (`../source/recipes-run.md`); the canvas and its rules
> (`workflows.md`, `workflows.canvas.*`); the bar (`workflows.md`, section D); a tool's fields
> (`workflow-node-config.md`, `nodeconfig.*`); runs as jobs (`activity-pane.md`); the training loop, its gate and its
> scorers (`../compute/distillation.md`, `../compute/correct-measure-distil.md`,
> `../compute/training-and-evaluation.md`); models and their cards (`models-and-compute-window.md`).
> Tags: [OK] built · [PARTIAL] exists in part · [GAP] not built. Each line says its half: **app** or **Fichero
> Server**. Where Fichero Server already answers and the app shows nothing, the line is [GAP] app and says what the
> server has. Ids here are `recipes-window.*`, and `training-window.*` for the lines moved in.

## Rulings (owner, 2026-12-10; paraphrased)

1. **One Recipes window.** The main window's Workflows mode moves there: it is hidden in the main window, and editing
   lives in Recipes. The main window keeps running: the Run Steps bar and the Inspector's Recipe section stay.
2. **The words** are defined only in `../source/processing-model.md`, sections A and B (Recipe, Step, Tool, Instructions,
   Ingredients, Makes).
3. **Training is part of a step.** A person fine-tunes a step, in the step's Inspector, with its runs and results.
   There is no Training window. Models & Providers keeps the models; a trained model is a model there, with where it
   came from.
4. **Tools also run alone**, from the run bar and from the context menu, as well as being placed in a step from the
   Inspector's palette.
5. **The word for what a person opens is Project.** The sidebar's first section is This Project, and the verb is Use
   in This Project.

## Positions pending the owner (Recipes questions 1 to 6)

| Question | The position this spec is written to | Where it is written |
|---|---|---|
| 1 | The editor opens on a recipe's step list; the canvas is one view of a step. | `recipes-window.recipe.steps-in-order`, `recipes-window.step.list-canvas-teach` |
| 2 | Ingredients and Makes replace Reads and Writes; a tool's inputs are called ingredients too; Model and Place are a group of their own, outside Instructions. | `recipes-window.inspector.step-groups`, `recipes-window.words.instructions-and-ingredients` |
| 3 | **Ruled in part (owner, 2026-12-18; paraphrased):** training is tied to the Recipes window, and what a person fine-tunes or distils there is a step. **Still open:** the name of the tab and of its buttons. Teach, Fine-tune… and Distil… stay as working names, each "name pending owner". | `recipes-window.teach.tab` |
| 4 | **Ruled as written (owner, 2026-12-18):** the Inspector holds the step's teaching summary and the buttons; the long parts (the corrected examples, the trend, the full table) open in the editor as the step's own view. | `recipes-window.teach.view-holds-the-long-parts` |
| 5 | The sidebar has a Tools section, the one place a tool's own instructions are read and set; the palette stays for building a step. | `recipes-window.tools.section-and-page` |
| 6 | The step rename table and Translate as a step of its own are taken as written (`../source/recipe-designer.md`, questions 10 to 19). | the step names in every row here; `recipes-window.inspector.language-group` |

## Intent

Today a person's workflows are a mode of each project's main window, and a project's recipe is reached only through
Set Up. The Recipes window is one place for both: every recipe the person has, the steps recipes are made of, the
tools inside a step, and how each step is taught from the project's corrections. The words Recipe, Step, Tool,
Instructions, Ingredients and Makes, and the words no label says, are defined in `../source/processing-model.md`,
section A; how a step relates to its saved graph and its tools is its section B, which also records the ruling of
2026-12-13 that this window's recipe editor is where a step's tools and its saved graph are shown, and Set Up is not.

Set Up stays what it is: a guided sheet over a project's window that asks about the material and proposes a recipe.
The Recipes window is the standing library and editor. Set Up hands off with "Open in the Editor".

The window is built from what exists. The canvas editor, the tool cards and their settings, the run log and the
Inspector with its palette are under `fichero/fichero/Views/Workflow` and are mounted only in the main window today;
they are mounted here and hidden there, not rewritten. Set Up's views are under `fichero/fichero/Views/Onboarding`.

## The window

One `Window` scene, "Recipes", one per app, in the shared layout (`windows.pattern.three-columns`). Its commands are
removed as the Models scene's are: a scene that mounts the File menu a further time caused the launch overflow of
2026-12-06.

```
┌ Recipes ───────────────────────────────────────────────────────────────────────────────────────────┐
│ [+ ▾]  [Duplicate]  [Use in This Project]  [Run…]      [☰ List | ◇ Canvas | ✎ Teach] [ⓘ]           │
├─────────────────────┬────────────────────────────────────────────────────┬─────────────────────────┤
│ 🔍 Search           │  Parish Registers               In Use             │  Read Each Line         │
│                     │                                                    │ [ Step | Teach | Runs ] │
│ THIS PROJECT        │     Step                Ingredients  Score          │                         │
│  ▾ Parish Registers●│  ☑ 1 Find Regions       Pages        Not scored    │ INGREDIENTS             │
│     Find Regions    │  ☑ 2 Find Lines         Regions      found 57 of 61│  Lines, from Find Lines │
│     Find Lines      │  ☑ 3 Read Each Line     Lines      about 4 in 100 ◀│  The page's picture     │
│     Read Each Line ◀│  ☑ 4 Review the Reading A reading    Not scored    │                         │
│     …               │  ☐ 5 Modernise          A reading    Not scored    │ INSTRUCTIONS            │
│                     │  ☑ 6 Translate into     A reading    Not scored    │  ┌───────────────────┐  │
│ MY RECIPES          │       English                                      │  │ Read the line as  │  │
│    Notarial, quick  │  ☑ 7 Find Names         A reading    Not scored    │  │ written. Keep…    │  │
│                     │                                                    │  └───────────────────┘  │
│ BUILT-IN         🔒 │  [+ Add Step…]                                     │  Reset to Built-in      │
│    Read a hand      │                                                    │  Lines at once   [ 8 ]  │
│                     │  ⚠ Step 6 needs a reading. Read Each               │                         │
│ STEPS               │    Line makes one.                                 │ MODEL AND PLACE         │
│  ▸ Read             │                                                    │  [ … ▾]   This Mac      │
│  ▸ Translate        │                                                    │                         │
│                     │                                                    │ MAKES                   │
│ TOOLS               │                                                    │  A reading on each line │
│  ▸ Read             │                                                    │                         │
│  ▸ Find             │                                                    │ LANGUAGE                │
│                     │                                                    │  Spanish, Latin script  │
│ [+ New Recipe]      │                                                    │  from the project       │
└─────────────────────┴────────────────────────────────────────────────────┴─────────────────────────┘

  The Inspector's Teach tab, for the same step:
                                                                           ┌─────────────────────────┐
                                                                           │ [ Step | Teach | Runs ] │
                                                                           │ Enough to train         │
                                                                           │ 312 lines corrected,    │
                                                                           │ 40 since last time      │
                                                                           │ About 4 wrong characters│
                                                                           │ in 100 (between 3 and 6)│
                                                                           │ on 120 held-out lines   │
                                                                           │                         │
                                                                           │ CANDIDATES              │
                                                                           │  ● In use      about 4  │
                                                                           │  ○ Fine-tuned  about 3 ✓│
                                                                           │                         │
                                                                           │ [Fine-tune…] [Distil…]  │
                                                                           │ [Evaluate]   [Switch…]  │
                                                                           │ Show All Results        │
                                                                           └─────────────────────────┘
```

| Column | Shows |
|---|---|
| Sidebar | Search, then five sections. **This Project**: the front project's recipe, marked In Use, opening to its steps; with no project open it says to open one. **My Recipes**: the person's own, seen from every project. **Built-in**: shipped and locked, read-only with Duplicate to Edit. **Steps**: the step library, in the folders the presets have. **Tools** (pending owner ruling, Recipes question 5): every tool in the same folders, closed until opened. A row: name, number of steps or tools, and one state (In Use, Locked, Untested, Update Available). |
| Editor, a recipe | Its steps in run order, one row each: on or off, the name, its ingredients, its model and place, its score. Reorder, switch off, remove, Add Step…. A problem the recipe check finds is a sentence under its step. |
| Editor, a step | Three views from one toolbar control. **List**: its tools in order. **Canvas**: its tools wired (the editor that exists). **Teach**: the full results of teaching it. A step with one tool opens as the list. |
| Editor, a tool | Its page: what it does, its ingredients, what it makes, its instructions. |
| Inspector | For a recipe: description, origin and version, the projects using it, its end score and Teach Recipe…. For a step, three tabs: **Step** (Ingredients, Instructions, Model and Place, Makes, Language, the recipes using it), **Teach**, and **Runs** (Activity's rows for this step, training runs included). For a tool: Ingredients, Instructions, Makes. The palette stays, as the way to put a tool into a step. |
| Toolbar | New (recipe or step), Duplicate, Use in This Project, Run…, the List, Canvas and Teach control, the Inspector. |

## What the person sees

- **Where it opens.** Window › Recipes, beside Activity and Models & Providers; Project › Edit Recipe…; Edit… in the
  main Inspector's Recipe section; "Open in the Editor" in Set Up; Edit Instructions… on a step or tool in the bar and
  in the context menu; Show in Recipes on a run's row in Activity; Show Step on a trained model's card. Each opens the
  window on that row. The main window has no toolbar button for it.
- **Empty.** My Recipes, when empty, says "Duplicate a built-in recipe or make a new one" with both buttons. With no
  project open, This Project says to open one; the other sections still list. A step that has no corrections shows its
  ground truth as zero with a link to where its output is corrected, and its measure as "Not scored" with the
  sentence that says how many corrections give a score ("No corrected lines yet. Correct 20 lines to score."),
  never a dash and never a zero (#8124; rule 8 of "How a score is shown", `../compute/training-and-evaluation.md`). A step
  outside This Project shows one line in its Teach tab: "Teaching uses a project's corrections. Select this step under
  This Project."
- **Loading.** The sidebar draws from one read; a step's canvas appears when its definition has loaded, with the
  step's name and tool count shown before it. The Teach tab shows its counts at once and its candidates as they
  arrive; a running job's state updates from Activity's stream.
- **Error.** A recipe that cannot be read is listed by its file name with the reason and Reveal in Finder; a step
  naming a tool this build lacks says which tool and still opens. A step whose teaching answer cannot be read says so
  in the Teach tab and keeps the last answer with its time. An action that is not possible is disabled with its reason
  as help ("60 more lines needed").
- **Acceptance.** In a project whose recipe has two steps (Find Lines, Read Each Line) and forty pages an editor
  corrected: the window lists that recipe under This Project as In Use; choosing it shows the two steps in order, each
  with its ingredients; choosing Read Each Line shows its tools as a list, the Canvas control shows them wired, and
  the Inspector's Step tab shows "Lines, from Find Lines" under Ingredients and the prompt under Instructions; the
  Teach tab says "Enough to train" with the count and the error in words with its range and the lines it rests on
  ("About 4 wrong characters in 100 (between 3 and 6), on 120 held-out lines"; #8124); Fine-tune… shows an estimate and
  starts a run that is a row in Activity and in the Runs tab; Duplicate puts a copy of the recipe under My Recipes;
  opening a second project lists that copy there too; the main window has no Workflows mode.

## Behaviours

Every test named is owed unless a line says built. Fichero Server tests go in its `tests/unit/recipes/`, Swift
tests in the app's `Tests/Unit/general/Views/RecipesWindow/`. The tests of the lines moved in (section D) keep their
places: `fichero-server/tests/unit/training/` and `fichero/Tests/Unit/general/Views/Training/`.

### A. Where recipes and steps are kept

- `recipes-window.library.one-read` — **[GAP]** (#6052, #4277; Fichero Server) one bounded, paged read returns the
  window's list: the front project's recipes, the person's recipes, the built-in recipes, the step library and the
  tools, each with its steps or tools counted, its state and where it is used. *Test (to write):*
  test_recipes_library, a project recipe a personal recipe and a built-in read back in their sections.
- `recipes-window.library.kept-per-person` — **[GAP]** (#4277; Fichero Server) a recipe or step the person makes is
  kept at the person's level and listed in every project (as
  `workflows.defaults.recipes-user-level-runs-library-pinned` asks for definitions); runs stay with the project they
  ran in. *Test (to write):* test_recipes_library, a recipe made in one project is listed in another.
- `recipes-window.library.project-keeps-a-copy` — **[GAP]** (#6052; Fichero Server) Use in This Project copies the
  recipe into the project with its origin and version; a newer version of the origin shows Update Available and is
  taken only when the person clicks Update; the project's past runs name the version they ran. *Test (to write):*
  test_recipes_library, an edited origin leaves the project copy unchanged until update.
- `recipes-window.step.reused-by-copy` — **[GAP]** (#6052; Fichero Server) adding a library step to a recipe copies
  it with its origin; the step says which recipes use it; a changed library step offers Update from Library on each
  copy and changes none by itself. *Test (to write):* test_recipes_library, a changed library step changes no recipe
  until update.

### B. The window, its sidebar and its editor

- `recipes-window.window.opens-on-the-row` — **[GAP]** (#6052, #4882; app) Window › Recipes opens one window per app
  in the shared layout (`windows.pattern.three-columns`), its scene's commands removed as the Models scene's are; a
  link to a recipe, step or tool opens it with that row selected. *Test (to write):* RecipesWindowTests,
  theSceneIsOnePerAppAndALinkSelectsItsRow.
- `recipes-window.window.ways-in` — **[GAP]** (#6052; app) the window is reached from where the person is: Project ›
  Edit Recipe…; Edit… beside Set Up… in the main Inspector's Recipe section; "Open in the Editor" on Set Up's Ready
  page and on each page of steps, which closes Set Up and opens the window on that row
  (`designer.step.adjust-in-the-editor`); Edit Instructions… on a step or tool in the bar and the context menu; Show
  in Recipes on a run's row in Activity; Show Step on a trained model's card in Models & Providers. The main window
  has no toolbar button for it. *Test (to write):* RecipesWaysInTests, eachWayInOpensTheWindowOnItsRow.
- `recipes-window.sidebar.five-sections-and-search` — **[GAP]** (#6052; app) the sidebar lists This Project, My
  Recipes, Built-in, Steps and Tools (the Tools section pending owner ruling, Recipes question 5), each row with its
  name, count and state; the search field filters by recipe, step, tool, model or language. Until the one read exists
  (`recipes-window.library.one-read`) the sections are drawn from the step library with its folders and the front
  project's recipe in its Set Up store, which exist. *Test (to write):* RecipesSidebarTests,
  theSidebarIsFiveSectionsAndSearchFiltersThem.
- `recipes-window.recipe.steps-in-order` — **[GAP]** (#6052; app; pending owner ruling, Recipes question 1) the editor
  opens a recipe as its steps in run order, one row each: on or off, the step's name, its ingredients, its model and
  place, its score. Add Step…, reorder, switch off and remove write through Fichero Server. A step whose ingredient
  nothing before it makes says so in a sentence under the step ("Step 6 needs a reading. Read Each Line makes one."),
  and an order the recipe check refuses is shown as its sentence, never saved silently. *Test (to write):*
  RecipeDetailTests, aRefusedOrderShowsTheChecksSentence and aMissingIngredientIsASentenceUnderTheStep.
- `recipes-window.step.list-canvas-teach` — **[GAP]** (#6052; app; pending owner ruling, Recipes questions 1 and 4) a
  step has three views chosen by one toolbar control, List, Canvas and Teach; a step with one tool opens as the List;
  the choice is kept per step for the session. *Test (to write):* RecipesWindowTests,
  aStepWithOneToolOpensAsTheList.
- `recipes-window.step.tools-in-a-list` — **[GAP]** (#6052; app) the List view shows a step's tools in run order, one
  row each with the tool's name in words, its ingredients and what it makes; choosing a row shows the tool in the
  Inspector. It draws the same step definition the canvas does and changes nothing the canvas cannot. *Test (to
  write):* StepListViewTests, theListIsTheCanvasToolsInRunOrder.
- `recipes-window.step.detail-is-the-canvas` — **[GAP]** (#6052, #4882; app) the Canvas view is the existing canvas
  editor showing the step's tools wired, with every `workflows.canvas.*` behaviour unchanged; a built-in step or
  recipe is read-only with Duplicate to Edit (`workflows.canvas.locked-preset-is-read-only`). *Test (to write):*
  RecipesWindowTests, aStepShowsTheCanvasAndABuiltInIsReadOnly.
- `recipes-window.inspector.follows-the-selection` — **[GAP]** (#6052, #4800; app) the Inspector shows, for a recipe,
  its description, origin, version, the projects using it, its end score and Teach Recipe…; for a step, the tabs
  Step, Teach and Runs; for a tool, Ingredients, Instructions and Makes, the same fields the node config shows
  (`nodeconfig.*`). Runs are Activity's rows for the selection, training runs included; the window keeps no job list
  (`windows.pattern.work-is-activitys`). *Test (to write):* RecipesInspectorTests, aStepHasThreeTabsAndRunsAreActivitysRows.
- `recipes-window.inspector.step-groups` — **[GAP]** (#6052; app; pending owner ruling, Recipes question 2) a step's
  Step tab has these groups in this order, from the fields the step and its tools already carry. **Ingredients**:
  each with its kind and where it comes from ("Lines, from Find Lines"). **Instructions**: the prompt as editable text
  with Reset to Built-in, then the settings that shape the result; one sub-group per tool when the step has several.
  **Model and Place**: who runs it and where, outside Instructions, since a step's instructions travel with a shared
  recipe and a place does not. **Makes**: what the step writes ("A reading on each line"). Then Language and the
  recipes using it. A choice of which reading a step takes (Translate from) is under Ingredients. Fichero Server
  already serves a tool's accepted inputs, its outputs and its built-in prompt (the tool routes of
  `fichero-server/src/fichero_server/api/routes/workflow/workflows.py`); the app half is not built. *Test (to
  write):* RecipesInspectorTests, theStepTabGroupsAreIngredientsInstructionsModelAndPlaceMakes.
- `recipes-window.inspector.language-group` — **[GAP]** (#6052; app; pending owner ruling, Recipes question 6) a
  step's Language group says the language and script the step works in and where the value came from ("Spanish, Latin
  script, from the project"); for Translate, the reading it takes is under Ingredients and its target languages under
  Instructions. *Test (to write):* RecipesInspectorTests, theLanguageGroupSaysWhereItsValueCameFrom.
- `recipes-window.recipe.use-run-share` — **[GAP]** (#6052, #6067, #4397; app) Use in This Project makes the recipe
  the project's (the Start plan shows it at once); Run… names the scope before anything runs
  (`workflows.defaults.declared-scope`) and the run is one Activity row; Share… and Import are the designer's
  (`designer.share.export-is-the-whole-plan`, `designer.share.import-checks-at-the-door`). *Test (to write):*
  RecipeDetailTests, runNamesItsScopeFirst.

### C. Tools: a section, a page, and a tool run alone

A tool was only a part of a step. By ruling 4 it is also run alone on a selection, so its own instructions need one
place to be read and set, and Fichero Server needs a way to run it. Checked on 2026-12-11: a run names a saved
workflow (the field `workflow_id` of the run request in
`fichero-server/src/fichero_server/api/routes/workflow_execution/schemas.py`), and the tool routes list the tools,
return one, return its built-in prompt for a configuration and make a node from it. No route runs one tool, and none
keeps a person's instructions for a tool. Both are gaps of Fichero Server below. The registry holds 101 tools.

- `recipes-window.tools.section-and-page` — **[GAP]** (#6052; app; pending owner ruling, Recipes question 5) the
  sidebar's Tools section lists every tool in the folders the step library has, and choosing one shows its page in
  the editor: what it does, its ingredients, what it makes and its instructions. Fichero Server already lists the
  tools, grouped, and returns one tool with its inputs, outputs and prompt; the app shows them only in the canvas's
  palette. *Test (to write):* ToolPageTests, aToolsPageShowsIngredientsMakesAndInstructions.
- `recipes-window.tools.own-instructions-are-kept` — **[GAP]** (#6052; Fichero Server) a tool's own instructions,
  the ones used when it runs alone, are kept per person by an audited, undoable action, with Reset to Built-in; a
  tool inside a step keeps that step's copy, and changing one never changes the other. *Test (to write):*
  test_tool_instructions, a tool's own instructions are read back and a step's copy is unchanged.
- `recipes-window.tools.one-tool-runs-alone` — **[GAP]** (#6052; Fichero Server) one audited run names a tool and a
  selection and carries the tool out with its own instructions, with no saved step around it. The selection is
  checked against the tool's ingredients before anything runs, and a selection that cannot feed it is refused in
  words that name what is missing ("Needs lines"). The run is one row in Activity, named by the tool's name in words,
  and what it writes carries the run and the tool as a step's output does. *Test (to write):* test_run_one_tool, a
  tool run on two pages is one job and a page without lines is refused by name.
- `recipes-window.tools.run-from-the-bar-and-the-menu` — **[GAP]** (#6052; app) a tool is run alone from the bar
  (`workflows.bar.lists-tools-as-well-as-steps`) and from the context menu's Run Tool, beside Run Step; both list
  only what the selection can feed and name a tool by the tools' names table
  (`designer.names.tools-have-a-names-table`), never by a node id. The context menu's own line is
  `segment-actions.md`'s to gain when that spec is next written. *Test (to write):* RunToolMenuTests,
  theMenuListsToolsTheSelectionCanFeed.

### D. Teaching a step (moved from `training-window.md`, sections A, C, D and E, on 2026-12-11)

Training is part of a step (ruling 3). The lines below keep their `training-window.*` ids and their tests; where they
said stage they say step, and what they drew in a Training window is drawn in the step's Teach tab and Teach view.
The two rules that held that window hold here: one mechanism for every kind of step, and models live in Models &
Providers. The app computes no count, score, verdict or estimate; it draws Fichero Server's one answer per step
(`distill.loop.one-answer-per-step`).

**A score in this window is drawn the one way (#8124; DRAFT 2026-12-18, awaits the owner's approval).** How a score
looks is `../compute/training-and-evaluation.md`'s, in "How a score is shown": eight rules that hold on every
screen. This section restates none of them and says only where each lands here:

| Rule there | Where it lands in this window | Line |
|---|---|---|
| 1, the result in one sentence | above the Teach view's table of the current model and its candidates | `training-window.stage.teacher-and-students` |
| 2, figures in words, CER as a detail | the Teach tab's measure and candidates, the Teach view's table, the Score column, the end score | `recipes-window.teach.tab`, `training-window.stage.measure-fits-the-stage`, `training-window.recipe.pane` |
| 3, the worst lines beside the truth | Show Errors | `training-window.stage.worst-first` |
| 4, how many lines and whether that is enough | under every figure of the Teach tab and view, and in the end score's sentence | `training-window.stage.measure-fits-the-stage`, `training-window.recipe.end-score` |
| 5, time and cost a unit | the table's speed and cost columns | `training-window.stage.teacher-and-students` |
| 6, the one press that changes the step | Use This on a candidate that passed the gate, with Undo (owner 2026-12-18; the line and the wireframe still say Switch… until the step that carries that ruling rewrites them) | `training-window.switch.offered-within-the-margin` |
| 7, a wait says why | the Teach tab's state and a running step | `recipes-window.teach.tab`, `training-window.actions.runs-are-activitys` |
| 8, no figure without truth | the Teach tab's measure and the Score cell | `recipes-window.teach.tab`, `training-window.recipe.pane` |

Comparing a step's readers (Compare Readers… on the step) is that file's one flow and one table, opened from here;
the Teach view's table is the same rows for the step's current model and its taught candidates, not a second
design. Ruled by the owner, 2026-12-18 (paraphrased): Fine-tune… trains on the person's corrections and nothing
else; Distil… trains a small local student on a teacher's output, with the corrections as the held-out test; two
buttons and two sources of data, and after them one score, one gate and one press, Use This, with Undo. A Distil
teacher is any model or step (the Paleographer, the Modernizer, the Translator, the Entities step, a cloud model),
a chain of them, or several: with several, the student trains on the lines where the teachers agree, or on the
best teacher for each line by its score on the corrections, and that score is the one scorer's, worded as every
other score here. So a taught
candidate and a comparison's row are scored, shown and taken the same way. The Teach tab's line and
`training-window.actions.distil-fine-tune-evaluate` below carry this ruling in full. The `training-window.switch.*`
lines, the recipe's lines and the wireframe still say Switch… and Switch Back, and are not rewritten yet.

**Every step that runs a model has its own trainable model** (owner, 2026-12-19, #8125; `processing-model.md`, ruling 11):
Teach is on each such step, not on a short list of them, and the teacher of a Distil may be any model, any step or a
sequence of steps (ruling 12). A step kind that runs a model and cannot be taught says why in its contract
(`../compute/correct-measure-distil.md`) and its Teach tab shows that sentence; none is hidden. The step list's Teach
column and `training-window.stage.teacher-and-students` read the rule from the contract, not from a fixed list.

**Where.** The step's Inspector, tab Teach, when the step is selected under This Project. Teaching uses a project's
corrections, so a step under My Recipes, Built-in or Steps shows the one line given under "Empty" above.

- `recipes-window.teach.tab` — **[GAP]** (#5941, #6052; app; that a step is fine-tuned or distilled here is ruled,
  owner 2026-12-18, Recipes question 3; Teach, Fine-tune… and Distil… are working names, name pending owner) the
  Teach tab shows, all from the one answer per step: the state in words ("Enough to train",
  "40 of 100 corrected", "Up to date", "Candidate ready", "Training, epoch 3 of 20", or why the step cannot be
  taught, and when it waits, what for: rule 7 of "How a score is shown"); ground truth as a count with the number new
  since the last time; the measure as one figure in words with its range and the held-out lines it rests on (rules
  2 and 4; #8124), or the sentence that says how many corrections give a score (rule 8); the candidates, the model
  in use first, each with its score in the same words and the verdict as a mark, a row opening its card in
  Models & Providers; Fine-tune… and Distil…, two buttons and never one train button (owner, 2026-12-18), the first
  saying what it trains on ("from your 312 corrected lines") and the second naming its teacher or teachers and its
  student (`training-window.actions.distil-fine-tune-evaluate`); Evaluate; each of the three with its estimate
  before it starts; Use This, with Undo, only when a candidate passed the gate, the same press after Fine-tune… and
  after Distil… (the `training-window.switch.*` lines below still call it Switch… and Switch Back); and Show All
  Results. *Test (to write):* TeachTabTests, eachStateHasItsWordsAndSwitchShowsOnlyAfterAPass.
- `recipes-window.teach.view-holds-the-long-parts` — **[GAP]** (#5941, #6052; app; ruled by the owner
  2026-12-18, Recipes question 4) Show All Results, or the toolbar's Teach control, opens the step's Teach view in
  the editor: the list of corrected examples with links to where each is corrected, the trend over evaluations, the
  full table of the current model and every candidate on the same held-out examples, and the history of switches
  with Switch Back.
  *Test (to write):* TeachViewTests, showAllResultsOpensTheTeachViewOnThatStep.
- `recipes-window.teach.train-a-model-opens-here` — **[GAP]** (#5652, #6052; app) Project › Train › Train a Model…
  opens the Recipes window on the project's recipe, not Set Up; Set Up's train offers stay and open the step here.
  Today the item opens Set Up (pinned by ProjectTrainMenuTests). *Test (to write):* ProjectTrainMenuTests,
  trainAModelOpensTheRecipesWindowOnTheProjectsRecipe.

The tree, the truth and the trend (Fichero Server):

- `training-window.tree.one-read` — **[GAP]** (#5941; Fichero Server) one read returns the project's training tree:
  recipes with their steps in run order, steps that stand alone, and each tool that runs a model, every row carrying
  its loop answer (`distill.loop.one-answer-per-step`) and its contract (`stepcontract.every-step-declares-six`); a
  row that cannot be trained carries its reason. The read is bounded and paged, and the Recipes window reads it joined
  to its library read (`recipes-window.library.one-read`). Test:
  `test_training_tree.py::test_a_recipe_and_a_lone_workflow_read_back_as_one_tree`.
- `training-window.tree.row-state-is-the-engines` — **[GAP]** (#5941; Fichero Server) each row's state is one of a
  fixed list worked out in Fichero Server (enough to train, below the minimum with count and need, up to date,
  candidate ready, running with its phase, cannot be trained), from the kind's minimum
  (`training.propose.greyed-until-enough`) and editor-corrected examples only. Test:
  `test_training_tree.py::test_thirty_nine_corrected_of_forty_needed_is_below_the_minimum`.
- `training-window.truth.editors-only` — **[GAP]** (#5404, #5941; Fichero Server) the ground truth a step trains on
  and is measured against is the answers of the project's named editors; other people's answers are returned beside
  it, counted, with who gave each, and are in no training set and no held-out set. Test:
  `test_editor_truth.py::test_a_non_editors_correction_is_listed_and_trains_nothing`.
- `training-window.trend.from-kept-evaluations` — **[GAP]** (#5441; Fichero Server) a step's trend is its kept
  evaluations (`distill.eval.stored-on-the-model-node`) in time order on the same held-out set, each with the model,
  date, examples and range, and the points where the step's model was switched; an evaluation on a different held-out
  set starts a new line and says so. Test: `test_training_trend.py::test_a_changed_held_out_set_starts_a_new_line`.

A step in the Teach tab and the Teach view (app):

- `training-window.stage.truth-listed-with-links` — **[GAP]** (#5404, #5941; app) the step's Teach view lists its
  ground truth: the count in the step's unit, held out, new since the last training, and each example with its picture
  or text, its editor and date, and train or held out; a click opens the example on the surface where it is corrected;
  non-editors' answers are one line beneath, "kept, not ground truth", with their count. Test:
  `TrainingStagePaneTests.swift::aTruthRowOpensItsLineInTheReader`.
- `training-window.stage.measure-fits-the-stage` — **[GAP]** (#5441; app) the measure shown is the one the step's
  contract declares, by Fichero Server's scorer for it (`training.eval.one-scorer`, `training.eval.wer-beside-cer`,
  `training.eval.layout-overlap`, `training.eval.lines-found`, `training.eval.names-precision-recall`,
  `training.eval.boundaries`, `training.eval.fields-exact-and-cer`): one figure with its range
  (`measure.error.range-is-stated`), the examples and the date, said in the measure's plain words with what it
  rests on and whether that is enough (rules 2 and 4 of "How a score is shown"; #8124), and a sentence, never a
  dash, when the step has too few corrected examples to score (rule 8). A rate that is not an error is never shown as one
  (`measure.rates-are-not-errors`). Test:
  `TrainingStagePaneTests.swift::aSegmenterShowsOverlapAndAReaderShowsCharacterAndWordError`.
- `training-window.stage.trend` — **[GAP]** (#5441; app) the measure's trend is a line of the step's evaluations with
  a mark at each switch; hovering a point names its model, date, examples and range; a new held-out set starts a new
  line with its reason. Test: `TrainingStagePaneTests.swift::theTrendMarksWhereTheModelChanged`.
- `training-window.stage.teacher-and-students` — **[GAP]** (#4951, #5941; app) one table shows the step's current
  model and each candidate on the same held-out ground truth, headed by the one sentence of the result (rule 1 of
  "How a score is shown"; #8124): score and range in words (rule 2), difference from the current model,
  speed and cost per unit (rule 5), memory, where it can run, how it was made, and the gate's verdict in words
  (`distill.gate.one-rule`); it is the A/B table's data and order (`training.ab.same-pages-one-scorer`,
  `training.ab.cost-and-time-beside`, `training.ab.fixed-order`); a candidate that lost stays, marked; a row opens its
  card in Models. Test: `TrainingStagePaneTests.swift::aCandidateRowShowsScoreCostSpeedAndVerdictBesideTheTeacher`.
- `training-window.stage.worst-first` — **[GAP]** (#5441; app) Show Errors lists the held-out examples the chosen
  model got most wrong, ten at first, each with its picture and under it the editor's answer and the model's, one
  above the other with every differing character marked in both (`training.errors.worst-lines`; rule 3 of "How a
  score is shown"; #8124), and opens one where it is corrected. Test:
  `TrainingStagePaneTests.swift::showErrorsListsTheWorstHeldOutExamplesFirst`.
- `training-window.stage.model-cycle-section` — **[PARTIAL]** (#5240, #4947, #5337, #5941; app) the Teach tab's Model
  cycle section shows the loop as one visible cycle from one answer (`compute.tune.loop-is-one-visible-cycle`, read
  from `GET /api/training/cycle`): the teacher, the set, the place, the cost, the score (the error per step with its
  range, `measure.error.range-is-stated`) and the switch. A trained model that beat the step's current card past the
  noise band is offered there with the A/B table; Take it (`POST /api/training/offers/take`) bumps the recipe version,
  and nothing else does. It is drawn in the step's Teach tab (`recipes-window.teach.tab`). Empty: "No trained model
  yet", with Fine-tune…. Loading: the six facts draw at once from the one answer and the offer as it arrives. Error:
  the section says the answer could not be read and keeps the last answer with its time. Test:
  `TrainingStagePaneTests.swift::theModelCycleSectionShowsTheSixFactsAndTakingBumpsTheVersion`. Built: the section
  itself (`ModelCycleSection`, worded by `ModelCycleFacts`), with Take It and Fine-tune…, in the trained model's
  Inspector (the Models node), loading and error states included; tested in
  `fichero/Tests/Unit/general/Models/TrainedModelCycleTests.swift`. Not built: the section in the Teach tab, and the
  "No trained model yet" empty state (a model's Inspector always has a model).
- `training-window.one-mechanism` — **[GAP]** (#5941; app) the Recipes window has no code per kind of step beyond the
  measure's label and unit, which come from the contract: a reader, a segmenter, a names tagger and a canvas
  recognizer draw from the same views, and a step added to the registry appears with no change to the app. Test:
  `TrainingWindowTests.swift::aStageKindTheAppHasNeverSeenStillDraws`.

Actions and the switch:

- `training-window.actions.distil-fine-tune-evaluate` — **[GAP]** (#5440, #5337; app; ruled by the owner
  2026-12-18, paraphrased; the two names pending owner) Fine-tune… and Distil… are two buttons with two sources of
  data, never one train button.
  **Fine-tune…** trains the step's model on the person's corrections, the ground truth, and on nothing else; its
  button's help and its sheet say so with the count ("from your 312 corrected lines"), and below the minimum it is
  disabled with its reason ("60 more lines needed").
  **Distil…** needs no corrections to start: a teacher, a more powerful model, does the step on many pages, and a
  small local model, the student, learns from the teacher's output; the corrections, where they exist, are the
  held-out test that scores the student against the teacher, and with none the sheet says the student will have no
  score (rule 8 of "How a score is shown"). A teacher is any model or step that does the job well, not only the
  step's current tool: a cloud model, another step (the Paleographer, the Modernizer, the Translator, the Entities
  step), a compound step, or a chain of steps. The student is a small local model for the step's own job. The Distil
  sheet names the teacher or teachers, the student, the pages and the teacher's cost; the person picks one or more
  teachers, and with several the sheet says which of the two ways makes the training set: the lines where the
  teachers agree, or the best teacher for each line by its score on the corrections.
  Fine-tune…, Distil… and Evaluate each open the existing start (`compute.tune.start-sheet`, the places compared,
  `training.place.compared`; whole, adapter or full, `distill.train.lora-or-full`; the evaluation job,
  `distill.eval.job`) filled for this step, with its estimate of time, cost and what leaves the Mac before anything
  starts; an action that cannot run is disabled with its reason. After Fine-tune… and after Distil… come the same
  score, the same gate and the same Use This with Undo. *Tests (to write):*
  `TrainingActionsTests.swift::fineTuneSaysItsCorrectedLinesAndIsDisabledWithItsReasonBelowTheMinimum`,
  `TrainingActionsTests.swift::distilStartsWithNoCorrectionsAndItsSheetNamesTeachersStudentPagesAndCost`,
  `TrainingActionsTests.swift::distilWithSeveralTeachersSaysHowTheTrainingSetIsMade`.
- `training-window.actions.runs-are-activitys` — **[GAP]** (#5439; app) a started run is one Activity row
  (`training.run.one-row-in-activity`) on this Mac or a cluster through the existing runner; the window shows its
  phase on the step and in its Runs tab, links to it, and offers Activity's own Stop and Resume; it keeps no job state
  of its own. Test: `TrainingActionsTests.swift::aStartedRunIsShownFromActivitysRow`.
- `training-window.switch.offered-within-the-margin` — **[GAP]** (#4951, #5337; app) Switch… is offered on a candidate
  only when the gate passed: better than the current model past the noise band, or, against a paid or hosted teacher,
  within the project's bar of it (`distill.adopt.within-bar`); the sheet names the step, both models, both scores, the
  scope, and what will change in cost and speed; otherwise the control's help is the verdict. Test:
  `TrainingSwitchTests.swift::switchIsOfferedOnlyWhenTheGatePassedAndSaysWhy`.
- `training-window.switch.never-silent-always-undoable` — **[GAP]** (#4951; app and Fichero Server) a step's model
  changes only by the one audited action (`loopstate.switch-only-when-measured-better`); a switch made here needs the
  person's click; a switch made by automatic training, where a project chose that in setup, is announced in this
  window and in Activity when it happens; every switch is listed on the step with who or what made it, when, and both
  scores, and Switch Back restores the earlier model, which is kept. Test:
  `test_switch_history.py::test_every_switch_is_listed_and_switch_back_restores_the_earlier_model`.

A recipe taught as a whole. The step list's Score column and the recipe's Inspector draw it; Teach Recipe… shows the
plan and starts it:

- `training-window.recipe.plan-in-order` — **[GAP]** (#5941, #5440; Fichero Server) a recipe's training plan lists its
  trainable steps in run order, each with its method (distil, fine-tune), place and estimate, and the total; each
  step's training input is the output of the step before it as trained in this plan, or of that step's current model
  where it has no candidate that passed the gate, and the plan says which. Test:
  `test_recipe_plan.py::test_the_reader_trains_on_lines_from_the_retrained_line_finder`.
- `training-window.recipe.runs-as-ordered-jobs` — **[GAP]** (#5941, #5440; Fichero Server) starting the plan starts
  one ordinary training job per step, each waiting on the one before; a step whose candidate fails the gate does not
  stop the plan, the next step takes the current model's output and the plan's result says so; stopping the plan stops
  the running job and starts no more. Test:
  `test_recipe_plan.py::test_a_stage_that_fails_the_gate_is_skipped_and_named`.
- `training-window.recipe.one-held-out-set` — **[GAP]** (#5441; Fichero Server) within a recipe a held-out page is
  held out for every step: no step trains on a page another step is measured on. Test:
  `test_recipe_held_out.py::test_a_page_held_out_for_reading_trains_no_line_finder`.
- `training-window.recipe.end-score` — **[GAP]** (#5441; Fichero Server) the recipe's end score is its final step's
  measure on held-out pages run through every step, for the chain in use and for the chain of passed candidates; each
  step also answers its score on editor-corrected input and on the output of the step before it. Each figure has its
  range, the held-out lines and pages it rests on and whether they are enough (rule 4 of "How a score is shown";
  #8124); under the minimum it has no figure and the sentence of rule 8. Test: `test_recipe_end_score.py::test_the_end_score_is_worse_than_the_reader_on_perfect_lines`.
- `training-window.recipe.pane` — **[GAP]** (#5941; app) a recipe's step list and Inspector show its steps in run
  order, each with its model, state, its score on editor-corrected input and its score on the output of the step
  before it, and the end score for the chain in use and for the chain of passed candidates. The Score cell holds
  one figure, the step as the recipe runs it (on the output of the step before it), in the short form of rule 2 of
  "How a score is shown" ("about 4 in 100", "found 57 of 61"), its full words and detail as help; the score on
  editor-corrected input is in the Inspector. A step under its kind's minimum reads "Not scored", with the sentence
  that says how many more corrections give a score as help (rule 8), never a dash. The end score is a sentence in
  the recipe's Inspector: "From the page to the final text: about 6 wrong characters in 100 (between 4 and 8), on
  119 lines of 4 held-out pages." (#8124) Test:
  `TrainingRecipePaneTests.swift::eachStageShowsBothScoresAndTheRecipeItsEndScore`.
- `training-window.recipe.train-recipe` — **[GAP]** (#5941, #5440; app) Teach Recipe… shows the plan (order, method,
  place and estimate per step, the total, which step feeds which) and starts it; the steps' runs appear in order; when
  it ends the recipe's Inspector says which steps have a candidate that passed and offers one Switch… for those,
  listed one by one. Test: `TrainingRecipePaneTests.swift::thePlanNamesWhichStageFeedsWhich`.

### E. What leaves the main window

Hiding, not rewriting, as with the Activity and Models panes: no pane kind is added or removed and the windowing code
is untouched. Today one flag (`isWorkflowsEnabled`) shows all of these; it becomes two, and the main window's is off.

- `recipes-window.main-sidebar.has-no-workflows` — **[GAP]** (#4882, #6052; app) the main window does not show the
  sidebar's Workflows mode or its key, the Workflows section, Project › Workflows, the workflow item of the Add menu,
  or a workflow as a thing its panes select and open on the canvas. The views stay and are mounted in the Recipes
  window. Kept in the main window: the bar ("Run steps…"), the context menu's Run Step and Run Tool, the Inspector's
  Recipe section, the project's run strip and Set Up. *Test (to write):* MainSidebarHasNoWorkflowsTests,
  theMainWindowOffersNoWorkflowsModeSectionOrMenuItem.
- `recipes-window.main-window.opening-a-step-opens-recipes` — **[GAP]** (#4882, #6052; app) anything that opened the
  canvas in the main window opens the Recipes window on that row instead: a step's row wherever it is listed, Edit…
  on a document's menu and on the bar. *Test (to write):* MainSidebarHasNoWorkflowsTests,
  whatOpenedTheCanvasOpensTheRecipesWindow.
- `recipes-window.main-window.saved-workspace-falls-back` — **[GAP]** (#6052; app) a saved workspace that names the
  hidden mode opens in Library, as a retired mode does on restore, and says nothing. *Test (to write):*
  MainSidebarHasNoWorkflowsTests, aWorkspaceSavedInTheHiddenModeRestoresToLibrary.
- `recipes-window.words.recipe-step-tool` — **[GAP]** (#6052; app) every label in this window says Recipe, Step or
  Tool (the words are `../source/processing-model.md` sections A and B); "workflow", "chain", "node", "stage" and
  "compound tool" appear in no string the person reads here; a Tool made of other tools is listed as a Tool with "made
  of N tools" (N its count) as secondary text. *Test (to write):*
  RecipesWindowWordsTests, noLabelSaysWorkflowOrNode (a check over the window's string keys) and
  aToolMadeOfToolsSaysItsCount.
- `recipes-window.words.instructions-and-ingredients` — **[GAP]** (#6052; app; pending owner ruling, Recipes question
  2) what a step or tool takes in is its Ingredients and what it writes is under Makes, in every label of this window;
  "Reads", "Writes" and "inputs" appear in no string the person reads here. What a tool or step is told to do is its
  Instructions; the text field inside that group may be labelled Prompt. *Test (to write):* RecipesWindowWordsTests,
  noLabelSaysReadsWritesOrInputs.

## What it replaces: the existing specs, mapped

| Spec | Moves into the window | Stays where it is | Goes |
|---|---|---|---|
| `../source/recipe-designer.md` | Sharing: Share Recipe…, Use a Recipe…, the built-in recipes and recipe search list in the sidebar (`designer.share.*`); "Open in the Editor" and "Adjust in the editor" open this window. | Set Up's whole journey: the material, the path, the pages of steps, candidates and measures, Budget, Ready, Start. Set Up designs the project's recipe; "Start from a recipe" picks from this window's list. | Train a Model… opening Set Up. |
| `workflows.md` | The canvas editor (section A) as a step's Canvas view; default, locked workflows and Duplicate to Edit (section E) as Built-in; folders of workflows (section F) as the folders of Steps and Tools. | The bar (section D), in the main window, listing steps and tools; running, the run log and the trace (section C), which are Activity's and the Reader's. | The Workflows mode and section of the main window; a workflow as a selection in the main window's panes (`modes-to-panes.md`, the `.workflow(x)` row). |
| `workflow-node-config.md` | All of it, unchanged: the tool's popover on the canvas, and the same fields as the Inspector's Instructions group. | The model chooser's one list, shared with Models & Providers. | Nothing. |
| `training-window.md` | Sections A, C, D and E and the one-mechanism rule, as section D here. | Small screens, and MCP and the command line. | The window, its sidebar, the shared-layout section, and Recipe steps in Models opening it. |

## Build order

Smallest first; each step lands alone. Stages 1 to 3 need no change to Fichero Server.

### Stage 1 — Hide, the window from the views that exist, the ways in, the words

#### Step 1.1 — The main window's Workflows mode is hidden
- Behaviours: `recipes-window.main-sidebar.has-no-workflows`, `recipes-window.main-window.opening-a-step-opens-recipes`, `recipes-window.main-window.saved-workspace-falls-back`
- Tests: MainSidebarHasNoWorkflowsTests (to write)
- Size: S

#### Step 1.2 — The Recipes scene, its sidebar and search, from the views that exist
- Behaviours: `recipes-window.window.opens-on-the-row`, `recipes-window.sidebar.five-sections-and-search`, `recipes-window.step.detail-is-the-canvas`
- Tests: RecipesWindowTests, RecipesSidebarTests (to write)
- Depends on: 1.1
- Size: M

#### Step 1.3 — The ways in
- Behaviours: `recipes-window.window.ways-in`
- Tests: RecipesWaysInTests (to write)
- Depends on: 1.2
- Size: S

#### Step 1.4 — The Inspector's groups and the words
- Behaviours: `recipes-window.inspector.follows-the-selection`, `recipes-window.inspector.step-groups`, `recipes-window.inspector.language-group`, `recipes-window.words.recipe-step-tool`, `recipes-window.words.instructions-and-ingredients`
- Tests: RecipesInspectorTests, RecipesWindowWordsTests (to write)
- Depends on: 1.2
- Size: M

### Stage 2 — A recipe's steps in order; a step's three views

#### Step 2.1 — A recipe's step list
- Behaviours: `recipes-window.recipe.steps-in-order`
- Tests: RecipeDetailTests (to write)
- Depends on: 1.2
- Size: M

#### Step 2.2 — List, Canvas and Teach; a step's tools as a list
- Behaviours: `recipes-window.step.list-canvas-teach`, `recipes-window.step.tools-in-a-list`
- Tests: RecipesWindowTests, StepListViewTests (to write)
- Depends on: 2.1
- Size: M

### Stage 3 — Teach, first cut, from what exists

#### Step 3.1 — The Teach tab: the start sheet and the model cycle move in; Train a Model… opens here
- Behaviours: `recipes-window.teach.tab`, `recipes-window.teach.train-a-model-opens-here`, `training-window.stage.model-cycle-section`, `training-window.actions.distil-fine-tune-evaluate`, `training-window.actions.runs-are-activitys`
- Tests: TeachTabTests, ProjectTrainMenuTests, TrainingStagePaneTests.swift, TrainingActionsTests.swift (to write)
- Depends on: 1.4
- Size: M

### Stage 4 — Tools

#### Step 4.1 — The Tools section and a tool's page
- Behaviours: `recipes-window.tools.section-and-page`
- Tests: ToolPageTests (to write)
- Depends on: 1.2
- Size: M

#### Step 4.2 — Fichero Server keeps a tool's own instructions and runs one tool alone
- Behaviours: `recipes-window.tools.own-instructions-are-kept`, `recipes-window.tools.one-tool-runs-alone`
- Tests: test_tool_instructions, test_run_one_tool (to write)
- Size: M

#### Step 4.3 — Run Tool in the bar and the context menu
- Behaviours: `recipes-window.tools.run-from-the-bar-and-the-menu`
- Tests: RunToolMenuTests (to write)
- Depends on: 4.2
- Work: after the tools' names table (`../source/processing-model.md` Step 1.2).
- Size: S

### Stage 5 — Teach, in full

#### Step 5.1 — Fichero Server: the tree, each row's state, editors' truth
- Behaviours: `training-window.tree.one-read`, `training-window.tree.row-state-is-the-engines`, `training-window.truth.editors-only`
- Tests: test_training_tree.py, test_editor_truth.py (to write)
- Size: M

#### Step 5.2 — Fichero Server: the trend and the switch history
- Behaviours: `training-window.trend.from-kept-evaluations`, `training-window.switch.never-silent-always-undoable`
- Tests: test_training_trend.py, test_switch_history.py (to write)
- Size: M

#### Step 5.3 — The Teach view: ground truth, measure, trend
- Behaviours: `recipes-window.teach.view-holds-the-long-parts`, `training-window.stage.truth-listed-with-links`, `training-window.stage.measure-fits-the-stage`, `training-window.stage.trend`
- Tests: TeachViewTests, TrainingStagePaneTests.swift (to write)
- Depends on: 3.1, 5.1, 5.2
- Size: M

#### Step 5.4 — The full table, the worst examples, one mechanism, the switch
- Behaviours: `training-window.stage.teacher-and-students`, `training-window.stage.worst-first`, `training-window.one-mechanism`, `training-window.switch.offered-within-the-margin`
- Tests: TrainingStagePaneTests.swift, TrainingWindowTests.swift, TrainingSwitchTests.swift (to write)
- Depends on: 5.3
- Size: M

#### Step 5.5 — Fichero Server: a recipe's plan in order, one held-out set, the end score
- Behaviours: `training-window.recipe.plan-in-order`, `training-window.recipe.runs-as-ordered-jobs`, `training-window.recipe.one-held-out-set`, `training-window.recipe.end-score`
- Tests: test_recipe_plan.py, test_recipe_held_out.py, test_recipe_end_score.py (to write)
- Lines in: `../compute/training-and-evaluation.md` ("How a score is shown", rules 4 and 8; #8124)
- Depends on: 5.1
- Size: M

#### Step 5.6 — The Score column, the recipe's Inspector and Teach Recipe…
- Behaviours: `training-window.recipe.pane`, `training-window.recipe.train-recipe`
- Tests: TrainingRecipePaneTests.swift (to write)
- Lines in: `../compute/training-and-evaluation.md` ("How a score is shown", rules 2, 4 and 8; #8124)
- Depends on: 5.4, 5.5
- Size: M

### Stage 6 — Fichero Server: one library, kept per person

#### Step 6.1 — The library read and recipes kept per person
- Behaviours: `recipes-window.library.one-read`, `recipes-window.library.kept-per-person`
- Tests: test_recipes_library (to write)
- Size: M

#### Step 6.2 — A project keeps a copy; a step is reused by copy
- Behaviours: `recipes-window.library.project-keeps-a-copy`, `recipes-window.step.reused-by-copy`
- Tests: test_recipes_library (to write)
- Depends on: 6.1
- Size: M

#### Step 6.3 — Use, run and share from the window
- Behaviours: `recipes-window.recipe.use-run-share`
- Tests: RecipeDetailTests (to write)
- Depends on: 6.2, 2.1
- Size: S

After these: one name for a step on every screen and Translate as a step of its own
(`../source/recipe-designer.md` Stage 20), once the owner rules on them (Recipes question 6).

## Accessibility identifiers

`recipes-window.sidebar.search` · `recipes-window.sidebar.row.<id>` · `recipes-window.recipe.step.<id>` ·
`recipes-window.step.view` (the List, Canvas and Teach control) · `recipes-window.step.list` ·
`recipes-window.step.canvas` · `recipes-window.step.teach` · `recipes-window.tool.page` · `recipes-window.inspector` ·
`recipes-window.inspector.tab.step` · `recipes-window.inspector.tab.teach` · `recipes-window.inspector.tab.runs` ·
`recipes-window.toolbar.new` · `recipes-window.toolbar.duplicate` · `recipes-window.toolbar.use` ·
`recipes-window.toolbar.run`. The Teach tab's and view's controls keep the `training-window.*` identifiers listed in
`training-window.md`.

## Open questions for the owner

The six Recipes questions of 2026-12-10 are listed once, with the positions above, in
`windows-models-recipes-training.md`. Answered earlier by the owner (2026-11-28): the word Tool, "workflow" off the
screen, Step everywhere with "Stage" dropped, and the bar's name, "Run steps…".
