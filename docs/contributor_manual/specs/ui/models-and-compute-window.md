# UI — The Models & Cluster window — Design Spec (#6694)

> Named Models & Cluster by the owner (2026-11-19; it was Models and Compute). The file name and the `models.*` ids stay.

> Milestone: models-and-compute-window
> Manual: TBD — a "Models & Cluster" section: what the window shows (every model and every place it can run, what is
> installed and loaded, what each costs, what is running on it now), what you can do there (find, bookmark, download,
> unload, delete, add a provider and its key, add a cluster, connect a Mac), and what stays in Settings.
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-12-09 — one spec in the template; the owner approves.**
> Rewritten on 2026-12-09 from the code on the window's branch (the tags below say what that code does, not what the
> earlier text hoped) and from the owner's rulings of 2026-11-18 to 2026-12-09. It is the ONE spec of this window: the
> provider lines that sat in `windows-models-recipes-training.md` are here, and the ids this pass retired are listed
> under "Retired ids". A COMPANION of `ui/activity-pane.md` (the house style: sidebar, one table, Inspector, the one verb
> list), `ai/where-models-run.md` (which model and place a step chooses), `compute/runner-reliability.md` (what a row
> says when its work fails) and `ai/ai-settings.md` (the Settings › AI surface this window replaces).
>
> **Owns / Does not own.** This spec OWNS the Models & Cluster window: its sidebar, every model, provider, cluster and
> shared Mac as a row with its state and account, their pages, the verbs on them, what leaves Settings, each model's run
> settings, and the window's rows for the model loop. It does NOT own: the Activity rows and the one job model
> (`ui/activity-pane.md`); how a failure is classified, paused or alerted (`compute/runner-reliability.md`); which model
> and place a step chooses, egress and the caps (`ai/where-models-run.md`, `ai/cloud-permission-and-spend.md`); how a
> cluster connects and runs (`compute/hpc-runner-acenet.md`, `compute/targets-and-connection.md`); the loop itself
> (`compute/distillation.md`); the layout three windows share (`windows-models-recipes-training.md`).
> Tags: **[OK]** built and tested · **[PARTIAL]** exists in part · **[GAP]** designed, not built · **[BROKEN]** built and
> wrong. Every line that is not [OK] cites an issue and sits in exactly one Build order step.

## Intent (the design)

A person opens one window and sees everything that can do work for them and how it is: every model, grouped by where it
runs (this Mac, another Mac sharing its Fichero Projects, a cloud provider, a cluster), whether it is downloaded, loaded
in memory, broken or missing; every provider and place with its account (a key, credit, limits, reachable or not); this
Mac's memory and which models fit; what is using each model now and what failed on it. They act there: search, bookmark,
download, unload, delete, use a model for a step, add a provider and its key, add a cluster, connect a Mac.

Five rules shape it (the owner's, 2026-11-18 to 2026-12-09, paraphrased):

1. **The sidebar is grouped by where a model runs.** Models (All Models, Usable now, Bookmarked, Found), Local, Shared
   Fichero Projects, Cloud, Clusters (one row per cluster, Hugging Face Jobs, Add a Cluster…), then Setup and Work. Add
   Provider sits at the sidebar's foot.
2. **A cluster runs a whole recipe; a cloud provider answers one call.** A cluster row is sent the whole recipe, runs
   every step there and sends the results back. A cloud provider answers one inference call for a step that runs on this
   Mac. So Hugging Face's per-call service is a Cloud row and Hugging Face Jobs is a Clusters row.
3. **Native pages only, and one home for a key.** A provider is a sidebar row with its own page, and there is one
   find-and-add page. The window draws no view written for Settings. A key is entered in one place, the provider's page;
   a second path to the same thing (the old providers view in Settings) is a [BROKEN] line with a step that removes it.
4. **The words on screen say "Fichero Server".** No string a person reads says "engine" or "Backend". Code, routes and
   logs keep their names.
5. **The Fichero Server decides; the app draws.** What a row says (state, account, fits here, cost, usable or not) is
   the generated client's answer. The app holds no second rule for it.

Models are found by search and bookmarked, never "added" (owner 2026-11-18): the window's search is the recipe finder's
one job (`find-models`), a found card is bookmarked or downloaded, and Usable now is exactly the set of cards
`GET /api/recipes/candidates` would give a step this minute.

It lives beside Activity and shares its bones: a `NavigationSplitView` (the sidebar, one table or one page, the
Inspector), Activity's run controls in the toolbar, Activity's verb pattern. The spine is the Fichero Server's one list,
`GET /api/activity/models` (`workflows/activity_models.py`). The code is `fichero/fichero/Views/ModelsWindow/`
(`ModelsWindowModel.swift` the pure rules, `ModelsPaneView.swift` the split view, `ModelsTreeView.swift` the table,
`ModelsProviderRules.swift` and the provider pages, `ModelsClusterSection.swift` and `ModelsClusterPage.swift`) and
`fichero/fichero/Models/ModelsWindow/ModelsWindowStore.swift`.

## Prior art / best practices (don't invent from scratch)

- **Xcode › Settings › Components**: one table of downloadable things with size, installed state, Download and Delete
  per row. The closest Apple precedent.
- **Ollama, LM Studio, Hugging Face's cache tool (`hf cache`)**: a model list with downloaded, loaded, size on disk and
  Unload/Delete; LM Studio shows whether a model fits in memory. We adopt the loaded/downloaded distinction and "fits
  here".
- **Activity Monitor**: the Memory tab's pressure and "used of total" are This Mac's line.
- **Slurm's `squeue`/`sacct` and the Alliance's CCDB**: a cluster has an allocation, a queue and a key. We show those
  three facts, not Slurm's columns.
- **Mail and Finder's sidebars**: sections by where a thing lives, a footer button that adds one (Mail's Add Account).
- **What we do differently.** No toggles for how models run beyond each model's Run Settings: the Fichero Server
  measures and decides. Providers are not a preferences form: each is a row with a state.

## What leaves Settings, what stays

| Was in Settings › AI (`ai/ai-settings.md`) | Home now | State |
|---|---|---|
| The providers list, each provider's key, switch, base URL and models (`ProvidersView`) | the window: a row per provider under Local or Cloud, its own page | the page is built; the old view is still drawn in Settings (`models.providers.settings-links-here`, [BROKEN]) |
| Local models and their downloads, disk used, the models folder | the window: Setup › Downloads, and each local runtime's page | Downloads still draws the old Settings view (`models.window.native-pages-only`, [BROKEN]) |
| The defaults per kind of work | the window: Setup › Defaults | the same |
| The HPC clusters view, "Where models run" | the window: Clusters, a row and a page per cluster | built in part (`models.settings.clusters-leave-settings`) |
| Hugging Face: the token, the Jobs target | the token on Hugging Face's provider page (Cloud); Hugging Face Jobs a row under Clusters | built in part (`models.place.hf-jobs`) |
| Trained models and their scores | the window: rows under Local | not drawn yet (`models.trained.are-rows`) |
| Allow cloud AI services, the monthly and daily caps (`CloudCapsSection`) | **open question 1** | today they are drawn on the window's Defaults page |
| Run Automatically, the speed control | Settings (Activity's) | unchanged |

Settings › AI, after the move, is a link "Open Models & Cluster…" and whatever open question 1 leaves there.

## The window

### Sidebar

This Mac's line sits at the top (not a section): "Mac memory 11.8 of 16.0 GB used · Mac load: busy · Apple M1 Pro", and
"Fichero: 1.2 GB" for what the app, the Fichero Server and their child processes hold. Then, in this order:

| Section | Rows | Footer |
|---|---|---|
| Models | All Models, Usable now, Bookmarked, Found | — |
| Local | this Mac's place row, then each local runtime and built-in as a provider row (Apple Intelligence, Apple Vision, Kraken, MLX, spaCy, Whisper, Ollama, LM Studio) | "Runs on this Mac. Nothing leaves it." |
| Shared Fichero Projects | each other Mac whose Fichero Server shares with this one; one short line when there are none | "Another Mac's Fichero Server runs the step and sends the answer back." |
| Cloud | each cloud provider (OpenAI, Anthropic, OpenRouter, Google, Hugging Face's per-call service and the like) | "Answers one call at a time for a step run on this Mac." |
| Clusters | one row per cluster set up (ACENET's clusters), Hugging Face Jobs, Add a Cluster… | "Runs a whole recipe there and sends the results back." |
| Setup | Defaults, Downloads | — |
| Work | Running now, Failed today | — |

At the sidebar's foot: **Add Provider**. A provider goes under Local or Cloud by the catalog's own local flag.

### Detail

A group (All Models, a place, a provider's models) shows the one table: a tree with a disclosure row per provider or
runtime and its models under it, in the columns Name, Where, Size, Memory and Fits (the header's menu shows and hides
them). One thing shows its page: a provider's page (state, where it runs, the key, its models, a local runtime's own
controls), the find-and-add page, a cluster's page, Hugging Face Jobs' page, Defaults, Downloads. Usable now, Bookmarked
and Found show the finder's cards.

### Inspector

The selected row's facts: for a model, its runtime, size, memory, fits here with its note, licence, account, what is
using it now, today's pages and calls, its newest failure, where it runs and its cost; for This Mac, its memory and what
unloading would give back; for a local model, Run Settings.

### Toolbar and verbs

The toolbar leads with Activity's run controls and ends with the search field, Search Online and Add by id or URL…. One
verb list, in the context menu and as the row's one button: Bookmark / Remove Bookmark, Download, Download Again, Load,
Unload, Delete, Use for… (a step of the open project's recipe), Show in Activity, Open Provider Page. The row's one
button is the fix of its newest failure when it has one, else its state verb.

## What the person sees

- **Where it opens.** Window › Models & Cluster (the `Window` scene `models-cluster`); the "Open Models & Cluster…" link
  in Settings › AI; as a pane in a main window (`PaneKind.models`); an alert's fix button, on the row it names.
- **Empty.** A section with nothing in it says what would fill it: Shared Fichero Projects says no Mac is sharing with
  this one; a search that finds no provider says "No provider matches" with the words searched; an empty list says
  "Nothing here"; Downloads, when empty, says so in one line.
- **Loading.** The sidebar draws from one read. Rows filter as the person types; "Searching online…" stands until the
  finder's job answers; a provider row says "Checking…" until its state is known.
- **Error.** When the providers cannot be read, the sidebar's failure line gives the reason in full, selectable, with a
  tooltip. A provider whose state could not be read shows an error badge and says why on its page. A refusal from the
  Fichero Server is shown in its own words.
- **Acceptance.** Search "anthropic": it lists under Available when not added; its page opens in the detail pane with
  the key field; pasting a key and pressing Return moves it to Added, "Key saved", under Cloud. With Kraken installed, a
  bookmarked Hugging Face reader not downloaded and OpenRouter without credit, Usable now lists Kraken's cards and no
  OpenRouter card. Hugging Face Jobs is listed under Clusters, never under Cloud. Settings › AI shows no key field.

## Behaviours

### A. The window and its sidebar

- `models.window.is-activitys-shape` — **[OK]** (#6588, #4307; app) the window is a `Window` scene "Models & Cluster"
  (id `models-cluster`) and a pane kind (`PaneKind.models`): a `NavigationSplitView` with the sidebar, one table or one
  page, and the Inspector, which follows the selection; the toolbar leads with Activity's run controls; it reads the one
  list through the store Activity's Models tree shares. *Tests:*
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowSceneTests.swift::opensByID`, `::paneKind`,
  `::inspectorFollowsTheSelection`, `::sharedStore`.
- `models.window.providers-and-models-in-the-sidebar` — **[OK]** (#6588; app; rule 1) the sidebar's sections are, in
  order, Models (All Models, Usable now, Bookmarked, Found), Local, Shared Fichero Projects, Cloud, Clusters (a row per
  cluster, Hugging Face Jobs, Add a Cluster…), Setup (Defaults, Downloads) and Work (Running now, Failed today), under
  This Mac's line; Local, Shared and Cloud each open with their place's row; a provider is a row under Local or Cloud by
  the catalog's local flag; Add Provider is at the sidebar's foot. *Tests:*
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift::sections`, `::placesOrder`,
  `::providersSection`, `::allModelsAndProviderRows`;
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsProvidersSidebarTests.swift::providersSplitIntoLocalAndCloudByTheCatalogsFlag`;
  `fichero/Tests/Unit/general/Views/Settings/AISettingsPlacementTests.swift::setupRows`, `::clusterRow`.
- `models.place.cluster-runs-a-recipe-cloud-answers-a-call` — **[OK]** (#6588; app; rule 2) Local, Shared Fichero
  Projects, Cloud and Clusters each carry a one-line footer saying how work runs there: a cloud provider answers one
  call at a time for a step run on this Mac; a cluster is sent the whole recipe and sends the results back. Hugging Face
  Jobs is a row under Clusters with its own page, and Hugging Face's per-call service is a provider under Cloud. *Tests:*
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift::sectionHints`,
  `::huggingFaceJobsIsACluster`.
- `models.window.list-is-a-tree` — **[OK]** (#6588; app) the list of a place, a provider, All Models and Usable now is a
  tree like Finder's list view: one disclosure row per provider or runtime with the totals the Fichero Server measured
  (or a dash), its models under it; every group starts open and each sidebar row remembers its closed groups while the
  window is open. *Tests:* `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsProviderTreeTests.swift::groups`,
  `::totals`, `::expansion`.
- `models.window.this-mac-line` — **[PARTIAL]** (#7343, #6588; app) This Mac's line at the top of the sidebar says what
  each number is: the whole Mac's memory used of total, its load as a word (idle, light, busy, very busy) from the
  one-minute load as a share of every core, never above 100, and the processor; a second line, "Fichero", is what the
  app, the Fichero Server and their child processes hold; its help says which figure is the Mac's and which is
  Fichero's. *Built:* the line, the words and `this_mac.fichero_bytes`. *Not settled:* the server test that a child
  process is counted in Fichero's share failed three runs of three on the reviewer's Mac on 2026-12-09 (the figure was
  the same with and without the child), so either the count or the test is wrong. *Tests:*
  `fichero/Tests/Unit/general/Views/Activity/Pane/ActivityResourcesMeasuredTests.swift::macWordsAreHonest`,
  `fichero-server/tests/unit/api/test_activity_models_6588.py::test_this_macs_load_is_capped_at_all_cores_and_fichero_share_is_measured`.
- `models.window.one-list` — **[PARTIAL]** (#7342, #6588; app) the window draws every field of the one answer,
  `GET /api/activity/models`: per model its size, memory, fits here with its note, licence, account, what is using it,
  today's pages and calls and its newest failure; per place its egress, credit and calls in flight of its cap; the
  trained models. *Built:* the model fields, in the table and the Inspector (`ModelsWindowModel.inspectorLines`), and the
  GPU on This Mac's line. *Not built:* the app decodes none of a place's `egress`, `credit`, `calls_in_flight` and
  `calls_cap`, nor `trained`. *Tests:*
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift::inspectorLines`,
  `fichero-server/tests/unit/api/test_activity_models_6588.py::test_the_route_answers_the_new_columns`. *Tests owed:* the
  place fields decoded from a captured answer.
- `models.window.columns-and-verbs-are-activitys` — **[PARTIAL]** (#7341, #6588; app) the column menu, the kept widths,
  the verb pattern (one row button, the fix or the state verb; the rest in the context menu) and the Mail rule for
  several rows are Activity's (`activity.pane.columns-from-the-header`, `activity.pane.fix-button-has-words`). *Built:*
  the header's menu over Where, Size, Memory and Fits with kept columns; Unload and Delete over the selection by the Mail
  rule, Delete of several asking once. *Not built:* the row's one button is a tested rule (`ModelsWindowModel.button`)
  that no view draws, so the fix verbs (Download Again, Add Key…, Open Provider Page) cannot be reached from a row.
  *Tests:* `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift::columns`, `::button`,
  `::verbsOverSeveralRows`.
- `models.window.needs-you-badge` — **[PARTIAL]** (#7342, #6588; app) each sidebar item is badged with its rows needing
  the person (broken, no credit, needs a key, not reachable), and those rows sort first. *Built:* the count, the sort and
  the badge on each sidebar item. *Not built:* a no-credit row is never counted, since the app does not read a place's
  credit. *Tests:* `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift::badge`,
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowSceneTests.swift::needsYouSortsFirst`.
- `models.window.says-fichero-server` — **[BROKEN]** (#7341, #7340; app; rule 4) every string a person reads in the
  window says "Fichero Server"; none says "engine" or "Backend". Today six do: "The engine could not add this model"
  (`ModelsWindowModel.swift`), "The engine would not delete…" (`ModelsWindowStore.swift`), four in
  `HpcSignInService.swift` ("Could not reach the engine…", "The engine refused…"), and "Backend not connected" on the
  Defaults and Downloads pages. *Tests owed:* a source test that no string literal under `Views/ModelsWindow`,
  `Models/ModelsWindow` and the cluster sign-in service holds either word.
- `models.window.native-pages-only` — **[BROKEN]** (#6747, #6588; app; rule 3) every page of the window is its own
  native view; none is a view written for Settings. Today Setup › Defaults draws `AISettingsView` (with the cloud caps
  section inside it), Setup › Downloads draws `LocalModelsSettingsView`, and a local runtime's provider page embeds
  `LocalRuntimeModelsView`. The only test, `theWindowEmbedsNoSettingsForm`, checks that no sidebar item is named
  `aiSettings` and so passes while the views are embedded. *Tests owed:* a source test that no file under
  `Views/ModelsWindow` constructs a type declared under `Views/Settings`.
- `models.window.server-decides-app-draws` — **[PARTIAL]** (#4964, #6588; Fichero Server, then app; rule 5) what a row
  says is the Fichero Server's answer through the generated client; the app holds no second rule and reads no second
  list. *Built:* the model rows, fits here, account, Usable now (the candidates route's own set) and the Local or Cloud
  split (the catalog's flag) are the server's. *Not built:* the provider catalog and the clusters list are read by the
  app beside the one answer instead of being folded into it; a provider row's state is assembled in the app from
  `enabled` and `hasApiKey` with its error always empty (`ModelsProvidersStore.rows`); which local runtime has controls
  on its page is an app-side list (`ModelsProviderRules.runtimeControls`). *Tests:*
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowCandidatesAnswerTests.swift::usableNowEqualsTheRoutesUsableSet`.
  *Tests owed:* the providers answer carries each provider's state in words and its controls; the rows are drawn from it.
- `models.window.is-the-shared-layout` — **[GAP]** (#7353, #6052; app) the window is drawn in the three-column container
  the Recipes and Training windows share (`windows.pattern.three-columns`): a group in the sidebar shows its table, one
  model, provider or cluster shows its page, and the Inspector follows the detail's selection. *Built in part, outside
  the container:* the sidebar-to-detail rule `ModelsWindowModel.detail(for:)`. *Tests owed:* ModelsWindowSharedLayoutTests,
  aProviderItemShowsItsPageAndAGroupItsTable.

### B. Finding a model: search, bookmark, what a recipe can reach

- `models.search.is-the-finder` — **[OK]** (#5611, #5612, #5970; app) the window's Search Online IS the recipe finder's
  job: the `find-models` job on the search lane (`recipes/discovery.py`: Zenodo's Kraken repository, HTR-United, Hugging
  Face), its results kept in the model store's `discovery/` folder and served as cards by `GET /api/recipes/candidates`;
  one search, one kept result, one card shape, no second catalogue. The results list under Found. *Tests:*
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowCandidatesAnswerTests.swift::theSearchIsTheFinder`.
- `models.window.shows-what-a-recipe-can-reach` — **[OK]** (#6588, #5976, #5974; app) Usable now is exactly the set of
  cards Set Up could give a step this minute (`GET /api/recipes/candidates`, filtered to `runs_here` true or a reachable
  `runs_on` with a key and credit); a card that cannot run says why in the finder's own words ("No runtime in this
  build", "Needs a key at <Provider>", "Too big for this Mac") under Found or Bookmarked, never under Usable now.
  *Tests:*
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowCandidatesAnswerTests.swift::usableNowEqualsTheRoutesUsableSet`,
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelCandidateRulesTests.swift::acceptanceLists`.
- `models.row.use-for-a-step` — **[OK]** (#5611, #5612; app) Use for… on a usable card offers the open project's steps
  that take its kind and sets it as that step's model through `POST /api/recipes/candidates/use`, the route Set Up
  calls; the Start plan shows it at once. *Tests:*
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelCandidateRulesTests.swift::useForSteps`.
- `models.bookmark.kept-not-added` — **[PARTIAL]** (#7349, #5460; app) a found card is BOOKMARKED, never "added":
  Bookmark keeps the card in the one kept list without downloading it, so it outlives a search that no longer finds it;
  Download fetches it; Remove Bookmark lets it go when it is not downloaded and no step uses it; a card a step uses
  refuses, naming the step. *Built:* the Fichero Server's half (`discovery.bookmark`, the routes `POST` and `DELETE
  /api/recipes/candidates/bookmark`, `bookmarked` on each card), the app's rules for a card's list, one verb and words,
  the bookmark glyph, and each verb through `ModelsWindowStore`. *Not built:* a test that the store's verbs call the
  routes and show a refusal in the server's words. *Tests:*
  `fichero-server/tests/unit/recipes/test_bookmark_kept_not_added_5460.py`,
  `fichero-server/tests/unit/recipes/test_bookmark_route_5460.py`,
  `fichero-server/tests/unit/recipes/test_candidates_say_bookmarked_6588.py`,
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelCandidateRulesTests.swift::verbs`, `::lists`.
- `models.search.over-every-model` — **[PARTIAL]** (#1200, #6588; app) the window's search field filters the list shown
  by name, provider, place or licence, every word needed, ignoring case and accents; Search Online reaches further
  through the one `find-models` job. In the window the field is the toolbar's search; the pane in a main window keeps
  its bottom field. *Not built:* the cloud providers' model lists are not searched. *Tests:*
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift::searchOverTheList`.
- `models.sidebar.search-finds-local-and-online` — **[GAP]** (#1200, #5611; Fichero Server, then app) one search finds
  models on this Mac, in the model lists of the providers that have a key, and on Hugging Face and the finder's other
  sources, through the one `find-models` job; the results are grouped On This Mac, by provider, and Hugging Face, each
  with the finder's words for whether it can run here. A source that did not answer is named; the others still list.
  *Tests owed:* a pytest that a stub provider's list is searched and grouped and a refusing provider is named;
  ModelsSidebarSearchTests, resultsAreGroupedByWhereTheyAre.
- `models.apple-intelligence.is-a-provider-and-a-model` — **[OK]** (#6588) on a Mac where the Fichero Server can run
  Apple Intelligence, the models answer lists a This Mac row "Foundation Models" under the provider "Apple Intelligence";
  where it cannot, no row. *Tests:*
  `fichero-server/tests/unit/api/test_activity_models_6588.py::test_apple_intelligence_is_a_provider_and_a_model_on_a_mac_that_has_it`.
- `models.cards.richer-and-more` — **[PARTIAL]** (#7350, #6751; Fichero Server, then app) a card says what the model
  does, its size, where it runs, its cost and links to its own page, and the catalogue covers more models, Apple
  Intelligence's included. *Built:* every seed card states its facts or says why not (`recipes/seed/cards.yaml`, `Card`
  carries `cost` and `source_url`); the Inspector's Runs on and Cost lines. *Not built:* the finder's `ModelCandidate`
  carries neither `cost` nor `source_url`, so the window shows no price (Cost reads "—" off this Mac); the cloud
  providers' current vision models as cards with prices. *Tests:*
  `fichero-server/tests/unit/recipes/test_every_card_states_its_facts_6588.py`,
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift::inspectorSaysRunsOnAndCost`.

### C. Providers: rows, pages, one find-and-add page, one home for a key

- `models.providers.in-sidebar` — **[PARTIAL]** (#6690, #6588; app) every provider is its own row in the section for
  where it runs, with its state in words and a mark: "Key saved", "Needs a key", "Off", "Checking…" until its state is
  known, or an error badge. No tabs. *Built:* the rows from the catalog with each state in words; the failure line when
  the providers cannot be read; the Fichero Server's real catalog and provider answers decode and become rows. *Not
  built:* the error badge never appears (the rows' error is always empty) and "Checking…" is not drawn. *Tests:*
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsProvidersSidebarTests.swift::everyProviderIsARowWithItsState`,
  `::anErrorBeatsEveryOtherState`,
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsProvidersEngineAnswersTests.swift::everyCatalogProviderIsARowAndTheAddedOnesAreMarked`,
  `::anAddedOpenRouterIsARowWithItsState`.
- `models.providers.find` — **[OK]** (#6588; app) the find-and-add page's search finds providers, those not added yet
  included (the Fichero Server's catalog), in two groups, Added and Available; a search that finds none says what was
  searched. *Tests:*
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsProvidersSidebarTests.swift::searchFindsAvailableProvidersGroupedAddedAndAvailable`,
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsProvidersEngineAnswersTests.swift::aNotAddedOpenRouterIsFoundBySearchAsAvailable`.
- `models.providers.add-button-at-sidebar-foot` — **[OK]** (#6588; app) the sidebar has an "Add Provider" button at its
  foot (a plus with its label). It opens the find-and-add page in the detail pane, never a sheet. *Tests:*
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsProvidersSidebarTests.swift::theFootButtonOpensTheAddPage`,
  `::theFootButtonHasItsWords`.
- `models.providers.add` — **[PARTIAL]** (#6690, #6588; app) picking an available provider opens its add page in the
  detail pane: what the provider is, what it costs, what it reads, then the key on the same page, saved to the Keychain
  and tested; a provider that needs no key shows Add only; a local server (Ollama, LM Studio) asks its address. *Built:*
  `ModelsProviderAddPage` and its words. *Not built:* the server address for Ollama and LM Studio. *Tests:*
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsProvidersSidebarTests.swift::theAddPageSaysWhatItIsWhatItCostsAndWhatItReads`,
  `::aCloudProviderNeedsAKeyTypedBeforeSave`, `::aLocalOrBuiltinProviderAddsWithNoKey`.
- `models.providers.detail` — **[PARTIAL]** (#6690, #7331; app) a provider's page is native SwiftUI: its state, where
  it runs, the key (saved on Return or on leaving the field, replace, remove, test, the Fichero Server's reason shown),
  its switch, its address when it has one, its models, and its spend. *Built:* the page with state, where it runs, the
  key and the models. *Not built:* the switch ("Off" is shown and cannot be changed), the address, spend. *Tests:*
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsProvidersSidebarTests.swift::aProviderWithoutAKeyOffersSaveOnly`,
  `::aProviderWithAKeyOffersReplaceRemoveAndTest`, `::aProviderThatTakesNoKeyOffersNone`, `::whereItRunsIsInWords`.
- `models.providers.key-entry-never-relayouts` — **[OK]** (#7337, #6447, #5628; app) a key can be typed, pasted, saved
  and tested on a provider's page without the window laying out forever (AppKit's "too many Update Constraints passes"
  abort): the page has a width of its own, never its content's, and long status and error text wraps. *Tests:*
  `fichero/Tests/Unit/general/Views/Settings/ProviderDetailSplitLayoutTests.swift::testTheModelsWindowProviderPageLaysOutRepeatedlyWithLongContent`.
- `models.providers.settings-links-here` — **[BROKEN]** (#4307, #6588; app; rule 3) a key has one home, the provider's
  page in the window; Settings › AI holds the link "Open Models & Cluster…" and no provider list. Today Settings still
  draws `ProvidersView` under the link when the build tier's gate is on, with `ProviderDetailView` and
  `ProviderSettingsRow` behind it, so a key can be entered in two places. The step deletes the three and the gate with
  them, once the provider pages carry every control the old view had. *Built:* the link, and Settings without tabs.
  *Tests:* `fichero/Tests/Unit/general/Views/Settings/AISettingsPlacementTests.swift::settingsKeepsTheLink`. *Tests
  owed:* a source test that `ProvidersView` is gone and no key field is reachable from Settings.
- `ai.where.place-status-is-probed` — **[BROKEN]** (#4964, #5367, #4303; Fichero Server, then app) a provider's or
  place's state is a probe's result from the Fichero Server, never worked out from "is local or has a key". Today the
  old Settings row's dot is `isLocalProvider || hasApiKey` (`ProvidersView+ProviderSettingsRow.swift`), so a stopped
  remote Ollama shows green; in the window the rule that reads a place's probed account exists
  (`ModelsWindowModel.placeStatus`) and no view calls it. *Tests:*
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift::placeStatusIsProbed`,
  `fichero-server/tests/unit/api/test_activity_models_6588.py::test_a_places_account_comes_from_a_probe_and_the_key_a_call_uses`.

### D. What a row says

- `models.row.installed-means-it-loads` — **[PARTIAL]** (#7341, #6591; app; `activity.download.installed-means-it-loads`
  owns the server's half, built) a model reads installed only after a load check; one that will not load reads broken,
  a red X with Download Again, and the work blocked under it is listed in Using now. *Not built:* the red X and Download
  Again in this window.
- `models.row.loaded-and-active` — **[PARTIAL]** (#7341, #6588; app) a model's mark is filled when it is in memory and
  hollow when not, with a green dot while a page or call is in flight, and its memory beside it. *Built:* in Activity's
  Models tree, and the answer's `loaded` and `active`. *Not built:* this window's tree draws neither the mark nor the
  dot. *Tests:* `fichero-server/tests/unit/api/test_activity_models_6588.py::test_each_model_is_placed_loaded_active_and_measured`,
  `fichero/Tests/Unit/general/Views/Activity/Pane/ActivityModelsTreeTests.swift`.
- `models.row.fits-here` — **[PARTIAL]** (#7343, #4987) a model on this Mac says whether it fits now and what would
  have to be unloaded for it to fit: "Yes", "Tight (needs 6 GB, 4 GB free)" or "No". *Built:* `fits_here`, `needs_bytes`,
  `fits_note` and `unload_to_fit` with memory injected; the Fits column and the Inspector's note. *Not built:* the
  "Tight" words. *Tests:*
  `fichero-server/tests/unit/api/test_activity_models_6588.py::test_an_installed_model_says_its_size_licence_and_whether_it_fits_with_memory_injected`.
- `models.row.account-from-a-probe` — **[PARTIAL]** (#7342, #5369) a place's Account comes from the same key lookup a
  call uses (keys the app supplies included) and from a real probe: Ready, Needs key, Not reachable. *Built:* `account`
  on each place and each cloud or remote model row; the Inspector's Account line. *Not built:* the probe is a
  reachability check of the address, not a model-list request. *Tests:*
  `fichero-server/tests/unit/api/test_activity_models_6588.py::test_a_cloud_model_carries_its_places_account`.
- `models.row.credit-and-limits` — **[PARTIAL]** (#7342, #6354) a provider that answered no credit, a key limit or a
  rate limit shows it in Account in the provider's words (redacted), with the calls in flight of its cap; the row's
  button is Open Provider Page. *Built:* each cloud place carries `calls_in_flight`, `calls_cap` and `credit`. *Not
  built:* the app does not decode them; no Account words, no button. *Tests:*
  `fichero-server/tests/unit/api/test_activity_models_6588.py::test_a_cloud_place_says_its_calls_in_flight_and_the_credit_a_failure_named`.
  *Tests owed:* ModelsRowAccountTests.
- `models.row.using-now-and-last-failed` — **[PARTIAL]** (#7341, #6354; app) Using now lists the work in flight on a
  model or place; Last failed shows its newest failure today with its fix button; Show in Activity filters Activity by
  it. *Built:* `using_now` and `last_failed` on each model row; the Inspector's two lines. *Not built:* Show in Activity
  and the fix button. *Tests:*
  `fichero-server/tests/unit/api/test_activity_models_6588.py::test_a_failure_today_and_the_work_in_flight_ride_on_the_model`.
- `models.row.what-unloading-gives-back` — **[PARTIAL]** (#7343, #4999) This Mac's Inspector lists each model in memory
  with its size and one button, Unload Idle Models, which shows what was freed by name. *Built:* `POST
  /api/activity/models/unload-idle` answers what it freed; the owner alone may call it. *Not built:* the list of models
  in memory, and the freed names (the app ignores the answer). *Tests:*
  `fichero-server/tests/unit/api/test_activity_models_6588.py::test_unload_idle_models_frees_the_idle_and_keeps_a_model_with_a_page_in_flight`.
- `models.row.download-reports-bytes` — **[PARTIAL]** (#6747, #6592; app; `activity.download.says-bytes-and-time-left`
  owns the server's half) a Downloads row says bytes done of total and the time left, for every runtime. *Not built:*
  the Downloads page shows neither.
- `models.row.unmeasured-is-dash` — **[OK]** (#6588; `activity.resources.everything-measured` owns it) what nothing
  measures is "—", never 0. *Tests:*
  `fichero-server/tests/unit/api/test_activity_models_6588.py::test_this_mac_is_measured_or_says_it_is_not`,
  `fichero/Tests/Unit/general/Views/Activity/Pane/ActivityResourcesMeasuredTests.swift::macWordsAreHonest`.

### E. Managing models

- `models.manage.load-and-unload` — **[GAP]** (#7348, #4987; Fichero Server, then app) the window loads a downloaded
  model into memory now and unloads a loaded one (that model, not every idle one), refused with the reason when it does
  not fit; the work is a row in Activity. *Today:* a row's Unload calls unload-idle, which unloads every idle model, and
  the Fichero Server has no load route.
- `models.manage.add-a-model` — **[PARTIAL]** (#7349, #5460; app) a found card's Download fetches it to the models
  folder through the one download path, with its progress in Activity; a cloud provider's model is added from its card.
  *Built:* Download (`ModelsWindowStore.press`). *Not built:* adding a cloud provider's model from a card.
- `models.manage.add-by-id-or-url` — **[PARTIAL]** (#7349, #5460; app) "Add by id or URL…" takes a Hugging Face id or
  address or a Zenodo address and resolves it through the same finder, so the model is one card like any other,
  bookmarked until downloaded; a refusal shows the Fichero Server's words. *Built:* `POST /api/recipes/candidates/add`
  and the toolbar's sheet. *Not built:* a Zenodo record outside the kept listing; a test that the store sends the
  address and lists the card. *Tests:* `fichero-server/tests/unit/recipes/test_add_model_by_id_or_url_6588.py`,
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowAddByAddressTests.swift::trimmed`, `::refusal`.
- `models.manage.delete-a-model` — **[PARTIAL]** (#7349, #6747; app) Delete removes a downloaded model's files (the
  bookmark stays), says how much disk it frees, and asks first when a recipe's step uses it, naming the steps and
  offering Choose for…. *Built:* `DELETE /api/local-models/{model_type}/{model_id}` answers 409 naming the steps and
  deletes with `confirm=true`; the row's Delete asks, then confirms. *Not built:* the disk it frees, Choose for….
  *Tests:* `fichero-server/tests/unit/api/test_delete_model_names_its_steps_6588.py`.

### F. A model's run settings

- `models.settings.run-knobs` — **[OK]** (#6588) the Fichero Server keeps Kraken's run settings: pages at once, threads
  a page, lines per batch and device; unset is its own rule, a value out of range is refused with the range and never
  clamped, each knob names its default with the reason, and each setting says what it costs this Mac in memory. Reading
  needs a signed-in person; writing is the owner's. *Tests:*
  `fichero-server/tests/unit/llm/test_model_run_settings_6588.py::test_a_value_out_of_range_or_unknown_is_refused_not_clamped`,
  `::test_kraken_reads_the_settings`, `::test_the_route_reads_and_saves_a_runtimes_settings_with_their_cost`,
  `::test_each_knob_names_the_engines_own_default_and_its_reason`, `::test_the_mac_wide_model_writes_are_the_owners`.
- `models.run-settings.per-model` — **[PARTIAL]** (#7351, #6351, #5370; app) a local model's Inspector has Run Settings
  for the place it runs on, showing only what its runtime has, each with its default and reason, what it costs, a
  refusal in the Fichero Server's words, and Reset. *Built:* the routes, for Kraken (`models.settings.run-knobs`). *Not
  built:* no Swift reads the route; the YOLO, MLX and cloud knobs; a run's record of the settings it used. *Tests owed:*
  ModelRunSettingsTests (the rows drawn from a captured answer).
- `models.settings.run-knobs-image-size-precision` — **[GAP]** (#7352, #6351; Fichero Server) Kraken's largest image
  side and its precision (32-bit or 16-bit) are knobs: neither exists today, so each needs the rule first, with a test
  that the page is scaled or the reader runs at that precision.
- `models.settings.run-knobs-default-per-mac` — **[GAP]** (#7352; Fichero Server) the default each knob shows is the
  value measured best on this class of Mac (cores, memory), and the seconds per page beside each setting is that
  measurement; owed until the runner's measurements exist.

### G. Places: clusters, Hugging Face Jobs, shared Macs

- `models.settings.clusters-leave-settings` — **[PARTIAL]** (#7344, #5454; app) each cluster is a row under Clusters
  with its page: host, user, folder and allocation, the key's state with Make Key and Copy Public Key, the image, Test
  Connection (each step passed, failed with its reason, or not tried), Sign In and Delete; Settings has no clusters
  view. *Built:* the rows, Add a Cluster…, and a page with name, host and Sign In; Settings has no cluster view. *Not
  built:* allocation, the key, the image, Test Connection and Delete on the page, though the service already has
  `check`, `makeKey` and `publicKey`. *Tests:*
  `fichero/Tests/Unit/general/Views/Settings/AISettingsPlacementTests.swift::clusterRow`.
- `models.place.add-a-cluster` — **[PARTIAL]** (#7344, #5454, #5642; app) Add a Cluster… asks the host, user, folder and
  allocation through the `/api/hpc/clusters` routes and ends on the cluster's page, where the key is made, the sign-in
  answered and the connection tested. *Built:* the sheet from the Clusters section. *Not built:* the flow past the
  sheet (key, test, image).
- `models.place.hf-jobs` — **[PARTIAL]** (#7345, #5398, #5740; Fichero Server, then app) Hugging Face Jobs' page says
  its key's state (the Hugging Face provider's key, set on that provider's page), the image, the monthly cap (read-only)
  and its jobs running and queued with their far-side state and cost. *Built:* the place in the answer with its token's
  state; the page with the key's state and a button to the key. *Not built:* the image, the cap and the jobs, in the
  answer and on the page. *Tests:*
  `fichero-server/tests/unit/api/test_activity_models_6588.py::test_hugging_face_jobs_is_a_place_with_its_tokens_state`.
- `models.shared.macs-are-rows` — **[GAP]** (#7346, #5951; Fichero Server) a read lists each other Mac whose Fichero
  Server shares its Fichero Projects with this one: its name, its address, reachable or not from a probe, the models it
  serves. No route lists them today, so the Shared Fichero Projects section always draws its empty line (open
  question 2).
- `models.place.every-place-listed` — **[PARTIAL]** (#7347, #6588; app) every place work can run is listed before
  anything ran there: this Mac, each provider, each shared Mac, each cluster, Hugging Face Jobs. *Built:* all but the
  shared Macs (`ModelsPaneView` passes none to the sidebar). *Tests:*
  `fichero-server/tests/unit/api/test_activity_models_6588.py::test_every_place_set_up_is_listed_used_or_not`.
- `models.place.add-a-mac` — **[GAP]** (#7347, #5951, #5238; app; `compute/targets-and-connection.md` owns the
  connection) Connect a Mac asks its address, probes it, labels it "your machine" and lists the models it serves, as a
  row under Shared Fichero Projects.
- `models.place.egress-from-the-address` — **[PARTIAL]** (#7342, #5582; app; `ai.where.*` own the rule) a place's Egress
  (stays on this Mac, your machine, the provider, the institution) is worked out from its address, never the provider's
  type, and shown in an Egress column. *Built:* `egress` on each place. *Not built:* the app does not decode it; no
  column. *Tests:*
  `fichero-server/tests/unit/api/test_activity_models_6588.py::test_a_places_egress_comes_from_its_address_not_its_provider_type`.

### H. Trained models and ground truth

- `models.trained.are-rows` — **[PARTIAL]** (#7343, #5439; app; `compute/training-and-evaluation.md` owns the training)
  a model trained here or on a cluster is a row under Local with its held-out scores, provenance and where it can run.
  *Built:* `trained` in the answer. *Not built:* the app does not decode it; no rows. *Tests:*
  `fichero-server/tests/unit/api/test_activity_models_6588.py::test_a_trained_model_is_a_row_under_this_mac_with_its_ground_truth_counts`.
- `models.ground-truth.counts` — **[PARTIAL]** (#7343, #5119; app; the set itself is `source/ground-truth.md`'s) a
  trained model's Inspector says how many ground-truth lines and pages it was trained on. *Built:* each trained row's
  `ground_truth` in the answer. *Not built:* the Inspector's lines.

### I. Settings after the move

- `models.sidebar.default-models-and-downloads-are-items` — **[PARTIAL]** (#6747, #4307; app) Defaults (the model per
  kind of work, the shared model row over the one list) and Downloads (each download, and the folder models are kept in)
  are sidebar items of their own under Setup; a provider's key is on that provider's page. *Built:* the two items and
  the keys on the provider pages. The two pages are still the old Settings views; replacing them is the line `models.window.native-pages-only`. *Tests:*
  `fichero/Tests/Unit/general/Views/Settings/AISettingsPlacementTests.swift::setupRows`, `::setupRowsListNoModels`.
- `models.settings.one-download-location` — **[GAP]** (#6747) one folder where models are kept, chosen on the Downloads
  page, an external disk allowed; the page says the space used and Reveal in Finder opens it; a missing disk says so and
  offers to download again or pick the folder.
- `models.settings.keeps-preferences` — **[GAP]** (#4307, #4665; app) Settings › AI holds the link to the window and
  only what the owner rules is a preference there (open question 1: Allow cloud and the caps); no provider, key,
  default, download or cluster is reachable from Settings.
- `models.settings.deep-links-still-land` — **[GAP]** (#4307, #6354; app) an alert's `open-settings` link with
  `settings.ai.providers` opens the window on that provider's page with the key field focused; `settings.ai.localModels`
  opens Downloads. Today the link opens Settings.

### J. The model loop, per recipe step (a later milestone)

- `models.loop.drawn-in-training` — **[GAP]** (#7354, #5941; manager default 2026-11-26, owner to confirm) the loop's
  rows, verbs and verdict below are drawn in the Training window (`ui/training-window.md`); this window keeps models,
  places and cards, and shows each step's model with a link that opens that step in Training.
- `models.loop.steps-are-rows` — **[GAP]** (#7354, #5941) with a project open, each step of its recipe is a row drawn
  from the Fichero Server's one answer (`distill.loop.one-answer-per-step`): the step; its model and place now; its
  teacher; its ground truth in the step's unit; its newest candidate with the gate's verdict in words; and a state the
  person can act on. A step that cannot be trained says so, with why. The window computes none of it. *Tests owed:*
  ModelLoopRowTests.
- `models.loop.verbs` — **[GAP]** (#7354, #5440) a step row's verbs are the existing actions: Run with a Teacher…,
  Train…, Evaluate, Use for This Step (only when the gate passed), Publish…, Show Corrections. The row's one button is
  the next of these the state allows.
- `models.loop.verdict-in-the-inspector` — **[GAP]** (#7354, #4951) a candidate's Inspector shows it beside the step's
  current model on the same held-out pages: both scores, the noise band, speed, peak memory, cost per page and the
  verdict in words; a candidate that lost stays a row, marked Not Better.
- `models.loop.published-state` — **[GAP]** (#7354, #5971) a trained model's row says where it is kept (In This Project,
  On This Mac, Published and Private, Gated or Public), and Not for Release where its training data forbids release,
  with Publish… disabled for that reason.

### Retired ids (2026-12-09)

Each line's text was merged into the id named; nothing was dropped.

| Retired | Now |
|---|---|
| `models.window.places-in-order` | `models.window.providers-and-models-in-the-sidebar` (the order) and `models.shared.macs-are-rows` (the shared Macs) |
| `models.settings.window-replaces-ai-panes` | `models.providers.settings-links-here` and `models.window.native-pages-only` |
| `ai.where.settings-lists-places` | `models.place.every-place-listed` (the window lists the places; Settings does not) |
| `models.settings.run-knobs-cost-shown` | `models.settings.run-knobs` (the cost in memory) and `models.settings.run-knobs-default-per-mac` (seconds per page) |

## Build order

Where each step is built is on its `Where` line: the app, or a Fichero Server route first and then the app. Stages 1 to 4
are this milestone, in order; Stage 5 waits on other specs.

### Stage 1 — Wording and rows: draw what the answer already has

#### Step 1.1 — Rows draw their state and their one button; every string says Fichero Server (#7341)
- Where: app only
- Behaviours: `models.window.says-fichero-server`, `models.window.columns-and-verbs-are-activitys`, `models.row.loaded-and-active`, `models.row.using-now-and-last-failed`, `models.row.installed-means-it-loads`
- Tests: fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift (button and verbs extended; a source test of the words; the mark and the dot)
- Size: M

#### Step 1.2 — The window reads the rest of the one list: account, credit, calls in flight, egress (#7342)
- Where: app only (decode what the route already answers)
- Behaviours: `models.window.one-list`, `models.window.needs-you-badge`, `models.row.account-from-a-probe`, `models.row.credit-and-limits`, `models.place.egress-from-the-address`
- Tests: fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift (badge extended), ModelsRowAccountTests (new)
- Depends on: 1.1
- Size: M

#### Step 1.3 — This Mac: what fits, what unloading gives back, and the trained models (#7343)
- Where: app only
- Behaviours: `models.window.this-mac-line`, `models.row.fits-here`, `models.row.what-unloading-gives-back`, `models.trained.are-rows`, `models.ground-truth.counts`
- Tests: fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift (inspectorLines extended), ModelsTrainedRowsTests (new), fichero-server/tests/unit/api/test_activity_models_6588.py (the child-process count settled)
- Depends on: 1.2
- Size: M

### Stage 2 — Settings' code out, providers finished

#### Step 2.1 — A provider's state comes from the Fichero Server (#4964)
- Where: Fichero Server (the providers answer carries each provider's probed state in words and its controls), then the generated client
- Behaviours: `ai.where.place-status-is-probed`, `models.window.server-decides-app-draws`
- Tests: fichero-server/tests/unit/api/test_activity_models_6588.py (extended), fichero/Tests/Unit/general/Views/ModelsWindow/ModelsProvidersEngineAnswersTests.swift (extended)
- Depends on: 1.2
- Size: M

#### Step 2.2 — Provider rows and pages finished (#6690)
- Where: app (the provider, key and test routes exist)
- Behaviours: `models.providers.in-sidebar`, `models.providers.detail`, `models.providers.add`
- Tests: fichero/Tests/Unit/general/Views/ModelsWindow/ModelsProvidersSidebarTests.swift (extended: the error badge, Checking…, the switch, the address)
- Depends on: 2.1
- Size: M

#### Step 2.3 — Native Defaults and Downloads pages; the models folder (#6747)
- Where: app; a Fichero Server route for the models folder where none exists
- Behaviours: `models.window.native-pages-only`, `models.sidebar.default-models-and-downloads-are-items`, `models.row.download-reports-bytes`, `models.settings.one-download-location`
- Tests: fichero/Tests/Unit/general/Views/Settings/AISettingsPlacementTests.swift (extended), a source test that the window constructs no Settings view (new)
- Depends on: 2.2
- Size: M

#### Step 2.4 — The old Settings provider code is deleted; one home for a key; links land (#4307)
- Where: app
- Behaviours: `models.providers.settings-links-here`, `models.settings.keeps-preferences`, `models.settings.deep-links-still-land`
- Tests: fichero/Tests/Unit/general/Views/Settings/AISettingsPlacementTests.swift (extended), fichero/Tests/Unit/general/Views/Settings/ProviderDetailSplitLayoutTests.swift (its old-view half goes with the view)
- Depends on: 2.2, 2.3
- Size: M

### Stage 3 — Clusters, Hugging Face Jobs, shared Macs

#### Step 3.1 — A cluster's page and Add a Cluster, complete (#7344)
- Where: app only (the `/api/hpc/clusters` routes exist)
- Behaviours: `models.settings.clusters-leave-settings`, `models.place.add-a-cluster`
- Tests: ModelsClusterPageTests (new)
- Depends on: 1.1
- Size: M

#### Step 3.2 — Hugging Face Jobs' page: image, cap, jobs (#7345)
- Where: Fichero Server (the place in the models answer), then app
- Behaviours: `models.place.hf-jobs`
- Tests: fichero-server/tests/unit/api/test_activity_models_6588.py (extended), ModelsHuggingFaceJobsPageTests (new)
- Depends on: 1.2
- Size: M

#### Step 3.3 — Fichero Server route: the Macs sharing their Fichero Projects with this one (#7346)
- Where: Fichero Server route, its model, its tests, the generated client
- Behaviours: `models.shared.macs-are-rows`
- Tests: a pytest of the route (new)
- Size: M

#### Step 3.4 — Shared Fichero Projects rows, and Connect a Mac (#7347)
- Where: app
- Behaviours: `models.place.every-place-listed`, `models.place.add-a-mac`
- Tests: fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift (the Shared rows from a stub answer)
- Depends on: 3.3
- Size: M

### Stage 4 — Managing models, cards and run settings

#### Step 4.1 — Load one model, unload one model (#7348)
- Where: Fichero Server routes, then the row's verbs in the app
- Behaviours: `models.manage.load-and-unload`
- Tests: a pytest per route (new), fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowLayoutTests.swift (verbs extended)
- Depends on: 1.3
- Size: M

#### Step 4.2 — Add, bookmark and delete, finished (#7349)
- Where: app (the routes exist)
- Behaviours: `models.manage.add-a-model`, `models.manage.delete-a-model`, `models.manage.add-by-id-or-url`, `models.bookmark.kept-not-added`
- Tests: ModelsWindowStoreTests (new, over a stub client), fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowAddByAddressTests.swift (extended)
- Depends on: 4.1
- Size: M

#### Step 4.3 — Cards carry their cost and source, and the window shows them (#7350)
- Where: Fichero Server (`ModelCandidate` gains `cost` and `source_url`), then app
- Behaviours: `models.cards.richer-and-more`
- Tests: fichero-server/tests/unit/recipes/test_every_card_states_its_facts_6588.py (extended), fichero/Tests/Unit/general/Views/ModelsWindow/ModelCandidateRulesTests.swift (extended)
- Depends on: 4.2
- Size: M

#### Step 4.4 — Run Settings in the Inspector, Kraken first (#7351)
- Where: app (over the existing run-settings routes)
- Behaviours: `models.run-settings.per-model`
- Tests: ModelRunSettingsTests (new)
- Depends on: 1.3
- Size: M

#### Step 4.5 — Kraken's image size and precision; defaults measured per Mac (#7352)
- Where: Fichero Server only
- Behaviours: `models.settings.run-knobs-image-size-precision`, `models.settings.run-knobs-default-per-mac`
- Tests: fichero-server/tests/unit/llm/test_model_run_settings_6588.py (extended)
- Depends on: 4.4
- Size: M

#### Step 4.6 — Search reaches the providers' model lists; results grouped by where they are (#1200)
- Where: Fichero Server (the `find-models` job), then app
- Behaviours: `models.search.over-every-model`, `models.sidebar.search-finds-local-and-online`
- Tests: a pytest of the job over a stub provider (new), ModelsSidebarSearchTests (new)
- Depends on: 4.3
- Size: M

### Stage 5 — Later milestones

#### Step 5.1 — The window in the shared three-column container (#7353)
- Where: app; after Step 1.1 of `windows-models-recipes-training.md` (`windows.pattern.three-columns`)
- Behaviours: `models.window.is-the-shared-layout`
- Tests: ModelsWindowSharedLayoutTests (new)
- Depends on: 2.4
- Size: M

#### Step 5.2 — The model loop per recipe step (#7354)
- Where: app; after `compute/distillation.md` Stage 2 answers one row per step
- Behaviours: `models.loop.drawn-in-training`, `models.loop.steps-are-rows`, `models.loop.verbs`, `models.loop.verdict-in-the-inspector`, `models.loop.published-state`
- Tests: ModelLoopRowTests (new)
- Depends on: 1.3
- Size: M

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | the sidebar's sections and footers, the Local or Cloud split, the tree, the one button, needs-you first, a provider's state in words, the candidates' lists and verbs | `fichero/Tests/Unit/general/Views/ModelsWindow/` |
| Availability (Swift) | y | the window opens by id and from Settings' link; the pane kind is offered; Setup's rows | `ModelsWindowSceneTests.swift`, `fichero/Tests/Unit/general/Views/Settings/AISettingsPlacementTests.swift` |
| Captured answers (Swift) | y | the Fichero Server's real catalog, provider and candidates answers decode and become rows | `ModelsProvidersEngineAnswersTests.swift`, `ModelsWindowCandidatesAnswerTests.swift`, `ProviderAnswersDecodeTests.swift` (fichero-api-client) |
| Layout (Swift) | y | a provider's page lays out repeatedly in a split view | `fichero/Tests/Unit/general/Views/Settings/ProviderDetailSplitLayoutTests.swift` |
| Backend (pytest) | y | the one list's fields; "—" for the unmeasured; fits here from injected memory; account from a stub probe; bookmark, add and delete routes; run settings | `fichero-server/tests/unit/api/test_activity_models_6588.py` and the files the behaviours name |
| MCP | y | `fichero_local_models`, `fichero_providers`, `fichero_hpc_clusters` read the same facts | `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | n | — | — |
| Click-around (XCUITest, Mac) | later | add a provider's key from the foot button; a broken model's Download Again | — |
| iPhone / iPad | n | the window is the Mac's | — |

None of the Swift tests named in this spec was run for this pass (the app is not built on the reviewer's machine); the
landing train runs them. An [OK] here means the code and its test exist on the branch.

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | y | TBD (the owner's manual; the "Models & Cluster" section) |
| Contributor | developer docs | y | this spec |
| AI / agent | MCP tool description | y | `fichero-mcp/**` (the models, providers and clusters tools) |
| Scripter | CLI `--help` | n | — |
| Reference | capability/endpoint reference | y | generated |

## Preview harness

Each view of the window has a `#Preview` from its own data: "The Models and Cluster window", "The Models and Cluster
pane", "The model list as a tree", "The candidates, in the Models pane", "An added provider", "Add a cloud provider",
"Add a model by id or URL", "The Clusters rows", "A cluster's page". The native Defaults and Downloads pages (Step 2.3)
and Hugging Face Jobs' page (Step 3.2) each add one.

## Accessibility identifiers

Built: `models.window` · `models.pane` · `models.sidebar.<item>` · `models.sidebar.<section>.hint` · `models.sidebar.mac` ·
`models.sidebar.shared.empty` · `models.sidebar.addProvider.button` · `models.sidebar.addCluster` ·
`models.sidebar.providerPage.<type>` · `models.sidebar.providers.failure` · `models.table` · `models.candidates` ·
`models.inspector` · `models.toolbar.searchOnline` · `models.toolbar.add` · `models.toolbar.inspector` ·
`models.providers.find` · `models.providers.add` · `models.provider.page` · `models.provider.key` · `models.add.key` ·
`models.add.save` · `models.add.test` · `models.add.address` · `models.add.confirm` · `models.cluster.page` ·
`models.cluster.signIn` · `models.huggingFaceJobs.page` · `models.huggingFaceJobs.key` · `models.row.<id>.button` (a
card's) · `models.row.<id>.useFor`.

Owed with their steps: a model row's own button (Step 1.1), `models.cluster.test`, `models.cluster.makeKey`,
`models.cluster.delete` (Step 3.1), `models.provider.switch`, `models.provider.address` (Step 2.2).

## UX completeness

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| `models.sidebar.addProvider.button` | Add Provider | Find a provider and add it | — | test (`theFootButtonHasItsWords`) |
| `models.toolbar.searchOnline` | Search Online | Find models on Zenodo, HTR-United and Hugging Face | — | [MISSING] |
| `models.toolbar.add` | Add by id or URL… | Add a model by its Hugging Face id or its address | — | [MISSING] |
| `models.sidebar.mac` | This Mac's line | what the Mac's figures are and what Fichero's share is | — | test (`macWordsAreHonest`) |
| `models.provider.key` | API key | saved on Return or on leaving the field | — | [MISSING] |
| `models.sidebar.addCluster` | Add a Cluster… | Set up a cluster that runs whole recipes | — | [MISSING] |
| `models.cluster.signIn` | Sign in… | Answer the cluster's sign-in | — | [MISSING] |
| a card's bookmark glyph | Bookmarked | Bookmarked: kept in your list | — | scan |

## Open questions for the owner

1. **Where do Allow cloud and the cloud spending caps live?** Today they are drawn on the window's Defaults page, because
   that page is the old Settings view. The spec of 2026-11-18 kept them in Settings as preferences; the manager's ruling
   of 2026-11-30 (question 8 of the three-windows spec) said the same: Settings keeps Allow cloud, the caps and the link.
   **Recommended:** Settings. They are a permission and a limit over every project, not a thing with a state; the window
   shows each read-only where it bears (a cloud provider's page says whether cloud is allowed and what is spent of the
   cap, with a button that opens Settings). Steps 2.3 and 2.4 are written to this; if the owner rules the Defaults page
   instead, `models.settings.keeps-preferences` changes by one line and Step 2.3 keeps the section in its native page.
2. **The Shared Fichero Projects section: this release or later?** It needs a new Fichero Server route listing the Macs
   sharing with this one (Step 3.3); nothing feeds the section today, so it always shows its empty line.
   **Recommended:** later, after sharing between two Macs is itself solid (`transport/sharing-two-macs.md`). Until then
   keep the section with its one empty line, so the grouping reads the same on every Mac; Steps 3.3 and 3.4 stay last in
   Stage 3 and block nothing.
3. **Is the loop drawn here or in the Training window?** The manager's default of 2026-11-26
   (`models.loop.drawn-in-training`) is the Training window, with this window linking to it; the owner has not
   confirmed. **Recommended:** confirm the default; this window stays about models and places.
4. **Delete a model a step's default names: is "delete anyway" offered?** Ruled by the manager on 2026-11-30 (the owner
   may change it): offered only behind the confirmation that names the steps, beside Choose for…. Built so far: the
   confirmation; Choose for… is Step 4.2.
5. **The milestone's place in the build order.** This spec has its own milestone, `models-and-compute-window`, placed
   beside `ai-settings` in tier 7 and phase 2 of the roadmap, though the owner is building the window now. **Recommended:**
   the owner moves the line up beside the runner and Activity if the window is wanted for Alpha 1.
