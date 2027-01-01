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
> The section "The improvement loop" (#8281), with section F and Stage 7, was added on 2026-12-20 and is DRAFT, not approved.
> Section G and Stage 8 (closing the window, the sidebar's rows, a recipe drawn as a flow; #8341) were added on 2026-12-21 from the owner's rulings of that day and are DRAFT for review.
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

## The improvement loop (#8281)

**Status: DRAFT, written 2026-12-20; not approved.** The owner's finding (2026-12-20, paraphrased): nothing in the app
lets a person improve a recipe and its models round after round, and an endangered-archives project (thousands of
photographed pages, several hands, a language few readers were trained on) needs exactly that. This section is one
journey through screens that are already specified, approved or queued; it adds only what joins them: a kept
**round**. Its new lines are section F of "Behaviours" and Stage 7 of "Build order".

A **round** is one turn of the loop on one share of a project's pages: run the recipe on the share, see how good each
step is for each hand, correct the lines the recipe is least sure of, try a change, take it or not, and go on to the
next share. Each round is kept and can be run again (`recipes-window.loop.round-is-kept`,
`recipes-window.loop.round-runs-again`).

**What it is built from.** Tags are the owning spec's, read on 2026-12-20; the app tree was read the same day and
holds no Recipes scene (nothing under `fichero/fichero/Views` names one), so every line of this window is [GAP] app.

| Part | Where it is specified | State |
|---|---|---|
| The window, a recipe's step list, a step's three views | Stages 1 and 2 here | [GAP]; Stage 1 approved to build |
| Teach, first cut: Fine-tune…, Distil…, Evaluate, the model cycle | Step 3.1 here | [GAP]; approved to build; the model cycle section [PARTIAL] |
| Teach in full: ground truth, measure, trend, the full table, worst lines, Use This with Undo | Stage 5 here | [GAP]; DRAFT |
| The unsure-line queue, a line corrected in place, a better reader taking over a hand | `../source/read-any-hand.md` (`hands.correct.*`, `hands.loop.better-reader-takes-over`, `hands.journey.*`); `../compute/correct-measure-distil.md` (`correct.ui.*`) | [GAP] |
| One comparison on the same held-out lines, its table and Use This | `../compute/training-and-evaluation.md` (`training.ab.*`); the queued gate steps `ab-*` (#8278) | the engine's table, order and Use This [OK]; the one compare and its screens [BROKEN] |
| The scorer, the worst lines, the confusion report | `training.eval.one-scorer` [OK], `training.errors.worst-lines` [GAP], `training.errors.confusions` [GAP]; queued (#8280) | as tagged |
| Look at the material: propose the source model's facts and a recipe from a sample | the queued detect-recipe step; `designer.material.*` in `../source/recipe-designer.md`; the source model as the one home of those facts (#8276, `../source/source-model.md`) | queued; no line in this spec until section F |
| Teach on a sample, run at scale on Hugging Face Jobs | queued (#8278); `source.recipe.step-runs-on-huggingface` [PARTIAL], `source.recipe.placement-by-scale` [PARTIAL], `training.place.hf-priced-first` [PARTIAL], `../compute/recipe-steps-at-scale.md` | as tagged |

**Rules that hold on every screen of the journey.** The app computes no count, score, verdict, estimate or next
action: it draws Fichero Server's answer for the round (`recipes-window.loop.round-is-kept`). A score is drawn the
one way ("How a score is shown", `../compute/training-and-evaluation.md`). Each screen has one primary action, the
one the round's answer names as next; every other control is secondary. Nothing leaves the Mac before the person has
seen what will leave and what it costs (`training.place.nothing-leaves-until-train`,
`training.ab.says-who-and-the-cost-first`).

```
┌ Recipes ─ Parish Registers ─────────────────────────────────────────────────────────────────────────┐
│ ROUNDS   1 ✓ 40 pages    2 ✓ 200 pages    3 ● 400 pages    [Run the Next Share…]                    │
│ Round 3: 212 lines are unsure in 2 hands. Correct 60 to score Hand B.          [Correct Lines…]     │
├─────────────────────────────────────────────────────────────────────────────────────────────────────┤
│    Step                 Hand A                  Hand B                    All                       │
│  1 Find Lines           found 57 of 61          found 40 of 52            found 97 of 113           │
│  2 Read Each Line       about 4 in 100          Not scored; 2 readers     about 9 in 100            │
│                         on 120 held-out lines   agree on 6 lines in 10    (between 7 and 12)        │
│  3 Review the Reading   about 3 in 100          Not scored                about 8 in 100            │
│                                                                                                     │
│  Worst lines (10)   Confusions   Trend                                        [Try a Change… ▾]     │
└─────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

### Screen 1 — Look at the material

- **Sees.** For a project with pages and no recipe, This Project says so and offers Look at the Material…. Its sheet
  shows the sample it will look at (how many pages, from which folders), then what it found, each as a sentence with
  where it came from: the script and language, the kinds of page, the hands it can tell apart, the condition, any
  transcriptions that came with the pages; and the recipe it proposes, as its steps in order with a reason each.
- **The one action.** Use This Recipe, which writes the facts to the source model and the recipe to the project;
  both are one audited, undoable action. Each fact can be changed before it.
- **Measured.** Nothing yet. A transcription that came with the pages is offered as ground truth once
  (`designer.material.imported-truth-asked-once`) and, if taken, gives round 1 a score at once.
- **Empty.** A project with no pages says to add some and offers Import. **Loading.** "Looking at 12 of 3,400
  pages…" with Stop (rule 7). **Error.** A page that cannot be read is named and skipped; if none can, the sheet says
  why and proposes nothing. A script no reader covers still gets a recipe, with the sentence that says so
  (`hands.journey.no-setup-first-hand`).
- **Built by.** `recipes-window.loop.look-at-the-material-door` [GAP]; the queued detect-recipe step;
  `designer.material.condition-suggested-from-a-sample` [PARTIAL], `designer.material.imported-transcriptions-detected`
  [MISSING]; the facts' home, #8276.

### Screen 2 — Run on a small share

- **Sees.** Run a Sample… on the recipe: how many pages (40 at first), drawn across the folders and the hands found,
  the place each step runs, and the estimate of time and cost with its basis, before anything starts.
- **The one action.** Start. The run is one row in Activity and round 1 in the Rounds strip.
- **Measured.** Time and cost a page for each step on each place, kept with the round; they are the basis of every
  later estimate (`recipes-window.loop.estimate-from-the-last-share`).
- **Empty.** With no recipe the button is disabled with its reason. **Loading.** The round's row says its phase in
  words, with Stop (rule 7; `training.run.one-row-in-activity`). **Error.** A failed page is counted and named, the
  rest land (`compute.recipe.stop-keeps-what-landed`); a refused place says why and names the places that can run it.
- **Built by.** `recipes-window.loop.share-is-drawn-across-hands-and-folders` [GAP],
  `recipes-window.loop.run-a-share-sheet` [GAP]; `recipes-window.recipe.use-run-share` [GAP] (Step 6.3),
  `workflows.defaults.declared-scope`, `recipes-run.timing.plan-says-time-from-measured-pages` [PARTIAL].

### Screen 3 — How good is it

- **Sees.** The round's table, a row for each step and a column for each hand, then All. A cell with enough corrected
  lines holds the error in words with its range and the lines it rests on. A cell without holds "Not scored", the
  agreement of two readers named as agreement, and the count of unsure lines. Under the table: the worst lines, each
  as its picture, the corrected text and the reading with the differing characters marked; and Confusions, what was
  read as what.
- **The one action.** Correct Lines…, on the cell or on the round's sentence.
- **Measured.** Per step and per hand: the contract's error on held-out lines (`measure.error.per-step-hand-project`);
  where there is no truth, agreement (`hands.calib.agreement-of-two-readers`) and unsure lines; the worst lines
  (`training.errors.worst-lines`); the confusions (`training.errors.confusions`).
- **Empty.** A round with no corrected line shows no figure anywhere, only the sentence that says how many
  corrections give one (rule 8; `training.eval.no-figure-without-truth`). **Loading.** Counts at once, figures as
  they arrive. **Error.** An answer that cannot be read says so and keeps the last one with its time.
- **Built by.** `recipes-window.loop.how-good-answer` [GAP], `recipes-window.loop.how-good-view` [GAP];
  `training-window.recipe.pane` [GAP] (Step 5.6), `training-window.stage.worst-first` [GAP] (Step 5.4); the scorer
  and confusion report, #8280.

### Screen 4 — Correct the unsure lines in place

- **Sees.** The Reader, on the round's queue, the least sure line first, with the line's picture and its reading; the
  status line says how many are corrected in this hand and what that buys ("38 corrected in Hand B; 22 more to
  score").
- **The one action.** Return confirms the line; typing fixes it in place; one key marks it not readable. Each is one
  audited action with undo, and the focus moves to the next line (`hands.correct.line-in-place`,
  `correct.ui.one-gesture`).
- **Measured.** A confirmed or fixed line is ground truth; one in ten pages is set aside, held out, and no screen
  says which (`hands.heldout.one-in-ten-silently`). "Not readable" teaches nothing
  (`correct.truth.unsure-teaches-nothing`).
- **Empty.** A round with no unsure line says so and offers the next action. **Loading.** The first line is shown
  before the queue is whole. **Error.** A correction that did not save stays in the field with the reason.
- **Built by.** `recipes-window.loop.correct-lines-from-the-round` [GAP]; `hands.correct.line-in-place` [GAP],
  `hands.correct.progress-per-hand` [GAP], `correct.ui.least-sure-first` [GAP] (the engine's `least_sure` in
  `fichero-server/src/fichero_server/recipes/what_to_check.py` orders pages today, not lines),
  `correct.ui.progress-line` [PARTIAL].

### Screen 5 — Try a change and compare

- **Sees.** Try a Change… on a step: Another Model…, Add a Review Pass, Change the Instructions… (the prompt or the
  guide), Fine-tune…, Distil… (a reasoning student among the students). Each says what it will run, where and at
  what cost, then adds a row to the one table: the step as it runs now and every candidate, on the same held-out
  lines, headed by the result in one sentence.
- **The one action.** Compare, on the sheet of the change chosen.
- **Measured.** Each candidate by the one scorer on the same held-out lines, with time and cost a page beside it
  (`training.ab.same-pages-one-scorer` [OK], `training.ab.cost-and-time-beside` [PARTIAL]); a difference inside the
  noise band reads "too close to call" (`training.ab.beats-current-by-noise-band` [GAP]).
- **Empty.** With too few corrected lines the table shows readings side by side and the sentence of rule 8.
  **Loading.** Each wait says what it waits for (`training.ab.waiting-says-why`). **Error.** A candidate that could
  not run stays as a row with its reason.
- **Built by.** `recipes-window.loop.a-change-is-a-candidate` [GAP], `recipes-window.loop.try-a-change-menu` [GAP];
  `training.ab.one-compare` [BROKEN], `training-window.actions.distil-fine-tune-evaluate` [GAP] (Step 3.1),
  `training-window.stage.teacher-and-students` [GAP] (Step 5.4), `training.ab.reasons` [PARTIAL]; the `ab-*` steps,
  #8278.

### Screen 6 — Use This, with Undo

- **Sees.** On a candidate that passed the gate, Use This; after it, the row reads In Use and one line names the
  step, what changed and both scores, with Undo. A better reader for one hand takes over that hand only.
- **The one action.** Use This.
- **Measured.** The gate's verdict in words (`distill.gate.one-rule`); the change is listed in the step's history
  with who or what made it and both scores.
- **Empty.** No candidate passed: no button, and the verdict is the sentence. **Loading.** None; the press answers
  at once and pages no person corrected are read again as a job. **Error.** A refused change says the engine's
  reason and changes nothing.
- **Built by.** `training.ab.use-this-audited` [OK], `training.ab.result-names-the-winner` [BROKEN],
  `training-window.switch.offered-within-the-margin` [GAP] (Step 5.4),
  `training-window.switch.never-silent-always-undoable` [GAP] (Step 5.2), `hands.loop.better-reader-takes-over`
  [GAP]. Nothing new.

### Screen 7 — Run the next share, or the whole archive

- **Sees.** Run the Next Share…: the pages left, a share size or All, the places that can run it (this Mac, other
  Macs, Hugging Face Jobs), and for each the time and the cost with their range and what they rest on ("from 240
  pages of round 3: about 9 hours on this Mac; about 50 minutes and $14 on Hugging Face Jobs"), against the
  project's cap.
- **The one action.** Start.
- **Measured.** Pages landed, time and cost against the estimate, kept with the round.
- **Empty.** Every page read: the sheet says so and offers Run Again on a round. **Loading.** The round's row in
  Activity, by step and by place (`compute.recipe.folder-shows-steps-done`). **Error.** A cost over the cap is
  refused before anything is sent, with the figure; a place that fell away mid-run keeps what landed.
- **Built by.** `recipes-window.loop.estimate-from-the-last-share` [GAP], `recipes-window.loop.run-a-share-sheet`
  [GAP]; `source.recipe.step-runs-on-huggingface` [PARTIAL], `source.recipe.placement-by-scale` [PARTIAL],
  `compute.recipe.cloud-batch-consent-and-cost` [PARTIAL]; run at scale on Hugging Face Jobs, #8278.

### Screen 8 — The trend over rounds

- **Sees.** For a step, one line a hand and one for all: the error at each round, a mark where the step changed
  (a model, the instructions, a review pass), and under it the corrected lines a round. Hovering a point names its
  round, model, lines and range.
- **The one action.** Run Again on a round, which repeats it on the same pages as they were then.
- **Measured.** The kept evaluations in round order on the same held-out lines; a changed held-out set starts a new
  line and says so (`training-window.trend.from-kept-evaluations`).
- **Empty.** One round: a single point and "One round so far". **Loading.** The points as they arrive.
  **Error.** A round whose model is gone is listed, and Run Again on it names what is missing and runs nothing.
- **Built by.** `recipes-window.loop.trend-over-rounds` [GAP], `recipes-window.loop.trend-shows-rounds-and-hands`
  [GAP], `recipes-window.loop.round-runs-again` [GAP]; `training-window.stage.trend` [GAP] (Step 5.3),
  `training.eval.per-facet` [GAP], `loopstate.correction-rate-falls` [GAP].

**Acceptance of the journey.** First, the whole of it in one UI test on public ground-truth sets, with every model's
answer recorded so that no token is spent (`recipes-window.loop.works-end-to-end`). Then a pilot, started by the
owner and not a builder step: the same eight screens on a COPY of a real archive the owner chooses, the originals
never written. Private material is in no fixture, no recorded answer, no spec, commit or issue; a pilot's report
holds counts and figures only.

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
- `recipes-window.recipe.steps-in-order` — **[PARTIAL]** (#6052; app; pending owner ruling, Recipes question 1) the editor
  opens a recipe as its steps in run order, one row each: on or off, the step's name, its ingredients, its model and
  place, its score. Add Step…, reorder, switch off and remove write through Fichero Server. A step whose ingredient
  nothing before it makes says so in a sentence under the step ("Step 6 needs a reading. Read Each Line makes one."),
  and an order the recipe check refuses is shown as its sentence, never saved silently. *Test (to write):*
  RecipeDetailTests, aRefusedOrderShowsTheChecksSentence and aMissingIngredientIsASentenceUnderTheStep.
  *Built (#7706, Step 2.1):* the rows (on or off, name, ingredients, model and place, score), the recipe check's sentence
  under its step, and switching a step off or on through the setup store. *Not built:* Add Step… and reorder (the engine
  assembles the order and has no route to set one). The score reads "Not scored" until Stage 5 teaches one.
- `recipes-window.step.list-canvas-teach` — **[PARTIAL]** (#6052; app; pending owner ruling, Recipes questions 1 and 4) a
  step has three views chosen by one toolbar control, List, Canvas and Teach; a step with one tool opens as the List;
  the choice is kept per step for the session. *Test (to write):* RecipesWindowTests,
  aStepWithOneToolOpensAsTheList.
- `recipes-window.step.tools-in-a-list` — **[PARTIAL]** (#6052; app) the List view shows a step's tools in run order, one
  row each with the tool's name in words, its ingredients and what it makes; choosing a row shows the tool in the
  Inspector. It draws the same step definition the canvas does and changes nothing the canvas cannot. *Test (to
  write):* StepListViewTests, theListIsTheCanvasToolsInRunOrder.
  *Built (#7707, Step 2.2):* the List, Canvas and Teach control, a step with one tool opening as the List, the choice
  kept per step for the session, the List in run order (a tool after the tools that feed it, others left to right), and a
  row's tool shown in the Inspector. *Position taken:* the Teach view is the Teach tab's content until Stage 5 builds the
  long parts; choosing a tool row leaves the step for the tool's row.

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
- `recipes-window.teach.view-holds-the-long-parts` — **[PARTIAL]** (#5941, #6052; app; ruled by the owner
  2026-12-18, Recipes question 4) Show All Results, or the toolbar's Teach control, opens the step's Teach view in
  the editor: the list of corrected examples with links to where each is corrected, the trend over evaluations, the
  full table of the current model and every candidate on the same held-out examples, and the history of switches
  with Switch Back.
  *Test (to write):* TeachViewTests, showAllResultsOpensTheTeachViewOnThatStep. **Built** (#7714): the Teach choice of a step's toolbar opens `RecipesTeachView` in the editor, with the trend and the step's measure; test `TeachViewTests`; **not built**: Show All Results, the list of corrected examples with links, the full table and the history of switches with Switch Back.
- `recipes-window.teach.train-a-model-opens-here` — **[GAP]** (#5652, #6052; app) Project › Train › Train a Model…
  opens the Recipes window on the project's recipe, not Set Up; Set Up's train offers stay and open the step here.
  Today the item opens Set Up (pinned by ProjectTrainMenuTests). *Test (to write):* ProjectTrainMenuTests,
  trainAModelOpensTheRecipesWindowOnTheProjectsRecipe.

The tree, the truth and the trend (Fichero Server):

- `training-window.tree.one-read` — **[PARTIAL]** (#5941; Fichero Server) one read returns the project's training tree:
  recipes with their steps in run order, steps that stand alone, and each tool that runs a model, every row carrying
  its loop answer (`distill.loop.one-answer-per-step`) and its contract (`stepcontract.every-step-declares-six`); a
  row that cannot be trained carries its reason. The read is bounded and paged, and the Recipes window reads it joined
  to its library read (`recipes-window.library.one-read`). Test:
  `test_training_tree.py::test_a_recipe_and_a_lone_workflow_read_back_as_one_tree`. **Built** (#7712): `GET /api/training/tree` (paged, 100 a page); a workflow that is not a step of a recipe is a row that cannot be trained, with its reason; **not built**: the tools that run a model, and the join to the library read.
- `training-window.tree.row-state-is-the-engines` — **[PARTIAL]** (#5941; Fichero Server) each row's state is one of a
  fixed list worked out in Fichero Server (enough to train, below the minimum with count and need, up to date,
  candidate ready, running with its phase, cannot be trained), from the kind's minimum
  (`training.propose.greyed-until-enough`) and editor-corrected examples only. Test:
  `test_training_tree.py::test_below_the_minimum_says_the_count_and_the_need`. **Built** (#7712): `enough`, `below-minimum` and `cannot-be-trained`, at the bake-off's minimum (100 lines on 2 pages for a reader, 2 pages for regions); **not built**: `up-to-date`, `candidate ready` and `running`, which need the loop answer of a step (`distill.loop.one-answer-per-step`).
- `training-window.truth.editors-only` — **[PARTIAL]** (#5404, #5941; Fichero Server) the ground truth a step trains on
  and is measured against is the answers of the project's named editors; other people's answers are returned beside
  it, counted, with who gave each, and are in no training set and no held-out set. Test:
  `test_editor_truth.py::test_a_non_editors_correction_is_listed_and_trains_nothing`. **Built** (#7712) in the tree's counts: an editor is a person with the library role editor or owner; a library with no roles, and an answer naming no author, count as the owner's; **not built**: the training sets and held-out sets themselves still read every person-made pass (`kraken_set`, `held_out`), so a non-editor's answer still trains there.
- `training-window.trend.from-kept-evaluations` — **[PARTIAL]** (#5441; Fichero Server) a step's trend is its kept
  evaluations (`distill.eval.stored-on-the-model-node`) in time order on the same held-out set, each with the model,
  date, examples and range, and the points where the step's model was switched; an evaluation on a different held-out
  set starts a new line and says so. Test: `test_training_trend.py::test_a_changed_held_out_set_starts_a_new_line`. **Built** (#7713): `GET /api/training/steps/{step_id}/trend` for Kraken readers, one line per held-out set; **not built**: a vision model's card, and the trend per hand.

A step in the Teach tab and the Teach view (app):

- `training-window.stage.truth-listed-with-links` — **[PARTIAL]** (#5404, #5941; app) the step's Teach view lists its
  ground truth: the count in the step's unit, held out, new since the last training, and each example with its picture
  or text, its editor and date, and train or held out; a click opens the example on the surface where it is corrected;
  non-editors' answers are one line beneath, "kept, not ground truth", with their count. Test:
  `TrainingStagePaneTests.swift::aTruthRowOpensItsLineInTheReader`. **Built** (#7714): the count in lines and pages by the editors and the others' one line, "kept, not ground truth" (`TeachViewTests.theTruthIsTheEditorsOnlyAndTheOthersAreOneLineBeneath`); **not built**: the list of examples with their links, held out and new since the last training (the tree read gives counts only).
- `training-window.stage.measure-fits-the-stage` — **[PARTIAL]** (#5441; app) the measure shown is the one the step's
  contract declares, by Fichero Server's scorer for it (`training.eval.one-scorer`, `training.eval.wer-beside-cer`,
  `training.eval.layout-overlap`, `training.eval.lines-found`, `training.eval.names-precision-recall`,
  `training.eval.boundaries`, `training.eval.fields-exact-and-cer`): one figure with its range
  (`measure.error.range-is-stated`), the examples and the date, said in the measure's plain words with what it
  rests on and whether that is enough (rules 2 and 4 of "How a score is shown"; #8124), and a sentence, never a
  dash, when the step has too few corrected examples to score (rule 8). A rate that is not an error is never shown as one
  (`measure.rates-are-not-errors`). Test:
  `TrainingStagePaneTests.swift::aSegmenterShowsOverlapAndAReaderShowsCharacterAndWordError`. **Built** (#7714): the contract's measure of the latest kept evaluation with its range, examples and date, and a sentence when there is none (`TeachViewTests.theMeasureIsTheContractsWithItsRangeAndWhatItRestsOn`); **not built**: the scorer per kind other than the engine's error per step, and the plain-words sufficiency of rule 4.
- `training-window.stage.trend` — **[PARTIAL]** (#5441; app) the measure's trend is a line of the step's evaluations with
  a mark at each switch; hovering a point names its model, date, examples and range; a new held-out set starts a new
  line with its reason. Test: `TrainingStagePaneTests.swift::theTrendMarksWhereTheModelChanged`. **Built** (#7714): a chart line per held-out set with the reason a new line began, a hover naming model, date, examples and range, and the switches listed beneath (`TeachViewTests.theTrendKeepsWhereTheModelChangedAndWhyANewLineBegan`); **not built**: the mark drawn on the chart at each switch.
- `training-window.stage.teacher-and-students` — **[PARTIAL]** (#4951, #5941; app) one table shows the step's current
  model and each candidate on the same held-out ground truth, headed by the one sentence of the result (rule 1 of
  "How a score is shown"; #8124): score and range in words (rule 2), difference from the current model,
  speed and cost per unit (rule 5), memory, where it can run, how it was made, and the gate's verdict in words
  (`distill.gate.one-rule`); it is the A/B table's data and order (`training.ab.same-pages-one-scorer`,
  `training.ab.cost-and-time-beside`, `training.ab.fixed-order`); a candidate that lost stays, marked; a row opens its
  card in Models. Test: `TrainingStagePaneTests.swift::aCandidateRowShowsScoreCostSpeedAndVerdictBesideTheTeacher`. **Built** (#7715): the Teach view's table of the step's current model and each candidate of the latest held-out line, headed by one sentence, with score and range in words, the difference from the current model and the gate's verdict, a loser kept and marked (`TeachTableTests.aCandidateRowShowsScoreDifferenceAndVerdictBesideTheCurrentModel`); **not built**: speed, cost, memory, where it can run, how it was made, and a row opening its card in Models (the trend carries none of them).
- `training-window.stage.worst-first` — **[PARTIAL]** (#5441; app) Show Errors lists the held-out examples the chosen
  model got most wrong, ten at first, each with its picture and under it the editor's answer and the model's, one
  above the other with every differing character marked in both (`training.errors.worst-lines`; rule 3 of "How a
  score is shown"; #8124), and opens one where it is corrected. Test:
  `TrainingStagePaneTests.swift::showErrorsListsTheWorstHeldOutExamplesFirst`. **Built** (#7715): Show Errors in the Teach view lists ten worst examples a point carries, the editor's answer and the reading one above the other with each differing character in square brackets in both (`TeachTableTests.aReadingIsMarkedInBothTextsWhereItDiffers`); **not built**: the engine keeping the ten lines (`training.errors.worst-lines`), the line's picture, and opening one where it is corrected; until then the view says none are kept.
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
- `training-window.one-mechanism` — **[PARTIAL]** (#5941; app) the Recipes window has no code per kind of step beyond the
  measure's label and unit, which come from the contract: a reader, a segmenter, a names tagger and a canvas
  recognizer draw from the same views, and a step added to the registry appears with no change to the app. Test:
  `TrainingWindowTests.swift::aStageKindTheAppHasNeverSeenStillDraws`. **Built** (#7715): the Teach view and its table read the unit and the measure's label from the step's contract and hold no code per kind (`TeachTableTests.aStageKindTheAppHasNeverSeenStillDraws`); **not built**: the same check over the Teach tab and the Score column.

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
- `training-window.switch.offered-within-the-margin` — **[PARTIAL]** (#4951, #5337; app) Switch… is offered on a candidate
  only when the gate passed: better than the current model past the noise band, or, against a paid or hosted teacher,
  within the project's bar of it (`distill.adopt.within-bar`); the sheet names the step, both models, both scores, the
  scope, and what will change in cost and speed; otherwise the control's help is the verdict. Test:
  `TrainingSwitchTests.swift::switchIsOfferedOnlyWhenTheGatePassedAndSaysWhy`. **Built** (#7715): Use This is enabled only on a candidate the engine holds an offer for, which it writes only after the gate passed, and the control's help is the verdict otherwise (`TeachTableTests.switchIsOfferedOnlyWhenTheGatePassedAndSaysWhy`); **not built**: the sheet naming both scores, the scope and the change in cost and speed, and the within-the-bar rule against a hosted teacher.
- `training-window.switch.never-silent-always-undoable` — **[PARTIAL]** (#4951; app and Fichero Server) a step's model
  changes only by the one audited action (`loopstate.switch-only-when-measured-better`); a switch made here needs the
  person's click; a switch made by automatic training, where a project chose that in setup, is announced in this
  window and in Activity when it happens; every switch is listed on the step with who or what made it, when, and both
  scores, and Switch Back restores the earlier model, which is kept. Test:
  `test_switch_history.py::test_every_switch_is_listed_and_switch_back_restores_the_earlier_model`. **Built** (#7713): every switch by the one writer is listed (`GET /api/training/steps/{step_id}/switches`) and Switch Back restores the replaced model (`POST /api/training/steps/{step_id}/switch-back`); **not built**: the announcement of an automatic switch in Activity, and the click in the app.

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

### F. The improvement loop (#8281)

The lines the journey of "The improvement loop" adds; every other line it draws is cited there under its own id and
is not restated. A round's record, its share, its answer, its estimate and its trend are Fichero Server's; the app
draws them.

- `recipes-window.loop.round-is-kept` — **[GAP]** (#8281; Fichero Server) a round is one kept record of a project's
  recipe: its number, the pages of its share and how they were drawn, the recipe's version with each step's model,
  place and instructions as they were, the run, the corrected lines counted when it was measured, each step's and
  hand's measure, each change tried and the one taken, and the time and cost measured. One bounded, paged read lists
  a recipe's rounds, and the newest carries its state in words and the one next action (look at the material, run a
  sample, correct lines with the count, try a change, use the candidate that passed, run the next share). *Test (to
  write):* test_improvement_rounds, a share run and then 20 corrected lines read back as round 1 with the next
  action "try a change".
- `recipes-window.loop.share-is-drawn-across-hands-and-folders` — **[GAP]** (#8281; Fichero Server) a share is N
  pages drawn by one function from the pages no earlier round read, spread over the project's folders and, where
  hands are known, its hands (a page of no known hand belongs to the default hand); the same project, seed and N
  draw the same pages; the next share never repeats a page unless the person asks. *Test (to write):*
  test_improvement_share, 40 pages of 3 folders and 2 hands hold every folder and both hands, and a second draw
  shares no page with the first.
- `recipes-window.loop.how-good-answer` — **[GAP]** (#8281, #8280; Fichero Server) one answer for a round gives, for
  each step and each hand and for all hands: the step's error with its range and the held-out lines behind it where
  the corrected lines meet the minimum (`measure.error.per-step-hand-project`); otherwise no figure, the agreement
  of two readers named as agreement (`hands.calib.agreement-of-two-readers`), the count of unsure lines and the
  sentence that says how many corrections give a score; and the round's worst lines and confusions
  (`training.errors.worst-lines`, `training.errors.confusions`). *Test (to write):* test_round_how_good, two hands,
  one under the minimum: one figure with its range, one agreement with its sentence and no figure.
- `recipes-window.loop.a-change-is-a-candidate` — **[GAP]** (#8281, #8278; Fichero Server) a change to a step that
  is not a model (its instructions, its guide, a review pass added after it) is a candidate of the one comparison
  (`training.ab.one-compare`) as a model is: run on the same held-out lines, scored by the one scorer, kept with
  the round, and taken only by the one audited, undoable action, which writes the change to the project's recipe
  and bumps its version. A candidate not taken changes nothing in the recipe. *Test (to write):*
  test_change_is_a_candidate, changed instructions are scored beside the step as it runs, taking them changes the
  recipe's version and undo restores the earlier text.
- `recipes-window.loop.estimate-from-the-last-share` — **[GAP]** (#8281, #8278; Fichero Server) the estimate for a
  share or for every page left gives, for each place that can run the recipe (this Mac, the person's other Macs,
  Hugging Face Jobs), the time and the cost with their range, from the time and cost a page the last round measured
  for each step on that place (`recipes-run.timing.plan-says-time-from-measured-pages`), and says what it rests on;
  a place no round measured is estimated from the model's card and says so; a cost over the project's cap is
  refused with the figure. *Test (to write):* test_round_estimate, 40 measured pages at 12 s a page estimate 1,000
  pages at 200 minutes with a range, and an unmeasured place says "estimated".
- `recipes-window.loop.round-runs-again` — **[GAP]** (#8281; Fichero Server) Run Again on a round runs its pages
  with the recipe's version, models, places and instructions the round kept, as one audited run that is a new
  round naming the one it repeats; the earlier readings stay as versions and a person's correction is never
  overwritten; where a model or a place the round names is gone, nothing runs and the answer names what is missing.
  *Test (to write):* test_round_runs_again, a repeated round reads the same pages with the kept version and leaves
  a corrected line alone; a round whose model was removed is refused by name.
- `recipes-window.loop.trend-over-rounds` — **[GAP]** (#8281; Fichero Server) a step's trend
  (`training-window.trend.from-kept-evaluations`) is also answered per hand, each point naming its round, with the
  corrected lines a round and a mark at each change taken (a model, the instructions, a review pass). *Test (to
  write):* test_round_trend, three rounds and one change give three points a hand and one mark.
- `recipes-window.loop.look-at-the-material-door` — **[GAP]** (#8281, #8276; app) This Project, for a project with
  pages and no recipe, offers Look at the Material…; the recipe's Inspector offers it again later. Its sheet draws
  the queued detect-recipe answer: the sample, each fact found with where it came from, and the recipe proposed
  with a reason a step. Use This Recipe writes the facts to the source model and the recipe to the project and
  selects the recipe in the window. *Test (to write):* RecipesLoopTests,
  lookAtTheMaterialShowsTheFactsAndTheRecipeAndUseThisSelectsIt.
- `recipes-window.loop.rounds-strip` — **[GAP]** (#8281; app) a recipe under This Project shows its rounds above its
  step list: one item a round with its number and pages, the newest round's state as one sentence, and the round's
  next action as the one prominent button; choosing an earlier round shows that round's table. The strip and the
  button are drawn from the rounds read and from nothing the app works out. *Test (to write):* RecipesLoopTests,
  theStripShowsEachRoundAndTheServersNextActionIsTheOneProminentButton.
- `recipes-window.loop.run-a-share-sheet` — **[GAP]** (#8281; app) Run a Sample… and Run the Next Share… open one
  sheet, the scope of Run… (`recipes-window.recipe.use-run-share`) set to a share: its size or All, where its pages
  come from, each place with its time and cost, their range and their basis, and the project's cap; Start is
  disabled with the reason when the engine refuses. *Test (to write):* RecipesLoopTests,
  theShareSheetShowsEachPlacesEstimateAndItsBasisBeforeStart.
- `recipes-window.loop.how-good-view` — **[GAP]** (#8281, #8280; app) the round's table has a row a step and a column
  a hand, then All; a cell draws the answer's figure in the words of "How a score is shown", or "Not scored" with
  the agreement and the unsure lines, never a dash; Worst Lines and Confusions open under it; a cell's Correct
  Lines… opens that step's and hand's queue. *Test (to write):* RecipesLoopTests,
  aHandWithoutTruthShowsAgreementAndUnsureLinesAndNoFigure.
- `recipes-window.loop.correct-lines-from-the-round` — **[GAP]** (#8281; app) Correct Lines… opens the Reader on the
  round's queue, the first line focused (`hands.correct.line-in-place`); the Reader's status line says the lines
  corrected in the hand and how many more give a score; the window's round sentence and its cells follow each
  correction without a reload. *Test (to write):* RecipesLoopTests,
  correctLinesOpensTheReaderOnTheQueueAndTheRoundsCountFollows.
- `recipes-window.loop.try-a-change-menu` — **[GAP]** (#8281, #8278; app) Try a Change… on a step offers Another
  Model…, Add a Review Pass, Change the Instructions…, Fine-tune… and Distil…; each opens its existing sheet
  (Compare Readers…, the step's Instructions, `training-window.actions.distil-fine-tune-evaluate`) with its cost
  first, and its result is a row of the one table (`training-window.stage.teacher-and-students`), where Use This
  and Undo are. *Test (to write):* RecipesLoopTests, changedInstructionsBecomeARowOfTheOneTableWithUseThis.
- `recipes-window.loop.trend-shows-rounds-and-hands` — **[GAP]** (#8281; app) the Teach view's trend
  (`training-window.stage.trend`) draws one line a hand and one for all, a point a round, the marks of the changes
  taken and the corrected lines a round; a point offers Run Again. *Test (to write):* RecipesLoopTests,
  theTrendHasALineAHandAndAPointARound.
- `recipes-window.loop.works-end-to-end` — **[GAP]** (#8281; app and Fichero Server) the journey as a person runs
  it, in one UI test on a seeded project of public ground-truth pages in two hands, every model's answer recorded
  and replayed so that no token is spent and no network is used: Look at the Material… proposes a recipe; a sample
  of the pages runs as round 1; the table shows a figure for the hand with truth and agreement for the other;
  correcting the asked lines gives the second hand its figure; changed instructions and a second reader are
  compared on the same held-out lines; Use This changes the step and Undo restores it; the next share shows its
  estimate and runs as round 2; the trend shows two points a hand; Run Again on round 1 reads its pages with round
  1's version. A recorded answer that is missing fails the test, never skips it. *Test (to write):*
  ImprovementLoopUITests, theWholeJourneyOnPublicGroundTruthWithRecordedAnswers.

### G. Closing the window, the sidebar's rows, and a recipe shown as it works (owner 2026-12-21, #8341; DRAFT for review)

The owner's rulings of 2026-12-21, paraphrased; each line is DRAFT until reviewed. They add to section B and change
none of its lines: where `recipes-window.sidebar.five-sections-and-search` says a row shows "its name, count and
state", the lines here say how the state is drawn and what a section with no rows shows.

- `recipes-window.close.closes-wherever-it-opens` — **[GAP]** (#8341; app; owner 2026-12-21; DRAFT) the Recipes window
  can be closed wherever it opens: as a window, by its close button and ⌘W; where Esc closes the surface it is shown
  in, by Esc; and when it is shown inside the main window, by a back control that returns the main window to what it
  showed before. No presentation of Recipes leaves the person without a way out. *Test (to write):*
  RecipesWindowCloseTests, theWindowClosesByItsButtonAndCommandW and shownInTheMainWindowItHasABackControl.
- `recipes-window.sidebar.icon-per-section-and-group` — **[GAP]** (#8341; app; owner 2026-12-21; DRAFT) every section
  of the sidebar and every step group has an icon before its name; no section or group row is text alone. *Test (to
  write):* RecipesSidebarTests, everySectionAndStepGroupHasAnIcon.
- `recipes-window.sidebar.group-names-have-no-leading-slash` — **[GAP]** (#8341; app; owner 2026-12-21; DRAFT) a step
  group's name is drawn without a leading slash: "Books", not "/Books". The stored folder path is not changed; only
  the name the person reads. *Test (to write):* RecipesSidebarTests, aGroupNameIsDrawnWithoutALeadingSlash.
  *Built note (#8341):* the group row's title drops the leading slashes (`fichero/fichero/Views/RecipesWindow/RecipesSidebarModel.swift`); the test is `groupNamesHaveNoLeadingSlash` in `fichero/Tests/Unit/general/Views/RecipesWindow/RecipesSidebarTests.swift`. Not yet run remotely: the swift-tests try was refused for GitHub's concurrency cap.
- `recipes-window.sidebar.empty-section-is-hidden-or-one-line` — **[GAP]** (#8341; app; owner 2026-12-21; DRAFT) a
  section with no rows is either not drawn or drawn as its heading with one clear line saying what goes there; never
  a heading with nothing under it. *Test (to write):* RecipesSidebarTests,
  anEmptySectionIsHiddenOrSaysOneLine.
- `recipes-window.sidebar.state-is-a-badge-not-the-name` — **[GAP]** (#8341; app; owner 2026-12-21; DRAFT) a row's
  state ("Locked", "Untested") is a small badge on the row or a line in the Inspector; it takes no width from the
  name, which is cut short only when the sidebar is too narrow for the name alone. *Test (to write):*
  RecipesSidebarTests, theStateBadgeTakesNoWidthFromTheName.
- `recipes-window.sidebar.full-name-on-hover` — **[GAP]** (#8341; app; owner 2026-12-21; DRAFT) a row whose name is
  cut short shows the name in full on hover (its tooltip), and the accessibility label is the full name. *Test (to
  write):* RecipesSidebarTests, aRowsHelpAndLabelAreItsFullName.
- `recipes-window.recipe.drawn-as-a-flow` — **[GAP]** (#8341; app; owner 2026-12-21; DRAFT) a recipe is drawn as a
  flow, input → step → step → output, so the window shows how the recipe works. Each step in the flow says its
  purpose, its model, what it suits, its measured quality and its cost. The figures are Fichero Server's for that
  step (the scores of section D, the cost of a run); a step never measured says "Not measured", never a number the
  app made. The flow draws the same recipe the step list does (`recipes-window.recipe.steps-in-order`) and changes
  nothing that list cannot. *Test (to write):* RecipeFlowTests, theFlowIsInputStepsOutputInRunOrder and
  anUnmeasuredStepSaysNotMeasured.
- `recipes-window.step.says-what-it-needs-and-an-example` — **[GAP]** (#8341; app; owner 2026-12-21; DRAFT) a step
  shows what it needs (its ingredients, and what must have run before it) and one example of what it does, the
  material before the step and after it. *Test (to write):* RecipeFlowTests, aStepShowsItsNeedsAndABeforeAfterExample.
- `recipes-window.empty.explains-and-offers-starters` — **[GAP]** (#8341; app; owner 2026-12-21; DRAFT) with no recipe
  selected or none in the project, the window's empty state says in a sentence or two what a recipe is and offers two
  or three recipes to start with, each one click to open. *Test (to write):* RecipesEmptyStateTests,
  theEmptyStateExplainsRecipesAndOffersTwoOrThree.

### H. Identify Documents, the review table (#8459)

Fichero Server holds the proposals and the tags (`processing-model.md`, `recipes.identify-documents`,
`recipes.identify-review`); the app draws them.

- `recipes-window.identify-review-table` — **[GAP]** (#8459; app) the review of Identify Documents is a table with
  one row per document and the columns languages, scripts, hand, date range, content note and confidence. A cell is
  edited in place; each row has Accept, and the table has Accept All Above a confidence the person sets (default
  0.9) and shows how many rows that takes. An accepted row shows its tags and the person as their author; a
  correction is kept as the person's. The table is reachable by keyboard and each row, cell and button has an
  accessibility identifier under `recipes-window.identify.`. Acceptance: with five proposals, three at or above 0.9,
  Accept All Above 0.9 accepts three and leaves two; editing a language cell and accepting sets that tag. *Tests (to
  write):* IdentifyReviewTableTests, bulkAcceptTakesOnlyRowsAtOrAboveTheThreshold and
  editingACellThenAcceptingTagsTheCorrectedValue.

### I. Recipes and steps cite their sources (#9409; with #9349 and #9394)

Every recipe and every step says where its design comes from. The shipped recipes' cards and the share file carry the
same list (`source/recipe-designer.md`, section 13). A reading step's sources include those of the reading guide it
resolved, rule by rule (`reading/reading-guides.md`, #9562).

- `recipes-window.sources.step-and-recipe-carry-sources` — **[GAP]** (#9409; Fichero Server) a step and a recipe carry a
  list of sources. A source is a project item (a paper), a knowledge-graph claim (quote and page), a measured run or
  bake-off in this project, or a person's note, each with a short why (for example "reviewer differs from the reader:
  correction helped only with a different model", with the claim). *Test (to write):* test_recipe_sources.py, a step
  with a source of each of the four kinds reads back with its why, and a source with no why is refused.
- `recipes-window.sources.shown-on-the-step-card` — **[GAP]** (#9409; app) the step's card shows its Sources; a source
  opens its claim or page in one click; Copy Citation puts it on the clipboard in the project's citation style (#9394).
  *Test (to write):* RecipeSourcesTests, a claim source opens the page, and Copy Citation gives the style's text.
- `recipes-window.sources.a-change-cites-its-reason` — **[GAP]** (#9409; Fichero Server) when a step's model or settings
  change, the change records its reason and sources: a bake-off winner, a paper's finding or the owner's ruling. A change
  with none is flagged as unexplained, as an agent's change to a project's readers is today. *Test (to write):*
  test_recipe_sources.py, a model change with a bake-off source is recorded and one with none is flagged.
- `recipes-window.sources.shipped-steps-cite-in-the-card` — **[GAP]** (#9409, #9349; Fichero Server) a shipped recipe's
  card YAML has a `sources:` field on the recipe and on each step; a test fails a shipped step with no source or with
  "none: owner choice". The paleographic review presets (`transcribe_paleography`, the three-lens
  `transcribe_paleography_review`) cite per lens (abbreviations, letterforms, period spelling, diplomatic against
  normalised) the papers or practice it rests on (owner 2026-12-31). *Test (to write):* test_shipped_recipe_sources.py,
  every shipped step has a source, and each paleography lens names its own.
- `recipes-window.sources.export-carries-the-bibliography` — **[GAP]** (#9409; Fichero Server) a recipe exported or
  published carries its bibliography (see `designer.share.export-carries-bibliography`). *Test (to write):*
  test_recipe_sources.py, an export lists every source of every step once.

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

### Stage 7 — The improvement loop (#8281)

The steps the journey adds, in order, about one worker-hour each; Fichero Server before the app. They come after
the steps that build what the journey draws: Stages 1, 2 and 3.1 and Stage 5 here, the correction queue and the
per-hand measure (`../source/read-any-hand.md`, `../compute/correct-measure-distil.md`), the one comparison and its
gate (`../compute/training-and-evaluation.md`; the `ab-*` steps, #8278), the scorer and confusion report (#8280),
detect-recipe, and the source model as the home of the material's facts (#8276).

#### Step 7.1 — Fichero Server: a round is kept, and its share is drawn
- Behaviours: `recipes-window.loop.round-is-kept`, `recipes-window.loop.share-is-drawn-across-hands-and-folders`
- Tests: test_improvement_rounds, test_improvement_share (to write)
- Size: M

#### Step 7.2 — Fichero Server: how good a round is, per step and per hand
- Behaviours: `recipes-window.loop.how-good-answer`
- Tests: test_round_how_good (to write)
- Depends on: 7.1
- Work: after `measure.error.per-step-hand-project` and the scorer's confusion report (#8280).
- Size: M

#### Step 7.3 — Fichero Server: a change to a step is a candidate
- Behaviours: `recipes-window.loop.a-change-is-a-candidate`
- Tests: test_change_is_a_candidate (to write)
- Depends on: 7.1
- Work: after `training.ab.one-compare` (#8278).
- Size: M

#### Step 7.4 — Fichero Server: the estimate from the last share; a round runs again
- Behaviours: `recipes-window.loop.estimate-from-the-last-share`, `recipes-window.loop.round-runs-again`
- Tests: test_round_estimate, test_round_runs_again (to write)
- Depends on: 7.1
- Size: M

#### Step 7.5 — Fichero Server: the trend per hand over rounds
- Behaviours: `recipes-window.loop.trend-over-rounds`
- Tests: test_round_trend (to write)
- Depends on: 5.2, 7.1
- Size: S

#### Step 7.6 — The Rounds strip and Look at the Material…
- Behaviours: `recipes-window.loop.rounds-strip`, `recipes-window.loop.look-at-the-material-door`
- Tests: RecipesLoopTests (to write)
- Depends on: 2.1, 7.1
- Work: after detect-recipe.
- Size: M

#### Step 7.7 — Run a Sample… and Run the Next Share…
- Behaviours: `recipes-window.loop.run-a-share-sheet`
- Tests: RecipesLoopTests (to write)
- Depends on: 7.4, 7.6
- Size: S

#### Step 7.8 — The round's table and Correct Lines…
- Behaviours: `recipes-window.loop.how-good-view`, `recipes-window.loop.correct-lines-from-the-round`
- Tests: RecipesLoopTests (to write)
- Depends on: 7.2, 7.6
- Work: after `hands.correct.line-in-place`.
- Size: M

#### Step 7.9 — Try a Change…
- Behaviours: `recipes-window.loop.try-a-change-menu`
- Tests: RecipesLoopTests (to write)
- Depends on: 3.1, 5.4, 7.3
- Size: M

#### Step 7.10 — The trend shows rounds and hands
- Behaviours: `recipes-window.loop.trend-shows-rounds-and-hands`
- Tests: RecipesLoopTests (to write)
- Depends on: 5.3, 7.5
- Size: S

#### Step 7.11 — The whole journey in one UI test, with recorded answers
- Behaviours: `recipes-window.loop.works-end-to-end`
- Tests: ImprovementLoopUITests (to write)
- Depends on: 7.7, 7.8, 7.9, 7.10
- Size: M

After Stage 7, the pilot of "The improvement loop": the owner's to start, on a copy of an archive the owner chooses.

After these: one name for a step on every screen and Translate as a step of its own
(`../source/recipe-designer.md` Stage 20), once the owner rules on them (Recipes question 6).

### Stage 8 — Closing, the sidebar's rows, a recipe as a flow (owner 2026-12-21, #8341; DRAFT for review)

Section G. App only; after Stage 1, which builds the window these steps change.

#### Step 8.1 — The window closes wherever it opens (#8341)
- Behaviours: `recipes-window.close.closes-wherever-it-opens`
- Tests: RecipesWindowCloseTests (to write)
- Depends on: 1.2
- Size: S

#### Step 8.2 — The sidebar's rows: icons, names without a slash, empty sections, the state as a badge, the full name on hover (#8341)
- Behaviours: `recipes-window.sidebar.icon-per-section-and-group`, `recipes-window.sidebar.group-names-have-no-leading-slash`, `recipes-window.sidebar.empty-section-is-hidden-or-one-line`, `recipes-window.sidebar.state-is-a-badge-not-the-name`, `recipes-window.sidebar.full-name-on-hover`
- Tests: RecipesSidebarTests (to write)
- Depends on: 1.2
- Size: M

#### Step 8.3 — A recipe drawn as a flow; a step says what it needs and shows an example (#8341)
- Behaviours: `recipes-window.recipe.drawn-as-a-flow`, `recipes-window.step.says-what-it-needs-and-an-example`
- Tests: RecipeFlowTests (to write)
- Depends on: 2.1
- Size: M

#### Step 8.4 — The empty state explains recipes and offers two or three (#8341)
- Behaviours: `recipes-window.empty.explains-and-offers-starters`
- Tests: RecipesEmptyStateTests (to write)
- Depends on: 1.2
- Size: S

## Accessibility identifiers

`recipes-window.sidebar.search` · `recipes-window.sidebar.row.<id>` · `recipes-window.recipe.step.<id>` ·
`recipes-window.step.view` (the List, Canvas and Teach control) · `recipes-window.step.list` ·
`recipes-window.step.canvas` · `recipes-window.step.teach` · `recipes-window.tool.page` · `recipes-window.inspector` ·
`recipes-window.inspector.tab.step` · `recipes-window.inspector.tab.teach` · `recipes-window.inspector.tab.runs` ·
`recipes-window.toolbar.new` · `recipes-window.toolbar.duplicate` · `recipes-window.toolbar.use` ·
`recipes-window.toolbar.run`. The Teach tab's and view's controls keep the `training-window.*` identifiers listed in
`training-window.md`.

### Stage 9 — Recipes and steps cite their sources (#9409)

Section I. After Stage 2, which builds the step list and the step card these lines extend.

#### Step 9.1 — Fichero Server: sources on steps and recipes, changes that cite, shipped cards
- Behaviours: `recipes-window.sources.step-and-recipe-carry-sources`, `recipes-window.sources.a-change-cites-its-reason`, `recipes-window.sources.shipped-steps-cite-in-the-card`, `recipes-window.sources.export-carries-the-bibliography`
- Tests: test_recipe_sources.py, test_shipped_recipe_sources.py (to write, in Fichero Server's `tests/unit/recipes/`; each fails first)
- Files: Fichero Server's recipe store, change record and shipped recipe cards.
- Done when: test_recipe_sources.py and test_shipped_recipe_sources.py pass.
- Depends on: 2.1
- Size: M

#### Step 9.2 — The step card shows Sources, opens them and copies the citation
- Behaviours: `recipes-window.sources.shown-on-the-step-card`
- Tests: RecipeSourcesTests (to write)
- Files: the step card view in the Recipes window.
- Done when: RecipeSourcesTests passes.
- Depends on: 9.1, 2.2
- Size: S

#### Step 9.3 — Current step names only (#9410)
- Behaviours: `recipes-window.names.step-names-only-no-old-names`
- Tests: test_sidebar_lists_only_current_step_names (to write)
- Depends on: 9.1
- Size: S
- Files: `fichero-server/src/fichero_server/recipes/`
- Done when: test_sidebar_lists_only_current_step_names

### The sidebar shows step names only (#9410; owner 2026-12-31; proposal pending the owner)

- `recipes-window.names.step-names-only-no-old-names` — **[GAP]** (#9410) the sidebar lists the steps by the names of `source/processing-model.md` section J2, and Built-in lists the two reader recipes (Cheap First Draft, Read and Review); no retired name finds a step or a recipe (no aliases). Acceptance: `test_sidebar_lists_only_current_step_names` fails on a retired name, then passes. *Tests (to write):* `test_sidebar_lists_only_current_step_names` in Fichero Server's `tests/unit/recipes/`.

### Folder recipes (#8351)

The `recipes.folder.*` lines (#8351) are written in `source/recipes-run.md`; this spec shows the choice in the window ("This Folder", with Inherit) and, in the Designer, the proposal. See there for tests.


## Decisions

- 2026-12-19 manager (#8125): Part 6 (one Compare) comes after the Models window's search is fixed (models-and-compute-window.md:575, BROKEN) and 'runs on' is honoured (ai.where.runs-on-is-honoured). (moved from the old build order, §Recipes consolidation order (#8125), #8514)
- 2026-12-31 owner: Every recipe and every step cites where its design comes from (papers, claims, measured runs, notes), shown in the Recipes window; a change cites its reason; shipped recipes cite in their cards; the paleographic review presets cite per lens (#9409, #9349).
- 2026-12-10 owner: recipes-window is placed in tier 5 at line 18 before workflows, no longer planned (owner's rulings of 2026-12-10 and the Recipes window and training proposal); written 2026-12-11. (moved from the old build order, §Milestone audit (2026-12-03), #8514)
- 2026-12-10 owner: One Recipes window: the main window's Workflows mode moves there, hidden in the main window first and mounted in the window from the views that exist; the words are recipe, step, tool, instructions and ingredients; training is part of a step, fine-tuned there; Models and Providers keeps the models; tools also run from the run bar and the context menu, which waits on Fichero Server running one tool alone (a run names a saved step; checked 2026-12-11). (moved from the old build order, §In order, #8514)

## Open questions for the owner

The six Recipes questions of 2026-12-10 are listed once, with the positions above, in
`windows-models-recipes-training.md`. Answered earlier by the owner (2026-11-28): the word Tool, "workflow" off the
screen, Step everywhere with "Stage" dropped, and the bar's name, "Run steps…".

## Open questions

- Q1 makes a Step the graph of Tools and Q2 lets a Tool be made of tools. What Compare and Teach take as the unit when a step's graph holds several tools is not answered (the measure belongs to the Step either way). (asked 2026-11-28 in the master plan of 2026-11-28, §0 (note); moved #8514)
- The spec is a draft the owner approves; the review's six open questions are written as positions pending the owner. (asked 2026-12-11 in the old build order, §In order; moved #8514)
