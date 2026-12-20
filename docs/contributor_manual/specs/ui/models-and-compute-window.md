# UI — The Models and Providers window — Design Spec (#6588, #4307)

> Named Models and Providers by the owner (2026-11-19; it was Models and Compute). The file name and the `models.*` ids stay.

> Milestone: ai-settings (until the hygiene in "Issue triage" in `../compute/runner-reliability.md` renames it; the window's
> issues are filed there and in `activity`)
> Manual: TBD — a "Models and Providers" section: what the window shows (every model and place, what is installed and
> loaded, what each costs, what is running on it now), what you can do there (download, unload, delete, add a key, add a
> Mac or a cluster, start a training), and what stays in Settings.
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-11-18** (the reviewer, from the owner's concern of
> 2026-11-18 and his rulings of 2026-11-15/16 on Activity's Models tree; the owner approves). A COMPANION of
> `ui/activity-pane.md` (the house style: sidebar › centre › Inspector, the one verb list, the states table, the graphs
> pane), `ai/ai-settings.md` (what Settings › AI holds today), `ai/where-models-run.md` (the catalogue of places, §2.2)
> and `compute/runner-reliability.md` (what a row says when its work fails). This file holds the DELTA: the things that
> are about MODELS and PLACES leave Settings and become ONE window in Activity's style; Settings keeps preferences.
>
> **Owns / Does not own.** This spec OWNS the Models and Providers window: every model and place as a row with its state,
> account, memory, what uses it now and what failed on it, the verbs on them (download, unload, delete, add a key, add a Mac or
> a cluster, test), what leaves Settings, the UI of the model loop for each recipe step (section F; the loop itself is
> `compute/distillation.md`'s) and each model's run settings (section G). It does NOT own: the Activity rows and the one job model (`ui/activity-pane.md`);
> how a failure on a model or place is classified, paused or alerted (`compute/runner-reliability.md`); which model and place a
> step chooses, egress and the caps (`ai/where-models-run.md`); a recipe run (`source/recipes-run.md`); choosing a model in Set
> Up (`source/recipe-designer.md`).
> Tags: **[OK]** built · **[PARTIAL]** exists in part · **[GAP]** designed, not built · **[BROKEN]** built and wrong.
> Every non-[OK] line cites an issue.

## Intent (the design)

A person opens one window and sees everything that can do work for them and how it is: every model (on this Mac, on
another Mac, at a cluster, at a cloud provider), whether it is downloaded, loaded in memory, broken or missing; every
place and its account (a key, credit, limits, reachable or not); this Mac's RAM and GPU and which models can run here;
what is using each model right now and what failed on it and why; what could be unloaded or deleted and how much it
would give back. **Models are found by search and bookmarked, never "added"** (owner 2026-11-18): the window's
search is the recipe finder's one job (`find-models`: Kraken's repository on Zenodo, HTR-United, Hugging Face), a found
card is bookmarked (kept, not downloaded) or downloaded, and **the window shows the cards the recipe runner can actually
use right now**: the same list `GET /api/recipes/candidates` offers Set Up, so what the owner sees here is what a recipe
can reach. They act there: search, bookmark, download, download again, unload, delete, use for a step, add a key to a
provider, connect a Mac or a cluster, test a connection, start or watch a training. Settings keeps what is a preference
(whether cloud is allowed, the caps, the defaults per kind of work); the window holds what is a thing with a state.

**It is also where a person works the model loop** (the owner's goal of 2026-11-19; `compute/distillation.md`): for
each step of the open project's recipe, one row says which model does the step and where, what taught it, how much
corrected work there is, which trained candidates exist and whether each beat the current model, and offers the next
thing to do: run with a teacher, train, evaluate, use, publish. The same sheet and the same jobs as everywhere else; the
window adds no second way to train.

It lives beside Activity and shares its bones: the same `NavigationSplitView` (a source list, the one table, the
Inspector), the same toolbar conventions, the same verb list where a verb applies, the same graphs pane. The engine's
one list `GET /api/activity/models` (`workflows/activity_models.py`, built for Activity's Models tree,
`activity.window.models-tree`) is its spine; the window adds no second model list.

## Prior art / best practices (don't invent from scratch)

- **Xcode › Settings › Components / Platforms**: one table of downloadable things with size, installed state, a
  Download and Delete per row, the space they take, and a "what uses it" column. The closest Apple precedent.
- **Ollama, LM Studio, Hugging Face's cache tool (`hf cache`)**: a model list with downloaded, loaded (in memory),
  size on disk, last used, and Unload/Delete; LM Studio shows "fits in your RAM" per model. We adopt the resident/loaded
  distinction and the "fits here" badge.
- **Activity Monitor (macOS)**: the Memory tab's pressure graph and "memory used of total" are the Mac row.
- **Slurm's `squeue`/`sacct` and the Alliance's CCDB**: a cluster has an allocation, a queue and a key; we show the
  same three facts, not Slurm's columns.
- **The owner's rulings of 2026-11-15/16** (`activity.window.models-tree`, `activity.resources.everything-measured`):
  place › provider › model, filled icon when loaded, a dot when active, memory beside each, "what nothing measures is —,
  never 0", every place listed before anything ran there. This window is those rulings grown into a surface.
- **What we do differently.** No toggles for how models run (no "use GPU", no thread count): the engine measures and
  decides; the window shows and lets the person download, unload, delete, add and test. Dead-simple UX.

## What leaves Settings, what stays

| Today in Settings › AI (`ai/ai-settings.md`) | Goes to | Why |
|---|---|---|
| The providers list (cloud and local rows, `ProvidersView`), each row's key, models, runtime status, Download / Start / Stop | **the window** (Places › Cloud; This Mac › runtimes) | a provider is a thing with a state and an account, not a preference |
| Local models and their downloads (`/api/local-models`, Kraken install, spaCy pipelines, Whisper, the search models), disk usage | **the window** (This Mac › models) | things with a state; the downloads are jobs |
| "Where models run" (`compute.target.lives-in-ai-settings`, GAP) and the HPC clusters (`/api/hpc/clusters`) | **the window** (Places › Remote) | a place is a row with a probe, a key and an account |
| Hugging Face: the token, the Jobs target, the monthly HF cap | token and target → **the window** (Places › Hugging Face); the cap stays | the cap is a preference |
| Training, ground truth and fine-tuning (`compute/training-and-evaluation.md`: Train a Model…, the models it made, their scores) | **the window** (Models › Trained here; a model's Inspector shows its held-out scores and provenance) | a trained model is a model row like any other |
| Apple Intelligence / Foundation Models availability, Apple Vision locales (`/api/providers/apple/availability`) | **the window** (This Mac › Apple) | a runtime with a state |
| Allow cloud AI services (the switch), the project override, the monthly and daily caps (`CloudCapsSection`) | **Settings** | preferences and permissions |
| The defaults per kind of work (the Defaults pickers: which model reads, names, embeds, transcribes speech by default) | **Settings**, reading the window's one list | a choice, not a thing; the picker stays the shared model row |
| Download location (where models are kept on disk) | **Settings** (one path field), shown read-only on This Mac's row in the window | a preference |
| Run Automatically, the speed control (#6023) | **Settings** (Activity's) | preferences |

Settings › AI after the move is one pane: Allow cloud (and the images rule), the caps, the defaults, the download
location, and one button "Models and Providers…" that opens the window.

## The window

### Sidebar (the source list)

Three sections, each item a grouping plus a column set over the one list, badged with the rows needing you (a broken
model, a provider without credit, a place not reachable), remembered per window:

- **Usable now** (the default item) — every card a recipe step can be given this minute: downloaded local models whose
  runtime is present and that fit this Mac, cloud models behind a provider with a key and credit, remote places that
  answered their probe. It is `GET /api/recipes/candidates` without a step filter: the finder's cards with `runs_here` or a
  reachable `runs_on`, nothing else. Beside it, **Bookmarked** (cards kept from a search, downloaded or not) and
  **Found** (the last search's cards, with why each cannot run here).
- **This Mac** — Runtimes (Kraken, spaCy, the search embedder, MLX / oMLX, Apple Vision, Apple Intelligence and Foundation
  Models, Whisper, YOLO and OpenCV), Models (every downloaded model, by runtime), Trained here.
- **Places** — Cloud (one item per provider row: OpenRouter, OpenAI, Anthropic, Google, Hugging Face's router, …),
  Remote (another Mac by name, each cluster, Hugging Face Jobs).
- **Recipe steps** (when a project is open) — one row per step of its recipe, the model loop's state for that step
  (section F).
- **Work** — Running now (every model with a page or call in flight, from Activity's rows), Failed today (every failure
  whose cause is a model or a place, from `failure.kind`), Downloads.

This Mac's own row sits at the top of the sidebar (not a section), from `this_mac` of the models answer. Its first line
says what each number is: "Mac memory 11.8 of 16.0 GB used · Mac load: busy · Apple M1 Pro". Memory is the whole Mac's;
the load is a word (idle, light, busy, very busy) from the one-minute load average as a share of every core, capped at
100, never a percent above it. A second line, "Fichero: 1.2 GB", is what this app, the engine and their child processes
hold in memory (resident size: the engine's tree from `this_mac.fichero_bytes`, the app's own added by the app). The row's
help explains the difference between the Mac's figures and Fichero's share. Tests:
`fichero-server/tests/unit/api/test_activity_models_6588.py::test_this_macs_load_is_capped_at_all_cores_and_fichero_share_is_measured`,
`ActivityResourcesMeasuredTests.macWordsAreHonest` (Swift, unrun).

### Centre (the one table)

Columns (one table, the header's menu chooses; widths and order kept per item as in `activity.pane.columns-from-the-header`):

| Column | Default | Says |
|---|---|---|
| State glyph | on | filled when loaded, hollow when downloaded and idle, dotted when bookmarked and not downloaded, red X when broken, lock when blocked on a key or credit; a green dot (animated) when active |
| Usable | on | "Now" · "After download (2.1 GB)" · "Needs a key at <Provider>" · "No credit" · "Too big for this Mac (needs 9 GB)" · "No runtime in this build": the card's `runs_here` / `cannot_run_because` / `runs_on`, the finder's own words |
| Bookmark | on | a filled bookmark glyph when kept; press to keep or let go |
| Name | on | the model or place's display name; a model's build in grey (bf16, 4-bit MLX, Q4) |
| Where | on | This Mac · <another Mac's name> · <cluster> · <provider> |
| Size | on | on disk (a local model), or "—" |
| Memory | on | resident bytes when loaded; "~2.5 GB (estimated)" for Kraken's readers; "—" when nothing measures it |
| Fits here | on (This Mac items) | "Yes" · "Tight (needs 6 GB, 4 GB free)" · "No", from the one memory table (`ai.where.one-memory-number`) |
| Account | on (Places) | Ready · Needs key · No credit · Limited (the provider's own words, redacted) · Not reachable, from a real probe |
| Using now | on | the Activity rows with this model or place in flight: "Read lines ▶ 34/120 (Letters)" |
| Last failed | on | the newest failure's row words on this model or place today, with its fix button |
| Today | off | pages, calls, seconds, cost today |
| Egress | off | stays on this Mac · your machine · <company, country> · the institution |
| Licence | off | the card's licence and its source |

A model used today and not downloaded stays listed, hollow. What nothing measures is "—", never 0.

### Inspector (the selected row)

The existing Inspector column, an Models section (as `activity.pane.inspector-shows-the-selected-row` does for a job):

- **A model**: name, runtime, build, size, where it is kept (the folder, read-only), loaded since, memory, fits here, the
  card's licence and provenance, held-out scores for a trained model (`training-and-evaluation.md` Screen 4), the rows
  using it now, its failures today with their fixes, its pages and calls today; buttons Download / Download again /
  Unload / Delete / Reveal in Finder / Choose for… (a kind of work).
- **A place**: name, kind (endpoint or batch), egress, account (key present, credit or limit as the provider says it,
  Retry-After if it is limiting now, the dead mark with its cause and seconds left), the models it serves that this
  library's steps use, the calls in flight of its cap ("3 of 4"), cost today and this month against the caps (read-only
  here; the caps are Settings'), its failures today; buttons Add key… / Test connection / Open provider page / Remove.
- **This Mac**: RAM used of total, swap, pressure, the GPU, the processor's load, each lane's jobs of its width, which
  models are resident and what unloading each would give back; one button Unload idle models.
- **A cluster**: host alias, allocation, the key's state and the second factor, the image's presence and version, queue
  limits read from the profile, jobs queued and running with their `sacct` states; buttons Test connection / Make key /
  Sign in / Install image / Remove.
- **A download**: bytes done of total, time left, the row it will unblock; Stop.

### Toolbar

Leading: the same run controls as Activity (Play/Pause, Stop; `activity.window.run-controls`), since what runs on these
models is Activity's work. Then the **Search** field (the finder's one job, `find-models`: typed words, a language or a
script, searched on Zenodo's Kraken repository, HTR-United and Hugging Face; results land in **Found** as cards with the
finder's words for why each can or cannot run here; "Searching online…" while the job runs, as Set Up shows it), and
**Connect…** for PLACES only (a provider's key, a Mac, a cluster; never a model: a model is found and bookmarked, or
imported from a file by `#5460`'s path). The filter field sits in the bottom bar (`panes.chrome.one-filter-pattern`); the
centre's view picker is **Table | Graph** (Graph: memory resident over time per model; calls and pages per place; cost per
place), as `activity.window.centre-views`.

### Verbs

One list, in the context menu, the row's one button and the Models menu: **Bookmark** / **Remove Bookmark**,
**Download**, **Download Again**, **Unload**, **Delete** (the files; the bookmark stays), **Reveal in Finder**, **Use
for…** (a step of the open project's recipe: `POST /api/recipes/candidates/use`, the same route Set Up's finder calls),
**Add Key…**, **Test Connection**, **Open Provider Page**, **Show in Activity** (the rows using it), **Disconnect** (a
place). The row's one button is the fix of its newest failure when it has one (Download again, Add key, Open provider
page), else its state verb (Bookmark on a Found card / Download on a bookmarked one / Unload on a loaded one).

### Ties to Activity and to the runner contract

Every row answers "what is using it now" and "what failed on it and why" from Activity's rows and `failure.kind`
(`compute/runner-reliability.md`): a provider out of credit shows "No credit" in Account and the paused runs under
Using now, with the same Open provider page and Continue the alert offers; a broken search model shows red with
"Download again" and the embed jobs blocked under it; a Mac short of memory shows the held pages and which model is
resident. Choosing a model in Activity's Models tree opens it here; choosing a row here and pressing Show in Activity
filters Activity by `model:`.

## Behaviours

### A. The window and its bones

- `models.window.is-activitys-shape` — **[OK]** (#6588, #4307) the window is a `NavigationSplitView` with a source
  list (Models: All Models, Usable now, Bookmarked, Found; Providers; Places, Work), the one table and the Inspector, laid out by a pane kind (`PaneKind.models`), which the window alone uses: no main
  window shows it as a pane (owner 2026-12-10, `models.main-window.no-models-pane`); the toolbar leads with Activity's run controls; the bottom bar is the filter.
  *Test:* `ModelsWindowLayoutTests.swift` (the three sections, the pane kind, the Inspector follows the selection). **Built:** the sidebar's three sections and the rule that groups the one list under each item (`ModelsWindowModel`), tested in `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift`. **Also built:** the `Window` scene "Models & Providers" (Window menu, id `models-cluster`), `PaneKind.models`, `ModelsPaneView` (the `NavigationSplitView`, the one table of size, memory, fits here, account, using now and last failed, and the Inspector), reading the one list through `ModelsAnswerStore`, which Activity's Models tree shares. Tested in `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowSceneTests.swift` (the window id and title, the pane kind, the sidebar from the model, the needs-you sort, the Inspector following the selection, the shared store) and `ActivityWindowSelectionStateTests.swift` (the scene is a `Window` that removes its commands; the main scene's Window menu opens it). **Also written, without a view test:** the Models section (Usable now the default item, Bookmarked, Found), its Search field and a button column on the rows. **Also built (2026-12-09):** in the Models & Providers window the toolbar leads with Activity's run controls
  (`ActivityRunControlsBar`) and ends with the search (the owner's ruling: the filter is the toolbar's search there; the
  pane in a main window keeps the bottom field); the This Mac line carries Activity's own pressure row
  (`ActivityMacStateRow` over the open project's `ActivityStore.machine`); the column menu is
  `models.window.columns-and-verbs-are-activitys`.
- `models.window.list-is-a-tree` — **[OK]** (#6588; app) the list of This Mac, a place, a provider, All Models and Usable now is
  hierarchical, like Finder's list view: one disclosure row per provider or runtime (Apple Intelligence, Kraken, MLX, spaCy),
  its models nested under it, in the Name, Where, Size, Memory and Fits columns. A provider's row shows the totals the engine
  measured, or a dash. Every group starts open, and each sidebar row remembers which groups were closed while the window is
  open. Picking a provider's row shows that provider's page in the detail pane. In Usable now the groups are where each card
  was found. *Built:* `ModelsTreeView` and `ModelsProviderTree` (the groups, the totals, the per-row memory of closed groups).
  *Also built:* the Account, Using now and Last failed lines are the Inspector's (`ModelsWindowModel.inspectorLines`), and a
  row's button is in its context menu (`ModelsTreeView`). The row button keeps the link style on macOS and is borderless on
  iOS, where `.link` does not exist (#8549: the iOS build failed on it).
  *Tests:* `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsProviderTreeTests.swift`,
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsTreeViewLayoutTests.swift` (the Mac tree lays out; the iOS build is the
  builder's Swift rung).
- `models.window.places-in-order` — **[PARTIAL]** (#6588; app; owner 2026-12-09) the sidebar is grouped by where a model
  runs (`models.window.providers-and-models-in-the-sidebar`), and each of those sections opens with its place's row: Local
  with every local model, Shared Fichero Projects with every shared model and then each other Mac sharing its Fichero
  Projects with this one (one row per machine), Cloud with every cloud model. There is no separate This Mac section; the
  This Mac summary line stays at the top of the sidebar. Selecting a place shows the models at that place, in the same
  provider tree as This Mac's list (`models.window.list-is-a-tree`). *Built:* the place rows in their sections and the
  other-Mac rows after Shared's place row (`ModelsWindowModel.sidebar(otherMacs:)`). *Not built:* the list of Macs sharing
  with this one, so Shared draws its empty words; clusters are no longer drawn as other Macs (they have their own
  section). *Test:* ModelsWindowLayoutTests, placesOrder.
- `models.window.one-list` — **[PARTIAL]** (#6588; built: `GET /api/activity/models` with place › provider › model,
  `loaded`, `active`, memory, today's pages and calls, `this_mac`; not built: size on disk, `fits_here`, `account`, the
  card's licence, failures today, the Mac's GPU) the window reads ONE engine list, the models answer grown by the columns
  above; the local-models list (`/api/local-models`), the runtimes list (`/api/providers/local-runtimes`), the providers list
  and the clusters list are read by the engine into it, never by the app in parallel. *Test:*
  `fichero-server/tests/unit/api/test_activity_models_6588.py` (extend: each new field; "—" for what nothing measures). **Built:** `size_bytes`, `licence`, `fits_here` with `needs_bytes`, `fits_note` and `unload_to_fit`, `account`, `using_now`, `last_failed` on each model and `gpu` on `this_mac`, read by `ActivityModelEntry`; tested in `test_activity_models_6588.py`. **Also built (2026-12-09):** the window draws every one of them: Size, Memory and
  Fits here in the table; Memory, Fits here with its note, Licence, Account, Using now, Today (pages and calls) and Last
  failed in the Inspector (`ModelsWindowModel.inspectorLines`, tested in `ModelsWindowLayoutTests.inspectorLines`); the GPU
  on the This Mac line. **Also built:** the same answer folds in `providers` (the providers list), `catalog` (the add sheet's catalogue) and `clusters` (the clusters list), made by the builders the routes use (`providers.catalog_answer`, `providers.provider_list_answer`, `hpc.cluster_list_answer`), tested in `fichero-server/tests/unit/api/test_activity_models_6588.py`. **Not built:** the window still reads the providers and clusters lists beside the answer for the sidebar's provider and cluster rows.
- `models.window.columns-and-verbs-are-activitys` — **[PARTIAL]** (#6588) the column menu, the kept widths, the verb pattern
  (one row button = the fix or the state verb; the rest in the context menu) and the Mail rule for several rows are
  Activity's (`activity.pane.columns-from-the-header`, `activity.pane.fix-button-has-words`). *Test:* `ModelsWindowVerbsTests.swift`. **Built:** the row's one button as a rule (`ModelsWindowModel.button`), tested in `ModelsWindowLayoutTests.swift`. **Also built:** the button is drawn in its own column of `ModelsTreeView` and the context menu adds the fix verbs (`ModelsWindowModel.fixVerbs`). **Also built:** `ModelsTreeView` is a `Table` of `ModelsTreeNode` rows (disclosure per provider) whose header
  menu shows and hides Where, Size, Memory and Fits, its columns kept in `models.pane.columns` (written only on a real
  change, #7184); the context menu offers Unload and Delete over the selection by the Mail rule (`ModelsWindowModel.targets`),
  Delete of several asking once (`ModelsWindowStore.pendingDeletes`). Tested in `ModelsWindowLayoutTests.verbsOverSeveralRows`. *Tests:* `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowSceneTests.swift`.
- `models.window.needs-you-badge` — **[PARTIAL]** (#6588) each sidebar item is badged with its rows needing you (broken,
  no credit, needs key, not reachable), and those rows sort first. *Test:* `ModelsWindowNeedsYouTests.swift`. **Built:** the count and the sort (`ModelsWindowModel.badge`, `needsYouFirst`), tested in `ModelsWindowLayoutTests.swift`. **Also built:** the badge drawn on each sidebar item (`ModelsWindowModel.sidebar`), tested in `ModelsWindowSceneTests.swift`. **Engine built:** `GET /api/providers` answers `needs_credit` and `over_limit` per row (set when a provider answered 402 or a quota error on its last call, `llm/provider_status.py`), `spend_usd_this_month` and `spend_usd_total` from the cost ledger, and `cloud_allowed`; the catalog answers `takes_api_base`, `default_api_base`, `price_per_mtok_in/out` and `what_it_does`; tested in `test_providers_models_window_6588.py`. **Not built:** the app drawing a "no credit" row from those fields.

### A2. Search, bookmark, and what a recipe can reach (owner 2026-11-18)

- `models.search.is-the-finder` — **[BROKEN]** (#5611, #5612, #5970, #6588; in its own window the search field is not shown: `ModelsPaneView` mounts the bottom field only when `!ownWindow`, so the window whose whole job is search has none. **Built (not yet seen running):** the own window mounts the field at the top of its detail (`ModelsPaneView.searchFieldEdge`), tested in `ModelsWindowLayoutTests.searchFieldIsShown`, and stays [BROKEN] until the merged results below are drawn; the engine and Set Up parts are built: the `find-models`
  job on the search lane (`recipes/discovery.py` `search_online`, `search_online_for_step`: Zenodo's Kraken repository,
  HTR-United, Hugging Face), what it finds kept in the model store's `discovery/` folder (`keep_hub`, `found_for` per
  language), served as cards by `GET /api/recipes/candidates` with `runs_here`, `cannot_run_because` and `runs_on`, and
  Set Up's finder with "Searching online…" (`ModelFinderStore.searchOnline`); built in the window: its Search field and its Found item, tested over the route's captured answer in
  `ModelsWindowCandidatesAnswerTests.theSearchIsTheFinder`) the window's search IS the recipe finder's job: one search, one kept result, one card shape; nothing is
  searched twice and no second catalogue exists. *Tests:* `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowCandidatesAnswerTests.swift`.
- `models.search.includes-provider-catalogs` — **[PARTIAL]** (#6588; engine) the window's one search also reads the model lists
  of the cloud providers that are set up, OpenRouter first, beside Zenodo, HTR-United and Hugging Face:
  `GET /api/recipes/candidates/provider-models?q=<words>` asks each provider's own model list (the provider models route's
  source) and answers cards merged in the finder's one card shape, each with its `provider`, its `price_per_page` and `usable`.
  A provider with no key answers its cards with `usable` false and the words "Needs a key at OpenRouter"; a provider that
  did not answer is named in `sources` with why, never dropped. Acceptance: with a stub OpenRouter list holding
  `qwen/qwen-2.5-vl`, `q=qwen` returns that card with provider OpenRouter and its price per page; with no key the same card
  says "Needs a key at OpenRouter"; a refusing provider is one `sources` row naming it. The window lists them in a "Provider Catalogs"
  group of the search results, each row with its provider, price and Usable words (`ModelsCatalogStore`); not built or run in
  a worker. *Tests:* `fichero-server/tests/unit/recipes/test_provider_catalog_search_6588.py`.
- `models.card.editable` — **[PARTIAL]** (#6588; engine and app) the Inspector shows a model's full card, the recipe designer's
  card view (one component, never a copy), with Edit: the person corrects the card's name, note, languages, scripts, hands,
  material, licence, measured CER and memory. `PUT /api/recipes/cards/edit` (`id`, `fields`) keeps the edit as the person's, beside the
  published card, which `GET /api/recipes/cards/edit?id=` still returns as `published`; `DELETE` of it is Revert. The runner
  and the recipe designer read the card with the edit applied (`cards.edited_card`). Acceptance: after an edit of the
  languages, the card the rules read lists them and `published` keeps the old; after Revert the card is the published one.
  The Inspector offers Edit Card and Revert for a found card (`ModelsCardEditSection`); both are undoable with ⌘Z; the
  full card view shared with the recipe designer is not yet one component. *Tests:* `fichero-server/tests/unit/recipes/test_card_edits_6588.py`,
  `fichero/fichero-core/Tests/FicheroCoreTests/ModelsCardEditRulesTests.swift`.
- `models.bookmark.kept-not-added` — **[PARTIAL]** (#5460, #6588) a found card is BOOKMARKED, never "added": Bookmark keeps
  the card in the one kept list (`discovery/`, a `bookmarked` mark beside `found_for`) without downloading it, so it
  survives the next search letting it go; Download fetches a bookmarked card; Remove Bookmark lets it go when it is not
  downloaded and not used by a step; a card a step uses cannot lose its bookmark. *Test (to write, in
  `fichero-server/tests/unit/recipes/`):* a bookmarked card outlives a search that no longer finds it; a card a step uses
  refuses Remove Bookmark with the step named. **Built:** `discovery.bookmark` / `remove_bookmark` and `keep_hub` keeping a bookmarked card, tested in `fichero-server/tests/unit/recipes/test_bookmark_kept_not_added_5460.py`; The routes `POST` and `DELETE /api/recipes/candidates/bookmark` (404 for a card no search found, 409 naming the step for a card a step uses), tested in `fichero-server/tests/unit/recipes/test_bookmark_route_5460.py`; both need an editor or the owner (a viewer gets 403, `source.rights.a-viewer-cannot-spend-keys-or-network`), tested in `fichero-server/tests/unit/security/test_holds_close_6320.py::test_a_viewer_does_not_add_or_bookmark_a_model_card`. `GET /api/recipes/candidates` says on each card `bookmarked` and `bookmark_key` (the key the two routes take), and `discovery.hub_cards` lists a bookmarked card whichever languages are asked, so a card no search finds any more is still listed; this holds for the rules' own list too (a kept card found for German can be ranked for a project in another language), tested in `fichero-server/tests/unit/recipes/test_candidates_say_bookmarked_6588.py`. The app's pure rules for a card's list, one verb and Usable words (`ModelCandidateRules`), tested in `fichero/Tests/Unit/general/Views/ModelsWindow/ModelCandidateRulesTests.swift`. The window's Models section (Usable now, Bookmarked, Found), its Search field and its Search Online button, and each card's one verb through `ModelsWindowStore`, are written but have no test of their own (no view test runs them), so the tag stays [PARTIAL]. Delete of an installed row (`model_type` and `model_id` on the models answer, tested in `fichero-server/tests/unit/api/test_activity_models_6588.py`) asks first, then calls the delete route with `confirm=true`. **Also built (2026-12-09):** the bookmark glyph on a bookmarked card (`ModelCandidatesListView`). **Not built:** a per-model
  Unload (the engine has only unload-idle) and a Load verb (the engine has no load route).
- `models.window.shows-what-a-recipe-can-reach` — **[OK]** (#6588, #5976, #5974) the default item, Usable now, is
  exactly the set of cards Set Up could give a step this minute (`GET /api/recipes/candidates`, every step, filtered to
  `runs_here` true or a reachable `runs_on` with a key and credit); a card that cannot run says why in the finder's own
  words ("No runtime in this build", "Needs a key at <Provider>", "Too big for this Mac"), under Found or Bookmarked,
  never under Usable now. Acceptance: with Kraken installed, a bookmarked HF reader not downloaded and OpenRouter without
  credit, Usable now lists Kraken's cards and no OpenRouter card; Bookmarked lists the HF reader as "After download". *Test
  (to write):* the window's Usable now equals the candidates route's usable set for a seeded store. **Built:** the acceptance's three cards through `ModelCandidateRules` in `ModelCandidateRulesTests.swift::acceptanceLists`; **Built (2026-12-09):** the equality against the route's own answer: `ModelsWindowCandidatesAnswerTests.usableNowEqualsTheRoutesUsableSet`
  over `fichero-server/tests/contracts/fixtures/model_candidates.json`, captured from `GET /api/recipes/candidates` with a
  seeded store (an MLX reader complete here, a bookmarked HF reader not downloaded, the built-in cards). *Tests:* `fichero/Tests/Unit/general/Views/ModelsWindow/ModelCandidateRulesTests.swift`.
- `models.row.use-for-a-step` — **[OK]** (#5611, #5612; built: `POST /api/recipes/candidates/use` sets a step's
  reader as a project override "chosen by you", and Set Up's step menu calls it; built 2026-12-09: the window's Use for…
  menu on a usable card (`ModelCandidatesListView`, `ModelCandidateRules.useForSteps`, tested in
  `ModelCandidateRulesTests.useForSteps`) through `RecipeSetupStore.useCandidate`) Use for…
  on a usable card offers the open project's steps that take its kind and sets it as that step's model; the Start plan
  shows it at once. *Tests:* `fichero/Tests/Unit/general/Views/ModelsWindow/ModelCandidateRulesTests.swift`.

### A3. Providers and Models in the sidebar, search over every model, add a model, and the window replaces Settings' AI panes (owner 2026-11-24)

- `models.window.providers-and-models-in-the-sidebar` — **[PARTIAL]** (#6588, owner 2026-11-24, regrouped by the owner
  2026-12-09) under the This Mac line the sidebar has **Models** (All Models: every model, local and cloud, then Usable
  now, Bookmarked, Found), then one section per kind of place a model runs, in this order: **Local** (this Mac's runtimes
  and built-ins: Ollama, LM Studio, MLX, Kraken, Apple Intelligence and the like), **Shared Fichero Projects** (other
  Macs whose Fichero Server shares with this one; drawn with a short empty line when there are none), **Cloud** (the cloud
  API providers: OpenAI, Anthropic, OpenRouter, Google and the like) and **Clusters** (one row per cluster set up, such as
  ACENET's, then Hugging Face Jobs, then Add a Cluster…), then Setup and Work; Add Provider stays at the sidebar's foot.
  A provider goes in Local or Cloud by the catalog's own local flag, nothing new from the Fichero Server. The split says
  how the work runs: a cloud provider answers one call at a time for a step that runs on this Mac, while a cluster (Hugging
  Face Jobs included, so it is a cluster row and not a cloud one) is sent the whole recipe, runs every step there and sends
  the results back. Each of the four sections carries a one-line footer saying so. Each row lists its own models or opens
  its own page in the detail pane; the Inspector of a row says what it does, its size, where it runs and its cost.
  *Test:* `ModelsWindowLayoutTests.swift::sections`, `placesOrder`, `providersSection`, `sectionHints`,
  `huggingFaceJobsIsACluster`, `allModelsAndProviderRows`, `inspectorSaysRunsOnAndCost`;
  `ModelsProvidersSidebarTests.swift::providersSplitIntoLocalAndCloudByTheCatalogsFlag`.
  **Built:** `ModelsWindowModel.Section` (order, titles, footers), `ModelsWindowModel.sidebar`,
  `ModelsProviderRules.sidebarSplit`, `Item.huggingFaceJobs` with its page (`ModelsHuggingFaceJobsPage`), the Inspector's
  Runs on and Cost lines, tested there. **Not built:** a cloud model's price (the
  models answer carries none; ui-5 and cards-1), whether the project allows cloud use drawn on a cloud row, "what it does".
- `models.window.sidebar-is-a-tree-of-places` — **[OK]** (#6588; owner 2026-12-13; app) the places are a tree in the
  sidebar, a standard source list with disclosure triangles: **Local**, **Cloud**, **Clusters** and **Shared** are
  headings, each selecting every model there in the table; Local's and Cloud's children are the providers added (by the
  catalog's own local flag), Clusters' the clusters set up then Hugging Face Jobs, Shared's the Macs sharing with this one.
  Each row says at its right what it needs ("Needs a key") or how many models it holds. A heading with nothing under it is
  a plain row, and its table says so in one sentence ("No other Mac shares its projects with this one yet."). One + ▾ / −
  pair sits at the sidebar's foot: + adds a model, a provider or a cluster; − (or Delete) removes the selected provider.
  The toolbar's Add Provider and Add by ID or URL buttons, the "Every … model" rows, the "Add a Cluster…" row and each
  section's empty "Add Provider…" button are gone. A provider's page and count find its models by the local-models routes'
  runtime, else by its name without the catalog's bracketed note ("MLX (Local)" lists the answer's "MLX" rows; owner
  2026-12-13: "MLX and Intelligence seem empty"). Owed: Found and Work leave the sidebar once the Add Model sheet and the
  table's filters stand in for them (questions 4 to 6). *Built:* `ModelsSidebarTree`, `ModelsSidebar`,
  `ModelsProvidersStore.remove`, `Item.allClusters`. *Tests:*
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsSidebarTreeTests.swift` (with
  `aRuntimesPageAndCountFindItsModelsThoughTheCatalogNamesItDifferently`);
  `ModelsWindowLayoutTests.swift::placesOrder`.
- `models.window.cloud-rows-are-the-cloud-lists-providers` — **[OK]** (#8110; owner 2026-12-18, build 2026.12.17.2; app) every cloud provider in the cloud models list (the Cloud rows of All Models, `models.window.every-model-is-listed`), OpenRouter included, has its row under Cloud in the sidebar, and selecting that row lists its models as the other cloud providers' rows do. The sidebar's Cloud rows and the cloud models list's providers come from one source. Today they do not: the sidebar's Cloud rows are the catalog providers marked added (`ModelsProviderRules.sidebarSplit` keeps the added rows, and shows the others only during a search), while the cloud models list is built from the models chosen at each provider. So OpenRouter is in the list and missing under Cloud. A row is added only when the engine's providers answer has a record of the same type, so one leading theory, unconfirmed, is that OpenRouter's provider id differs between the catalog, the providers answer and the models list (#8111). This narrows `models.window.sidebar-is-a-tree-of-places`: a provider with a model in the cloud list is under Cloud. *Built:* the sidebar's Cloud rows are the added cloud providers plus every cloud provider with a model in the cloud list (`ModelsProviderRules.sidebarSplit`, given the models answer). *Test:* `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsProvidersSidebarTests.swift`, `cloudRowsEqualTheProvidersOfTheCloudModelsList` (OpenRouter in the fixture).
- `models.search.over-every-model` — **[PARTIAL]** (#6588, owner 2026-11-24) the window's search field filters the list shown
  by name, provider, place or licence, every word needed, ignoring case and accents; the finder's Search Online reaches
  further (cards, Hugging Face, Zenodo and the cloud providers' lists: by name, job, script, language or period) through
  the one `find-models` job (`models.search.is-the-finder`), not a second catalogue. *Test:*
  `ModelsWindowLayoutTests.swift::searchOverTheList`. **Built:** the filter over the models answer's rows; in the Models & Providers
  window the field is the toolbar's search at the top right (`ModelsPaneView(ownWindow:)`), while the pane mounted in
  the shell window keeps its bottom field (#3163); `GET /api/providers/search/cloud-models?q=&refresh=` searches the cloud providers' model lists by name or id (the same lists and 1 h cache the provider pages read, with `skipped` and `errors` named), tested in `fichero-server/tests/unit/api/test_providers_models_window_6588.py`. **Not built:**
  a search by job, script, language or period over rows that are not cards.
- `models.apple-intelligence.is-a-provider-and-a-model` — **[OK]** (#6588, owner 2026-11-24: "missing today") on a Mac where
  the engine can run Apple Intelligence (the fm-bridge present, macOS 26 with Apple Intelligence on:
  `local_model_choice.apple_intelligence_in_this_build`), the models answer lists a This Mac row "Foundation Models" under the
  provider "Apple Intelligence"; where it cannot, the row is still listed, does not fit here and says why ("Not available
  in this build of Fichero, or on this Mac."; owner 2026-12-13: "Apple Intelligence has no models listed"). *Test:*
  `fichero-server/tests/unit/api/test_activity_models_6588.py::test_apple_intelligence_is_a_provider_and_a_model_on_a_mac_that_has_it`.
  Offering it where its jobs fit, and a catalogue card for it, are `models.cards.richer-and-more` (cards-1).
- `models.window.every-model-is-listed` — **[PARTIAL]** (#6588; owner 2026-12-13: "All Models should show cloud, local
  etc."; "where are the embedding models?") the models answer lists every model a person has, not only what ran today:
  each model chosen at a cloud provider is a Cloud row under it before its first call (the same row its calls count on),
  and each search embedder downloaded here is a This Mac row under Embeddings with its size and the local-models routes'
  address, loaded or not. Both are read by the route only (`chosen_cloud_models`, `installed_embedders`), so a test never
  reads this Mac's stores. *Not built:* a trained model's card in the window (where it was trained, its held-out scores,
  its ground truth: the answer's `trained`, which the app does not draw yet). *Test:*
  `fichero-server/tests/unit/api/test_activity_models_6588.py::test_a_cloud_model_chosen_at_a_provider_is_listed_before_its_first_call`,
  `::test_a_downloaded_search_embedder_is_a_this_mac_row_the_delete_route_can_address`,
  `::test_the_route_lists_nothing_from_this_macs_stores_unless_asked`.
- `models.cards.say-who-and-what` — **[PARTIAL]** (#6588; owner 2026-12-13: "the Inspector doesn't tell us much about them,
  where it comes from, who made it") each candidate the finder answers carries its card's facts for the window's card: what
  using it costs in words, who made or published it, the years it was trained on and the material it reads, beside the
  link to its own page it already carried. Who made it comes only from what its pin states (a Hugging Face repository's
  owner; the maker of its runtime or cloud provider, `llm/provider_about.py`), never a guess: a Zenodo record says none
  until its kept listing carries the creators. *Not built:* the search results' cards that draw them
  (`models.cards.one-card-view`).
  *Test:* `fichero-server/tests/unit/recipes/test_cards_say_who_and_what_6588.py`.
- `models.cards.one-card-view` — **[PARTIAL]** (#6588; owner 2026-12-13: "the green checkmark with the Delete beside it is
  unclear"; "Kraken and Whisper have the cards then below the models, that makes no sense"; "for Anthropic, Hugging Face
  and other cloud providers we also want cards"; "click an item on the provider page and see it in the Inspector") every
  model on a provider's or runtime's page is one card in one grid: its name, who made it, Settings' capability chips, its
  size or price, and one state (On this Mac, Built in, Added, Download <size>, or why it cannot run here), never a state
  and a verb side by side. A local runtime's cards are its catalog's (downloaded and to download together; the separate
  "On-Device Models" list is gone, MLX keeps its runtime and services above); a cloud provider's are the models chosen
  there, with their price per million tokens; Apple Intelligence's, a local server's and the embedders' come from the
  models answer. Clicking a card shows its full card in the Inspector: who made it, its facts, what it ran here today and
  its newest failure, a link to its page, and its one action (Download). The Mac's + / − sit beneath the grid; − or
  Delete removes the selected card, asking first when that deletes a model's files. *Not built:* the search results as
  these cards (`models.sidebar.search-finds-local-and-online`). *Tests:*
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsCardRulesTests.swift`; `fichero/Tests/Unit/general/Views/Settings/ProviderDetailSplitLayoutTests.swift`.
- `models.search.reaches-online-for-the-words` — **[PARTIAL]** (#6588; owner 2026-12-13: "search should search the
  internet and show results based on whatever we search for") the words typed in the window's search reach Hugging Face:
  `GET /api/recipes/candidates?online=true&q=<words>` queues a `find-models` job for those words (its own job, kept for a
  day like the project's), which asks the Hub for the words first, then its usual terms; what it finds is added to the
  kept list without dropping what the project's own search found, and the answer is filtered by the words. In the
  window there is one search field (the toolbar's): while it holds words, the detail is Search Results, cards in three
  groups (On This Mac, Your Providers, Online), and after a short pause the words narrow the finder and reach the online
  search, whose progress line shows while it runs. A found card says what it reads, its years, its published accuracy
  (characters wrong), what is measured on the project and why it is offered; the Inspector offers its download. The
  toolbar's Search Online button and the sidebar's Found row are gone (owner 2026-12-13: "just the one search"). *Not
  built:* a result's success here once it has run (today's pages and failures show on a model's card on its page).
  *Tests:* `fichero-server/tests/unit/recipes/test_search_reaches_online_for_the_words_6588.py`;
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsCardRulesTests.swift` (`ModelsSearchCardTests`);
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift::modelsSection`.
- `models.window.work-is-a-filter` — **[OK]** (#6588; owner 2026-12-13: "'Nothing here yet' under Running makes no sense";
  "we don't need a separate folder for downloads") the sidebar has no Work section and no Downloads row: what is running
  now and what failed today are a filter above the table (All · Running Now · Failed Today), each saying in one sentence
  when nothing is ("Nothing is running.", "Nothing failed today."); the downloads page, which holds the search embedders,
  is Local's own row, Search Embeddings, beside the runtimes (left out where the build tier's models-tab gate is off).
  *Tests:* `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift::workFilter`, `::sections`;
  `fichero/Tests/Unit/general/Views/Settings/AISettingsPlacementTests.swift::setupRows`, `::gateOff`.
- `models.cluster.add-a-model` — **[OK]** (#6588; the owner's brief 2026-12-13: "there's no way to add a model to a
  cluster: add one + at the bottom of the list, with − to remove, opening the same model search, scoped to models that can
  run there") a cluster's page lists the models chosen for it as cards with the Mac's + / − beneath: + opens Add a Model to
  <cluster>, the finder's cards the engine says can run there (each candidate's `places` option for that cluster with
  `can`), one click adding it; − or Delete takes the selected one off. The engine keeps each cluster's list apart from its
  connection: `GET /api/hpc/clusters/{cluster_id}/models`, `POST /api/hpc/clusters/{cluster_id}/models` (adding one
  already there changes nothing) and `DELETE /api/hpc/clusters/{cluster_id}/models/{card_id}`; removing the cluster drops
  its list. The sidebar's − (or Delete) removes the selected cluster through `DELETE /api/hpc/clusters/{cluster_id}`.
  *Tests:* `fichero-server/tests/unit/api/test_cluster_models_6588.py`;
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsClusterRulesTests.swift`.
- `models.settings.window-replaces-ai-panes` — **[PARTIAL]** (superseded 2026-12-08 by `models.providers.*` in windows-models-recipes-training.md: the window embeds no Settings form; Settings draws the AI tabs again until its rows exist) (#6588, #4307, owner 2026-11-24) Models & Providers folds in Settings'
  AI models and providers panes: every provider's key, switch, base URL and model list, the defaults per kind of work and
  the local models move into the window (a provider item's Inspector holds its key field and its switch; the model rows hold
  the defaults); Settings keeps at most a link, "Models & Providers…" (this supersedes `models.settings.keeps-preferences`
  where it keeps the defaults and caps in Settings). Acceptance: no provider key field is reachable from Settings; the
  window's provider item saves and clears a key through the engine's key routes; the alert's `settings.ai.providers` link
  lands on that provider item. *Test:* `AISettingsPlacementTests.swift` (every AI tab is in exactly one place: the window or Settings). **Built (ui-4):** `AISettingsView(placement:)`: the window's item "Keys, Defaults & Downloads" (Providers section) draws the existing Defaults, Models & Providers (every provider's key, switch and model list) and Downloads tabs; Settings draws Advanced and an "Open Models & Providers…" button; the build tier's gate (`isSettingsModelsTabEnabled`, `ai-settings.md`) still decides whether Models & Providers and Downloads are drawn: with it off the window's item holds Defaults only, tested in `AISettingsPlacementTests.swift::gateOff`; the old "Local LLM" selection resolves to Providers. **Not built:** the key field on each provider item's own Inspector (the pane is moved whole, not re-laid per item), and the `settings.ai.providers` deep link landing on a provider item.
- `models.manage.add-by-id-or-url` — **[PARTIAL]** (#6588, #5460, owner 2026-11-24) from a search result the window downloads a
  local model or adds a cloud model; "Add by id or URL…" takes a Hugging Face id or a URL and resolves it through the same
  finder, so the added model is one card like any other, bookmarked until downloaded. *Test:*
  `test_add_model_by_id_or_url_6588.py` and `ModelsWindowAddByAddressTests.swift`. **Built:** `POST /api/recipes/candidates/add`
  (`{address}` returns the bookmark key; 422 for an address no model is named by or a `provider:model` id, 404 for a model its
  source does not know, 403 offline, 403 for a viewer: `test_holds_close_6320.py::test_a_viewer_does_not_add_or_bookmark_a_model_card`) over `recipes.discovery.add_by_address` and `parse_model_address` (a Hugging Face id or
  address, a Zenodo address); the window's toolbar "Add by id or URL…" (`models.toolbar.add`) opens a sheet with one field,
  `ModelsWindowStore.addByAddress` sends it and reloads, a refusal shows the engine's words, and the card lists under
  Bookmarked. The route's test and the Swift test have not been run in the worker's environment (the route test needs a
  library location the worker lacks; the app is not built there). **Not built:** a provider's model id by address (a cloud
  model is added on the provider's page; the route says so in words), a Zenodo record that is not in the kept listing, the cloud price on the card.
- `models.cards.richer-and-more` — **[PARTIAL]** (#6588, owner 2026-11-24) the catalogue's cards (`recipes/seed/cards.yaml`) say
  what a model does, its size, where it runs and its cost, and cover more models, Apple Intelligence's included, offered
  where its jobs fit. *Test:* `fichero-server/tests/unit/recipes/test_every_card_states_its_facts_6588.py` (cards-1).
  **Built (cards-1):** every seed card states, or says in `unstated` why it does not, its note (what it reads), jobs, scripts,
  languages, period, material, licence, size, memory, published accuracy, where it runs, its cost and `source_url` (its own page,
  checked against its Zenodo or Hub pin); `Card` carries `cost` and `source_url`. Six cards are added from their own pages
  (read 2026-11-24): the Kraken readers CATMuS Print, CATMuS Gothic Print, TRIDIS v2 and Sophro Mhiro on Zenodo, and the MLX
  readers Qwen3-VL 8B and Gemma 3 4B on the Hub. They state no memory, so they are `offered_only`: `assemble._choose` drops every
  `offered_only` card before it ranks, so the rules never choose one; they are offered to compare only. Apple Intelligence's card and the cloud cards the finder makes carry a cost in words and a link to
  Apple's or the provider's models page. **Built (cards-2):** the finder's `ModelCandidate` carries its card's `cost` and `source_url`, tested in `fichero-server/tests/unit/recipes/test_candidate_carries_cost_and_link_6588.py`. **Not built:** a card shown with these facts in the window (the finder's
  `ModelCandidate` now carries both, below); the cloud providers' current vision models as their own cards
  with prices (cloud cards come from the person's provider rows); measured accuracy (it is the person's, from a bake-off, so the
  seed holds none); a CER for TRIDIS v2 and Sophro Mhiro (their cards give a range and a percentage, not one CER); Pixtral
  (its Hub card states no licence).

### A4. The shared layout, search in the sidebar, and clusters, keys, default models and downloads each an item (owner 2026-11-27; DRAFT, not approved)

Asked for by the owner on 2026-11-27 with the Recipes and Training windows; the shared layout and the owner's open
questions are in `windows-models-recipes-training.md`. No issue is filed yet — proposed: "Windows: Models & Providers,
Recipes, Training".

**Layout.** Sidebar: the search field, then Models (All Models, Usable Now, Bookmarked), Providers (one item each), This
Mac, Clusters (another Mac, each cluster, Hugging Face Jobs), Default Models, Downloads. Detail: a group's table, or one
thing's page (a model's card; a provider's key, switch and models; a cluster's connection; the default per kind of
work; the downloads with the folder they go to). Inspector: the selected row's facts and run settings, as today.

**What the person sees.** *Where it opens:* Window › Models & Providers, the "Models & Providers…" link in Settings, a
model's name in chat, an alert's fix button; each opens on its row. *Empty:* a search that finds nothing says what it
searched ("Nothing on this Mac, at your providers or on Hugging Face matches…"); Downloads, when empty, says so in one
line. *Loading:* rows on this Mac filter as the person types; "Searching online…" sits under them until the finder's
job answers. *Error:* offline, or a provider that refused, is one line under the results naming which source did not
answer; the local results stay. *Acceptance:* typing "qwen" in the sidebar lists, under the field, the model on this
Mac, the same family at a provider with a key, and Hugging Face's cards, each group headed by where it is; choosing a
Hugging Face card shows its card in the detail with Download and Bookmark; Settings › AI shows Allow cloud, the caps
and the link, and no key, default, download or cluster.

**What it replaces.** Settings' HPC clusters view and "Where models run"; the window's one combined item "Keys,
Defaults & Downloads" (ui-4), which becomes a provider's own page, Default Models and Downloads; the Found item and the
toolbar's search field, whose results are listed in the sidebar instead (question 9 of the shared spec).

- `models.window.is-the-shared-layout` — **[GAP]** (#6588; app) the window is drawn in the shared three-column
  container (`windows.pattern.three-columns`): choosing a group in the sidebar shows its table in the detail, choosing
  one model, provider or cluster shows that thing's page, and the Inspector follows the detail's selection. *Test (to
  write):* ModelsWindowSharedLayoutTests, aProviderItemShowsItsPageAndAGroupItsTable.
- `models.sidebar.search-finds-local-and-online` — **[GAP]** (#6588, #5611; app + engine; where the field sits and where
  its results are listed is superseded by the owner's ruling of 2026-12-13, `models.search.one-field-with-a-scope-bar`: the
  toolbar's one field, a scope bar, results in the table. This line keeps the engine half) the sidebar's search field
  finds models on this Mac, in the model lists of the providers that have a key, and on Hugging Face and the finder's
  other sources, through the one `find-models` job (`models.search.is-the-finder`); the results are listed in the
  sidebar under the field, grouped On This Mac, by provider, and Hugging Face, each row with the finder's words for
  whether it can run here; choosing one shows its card in the detail. A source that did not answer is named; the others
  still list. *Test (to write):* test_find_models_searches_provider_lists (a stub provider's list is searched and
  grouped; a refusing provider is named), and ModelsSidebarSearchTests, resultsAreGroupedByWhereTheyAre.
- `models.sidebar.default-models-and-downloads-are-items` — **[GAP]** (#6588, #4307; app) Default Models (the model per
  kind of work, the shared model row over the one list) and Downloads (each download with bytes and time left, and the
  folder models are kept in) are sidebar items of their own; a provider's key, switch and base URL are on that
  provider's page; the combined item "Keys, Defaults & Downloads" is gone. *Test (to write):* extend
  `AISettingsPlacementTests.swift` (each of the three is reachable at its own item and nowhere else).
- `models.settings.clusters-leave-settings` — **[GAP]** (#5454, #4307; app) each cluster and each other Mac is a row
  under Clusters with its page (host, allocation, key, image, Test Connection: the flow `models.place.add-a-cluster`
  names); Settings has no clusters view and no "Where models run". *Test (to write):* extend
  `AISettingsPlacementTests.swift` (no cluster control is reachable from Settings).

### A5. Destructive verbs, sheets and the layout, against the Mac's conventions (review 2026-12-10; DRAFT until the owner rules)

The Models window's part of `reviews/2026-12-10-ux-review-first-pass.md` (section 7), asked for by the owner on
2026-12-10 (paraphrased: the Models & Providers window is weak; judge it against the Mac's conventions). The review was
read from the code at d27c9306da; its screenshots are still to take (its Step U0). The three lines below each apply a rule
the window already follows somewhere else, so they wait for no answer. The layout it proposes is A4's with three additions
and is questions 4 to 6 at the end of this file, not lines.

- `models.destructive.asks-first-everywhere` — **[GAP]** (#6588; UX review 2026-12-10; file: U7 of the review) app. Deleting a
  downloaded model behaves the same at every door: Setup › Downloads shows the alert the table's Delete shows ("Delete this
  model?", with the disk it frees and, when a recipe uses it, the steps: `models.manage.delete-a-model`), and Cancel is the
  default button. Acceptance: Delete on a downloaded model in Setup › Downloads shows that alert and deletes nothing until
  it is confirmed; Cancel leaves the model installed. *Not built:* the Downloads page's Delete calls the store at once
  (`Views/Settings/AI/LocalModelsSettingsView.swift:94-96`), while the table asks (`Views/ModelsWindow/ModelsPaneView.swift:45-56`).
  *Tests (to write):* `ModelsDeleteAsksTests` in fichero/Tests/Unit/general/Views/ModelsWindow/ (both doors set the one
  confirmation; nothing is deleted before it is answered).
- `models.defaults.reset-asks-first` — **[GAP]** (#6588; UX review 2026-12-10; file: U7 of the review) app. Reset All Defaults is
  titled "Reset All Defaults…" and asks first: the alert says how many defaults are set and that each kind of work goes back to
  the app's own choice; Cancel is the default button. Acceptance: with three defaults set, the button shows the alert naming
  three; Cancel changes none; Reset clears the three. *Not built:* the button resets at once
  (`Views/Settings/AI/AISettingsView+Tabs.swift:200-202`). *Tests (to write):* a reset case in
  `AISettingsDefaultsSurfaceTests` (the count in the alert; nothing reset before it is answered).
- `models.sheet.esc-cancels` — **[GAP]** (#6588; UX review 2026-12-10; file: U7 of the review) app. In every sheet of the window
  Esc is Cancel and Return is the default button, and the toolbar button for the Inspector is titled by what a click does
  (Show Inspector, Hide Inspector), as the main window's is. Acceptance: Esc closes Add by ID or URL with nothing added.
  *Not built:* that sheet's Cancel has the cancel role and no key (`Views/ModelsWindow/ModelsAddByAddressSheet.swift:19`); the
  cluster and sign-in sheets have both keys (`Views/Settings/AI/AddClusterSheet.swift:51-66`,
  `Views/Settings/AI/HpcSignInSheet.swift:46-57`); the toolbar button reads "Inspector"
  (`Views/ModelsWindow/ModelsPaneView.swift:73-92`). *Tests (to write):* a cancel-key case in `ModelsWindowAddByAddressTests`;
  the Inspector button's two titles in `ModelsWindowLayoutTests`.

Found and owed to lines that exist: a key or a default that does not save is red text in the page
(`Views/Settings/AI/AISettingsView.swift:61-66,167`, the provider pages' `store.failure`), where
`affordances.failure.alert-names-what-and-why` (settled 2026-11-28) asks for an alert; two searches (the Search Online button
and the "Search models" field) where `models.sidebar.search-finds-local-and-online` has one.

Ruled by the owner on 2026-12-13 (questions 5 and 6): one Add control with a remove beside it, one search field with
a scope bar, Work's two items as filters over the table, and Default Models as one table. The lines are section A6;
the drawing below is theirs. Question 4 (one name) is still the owner's.

```
┌ Models & Providers ───────────────  [+▾]  Show Inspector ── [⌕ Search models             ] ┐
│ MODELS                  │ [ This Mac | My Providers | Online ]       the search's scope    │
│  All Models             │ Name            Where     Size   Memory  Fits here │ Inspector  │
│  Usable Now             │ ▾ Kraken …      This Mac  1.2 GB  …      Yes       │            │
│  Bookmarked             │                                                    │            │
│ PROVIDERS  (one each)   │                                                    │            │
│ CLUSTERS   (one each)   │                                                    │            │
│ SETUP                   │                                                    │            │
│  Default Models         │                                                    │            │
│  Downloads              │                                                    │            │
│ [+▾] [−]                │  Filter: ( Running now ) ( Failed today )          │            │
└─────────────────────────┴────────────────────────────────────────────────────┴────────────┘
  [+▾]  Provider…   Model by ID or URL…   Cluster…   Another Mac…

Setup › Default Models:   Kind of work     Model                        Where
                          Text             Claude Sonnet              ▾ Anthropic
                          Vision           Kraken (Spanish hands)     ▾ This Mac
                          Audio            Not set                    ▾ —
                                                                        [Reset All Defaults…]
```

### A6. One +, one search with a scope bar, two filters, Default Models as one table; what was measured; Compare (owner 2026-12-13)

**Ruled by the owner, 2026-12-13** (questions 5 and 6 of this file, paraphrased): one + pop-up (Provider, Model by ID or
URL, Cluster, Another Mac) with a − button; one search field with a scope bar (This Mac, My Providers, Online);
Running now and Failed today as filters; Default Models as one table, a row per kind of work. The same day the owner
found that searching for models, measuring their errors and comparing them have not been done well; the lines below
that are not the two rulings repair what the code shows. The measures and their words are
`compute/training-and-evaluation.md`'s ("Evaluation: one scorer"), and the comparison is its one flow ("The bake-off,
end to end"): this window is a door to both and defines neither. How a score looks on a row, on a card and in the
comparison opened from here is that file's "How a score is shown" (#8124; DRAFT 2026-12-18, awaits the owner's
approval): the lines below say which figure a row shows, never how it is worded.

**What these lines replace.** A4's results listed in the sidebar under the field (`models.sidebar.search-finds-local-and-online`
keeps its engine half: the finder searches the providers' lists); the Work section of the sidebar; Add Provider at
the sidebar's foot (`models.providers.add-button-at-sidebar-foot` in `windows-models-recipes-training.md`); the
toolbar's Search Online, Add Provider and Add by id or URL…; the Add a Cluster… row.

**Today (read from the code 2026-12-13).**

| What a person meets | Evidence |
|---|---|
| Six separate add controls and no way to remove a provider or a cluster from the window | `fichero/fichero/Views/ModelsWindow/ModelsPaneView.swift:75`, `:80`, `:85`, `:147`, `:196`; `fichero/fichero/Views/ModelsWindow/ModelsSidebarTree.swift:20`; `fichero/fichero/Views/ModelsWindow/Providers/ModelsProviderPage.swift:39`; `fichero/fichero/Views/ModelsWindow/Clusters/ModelsClusterPage.swift:17` |
| Another Mac can never be listed: the sidebar is always built with none | `fichero/fichero/Views/ModelsWindow/ModelsPaneView.swift:372` |
| The search field matches names already on screen; what is typed never reaches the engine, a provider's list or Hugging Face | `fichero/fichero/Views/ModelsWindow/ModelCandidateRules.swift:74-77` |
| Search Online starts the finder's job and never follows it, so the button stays dimmed and no result arrives until another view reloads | `fichero/fichero/Views/ModelsWindow/ModelsPaneView.swift:75-76`; the only follower is `fichero/fichero/Views/Models/ModelFinderView.swift:79` |
| The window's finder is made once, for the first project open when the window opens; with none open, search and add stay dimmed | `fichero/fichero/Views/ModelsWindow/ModelsPaneView.swift:110`, `:322-330` |
| The online search is asked by the project's languages only; typed words and the scripts are not sent | `fichero-server/src/fichero_server/recipes/discovery.py:2225`, `:2299`; `fichero-server/src/fichero_server/api/routes/system/recipes.py:1868-1870` |
| A provider that refused is drawn as if it answered | `fichero/fichero/Views/ModelsWindow/Providers/ModelsProvidersStore.swift:93` |
| Default Models is ten groups of two pop-ups, with no row for embeddings, and opening the page starts an online search | `fichero/fichero/Views/Settings/AI/AISettingsView+Tabs.swift:44-184`, `:187`, `:233`; `fichero/fichero/Views/Models/ModelFinderView.swift:74-77` |
| The engine's reason for each default is never shown | `fichero-server/src/fichero_server/api/routes/system/settings.py:73-76` |
| No row or card in the window shows an error rate, though the engine sends the published one, the one measured per script and the one measured on this project | `fichero-server/src/fichero_server/api/routes/system/recipes.py:1854-1865`; `fichero/fichero/Views/ModelsWindow/ModelCandidatesListView.swift:62-85`; `fichero/fichero/Views/ModelsWindow/ModelsWindowModel.swift:364-380` |
| Nothing in the window compares two models | no Compare verb in `fichero/fichero/Views/ModelsWindow/` |

- `models.add.one-plus-menu` — **[GAP]** (#6588; owner 2026-12-13; app) the window has one Add control, a + pop-up at
  the sidebar's foot: Provider…, Model by ID or URL…, Cluster…, Another Mac…. Beside it a − removes the selected
  provider, cluster or other Mac, after the alert that names what stops working with it (the steps whose model runs
  there; `models.destructive.asks-first-everywhere`); it is dimmed for any other selection. The toolbar and the
  sections hold no other add control. Another Mac… opens the pairing flow of `compute/targets-and-connection.md`,
  and a paired Mac is a row under Clusters. Acceptance: the window shows one + and one −; each of the four entries
  opens its page or sheet; − on a provider with a key asks, then removes the key and the row; − on a model row is
  dimmed. *Tests (to write):* `ModelsAddMenuTests` in fichero/Tests/Unit/general/Views/ModelsWindow/ (four entries
  in this order; − is enabled only for a provider, a cluster or another Mac; no other add control is mounted).
- `models.search.engine-takes-words-and-scope` — **[GAP]** (#5611, #6588; owner 2026-12-13; engine) the finder is
  asked with the words typed and a scope: `this-mac` (what is installed, answered at once), `providers` (the model
  lists of the providers that have a key), `online` (Hugging Face, Zenodo, HTR-United and the finder's other
  sources, by the one `find-models` job). The words reach each source's own search; with a project open its
  languages and scripts narrow the search and are said on the answer, and with none open the search still runs. A
  source that did not answer is named with why. Acceptance: with stub sources, `q=qwen&scope=online` and no project
  open returns the stub's cards and a `sources` row per source; the same with a refusing provider names it; an
  empty `q` with a project open searches by its languages and scripts as today. *Tests (to write):*
  `test_find_models_by_words_and_scope.py`.
- `models.search.one-field-with-a-scope-bar` — **[BROKEN]** (#6588, #5611; owner 2026-12-13; app) the window has one
  search field, in the toolbar, and under it a scope bar: This Mac, My Providers, Online. This Mac filters as the
  person types. My Providers and Online ask the engine on Return (`models.search.engine-takes-words-and-scope`),
  show "Searching…" with the source being asked, follow the job to its end, and list the results in the one table,
  grouped by where they are, each row with its verbs (Download, Bookmark, Add). A source that did not answer is one
  line under the results. The Defaults page has no search of its own and starts none. *Today:* rows 3 to 7 of the
  table above. Acceptance: with no project open, typing a model family's name, choosing Online and pressing Return
  lists the stub source's cards within the job's time; choosing This Mac lists only installed models; a provider
  that refuses is named under the results. *Tests (to write):* `ModelsSearchScopeTests` in
  fichero/Tests/Unit/general/Views/ModelsWindow/ (the scope sent, the job followed to done, the refused source's line).
- `models.filters.running-and-failed` — **[GAP]** (#6588; owner 2026-12-13; app) Running now and Failed today are
  two filter buttons over the table, each on or off, working with any sidebar item and any search scope; the sidebar
  has no Work section. Acceptance: with Local selected and Failed today on, the table lists the local models that
  failed today and nothing else; both off lists Local. *Tests (to change):*
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift` (no Work items; the two filters
  narrow whatever is listed).
- `models.defaults.one-table` — **[GAP]** (#6588, #4307; owner 2026-12-13; app) Default Models is one table, a row
  per kind of work the engine lists (text, vision, audio, embeddings, and each size of text and vision; video when
  its flag is on): Kind of Work, Model, Where, and why it holds that value in the engine's words. The Model cell is
  one pop-up of every usable model, grouped by provider, with Automatic first. A row with no usable model says Not
  Set. Reset All Defaults… sits under the table (`models.defaults.reset-asks-first`). Acceptance: every kind the
  engine's defaults answer names has exactly one row; choosing a model in a row saves that kind and no other;
  Automatic clears it. *Today:* row 8 and 9 of the table above. *Tests (to write):* `DefaultModelsTableTests` in
  fichero/Tests/Unit/general/Views/Settings/ (the rows are the engine's kinds, embeddings among them; one write a
  change).
- `models.row.shows-what-was-measured` — **[GAP]** (#6588, #6817, #8124; app) a model's row and its card say how well
  it reads, worded by rules 2 and 4 of "How a score is shown" (`compute/training-and-evaluation.md`): the figure in
  words with its range, what it rests on, and CER, the policy and the date only in its detail. Which figure:
  measured on this project's pages when it has been ("on your pages: 119 lines of 4 pages"), else measured on the
  test corpus for the script and material ("on the test corpus, not your pages"), else the figure its makers
  published, marked as theirs; and Not Measured when none, with the way to get one as its help (Compare…, or, in a
  project with too few corrected lines, the sentence of rule 8). The table can be sorted by it, Not Measured last.
  Acceptance: a reader with a comparison on the open project shows that figure first, as "about 4 wrong characters
  in 100 (between 3 and 6)" on its card and "about 4 (3 to 6)" in the table's column "Wrong characters in 100";
  one with only corpus rows shows the row for the project's script, said as the corpus's; one with neither says
  Not Measured; no row or card holds a percent sign or the letters CER outside its help and detail. *Tests (to
  write):* `ModelMeasuredWordsTests` in fichero/Tests/Unit/general/Views/ModelsWindow/.
- `models.compare.selected-models` — **[GAP]** (#6588, #5727; app) with two or more models of one kind of work
  selected, Compare… (the toolbar, the context menu) opens the comparison's sheet for the front project's step of
  that kind, with those models named (`training.ab.says-who-and-the-cost-first` in
  `compute/training-and-evaluation.md`); its result is that flow's table, with its one sentence, its figures in
  words and its Use This, which sets the front project's step (rules 1, 2 and 6 of "How a score is shown"; #8124);
  this window draws no table of its own. With no project open it says a project's
  pages are needed and offers Open a Project…. Acceptance: two installed readers selected, Compare… lists both in
  the sheet at no cost; the comparison it starts is the project's, listed on its reading step. *Tests (to write):*
  `ModelsCompareVerbTests` in fichero/Tests/Unit/general/Views/ModelsWindow/.
- `models.search-and-compare.works-end-to-end` — **[GAP]** (#6588) the acceptance of finding, adding and comparing
  models, run as a person runs it, on a seeded library with stub sources (a stub provider, a stub Hugging Face and
  Zenodo), nightly on a runner Mac with a screen. **Engine:** search by words in each scope, add by id, the stub
  download lands, the model is listed as installed and usable. **App (UI test):** open the window with no project
  open; type a name, choose Online, press Return, see the search follow to its results; open a result's card and
  see its measured figure or Not Measured; Download it and see it under This Mac; + › Provider… adds the stub
  provider and − removes it after the alert; Default Models' table sets the vision row; with the seeded project
  open, select two readers, Compare…, and see the sheet name both. *Tests (to write):*
  `test_model_search_add_compare_e2e.py`; `ModelsWindowUITests` in
  fichero/Tests/UI/mac/.

### B. What a row says

- `models.row.installed-means-it-loads` — **[PARTIAL]** (#6591; `activity.download.installed-means-it-loads` owns the
  engine half, built; owed: the window's red X and Download again, now drawn: `ModelsWindowModel.isBroken` and `mark`, button Download again through the one download path; tested in `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsRowsSayWhatTheAnswerHasTests.swift` (written, not yet run)) a model reads installed only after a load check;
  a model that will not load reads broken with Download again, and the work blocked under it is listed in Using now.
- `models.row.loaded-and-active` — **[OK]** (also drawn in the window: `ModelsWindowModel.mark` and the green dot in `ModelsTreeView`, tested in `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsRowsSayWhatTheAnswerHasTests.swift` (written, not yet run)) (#6588; `activity.window.models-tree` owns it) filled when resident,
  hollow when not, a green dot while a page or call is in flight; the memory beside it, estimated where it is. *Tests:*
  `fichero-server/tests/unit/api/test_activity_models_6588.py`, `fichero/Tests/Unit/general/Views/Activity/Pane/ActivityModelsTreeTests.swift`.
- `models.row.fits-here` — **[PARTIAL]** (#5221, #4987) a This Mac model says whether it fits now (the one memory number
  against free memory and pressure, the rule `settings.local-model-refused-before-it-loads` already applies at load), and
  what would have to be unloaded for it to fit. *Test (to write, in `fichero-server/tests/unit/api/`):* with memory injected,
  never the machine's, a model under free memory reads "Yes", one over it "No" naming what to unload. **Built:** `fits_here`, `needs_bytes`, `fits_note` and `unload_to_fit` on each sized installed model from `local_inference.fit_estimate` with memory injected, tested in `fichero-server/tests/unit/api/test_activity_models_6588.py::test_an_installed_model_says_its_size_licence_and_whether_it_fits_with_memory_injected`; `ActivityModelEntry.fitsWords` reads it. **Not built:** the column in a window, and "Tight (needs 6 GB, 4 GB free)" words.
- `models.row.account-from-a-probe` — **[PARTIAL]** (#5369, #4303, #5367; `keys.status-sees-supplied-keys`,
  `runtime.status-from-the-endpoint`) a place's Account column comes from the same lookup a call uses (keys the app
  supplies included) and from a real probe; today key status ignores app-supplied keys and no Swift code reads the
  runtimes endpoint, so a row can read ready with nothing behind it. *Test (to write, in `fichero-server/tests/unit/api/`):* a
  stub probe that refuses gives "Not reachable"; an app-supplied key reads Ready; no key reads Needs key. **Built:** `POST /api/providers/{provider_type}/probe` probes a provider's account and `GET /api/providers/{provider_type}/account` reads the kept answer (`test_models_window_engine_6588.py`); a cloud or remote model row carries its place's `account` (`test_a_cloud_model_carries_its_places_account`); `places()` in `GET /api/activity/models` carries `account` (another Mac from a probe of its address, a cloud provider from `llm.get_api_key`, a cluster null), tested in `fichero-server/tests/unit/api/test_activity_models_6588.py::test_a_places_account_comes_from_a_probe_and_the_key_a_call_uses`; **Not built:** only `ActivityModelEntry.account` reads it (no view), and the probe of another Mac's address is a reachability check. **Also built:** `POST /api/providers/{type}/probe` and `GET /api/providers/{type}/account` run a real probe of a cloud provider's key (`fichero-server/src/fichero_server/workflows/provider_account.py`), keep its answer 10 minutes, and run it on adding a provider; the place's `probe` carries it, and a refused key reads Needs key; tested in `fichero-server/tests/unit/api/test_models_window_engine_6588.py`.
- `models.row.credit-and-limits` — **[PARTIAL]** (#6675, #6354) a provider that answered no credit, a key limit or a rate
  limit shows it in Account in the provider's words (redacted), with the dead mark's seconds left and the calls in flight
  of its cap; the row's button is Open provider page; the paused runs are listed under Using now with Continue.
  *Test:* `ModelsRowAccountTests.swift` (a `no-credit` failure and a dead mark render those words and that button). **Built:** each cloud place in the answer carries `calls_in_flight`, `calls_cap` and `credit` (the newest no-credit, key-refused or rate-limited failure today on one of its models: words, kind, button), tested in `test_activity_models_6588.py::test_a_cloud_place_says_its_calls_in_flight_and_the_credit_a_failure_named`. **Also built (Swift, `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsRowsSayWhatTheAnswerHasTests.swift` (written, not yet run)):** the Inspector's Credit and Calls lines from `places[].credit`, `calls_in_flight` and `calls_cap`. **Also built:** the place's `probe` carries `balance`, `limit`, `used` and `rate_limits` where the provider's API offers them (`balance` is null where no API does), tested in `test_models_window_engine_6588.py`. **Not built:** the dead mark's seconds left (the engine keeps no provider-wide mark between runs), the paused runs under Using now, the Account cell and `ModelsRowAccountTests.swift`.
- `models.engine.provider-answers` — **[OK]** (#6588) the engine's provider answers carry what the window reads, so no view guesses: the catalog entry says `takes_api_base` and `default_api_base` (Ollama, LM Studio, the local OpenAI-compatible server; the one address calls use), `price_per_mtok_in` / `price_per_mtok_out` of its default model (null when unlisted or local) and a one-line `what_it_does`; each configured provider carries `spend_usd_this_month` and `spend_usd_total` (booked per provider in the project's cloud-spend ledger, null with no project open), `needs_credit` (its last call answered 402 or named credit) and `over_limit` (a rate or quota refusal), both cleared by an answered call or a new key; the providers answer carries the open project's `cloud_allowed`; `POST /api/providers/{type}/api-key` declares its 400, 404 and 503 as `{"detail": str}`. *Test:* `fichero-server/tests/unit/api/test_providers_models_window_6588.py`. Showing these (the add sheet's address, the provider page's spend, the badge) is owned by the lines above.
- `models.row.using-now-and-last-failed` — **[PARTIAL]** (#6588, #6354) Using now lists the Activity rows in flight on this
  model or place; Last failed shows the newest `failure` on it today with its fix button; Show in Activity filters by it.
  *Test:* `ModelsRowActivityTiesTests.swift`. **Built:** `using_now` (the kinds of job running on a model) and `last_failed` (the newest failed job's row words, kind and fix button) on each model row, tested in `test_activity_models_6588.py::test_a_failure_today_and_the_work_in_flight_ride_on_the_model`. **Also built (Swift, untested view code):** the Inspector's Show in Activity button opens the Activity window, and the context menu offers Add Key…, Retry and Open provider page by `ModelsWindowModel.fixVerbs`. **Not built:** Show in Activity filtered by the model, and `ModelsRowActivityTiesTests.swift`.
- `models.row.what-unloading-gives-back` — **[PARTIAL]** (#4987, #4999) This Mac's Inspector lists each resident model with
  its memory and the one button Unload idle models, which calls `release_idle_models` and shows what was freed.
  *Test (to write, in `fichero-server/tests/unit/api/`):* the route frees the idle embedder and answers its name; a model with a
  page in flight is kept. **Built:** `POST /api/activity/models/unload-idle` calls `release_idle_models` and answers what it freed by name, tested in `fichero-server/tests/unit/api/test_activity_models_6588.py::test_unload_idle_models_frees_the_idle_and_keeps_a_model_with_a_page_in_flight`; **Also built (Swift, `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsRowsSayWhatTheAnswerHasTests.swift` (written, not yet run)):** Unload shows the names the Fichero Server freed (`ModelsWindowModel.unloadWords`). **Not built:** the Inspector's list of resident models. The route and its action `activity.unload_idle_models` are the owner's (the Mac's models are shared by every project; `owner_only`, app scope), tested in `fichero-server/tests/unit/llm/test_model_run_settings_6588.py::test_the_mac_wide_model_writes_are_the_owners`.
- `models.row.download-reports-bytes` — **[PARTIAL]** (#6592; `activity.download.says-bytes-and-time-left` owns it) a
  Downloads row says bytes done of total and the time left for every runtime.
- `models.row.unmeasured-is-dash` — **[OK]** (#6588; `activity.resources.everything-measured` owns it) what nothing
  measures is "—", never 0. *Test:* `fichero-server/tests/unit/api/test_activity_models_6588.py`.

- `models.manage.load-and-unload` — **[PARTIAL]** (#6588, owner 2026-11-19) the window loads a downloaded model into memory now
  and unloads a loaded one (one model, not only the idle ones), refused with the reason when it does not fit
  (`models.row.fits-here`); the work happens as a row in Activity. **Built:** `POST /api/activity/models/unload` and `POST /api/activity/models/load` take `{id}` (a row's id in the models answer) and act on that one model (`fichero-server/src/fichero_server/workflows/model_hold.py`; actions `models.unload_model` and `models.load_model`): Kraken's readers, the search embedder and the YOLO layout model unload; the search embedder loads; 404 for an unknown id, 409 when the model is not loaded, a page is reading with it, it is loaded already or does not fit (the row's `fits_note`), 422 where the engine holds or loads it only through its own runtime. Tested in `fichero-server/tests/unit/api/test_models_window_engine_6588.py`. The held state is each row's `loaded`. **Not built:** unloading an MLX or other served model by itself (the server stops as a whole, `release_served_models`), loading a Kraken reader or a served model ahead of a step, the window's Load button.
- `models.manage.add-a-model` — **[PARTIAL]** (#6588, #5460, #6747, owner 2026-11-19) the window adds a model: search Hugging
  Face or a provider (`models.search.is-the-finder`), then download it to the models folder (#6747), with its progress in
  Activity (`models.row.download-reports-bytes`). **Built:** a found card's Download goes through the one download path (`ModelsWindowStore.press`); adding by id or URL is `models.manage.add-by-id-or-url`. **Not built:** adding a cloud provider's model from the window's cards.
- `models.manage.delete-a-model` — **[PARTIAL]** (#6588, #6747, owner 2026-11-19) the window deletes a downloaded model's files
  (the bookmark stays), says how much disk it frees, and asks first when a recipe uses it (open question 3), with the
  deletion shown in Activity. **Built:** the engine half of asking first: `DELETE /api/local-models/{model_type}/{model_id}`
  with a library open answers 409 naming the steps of its recipe whose model is this one (`recipes.discovery.steps_using_model`,
  the whole id, never a part of one), and deletes with `?confirm=true`; tested in
  `fichero-server/tests/unit/api/test_delete_model_names_its_steps_6588.py`. **Also written, without a view test:** an installed row's Delete verb calls the route without `confirm` first, shows the 409's step words in its alert, and sends `confirm=true` only on a second yes. **Not built:** the
  disk it frees, Choose for… (open question 3's recommendation) and the row in Activity.

### B2. Run settings per model (owner 2026-11-19)

The Inspector of a local model has a Run settings section: each knob with the engine's own value shown as the default and
what the setting costs this Mac (memory from the engine's per-page figure; time per page "—" until measured). Unset is the
engine's rule; a value out of range is refused with the range, never clamped.

- `models.settings.run-knobs` — **[PARTIAL]** (#6588; built: `llm/model_run_settings.py`, `GET`/`PUT
  /api/activity/models/run-settings/{runtime}`, and Kraken reading them) for Kraken, the knobs the engine has: pages at once
  (the cap `page_fan_out` still bounds by free memory), threads a page, lines per batch (`reader_batch_size`) and device
  (auto / CPU / GPU; `FICHERO_COMPUTE_DEVICE` still wins). Not built: the Inspector section; the other local runtimes
  (MLX, spaCy, Whisper, YOLO) have no such knob in the engine yet. *Tests:*
  `fichero-server/tests/unit/llm/test_model_run_settings_6588.py`. Writing them (the `PUT` and the action `models.set_run_settings`) is the owner's, since they apply to every project and `device` overrides the owner's compute preference; reading them needs a signed-in person.
- `models.settings.run-knobs-image-size-precision` — **[GAP]** (#6588) Kraken's maximum image size and its precision
  (32-bit or 16-bit): the engine has no such knob today (`kraken_runtime.py` reads neither), so each needs the engine rule
  first, with a test that the page is scaled or the reader runs at that precision.
- `models.settings.run-knobs-default-per-mac` — **[GAP]** (#6588, runner-perf's measurements) the default each knob shows
  is the value measured best on this Mac's class (cores, memory), not only the engine's formula; the time cost beside each
  setting is that measurement. Owed until runner-perf has measured.
- `models.settings.run-knobs-cost-shown` — **[PARTIAL]** (#6588; built: the route's `cost.memory_bytes`, tested for pages
  at once) each setting shows what it asks of this Mac before it is applied; not built: the Inspector's display, and
  `seconds_per_page` (null).

### C. Places

- `models.place.every-place-listed` — **[PARTIAL]** (#6588; the owner's ruling of 2026-11-16, built in Activity's
  Where) every place work can run is listed before anything ran there: this Mac, each enabled provider, each added Mac,
  each cluster, Hugging Face Jobs. Owed here: the window's own rows and the Connect… sheet.
- `models.place.add-a-mac` — **[GAP]** (#5951, #5238; `compute/targets-and-connection.md` owns the connection) Connect… a
  Mac asks its address, probes it, labels it "your machine" (egress own-machine) and lists the models it serves.
- `models.place.add-a-cluster` — **[GAP]** (#5454, #5642; `compute/hpc-runner-acenet.md` owns the flow) Connect… a cluster is
  the existing `/api/hpc/clusters` flow (host, user, folder, allocation; Make key; Sign in; Test connection; Install image)
  as the Inspector's buttons; the row's Account is the probe's answer. Built: the routes and the HPC settings view; owed:
  the rows here and Settings' view retired.
- `models.place.hf-jobs` — **[PARTIAL]** (#5398, #5740) Hugging Face Jobs is a place row with its token's state, the image,
  the monthly cap (read-only, Settings'), its jobs running and queued with far-side state and cost. **Built:** a Hugging Face Jobs place in the answer, its account the token's state, tested in `test_activity_models_6588.py::test_hugging_face_jobs_is_a_place_with_its_tokens_state`. **Not built:** the image, the cap, the jobs and the row.
- `models.place.egress-from-the-address` — **[PARTIAL]** (#5582; `ai.where.*` A own the rule) the Egress column is worked
  out from the address, never the provider type. **Built:** each place in `GET /api/activity/models` carries `egress` (this-mac, own-machine for an address off this Mac, provider, institution for a cluster), tested in `fichero-server/tests/unit/api/test_activity_models_6588.py::test_a_places_egress_comes_from_its_address_not_its_provider_type`. **Also built (Swift, `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsRowsSayWhatTheAnswerHasTests.swift` (written, not yet run)):** `ActivityModelEntry.SetUp` decodes `egress`, and the Inspector says where the data goes. **Not built:** the column, and the provider's company and country.

Carried from `ai/where-models-run.md` §A and §G on 2026-11-18 (ids, tags, citations and issue numbers unchanged); the window is
the surface those two lines describe, `models.row.account-from-a-probe` is their engine rule.

- `ai.where.settings-lists-places` — **[GAP]** (#5454, #5367) Settings, AI, "Where models run" lists
  the places with probed state, egress class and account.
- `ai.where.place-status-is-probed` — **[BROKEN]** (#5367, #4303) a place's state in Settings is a
  probe's result; today the dot is `isLocalProvider || hasApiKey`
  (`ProvidersView+ProviderSettingsRow.swift:40`), so a stopped remote Ollama shows green.

### D. Trained models and ground truth

- `models.trained.are-rows` — **[PARTIAL]** (#5439, #5440; `compute/training-and-evaluation.md` owns the training) a model
  trained here or on a cluster is a row under This Mac › Trained here with its held-out scores, provenance and where it
  can run, and Choose for… sets it for a step; Train… on a step's row and Train a Model… on a folder's context menu open
  the same sheet, and the training's row is Activity's. **Built:** `trained` in `GET /api/activity/models` (scores, where it can run, `not_for_release`), tested in `test_activity_models_6588.py::test_a_trained_model_is_a_row_under_this_mac_with_its_ground_truth_counts`. **Also built (Swift, `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsRowsSayWhatTheAnswerHasTests.swift` (written, not yet run)):** `trained` is decoded and each model is a row under Trained here. **Not built:** Choose for… and the shared sheet.
- `models.ground-truth.counts` — **[PARTIAL]** (#5119, #5446; the mark, the rule and the sidebar's Ground Truth smart folders
  are `source/ground-truth.md`'s) a trained model's Inspector says how many ground-truth lines and pages it was trained
  on and when the set was last added to, the same count the sidebar's Ground Truth › Lines folder shows; the set itself
  stays in the project. **Built:** each trained row's `ground_truth` (pages, lines, lines checked by a person, held-out pages, from its card). **Also built (Swift, `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsRowsSayWhatTheAnswerHasTests.swift` (written, not yet run)):** the Inspector's Trained on line (`Trained.groundTruthWords`). **Not built:** when the set was last added to, and the match with the sidebar's folder count.

### E. Settings after the move

- `models.settings.keeps-preferences` — **[GAP]** (#4307, #4665) Settings › AI is one pane: Allow cloud and the images
  rule, the monthly and daily caps, the defaults per kind of work (the shared model row over the window's one list), the
  download location, and "Models and Providers…"; the providers list, the local models, the runtimes, the clusters and the
  HF token leave it. *Test:* `AISettingsAfterTheMoveTests.swift` (the pane has those controls and no provider rows).
- `models.settings.one-download-location` — **[GAP]** (#5460) one path field in Settings where models are kept; the
  window shows it read-only on This Mac's row with the space used, and Reveal in Finder opens it.
- `models.settings.deep-links-still-land` — **[GAP]** (#6354) the alert's `open-settings` with `settings.ai.providers`
  opens the window on that provider's row with the key field focused; `settings.ai.localModels` opens This Mac › Models.

### F. The model loop, per recipe step

- `models.loop.drawn-in-training` — **[GAP]** (#6588, #5941; manager default 2026-11-26, owner to confirm) the loop's rows,
  verbs and verdict below are drawn in the Training window (`ui/training-window.md`,
  `training-window.models.recipe-steps-opens-training`); this window keeps models, places and cards, and its Recipe
  steps item shows each step's model and opens that step in Training. The ids below and their tests stay.
  *Test (to write):* TrainingWindowTests.swift.
- `models.loop.steps-are-rows` — **[GAP]** (#5941, #6588) with a project open, Recipe steps lists each step of its
  recipe as a row drawn from the engine's one answer (`distill.loop.one-answer-per-step`): the step; its model and place
  now; its teacher, if one ran; its ground truth in the step's unit ("312 pages of lines corrected, 40 since the last
  training"); its newest candidate with the gate's verdict in words; and a state the person can act on ("Enough to
  train", "Training, epoch 3 of 20", "Candidate is not better: kept, not used", "Published, private"). A step that
  cannot be trained says so, with why. The window computes none of it. *Test (to write):* ModelLoopRowTests.swift
  (rows from a stub answer: each state's words; nothing shown that the answer lacks).
- `models.loop.verbs` — **[GAP]** (#5941, #5440) a step row's verbs, each the existing action and nothing new: **Run
  with a Teacher…** (the step's run on a chosen sample and a teacher, any model, step or sequence of steps, `distill.loop.teacher-any-step`, with its cost
  first); **Train…** (the one start sheet, `compute.tune.start-sheet`, with the places compared,
  `training.place.compared`); **Evaluate** (the evaluation job, `distill.eval.job`); **Use for This Step** (enabled
  only when the gate passed; otherwise the button's help says the verdict); **Publish…** (the publish sheet,
  `compute.publish.is-separate-and-asked-again`); **Show Corrections** (the step's ground truth in the library). The
  row's one button is the next of these the state allows. *Test (to write):* ModelLoopRowTests.swift (the one button per
  state; Use disabled with the verdict when the gate did not pass).
- `models.loop.verdict-in-the-inspector` — **[GAP]** (#4951, #5439) a candidate's Inspector shows it beside the step's
  current model on the same held-out pages: both scores, the pages, the noise band, speed, peak memory and cost per
  page, and the verdict in words (`distill.gate.one-rule`); a candidate that lost stays a row, marked Not Better, and
  can be deleted. *Test (to write):* ModelLoopRowTests.swift.
- `models.loop.published-state` — **[GAP]** (#5971) a trained model's row says where it is kept (In This Project, On
  This Mac, Published with the repository and Private, Gated or Public), and Not for Release where its training data
  forbids release, in which case Publish… is disabled with that reason (`compute.model.never-publishable-stays-so`).
  *Test (to write):* ModelLoopRowTests.swift.

### G. A model's run settings

- `models.run-settings.per-model` — **[PARTIAL]** (#6588, #6351, #5370) a model's Inspector has Run Settings for the place
  it runs on, showing only what its runtime has: Kraken, the largest image side, lines at once, device, threads and
  precision; YOLO, image size, pages at once, device and confidence; an MLX model, the quantised build, the largest image
  side, context and output length; a cloud model, calls at once. Each shows the measured default with its reason ("Auto:
  1,800 px on this Mac's 8 GB", from `runtime.kraken.page-shrinks-to-fit`; "Auto: GPU",
  `runtime.pytorch.device-chosen`), a changed value is kept per model per place, a value that cannot run here is refused
  in words, Reset returns to Auto, and every run records the settings it used. The engine owns the settings, their
  bounds and the defaults (one read and one audited, undoable write); the window draws what it is given. **Built (per model):** `GET /api/activity/models/run-settings?id=` and `PUT /api/activity/models/run-settings` (`{id, values}`; null resets a knob to Auto) answer and keep a model's settings per model per place, each knob with its bounds, refused with 422 in words outside them, written by the audited action `models.set_model_run_settings` (`llm/model_run_settings.py`), tested in `fichero-server/tests/unit/api/test_models_window_engine_6588.py`. **Not built (per model):** the measured Auto default per model, "every run records the settings it used", and refusing a value this Mac cannot run. **Built (Kraken):** for
  Kraken only, `GET /api/activity/models/run-settings/{runtime}` answers `defaults` (each knob's engine value on this Mac
  and its reason, `llm/model_run_settings.py` `defaults`) and `script_heights` (the line finder's network height and base
  per script, #6752, read-only, `script_heights`), tested in `fichero-server/tests/unit/llm/test_model_run_settings_6588.py`;
  the engine still sets Kraken's threads from the plan (`llm/kraken_runtime.py` `threads_each`) and YOLO's device from
  availability (`llm/yolo_runtime.py` `_device`). **Not built:** the Inspector's
  Run Settings, Kraken's largest image side and precision (`models.settings.run-knobs-image-size-precision`), the YOLO, MLX
  and cloud knobs, Reset, and the run's record of the settings it used. *Test (to write):* test_model_run_settings.py in
  fichero-server/tests/unit/api/ (the settings a Kraken, a YOLO and a cloud card offer; a refused value; Reset; the
  run's record), and ModelRunSettingsTests.swift (the rows drawn from the answer).

### H. A window only, never a pane of the main window (owner 2026-12-10)

- `models.main-window.no-models-pane` — **[GAP]** (#6588; `activity.main-window.no-pane-kind` in `activity-pane.md`; app)
  the Models window is a window only (Window menu, beside the main window and the Activity window): no pane head of a main
  window offers Models in its kind switcher, no main window mounts `ModelsPaneView`, a workspace holds no Models leaf
  (`activity-pane.md`, question 12), and nothing in a main window's sidebar or Inspector stands in for it. A main window
  reaches it only by opening it: the Window menu, Settings' link, the deep links that land on a model or a provider, and
  Activity's Models tree. Hosted today, and removed by this line (paths under `fichero/fichero/`):
  `Views/Shell/ContentView/Layout/PaneSpec.swift` (`Kind.selectableKinds` offers `models`),
  `Views/Shell/ContentView/Layout/ContentView+PaneSpecs.swift` (`modelsPane`, which mounts `ModelsPaneView()` in a main
  window's leaf), `Views/Shell/ContentView/Layout/PaneFocus.swift` (`models`),
  `Views/Shell/ContentView/ContentView+StateDisplay.swift`, `App/Menus/UndoRouting.swift` and
  `Views/Shell/WindowLayout/WorkspaceLayoutPreview.swift` (the arms that name the kind in a main window),
  `fichero-core/Sources/FicheroCore/PaneList.swift` (`PaneKind.models` as a leaf a main window's pane list may hold) and
  `Views/ModelsWindow/ModelsPaneView.swift` (what `ownWindow` switches for the pane: the bottom filter field of #3163 and
  the missing run controls). The kind stays only as what the window is built from. The work is the one issue
  "Remove the Activity and Models panes from the main window (owner ruling 2026-12-10)", filed from `_issue-actions/activity-pane.txt` when
  this lands. Acceptance: the kind menu of every pane head in a main window lists no Models; the main window's view tree
  holds no `ModelsPaneView`; the window opens from the Window menu and from Settings as before. *Test:*
  MainWindowHasNoModelsPaneTests (fichero/Tests/Unit/general/Views/Shell/, to write);
  `ModelsWindowSceneTests.swift` and `ModelsWindowLayoutTests.swift` changed to say the kind is not offered.

### I. CPU and GPU side by side (owner 2026-12-20, #8292; DRAFT until the owner rules)

The engine's side is `source/recipes-run.md`, section 17: the runner uses the device it finds, each place is measured
on a pilot, and the place is picked inside the person's cap and deadline. This section is what the window shows of
it. Empty: a place never measured says "not measured" with Measure…. Loading: while a pilot runs, its row says
"measuring, 12 of 20 pages". Error: a place that cannot be reached keeps its last figures with their date and says
why. No figure here is computed by the window; each is the engine's answer.

- `models.place.hf-jobs-cpu-and-gpu-side-by-side` — **[GAP]** (#8292; app) the Hugging Face Jobs page of the window
  lists its CPU flavours and its GPU flavours in one table, a row each: the flavour, its price an hour, and for each
  step measured there the pages an hour and the cost per 1,000 pages, with the date of the measurement. A flavour with
  no measurement says "not measured" and offers Measure…, which runs the pilot of
  `recipes-run.remote.pilot-measures-each-place`. Acceptance: with one CPU and one GPU measurement served, both rows
  show speed and cost; a third flavour shows "not measured". *Test:* HuggingFaceJobsPlacesTests
  (fichero/Tests/Unit/general/Views/ModelsWindow/, to write).
- `models.place.cluster-cpu-and-gpu-partitions` — **[GAP]** (#8292; app) a cluster's page lists its CPU partitions and
  its GPU partitions side by side with the same columns, the cores and memory a shard asks for, and the allocation's
  remaining core-hours and GPU-hours as the scheduler reported them, with the time they were read. Acceptance: a
  cluster with one CPU and one GPU partition shows two rows and the remaining core-hours; a cluster whose scheduler
  did not answer shows the last figures and their time. *Test:* ClusterPartitionsTests
  (fichero/Tests/Unit/general/Views/ModelsWindow/, to write).
- `models.place.step-where-it-runs-offers-both` — **[GAP]** (#8292, #7630; app) a step's "Where it runs" offers the CPU
  and the GPU places the step declares (`recipes-run.remote.step-declares-its-devices`), the engine's pick first with
  its one line ("CPU cluster: free under your allocation, about 3 h for 2,000 pages; GPU: $1.20, 25 min"), Change…
  for the others and Undo back to the pick. A place the step does not declare is not offered. Acceptance: for a
  Kraken read with a CPU and a GPU place measured, both are offered and the line names both; choosing the other and
  Undo restores the pick. *Test:* StepWhereItRunsTests (fichero/Tests/Unit/general/Views/ModelsWindow/, to write).
- `models.place.job-row-says-the-device` — **[GAP]** (#8292; app) a remote job's row in the window and in Activity says
  the device the runner used, in the engine's words ("on CPU, 8 cores"; "on GPU, T4"), and a run on CPU carries no
  warning. Acceptance: a finished CPU run's row says CPU and shows no failure mark. *Test:* RemoteJobRowDeviceTests
  (fichero/Tests/Unit/general/Views/ModelsWindow/, to write).

### J. A trained model's project, cards written by runs, and a provider the engine has a key for (owner 2026-12-21; DRAFT for review)

The owner's rulings of 2026-12-21, paraphrased; each line is DRAFT until reviewed. The issues are #5439, #8330 and
#8342; the brief that carried the rulings names the three together, so each line cites the three. These lines add
to `models.trained.are-rows`, `models.row.shows-what-was-measured` and `models.cards.say-who-and-what` and change
none of them. The project's side of the first line is `training-window.trained-model.shows-in-its-project-only` in
`training-window.md`.

- `models.trained.listed-with-its-project` — **[GAP]** (#5439, #8330, #8342; Fichero Server and app; owner
  2026-12-21; DRAFT) a model trained or changed in a project is listed in Models & Providers whichever project is
  open, and its row and card name the project it was made in. Models & Providers is the one place that lists the
  trained models of every project. *Test (to write):* test_trained_models_carry_their_project.py
  (fichero-server/tests/unit/training/), test_a_trained_model_is_listed_with_the_project_it_was_made_in;
  TrainedModelRowsTests, aTrainedModelIsListedWhicheverProjectIsOpenAndNamesItsProject.
- `models.cards.every-measured-run-updates-the-card` — **[GAP]** (#5439, #8330, #8342; Fichero Server and app; owner
  2026-12-21; DRAFT) every measured run updates the model's card. The card has a "Measured here" table with one row
  per language × script × material the model was measured on, and each row says: the character and word error rates
  (CER, WER), the lines and pages it rests on, the cost per page, the speed, the set it was measured on and the
  truth level of that set. A run that measured nothing adds no row. How a figure is worded stays rule 2 and rule 4
  of "How a score is shown" (`models.row.shows-what-was-measured`). *Test (to write):*
  test_model_card_measured_here.py (fichero-server/tests/unit/training/),
  test_a_measured_run_adds_or_updates_the_row_for_its_language_script_and_material; ModelCardMeasuredHereTests,
  theCardShowsOneRowPerLanguageScriptAndMaterial.
  Built so far (#8342, engine): an evaluation's per-reader result carries the project's `scope` (scripts, languages,
  hands), `seconds` and `cost_usd` per page with the cost in total and a page (null when any page could not be priced,
  0 for a reader on this Mac), and `leakage` warnings when the pages' name or dataset note names a dataset in the
  reader's training data (`training/evaluation.py` `TRAINING_DATA`, `leakage_warnings`; CATMuS and CREMMA for the
  Kraken CATMuS models). Not built: writing these into the card's table and the app's display. *Test:*
  `fichero-server/tests/unit/evaluation/test_evaluation_writes_the_card_8342.py`.
- `models.cards.script-and-language-cards` — **[GAP]** (#5439, #8330, #8342; Fichero Server and app; owner
  2026-12-21; DRAFT) beside the model cards there is a card for each script and a card for each language. Each
  says: the best readers measured here, the open models for it, the tokenizer coverage, the corpus sets, the checked
  lines ready for training, the models trained for it, and the gaps (what has no reader, no set or no measurement).
  *Test (to write):* test_script_and_language_cards.py (fichero-server/tests/unit/training/),
  test_a_script_card_lists_its_best_readers_sets_and_gaps; ScriptAndLanguageCardTests,
  aLanguageCardShowsItsSectionsAndSaysItsGaps.
- `models.cards.figures-are-written-by-runs` — **[GAP]** (#5439, #8330, #8342; Fichero Server; owner 2026-12-21;
  DRAFT) every figure on a model, script or language card is written by a run, with the run it came from; no route,
  form or file lets a figure be typed in, and the app has no field to edit one. *Test (to write):*
  test_model_card_measured_here.py, test_a_card_figure_names_the_run_that_wrote_it and
  test_no_route_accepts_a_typed_figure.
- `models.providers.engine-key-shows-connected` — **[GAP]** (#5439, #8330, #8342; Fichero Server and app; owner
  2026-12-21; DRAFT) a provider whose key Fichero Server already has is shown as connected, never "Not added": the
  provider's row and its card read the same answer a call would use (the place's `account`, built under
  `models.place.every-place-listed`), whether the key was typed in the window or came to the engine another way.
  *Test (to write):* test_a_provider_with_an_engine_key_is_connected
  (fichero-server/tests/unit/api/test_activity_models_6588.py); ProviderRowStateTests,
  aProviderTheEngineHasAKeyForReadsConnected.

## Build order

### Stage 1 — The window over the one list

#### Step 1.1 — The pane kind, the three sections, the Inspector (#6588)
- Status: the sections, the needs-you count and sort, and the one button are built as `ModelsWindowModel`; the pane kind, the split view and the Inspector are not.
- Behaviours: `models.window.is-activitys-shape`, `models.window.columns-and-verbs-are-activitys`, `models.window.needs-you-badge`
- Tests: fichero/Tests/Unit/general/Views/Activity/Pane/ActivityModelsTreeTests.swift (the tree the window grows from; new Swift tests of the layout and verbs to write beside it)
- Size: M

#### Step 1.2 — The one list grows: size, fits here, account, failures today, the GPU (#6588)
- Behaviours: `models.window.one-list`, `models.row.fits-here`, `models.row.account-from-a-probe`, `models.row.using-now-and-last-failed`
- Tests: fichero-server/tests/unit/api/test_activity_models_6588.py (extended with the new fields; the fits-here and account-probe tests to write beside it)
- Size: M

#### Step 1.3 — The places listed with a probed state, in the window not Settings (#5454, #5367)
- Status: the engine half is built (a place's Account from a probe, `test_a_places_account_comes_from_a_probe_and_the_key_a_call_uses`; a model row carries it); Settings' dot (`isLocalProvider || hasApiKey`) and the window's own rows are not changed.
- Behaviours: `ai.where.settings-lists-places`, `ai.where.place-status-is-probed`
- Tests: fichero-server/tests/unit/api/test_activity_models_6588.py (extended: a stub probe's answer is the row's Account)
- Depends on: 1.2
- Size: S

### Stage 2 — Models: search, bookmark, download, load, unload, delete

#### Step 2.1 — Installed means it loads; downloads report bytes; unload gives back (#6591, #6592)
- Behaviours: `models.row.installed-means-it-loads`, `models.row.download-reports-bytes`, `models.row.what-unloading-gives-back`
- Tests: fichero-server/tests/unit/llm/test_every_download_reports_bytes_6592.py, fichero-server/tests/unit/db/test_search_model_downloads_in_the_app.py (the unload route's test to write)
- Depends on: 1.2
- Size: M

#### Step 2.2 — Search is the finder; bookmark, not add; Usable now is what a recipe can reach (#5611, #5460)
- Behaviours: `models.search.is-the-finder`, `models.bookmark.kept-not-added`, `models.window.shows-what-a-recipe-can-reach`, `models.row.use-for-a-step`
- Tests: fichero-server/tests/unit/recipes/test_hub_discovery_quality_5594.py, fichero-server/tests/unit/recipes/test_candidates_filtered_then_ranked_4950.py (extended with the bookmark mark; the Usable-now equality test to write beside them)
- Depends on: 1.2
- Size: M

#### Step 2.3 — Providers and Models in the sidebar, search, Apple Intelligence (#6588; ui-3)
- Behaviours: `models.window.providers-and-models-in-the-sidebar`, `models.search.over-every-model`, `models.apple-intelligence.is-a-provider-and-a-model`
- Tests: fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift, fichero-server/tests/unit/api/test_activity_models_6588.py
- Depends on: 2.2
- Size: M

#### Step 2.4 — Providers' keys and switches move into the window; Settings' panes become a link (#6588; ui-4)
- Behaviours: `models.settings.window-replaces-ai-panes`
- Tests: fichero/Tests/Unit/general/Views/Settings/AISettingsPlacementTests.swift
- Status: the panes are moved and Settings links; per-provider Inspector key fields and the deep link are not built.
- Depends on: 2.3
- Size: L

#### Step 2.5 — Add a model: download, cloud, by id or URL (#6588, #5460; ui-5)
- Behaviours: `models.manage.add-by-id-or-url`, `models.manage.add-a-model`
- Tests: `test_add_model_by_id_or_url_6588.py`, `ModelsWindowAddByAddressTests.swift`
- Status: partial; the by-id route, store method and sheet are written, see `models.manage.add-by-id-or-url` for what is not built
- Depends on: 2.4
- Size: M

#### Step 2.6 — Richer cards and more of them (#6588; cards-1)
- Behaviours: `models.cards.richer-and-more`
- Tests: `test_every_card_states_its_facts_6588.py`
- Status: partial; see `models.cards.richer-and-more` for what is not built
- Depends on: 2.3
- Size: M

### Stage 3 — Places

#### Step 3.1 — Providers' credit and limits; Connect… a Mac, a cluster, HF Jobs (#6675, #5951, #5454)
- Behaviours: `models.row.credit-and-limits`, `models.place.every-place-listed`, `models.place.add-a-mac`, `models.place.add-a-cluster`, `models.place.hf-jobs`, `models.place.egress-from-the-address`
- Tests: fichero-server/tests/unit/api/test_activity_models_6588.py (extended: clusters and provider accounts in the one list; a Swift test of the Account cell's words and button to write)
- Status: the engine half is built (credit, in-flight calls, the Hugging Face Jobs place); the Swift Account cell, Connect… sheets and rows are not.
- Depends on: 1.2
- Size: L

### Stage 4 — Trained models, and Settings slimmed

#### Step 4.1 — Trained models as rows; Settings keeps preferences; deep links land (#5439, #4307)
- Behaviours: `models.trained.are-rows`, `models.ground-truth.counts`, `models.settings.keeps-preferences`, `models.settings.one-download-location`, `models.settings.deep-links-still-land`
- Tests: fichero/Tests/Unit/general/Views/RunFailureAlertTests.swift (the `open-settings` deep link lands on the window; a Swift test of the slimmed Settings pane to write)
- Status: the engine half of the trained rows and ground-truth counts is built; the slimmed Settings pane, the download-location field and the deep links are not (Swift, not written here).
- Depends on: 2.1, 3.1
- Size: M

### Stage 5 — The model loop and run settings (written 2026-11-19; after `compute/distillation.md` Stage 2, Step 2.3)

#### Step 5.1 — Recipe steps as rows with their loop state and verbs (#5941)
- Behaviours: `models.loop.steps-are-rows`, `models.loop.verbs`, `models.loop.verdict-in-the-inspector`, `models.loop.published-state`, `models.loop.drawn-in-training`
- Tests: ModelLoopRowTests.swift (not yet written)
- Depends on: 4.1
- Size: M

#### Step 5.2 — A model's run settings, owned by the engine, drawn in the Inspector (#6588)
- Behaviours: `models.run-settings.per-model`
- Tests: test_model_run_settings.py (not yet written), ModelRunSettingsTests.swift (not yet written)
- Depends on: 1.1
- Size: M

### Stage 6 — The shared layout, search in the sidebar, Settings' parts as items (owner 2026-11-27; DRAFT, after ui-3 to cards-1)

#### Step 6.1 — The finder searches the providers' model lists (#TBD)
- Behaviours: `models.sidebar.search-finds-local-and-online`
- Tests: test_find_models_searches_provider_lists, ModelsSidebarSearchTests (to write)
- Depends on: 2.5
- Size: M

#### Step 6.2 — The window in the shared container (#TBD)
- Behaviours: `models.window.is-the-shared-layout`
- Tests: ModelsWindowSharedLayoutTests (to write)
- Depends on: 2.4
- Size: M

#### Step 6.3 — Default Models, Downloads and Clusters as items; Settings keeps the link (#TBD)
- Behaviours: `models.sidebar.default-models-and-downloads-are-items`, `models.settings.clusters-leave-settings`
- Tests: fichero/Tests/Unit/general/Views/Settings/AISettingsPlacementTests.swift (extended)
- Depends on: 6.2, 3.1
- Size: M

#### Step 6.4 — Destructive verbs ask first; Esc cancels every sheet (conventions review 2026-12-10)
- Behaviours: `models.destructive.asks-first-everywhere`, `models.defaults.reset-asks-first`, `models.sheet.esc-cancels`
- Tests: ModelsDeleteAsksTests (fichero/Tests/Unit/general/Views/ModelsWindow/, to write); fichero/Tests/Unit/general/Views/Settings/AISettingsDefaultsSurfaceTests.swift, fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowAddByAddressTests.swift, fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift (extended)
- Depends on: 2.5
- Size: S

#### Step 6.5 — The Models pane leaves the main window (owner 2026-12-10; #6588)
- Behaviours: `models.main-window.no-models-pane`
- Tests: MainWindowHasNoModelsPaneTests (fichero/Tests/Unit/general/Views/Shell/, to write); fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowSceneTests.swift, fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift (changed)
- Size: S

### Stage 7 — One +, one search, the filters, Default Models as one table; measured figures and Compare (owner 2026-12-13)

Engine first. The comparison itself is built by `source/readers.md` Stage 0; Step 7.4 opens it from this window.

#### Step 7.1 — The finder takes the words typed and a scope, with no project open (#5611)
- Behaviours: `models.search.engine-takes-words-and-scope`
- Tests: test_find_models_by_words_and_scope.py (to write)
- Depends on: 6.1
- Size: M

#### Step 7.2 — One + with a −; one search field with its scope bar; Running now and Failed today as filters (#6588)
- Behaviours: `models.add.one-plus-menu`, `models.search.one-field-with-a-scope-bar`, `models.filters.running-and-failed`
- Tests: ModelsAddMenuTests, ModelsSearchScopeTests (fichero/Tests/Unit/general/Views/ModelsWindow/, to write); fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift (changed)
- Depends on: 7.1
- Size: M

#### Step 7.3 — Default Models as one table, a row per kind of work (#4307)
- Behaviours: `models.defaults.one-table`
- Tests: DefaultModelsTableTests (fichero/Tests/Unit/general/Views/Settings/, to write)
- Depends on: 6.3
- Size: S

#### Step 7.4 — What was measured on every row and card; Compare… on the selected models (#6817)
- Behaviours: `models.row.shows-what-was-measured`, `models.compare.selected-models`
- Tests: ModelMeasuredWordsTests, ModelsCompareVerbTests (fichero/Tests/Unit/general/Views/ModelsWindow/, to write)
- Lines in: `compute/training-and-evaluation.md` ("How a score is shown", rules 1, 2, 4, 6 and 8; #8124)
- Depends on: 7.2
- Size: M

#### Step 7.5 — Acceptance: find a model, add it, set a default, compare two, from the window (#6588)
- Behaviours: `models.search-and-compare.works-end-to-end`
- Tests: test_model_search_add_compare_e2e.py, ModelsWindowUITests (fichero/Tests/UI/mac/) (to write)
- Depends on: 7.3, 7.4
- Size: M

### Stage 8 — CPU and GPU side by side (owner 2026-12-20, #8292; DRAFT until the owner rules)

After Stage 9 of `source/recipes-run.md` (the runner, the pilot and the chooser), which serves every figure shown.

#### Step 8.1 — Hugging Face Jobs and a cluster: CPU and GPU rows with measured speed and cost (#8292)
- Behaviours: `models.place.hf-jobs-cpu-and-gpu-side-by-side`, `models.place.cluster-cpu-and-gpu-partitions`
- Tests: HuggingFaceJobsPlacesTests, ClusterPartitionsTests (to write)
- Size: M

#### Step 8.2 — A step's "Where it runs" offers both; the job's row says the device (#8292, #7630)
- Behaviours: `models.place.step-where-it-runs-offers-both`, `models.place.job-row-says-the-device`
- Tests: StepWhereItRunsTests, RemoteJobRowDeviceTests (to write)
- Size: M

### Stage 9 — A trained model's project, cards written by runs, a provider with a key (owner 2026-12-21; DRAFT for review)

Section J. Fichero Server first in each step, then the app.

#### Step 9.1 — A trained model is listed with its project; a provider the engine has a key for reads connected (#5439, #8330, #8342)
- Behaviours: `models.trained.listed-with-its-project`, `models.providers.engine-key-shows-connected`
- Tests: test_trained_models_carry_their_project.py (to write), test_activity_models_6588.py, TrainedModelRowsTests (to write), ProviderRowStateTests (to write)
- Size: M

#### Step 9.2 — Every measured run updates the model card; no figure is typed (#5439, #8330, #8342)
- Behaviours: `models.cards.every-measured-run-updates-the-card`, `models.cards.figures-are-written-by-runs`
- Tests: test_model_card_measured_here.py (to write), ModelCardMeasuredHereTests (to write)
- Size: M

#### Step 9.3 — Script cards and language cards (#5439, #8330, #8342)
- Behaviours: `models.cards.script-and-language-cards`
- Tests: test_script_and_language_cards.py (to write), ScriptAndLanguageCardTests (to write)
- Depends on: 9.2
- Size: M

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | the row's glyph from `loaded`/`active`/`broken`/account; the one button is the fix; needs-you first | `fichero/Tests/Unit/general/Views/ModelsWindow/` |
| Availability (Swift) | y | the window opens from Settings and from Activity's Models tree; no main window offers the pane kind (`models.main-window.no-models-pane`) | the same |
| Backend (pytest) | y | the one list's fields; "—" for the unmeasured; fits here from injected memory; account from a stub probe | `fichero-server/tests/unit/api/test_activity_models_6588.py` and the files named above |
| MCP | y | `fichero_local_models`, `fichero_providers`, `fichero_hpc_clusters` read the same facts | `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | n | — | — |
| Click-around (XCUITest, Mac) | later | choose a broken model, press Download again, the blocked rows start | — |
| iPhone / iPad | n | the window is the Mac's; the iPad shows the Mac's list read-only (later) | — |

## Accessibility identifiers

`models.window` · `models.sidebar.<item>` · `models.table` · `models.row.<id>` · `models.row.<id>.button` ·
`models.inspector` · `models.toolbar.search` · `models.toolbar.connect` · `models.toolbar.runControls` · `models.filter` ·
`models.row.<id>.bookmark`.

## UX completeness

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| `models.toolbar.search` | Search | Find models on Zenodo, HTR-United and Hugging Face; bookmark what you want to keep | `models.search` | test |
| `models.toolbar.connect` | Connect… | Connect a provider's key, a Mac or a cluster | `models.connect` | test |
| `models.row.<id>.bookmark` | Bookmark | Keep this card without downloading it | `models.bookmark` | test |
| `models.row.<id>.button` | the fix or state verb | the row's one action | `models.row.button.<verb>` | test |
| `models.inspector.unloadIdle` | Unload Idle Models | Frees the memory of models nothing is using | `models.unloadIdle` | test |

## Decisions

- 2026-11-28 owner: q.24 Does the Models window search every step's models, or only reading, for 1.0? Answer: every step: the Models window searches online for every model-running step's models in 1.0. (moved from the questions list, #8514)

## Open questions for the owner

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: the pane kind first. **Window or pane first?** Recommended: the pane kind first (Activity's own rule, `activity.window.views-are-panes`),
   with the window as that pane plus the Inspector; the Settings button opens the window. **Superseded in part 2026-12-10 (owner):** the window only; no main window shows the pane (`models.main-window.no-models-pane`).
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: it stays; the window shows it read-only. **Does the HF monthly cap stay in Settings with the cloud caps, or move with the token?** Recommended: stays (a cap is
   a preference); the window shows it read-only on the Hugging Face Jobs row.
3. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation, and "delete anyway" stays as built (#6588): offered only behind the confirmation that names the steps, beside Choose for…. **Delete a model that a step's default names?** Recommended: refuse with the step named and offer Choose for….
   Built so far (engine, #6588): the delete answers 409 naming the steps and deletes with `?confirm=true`; Choose for… is
   not built. The question stays open for the owner: whether "delete anyway" stays offered beside Choose for….
4. **The window's name (UX review 2026-12-10).** The code says "Models & Providers", this spec's title "Models and Providers", its
   file name models-and-compute, and the owner's request of 2026-12-10 "Models & Providers". Recommended: **Models &
   Providers**, used in the window's title, the Window menu, the Settings link and this spec, renamed in one commit.
5. **Ruled** (owner 2026-12-13): the recommendation, all of it. The lines are `models.add.one-plus-menu`,
   `models.search.one-field-with-a-scope-bar` and `models.filters.running-and-failed` (section A6, Steps 7.1 and 7.2).
   **One Add control and one search (UX review 2026-12-10).** Today: Search Online and Add by id or URL… in the toolbar, Add
   a Cluster… in the sidebar's list, Add Provider at its foot, and no way to remove a provider. Recommended: one + pop-up
   (Provider…, Model by ID or URL…, Cluster…, Another Mac…) with a − for the selected provider or cluster, and A4's one
   search field with a scope bar (This Mac, My Providers, Online); Work's Running now and Failed today become filters over
   the table.
6. **Ruled** (owner 2026-12-13): the recommendation: one table, a row per kind of work. The line is
   `models.defaults.one-table` (section A6, Step 7.3). **Default Models as one table (UX review 2026-12-10).** Today ten groups, each a provider pop-up and a model pop-up.
   Recommended: one table, a row per kind of work (kind, model, where), the model chosen from one pop-up grouped by
   provider.
7. **Search with no project open (2026-12-13).** Today the online search needs a project's languages. Recommended
   (written into `models.search.engine-takes-words-and-scope`): it runs on the typed words alone, and a project
   open in front only narrows it; the scope bar says which project when one does.
8. **Compare from this window, with which pages? (2026-12-13).** Recommended (written into
   `models.compare.selected-models`): the front project's sample pages, through the one comparison; the window
   never compares on pages of its own.
9. **Ruled** (owner 2026-12-09): Allow cloud and the cloud spending caps live in the window, as a native section of the
   Defaults page, shown read-only on each cloud provider's page; Settings › AI keeps only the link "Open Models &
   Cluster…". This replaces the lines above that keep them in Settings (`models.settings.keeps-preferences`,
   question 2); those lines change when the section is built, and until then it is pending.
10. **Ruled** (owner 2026-12-09): the Shared Fichero Projects section is built now, with the rest of its stage, and its
    window milestone is pulled forward beside tier 1 on the owner-polish lane (the retired build order, `models-and-compute-window`).
