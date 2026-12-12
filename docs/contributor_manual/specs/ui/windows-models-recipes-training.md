# UI — Two windows on one pattern: Models & Providers, Recipes — Design Spec (#6588, #6052, #5941)

> Milestone: recipes-window (proposed; the pattern's two steps are built with the first window that needs them)
> Manual: TBD — one paragraph in each window's own section saying the two windows share one layout.
>
> Design-led (Testing Constitution). **Status: DRAFT, revised 2026-12-11 — not approved; the owner approves.** Asked for
> by the owner on 2026-11-27 (paraphrased) as three windows. Revised from the owner's rulings of 2026-12-10
> (paraphrased): training is part of a step and is drawn in the Recipes window, so there are two windows on the
> pattern, not three, and no Training window. Until an issue of its own is filed, each line cites the issue that owns
> its area today.
>
> **Owns / Does not own.** This file OWNS the layout the two windows share (`windows.pattern.*`), the words Recipe,
> Step, Tool, Instructions, Ingredients and Makes, and the questions below. Each window's own lines are in its own
> spec: Models & Providers (`models-and-compute-window.md`, section A4 and Stage 6) and Recipes (`recipes-window.md`,
> which also draws teaching a step). The house style they grow from is Activity's (`activity-pane.md`).
>
> **The name Models & Providers.** The window is titled "Models & Providers" in the app today; the name Models &
> Providers is `models-and-compute-window.md`'s question 4, and this file uses it for the window as a whole. The
> `models.providers.*` lines below describe built code and keep the title the code has until that question's step
> changes it.
> Tags: [OK] built · [PARTIAL] exists in part · [GAP] not built.

## Questions only the owner can decide

Each has a recommended answer; the specs are written to the recommendation and change by one line each.

1. **Answered (owner, 2026-11-28): Tool.** **What is the unit a Step runs called?** Recommended: **Tool**. A Recipe has
   Steps; a Step runs one or more Tools. The comparison is in "The words" below. A Tool made of other tools is still
   called "Tool", with "made of 3 tools" as secondary text.
2. **Answered (owner, 2026-11-28): no.** **Does "workflow" stay a word on screen?** Recommended: no. A workflow a person
   runs alone becomes a Recipe (often of one Step); a workflow's graph is a Step's wiring. The engine's package and
   route names stay as they are. "Chain" and "node" leave the screen with it.
3. **Answered (owner, 2026-11-28): Step everywhere; "Stage" is dropped, in Set Up too.** **"Stage" or "Step" in
   Training?** The recommendation was Step on screen everywhere outside Set Up, with Set Up keeping Stage for a page
   that groups steps; the owner dropped Stage there as well: Set Up's pages are pages of steps. The
   `training-window.*` and `designer.*` ids keep their names.
4. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **How does a project share a recipe?** Recommended: recipes and steps are kept per person, seen from every project;
   a project that uses one keeps its own copy with a note of where it came from, and takes a newer version only when
   the person clicks Update (the rule `source.recipe.update-is-clicked-not-applied` already gives a followed recipe).
5. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: a copy in each. **A Step reused in several recipes: one shared Step, or a copy in each?** Recommended: a copy in each, with Update
   from Library offered when the library's Step changed. A run stays reproducible; editing one recipe never changes
   another.
6. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: yes. **Does Set Up stay the place a project's recipe is designed?** Recommended: yes. Set Up asks about the material and
   proposes the recipe; the Recipes window keeps, edits and shares recipes. Set Up's "Open in the editor" opens the
   window.
7. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: it stays in the main window, where it is today. **Does the bar that runs a chain over the selection stay in the main window?** Recommended: yes; it lists recipes
   and steps. **Its name is answered (owner, 2026-11-28):** the unsaved sequence is "Run steps…", and saving it makes
   a Recipe. Where the bar sits is still open.
8. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation; it supersedes the lines of 2026-11-18 that kept the defaults and the download location in Settings (one place for each). **What does Settings keep for AI?** Recommended: Allow cloud, the caps (permissions and limits), and one link,
   "Models & Providers…". Keys, default models, downloads, the download location and clusters are in the window. (The
   spec lines of 2026-11-18 kept the defaults and the download location in Settings; this would supersede them.)
9. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation (one path): yes, Found goes. **Do the sidebar's search results replace the Models window's Found item?** Recommended: yes; results are listed in
   the sidebar under the search field, grouped by where they are, and Found goes.
10. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **One window each, per app or per project?** Recommended: Models & Providers and Recipes one per app (what they list
    is the person's, not a project's; a This Project section follows the front project); Training one per project.
    *Revised 2026-12-10 (owner, paraphrased): there is no Training window; teaching a step is drawn in Recipes.*
11. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation; the manager places the line in `build-order.md`. **Order and milestone.** Recommended: Models & Providers first (its lane is running), then Recipes as a new milestone
    `recipes-window` placed beside `workflows`, then Training after its engine stage. The line in `build-order.md` is the
    owner's to place. *Revised 2026-12-10: `training-window` is no milestone of its own; its lines are built by
    `recipes-window`.*

### The Recipes questions (design review 2026-12-10; not ruled)

Six questions of the review of 2026-12-10 are open. Each is written into the specs as the position below, marked
"pending owner ruling (Recipes question N)" where it is written, so a ruling is a one-line edit there and here.

1. **Does the editor open on a recipe's step list, with the canvas as one view of a step?** Position, pending owner
   ruling: yes, the list first. A recipe is steps in order; wiring tools is the rarer job.
2. **Ingredients and Makes in place of Reads and Writes, a tool's inputs called ingredients too, and Model and Place
   kept outside Instructions?** Position, pending owner ruling: yes to all three, as in the table of clashes below.
3. **Teach as the tab's name, with Fine-tune… and Distil… as its two buttons?** Position, pending owner ruling: yes.
   Fine-tune as the one word would leave distilling without a home.
4. **Do the long results (the corrected examples, the trend, the full table) open in the editor as the step's Teach
   view, with the Inspector holding the summary and the buttons?** Position, pending owner ruling: yes; a table of
   eight columns does not fit an Inspector.
5. **A Tools section in the sidebar, now that a tool runs alone?** Position, pending owner ruling: yes, as the one
   place a tool's own instructions are set; the palette stays for building a step.
6. **Are the step rename table and Translate as a step of its own taken as written
   (`../source/recipe-designer.md`, questions 10 to 19)?** Position, pending owner ruling: yes to both, and
   `../source/languages-scripts-signs.md` is approved for its built lines, leaving fonts, the input palette and sign
   pictures as planned work.

## The words (questions 1 to 3, answered 2026-11-28; instructions and ingredients, 2026-12-10)

On screen, as the owner answered on 2026-11-28 (`../../roadmap/questions.yaml`, questions 1 to 4):

- **Recipe**: the plan, Steps in order.
- **Step**: one job of the plan. It is the graph of Tools wired together (today's workflow), edited on the canvas.
- **Tool**: one capability with its own instructions (a prompt, settings) and typed inputs: a segment, line, word,
  page, flow or document, joined on the canvas (today's node). The editor sidebar's palette lists the Tools.
- **A Tool made of other tools is still a "Tool"**, with "made of 3 tools" (its count) as secondary text.
  "Compound tool" is not said on screen.
- **What each Step is called** (proposed 2026-12-10, DRAFT until the owner rules): one name per Step, the one Set Up
  shows, on every screen; the names, the screens that differ today and the rename table are in
  `../source/recipe-designer.md`, "The names a person sees".
- **"Run steps…"** is the unsaved sequence the bar runs over a selection; saving it makes a Recipe.
- **"Stage" is dropped.** Set Up's pages are pages of steps, and teaching says Step.
- **Instructions** (owner 2026-12-10, paraphrased): what a tool is told to do, its prompt and the settings that shape
  the result (levels, thresholds, sizes, the second model's check). A step's instructions are its tools'
  instructions shown together; a step with one tool shows that tool's.
- **Ingredients** (owner 2026-12-10, paraphrased): what a step takes in, the pages, regions, lines, readings and
  names it needs. Each has a kind and a source: the project's material, or an earlier step that makes it.
- **Makes** (pending owner ruling, Recipes question 2): what a step or tool writes. It pairs with Ingredients, and
  Activity already says "What this run made".
- **Project** is the word for what a person opens (owner 2026-12-10, paraphrased): This Project, Use in This Project.
- **"Workflow", "chain" and "node" appear on no screen.** "Action" stays the engine's audited, undoable edit, never
  a run's unit.

Where the two new words appear:

| Place | Instructions | Ingredients |
|---|---|---|
| A recipe's step list (the Recipes window's editor) | not shown; a row stays short | a column ("Lines" for Read Each Line, "A reading" for Translate); a missing one is the sentence under the step |
| A step on the canvas | a tool's card opens them (the popover that exists) | the dots on a tool's left edge; their help says the kind |
| The Inspector, a step | a group, Instructions: the prompt as editable text with Reset to Built-in, then the settings; one sub-group per tool | the first group, Ingredients: each with its kind and where it comes from |
| The Inspector, a tool; a tool's page | the tool's own instructions, used when it runs alone | what it needs; this is what the bar checks |
| The bar and the context menu | Edit Instructions… opens the tool or step in the Recipes window | a tool or step the selection cannot feed is dimmed, with help "Needs lines" |
| Activity, a step that waits | | "Waiting for an ingredient: a reading" (`../source/recipes-run.md`, section 13) |
| Set Up, a page of steps | "Instructions" where it says so today (Review) | not said; Set Up orders the steps so the ingredients are there |

The words they meet, each with the position taken (pending owner ruling, Recipes question 2, where it says so):

| Existing word | Where | Position |
|---|---|---|
| Reads / Writes | the first draft of `recipes-window.md` | **Ingredients** replaces Reads and **Makes** replaces Writes (pending, question 2). |
| typed inputs | the Tool's definition above; the canvas | On screen a tool's inputs are ingredients too (pending, question 2). "Typed inputs" and `accepted_inputs` stay words of the specs and the code. |
| Material | Set Up: Add Material, About the Material | Both stay. Material is what the project holds; an ingredient is what one step takes, from the material or from an earlier step. |
| Prompt | a tool's settings, Models › Defaults, chat's "System instructions…" | The group is Instructions; the text field inside it may still be labelled Prompt. Chat is left alone. |
| Model and Place | the step's Inspector | Not instructions (pending, question 2): instructions are how, Model and Place are who and where, in a group of their own. |
| Translate from | `../source/recipe-designer.md`, section 6b | It chooses an ingredient, so it sits under Ingredients. |
| Teach / Fine-tune | the designer's verb; the buttons | Teach names the tab; Fine-tune… and Distil… are its two buttons (pending, question 3). |

Fichero Server's names do not change.

The comparison that chose the word Tool:

| Candidate | What it already means here | Verdict |
|---|---|---|
| **Tool** | One capability a workflow node runs: the engine's tool registry (`fichero-server/src/fichero_server/workflows/registry.py`), the `tool` id on every node, the canvas's palette of tools (`workflows.canvas.hidden-tools-in-palette`), and the tools the MCP server and chat offer. | **Recommended.** It is the word the code and the specs use for exactly this unit, so nothing is renamed and no word gets a second meaning. |
| Action | The audited action: every change to the library is one named action with an audit row and an undo (`fichero-server/src/fichero_server/actions`, `docs/contributor_manual/action-registry.md`); also what Shortcuts and App Intents call their units (`automation.md`). | No. A Step's unit would be a second, different "action" in the code, the specs and Shortcuts. |
| Workflow | A saved graph of tool nodes; what carries one recipe step out (`recipe-designer.md`, "The words"; `WORKFLOW_FOR_JOB` in `recipes/start.py`). | No. It is the wiring of a whole Step, not one unit of it. |
| Job | A step's kind in the job registry (`recipes/jobs.py`), and a row in Activity's one job model. | No. Taken twice. |
| Operation | A research operation (`research-operations.md`); a Prepare operation (`recipes/prepare_operations.py`). | No. Taken twice. |
| Node | The box on the canvas that holds a tool. | A drawing word; it stays in the canvas's code, not on screen. |

So, on screen: **Recipe** › **Step** › **Tool**, as the list above defines them. In code nothing is renamed:
`recipes/`, `workflows/` and `actions/` keep their names and meanings, and so does `recipes/stages.py`.

## The pattern (the layout both share)

One `Window` scene and one pane kind per window, a `NavigationSplitView` in three columns. The pane kind is how the
window is built: no main window shows Models & Providers as a pane, as none shows Activity (owner 2026-12-10,
`models.main-window.no-models-pane` in `models-and-compute-window.md`, `activity.main-window.no-pane-kind` in
`activity-pane.md`). The columns:

| Column | Holds | Models & Providers | Recipes |
|---|---|---|---|
| Sidebar | a search field, then a sectioned list; a badge on rows needing the person | models, providers, this Mac, clusters, default models, downloads; search finds models here and online | this project's recipe, my recipes, built-in recipes, steps, tools |
| Detail | the selected row: a list's table, or one thing's page | a model's card, a provider's key and models, a cluster's state, the table of a group | a recipe's steps in order; a step as a list, on the canvas, or as its teaching results; a tool's page |
| Inspector | the selected thing inside the detail | a row's facts and run settings | a step's ingredients, instructions, model and place; its Teach tab; its runs |

Search is always the sidebar's first control; the toolbar holds the window's few verbs; work that runs is a row in
Activity and never a second job list.

## What the person sees

- **Where it opens.** Each window opens from the Window menu and from the things that name it (a model's name in chat, a
  trained model's Show Step, a recipe's Edit…), with that row selected in the sidebar.
- **Empty.** An empty sidebar section says what would fill it and offers the one verb that does; an empty search says
  what was searched and where.
- **Loading.** The sidebar draws from one read; the detail shows what it has and fills as answers arrive.
- **Error.** A row whose answer could not be read says so and keeps its last answer with its time.
- **Acceptance.** With the two windows open side by side, each has the search field at the top of its sidebar, a
  detail pane that follows the sidebar's selection, and an Inspector that follows the detail's selection.

## Behaviours

- `windows.pattern.three-columns` — **[GAP]** (#6588, #5941, #6052; app) Models & Providers and Recipes are each a
  `Window` scene with a pane kind, laid out as sidebar › detail › Inspector by one shared container view; the detail
  follows the sidebar's selection and the Inspector follows the detail's. *Test (to write):* WindowPatternTests,
  eachWindowIsTheSharedContainer (a source check: the two scenes construct the one container).
- `windows.pattern.search-leads-the-sidebar` — **[GAP]** (#6588, #5941, #6052; app) the sidebar's first control is a
  search field that filters the sidebar's own rows (every word needed, case and accents ignored) and says what it
  searched when nothing matches; a window whose search also goes online says so beside the field. *Test (to write):*
  WindowPatternTests, searchFiltersTheSidebarRows.
- `windows.pattern.opens-on-the-row` — **[GAP]** (#6588, #5941, #6052; app) a link to a thing one of the two windows lists
  opens that window with the thing's row selected and shown, from any other window. *Test (to write):*
  WindowPatternTests, aLinkSelectsItsRow.
- `windows.pattern.work-is-activitys` — **[GAP]** (#6588, #5941, #6052; app) neither window keeps a job list or job
  state: a download, a run and a training are Activity's rows, shown here by reading them. *Test (to write):*
  WindowPatternTests, noWindowOwnsAJobStore (a source check).

- `models.trained.says-where-it-came-from` — **[GAP]** (#5439, #6588; app; owner 2026-12-10, paraphrased) Models &
  Providers keeps the models and no list of recipe steps. A trained model is a card like any other, with one line
  saying where it came from: how it was made, for which step, in which project, from how many corrected examples,
  where it was trained and when ("Fine-tuned for Read Each Line in the project, from 312 lines, on this Mac,
  2026-12-10"), and Show Step, which opens that step's Teach tab in the Recipes window. The line is drawn from the
  trained model's card as Fichero Server keeps it (`distill.train.card-names-teacher`); the app composes none of it.
  *Test (to write):* TrainedModelOriginTests, aTrainedModelsCardSaysWhereItCameFromAndShowsItsStep.

### Providers in the Models & Providers sidebar (owner 2026-12-08, builds on the 2026-11-24 ruling that the Models window replaces Settings › AI)

The Models window no longer hosts the old Settings form. Every provider is a row in its sidebar, and there is one place to
find and add one.

- `models.providers.in-sidebar` — **[PARTIAL]** (#6588; app; regrouped by the owner 2026-12-09) every provider is its own row,
  in the section for where it runs (`models.window.providers-and-models-in-the-sidebar`): the local runtimes (Apple Vision,
  Apple Intelligence, Kraken, MLX, spaCy, Whisper, Ollama, LM Studio) under Local, the cloud providers (Hugging Face's
  inference among them) under Cloud, by the catalog's local flag; each cluster and Hugging Face Jobs are rows under
  Clusters, since a whole recipe is sent there rather than one call at a time. A row carries its state in words and a mark: "Key saved", "Needs a key", "Off", or an error
  badge. No tabs and no embedded Settings form. *Built:* `ModelsProviderRules` and the sidebar's provider rows from the catalog, with each state in words; error states arrive with the provider page (step 2.4). *Built (models-providers-3):* the window's sidebar has no Settings item and `ModelsPaneView` embeds neither `AISettingsView` nor `ProvidersView`; the engine's catalog already lists Whisper, Kraken, MLX, spaCy, Apple Vision, Apple Intelligence, Ollama, LM Studio, Hugging Face and the cloud providers. *Built (2026-12-09):* a row for each cluster set up, and Hugging Face Jobs, under Clusters (`ModelsClusterSection`, `Item.huggingFaceJobs`); `ModelsProviderRules.sidebarSplit` puts each catalog row in Local or Cloud (test: ModelsProvidersSidebarTests, providersSplitIntoLocalAndCloudByTheCatalogsFlag). When the providers cannot be read, the sidebar's failure line gives the decode reason in full, selectable, with a tooltip, never a cut-off "Client e...". The engine's real catalog and provider answers (kraken, yolo, whisper, mock, OpenRouter; null key variable, logo and default model; places this_mac and own_machine) decode into the generated types and become rows. *Tests:* ModelsProvidersSidebarTests, everyProviderIsARowWithItsState, theWindowEmbedsNoSettingsForm (the sidebar has no Settings entry); ModelsProvidersEngineAnswersTests, everyCatalogProviderIsARowAndTheAddedOnesAreMarked, anAddedOpenRouterIsARowWithItsState; ProviderAnswersDecodeTests (fichero-api-client).
- `models.providers.find` — **[PARTIAL]** (#6588; app) the sidebar's search finds providers too, including ones not added yet
  (the engine's catalog), in two groups: "Added" and "Available". An empty search says what was searched. *Built:* the search splits rows into Added and Available (`ModelsProviderRules.groups`); the Add Provider page filters by the same search, the sidebar's own, with no second field (`models.providers.add-page-local-and-cloud`). *Tests:*
  ModelsProvidersSidebarTests, searchFindsAvailableProvidersGroupedAddedAndAvailable; ModelsProvidersEngineAnswersTests, aNotAddedOpenRouterIsFoundBySearchAsAvailable (a provider not added, such as OpenRouter, is found from the engine's real catalog).
- `models.providers.logos` — **[PARTIAL]** (#6588; owner 2026-12-11; app) each provider is drawn with its own logo: the
  catalog entry's bundled `logoAsset` when it has one, else the catalog's own SF Symbol and colour, never a generic box. The
  sidebar row (18 pt, label unchanged), the Add Provider page's rows (28 pt) and the provider page's header (40 pt) use the
  one `ProviderLogoView`; the logo is decorative and hidden from VoiceOver. *Tests:* ModelsProviderLogosTests.
- `models.providers.add-page-local-and-cloud` — **[PARTIAL]** (#6588; owner 2026-12-11; app) the Add Provider page lists every
  catalog provider with its logo under "Local" and "Cloud" (by the catalog's local flag), filtered by the sidebar's search;
  choosing one opens its key or address step in the detail pane and saves to the one key store (#5369). A + in the window's
  toolbar and an "Add Provider…" button in an empty Local or Cloud section open the same page. *Tests:*
  ModelsProviderLogosTests (the sections).
- `models.providers.add-button-at-sidebar-foot` — **[OK]** (#6588; owner 2026-12-08; app) the sidebar has an "Add Provider"
  button at its foot (a + with its label, the macOS sidebar footer). It opens the find-and-add page in the detail pane,
  never a sheet; the toolbar + and the empty-section button open the same page (`models.providers.add-page-local-and-cloud`). *Built:* the button in the sidebar's bottom inset selects the find page; it opens the add page with step 2.3. The item-to-page rule is `ModelsWindowModel.detail(for:)`. *Test:* ModelsProvidersSidebarTests, theFootButtonOpensTheAddPage. *Tests:* `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsProvidersSidebarTests.swift`.
- `models.providers.add` — **[PARTIAL]** (#6588; app) picking an available provider, or the foot button, opens the add flow in the
  detail pane: what the provider is, what it costs, what it reads, then the key (paste, Save to Keychain, Test) on the same
  page. A provider that needs no key (a local runtime) shows Add only. *Built:* `ModelsProviderAddPage` in the detail pane (what it is, cost, what it reads, key field, Save to Keychain through `setAPIKey`, Test after saving) and `ModelsProviderRules.addWords`/`canSave`. *Not built:* a server URL for Ollama and LM Studio. *Tests:* ModelsProvidersAddTests (the words, when Save is offered).
- `models.providers.detail` — **[PARTIAL]** (#6588, #7337; app) a provider's page is native SwiftUI laid out independently of its
  content: the key (replace, remove, test; states: none saved, saved, error), its models, where it runs, spend. Content
  of any length lays out in the window's `NSSplitView` without an exception (the #7337 crash). *Built:* `ModelsProviderPage` (state, where it runs, the key: save, replace, remove, test, and the provider's models), in a form of its own width. *Not built:* spend. *Tests:* ModelsProvidersDetailTests (the key actions by state, where it runs); ProviderDetailSplitLayoutTests (a long page lays out repeatedly in an `NSSplitView`).
- `models.providers.key-entry-never-relayouts` — **[GAP]** (#7337, #6447, #5628; app) the key can be typed, pasted, saved and tested in a provider's page without the window relayouting forever (AppKit's "too many Update Constraints passes" abort). Every pane of a split view (`PlatformHSplitView`) is sized by a minimum, an ideal and a maximum width, never by its content, and long status, error and caption text wraps. *Test:* ProviderDetailSplitLayoutTests (the real `ProvidersView`, with a long-named provider selected, lays out repeatedly in its own split view).
- `models.providers.settings-links-here` — **[PARTIAL]** (#6588; app) Settings › AI keeps one link, "Open Models window". The old
  `ProvidersView` and `AISettingsView` provider code is deleted once the window covers it: no two homes. *Built (models-providers-3):* Settings › AI draws the defaults, providers, downloads and Advanced itself (`AISettingsPlacement.settings`) and carries the "Open Models & Providers…" link. *Built (models-providers-4):* the window's sidebar has a Setup section with Defaults (the AI defaults, with Generation and Prompt) and Downloads, and a Clusters section with a row for each cluster and an Add a Cluster button; each opens its page in the detail pane from the view code moved out of Settings (`AISettingsView`, `LocalModelsSettingsView`, `ModelsClusterPage`); Settings › AI has no tabs and carries the "Open Models & Providers…" link (`SettingsAIView`). *Built (2026-12-09):* a managed local runtime's provider page carries its own controls through the same `LocalRuntimeModelsView` Settings used: Kraken, spaCy and Whisper their downloadable models, MLX also its runtime provisioning and its services' Start and Stop (`ModelsProviderRules.runtimeControls`; test ModelsProvidersDetailTests, aManagedRuntimesPageCarriesItsControls). *Not built (models-providers-5):* deleting the old `ProvidersView` list and `ProviderDetailView` under the link in Settings, now that the provider pages carry those controls. *Tests:* AISettingsPlacementTests (the rows, the cluster row, the link, the tier gate). The build tier's gate (`isSettingsModelsTabEnabled`) still hides the Downloads row and the Settings providers list.

#### What the person sees (providers)

- **Where it opens:** Window › Models & Providers, Providers section; the foot button, the toolbar + and an empty section's "Add Provider…" open Add Provider.
- **Empty:** no provider added: the section says "No providers yet" and offers "Add Provider…" (the foot button and the toolbar + open the same page).
- **Loading:** rows draw from the catalog read; a row says "Checking…" until its state is known.
- **Error:** a provider whose state could not be read shows an error badge and says why on its page.
- **Acceptance:** search "anthropic": it lists under Available when not added; the page opens in the detail pane with the key
  field; pasting a key and choosing Save to Keychain moves it to Added, "Key saved".

## What it replaces

Two layouts written one at a time: the Models window's source list and table (`models.window.is-activitys-shape`)
and the workflow editor in the main window's panes (`modes-to-panes.md`). The lines stay; the container they are
drawn in becomes one. A third, the Training window's split view, was specified and never built; it went on 2026-12-10
(`training-window.md`).

## Build order

### Stage 1 — The shared container

#### Step 1.1 — One three-column container with a searching sidebar (#TBD)
- Behaviours: `windows.pattern.three-columns`, `windows.pattern.search-leads-the-sidebar`
- Tests: WindowPatternTests (to write)
- Size: S

#### Step 1.2 — Links open on the row; work stays Activity's (#TBD)
- Behaviours: `windows.pattern.opens-on-the-row`, `windows.pattern.work-is-activitys`
- Tests: WindowPatternTests (to write)
- Size: S

#### Step 1.3 — A trained model's card says where it came from (#TBD)
- Behaviours: `models.trained.says-where-it-came-from`
- Tests: TrainedModelOriginTests (to write)
- Work: after `recipes-window.md` Step 3.1, which makes the Teach tab that Show Step opens.
- Size: S

### Stage 2 — Providers in the Models & Providers sidebar (#6588)

#### Step 2.1 — Spec (this section)
- Behaviours: the `models.providers.*` lines above
- Size: S

#### Step 2.2 — Provider rows, search, foot button, add page, provider page (built in part, #6588)
- Behaviours: `models.providers.in-sidebar`, `models.providers.find`, `models.providers.logos`, `models.providers.add-page-local-and-cloud`, `models.providers.add-button-at-sidebar-foot`, `models.providers.add`, `models.providers.detail`
- Tests: ModelsProvidersSidebarTests, ModelsProvidersAddTests, ModelsProvidersDetailTests, ProviderDetailSplitLayoutTests
- Built: see the `[PARTIAL]` lines above. Not built: spend, a server URL for Ollama and LM Studio, the remaining rows of step models-providers-3.

#### Step models-providers-3 — The window embeds no Settings form (#6588, built; cluster rows not built)
- Behaviours: `models.providers.in-sidebar`
- Work: drop the `aiSettings` sidebar item, so `ModelsPaneView` no longer embeds `AISettingsView`. Every runtime (Whisper, Kraken, MLX, spaCy, Apple Vision, Apple Intelligence, Ollama, LM Studio) and every cluster is a provider row with its own page.
- Tests: ModelsProvidersSidebarTests, everyProviderIsARowWithItsState
- Size: M

#### Step models-providers-4 — Defaults, Downloads and cluster rows; Settings has no tabs (#6588, built)
- Behaviours: `models.providers.settings-links-here`
- Work: the window's sidebar gains Defaults, Downloads and a row for each cluster, each page moved out of Settings (not copied); Settings › AI loses its tabs.
- Tests: AISettingsPlacementTests, ModelsWindowLayoutTests
- Size: M

#### Step models-providers-5 — The old provider code goes (#6588)
- Behaviours: `models.providers.settings-links-here`
- Work: the provider pages carry the local runtimes' controls (model download, provisioning, start and stop) and spend, then delete `ProvidersView`, `ProviderDetailView` and `ProviderSettingsRow`, so Settings › AI is the link alone. Never remove a control the app still needs.
- Tests: to write with the step
- Size: M

Then each window's own steps: `models-and-compute-window.md` Stage 6 and `recipes-window.md` Stages 1 to 6.
