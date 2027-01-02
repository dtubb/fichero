# UI — Activity as a pane — Design Spec (#6441)

> Milestone: activity
> Manual: TBD — the "Activity" section must say that Activity is a window of its own (Window › Activity), never a pane of the main window (owner 2026-12-10, decision 43), that its rows can be grouped by run or by file, and that Run Automatically is a setting.
>
> **Owns / Does not own.** This spec OWNS the Activity monitor: the one job model in the engine (jobs, lanes, the throttle, durability,
> automatic work), the pane and the window (the table, the Inspector, the verbs, the sidebar, the Models tree, the log, the graphs),
> and what every row says. It does NOT own: how work fails, pauses and goes on, the failure kinds, the one alert and the bug report
> (`compute/runner-reliability.md`); a recipe run's journey from Start to the summary (`source/recipes-run.md`); designing a recipe and
> the Set Up screens (`source/recipe-designer.md`); the Models and Providers window, every model and place with its account
> (`ui/models-and-compute-window.md`); the workflow editor and the workflow bar (`ui/workflows.md`).
>
> Design-led (Testing Constitution). **Status: DRAFT** (2026-11-08, Fable). THE Activity spec; the former Activity spec (APPROVED 2026-10-27: the one job model, the window, lanes, durability, automatic work) was merged into it on 2026-11-18 (the carried section below). Also a companion and of `panes-workspaces.md` (the pane and workspace system). This file holds only the DELTA the owner asked for on 2026-11-08: Activity becomes a PANE KIND; the generic Activity window is that pane plus the existing Inspector; one hierarchical table with disclosure triangles, grouped by run or by file over the same data; several versions of one step as siblings; history kept and filterable; Run Automatically a setting. Everything the big spec already pins (the job model, the one-bar row, the groups, the details view's content, lanes, retries) stays as written there and is cited, not restated. Menu items and chords go through the one command table of `menus-and-commands.md` (#6435).
> Tags: **[OK]** built · **[PARTIAL]** exists in part · **[GAP]** designed, not built · **[BROKEN]** built and wrong.
> **Tag note (2026-11-14):** the app tests of this spec first RAN on 2026-11-14 in Xcode (Dev Local, after batch-19): the 13
> ActivityPane suites plus ActivityLaunchAlert, ActivityStepTrail, ActivityRowIcons, ActivityErrorRow and RunAutomaticallySetting,
> 63 tests, all passed. An **[OK]** means built with a test that has run green.
>
> **Revised 2026-11-13 night (owner, through the manager; Fable).** This file is now THE Activity spec to build from: the job model, the lanes, the
> throttle and the history of what was built are its carried section (merged 2026-11-18 from the former Activity spec); where the two
> disagree, the lines above win and the carried bullet is marked superseded (`activity.run.quit-pauses`, `activity.relaunch.only-running-work-resumes`,
> `recipes-run.restart.requeues-unfinished`). `compute/runner-reliability.md` keeps the failure table (carried from the former failure-alerts spec on 2026-11-18); decisions 8 and 9 there carry
> tonight's rulings. Issues: #6441 (the pane), #6583 (delete), #6584 (nothing restarts), #6354 (failures).
> **Revised again the same night after the manager-commissioned Fable review of fe7332ad2f** (its eight must-change items and
> its answers to the open questions accepted): Archive added, Delete redefined as real removal with Undo, ONE states table, ONE
> column table and ONE verb list, concrete numbers, the less-is-more cuts as the table's acceptance, 2.5 split in two.

## Audit — what the window does today, what the pane needs (verified at origin/integration 09950f6408)

| Today (file) | What it does | What the pane needs instead |
|---|---|---|
| `Window("Activity", id: monitorWindowID)` and `Window("Activity Detail", id: detailWindowID)` in `FicheroApp.swift` (lines 662, 694) | two scenes of their own; the detail window mounts `ActivityDetailsView` alone | ONE generic window = an Activity pane + the Inspector column, built from the pane kind; no detail window |
| `Views/Activity/Window/ActivityMonitorWindow.swift` | a SwiftUI `Table` with disclosure rows over the one job model (`ActivityJobNode`, `GET /api/activity/jobs`, `/jobs/{id}`), columns name, state, progress, started, time, cost, errors, model; its own selection state (`ActivityWindowSelectionState.shared`); the details view embedded at line 63; a toolbar | the same table as a PANE's content, its selection the window's selection, its details in the Inspector; the hierarchy recipe › step › version › item; Group by Run or by File; a filter bar |
| `ActivityGroupsView.swift`, `ActivityWindowGroups.swift` (both deleted, #6441) | NOW, UP NEXT, DONE TODAY (`activity.window.now-upnext-done-today`), the one button per row | kept as the table's section rows; the one button kept; no second list |
| `Views/Activity/Detail/ActivityDetailsView.swift`, `ActivityDetails.swift` (+Recipe, +RunStages, +ToCheck, Log, StageCards, PageGrid) | the ONE details view (#5561, `activity.details.one-view`): heading, state and why, pages, failed pages with Read Again, log, resources, actions; also mounted in the sidebar mode (`ContentView+DetailLayout.swift:285`, `ContentView+Navigation.swift:385`) | the same view, mounted ONCE, as the Inspector's Activity section for the selected row |
| the sidebar `.activity` mode: `SidebarViewTypes.activity(ActivitySelection?)`, `ActivityJobsView.swift` (`ActivityJobRow`), `OpeningSelection` "activity-browser" | a mode whose content is a job list plus the details view | RETIRED (owner 2026-12-10, decision 43; it was re-homed onto the pane on 2026-11-08): the main window has no Activity mode, and Activity is reached by opening its window (`activity.main-window.no-sidebar-mode`); the list view deleted |
| `Views/Shell/Toolbar/ActivityStatusToolbarItem.swift` (`ActivityModeButton`, `BackendWorkPill`, `ActivityPopoverSummaryView`) | the toolbar status item: the mode button toggles automatic work, the pill, the popover SUMMARY (`activity.popover.summary`) | the popover stays a summary and its Show reveals the pane; the mode toggle leaves the toolbar: Run Automatically is a SETTING, the pane shows its state |
| `Models/ActivityStore+RunTrees.swift` (`loadRunTree`, `setJobPaused`, `cancelJob`, `retryJob`, `useNextCandidate`, `readPagesAgain`), `Services/ActivityJobTypes.swift` (`ActivityJobNode.kind`, `children`, `leaves`, `Failure.retried`) | the one store and the job tree, read per run, patched by the change stream (`activity.window.table`) | the same store serves both groupings; the versions of a step come from the tree and the run record, never a second read |
| engine: `GET /api/activity` (`types`, `levels`, `since`, `until`, `search`), `GET /api/activity/jobs`, `/jobs/{id}` (`depth`), `/jobs/{id}/pages?stage=` (`activity.run.page-states`), the run record (`activity.run.record-keeps-all-history`), `group: "earlier"` (`activity.window.history-group`) | every fact the pane needs exists: per run, per stage, per page, with history | no new route; one provisional query parameter named below |
| `fichero-core/Sources/FicheroCore/Panes/PaneKind.swift` (`PaneKind`: library, preview, reading, inspector, chat, segments; `PaneScope`; `PaneConfig`), `Views/Shell/PaneHead/PaneKindSelector.swift` | the pane system: a leaf has a kind and a scope; the kind switcher on every head (`panes.head.kind-switcher-everywhere`) | `PaneKind.activity`, scoped by library (nil = every open library, as the window merges today, `activity.window.all-projects`); since 2026-12-10 the kind is what the Activity window is built from and no main window offers it (decision 43, `activity.main-window.no-pane-kind`) |
| `menus-and-commands.md` command table: Window › Activity ⌥⌘0 KEEP; Project › Activity › Stop, Read Again (`menus.project.activity-stop-read-again`, `FocusedActivityRunButtons`) | the commands act on the window's one selected run | the same commands act on the Activity window's selection (the pane is in that window only, decision 43); new verbs join the table, no new chord |

## Decisions (owner, 2026-11-08, from #6441 and its comments)

1. **Activity is a pane kind**, embeddable in the main view like Library, Reader or Segments; the generic Activity window is that pane plus the existing Inspector. **Superseded in part 2026-12-10 (decision 43):** the pane is not embeddable in a main window; it is what the Activity window is built from, and nothing else shows it.
2. **One hierarchical table** with disclosure triangles (made exact 2026-11-14: a row's children are WHAT IT WORKS ON, its files or the rows it blocks; steps are the trail cell, versions the Inspector, `activity.pane.children-are-what-it-works-on`); the Inspector on the right shows the selected row. **Superseded in part 2026-11-28 (#7118, "Ruled 2026-11-28" below):** By Run, a run opens to its Steps, a step to its files, a file to its Tools (**superseded 2026-12-08, `activity.run.tools-are-rows`:** the Tools are rows of the tree between the step and the file, not a list under the file); "steps are the trail cell" no longer holds.
3. **Several versions of one step are siblings** under the step, never a second tree.
4. **Group by Run or Group by File** is ONE switch in the pane header over the SAME data; the pane OPENS grouped BY RUN and By File is one switch away (DECIDED by the owner 2026-11-08 15:45); a row shows what runs now and expands to what has run per file; a file expands to its path through the steps (step, model, version, result, time, cost).
5. **History is kept and filterable** by recipe, step, model, state, date and file.
6. **Run Automatically is a SETTING** in Settings (a plain label and one sentence; global and per project); the pane only shows its state and has Pause/Resume and the per-run actions; the Pause and Run wording must be unambiguous.
7. **No new API where one fits**: the per-page records, the run details and the job tree are the data.
8. **Less text, more indicator** (owner feedback 2026-11-08: too many clocks, too much text, the whole app too discursive): Mac-style spinners and state glyphs, fewer columns by default, errors as a red X with a short line and fix buttons, a text budget per row. The app-wide rule is `menus.less-text-more-indicator` in `menus-and-commands.md`.
9. This companion supersedes, for the pane, the "replaces the list with a back arrow" clause of `activity.window.open-a-run`: opening a row expands and selects it, and its details appear in the Inspector; the content of the opened run (stage bar, page grid, failed pages, what it made, details and log disclosures) is unchanged and lives in the Inspector's section.

### Ruled 2026-11-13 night (owner, through the manager; paraphrased)

10. **One good window.** One Activity window (the pane is its content) with the selected row's detail inside it, in place of
    the detail windows, sheets and popovers that duplicate it; see the inventory under `activity.one-window`.
11. **Full CRUD, Mac-like.** A plain table: standard selection, the Delete key and ⌘⌫, a context menu with the same verbs as
    the toolbar, Undo where it applies; Pause, Stop, Continue, Restart (failed only) and Delete on the row itself, multi-select
    for Delete; automatic runs delete like any other, one at a time or many at once.
12. **The table says what ran on what.** Per row: which file, page or folder; which recipe and which step it is on now; the
    step trail (gone through, running, left); model or provider; state; started and elapsed; result; cost. Icons say at a
    glance where work came from (automatic, a person, a recipe) and what kind of step it is.
13. **Less is more.** Cut every column, badge and panel that does not answer "what is being worked on, how far along, and what
    do I do if it failed". The step trail and cost may live in the Inspector if the table gets busy.
14. **Nothing starts by itself at launch.** After a quit the relaunch never starts runs. Unfinished work (interrupted, quit-paused,
    waiting) is listed in ONE alert at launch with Continue All, Choose… (opens Activity) and Leave Paused (the default). This
    replaces the auto-resume of `activity.run.quit-pauses` and the "Interrupted; carries on" requeue.
15. **A failed run is never re-queued by itself**: not at launch, not by automatic work, not by a recipe re-trigger. Restart is the
    person's.
16. **Never hammer a provider.** One cap per kind of work across every run, recipe, batch and automatic job: cloud calls per
    provider (a few at a time, a setting), local model and Kraken pages by the machine and its memory; everything above the cap
    waits, shown as waiting. A 429 backs off (Retry-After honoured, exponential with jitter, capped); repeated 429s PAUSE the run
    with an alert that names the provider and the fix. Never a tight retry loop, never a silent requeue.
17. **Load a model once.** One loaded instance per model per engine, shared and fed pages from a queue, kept warm while work for
    it waits, released when idle or under memory pressure.
18. **Never repeat work already done.** A run that continues, or a recipe re-run over the same pages, reuses every result for the
    same step, input and model and sends only the missing or failed items to the model.
19. **Errors carry their solution.** No raw code, HTTP status or exception text as the message: one plain sentence of what
    happened plus the fix as a button or an exact instruction, in the table row too; the technical detail behind a disclosure
    or Copy Details. A failure kind with no solution is a spec gap to list, never shown bare.
20. **Cost is shown**: per row and totals per run and per provider, spent so far and the estimate to finish, from the spend
    records (`ai/cloud-permission-and-spend.md`); local work shows no cost and its time instead.
21. **Automatic and Run Now live in ONE place** (decision 6 made exact): the setting. The toolbar mode button, the detail view's
    copy of it and the window's copy go; see the inventory under `activity.automatic.one-place`.

### Ruled 2026-11-14 afternoon (owner, looking at the Dev Local build; paraphrased; the tab set the manager's call at his request)

22. **The window is Apple's Activity Monitor with an Inspector.** The toolbar carries the verbs and the views; the table is the
    middle; the bottom is for figures and graphs; the Inspector stays on the right.
23. **Four tabs, one table:** **Runs | Files | Cost | Where**. Each answers one question a person asks (what is working and
    what needs me; what happened to my pages; what is it spending in money, tokens and time; where is it running: this Mac,
    another Mac, the cloud, a cluster). The tab picks the grouping and the columns; the rows are the same. Recipes is a filter
    token, not a tab (a run row already names its recipe). The tabs replace decision 4's Group by switch: Runs is By Run, Files
    is By File.
24. **Pause, Continue and Stop are toolbar buttons** in the Activity window, acting on the selection by the Mail rule; beside them the Inspector toggle. (The clause that
    also put them in a main window holding an Activity pane went on 2026-12-10, decision 43: no main window has that pane.)
25. **The bottom panel shows figures and graphs, together**, per tab: Runs, pages per minute and the counts; Cost, spend over
    time and today's by provider and tokens; Where, each place's load. The engine supplies the history (pages and spend per
    minute) from what it already records.
26. **Done is green**, failed red: success reads at a glance.
27. **A log is the raw log**, every line as the engine wrote it, rendered whole and always (never "nothing written" for a row
    that ran); its level filter is the only control. **Errors need answers**: a failure in the row or the Inspector says what
    happened and the fix, never a path or an exception; the raw text is the log's and Copy Details'.
28. **A kept export is ONE row per export**, updated in place ("Update kept export · Export folder · 12 pages"), never one
    per page; its folder gone pauses it with Choose Folder… and nothing more is queued; a per-export switch turns the
    automatic part off.
29. **The row and the Inspector say the same numbers**: one time, one count, one cost, from one source.

### Ruled 2026-11-15 morning (owner, looking at the overnight build; paraphrased; supersedes decisions 23 and 24)

30. **Xcode's run controls, global.** At the FAR LEFT of the Activity window's toolbar, and of every main window's (right of
    its sidebar), ONE **Play/Pause** button that turns into the other, and **Stop** on its own. They act on ALL work on this
    engine, every open project, the same in both windows: Pause pauses everything (a person's runs too); Play continues only
    what that Pause paused; Stop stops everything. A row's own Play/Pause and Stop are in the row (decision 31). The main
    window's pair stays after decision 43 (2026-12-10): it is a toolbar control over all work and shows none of Activity's rows.
31. **A row's own controls are in the row**: the selected (or hovered) row shows Play/Pause and Stop in its trailing cell; the
    selection's verbs stay in the context menu and Project › Activity. The toolbar holds no selection verbs (supersedes 24).
32. **A sidebar, not tabs** (supersedes 23): the window is a source list on the left, the table in the middle, the Inspector
    on the right, the graph panel at the bottom. The sidebar's items: **Runs**, **Files**, **Recipes**, **Cost**, **Models**
    (supersedes Where) and **Archived**.
33. **Models, by where they run**: the sidebar's Models section is a tree **place › provider › model**: This Mac (Kraken, the
    embedding models, MLX, Ollama…), Remote (another Mac, a cluster: ACENET), Cloud (Anthropic, OpenAI, Hugging Face…). Each
    model's icon says whether it is **loaded** and whether it is **active** (working now). Choosing one lists the work it
    ran or runs.
34. **Graphs on every view, taller**: the bottom panel is on every sidebar item, taller than tonight's, its height the
    person's to drag and kept.
35. **Columns from the header**: a column header's menu picks the columns; their widths and order are remembered. The Metadata
    button goes (it offered fields the rows do not show).
36. **The log is Xcode's**: one line per row of a list (time, level, text, monospaced), lines selectable one or many,
    find-in-log highlighting its matches, Copy copying the selected lines. It is a record: not editable.
37. **Granular, like the node editor, "so we can see what recipes worked"**: the Recipes view lists each recipe (its
    version), its runs under it, each run's steps under that, with per page rates that compare (pages done and failed,
    failed %, seconds a page, cost a page, the model and place of each step); the Inspector of a run shows its graph as the
    node editor draws it, each node with its counts.
38. **Sidebar › centre › Inspector, the main app's shape** (the owner, 2026-11-15 late morning): the sidebar SELECTS (an item,
    a recipe, a model, a provider, a place, a cluster), the centre SHOWS the selection in one of several views, the Inspector
    INSPECTS the selected row. This is right; nothing goes back to tabs.
39. **The centre has views of the selection**, chosen in its head like the main app's panes (Canvas / List / Table):
    **Table** (the rows), **Graph** (charts of the same rows over time) and **Visual** (the selection drawn: a run as its
    node graph with each node's counts, work as a timeline of bars per lane or per model, a cluster as its jobs on a
    timeline). Every sidebar item offers the views that mean something for it.
40. **Activity's views are panes**: the sidebar, the centre and the graphs are built from the app's pane code (the pane head,
    the footer `PaneFilterBar`), so the Activity window is laid out from them. **Superseded in part 2026-12-10 (decision 43):** none of them opens in a main window.
41. **The graphs are their own pane**: at the bottom of the centre by default, and like any pane it can be made full size.
42. **Show everything the engine knows**, by resource: a model's memory held (its process's resident size; Kraken's readers
    as the engine sizes them), when it loaded, its pages, calls and seconds today; a cluster job's time queued and time run,
    its node hours and cost; this Mac's memory, processor and lanes busy. Nothing guessed: what nothing measures reads "—".

### Ruled 2026-12-10 (owner, through the manager; paraphrased; supersedes decision 1 in part and the main-window clauses of decisions 24 and 40)

43. **Activity is a window only.** A main window shows no Activity pane, no Activity Graphs pane, no Activity mode in its
    sidebar and no Activity section in its Inspector. Activity is the Activity window (Window › Activity, ⌥⌘0), which a
    person places beside the main window. The same rule holds for the Models window (`models-and-compute-window.md`,
    `models.main-window.no-models-pane`).
44. **A main window only opens the window.** What a main window keeps: the toolbar's status item, which shows that work is
    going and whose popover is a summary with a Show that opens the Activity window; Show in Activity on a page or a
    folder, which opens the window on that file's row; Window › Activity; and the global run controls of decision 30.
    None of them draws Activity's table, graphs or details inside the main window.

## States and what a person may do in each

One vocabulary for the engine's rows (`jobs.state` plus the reason words it decides), the table's glyph, and the verbs. The
engine owns the transitions; the app shows the state and offers only the verbs the row allows. The set-aside state ("Stopped 3
times by the engine stopping; set aside") is RETIRED: interruptions pause, they never count.

| State | Glyph | Means | Pause | Stop | Continue | Restart | Archive | Delete |
|---|---|---|---|---|---|---|---|---|
| queued | hollow circle | waiting its turn in its lane; nothing holds it | yes | yes | — | — | — | yes |
| waiting for a slot | hollow circle, tooltip says for what | held by a cap (provider, model, memory, battery, thumbnails first) | yes | yes | — | — | — | yes |
| blocked | `lock.circle`, tooltip names the blocker | waiting on something another row or a person must supply first (a model not downloaded or not loadable, a key, a folder); listed UNDER its blocker's row (`activity.pane.blocked-under-its-blocker`); never picked, never retried by itself | yes | yes | — | — | — | yes |
| running | spinner | a lane thread works on it now | yes | yes | — | — | — | yes = Stop then Delete, one confirmation |
| pausing | spinner + pause, "Pausing at its next step" | asked to pause; finishes the item it is on | — | yes | yes (cancels the pause) | — | — | yes = Stop then Delete |
| paused | pause | held by a person ("Paused by you"), by the open ("Stopped when Fichero quit"), or for a cause (credit, cap, rate limit: that cause as its line) | — | yes | yes | — | — | yes |
| stopping | spinner + stop | asked to stop; finishes or drops the item it is on; after `STOPPING_TIMEOUT_SECONDS` (30) it reads stopped | — | — | — | — | — | yes (after the timeout) |
| stopped | stop | ended by a person (the engine's `cancelled`); what it did is kept | — | — | — | yes (the items not done) | yes | yes |
| failed | red X + one line + fix | ended on a failure; the reason and its fix shown | — | — | — | yes (the failed items) | yes | yes |
| done | check | finished every item | — | — | — | — | yes | yes |
| partial | check with a dot, "Done, 3 pages failed" | finished with failed items | — | — | — | yes (the failed items) | yes | yes |
| skipped | dash | an item or step the plan left out ("already done", "left out") | — | — | — | — | (with its run) | (with its run) |
| resuming / retrying | spinner, the word in the tooltip | a Continue or Restart taking effect; momentary | — | yes | — | — | — | — |

Transitions the engine makes by itself: queued → waiting for a slot → running (the lane); running → pausing → paused (Pause);
running → stopping → stopped (Stop); running → done, partial or failed (the work); pausing → done or failed (the item it was
on ended it); queued or waiting for a slot → paused or stopped directly (Pause or Stop before it ran); at the open every
unfinished row → paused "Stopped when Fichero quit", a pausing one → paused keeping "Paused by you", a stopping one → stopped.
Transitions only a person makes: paused → queued (Continue; then waiting for a slot or running as the lane has room); stopped,
failed or partial → queued for the items not done (Restart; never the items done); any → archived (Archive, Put Back restores);
any → deleted (Delete, Undo restores). Nothing else moves a row out of paused, failed, stopped or partial: not the open, not
automatic work, not a recipe re-trigger (decisions 14, 15).

**The Mail rule for several rows selected:** a verb is enabled when ANY selected row allows it; it is applied to those rows and
the rest are skipped, and the status bar says how many ("Deleted 4 · 1 running, skipped"). A menu item not applicable to the
selection is disabled, never hidden; the row's own button is absent when its state has no verb.

## The one column table and the one verb list

The table has these columns and no others (owner: less is more; one place defines them, the four earlier bullets defer here):

| Column | Default | Source | Says |
|---|---|---|---|
| Source glyph | on | `started_by` → `ActivityMonitorRow.source` | a person, automatic, a recipe's step, a schedule (word in tooltip) |
| Name | on | `name`, `ran_on` | "Run the recipe: Letters" · "Register 3 · 120 pages"; names are exempt from the word budget (middle ellipsis) |
| State | on | `state` + `reason` | ONE glyph; a failed row: red X + ≤ 8 words + the fix button |
| Trail | on | `stages` | "Import ✓ → Segment ✓ → Read ▶ 34/120 → Names ·" (the one progress; no stage bar, no subtitle) |
| Time | on | `started_at`, `seconds`, `estimate_seconds_left` | time left while running, duration when ended |
| Cost | on | `cost_usd`, the estimate | "$0.42 · ~$1.10 more"; blank for local work; "Not priced" when a call has no price |
| Model | off | `model` | the stage's model or provider (the runtime: Kraken, cloud, local) |
| Started by | off | `started_by` | the word (the glyph column carries it by default) |
| Started | off | `started_at` | the clock time |
| Kind glyph | off | `task_type` → `kindSymbol` | read, segment, names…, with the word in the tooltip |

Verbs, ONE list, the same in the context menu, Project › Activity and the row's one button: **Pause**, **Continue** (never
"Resume Run"), **Stop**, **Restart**, **Archive**, **Put Back** (archived rows), **Delete**, **Show in Activity**, **Copy Link**;
plus the table's: **Group by Run / File**, **Show Archived**, **Archive Finished…**, **Archive Failed**. The row's one button is
the primary fix on a failed row, else the state verb (Pause / Continue / Restart); everything else is in the context menu.
Undo covers Delete and Archive (in session; the engine's two actions are undoable); Pause has no Undo (Continue is its undo).

## Behaviors

- `activity.pane.is-a-pane-kind` — **[OK]** (superseded in part 2026-12-10 by `activity.main-window.no-pane-kind` and `activity.main-window.no-sidebar-mode`: no main window offers or mounts the pane and the sidebar has no Activity mode; what stays is the kind the Activity window is built from) (built #6441: `PaneKind.activity`, the head's kind switcher, the sidebar's Activity mode shows the pane; #6441, decision 1; `panes.head.kind-switcher-everywhere`, `modes-to-panes.md`) `PaneKind` gains `.activity`: any pane can become Activity from its head's kind switcher, an Activity pane can be split, moved, saved in a workspace and restored like the others (`PaneList`, `PaneConfig`), and its `PaneScope.libraryId` says whose work it shows (nil: every open library merged, the project label as a prefix, `activity.window.project-prefix`; a library: that one). The sidebar `.activity` mode is RE-HOMED onto it: choosing Activity in the sidebar shows an Activity pane where the mode's job list stood, `ActivityJobsView` and the "activity-browser" opening selection are deleted, and the mode's selection is the pane's. Acceptance: a Reader pane switched to Activity shows the table scoped to the window's library; the workspace saved and restored has an Activity leaf; the sidebar's Activity shows the same pane. *Test:* `fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneKindTests.swift`, the existing `PaneHeadKindSwitcherParityTests.swift`.
- `activity.pane.one-outline-table` — **[OK]** (built #6441: the flat two-level table, the remembered disclosure, double-click discloses, sortable columns (Name, State, Time, Cost, Model, Started), pages under a multi-page file (a page node's `file_id` and `file_name`, 2026-11-27); #6441, decision 2; REVISED by the review 2026-11-13 night: flat and two levels) the pane's content is ONE outline table over the one job model, FLAT (no NOW / UP NEXT / DONE TODAY / History / background section rows: sorted by state then start, at most View › Group by State), TWO levels: a run row (or a job of its own) and, under a disclosure, its FILES (a document with its page count, pages under a further disclosure only for a multi-page document; a file row is one distinct `document_id` among the page nodes of the run's tree, in the tree's order, its state the worst of its pages' (failed over running over waiting over done) and its count the pages under it; a run whose tree names no document has no disclosure); steps and versions live in the Inspector (`activity.pane.versions-are-siblings` moves there); the columns and verbs are the one table and list above (no stage bar, no subtitle: the trail is the one progress; `errors` folded into state), sortable, the disclosure state remembered per row and per pane; a single click selects (multi-select as in Finder), a double-click DISCLOSES the row and selects it (one wording; decision 8); the context menu is the one verb list. The table is `ActivityMonitorWindow`'s `Table` moved into the pane kind, reading the same store (`ActivityStore+RunTrees`), not a new view. Acceptance: a recipe run over three documents opens to three file rows, a 120-page register to one file row that opens to its pages; the failed page's reason reads on its row; the disclosure state survives a window close and reopen; no section header row exists. *Test:* `fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneOutlineTests.swift` (`aMultiPageFileIsOneRowOverItsPages`), `fichero-server/tests/unit/execution/test_a_page_names_its_file_6441.py`, the existing `ActivityTableTests.swift`.
  Built (2026-11-27): pages under a multi-page file, which needs the engine's page nodes to name their document.
- `activity.pane.versions-are-siblings` — **[OK]** (built #6441: the versions in the Inspector for a run or file row, the one that counts marked, a one-page retry its own version; #6441, decision 3; `activity.retry.page-within-run`, `activity.retry.one-row`, `activity.run.record-keeps-all-history`) (shown in the Inspector's Activity section for the selected run, not as table rows: `activity.pane.one-outline-table`) when a step ran more than once — a Restart, Read Again, Use Next Candidate (`useNextCandidate`), a re-run with another model or settings — each run of it is a VERSION row, a SIBLING under the step (newest first), with its model (the card id), its version (the card id's `@version`, else the attempt number), its result (pages done, failed, the measured figure when the step has one), its time and its cost; the version whose results COUNT is marked ("counts"); the versions come from the job tree's attempts and the run record (`page_retry` marks a retried page, `run_account` prices each attempt), never from a second tree or a second read. Acceptance: a step read twice with two models shows two sibling rows naming each model, the second marked counts; retrying one failed page adds a version row holding that one page. *Test:* `fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneVersionsTests.swift`, the existing `ActivityTableTests.swift`.
- `activity.pane.group-by-run-or-by-file` — **[OK]** (built #6441: the two groupings over the same rows, a selected file kept selected across the switch; #6441, decision 4) (superseded in its control by decision 23: the **Runs** and **Files** tabs of the window's toolbar, `activity.window.toolbar-tabs`; the grouping below is unchanged) ONE switch, **Group by: Run | File**, over the SAME data, a new pane opening BY RUN (decision 4, decided) with By File one click away: by Run is the outline above (a row and what it works on, `activity.pane.children-are-what-it-works-on`); by File lists each FILE (page or document) the scope's runs touched, a file row showing what runs on it NOW and expanding to its PATH THROUGH THE STEPS in run order (step › version, each with model, version, result, time, cost, the counting version marked), so a person reads a page's whole history in one place; the switch is per pane, remembered, and the selection survives it (the selected page stays selected in the other grouping); the data is the run trees and per-page states the store already holds (`loadRunTree`, `GET /api/activity/jobs/{id}/pages`) joined by document id in the app; for history older than the loaded trees the pane reads the runs that touched a file through `GET /api/activity/jobs` with a `document_id` filter — the ONE provisional contract point of this spec, one query parameter on an existing route, added only if the app-side join is too slow on a 100k-page library. Acceptance: Group by File on a project with two runs shows a page with two steps and, under the read step, the two versions with their models; switching back to Run keeps that page selected. *Test:* `fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneGroupByFileTests.swift`, the existing `ActivityTableTests.swift`.
- `activity.pane.inspector-shows-the-selected-row` — **[OK]** (built #6441: `ActivityInspectorSection` in both Inspectors, the pick it is given a pure function (`ActivityPane.pick`); #6441, decision 2; `activity.details.one-view`, #5561) the EXISTING Inspector column shows the selected row in an **Activity** section that IS the one details view (`ActivityDetailsView`: heading, state and why, stage bar and page grid for a run, pages done and failed with Read Again, what it made, details and log disclosures, resources, actions), mounted there and nowhere else: the Activity Detail window (`FicheroApp.swift:694`) and the details' mounts inside the window and the sidebar mode go; selecting a run, a step, a version or a file shows its details; with nothing selected the section shows nothing (`activity.window.no-empty-prose`); a main window's Inspector does not show the section (owner 2026-12-10, `activity.main-window.no-inspector-section`; until that is built it shows it while an Activity pane holds the focus); the Inspector's other sections stay for a selected page (so a file row's Inspector shows the page's own sections too). Acceptance: selecting a version row shows its heading, model and pages in the Inspector; selecting nothing shows an empty section; no Activity Detail window exists. *Test:* `fichero/Tests/Unit/general/Views/Activity/Pane/ActivityInspectorSectionTests.swift` (the section per row kind, the empty state), the existing `ActivityDetailsTests.swift`.
  Built (2026-11-27): ActivityInspectorSectionTests.swift, the test for the section per row kind and the empty state (the section itself is built).
- `activity.window.is-the-pane-plus-inspector` — **[OK]** (built #6441: one window, the pane plus `.inspector`; the popover's Show and Open Activity focus an Activity pane already in the window, else open the window; #6441, decision 1) the generic Activity window (Window › Activity, ⌥⌘0 kept in the command table) is ONE Activity pane plus the Inspector column, built from the pane kind with a `PaneList` of one leaf, not a view tree of its own: `ActivityMonitorWindow`'s body becomes the pane; its selection is the window's ONE selection: the Activity window is a single `Window` scene, so its selection is the one `ActivityWindowSelectionState` (Show in Activity writes it, then opens the window); the toolbar status item's popover stays the summary (`activity.popover.summary`) and its Show opens this window (owner 2026-12-10, `activity.main-window.opens-the-window`: no main window holds an Activity pane to reveal, and `WindowState.activityPick` goes with `activity.main-window.no-inspector-section`). Acceptance: the window's view tree is a pane list with one Activity leaf and the Inspector; Show in the popover brings the window forward. *Test:* `fichero/Tests/Unit/general/Models/ActivityPane/ActivityWindowIsAPaneTests.swift`.
- `activity.pane.history-kept-and-filterable` — **[OK]** (built #6441: one filter field, the tokens kept per pane; #6441, decision 5; `activity.window.history-group`, `activity.run.record-keeps-all-history`) history is KEPT (every ended run, of any kind, in the same flat table after the live rows, as the engine's `group: "earlier"` already marks it; no History section row; Archive Finished… and Archive Failed hide it, `activity.pane.archive-old-runs`) and FILTERABLE through one filter field in the pane header that takes tokens as Finder's search does — recipe, step, model, state, date (a day or a range), file, started by — combined with AND (typed as `key: value`, the value matched case-insensitively as a substring of the row's name, step trail, model, state words, file names or starter; `date:` takes `today`, `YYYY-MM-DD` or `YYYY-MM-DD..YYYY-MM-DD` against the row's start; text with no key matches the name; an unknown key is plain text), applied to both groupings, per pane and remembered; the engine's existing filters serve what they can (`GET /api/activity`'s `types`, `since`, `until`, `search`; the job list's kinds) and the rest is filtered in the app over the loaded trees; a filter that hides everything says "No activity matches" in one line. Acceptance: the token "model: Kraken" with "state: failed" shows the one failed Kraken version and its page; clearing the tokens shows everything; the tokens survive a relaunch. *Test:* `fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneFiltersTests.swift`, the existing `ActivityHistoryGroupTests.swift` and `test_activity_order_live_run_first.py`.
- `activity.pane.run-automatically-is-a-setting` — **[GAP]** **[SUPERSEDED]** by `activity.pane.automatic-work-setting-and-row-verbs` (owner rulings 2026-11-14 afternoon) (#6441, owner ruling; `activity.window.background-group`, `activity.recipe.declares-automatic`) **Run Automatically** is a SETTING, not a toolbar mode: in Settings › General a plain label **Run automatically** with one sentence under it ("Fichero processes new and changed pages in the background: thumbnails, text, names and search."), and the same in each project's settings with "Use the app's setting" as its default (the project's answer wins when set); the toolbar's `ActivityModeButton` goes. The pane only SHOWS the state as one line at the top of its background section ("Running automatically" or "Automatic work is paused") and offers the two verbs there and in the command table, worded so that neither can be read as the other: **Pause Automatic Work** / **Resume Automatic Work** for the background lane, **Pause Run** / **Resume Run** / **Stop Run** on a run row (the one button's titles, `activity.window.one-button`), never a bare "Pause" or "Run" anywhere in Activity. Acceptance: turning the setting off in Settings shows "Automatic work is paused" in every Activity pane and no background row starts; the run row's button reads "Pause Run"; the background line's reads "Pause Automatic Work". *Test:* the superseding line's, `activity.pane.automatic-work-setting-and-row-verbs`.
  Superseded (2026-11-23): by activity.pane.automatic-work-setting-and-row-verbs (owner rulings 2026-11-14).
- `activity.pane.automatic-work-setting-and-row-verbs` — **[PARTIAL]** (built #6441: Settings › General's switch, "Automatic work paused" in the status bar, Project › Activity's Pause / Resume Automatic Work, the toolbar's `ActivityModeButton` gone; not built: the project's own setting; #6441, owner ruling; `activity.window.background-group`, `activity.recipe.declares-automatic`) **Run Automatically** is a SETTING, not a toolbar mode: in Settings › General a plain label **Run automatically** with one sentence under it ("Fichero processes new and changed pages in the background: thumbnails, text, names and search."), and the same in each project's settings with "Use the app's setting" as its default (the project's answer wins when set); the toolbar's `ActivityModeButton` goes. The pane has no section rows (`activity.pane.less-is-more-table`), so it SHOWS the state only as the last item of its one status bar while automatic work is paused ("Automatic work paused"; nothing while it runs) and offers the two verbs in the command table, worded so that neither can be read as the other: **Pause Automatic Work** / **Resume Automatic Work** for the background lane; a row's verbs are the one verb list's (**Pause**, **Continue**, **Stop**, **Restart**), whose help and accessibility label name the row ("Pause Letters"). Acceptance: turning the setting off in Settings shows "Automatic work is paused" in every Activity pane and no background row starts; a running row's button reads Pause and a paused one's Continue (never Resume); the command reads "Pause Automatic Work". *Test:* `fichero/Tests/Unit/general/Models/RunAutomaticallySettingTests.swift`. Supersedes `activity.pane.run-automatically-is-a-setting`.
  Not built (2026-11-23): the project's own setting.
- `activity.pane.commands-through-the-table` — **[PARTIAL]** (built #6441: the verbs in Project › Activity through the focused pane, Pause / Resume Automatic Work, Show in Activity in a page's context menu and File menu, View › Activity ▸; not built: Copy Link, which waits on `profile.links.one-link-two-forms` (#6439); #6441; `menus.one-command-table`, `menus.chords-are-standard-mac`, #6435) every Activity verb lives in the one command table and acts on the Activity window's selection (the pane is in that window only, decision 43): Window › Activity (⌥⌘0, kept); Project › Activity › Stop, Read Again (as built, `menus.project.activity-stop-read-again`, now on the pane's focused selection); Pause / Continue, Restart, Archive, Put Back, Delete, Pause Automatic Work / Resume Automatic Work, **Show in Activity** (from a page or folder's context menu: reveals the file's row in Group by File), **Group by Run** / **Group by File** and **Show Archived** (View › Activity ▸, no chord), Archive Finished…, Archive Failed, Copy Link (the row's deep link, `profile.links.one-link-two-forms`); each appears in the menu bar, the pane's context menu and the Inspector's actions from the one definition; no new chord (the uniqueness test is the judge). Acceptance: the command table lists each verb once with its surfaces; Show in Activity on a page reveals its file row; the uniqueness test passes unchanged. *Test:* the existing `MenuShortcutUniquenessTests.swift`; `fichero/Tests/Unit/general/Models/ActivityPane/ActivityCommandsTests.swift`.
  Not built (2026-11-23): Copy Link, which waits on profile.links.one-link-two-forms (#6439).
- `activity.pane.one-glyph-per-state` — **[OK]** (built #6441: `ActivityPane.glyph`; #6441, decision 8) every row's STATE is ONE glyph, the system's where one exists, never a word beside it: waiting a hollow circle, running the indeterminate spinner (`ProgressView` circular, the Mac's), done a GREEN check in a filled circle (decision 26), failed a RED X in a filled circle, paused the pause glyph, stopped the stop glyph, skipped a dash; the glyph carries the state's name as its accessibility label and tooltip, so the word exists for VoiceOver and hover only; no timestamp is written as text where a glyph or a bar says it (a running row shows its spinner and its trail, or "12 of 40" when it has no stages, not "started 14:02"; a done row shows its check and ONE time, the duration or the finish time by the column's choice, never both; "about 12 min left" stays, as the one time of a running row). Acceptance: a row in each of the seven states shows the glyph and no state word; a running row has no timestamp text; VoiceOver reads "running" on the spinner. *Test:* `fichero/Tests/Unit/general/Models/ActivityPane/ActivityStateGlyphTests.swift`, the existing `ActivityTableTests.swift`.
- `activity.pane.default-columns` — **[OK]** (built #6441: six on, four in the header menu, kept per pane; #6441, decision 8; REVISED by the review: Cost ON, the owner asked twice) the table's columns and their defaults are the one column table above (source glyph, name, state, trail, time, cost on; model, started by, started, kind glyph off, and the Cost and Where tabs' tokens, to finish, runs on, lane), each a plain toggle in the header's menu (right-click, as every Mac table), remembered per pane; the Inspector shows every fact for the selected row, so nothing is lost by hiding a column. Acceptance: a fresh pane has the six default columns; turning Model on in the header menu adds it and survives a relaunch; the Inspector shows the model whether the column is on or off; the Steps cell counts only work of more than one item, never "0 of 1" or "1 of 1" (the state glyph says it; #6588, 2026-11-14 night). *Test:* `fichero/Tests/Unit/general/Models/ActivityPane/ActivityDefaultColumnsTests.swift`, the existing `ActivityTableTests.swift`.
- `activity.pane.error-row-shape` — **[PARTIAL]** (built #6441: the red X, the one line, the one fix button, pages failing for one reason said once with their count; not built: Download (the fix button opens Settings); #6441, decision 8; `runtime.errors-are-typed`, `designer.budget.refusal-offers-the-fix`, `source.recipe.check-names-every-fault`) a failed row is a RED X, ONE SHORT LINE (the typed refusal's sentence, cut to the text budget: "Qwen 2 VL is not downloaded", "No key for OpenRouter", "Page image unreadable"), and the FIX the refusal itself offers as the row's ONE button (its primary action; the other offers — Download, Add Key…, Read Again, Use Next Candidate, Skip Page, the offers the engine's typed errors and the recipe check already carry, never invented in the view — in the context menu and the Inspector), with the full reason, the log and the stack a disclosure in the Inspector on demand; several failed pages under one step collapse to one line with the count and one set of fix buttons when their refusal is the same. Acceptance: a step whose model is missing shows the red X, the one line and Download; a run with twelve pages failing for the same reason shows one error line with "12 pages" and Read Again; the Inspector has the full text. *Test:* `fichero/Tests/Unit/general/Models/ActivityErrorRowTests.swift`, the existing `ActivityDetailsTests.swift`.
  Not built (2026-11-23): Download (the fix button opens Settings).
- `activity.pane.text-budget` — **[OK]** (built #6441: every cell held to eight words, no sentence; #6441, decision 8; the app-wide rule `menus.less-text-more-indicator`) a row is a LINE, never a paragraph: a word is a whitespace token; the NAME cell is exempt (a file's or recipe's name is cut with a middle ellipsis, as Finder does); a state line at most EIGHT words ("7 of 20 pages · about 12 min left"), an error line at most EIGHT words, no cell holds a sentence (no full stop inside a row), counts as figures with units ("3 pages", "2.1 MB", "$0.04"), no "Currently", "Successfully", "Please"; anything longer belongs in the Inspector. The budget is a test over the row model's strings, not a guideline. Acceptance: every row the fixture trees produce passes the word counts and holds no full stop; a failure's row words are the kind's own ≤ 8-word column (`run.fail.kinds-table`), never a sentence cut at a word boundary; the full sentence is in the Inspector. *Test:* `fichero/Tests/Unit/general/Models/ActivityPane/ActivityTextBudgetTests.swift`, the existing `ActivityRowSubtitleTests.swift`.
- `activity.foreground.rank-on-the-row-and-the-pick` — **[OK]** (#6442; the engine half of the former Activity spec Step 1.14, #6352, made concrete: `activity.foreground.open-jumps-the-queue`, `.order-is-the-views`, `.drops-back-when-moved-on`, `.background-never-starved`) the page IN VIEW is processed first. Facts read in the engine (not run): the one job model has no queue rank; the waiting reads order by `created_at` (`execution/jobs.py` 1149, 1348, 2523, 2769), FIFO apart from the `watched` flag (`activity.throttle.watched-first`: first in its lane, utility QoS, `jobs.watched`); `priority` in `execution/throttle.py` is the COMPUTE priority of a job once it runs, not its place in the queue; `enqueue` (jobs.py 1298) has `run_after` and `watched` but no rank, and REUSES a job of the same kind and subject already waiting. The ONE engine addition, the same one Step 1.14 names: `foreground_rank INTEGER DEFAULT 0` on the jobs row (an `ALTER TABLE … ADD COLUMN IF NOT EXISTS`, as `watched` was added), the lane's pick `ORDER BY foreground_rank DESC, watched DESC, created_at`, and the bump an UPDATE of the EXISTING waiting jobs of the page in view — never a new row, never a re-run of done work (a done job is reused as today) — ranked in STEP ORDER so the page's pipeline completes in sequence: the thumbnail and working rendition, then Find Regions, Find Lines, the Reader (the pipeline order `KINDS` declares; the page in view highest, then its neighbours as 1.14's view order says). The rank is REVERTED to 0 when the person moves on (the client's next set replaces it) or when the set EXPIRES (1.14's 90 s without a heartbeat), and it never starves the rest (1.14's one pick in four and the five-minute age). The app tells the engine the page in view through the one report Step 1.14 defines (`PUT /api/activity/foreground`, the Preview, the browser and the Activity selection feeding one reporter, 300 ms settle, 30 s heartbeat): no such event exists today (checked: no view, focus or foreground route in `api/routes`), so that one route is the only API, and it is 1.14's, not a second one. Acceptance: page 23 opened in the Preview with its Find Lines and reading waiting: both rows get a rank above 0 with Find Lines ahead of the reading, the lane's next pick is Find Lines for page 23, and the row already done for the page is not touched; the person opens page 60: page 23's waiting rows return to 0 on the same call; a bulk run behind it still advances one pick in four. *Built 2026-11-16:* `foreground_rank` on the jobs row; `PUT /api/activity/foreground` `{client, items: [{subject, rank}]}` (`jobs.set_foreground`): the client's set replaces its last, every WAITING job of a page in any live set is ranked 10,000 less 100 a view place less its step place (`KINDS`' order), everything else back to 0, never a new row; a set not reported for 90 s lapses (`expire_foreground`, looked at by the lane); the lane's pick orders by the rank after the person's handed-in work, across projects too; after three foreground picks, or once a job has waited five minutes behind them, one pick goes to the oldest job that is not foreground. The app reports the Preview's page, the one before and the five after (`PageInViewReporter`, 300 ms settle, 30 s heartbeat). *Test:* `fichero-server/tests/unit/execution/test_page_in_view_first_6442.py::test_the_waiting_rows_of_the_page_in_view_are_ranked_in_step_order_and_nothing_else_moves`, `::test_the_lanes_next_pick_is_the_page_in_view`, `ActivityForegroundGlyphTests.swift` (`report`); the existing `test_person_started_work_goes_first_5820.py::test_a_queued_person_started_job_starts_before_background_work_queued_earlier` and the jobs suite still pass.
- `activity.foreground.one-glyph-not-words` — **[OK]** (#6442, decision 8; supersedes, for the pane, the wording of `activity.foreground.shown-in-activity`) the Activity pane shows the jump with ONE INDICATOR and no sentence: a bumped waiting row carries the "in view" glyph (an eye, `eye.fill`) beside its state glyph and moves up to its pick place in the lane's order; the tooltip and the accessibility label carry the words ("Next: the page in view"); the status bar counts it in figures ("3 for the page in view · 212 more"), within the text budget; a row that dropped back loses the glyph and nothing else changes. Acceptance: with page 23 in view its two waiting rows show the eye and sit first in their lanes; moving to page 60 moves the eye; no row text changes. *Built 2026-11-16:* the listed row carries `in_view` (its waiting jobs ranked for the page in view) and lists them first as the lane picks; a waiting row with any draws `eye.fill` beside its state glyph, "Next: the page in view" only in its tooltip and for VoiceOver; the pane's status bar and the window's Runs figures say "2 for the page in view · 215 more". *Test:* `fichero/Tests/Unit/general/Views/Activity/Pane/ActivityForegroundGlyphTests.swift` (`eye`, `figures`), `fichero-server/tests/unit/execution/test_page_in_view_first_6442.py::test_the_listed_row_counts_its_jobs_for_the_page_in_view_and_lists_them_first` (the listed row's count and order), the existing `ActivityTableTests.swift`.

### Ruled 2026-11-13 night: the table that says what ran on what, nothing starts by itself, one cap, one window

- `activity.launch.nothing-starts-one-alert` — **[OK]** (#6584, decision 14; supersedes the auto-resume of `activity.run.quit-pauses`
  and the "Interrupted; carries on" requeue of `jobs.resume`, `activity.relaunch.only-running-work-resumes`) after a quit, crash or
  engine restart the open STARTS NOTHING. Engine: on library open every unfinished row no live lane thread owns (running, waiting,
  pausing, a workflow run the quit paused) becomes `paused` with the line "Stopped when Fichero quit" (a row already paused by a
  person or for a cause keeps its own line; a row set aside, failed, stopped or done is not touched; a deleted row ends, as
  `activity.window.delete-any-row` says); the lane is not woken for them; `GET /api/activity/stopped-at-quit` lists them (id,
  name, what it ran on, how far, when it stopped) for the alert, and `POST /api/activity/stopped-at-quit/continue` with `ids` (or
  `all: true`) lets the chosen ones go (the stored pause lifted, the lane woken), answering what it let go. The automatic kinds
  (thumbnails, embeds, names) are unfinished work too and wait with the rest; new material arriving after the open is new work
  and runs by the Run Automatically setting. App: ONE alert at launch when the list is not empty, titled by the count ("3 runs
  were stopped when Fichero quit") with each row's name and what it ran on, and three buttons: **Leave Paused** (the default,
  nothing runs; the rows stay paused in Activity with Continue), **Choose…** (opens Activity with those rows selected) and
  **Continue All**; the alert shows once per LIBRARY OPEN, deduplicated by row id (a project opened mid-session with quit-stopped rows gets its alert too); the automatic kinds are rolled into one line ("… and background work: 412 thumbnails, 80 embeds") and Continue All includes them; 400 paused thumbnail rows never hold the heavy work behind them (`activity.lane.no-wait-on-a-job-that-will-not-run`: the thumbnails-first hold reads paused rows as not coming). The list route is a convenience over `GET /api/activity/jobs` (paused rows with the quit reason); the continue route is the one batch verb decision 7 allows, a single row's Continue being `PUT /jobs/{id}/paused`. A rescan of a synced folder at open may RECORD what arrived but starts no recipe run: new material found at open is one more line of the alert ("12 new files in <folder>") with the same three buttons. Acceptance (engine): a library with rows running, waiting, pausing, failed,
  done and a quit-paused workflow run is opened by a fresh engine; with the lane's pick stubbed, no pick is requested (not a sleep), the running, waiting, pausing and quit-paused ones read `paused` "Stopped when Fichero quit", the failed one is failed
  with its reason, the done one done; the list route names exactly the four; continue with two ids starts those two and leaves
  two paused. Acceptance (app): the alert's default action sends nothing and the rows stay paused; Continue All posts
  `all: true`. **Built (2026-11-13 night):** engine `jobs.resume` pauses every unfinished row with `QUIT_REASON` (the
  set-aside after three interruptions is gone with the requeue), `jobs.stopped_at_quit`, `jobs.continue_after_quit`,
  `resume_quit_paused_runs` resumes only the thread ids the person chose (the launch passes none), the two routes; the
  contract regenerated. App: `StoppedAtQuitAlert` (title, message, Leave Paused default, Continue All) mounted over the main
  window by `StoppedAtQuitAlertModifier`, asked once per project as it opens; Choose… opens the Activity window; the automatic
  kinds roll into one line ("and background work: 412 thumbnails, 80 embeds") and a held folder read into "New files in a
  synced folder" (the review's answers, 2026-11-14). Choose… opens Activity with the stopped rows selected
  (`ActivityWindowSelectionState.revealAll`, 2026-11-14 night). **Built (2026-11-27):** the folder's name on the
  new-material line: the listed item carries `folder` (the last part of the tied folder's path, never the path) and the
  alert writes one line per folder, "New files in inbox", with no count (the held read has not looked at the files);
  *test:* `test_rescan_at_open_holds_for_the_alert_6584.py::test_the_alerts_item_names_the_folder_by_its_name_never_its_path`,
  `ActivityLaunchAlertTests` (`newMaterialNamesItsFolder`, `theFolderComesFromTheEngine`).
  *Changed 2026-11-21 (#6732, owner: interrupted runs resume from the launch alert):* a workflow run a crash or engine stop
  cut off (no quit to pause it) is listed too when it has a checkpoint: the open holds it `paused`, its record and rows
  saying "Paused: the engine stopped at HH:MM; Resume carries on from its last finished page"
  (`run_account.mark_interrupted_runs`, `held_at_open`), its documents not settled. One item per run: a recipe's step run is
  not listed on its own; its recipe's row is, and that row's Continue lets the recipe adopt the held step run
  (`awaiting`) rather than start a new one. Continue resumes the run from its checkpoint; a resume that cannot proceed
  ends the run failed with the reason (`_fail_held_run`: record and rows failed, documents settled). A run with no
  checkpoint is still failed "Interrupted: …" at the open. A queue whose only unfinished rows are held reads "held",
  never "stalled" (`jobs.queue_state`). *Test:* `fichero-server/tests/unit/api/test_interrupted_run_held_at_open_6732.py`,
  `fichero-server/tests/unit/recipes/test_held_recipe_continues_from_the_alert_6732.py`,
  `fichero-server/tests/unit/recipes/test_every_stage_resumes_after_a_stop_1134.py`.
  **Ruled 2026-11-14 evening (owner, looking at the alert):** a FOURTH button, **Delete All** (destructive, last): every
  listed row deleted through the one `job.delete`, one step on the window's stack, so Edit › Undo puts them back paused. With
  no run among the rows the title says what was stopped ("Background work was stopped when Fichero quit"), never "0 runs",
  and the line drops its "and". **Built the same evening** (`StoppedAtQuitAlert.deleteAll`, the title by kind); *test:*
  `ActivityLaunchAlertTests` (the title and the line; Delete All's step since 2026-11-14 night). Seen in the Dev Local
  build at a relaunch: the alert showed, nothing was picked (2 embeds, 2 thumbnails held). **Fixed 2026-11-14 night:** the
  SwiftUI alert showed only three buttons on the Mac and dropped Delete All (its sheet held Leave Paused, Choose…, Continue
  All); on the Mac the alert is now an `NSAlert` sheet with the four answers of `StoppedAtQuitAlert.Choice` in order, Delete
  All destructive (`ActivityLaunchAlertTests.fourAnswers`, `chooseOpensActivity`). Picture at a real relaunch after a Kraken
  run was stopped by the quit: `docs/assets/activity-pane/launch-alert.png`. Delete All went to NO undo stack: the alert
  is mounted above the window's environment, where no `WindowSteps` is injected; it now takes the front window's steps
  (`ActivityLaunchAlertTests.deleteAllIsUndoable`). Real round trip the same night: Kraken run on 60 pages → quit → engine
  restart → the run `paused`, nothing picked → Delete All → the run gone → Undo ("Delete Row", the Debug verb `undo step`
  because the screen was locked) → the run back `paused`, "Paused: the app quit" with Continue
  (`docs/assets/activity-pane/pane-paused-at-quit.png`).
  *Tests:* `fichero-server/tests/unit/jobs/test_launch_starts_nothing_6584.py`,
  `fichero-server/tests/unit/jobs/test_launch_to_continue_end_to_end_6584.py` (quit with running, paused, waiting, automatic
  and new-material work → open → nothing picked → all listed → Continue two → only those two run),
  `fichero-server/tests/unit/jobs/test_rescan_at_open_holds_for_the_alert_6584.py`,
  `fichero-server/tests/unit/jobs/test_relaunch_resumes_only_running_work_6584.py`,
  `fichero-server/tests/unit/workflows/test_quit_paused_runs_resume_5357.py` (inverted: they stay paused),
  `fichero/Tests/Unit/general/Models/ActivityLaunchAlertTests.swift`.
  *Changed 2027-01-01 (#9587, ruled by the owner):* the alert is for work THIS app's own engine stopped at quit. When the app is
  connected to a remote engine it asks no library and shows no alert, whatever that engine's jobs are (running, paused or
  stopped); the remote library's jobs show their live state (running, paused, stopped) in the normal Activity display, read from
  that library's activity, and a connect never offers to pause, continue or delete another machine's work. With the own engine,
  a library whose jobs are running gets no alert, and one with jobs stopped at quit gets the alert listing only those.
  *Tests:* `ActivityLaunchAlertTests` (`runningJobsGiveNoAlert`, `onlyTheStoppedJobsAreListed`, `aRemoteEngineGetsNoAlert`).
- `activity.run.failed-is-never-requeued-by-itself` — **[OK]** (#6584, decision 15) a row that ended `failed` or `stopped` is run
  again ONLY by a person's Restart (the row's, the alert's, Read Again): not by the open (above), not by automatic work (the open's
  derivative recovery skips a document whose derivative failed, built in `jobs`/`derivatives` 2026-11-13; a recipe's automatic
  start runs only over material that ARRIVED, never over pages whose last run failed), not by a recipe that finds its awaited step
  run gone (`pause_recipe`: the recipe stays paused and says "Its step's run is gone. Continue to run that step again", instead of
  re-queueing it by itself), and not by a lane's attempts counter (`MAX_ATTEMPTS` applies to interruptions, and an interruption
  now pauses). Acceptance: a library with yesterday's failed recipe run, a failed thumbnail and a recipe parked on a step run that
  was deleted is opened and left for a minute with Run Automatically on: no new row, no model call, the failed rows unchanged, the
  parked recipe paused with the line above. **Built (2026-11-13 night):** the open touches no failed row; a document whose
  derivative failed is not queued again at open, and the failure is LOUD: a thumbnail or embed that cannot be made ends its
  job failed with a plain sentence and its fix ("The thumbnail for page.png could not be made. Try again, or open the file to
  check it is a readable image."), the raw error kept on the document for Copy Details (`derivatives.DerivativeFailed`); a
  rescan at open holds the synced folder's read for the launch alert instead of importing and starting a recipe run
  (`sync_folder.rescan(hold=True)`, `jobs.NEW_MATERIAL_REASON`). **Built (2026-11-28):** a recipe parked on a step run whose
  row is gone ends paused with the line above, at the open (`jobs.resume`) and when the lane takes it up (`jobs.JobPaused`,
  `recipes/runner._hold_if_step_run_is_gone`; before, the missing run read as a failed step and the recipe went on to its
  next steps); Continue runs that step again. *Tests:*
  `fichero-server/tests/unit/execution/test_failed_is_never_requeued_6584.py` (the acceptance: the open, the lanes left to look),
  `fichero-server/tests/unit/importers/test_derivative_failures_are_loud_6584.py`,
  `fichero-server/tests/unit/jobs/test_rescan_at_open_holds_for_the_alert_6584.py`,
  `fichero-server/tests/unit/jobs/test_relaunch_resumes_only_running_work_6584.py` (the failed and derivative halves).
- `activity.run.never-repeats-done-work` — **[PARTIAL]** (#6584, decision 18; the owner's standing rule that every model call reuses an
  existing result for the same input and model first, `reviewer-no-model-reruns`) when a run continues (Continue after a pause or a
  quit, Restart on a failed run, a recipe re-run over the same pages) every page or item that already has a result for the same
  key — (step id, inputs fingerprint, model card id, settings hash: a prompt change is a new key) — is reused and marked skipped ("already done"), and only the
  missing or failed items go to the model; the run's counts say "6 reused · 4 read". Acceptance: a run over 10 pages whose model
  fails after 6, retried, makes exactly 4 model calls and ends done with 10 results; a second recipe run over the same 10 pages with
  the same model makes 0 calls. **Built (2026-11-13 night):** the Restart half, pinned: a run of 10 pages whose model
  fails after 6, retried from its row, makes exactly 4 calls (`read_again` over the pages not done) and the new run
  ends done with 4. **Built (2026-11-27), pinned:** a second run over the same ten pages with the same model makes 0 calls
  (the node cache; `::test_a_second_run_over_the_same_pages_with_the_same_model_makes_no_calls`), and a recipe started again
  reads no page twice (`split_done`; `test_recipe_cards_to_spec.py::test_source_recipe_done_is_not_redone`). Not built: the
  run's counts in words ("6 reused · 4 read"): a Restart is a new run over the pages not done, so its row counts 4. *Tests:*
  `fichero-server/tests/unit/jobs/test_continue_makes_only_the_missing_calls_6584.py`; the existing
  `fichero-server/tests/unit/recipes/test_recipe_cards_to_spec.py`,
  `fichero-server/tests/unit/recipes/test_embed_once_after_reading_6186.py`.
- `activity.limits.one-cap-per-kind-across-everything` — **[PARTIAL]** (#6584, decision 16; built in part: the lanes `LANES` in
  `jobs.py` cap jobs per lane (`remote` 2, `network` 4, `local-ml` 1 with `LOCAL_READS_CEILING` 4 for the loaded local
  model), `MemoryShortError` and the throttle hold local work by memory and battery; the per-provider cap across runs is built (below); NOT built: batches (`batch.py` `max_concurrent` 5 is per batch) and the
  workflow fan-out (`builder.py` semaphores are per process, not per provider) still keep their own semaphores beside it) ONE rule in the engine: a cap per kind of work that
  every path obeys because every model call and every page passes through the lane (`run_on_lane`) and the lane counts in flight
  per key — cloud calls per provider (default 8, the network lane's width, a setting `cloud_calls_at_once` 1–16 in Settings › AI with one sentence; the lane's own per-provider fairness is the finer rule for the work it runs), local
  model pages per loaded model by the machine (`reads_at_once_for_model`, memory-bound, 1–4), Kraken pages `kraken_pages_at_once`
  = 1 under 16 GB of RAM, 2 at or above (memory injected in tests), thumbnails 2, embeds 1; a batch or a fan-out of 500 pages queues 500 rows and the lane starts at most the cap; the rest read
  "waiting for a slot: 3 of 3 OpenRouter calls in flight"; the status bar counts "N running · M waiting". Acceptance:
  500 queued Kraken page jobs → at most the cap running at any moment over the whole run; 50 cloud calls across 3 runs to one
  provider → at most the provider cap in flight at any instant (a stub provider that records concurrency); a second provider's
  calls are not held by the first's cap. **Built (2026-11-13 night):** the per-PROVIDER cap, at the one retry layer every
  cloud call passes through (`circuit_breaker.call_with_breaker`: a threading semaphore per provider across every loop and
  thread, `PROVIDER_CALLS_AT_ONCE` 8 = the network lane's width, `FICHERO_CLOUD_CALLS_AT_ONCE` 1–16 until the setting exists;
  a call a lane thread runs is capped by the lane and takes no slot here; `calls_in_flight` for the words). Already there, verified 2026-11-14: the Kraken cap IS memory-bound in one place (`kraken_runtime.pages_at_once`:
  two pages for a person's run when memory holds two, else one; `test_kraken_page_gate_two_at_once.py`), and the local
  model's reads follow memory (`local_reads_at_once`, 1–4). Not built: the Settings › AI control, the "waiting for a slot"
  words on the row, the batch and fan-out semaphores folded onto the provider cap. *Tests:*
  `fichero-server/tests/unit/llm/test_one_cap_per_provider_6584.py`; the existing
  `fichero-server/tests/unit/jobs/test_kraken_page_gate_two_at_once.py`, `fichero-server/tests/unit/jobs/test_throttle.py`.
- `activity.limits.rate-limit-backs-off-then-pauses` — **[PARTIAL]** (#6584, #6354, decision 16; consistent with the former failure-alerts spec
  decision 2 and its `rate-limited` kind; from 2026-11-18 the pause path and the pause-or-fail rule for EVERY kind are
  `compute/runner-reliability.md` §1-2, which this line's rate-limit case is one row of; built in part: `circuit_breaker.call_with_breaker` backs off with jitter honouring
  Retry-After up to 120 s, `retry.py` marks the provider dead for 30 s; NOT built: the pause — today the page FAILS after the
  retries and the run ends failed or partial) a 429 or rate-limit answer backs off honouring Retry-After (exponential with jitter,
  capped at the table's cap), while the provider's whole cap is held (no other call to that provider starts during the back-off);
  `RATE_LIMIT_PAUSE_AFTER` (3) consecutive calls whose bounded back-off was spent on 429s PAUSE every run calling that provider,
  with the row words "OpenRouter is limiting how fast you can send" and the fix "Wait 2 minutes, then Continue" — the wait is
  `RATE_LIMIT_WAIT_SECONDS` = max(Retry-After, 60); the Continue button enables when it is up; there is NO automatic Continue (the
  back-off IS the automatic retrying) and the alert of `run.fail.alert-on-a-failed-run` for the `rate-limited` kind; never a tight loop (no two sends to
  a rate-limited provider less than Retry-After apart), never a silent requeue. Acceptance: a stub provider answering 429 with
  Retry-After 2 sees gaps of at least 2 s between sends, at most the cap in flight, and after `RATE_LIMIT_PAUSE_AFTER` spent calls the run reads paused
  with those words and that fix and nothing is sent to that provider until Continue; the run continued after the provider recovers makes only the missing calls. **Built
  (2026-11-13 night):** at the one retry layer (`llm/retry.resilient`) a slow-down whose bounded back-off is spent (the
  provider's Retry-After the floor of every wait) asks the run this call belongs to to pause and records the cause
  (`paused_for_rate_limit`); the run's paused record carries the `rate-limited` failure with the provider (`_finish_as_paused`),
  whose words are now "<Provider> is limiting how fast Fichero can send" with the fix "Wait a few minutes, then continue
  the run…" and a `resume` action; Continue on the recipe row clears the cause with the cap's (`forget_rate_limit_pause`); the
  provider's fail-fast mark keeps its K-in-a-row rule (#950). **Numbers built (after the review):** `RATE_LIMIT_PAUSE_AFTER`
  (3) consecutive spent calls before the pause, `RATE_LIMIT_WAIT_SECONDS` (60) as the floor of the wait the row asks
  (`wait_seconds` on the recorded pause), no automatic Continue. Not built: the row's inline fix button with its wait
  (`activity.pane.failure-with-its-fix-in-the-row`). **Built (2026-12-02), pinned:** the provider's whole cap is held during a
  back-off: a call that backs off from a 429 holds its provider until its wait is up, and no other call to it starts
  meanwhile (`circuit_breaker._hold_provider`, read in `_take_slot` by lane and non-lane calls alike;
  `::test_a_backing_off_provider_has_its_whole_cap_held_so_no_other_call_starts`). *Tests:*
  `fichero-server/tests/unit/llm/test_rate_limit_backs_off_then_pauses_6584.py`; the existing
  `fichero-server/tests/unit/workflows/test_paused_at_cap_event_6349.py`.
  **In-flight budget (#6671):** an OpenRouter 402 whose reason is `in_flight_budget_exhausted` is a slow-down like a 429: (1) it is retried after the in-flight calls settle and never opens the breaker; (2) it halves the in-flight cap for that provider (floor 1) and the cap rises by one per 4 answers back to its start; (3) when the retries are spent the run PAUSES with the `rate-limited` words and its Continue, the page is read again on Continue, no page is recorded failed and the systemic-error rule counts none; (4) a 402 with no such reason (no credit at all) stays fatal. Test: `fichero-server/tests/unit/workflows/test_in_flight_budget_6671.py`.
- `activity.limits.load-a-model-once` — **[OK]** (#6584, decision 17; built in part: `local_inference` keeps the engine's model
  server's one loaded model and the lane's `loaded_model`/`loaded_used_at` (`activity.lane.group-by-model`); to verify for Kraken:
  `kraken_runtime.py` loads per call) one loaded instance per model per engine, shared by every job that needs it: pages are fed
  to it from the lane's queue (grouped by model, as the lane already orders), it stays loaded while work for it waits and for
  `MODEL_IDLE_GRACE_SECONDS` (120) after, and is released when idle or when `MemoryShortError` asks; no path loads a second copy of a model the
  engine holds. Acceptance: 20 queued Kraken pages across 3 runs load the Kraken model exactly once (a counting stub loader) and
  release it once after the last; the same for the local reading model. **Already there, verified 2026-11-14 and pinned:**
  Kraken's resident cache (`kraken_runtime._resident` under `_LOAD_LOCK`: one segmenter, one reader template with a bounded
  copy pool, a replacement unloading the one held, `release_resident_models` when idle or before another heavy model) and the
  engine's one local model server. Not verified: the idle grace as a named constant (`MODEL_IDLE_GRACE_SECONDS` 120) and the
  reader pool's size against the cap. *Tests:* `fichero-server/tests/unit/llm/test_load_a_model_once_6584.py`; the existing
  `fichero-server/tests/unit/jobs/test_a_run_does_not_juggle_models_5939.py`.
  **Built (2026-12-02), pinned:** the idle grace is the named constant `MODEL_IDLE_GRACE_SECONDS` (120), twenty pages load the model once and the idle timer releases it once after the last, and the reader pool keeps no more copies than the pages at once allowed (the same test file).
- `activity.pane.row-says-what-ran-on-what` — **[PARTIAL]** (#6441, decision 12) every row of the table answers what ran on what: a
  RUN row names its recipe (or its kind in words for a job of its own), the folder, document or pages it runs over ("Register 3
  · 120 pages", "Folder Letters · 14 files"; never an id), its step NOW ("Read lines ▶ 34/120"), its model or provider, who started
  it (an icon, `activity.pane.icons-say-source-and-kind`), when it started and how long it has run, its result when ended; a STEP
  row names the step, its model, its pages done/failed/left; an ITEM row names the page or file and its result. The STEP TRAIL is
  one cell on the run row: the steps in order, each with its glyph (done ✓, running ▶ with its fraction, left ·, failed ✗), so
  "Import ✓ → Segment ✓ → Read lines ▶ 34/120 → Entities ·" reads at a glance; the engine supplies it: `GET /api/activity/jobs`
  gains per row `ran_on` ({kind: folder|document|pages, name, count}), `steps` (ordered: name, state, done, total, model) and
  `model` (display name), computed from the run record and the tree it already has (`runner.status`, `name_and_pages`), so the
  app adds nothing. Acceptance: a recipe run over 120 pages at its third step lists with `ran_on.count` 120, four `steps` with
  states done, done, running (34/120), waiting, and the row's cell reads exactly the trail above; a thumbnail group lists with
  `ran_on` the import's folder. **Built (2026-11-13 night, engine):** every row of `GET /api/activity/jobs` carries `ran_on`
  (`pages`/`page` with the count; a group row the pages it stands for), a recipe run its `stages` (Set Up's stages in
  order, each with title, state, done, failed, total: the same `StageCount` the live block draws) and `model` (the stage
  running now, from the tree). App (2026-11-14, linted, not compiled): `ActivityJob` decodes `stages`, `ran_on`, `model`
  and the costs; `ActivityTrail.text` builds the one trail line ("Import ✓ → Segment ✓ → Read ▶ 34/120 → Names ·"),
  `ActivityTrail.statusBar` the one status line, `ActivityTrail.cost` the cost cell. Not built: `ran_on.name`, the per-step
  model, the trail drawn in the table (Step 2.6). *Tests:* `fichero-server/tests/unit/jobs/test_row_says_what_ran_on_what_6441.py`,
  `fichero/Tests/Unit/general/Models/ActivityStepTrailTests.swift`; the existing
  `fichero/Tests/Unit/general/Models/ActivityTableTests.swift`.
  Not built (2026-11-23): ran_on.name, the per-step model, and the trail drawn in the table (Step 2.6).
- `activity.pane.icons-say-source-and-kind` — **[PARTIAL]** (#6441, decision 12) ONE narrow icon column, the SOURCE glyph (the KIND glyph is the optional Kind column, off by default; made exact 2026-11-14):
  the SOURCE (started by a person: `person`; automatic: `gearshape.arrow.triangle.2.circlepath`; a recipe's step: `list.bullet.rectangle`;
  a schedule or trigger: `clock`) and the KIND of step (read: `text.viewfinder`; segment or find lines: `rectangle.split.3x1`;
  entities and names: `person.text.rectangle`; thumbnails: `photo`; search embed: `magnifyingglass`; the RUNTIME — Kraken, a cloud
  model, a local model — is the Model column, not a glyph), the word in the tooltip and the accessibility label, and "Started by" and "Kind" as filter
  tokens; the icons replace the Started by and Kind text columns, which go. Acceptance: the fixture rows map to these symbols
  from the engine's `started_by` and `task_type` in one function; no row text names the source. **Built (2026-11-13 night):**
  the one mapping on the row model (`ActivityMonitorRow.source(startedBy:)`, `kindSymbol(engineKind:)`, each with its word);
  not compiled here. **Built since (found 2026-11-27):** the icon column (the pane's leading source column and its optional
  Kind column, each glyph's word in its tooltip and accessibility label) and the "started by:" token; the runtime is the
  Model column, so no cloud or local glyph is owed. **Built (2026-11-27):** the "kind:" token, by the glyph's word or the
  engine's own kind. Not built: the Started By text column going: it is still an optional column, off by default, as
  `activity.pane.default-columns` lists it, so with it on a row's text names the source. *Tests:*
  `fichero/Tests/Unit/general/Models/ActivityRowIconsTests.swift`,
  `fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneFiltersTests.swift` (`kindToken`, `startedByAutomatic`); the
  existing `fichero/Tests/Unit/general/Models/ActivityRowStartedByTests.swift`.
- `activity.pane.cost-per-row-and-totals` — **[PARTIAL]** (#6598, #6441, decision 20; `activity.window.cost-column` built the per-node
  `cost_usd`; `ai/cloud-permission-and-spend.md` keeps the records) the Cost column (on by default, `activity.pane.default-columns`;
  shown in the Inspector always) shows per row the dollars SPENT so far and, while running, the ESTIMATE to finish ("$0.42 · ~$1.10
  more", from the plan's per-page estimate times the pages left, `spend.caps_now`'s basis); the run row totals its steps; the
  status bar totals the day's spend ("$3.20 today"; per provider in its tooltip); local work shows no cost and its time
  instead; "Not priced" when a call has no price, never "$0". Acceptance: the fixture run with two cloud steps and one local step
  shows the two costs, the run's total, no cost on the local step, and the estimate falls as pages finish. **Built
  (2026-11-14, engine):** every list row carries `cost_usd` (a recipe run's cloud dollars so far, `live_stages.cost_so_far`;
  null for local work or no priced call, never 0) and `cost_estimate_usd` (the running stage's spent-per-page times its pages
  left, `_cost_estimate`; null when ended or nothing priced yet); then (917678a6f, #6598) every job row of its own carries
  its priced cloud calls (`_job_cost`) and a call priced at $0 reads 0.0, not null. Not built: the day total (a contract field),
  "Not priced" apart from local (a contract field); the plan's per-page estimate as the basis before
  the first page is priced; the per-provider daily total line; the app's column. *Tests:*
  `fichero-server/tests/unit/jobs/test_row_says_what_ran_on_what_6441.py`; the existing
  `fichero-server/tests/unit/jobs/test_run_tree_rolls_up.py`;
  not yet written: ActivityCostColumnTests.swift.
  Not built (2026-11-23): the day total (a contract field), "Not priced" apart from local (a contract field), the plan's per-page estimate before the first page is priced, the per-provider daily total line, and the app's column.
- `activity.pane.row-actions-on-the-table` — **[GAP]** **[SUPERSEDED]** by `activity.pane.row-actions-mail-rule` (owner rulings 2026-11-14 afternoon) (#6441, #6583, decision 11; `activity.window.delete-any-row`,
  `activity.pause.per-job`, `activity.retry.one-row`) the verbs live on the table: a row's one button (`activity.window.one-button`)
  shows the verb its state allows (the states table above), the context menu lists the one verb list, each enabled by the MAIL RULE (above: enabled when any selected row allows it,
  applied to those, the rest skipped and counted in the status bar), the Delete key and ⌘⌫ delete the selection, ⌘A selects all
  shown, and Edit › Undo undoes a Delete or an Archive (the engine's `job.delete`, `job.archive` and `workflow_run.delete` are
  undoable: the row comes back in the state it had); Delete on a running row is Stop then Delete after one confirmation; a row that
  ended between the click and the request is judged by the engine at receipt and answered skipped, and the app re-reads. Acceptance:
  with a failed, a paused and a running row selected the menu enables Delete, Stop and Continue (the paused one allows it) and
  disables Pause; ⌘⌫ asks once for the running one, deletes all three, and the status bar counts them; Undo lists them again in
  their former states. The states table above is this behaviour's fixture. *Tests:*
  `fichero/Tests/Unit/general/Models/ActivityDeleteAnyRowTests.swift`, `fichero-server/tests/unit/jobs/test_delete_any_row_6583.py`,
  `fichero-server/tests/unit/jobs/test_every_state_takes_its_verbs_6583.py` (built 2026-11-13 night: the engine's verbs in every
  state of the table above, through the routes; the table is its fixture);
  `fichero/Tests/Unit/general/Models/ActivityPane/ActivityRowActionsTests.swift`, `fichero-server/tests/unit/jobs/test_delete_is_undoable_6583.py`.
  Superseded (2026-11-23): by activity.pane.row-actions-mail-rule (owner rulings 2026-11-14).
- `activity.pane.row-actions-mail-rule` — **[PARTIAL]** (built #6441: the one verb list by the Mail rule, published by the focused table; Stop then Delete after one confirmation, a running run stopped first; Delete, Archive and Put Back of jobs are the audited actions, one step on the window's stack, so Edit › Undo takes them back; a run row's Archive is the engine's `workflow_run.archive` (nothing deleted; Undo and Put Back are `job.unarchive`), test `fichero-server/tests/unit/jobs/test_archive_runs_6441.py`; a run's delete is the engine's undoable `workflow_run.delete` (Undo is `workflow_run.undelete`, #6599); #6441, #6583, decision 11; `activity.window.delete-any-row`,
  `activity.pause.per-job`, `activity.retry.one-row`) the verbs live on the table: a row's one button (`activity.window.one-button`)
  shows the verb its state allows (the states table above), the context menu lists the one verb list, each enabled by the MAIL RULE (above: enabled when any selected row allows it,
  applied to those, the rest skipped and counted in the status bar), the Delete key and ⌘⌫ delete the selection, ⌘A selects all
  shown, and Edit › Undo undoes a Delete or an Archive (the engine's `job.delete`, `job.archive` and `workflow_run.delete` are
  undoable: the row comes back in the state it had); Delete on a running row is Stop then Delete after one confirmation; a row that
  ended between the click and the request is judged by the engine at receipt and answered skipped, and the app re-reads. Acceptance:
  with a failed, a paused and a running row selected the menu enables Delete, Stop, Continue and Pause (the Mail rule: a verb is on when ANY selected
  row allows it, and each row that does not is skipped and counted); ⌘⌫ asks once for the running one, deletes all three, and the status bar counts them; Undo lists them again in
  their former states. The states table above is this behaviour's fixture. *Tests:*
  `fichero/Tests/Unit/general/Models/ActivityDeleteAnyRowTests.swift`, `fichero-server/tests/unit/jobs/test_delete_any_row_6583.py`,
  `fichero-server/tests/unit/jobs/test_every_state_takes_its_verbs_6583.py` (built 2026-11-13 night: the engine's verbs in every
  state of the table above, through the routes; the table is its fixture), `fichero/Tests/Unit/general/Models/ActivityPane/ActivityRowActionsTests.swift`
  (the states table, the Mail rule, the one button);
  `fichero-server/tests/unit/jobs/test_delete_is_undoable_6583.py`, `fichero-server/tests/unit/api/test_run_delete_is_undoable_6599.py`. Supersedes `activity.pane.row-actions-on-the-table`.
  Owed: no test pins the app side of ⌘⌫ (one confirmation for the running row) or the status bar's count of skipped rows.
- `activity.pane.archive-old-runs` — **[PARTIAL]** (#6583; review 2026-11-13 night, item 1; the Trash-is-a-folder ruling: a PLACE with Put
  Back, not a mode) **Archive** hides a finished, failed, stopped or partial row from the table and keeps everything (results,
  cost, history, the record): Archive on one row or many (context menu, Project › Activity, multi-select), **Archive Finished…**
  (every ended row in every open project, one confirmation; replaces Clear Finished…) and **Archive Failed** (replaces Clear
  Failed), and **Archive Finished Older Than…** (a day, a week, a month). **Show Archived** (View › Activity ▸, a filter token)
  lists them greyed with **Put Back** (restores the row as it was, in place) and Delete. Engine: the row's `archived_at` (today's
  `cleared_at` column, renamed in meaning: a mark the list reads, never a state change; a waiting or paused row cannot be archived,
  only ended ones), the audited undoable `job.archive` and `job.unarchive` behind `POST /api/activity/jobs/archive` and
  `…/unarchive` (`ids`, or `states` + `older_than`), `GET /api/activity/jobs?archived=true` for the Show Archived list; a workflow
  run archives the same way (`workflow_run.archive`: the archive mark on the run's own row in `jobs`, whose id is the run's thread id, so the runs list leaves it out; never the runs' soft delete). A retry of an
  archived failed row puts it back first. Auto-archive of finished runs after N days is a setting, default OFF (open question 9).
  **Delete is REDEFINED** (`activity.window.delete-any-row` in the former Activity spec revised the same night): Delete
  REMOVES the row from every list, including Show Archived and every Restart list; the engine keeps the record for the audit
  (`deleted_at`, a new column applied as `cleared_at` was, `activity.jobs-added-columns`), never the row in any listing; Undo in
  session restores it in its former state; a waiting or paused row deleted is stopped first (its in-flight page's result is
  discarded and said so). Acceptance: a done run archived leaves the table, shows greyed under Show Archived with its cost and
  stages intact, Put Back lists it again unchanged; Archive Finished… after one confirmation archives every done, failed, stopped
  and partial row in two open projects and none still going; a failed row deleted is absent from the table, from Show Archived and
  from `GET /api/activity/jobs?archived=true`, and Undo lists it again as failed with its reason. **Built (2026-11-13 night,
  engine):** `jobs.archive_jobs` (ids, states, older_than_days; a waiting, paused or running row and a kind's row skipped and
  named), `unarchive_jobs`, `undelete_jobs` (a row Delete stopped remembers its state in `detail.deleted_from` and comes back
  as it was), the `deleted_at` column applied like `cleared_at`; `delete_jobs` sets both marks; the audited, undoable
  `job.archive` / `job.unarchive` / `job.delete` / `job.undelete` behind `POST /api/activity/jobs/archive`, `…/unarchive`,
  `…/undelete`; `GET /api/activity/jobs?archived=true` lists the archived top-level rows; a deleted row refuses Restart and
  is in neither list, after a relaunch too. App (linted, not compiled): the window's **Archive Finished…** (confirmation
  "Archive every finished run?") archives every ended job through `job.archive` and every ended run through `workflow_run.archive`,
  and **Archive Failed** keeps `job.clear_failed` (the archive mark) under its new name; `ActivityService.archiveJobs`,
  `ActivityStore.archiveJobs`; **Archive** and **Put Back** in the row's context menu (`ActivityGroupsView.isArchivable`:
  ended rows only; an archived row offers Put Back) and **Show Archived** in the window's menu (the archived rows read once
  per toggle, `ActivityStore.refreshArchivedJobs`, listed greyed under History with `isArchived`). **Built (2026-11-14, #6441):** the
  pane's Delete, Archive and Put Back are the audited actions through `/api/actions/invoke`, one step each on the window's
  stack, so Edit › Undo takes them back; `jobs.archive_runs` and the audited, undoable `workflow_run.archive` (inverse
  `job.unarchive`) behind `POST /api/workflow-execution/runs/archive`; `GET /api/workflow-execution/runs?archived=true` lists
  the archived runs, and Show Archived shows them. Not built: Archive Finished Older Than… in the menu; auto-archive (open question 9); swipe actions. *Tests:*
  `fichero-server/tests/unit/jobs/test_archive_old_runs_6583.py`, `fichero-server/tests/unit/jobs/test_delete_any_row_6583.py`,
  `fichero-server/tests/unit/jobs/test_archive_runs_6441.py`, `fichero/Tests/Unit/general/Models/ActivityPane/ActivityUndoTests.swift`.
  Not built (2026-11-23): Archive Finished Older Than… in the menu; auto-archive (open question 9); swipe actions.
- `activity.pane.automatic-runs-easy-to-delete` — **[OK]** (#6583, decision 11) an automatic run (started by the import, the
  schedule, a trigger, the derivative kinds) deletes like any other row, one at a time with the row's Delete or many at once:
  the filter token "Started by: automatic" plus ⌘A plus Delete, and **Archive Finished…** (which covers every ended row, runs AND
  jobs of their own; `activity.window.clear-finished` widened then renamed; today's `job.delete` with `states` is its engine). Acceptance: forty
  done thumbnail rows and two user runs: the filter plus ⌘A plus Delete removes the forty and leaves the two; Clear Finished… after
  one confirmation removes every ended row in every open project. **Built (2026-11-13 night):** `job.delete` takes `states`
  (every top-level job of its own in those states; workflow runs keep their delete), and the window's Clear Finished… sends
  done, failed and cancelled jobs there beside the runs delete. **Built (2026-11-27):** the filter token "started by:
  automatic" keeps every row nobody at the Mac started (the engine's own starters, a schedule's and a trigger's) and Delete
  takes what it leaves.
  *Tests:* `fichero-server/tests/unit/jobs/test_delete_any_row_6583.py` (the states form);
  `fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneFiltersTests.swift` (`startedByAutomatic`); the existing
  `ActivityClearFinishedShapeTests.swift`.
- `activity.pane.failure-with-its-fix-in-the-row` — **[PARTIAL]** (#6354, #6441, decision 19; `run.fail.kinds-table`,
  `activity.pane.error-row-shape`) a failed row shows IN THE TABLE a red X, its kind's ROW WORDS (at most eight, `activity.pane.text-budget`) and the FIX as a
  button with its word (never an icon alone); the ONE plain sentence of what happened is the Inspector's (the examples below are those sentences): "Out of credit on OpenRouter. [Add credit]", "OpenRouter is limiting how fast you
  can send. [Continue] (enabled when the wait is up)", "Qwen 2 VL is not downloaded. [Download]", "2 GB of disk needed. [Free up
  space…]", "Something went wrong in Fichero. [Try Again] [Report Bug…]"; never a code, an HTTP status, an exception type or a
  traceback in the row or the alert; the technical detail is a disclosure in the Inspector and **Copy Details**. The engine's
  failure table (`failure.py` `_ROWS`) maps EVERY kind to its words and its fix; a kind with no fix is a spec gap listed under
  Open questions, never shown bare. Acceptance: every kind in the engine's table has non-empty words and at least one action with a
  label; a 429, a 402 and a `KeyError` from a provider stub each list with a sentence that contains no digit code and no
  exception name, and with the fix above. **Built (2026-11-13 night):** the engine half of the test: every kind in the table
  has words, a fix and an action, and names no status code or exception text (`unexpected` names the exception's type on
  purpose, as the bug report's handle; open question 8). App (2026-11-14, not compiled): `ActivityJob.failure` decoded from
  the engine's `failure`, the fix sentence under the failed row (`activity.row.fix`), and the PRIMARY FIX as the row's one button
  (`open-settings`/`choose-model` → Settings…, `resume` → Continue, else Restart). Not built: the ≤ 8-word row words in place of
  the reason, Copy Details, the other actions as buttons. *Tests:*
  `fichero-server/tests/unit/llm/test_every_failure_kind_has_a_fix_6354.py`,
  `fichero/Tests/Unit/general/Models/ActivityErrorRowTests.swift`.
  Not built (2026-11-23): the ≤ 8-word row words in place of the reason, Copy Details, and the other actions as buttons.
- `activity.pane.less-is-more-table` — **[PARTIAL]** (#6441, decision 13; the review's less-is-more list, accepted by the manager
  2026-11-13 night) the table's acceptance, in cuts: NO section rows (NOW / UP NEXT / DONE TODAY / History / background): a flat
  table sorted by state then start, at most View › Group by State; the five status sentences become ONE bottom status bar, Finder
  style ("3 running · 12 waiting · $3.20 today"; the automatic state lives in Settings and Project › Activity; the status bar's last item says "Automatic work paused" only while it is); progress is
  said ONCE, by the trail (no stage bar, no subtitle; one-line rows); TWO disclosure levels (run › files; versions in the Inspector);
  at most ONE button per row (the primary fix on a failed row, else the state verb; the rest in the context menu, as Safari's
  Downloads); the kind glyph is the step kind only (the runtime is the Model column); no footer message (the status bar if
  anything); Undo for Delete and Archive only; a double-click discloses. Create is Set Up / Run Recipe: Activity never starts work,
  so it has no "+" button. iPad and iPhone show the same pane with swipe actions for Delete and Archive and the same launch alert.
  Acceptance: the fixture rows render with no section header, one status bar line, one trail cell per row and at most one button;
  a failed row's button is its fix; the table's view tree has no footer text. **Built (2026-11-14, app, not compiled):** the
  one status bar at the window's foot (`ActivityTrail.statusBar`, `activity.statusbar`) and the trail as a recipe run's one
  progress line in its row (no bar beside it). Not built: the section rows cut, two disclosure levels, one button per row, the
  footer notice folded into the status bar, swipe actions. *Tests:* `fichero/Tests/Unit/general/Models/ActivityStepTrailTests.swift`;
  not yet written: ActivityLessIsMoreTests.swift.
  Not built (2026-11-23): the section rows cut, two disclosure levels, one button per row, the footer notice folded into the status bar, swipe actions.
- `activity.one-window` — **[PARTIAL]** (built #6441: the Activity Detail window, the groups list and the sidebar job list deleted; not built: the trace sheet folded into the details; #6441, decision 10; `activity.window.is-the-pane-plus-inspector`) ONE Activity window: the
  pane as its content, the selected row's details in the Inspector beside it, and nothing else of Activity's that opens a second
  window or a popover of its own. Inventory and what replaces each:

  | Today | What it shows | Replaced by |
  |---|---|---|
  | `Window("Activity Detail", id: detailWindowID)` (`FicheroApp.swift:698`), opened from the run strip (`ProjectRunStrip.swift:277`), the toolbar popover (`ActivityStatusToolbarItem.swift:168`) and `ActivityViewHelpers.swift:274` | the one details view alone | the Inspector's Activity section in the one window, the row selected |
  | `ActivityDetailsView`'s `.sheet(item: $trace)` and `RunTraceView`'s compare sheet and popover | the run's trace, two runs compared | the Inspector's Details and Log disclosures; compare is dropped, the Inspector's versions side by side (open question 4, the owner 2026-11-14) |
  | the toolbar status item's popover (`ActivityStatusToolbarItem.swift:123`) | the summary and Show | KEPT as the summary (`activity.popover.summary`); its Show reveals the one window |
  | `ProjectRunStrip`'s caps popover | change the caps when stopped at a cap | the failed row's fix button opens Settings › AI (`open-settings`) |
  | the sidebar `.activity` mode's job list (`ActivityJobsView`) | a job list plus details | the Activity window's table; the mode itself goes (`activity.main-window.no-sidebar-mode`) |
  | the window's own `ActivityModeButton` copies (window toolbar, details view) | Run Now / Run Automatically | the setting (`activity.automatic.one-place`) |

  Acceptance: the app has one `Window` scene for Activity; `detailWindowID` and every `openWindow` of it are gone; a double-click
  on a row selects it and fills the Inspector. *Tests:* `fichero/Tests/Unit/general/Models/ActivityPane/ActivityWindowIsAPaneTests.swift`, the existing `ActivityWindowSelectionStateTests`.
- `activity.automatic.one-place` — **[PARTIAL]** (#6441, decision 21; `activity.pane.run-automatically-is-a-setting` made exact) the
  Automatic and Run Now controls exist in ONE place. Inventory today and after:

  | Today | What it does there | After |
  |---|---|---|
  | `ActivityModeButton` in the toolbar status item (`ActivityStatusToolbarItem.swift:68`): a picker "Run Now" / "Run Automatically" | sets the engine's background mode: `started` runs everything queued now, `automatic` lets the throttle decide | GONE; the status item keeps the pill and the summary popover |
  | `ActivityModeButton` in the Activity window's toolbar (`ActivityMonitorWindow.swift:94`) | the same picker | GONE; the status bar says "Automatic work paused" while it is (nothing while it runs); **Pause Automatic Work** / **Resume Automatic Work** are in Project › Activity, not a button in the pane |
  | `ActivityModeButton` in the details view (`ActivityDetailsView.swift:159`) | the same picker, a third copy | GONE |
  | Item verbs › Automation › "Run Now" (`FocusedCommandButtons+AutomationVerbs.swift:20`) and Schedule detail's "Run Now" (`ScheduleDetailView.swift:101`) | runs a SCHEDULE or trigger now, not the background mode | KEPT, renamed **Run Schedule Now** so it cannot be read as the mode |
  | Scope menu "Automatic" (`WorkflowBarPolicy+ScopeMenu.swift:145`), pane chrome "Automatic" font (`PaneChromeMenu.swift:103`), magnifier "Automatic" (`MagnifierPanel.swift:34`) | unrelated "automatic" choices (a scope, a font size, a magnifier mode) | KEPT; not the background mode |
  | Settings › General **Run automatically** (to build) and each project's **Run automatically: Use the app's setting / On / Off** | the one switch, one sentence under it | THE ONE PLACE |

  The "run now" sense of the old mode (start everything queued regardless of battery and idle rules) becomes **Run Queued Work
  Now** in the Project › Activity menu and the status bar's last item while automatic work is held ("Held: on battery"), acting once, not a mode. Acceptance: `ActivityModeButton` has no mount; the setting exists in both places and the pane's
  line follows it; a schedule's button reads Run Schedule Now. **Built (2026-11-14, app, not compiled):** Settings › General
  › Background Work: the one **Run automatically** toggle with its sentence (`RunAutomaticallyToggle`, on = automatic, off
  = paused, bound to the Mac's store); the details view's and the Activity window's copies of `ActivityModeButton` are gone.
  Then (#6441): the toolbar status item's copy is gone too (the indicator alone stays, `ActivityModeIndicator.swift`), the
  schedule's button reads **Run Schedule Now**, and Project › Activity has **Pause Automatic Work** / **Resume Automatic
  Work**. Not built: the per-project setting, "Run Queued Work Now", the pane's background line beyond the status bar's
  "Automatic work paused". *Tests:*
  `fichero/Tests/Unit/general/Models/RunAutomaticallySettingTests.swift`; the existing `ActivityTableTests` mode tests.

### Ruled 2026-11-14 (owner, testing the 2026.11.14 release): a simple table that shows blockers, downloads that work

What the release showed: a download of bge-m3 read "Running · 0 of 1" for minutes with no movement; it then FAILED to load
(onnxruntime 1.29 refused `model.onnx_data` because huggingface_hub 1.33's sharded blob store put it in another folder than
`model.onnx`) while Settings › AI › Downloads showed bge-m3 with a green check and 4.58 GB (the file is 2.27 GB); "Processing
imported pages · 11 of 2618" and "Embed for search" kept being listed as waiting for "the search model … being fetched", a long
sentence on four rows, after the fetch had failed; two rows showed raw text (the ONNX error; "Connection already closed: the
library …/fichero.duckdb was closed"). The owner restated the goal: a much simpler table, hierarchical, that shows what is
working, on which files, and what blocks it; the engine smarter about work that cannot run; models that download.

- `activity.pane.blocked-under-its-blocker` — **[OK]** (#6593, #6588; the `blocked` state in the states table) work that cannot run
  until something else exists is BLOCKED, not waiting: the engine records on the row WHAT blocks it (`blocked_by`: another job's
  id, or a typed need — a model `runtime:model`, a key for a provider, a folder) and the lane never picks a blocked row, so it
  does not spin, re-check or re-queue. The table shows ONE row for the blocker (the download, or a need row "Search model bge-m3
  · not loadable" when no job supplies it) and the blocked work as its CHILDREN under a disclosure, each with the `lock.circle`
  glyph and no sentence ("Embed for search · 2,618 pages", "Prepare pages · Letters · 2,618"); the blocker's words are said once,
  on the blocker. When the blocker ENDS done, its children become queued by themselves (that is the engine finishing what it
  was asked, not a restart); when it ends FAILED, the children stay blocked and the blocker's row carries the fix (Download Again,
  Choose Another Model…, Add Key…), and the person's fix unblocks them. Acceptance: with the search model missing, an import
  queues its embeds blocked on the download; the lane picks none of them; the table has one download row with the embed rows
  under it; the download fails: the embeds stay blocked, zero model calls, the row offers Download Again; it succeeds: the
  embeds run. *Built:* the engine half earlier under #6593 (`JobBlocked`, `blocked_by` on the row, the lane's pick skipping it, `unblock_on_download` on a download done, the listing's `blocked:<blocker>` groups); 2026-11-16 the app half: the row carries `blockedBy`, a blocked waiting row draws `lock.circle` ("Blocked", the blocker's words in its tooltip only, no line), and `ActivityPane.underBlockers` lists blocked rows under the row of the job that blocks them, else under one row for the need ("Search model bge-m3"). *Test:* `fichero-server/tests/unit/jobs/test_blocked_work_waits_on_its_blocker_6593.py::test_the_listed_rows_carry_their_blocker_and_say_the_blockers_words_once`, `::test_a_missing_model_blocks_the_embeds_on_one_download_and_the_lane_picks_none`, `ActivityBlockedRowsTests.swift`.
- `activity.download.says-bytes-and-time-left` — **[PARTIAL]** (built a6ab0bc7c: every runtime's bytes in the row's words and its detail, a folder watcher where the library has no callback; not built: the typed fields on the listed row (a contract change), the time left; #6592, #6588; supersedes "0 of 1" for a download) every model download, of
  every runtime (Kraken, MLX, embeddings, Whisper, spaCy, YOLO, the MLX runtime), reports its bytes at least every
  `PROGRESS_EVERY_SECONDS` (2) as typed fields on the row (`bytes_done`, `bytes_total`, never only words): through the library's
  callback where it has one, else by measuring the model's download folder as it grows against the catalogue's size. The row's
  bar is determinate on bytes and its one line reads "340 MB of 2.3 GB · 3 min left" (the text budget); before the first byte,
  the spinner and "Connecting"; a stall of `READ_TIMEOUT_SECONDS` says "No data for 20 s, trying again". Acceptance: a stub
  fetch for each runtime that writes 10 chunks reports at least 5 rising `bytes_done` values and the total; the row never reads
  "0 of 1". *Test:* `fichero-server/tests/unit/llm/test_every_download_reports_bytes_6592.py`.
- `activity.download.installed-means-it-loads` — **[PARTIAL]** (built a7ca0859c, 5a3a66b63: one real folder, a load check before installed, `broken` with a marker, the size counted once; not built: Settings' red X and Download Again, an old-layout model that does not load reads installed until deleted; #6591, #6588; `runtime.spacy.pipelines-download-as-data`) a model is
  INSTALLED only once it LOADS: the download job ends by loading the model once (or the runtime's own check) and only then
  says `model.installed`; a model whose files are present but which does not load is `broken`, shown in Settings with the red X,
  one line ("bge-m3 could not be loaded") and **Download Again** (delete, fetch, check), never the green check; Settings' size
  is the bytes on disk counted once (a link and its blob are one file). The engine fetches every model into ONE real folder
  (`snapshot_download(local_dir=…)`, plain files) and loads it from there (fastembed's `specific_model_path`), so no loader's
  path check depends on the cache's layout. Acceptance: a fixture snapshot whose `model.onnx` and `model.onnx_data` resolve to
  different folders loads after the fix; a model whose load raises reads `broken` in `GET /api/models` and in Settings, never
  installed; bge-m3's size reads 2.3 GB. *Test:* `fichero-server/tests/unit/llm/test_model_installed_means_it_loads_6591.py`.
- `activity.pane.names-what-it-works-on` — **[OK]** (#6588; `activity.pane.row-says-what-ran-on-what` made exact for jobs of
  their own) a row names what it works on, never only its kind: "Prepare pages · Letters · 2,618" (the folder or project and the
  count), not "Processing imported pages · 11 of 2618"; its children are the steps it holds (thumbnails, text, embed), each
  with its own count, and under a step the files it is on NOW (at most the in-flight ones, named), so "which files" is one
  disclosure away; an import's derivative work for one folder is ONE row, never one per step at the top level. Acceptance: an
  import of a folder of 2,618 images lists one top-level row naming the folder and the count, three step children, and under
  the running step the files in flight by name. *Built 2026-11-16:* the import's row is "Prepare pages · <project> · 2,618" (the queue keeps one count per project, not the folder it came from); its `stages` are the derivative kinds in the order they run (thumbnails, text, embed), each with its own done, failed and total since the queue began and `in_flight`, the files it is on now by name (at most 8); the app draws them as the row's children, the files under their stage. The queue's own detail tree keeps its registered name. *Test:* `ActivityNamesWhatItWorksOnTests.swift`, `fichero-server/tests/unit/api/test_names_what_it_works_on_6588.py`, `test_activity_jobs.py` (the row's name).
- `activity.failure.no-raw-text-ever` — **[PARTIAL]** (#6597, #6588, #6354; `activity.pane.failure-with-its-fix-in-the-row`) the failure
  table gains the kinds the release showed bare: a model that will not load (`model-broken`: "bge-m3 could not be loaded" ·
  Download Again), a library closed under a running job (`library-closed`: the job is not failed but PAUSED, "Paused: the
  project closed", Continue on reopen), a kept export whose folder is gone ("The export folder is gone" · Choose Folder…). A row,
  alert or Settings line never shows an exception name, an absolute path or an engine message; those live in Copy Details.
  Acceptance: the three stub failures list with those words and fixes, none containing `Error`, `/Users/` or `[`. *Test:*
  `fichero-server/tests/unit/llm/test_every_failure_kind_has_a_fix_6354.py` (the three kinds) and `fichero-server/tests/unit/execution/test_a_failed_jobs_reason_is_its_kinds_words_6597.py` (a job row's reason is the kind's row words, never exception text). Built: passed locally; M4 run to do.

### Made exact 2026-11-14 (the spec review; the owner's open calls taken at the manager's recommendation, his to overturn)

The wireframe (revised 2026-11-14 afternoon, decisions 22-29: Activity Monitor's toolbar and bottom panel, the Inspector on
the right; a narrow window keeps the table and drops Time, Cost and the trail first):

```
┌────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ ●●●  Activity      ⏸ ▶ ⏹   ⋯▾     [ Runs │ Files │ Cost │ Where ]                                        [◫]  │
├────────────────────────────────────────────────────────────────────────────────┬───────────────────────────────┤
│    Name                            State                      Steps        Time │ ✗ Download bge-m3             │
│ ▾⚙ Download bge-m3                 ✗ Can't load [Download Again]          3 min │   Search model · automatic    │
│     🔒 Embed for search · 2,618     🔒                                          │ bge-m3 downloaded but could   │
│     🔒 Find text · Letters · 2,618  🔒                                          │ not be loaded.                │
│ ▸⚙ Update kept export · Export     ⏸ Folder is gone [Choose Folder…]           │ [Download Again] [Use e5]     │
│ ▸⚙ Thumbnails · Diary 1912 · 14    ⏸ Stopped at quit [Continue]                │ Holds 2 rows · 2,618 pages    │
│ ▾⚙ Prepare pages · Letters · 2,618 ◌     Thumbs ✓ → Text ▶ 11/2,618        ~2 h │ ▸ Details                     │
│     ◌ IMG_0412.jpg                  ◌                                           │ ▾ Log  (raw, every line)      │
│ ▸👤 Read diaries · Register 3 · 120 ◌     Import ✓ → Read ▶ 34/120          12 m │ 14:00:14 info  Started bge-m3 │
│ ▸👤 Find names · Diary 1912 · 40    ✓(green)  Done                         14 m │ 14:00:15 info  Fetching …     │
├────────────────────────────────────────────────────────────────────────────────┴───────────────────────────────┤
│ RUNS  ▁▂▅▇▆▃ pages/min (last hour)   │ 2 running · 3 waiting · 2 blocked · 2 need you │ $0.50 today            │
├────────────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│ ☰ Metadata ▾   (≡▾ Filter: state: failed               ⊗)                                                     │
└────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
  Cost tab's panel:  ▁▃▅ spend/hour │ today $0.50 · OpenRouter $0.42 · Gemini $0.08 │ 12,400 tokens
  Where tab's panel: This Mac ▇▇▇░ 3 of 4 lanes │ Other Mac — │ Cloud 2 calls in flight │ Cluster —
```

- `activity.pane.children-are-what-it-works-on` — **[PARTIAL]** (#6599, #6588; supersedes the "recipe › step › version ›
  items" readings of decision 2 and `activity.pane.group-by-run-or-by-file`; built: a run's FILES, `ActivityPane.files(of:)`;
  a job of its own's files in flight, by name, 2026-11-14 night: `ActivityPane.withQueuedFiles` over the queued items the engine
  names (`QueuedItem.name`, `test_queued_items_named_6599.py`; `ActivityPaneOutlineTests.queueOpensToItsFilesInFlight`);
  not built: a finished job's failed files, a blocker's rows) a row's disclosure holds WHAT IT WORKS ON and nothing else: a run's or
  a job's FILES (a job of its own — thumbnails, text, embed — lists the files in flight now, at most the lane's width, by name;
  a finished one its failed files), or the rows a BLOCKER holds (`activity.pane.blocked-under-its-blocker`). Steps are the
  trail cell, versions the Inspector; there is no third level. By File, a file's children are the runs that touched it.
  Acceptance: a thumbnails job over 14 pages with two in flight opens to those two file rows; a run opens to its documents;
  no row has a step child. *Test:* `fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneOutlineTests.swift` extended.
  Not built (2026-11-23): a finished job's failed files and a blocker's rows.
### Ruled 2026-11-28 (owner, #7118; through the manager): a run opens to its steps, pages and tools

**Words.** The words (Recipe, Step, Tool; "workflow", "chain", "node" and "Stage" off the screen) are defined only in
`../source/processing-model.md`, sections A and B. "Action" stays the engine's audited, undoable change, so the bottom level
of the tree is a **Tool**. The `activity.*` ids and the engine's names keep theirs, and the older lines keep their wording
until the vocabulary step of the roadmap's Phase 2 rewords the labels they describe; where they say "stage" or "stage bar"
for a run's steps the screen says **Step**. **This SUPERSEDES the 2026-11-14 reading of decision 2 and of
`activity.pane.children-are-what-it-works-on` ("steps are the trail cell"):** By Run discloses a run's steps, then each step's
files; By File keeps its path through the steps (decision 4); versions stay siblings under the step (decision 3). The data is the
job tree (`GET /api/activity/jobs/{id}`, MCP `fichero_activity_get_job_tree`), the per-page records (decision 7) and the Recipes
view's per-step rates (decision 37); no second model.

- `activity.run.tree-steps-pages-tools` — **[PARTIAL]** (#7118; engine built, app not) the job tree is Run → Step → File/page (a segment
  for a segment-scoped run) → Tool, each node with its live state (queued, working now, done, skipped, failed); a step carries its
  done and total and its time, a page its reason when it failed, a page's `tools[]` the model calls it ran, each with its tool name,
  model, `model_origin` (teacher, distilled, fine-tuned, shipped), measured error (`error_rate` and `error_measure`, CER or the job's
  measure from `compute/distillation.md`), seconds, tokens and cost; a field the call did not record is null, never guessed. The same
  tree is the MCP tool's answer. Acceptance: a run of one step over four pages (done, running, waiting, failed) reads four page rows
  with those states under the step, the failed one with its reason, and a page that ran a teacher and a distilled model lists both
  Tools with each model's origin and the distilled one's CER. *Built:* `jobs.tree` page nodes carry `tools`, `JobTree.tools`,
  `TreeTool`; *Test:* `fichero-server/tests/unit/execution/test_job_tree_run_step_page_tool_7118.py` (2 passed). *Not built:* the
  engine does not yet record `tool`, `model_origin`, `error_rate` or `seconds` on a call (the tree reads them when a call has them);
  the app's outline view (below).
- `activity.run.outline-current-row` — **[GAP]** (#7118) the row being worked on NOW is highlighted and revealed (its ancestors
  expanded and scrolled to) unless the person has scrolled away; done rows fold under a count ("12 done") that opens on click; a step's
  counts and the elapsed time update live from the change stream. Acceptance: while page 5 of 20 works, the outline shows it
  highlighted with the 4 done pages folded under "4 done"; scrolling away stops the reveal until the person selects the run again.
  *Not built:* the outline view and its model; none has a test yet.
- `activity.run.footer-counts-its-runs` — **[PARTIAL]** (#7224, #7118; built, the Swift test not yet run) the Runs footer's "pages done" is the sum of the listed runs' own done counts (`ActivityPane.pagesDoneByRuns`), "N pages done by these runs", not the history's finished-job count, which read 0 while the rows read 80 of 90. Acceptance: a run row of 80 of 90 gives a footer of 80. *Test:* `ActivityFooterPagesDoneTests` in `ActivityForegroundGlyphTests.swift`; the engine's 3-file run at mid-step and at the end, `fichero-server/tests/unit/execution/test_three_file_run_outline_7224.py` (2 passed).
- `activity.run.outline-built` — **[PARTIAL]** (#7224, #7118; built, the Swift tests not yet run) the engine's tree names what a run and a step work on (`target`: its one file, else "N files"; `items`) and a run's `steps_done` of `steps_total`; the run row's progress reads "N of M steps" and its target is the row's what-it-ran-on text; a run opens to its steps (`ActivityPane.stepOutline`), a step to its files with the done ones folded under "N done" while work is left, and `currentRowId` / `ancestors(of:in:)` name the row to reveal. *Test:* `test_three_file_run_outline_7224.py` (4 passed), `ActivityPaneOutlineTests.swift (ActivityPaneStepOutlineRunTests)` (3 files at mid-step and at the end). A file row's log and result in the Inspector are the existing pick (`activity.pane.inspector-shows-the-selected-row`); scrolling to the live row is not part of #7224 (owner, 12-27).
- `activity.run.failed-page-inline` — **[GAP]** (#7118) a failed page shows its error inline; selecting it offers Restart and Show Page,
  and its Tools list under it. Acceptance: a failed page row reads its reason on the row, and its selection offers exactly Restart and
  Show Page. *Not built:* no test yet.
- `activity.pane.read-errors-shown` — **[GAP]** (#7197, 2026-11-27 audit) the Recipes list and the bottom graphs read each project through `try?`
  (`ActivityRecipesView.read`, `ActivityPaneView.readHistoryEachMinute`), so a project whose read fails is left out with nothing shown.
  Acceptance: when a project's recipes or history read fails, the pane names that project and the failure on its status line instead of
  drawing the others as if complete. *Not built:* owed test, a stub service that throws for one of two projects.
- `activity.pane.prefs-survive-one-bad-key` — **[GAP]** (#7197, 2026-11-27 audit) `ActivityPanePrefs.store` decodes the whole prefs dictionary
  with `try?` and falls back to empty, so one undecodable pane entry erases every pane's saved prefs on the next write. Acceptance:
  storing prefs for one key keeps the other keys when one stored entry cannot be decoded. *Not built:* owed test in the Activity pane prefs tests.
- `activity.run.page-opens-in-source` — **[GAP]** (#7118) clicking a page row opens that page in Source, its segments shown as they
  arrive (`source.*`, #7115). Acceptance: clicking the page row of a running Find Lines step opens that page in Source. *Not built:*
  no test yet.
- `activity.indicators.one-source` — **[PARTIAL]** (#7119; built, the Swift test not yet run) every "working" indicator (Items rows, the sidebar's
  folders and projects, the page strip, the Source badge) reads one state: the engine's per-item state from the job tree's page rows
  (`GET /api/activity/item-states`). A row spins exactly while the engine has work running on it or on something under it (a folder
  rolls up its contents); it stops the moment that work ends; a failed page shows the red mark, and a folder shows it when nothing
  under it still runs. Acceptance: a run over a folder of 5 pages with one failing reads, on every surface, the same state per item:
  the working ones spin, the failed one is red, the folder spins until the last page ends and then is red. *Built:*
  `jobs.item_states`, `ItemStates`; *Test:* `fichero-server/tests/unit/execution/test_item_states_7119.py` (3 passed). *App:* `ActivityStore` reads the state whenever the job tree changes and hands it to `DocumentStore.applyEngineItemStates`;
  `isDocumentBusy`, `childActivityCounts` (sidebar, Items rows, page strip, Source badge) read only it. *Not built:* the Swift test
  `ItemStatesOneSourceTests` has not been run (no build in the worker)

- `activity.pane.needs-you-first` — **[OK]** (#6599, #6588; supersedes the plain "sorted by state then start" of
  `activity.pane.one-outline-table`) the default order puts first what NEEDS THE PERSON: failed and partial rows, a row paused
  for a cause or stopped at quit, a blocker whose fix is a person's (newest first); then what runs; then what waits or is
  blocked (in the lane's order); then what ended done (newest first). A column header's sort replaces it until cleared. The
  status bar counts "N need you". Acceptance: the fixture with a failed, a running, a waiting and a done row lists them in
  that order; a blocker with Download Again sorts with the failed. *Built 2026-11-14 night:* `ActivityPane.needsYouRank`
  (a row the person paused waits with the waiting; a blocker sorts by its state until `blocked` is its own); the status
  counts "N need you" in the window's bottom panel. *Test:* `fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneOutlineTests.swift` (`flatOrder`; the order superseded).
- `activity.pane.fix-button-has-words` — **[OK]** (#6599, #6588; `activity.pane.error-row-shape`) the row's one button carries its
  WORD ("Download Again", "Choose Folder…", "Add Key…", "Continue", "Restart"), never an icon alone; the fix comes from the
  failure's primary action as the engine names it, the app maps an action id to its word and its act, and an action id it does
  not know shows "Show Details" (the Inspector), never a gear. Acceptance: each action id in the engine's table maps to a word;
  an unknown id reads Show Details. *Built 2026-11-14 night:* `ActivityPaneButton.forAction` (Settings…, Choose Folder…,
  Continue, Restart; Show Details selects the row so the Inspector shows its fix); the row draws the word in a small bordered
  button (`docs/assets/activity-pane/pane-fix-buttons.png`). *Test:* `fichero/Tests/Unit/general/Models/ActivityErrorRowTests.swift`
  extended (`everyActionHasAWord`).
- `activity.failure.bar-one-button-per-action` — **[PARTIAL]** (#6731; app; owner 2026-11-19; ties to the one dialogue per cause of
  #6354) the bar shown when a recipe run fails offers each distinct action once, deduplicated by action and target: a run
  that failed on 149, 137 and 112 pages shows one button for each of those three, not each twice. At most two or three
  actions show beside Show Details, and the rest are inside Show Details. Labels are readable and never cut off mid-word
  (the label shortens or the bar wraps). Test: a failure with repeated per-document actions renders each action once.
  *Built 2026-11-21:* each action once: `ActivityDetails.summary(of:)` keeps one entry per stage run and offer, in the
  engine's order (*Test:* `fichero/Tests/Unit/general/Models/ActivityFailedOffersOnceTests.swift`). The engine's run summary
  lists each failed batch run and offer once, naming every step that carried it (`run_view.stage_failures`; *Test:*
  `fichero-server/tests/unit/recipes/test_failed_stage_listed_once_6731.py`). *Not built:* the cap of
  two or three beside Show Details, and the labels: the app has no such bar since the recipe-run strip was removed (owner
  2026-11-13); the offers show in the Inspector's run summary, one per line.
- `activity.runs.bulk-delete-in-background` — **[PARTIAL]** (#6732; app + engine; owner 2026-11-19) deleting many runs at once is one
  engine call that returns at once and finishes in the background, and while it works the Activity polls stay under 500 ms.
  Reading a run's step records queries only the documents the run names (never every document in the library), with a test
  that counts the rows read. Reading a run's job tree takes under a second on a library of this size (measured; an index or a
  limit if not). A slow or busy engine never closes the window: the app's own log says why if it quits, and a crash report
  or a log line exists whenever it does. Seen with a large batch on a library on an external volume, where the engine stalled
  for 23 s and was shut down by its host.
  Built (#6732): `fichero-server/src/fichero_server/api/routes/system/actions_registry.py` `invoke_action` runs the action off the event loop
  (`asyncio.to_thread`), so a bulk `workflow_run.delete` does not hold the Activity polls; a run's job tree of 6000 pages
  reads in under a second (`fichero-server/src/fichero_server/execution/jobs.py` `tree`). *Tests:*
  `fichero-server/tests/unit/api/test_actions_invoke_runs_off_the_loop_6732.py`,
  `fichero-server/tests/unit/execution/test_a_large_runs_tree_reads_fast_6732.py`. *Owed:* the delete call still returns
  only when the delete is done (no background completion); no test counts the rows read for a run's step records; the
  app's log line when the engine stalls or quits.
- `activity.pane.one-undo-per-action` — **[PARTIAL]** (#6599, #6588, #6583; open question 7) ONE person's action is ONE step on the
  window's Undo stack, whatever it spans: rows of several projects, runs and jobs together, Archive Finished… and Archive
  Failed included; a run's Delete is undoable like a job's (`workflow_run.delete` gains `workflow_run.undelete`). Until a
  delete is undoable the confirmation says so. Acceptance: deleting a run and a job from two projects at once, then Undo once,
  lists all of them again in their states; Archive Finished… then Undo restores every row. *Built 2026-11-14 night:* a run's
  Delete is undoable (`workflow_run.delete` keeps `deleted_from`, its inverse `workflow_run.undelete`); a project's runs and
  jobs deleted together are ONE step (`ActivityStore.deleteAsOneStep`, `UndoableChange.batch`). *Not yet:* one step across
  several projects (a step is one project's today). Archive Finished… and Archive Failed are one undoable step per project
  too (`ActivityStore.archiveAsOneStep`: `job.archive` by states and `workflow_run.archive`). *Test:*
  `fichero-server/tests/unit/api/test_run_delete_is_undoable_6599.py`, `ActivityUndoTests.runAndJobAreOneStep`, `ActivityUndoTests.archiveFinishedIsOneStep`,
  `test_delete_is_undoable_6583.py`.
  Not built (2026-11-23): one undoable step across several projects (a step is one project's today).
- `activity.pane.empty-says-one-line` — **[OK]** (#6599, #6588; supersedes `activity.window.no-empty-prose`'s blank) a pane with nothing to list says
  "Nothing running" in one line and keeps its status bar; a filter that hides everything says "No activity matches".
  *Built 2026-11-14 night:* `ActivityPane.emptyLine`. *Test:* `fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneFiltersTests.swift` extended (`emptyLine`).
- `activity.pane.verbs-one-word-each` — **[OK]** (#6599, #6588; `activity.pane.commands-through-the-table`) Restart is the one verb
  for running a failed row again; Read Again is the Inspector's verb on a failed PAGE only, not a Project › Activity item
  beside Restart. *Built 2026-11-15:* Project › Activity carries Stop and the verb list (Restart among it), the row's context menu
  the verb list alone; a failed run's Restart already reads the pages it did not do as a new run (`POST /jobs/{id}/retry`
  answers `replaces`). `ActivityToolbarVerbsTests.retryIsTheOneVerb`, `MenuTerminologyBoundaryTests.
  testActivityStopIsInTheMenuBarAndRetryIsTheOneRerun`. *Test:* `fichero/Tests/Unit/general/Models/ActivityPane/ActivityCommandsTests.swift` extended.

**Known broken (the engine review, 2026-11-14, verified in code; each its own issue: #6594, #6595, #6596):**

- `activity.engine.undelete-running-is-a-phantom` — **[OK]** (fixed 9847efc9e, #6594, #6588) Undo of a Stop-then-Delete restores a row as
  `running` with no thread (`undelete_jobs` writes `deleted_from.state` back as is): a row Delete stopped comes back
  `paused` "Stopped by you", never `running`. *Test:* `fichero-server/tests/unit/jobs/test_delete_is_undoable_6583.py::test_a_running_row_deleted_with_stop_comes_back_paused_stopped_by_you`, `::test_the_other_states_come_back_in_their_own_state`.
- `activity.engine.deleted-stays-deleted` — **[OK]** (fixed 9847efc9e, #6594, #6588) a deleted row is never picked and never revived: the lane's
  end write for a deferred or out-of-reach job skips a row with `deleted_at` set; a second Delete of a deleted row is a no-op
  (it does not re-stamp `deleted_at`, so Undo still restores it). *Test:* `fichero-server/tests/unit/jobs/test_deleted_stays_deleted_6588.py::test_a_deferred_end_on_a_deleted_row_leaves_it_deleted_and_not_waiting`, `::test_a_double_delete_then_one_undelete_restores_the_row`.
- `activity.engine.open-queues-nothing-twice` — **[OK]** (fixed 6c5dcd44b, 612773c7b: a paused row is reused, and a person's own request on it lets it run; #6595, #6588, #6584) the open's pending-derivative resume
  (`db/manager.py`) and every enqueue dedupe against a row of the same kind and subject that is waiting OR PAUSED (and not
  deleted), so a relaunch never adds a twin and a deleted row's page is not queued again by the open. *Test:*
  `fichero-server/tests/unit/jobs/test_open_queues_nothing_twice_6588.py`.
- `activity.engine.close-pauses-running-work` — **[OK]** (#6596, #6588) closing a project PAUSES the work running in it
  ("Paused: the project closed") and waits for it to let go of the connection before closing it; never a failure with the
  library's path in its words. *Built 2026-11-16:* a workflow run in flight with a checkpoint is paused as quit pauses it, its record and rows
  saying so before the connection closes, and the row's Continue resumes it from its checkpoint; a recipe's step run, or a
  run with nothing to resume from, is still carried on by its recipe run or marked interrupted at the next open (#5608).
  *Test:* `fichero-server/tests/unit/execution/test_close_pauses_running_work_6588.py` (the run),
  `fichero-server/tests/unit/jobs/test_close_pauses_running_work_6596.py` (the page jobs).
  A recipe run whose own code meets the closed connection (`recipes/runner.py` `_run`) lets that error through, so its
  row is paused in the same words and never failed as "The run stopped on an error in Fichero" (#7088;
  `fichero-server/tests/unit/recipes/test_a_run_whose_project_closed_is_paused_7088.py`).

### Proposed 2026-12-10 (design review; DRAFT until the owner rules): a row says its step, a Tool row its tool, a workflow's name only in the details

The rule for what each row is named is one table, `source/processing-model.md`, section H; a run's row is
`processing.activity.run-row-is-the-recipes-name` there. The lines below are
Activity's half of `source/recipe-designer.md`'s "The names a person sees" (asked for by the owner on 2026-12-10,
paraphrased: Activity and run titles name a step after the workflow that runs it). It keeps the 2026-11-28 tree (Run →
Step → File → Tool) and changes what each row is called. Read from the code at a6114b99b2. Nothing below is built.

- `activity.names.step-row-says-the-step` — **[BROKEN]** (#7118, #6052) a step's row under a recipe run is named by
  the shipped workflow that carries it out ("Transcribe (Kraken)", "Modernización (Spanish)", "Extract Entities"): the
  job tree's `display_name` is the run record's name, and the same name titles the Details' Stages list (with "Step
  <step id>" under it), the Recipes view's step rows, the run strip and a failed step's line. The Steps column and
  the step cards say the Set Up page's title, so one run shows two names for one step. Proposed: every one of them
  shows the `name` the engine serves for the step (`recipes-run.names.every-run-answer-carries-the-step-name`), a run
  per target its target's name; no raw step id is shown under it. Acceptance: a run of Read, Modernise and Translate
  into English lists three step rows with exactly those names in By Run, in the Details and in the Recipes view, and
  "Modernización" appears on none of them. *Tests (to write):* `ActivityStepRowNameTests` in
  fichero/Tests/Unit/general/Views/Activity/; `test_job_tree_step_rows_carry_the_step_name` in
  fichero-server/tests/unit/execution/.
- `activity.names.tool-row-says-the-tool-in-words` — **[BROKEN]** (#7118, #6052) a Tool row and the rows of "What this
  run made" are named by the workflow's node id and the artifact's type as stored ("modern", "transcribe ·
  transcription"). Proposed: a Tool row is named by the Tool's label in words with its model beside it ("Translate ·
  <model>"), and a made thing by what it is in the reader's words ("Translation, English", from
  `source.editor.reading-names-come-from-one-table`). Acceptance: no row of the tree or of the made list shows a node
  id or a raw artifact type. *Tests (to write):* `ActivityToolRowNameTests` in
  fichero/Tests/Unit/general/Views/Activity/.
- `activity.names.workflow-name-only-in-the-details` — **[GAP]** (#7118, #6052) the shipped workflow's name is shown in
  one place in Activity: the Inspector's Details for a selected step row, on a line "Tools" that lists the step's
  Tools in order and, as secondary text, the name of the saved graph they come from, with Open in the Editor. It is
  never a row's name, a column's value or part of a sentence. Acceptance: selecting the Modernise step shows "Tools:
  Files, Modernise" with the graph's name in secondary text, and the table holds that name nowhere. *Tests (to
  write):* `ActivityDetailsToolsLineTests` in fichero/Tests/Unit/general/Views/Activity/.

### Proposed 2026-12-10 (conventions review; DRAFT until the owner rules): what the tree still hides, a file row's verbs, the bars

Activity's part of `reviews/2026-12-10-ux-review-first-pass.md` (section 6), asked for by the owner on 2026-12-10
(paraphrased: the Run > Step > File hierarchy is weak; judge it against the Mac's conventions). The review was read from
the code at d27c9306da; its screenshots are still to take (its Step U0). It keeps the ruled structure (the sidebar, the one
tree, the Inspector, the filter at the bottom) and every line of "Ruled 2026-12-08".

What the review found that the rulings already cover, with nothing new to specify: the table stops at its third level,
because the view nests three loops where the ruling asks for a tree to any depth (`Views/Activity/Pane/ActivityPaneView+Table.swift:96-108`;
`activity.run.tree-follows-the-work`, `activity.run.tree-one-node-model`); the row being worked on is not revealed, though
the functions that find it and its ancestors exist with no caller (`ActivityPane+Files.swift:136-155`;
`activity.run.outline-current-row`, `activity.run.tree-running-path-opens`). Those lines come first.

What is new:

- `activity.pane.cut-reason-is-readable-on-the-row` — **[GAP]** (#7330, #6441; UX review 2026-12-10; file: U4 of the review) app. A
  failed row's words in the State column are at most eight (`activity.pane.text-budget`), so the row also gives the whole of
  it without a trip to the Inspector: the cell's tooltip is the one plain sentence the Inspector shows, and the row's context
  menu has Copy Details, the same text the Inspector's Copy Details copies. A row that folds finished work ("12 done") has a
  triangle and opens to the rows it folded, as any row with children does. View › Activity names the two groupings as the
  sidebar does (Runs, Files), not Group by Run and Group by File. Acceptance: hovering a failed page's State shows the whole
  sentence; Copy Details on that row puts the Inspector's details on the pasteboard; "12 done" opens to twelve page rows; the
  View menu and the sidebar use the same two words. *Not built:* the State cell has no tooltip (`ActivityPaneView+Table.swift:252-255`);
  the context menu is the run verbs only (`Views/Activity/Pane/ActivityPaneVerbs.swift:17-64`); the fold row is drawn as a
  plain row (`ActivityPaneView+Table.swift:101-105`); the menu's titles are at
  `App/Menus/FocusedCommands/FocusedCommandButtons+Activity.swift:181-193`. *Tests (to write):* `ActivityRowReasonTests` (the
  tooltip and the copied text equal the Inspector's sentence and details for a recorded failed row), a fold-row case in
  `ActivityPaneOutlineTests`, `ActivityMenuWordsTests` (the View menu's two titles equal the sidebar's).
- `activity.pane.no-project-says-so` — **[GAP]** (#6441; UX review 2026-12-10; file: U4 of the review) app. With no project open the
  Activity pane and window say so, in the system's empty-content view: "No Project Open", one line ("Open a project to see
  its work."), and an Open Project… button that is the File menu's command. It is not `activity.pane.empty-says-one-line`'s
  case (a project with nothing to list). Acceptance: the Activity window opened with every project closed shows the title
  and the button, and the button opens the project chooser. *Not built:* the pane draws nothing
  (`Views/Activity/Pane/ActivityPaneView.swift:248-249`). *Tests (to write):* a no-project case in `ActivityPaneFiltersTests`.
- `activity.pane.file-row-has-its-verbs` — **[GAP]** (#7330, #7118; UX review 2026-12-10; file: U5 of the review; question 10 below) app.
  A file or page row has verbs of its own in its context menu and in Project › Activity: Show Page (`activity.run.failed-page-inline`'s
  verb) on every file row, done ones included; Restart
  on a failed one (`activity.pane.restart-is-the-one-verb`); Copy Details on a failed one. The run's verbs (Pause, Stop,
  Archive, Delete) stay listed and are dimmed with the reason ("Stop applies to the run"). Acceptance: a done page row offers
  Show Page; a failed page row offers Restart, Show Page and Copy Details; Stop on a page row is dimmed with its reason. It
  adds Copy Details to `activity.run.failed-page-inline`'s "exactly Restart and Show Page", which is why it waits for
  question 10. *Not built:* a file row gets no verb (`Views/Activity/Pane/ActivityPaneVerbs.swift:44-45`). *Tests (to write):*
  a file-row case per state in `ActivityRowControlsTests`.

Proposed and not written as lines until the owner answers question 11: the Table / Graph / Visual switch moves from the
content (`Views/Activity/Pane/ActivityCentreView.swift:11-35`) to the window's toolbar, where a Mac window's view switch is,
and the filter field keeps its place at the bottom (`panes.bar.one-filter-and-options-component`) and offers its tokens as
the person types (state, model, step, file, date) in place of a placeholder that spells the syntax.

```
┌ Activity ─────────────── [ Table | Graph | Visual ] ───────────── Pause All  Stop All ┐
│ ACTIVITY      │ Name                        State             Steps      Time   Cost  │
│  Runs      2  │ ▾ Read Register 3           ◌ Running         2 of 5     4m left $0.42│
│  Files        │   ▾ Read                    ◌ Running         12 of 20                │
│  Recipes      │     ▸ p. 13                 ◌ Reading lines   31 of 40                │
│ RESOURCES     │       p. 14                 ✗ The model refused the page   [Restart]  │  tooltip: the whole sentence
│  Cost         │     ▸ 12 done               ✓                             3m    $0.31 │  opens to its twelve pages
│  ▸ Where      │   ▸ Modernise               ○ Waiting for Read                        │
│ Archived      │ [Filter  ⌕ state: failed ✕ │ model…                          ]  ⋯     │
└───────────────┴────────────────────────────────────────────────────────────────────────┘
```

### Ruled 2026-12-08 (owner, bug #7330; through the manager): the table is a tree with triangles all the way down

The Activity table is a tree with a disclosure triangle at every level, usually **Recipe run › Step › File (page) › Segment (region or
line)** (not a fixed shape, see `activity.run.tree-follows-the-work`), each row carrying its state, progress, time, model and cost. This extends the 2026-11-28 ruling (Run › Step › File) one
level to the Segment; a Tool (the model call, `activity.run.tree-steps-pages-tools`) stays the level under a Segment, or under a
File when the step is not segment-scoped. It reads the same job tree (`GET /api/activity/jobs/{id}`); no second model. A field a
level did not record is empty, never guessed.

- `activity.run.tree-run-level` — **[PARTIAL]** (#7330, #7224; built in part: `ActivityPane.stepOutline`) a run row shows its state,
  "N of M steps", its elapsed time, the model of the step running and the cost so far, and a triangle that opens its steps.
  Acceptance: a run at step 2 of 5 reads "2 of 5 steps", its elapsed time and its cost, and opening it lists the 5 steps.
  *Test (to write):* ActivityRunTreeLevelTests.runRowCarriesStateProgressTimeModelCost.
- `activity.run.tree-step-level` — **[PARTIAL]** (#7330; built in part, the panel lists the run's real steps with names and counts) a
  step row shows its state, pages done of total, its time, its model and its cost, the step running first, then the done and the
  waiting ones, and a triangle that opens its files. Acceptance: a step on 12 of 20 pages reads "12 of 20", its time, model and
  cost, and opening it lists its files. *Test (to write):* ActivityRunTreeLevelTests.stepRowCarriesStateProgressTimeModelCost.
- `activity.run.tree-file-level` — **[PARTIAL]** (#7330) a file row (a page) shows its state, its progress, its time, its model and its
  cost, a failed one its reason (`activity.run.failed-page-inline`), and a triangle that opens the segments of a segment-scoped step.
  Acceptance: a page being worked on reads its state, progress and time, and a failed page its reason on the row. *Test (to write):*
  ActivityRunTreeLevelTests.fileRowCarriesStateProgressTimeModelCost. *Built:* every step of a run lists one file row per page it ran on, each with state, time, cost, model and its own reason; the source step that lists a run's pages and has none under it is named "Choose files", never "Files". *Test:* `fichero-server/tests/unit/execution/test_step_rows_hold_file_rows_activity.py`. *Not built:* the Swift "n of m pages" text in the Steps column.
- `activity.run.tree-segment-level` — **[GAP]** (#7330) a segment row (a region or a line) of a page being worked on shows its
  state, its progress, its time, its model and its cost; it is listed only when the step works on segments (Find Lines, Read) and
  the engine's tree carries them. Acceptance: opening a page in a Find Lines step lists the regions or lines being worked on, each with
  its state. *Test (to write):* ActivityRunTreeLevelTests.segmentRowsListUnderAPageOfASegmentStep; engine side, the job tree's page
  nodes carry their segments: test_job_tree_segments_7330.
- `activity.run.tree-children-load-when-opened` — **[GAP]** (#7330, #7329) a row's children are read only when the row is opened, never
  for a closed row, so the window takes under 2% of a core (`recipes-run.speed.activity-window-cheap`); an open row refreshes its own
  children at most once a second and no update reloads the whole table. Acceptance: with 5 closed steps no request reads their files;
  opening one step reads only that step's files; 100 updates in a second redraw once. *Test (to write):*
  ActivityRunTreeLazyChildrenTests.closedRowsLoadNoChildren and ActivityRunTreeLazyChildrenTests.openingReadsOnlyThatRow.
- `activity.run.tree-running-path-opens` — **[GAP]** (#7330; extends `activity.run.outline-current-row`) the running path, the run, its
  running step, the file and the segment being worked on, is open by itself and moves on as the work does, unless the person closed
  a level on it, which stays closed until they open it again. Acceptance: while page 5 of 20 works the run, the step and page 5 are
  open; a person who closes the step keeps it closed when page 6 starts. *Test (to write):*
  ActivityRunTreeRunningPathTests.runningPathOpensByItself and ActivityRunTreeRunningPathTests.aClosedLevelStaysClosed.
- `activity.run.tree-finished-level-collapses` — **[GAP]** (#7330; extends `activity.run.outline-current-row`) a level whose work is
  finished collapses to one line with its totals ("12 pages done", its time and cost) and opens on click. Acceptance: when page 5 of
  20 finishes its segments fold into the page's one line, and when a step finishes its pages fold into the step's one line. *Test
  (to write):* ActivityRunTreeFinishedLevelTests.aFinishedLevelIsOneLine.

Owner, 2026-12-08, later (bug #7330, through the manager): the tree is not fixed at four levels. It follows the work as it is
nested: recipe run, folder, document, step, tool or sub-step, page, region, line, word, or whatever the run has. The four levels above
are the usual kinds, not a fixed shape.

- `activity.run.tree-follows-the-work` — **[GAP]** (#7330) a run's tree has the levels its work has, each a node of one kind (run,
  folder, document, step, tool, sub-step, page, region, line, word); a level with only one child folds into its parent's row, so a
  run of one folder shows no folder row and a step of one tool shows no tool row, and the tree stays short. Acceptance: a run on one
  folder of two documents shows run, document, step, page; the same run on two folders shows the folder rows too; a step with one tool
  reads as the step alone. *Test (to write):* ActivityRunTreeShapeTests.aLevelWithOneChildFoldsIntoItsParent and
  ActivityRunTreeShapeTests.theTreeHasTheLevelsTheRunHas.
- `activity.run.tools-are-rows` — **[GAP]** (#7330, #7118; owner, 2026-12-08, C12 of the review; keeps the 2026-11-28 ruling, #7118) tools are ROWS in the
  tree, not Inspector-only and not a list under a file: run, step, tool, file or page, region or line or word, to any depth, so a recipe
  shows its steps, each step its tools, down to what each is working on now. A level with one child folds into its parent's row
  (`activity.run.tree-follows-the-work`), so a step of one tool reads as the step. The Inspector shows the selected row's details,
  tool rows included. The 2% budget stays (`recipes-run.speed.activity-window-cheap`): rows are built lazily on expand
  (`activity.run.tree-children-load-when-opened`) and updates coalesce to one a second. Acceptance: a Read step with two tools shows
  step, tool, tool, and under an opened tool the page it works on; a step with one tool shows no tool row; collapsed tool rows build
  no children; 100 updates in a second redraw once. *Test (to write):* ActivityRunTreeShapeTests.toolsAreRowsBetweenStepAndPage and
  ActivityRunTreeShapeTests.collapsedToolRowsBuildNothing.
- `activity.pane.restart-is-the-one-verb` — **[GAP]** (#7330; owner, 2026-12-08, C13 of the review) Restart replaces Retry as the one verb,
  everywhere a person reruns something: the row's button, the context menu, the toolbar, the menu bar, the alert and the popover say
  Restart, and Option swaps in Restart from Scratch (`activity.run.tree-row-restart`). No surface says Retry for it. The engine's
  one route is `activity.engine.restart-any-node`; the per-row retry routes (`POST /api/activity/jobs/{id}/retry`) become that route's
  callers or are removed with their callers moved in the same commit. The ids `activity.retry.*` keep their names until renamed
  in one commit; "Retry-After" and the provider retry layer are not the verb. Acceptance: a failed row, a failed page and a failed
  run each offer Restart and none offers Retry. *Test (to write):* ActivityToolbarVerbsTests.restartIsTheOneVerb and
  MenuTerminologyBoundaryTests.noSurfaceSaysRetry.
- `activity.run.tree-one-node-model` — **[GAP]** (#7330) one generic node (kind, title, state, progress, time, model, cost, thumbnail,
  children loaded on open) draws every level, with no view or model per level: the four level behaviours above are that node's kinds.
  Acceptance: a new kind is a value of the node, and adding one changes no view code. *Test (to write):*
  ActivityRunTreeShapeTests.oneNodeTypeDrawsEveryKind. *Engine:* the job tree's nodes carry `kind`, `title`, `state`, `progress` and
  `has_children` (test_job_tree_generic_nodes_7330).

Owner, 2026-12-08, adds (bug #7330, through the manager): every File and Segment row carries its source image and a way to jump to it.

- `activity.run.tree-row-thumbnail` — **[GAP]** (#7330) every File and Segment row has a small thumbnail of its source image, the page
  or the crop of the segment, read through the app's one thumbnail path and loaded only when the row is on screen and open
  (`activity.run.tree-children-load-when-opened`); a row with no image shows none, never a placeholder that reads as an image.
  Acceptance: an open page row and its segment rows each show their thumbnail; a closed row loads none. *Test (to write):*
  ActivityRunTreeJumpTests.fileAndSegmentRowsCarryAThumbnail.
- `activity.run.tree-row-jump` — **[GAP]** (#7330; extends `activity.run.page-opens-in-source`) a File or Segment row has a jump button
  (an arrow, like Finder's reveal) that opens the main window on that page with the segment selected and zoomed, and a double-click on
  the row does the same. Acceptance: the jump from a segment row selects that segment in the page view and zooms to it; the jump from a
  page row opens the page; the double-click does what the arrow does. *Test (to write):*
  ActivityRunTreeJumpTests.jumpFromASegmentRowSelectsThatSegmentInThePageView and ActivityRunTreeJumpTests.doubleClickJumpsToo.
- `activity.run.tree-failed-row-jumps-to-the-failure` — **[GAP]** (#7330) the jump from a failed row goes to exactly where it failed:
  the failed segment selected and zoomed, or the page when the failure was the page's. Acceptance: a Read step that failed on
  line 7 of page 3 jumps to page 3 with line 7 selected. *Test (to write):*
  ActivityRunTreeJumpTests.aFailedRowJumpsToWhereItFailed.

Owner, 2026-12-08, adds (bug #7330, through the manager): every row has Restart.

- `activity.run.tree-row-restart` — **[GAP]** (#7330) every row at every level has Restart, as a button and in its context menu. A
  click reruns that node and everything under it that failed or did not finish, keeping what is done. Option (the menu
  item reads Restart from Scratch), reruns the whole node, done parts included, as a new reading beside the old: nothing is
  overwritten and the restart is undoable. Restart on a segment reruns only that segment; on a step, that step on its pages; on the
  run, it continues the run. Acceptance: on a page with 3 of 5 lines done, Restart reruns the 2 and
  leaves the 3; Restart from Scratch reads all 5 again as a new reading beside the first, which is still there, and Undo removes the
  new one; the same at segment level. *Test (to write):* ActivityRunTreeRestartTests.restartKeepsWhatIsDone,
  ActivityRunTreeRestartTests.restartFromScratchMakesANewReading and ActivityRunTreeRestartTests.theMenuNamesRestartFromScratchOnOption.
- `activity.engine.restart-any-node` — **[GAP]** (#7330) one engine route restarts any node of the job tree by its id, with a
  `from_scratch` flag (false keeps what is done, true makes a new reading beside the old, undoable); no second route per level.
  Acceptance: the route called on a page node and on a segment node, each with `from_scratch` false and true, reruns what the mode
  says and nothing else. *Test (to write):* test_restart_any_node_page_and_segment_both_modes_7330.

### Ruled 2026-11-14 afternoon: the window, the bottom panel, the log, kept exports (decisions 22-29)

- `activity.window.toolbar-tabs` — **[SUPERSEDED 2026-11-15]** (decision 32, the sidebar: `activity.window.sidebar`) **[PARTIAL]** (#6588; decision 23; supersedes the Group by control of
  `activity.pane.group-by-run-or-by-file`) the Activity window's toolbar has ONE segmented control **Runs | Files | Cost |
  Where** and no search field (the filter is the bottom bar's, `activity.pane.bottom-bar-like-every-pane`); each tab is a grouping plus a
  column set over the same rows: **Runs** by run (Name, State, Steps, Time, Cost); **Files** by file (File, State, Steps it
  went through as its trail, Last run); **Cost** by run (Name, Model, Tokens, Time, Spent, To finish); **Where** by run (Name,
  Runs on: This Mac / Other Mac / Cloud / the cluster's name, Lane, State; a step sent to Hugging Face Jobs or a cluster is a cluster and the cell names the place, "Hugging Face Jobs" or the cluster's name; Cloud is only a priced call to a cloud model provider). The tab is per pane and remembered; a main window's Activity
  pane offers the same four in its head's lens menu. Acceptance: each tab shows its columns; switching keeps a selected row
  selected when it is listed in both. *Built 2026-11-14 night:* `ActivityPane.Tab` (a grouping and a column set each; a
  person's column toggles kept per tab, `ActivityPanePrefs.columns(for:)`; prefs stored before the tabs load, their grouping
  becoming the tab), the segmented control in the window's toolbar, the four in a main window pane's lens menu; Group by
  (View › Activity ▸) lands on Runs or Files. The engine says where each row runs (`runs_on`, `lane`,
  `test_activity_where_6588.py`; a workflow run by its page jobs). Picture: `docs/assets/activity-pane/window-toolbar-tabs.png`.
  The titles follow the tab ("File" and "Last Run" on Files, "Spent" on Cost, `Column.title(in:)`). *Test:*
  `fichero/Tests/Unit/general/Views/Activity/Pane/ActivityToolbarTabsTests.swift`.
- `activity.pane.bottom-bar-like-every-pane` — **[OK; its Metadata button SUPERSEDED 2026-11-15 by decision 35, `activity.pane.columns-from-the-header`]** (#6588; the owner 2026-11-14: "filter bar and metadata button at the
  bottom like in the rest of the app"; `panes.chrome.one-filter-pattern`, `PaneFilterBar`, `PaneFilterField`; supersedes the
  filter field at the top of `activity.pane.history-kept-and-filterable` and the window's Group by row) the pane's one bottom
  bar is the app's: **Metadata** (the column toggles of the one column table, `activity.pane.default-columns`, the same as the
  header's menu) and the **Filter** field (`PaneFilterField`: the tokens as typed, its menu what the list shows: Show
  Archived, Failed, Needs You, Started by automatic, Today); the status line's figures move to the bottom panel in the window. Nothing of Activity's is a custom control at the top but the
  toolbar's verbs and tabs. Acceptance: the pane's view tree has one `PaneFilterBar` at the bottom holding a
  `PaneFilterField` and the Metadata menu, and no filter field above the table. *Built 2026-11-14 night:* the bar holds
  `PaneMetadataButton` (each column of the tab, on or off), `PaneFilterField` (its menu: Show Archived, Failed, Today,
  Started Automatically) and the status figures; the More menu (⋯) is the window's toolbar's, the bar's in a main window's
  pane (`docs/assets/activity-pane/window-bottom-bar.png`). Needs You waits for `activity.pane.needs-you-first`. *Test:*
  `fichero/Tests/Unit/general/Views/Activity/Pane/ActivityBottomBarTests.swift`.
- `activity.window.toolbar-verbs` — **[SUPERSEDED 2026-11-15]** (decisions 30-31: `activity.window.run-controls`, `activity.pane.row-controls`) **[PARTIAL]** (#6588; decision 24) **Pause**, **Continue** and **Stop** are toolbar buttons of
  the Activity window and of a main window while its Activity pane holds the focus, enabled by the Mail rule over the
  selection (the one verb list's definitions, `ActivityPaneVerb`), with the Inspector toggle; the More menu (⋯) keeps Show
  Archived, Archive Finished… and Archive Failed. Acceptance: with a running and a paused row selected all three enable; with a
  done row alone none does; the main window shows them only while the Activity pane has the focus. *Built 2026-11-14 night:*
  `ActivityToolbarVerbsBar` (one control group over the pane's `activityVerbs`, the target Project › Activity reads) in
  the Activity window beside the Inspector toggle and in the main window's leading zone, right of the sidebar, drawn only
  while an Activity pane holds the focus (`docs/assets/activity-pane/window-toolbar-verbs.png`); the More menu (⋯) is in
  the toolbar too. *Removed 2026-11-15:* `ActivityToolbarVerbsBar` and its tests went when the run controls (`activity.window.run-controls`) took its place in both toolbars.
- `activity.window.bottom-panel` — **[PARTIAL]** (#6588; decision 25; supersedes the one-line status bar of
  `activity.pane.less-is-more-table` for the window) the window's foot is a panel per
  tab, figures AND a graph together: **Runs** pages done per minute over the last hour (a sparkline) and "N running · N
  waiting · N blocked · N need you"; **Files** pages done, failed and untouched today; **Cost** spend per hour over the day,
  today's total by provider, tokens; **Where** each place's load (this Mac's lanes busy of their width, calls in flight to
  the cloud, the other Mac and the cluster when connected, "—" when not). Engine: `GET /api/activity/history?minutes=60`
  answers per minute `pages_done`, `pages_failed`, `spend_usd`, `tokens` (and per runtime), derived from what is already kept
  (the jobs' `finished_at`, the spend ledger `llm/spend.py`, the calls' usage), no new recording; the panel reads it once a
  minute and on the change stream. Acceptance: a fixture of 30 pages done over 10 minutes answers 10 buckets summing to 30; the
  Cost panel's today total equals the ledger's; nothing is drawn when there is no history ("No work in the last hour").
  *Built 2026-11-14 night (app):* `ActivityBottomPanel` above the bottom bar in the window: a Swift Charts graph and the
  tab's figures (Runs: pages per minute, green done and red failed, and "N running · N waiting · N need you"; Files: done
  and failed; Cost: dollars per minute, today's by provider, tokens; Where: pages by place, "—" for none), the open projects'
  histories summed (`ActivityService.history`, read once a minute); "No work in the last hour" with no graph when empty; the
  bar's figures leave the window (they are the panel's). Picture: `docs/assets/activity-pane/window-bottom-panel.png`. *Not
  yet:* blocked counts, this Mac's lanes busy of their width. *Test:* the engine half:
  `fichero-server/tests/unit/api/test_activity_history_6588.py`; the app half:
  `fichero/Tests/Unit/general/Views/Activity/Pane/ActivityBottomPanelTests.swift`.
  (Engine note: today's total and its by-provider split are summed from the priced calls of pages finished today (UTC), the one
  source that names providers; the ledger keeps only a day's total.)
- `activity.log.raw-always-rendered` — **[PARTIAL]** (#6588; decision 27; `activity.window.log-levels`) the Inspector's Log is the
  RAW log of the row (every line the engine wrote, its time, level and text, monospaced, wrapped, selectable), rendered whole
  for every row that ran, a page row's log its own lines in its run's log; "Nothing written for this row yet" only for a row
  that has not started; Problems / All / Everything filter it and change nothing else; Copy Log copies exactly what is shown.
  Acceptance: a page that ran six steps shows its lines for each; a waiting row says nothing written. *Built 2026-11-14
  night:* a paused row's line ("Paused: <row>: <why>") is the person's, a warning, so Problems shows it (engine,
  `test_the_paused_rows_log_says_why_it_is_paused`); an empty log says "Nothing written" only for a row not started, "No
  problems in this row's log." under Problems, and "Fichero Server wrote no lines for this row." for one that ran
  (`ActivityLogFilter.emptyWords`). *Built 2026-11-28:* the raw text of the pause's cause is a line of the row's log
  ("<error type>: <error text>", a warning among the developer's lines, so Everything shows it; engine,
  `test_the_paused_rows_log_keeps_the_raw_text_of_its_cause`). *Not yet:* a test of the acceptance's first half, a page
  that ran six steps showing its lines for each (the one page test is a single failed call's row,
  `test_activity_details_log__a_run_with_a_failed_page_says_so_newest_last`). *Test:*
  `fichero/Tests/Unit/general/Models/ActivityLogFilterTests.swift` (`emptyWords`),
  `fichero-server/tests/unit/jobs/test_kept_export_choose_folder_6588.py`,
  `fichero-server/tests/unit/jobs/test_activity_details_5561.py`.
- `activity.pane.done-is-green` — **[OK]** (#6588; decision 26; `activity.pane.one-glyph-per-state`) the done glyph is
  `checkmark.circle.fill` in green; partial the check in green with its dot; failed the red X; everything else secondary. The
  table's state cell and the Inspector's versions draw the one `Glyph.tint`.
  *Test:* `fichero/Tests/Unit/general/Models/ActivityPane/ActivityStateGlyphTests.swift` extended.
- `activity.pane.row-and-inspector-agree` — **[OK]** (#6588; decision 29) a row's Time, count and Cost and its Inspector's
  Elapsed, counts and cost are the same numbers from the same fields (a file row's time is its pages' summed work time and its
  Inspector says so, "work time 48 s"; never a step's 9 s beside the row's 48 s); a time is written "48 s", "3 min", "2 h"
  (no "secs.", no full stop, `activity.pane.text-budget`); local work's cost is blank and a priced call at $0 reads "Free",
  never "$0.00" (`activity.pane.cost-per-row-and-totals`). *Built 2026-11-14:* Free and blank cost (`ActivityPane.costLine`: the engine's 0.0 reads Free,
  its null blank); one short time unit, "48 s", "3 min", "2 h" (`ActivityMonitorRow.duration`). *Built 2026-11-14 night:* one
  `ActivityMonitorRow.elapsedSeconds` (the engine's seconds, else start to end) read by the Time cell, its sort and the
  Inspector, which names a file row's "Work time". *Built 2026-11-15:* a run the engine finds interrupted at the next open ends when it stopped (its close, else the last work heard from it), not when the open noticed, so a 3-minute Kraken run no longer reads "1 h" (`run_account.mark_interrupted_runs` passes `ended_at` to `mark_run_failed`; `test_interrupted_run_ends_when_it_stopped_6588.py`); a paused row's clock stops at the last work heard under it, not now (`jobs.tree`; `test_a_paused_row_stops_its_clock_6588.py`). Acceptance: the fixture's file row and its Inspector read the same
  time; a local Kraken row has no cost; a $0 cloud call reads Free. *Test:* `fichero/Tests/Unit/general/Models/ActivityPane/ActivityDefaultColumnsTests.swift` extended.
- `activity.pane.started-by-is-honest` — **[OK]** (#6588; `activity.pane.icons-say-source-and-kind`) the source glyph is a
  person only for a person's own act; the engine's own starters (`kept export`, `synced folder`, `automatic`, a schedule, a
  trigger) are automatic. Acceptance: `started_by: "kept export"` maps to automatic. *Built 2026-11-14 night:*
  `ActivityMonitorRow.automaticStarters` holds the engine's `jobs.BACKGROUND_STARTERS` (less schedule and trigger, their
  own glyph). *Test:*
  `fichero/Tests/Unit/general/Models/ActivityRowIconsTests.swift` extended.
- `activity.kept-export.one-row-per-export` — **[OK]** (#6588; decision 28; `kept_export.py`) the work changing queues ONE job
  per kept export (subject the export's id, the pages to rewrite gathered in its detail), never one per page; while it waits,
  more changes join it and push its quiet period; its row reads "Update kept export · <folder name> · N pages". When the
  folder is gone the job ends PAUSED "The export folder is gone" with Choose Folder… and nothing more is queued for that export
  until the folder is chosen again or Write Now is pressed; a per-export switch **Keep up to date** (on by default) turns the
  automatic rewrite off, Write Now still writing. Acceptance: ten page edits queue one row naming ten pages; with the folder
  removed, ten more edits add no row and the one row is paused with the fix; switching Keep up to date off queues nothing on
  an edit. *Built 2026-11-14:* one row per export (subject the export's id, `pages` and `keys` in its detail, the
  kind's `names` hook naming the row), a gone folder PAUSES it (`jobs._PAUSED_NOT_FAILED`; the path kept for Copy Details),
  Continue writes what waited, Write Now joins the row and drops its quiet period; removing the export ends its waiting or
  paused row ("The export was removed"). *Built 2026-11-14 night (engine):* `PATCH /api/export/kept/{id}`
  (`export.update`, audited) chooses the folder again (checked as at keep, 422 in words, nothing changed) and lets the row
  its gone folder paused write there, or switches `keep_up_to_date` (a column, on by default; off, `queue_rewrites`
  queues nothing, Write Now still writes); the gone folder's failure offers `choose-folder` then `resume`; the contract
  regenerated; the listed paused row carries its failure, the `choose-folder` action naming the export
  (`jobs.paused_failure`). *Built the same night (app):* the row's one button is Choose Folder… (a folder icon; the system
  folder panel, then `KeptExportStore.chooseFolder`), the alert's button "Choose Folder…", and the project Inspector's
  Kept Exported row has a **Keep up to date** switch and Choose Folder… beside Write Now
  (`docs/assets/activity-pane/pane-export-folder-gone.png`). *Test (app):* `KeptExportStoreTests.chooseFolderAndKeepUpToDatePatch`
  (`fichero/Tests/Unit/general/Models/KeptExportStoreTests.swift`), `ActivityErrorRowTests.primaryFix`
  (`fichero/Tests/Unit/general/Models/ActivityErrorRowTests.swift`). *Test:*
  `fichero-server/tests/unit/jobs/test_kept_export_one_row_6588.py` (4, green),
  `fichero-server/tests/unit/jobs/test_kept_export_choose_folder_6588.py` (6, green; both files run again 2026-11-27 on the
  worker Mac: one row for ten edits, a gone folder's paused row with no row added, Keep up to date off queuing nothing).

### Ruled 2026-11-15 morning: run controls, the sidebar, models, graphs, columns, the log, recipes (decisions 30-37)

- `activity.window.run-controls` — **[PARTIAL]** (#6588; decision 30) the toolbar's leading item, in the Activity window and every
  main window, is Play/Pause (one button: Pause while anything runs or waits, Play while a Pause All is outstanding,
  disabled when neither) and Stop. **Pause All** pauses every running and waiting job and run of every open project (a
  person's too: a running page finishes, then the run holds), marks each with the one pause's id, and sets the global
  background pause so nothing new starts; ONE undo step. **Play** (Continue All) resumes exactly the jobs that mark names and
  clears the background pause; a row paused by hand before stays paused. **Stop All** asks once ("Stop 3 runs and 41 waiting
  jobs? Their work so far is kept; Restart runs them again.") and stops every running and waiting job; not undoable (Restart is
  its way back). The engine owns all three: `activity.pause_all`, `activity.continue_all`, `activity.stop_all`, audited
  actions over every open project's queue, and the summary says which the button shows (`controls: "pause" | "play" |
  "none"`, `stoppable: n`). Acceptance: two projects, a person's run and 20 waiting thumbnails: Pause All leaves none
  running; a row paused by hand before stays paused after Play; Undo of Pause All is Play's effect; Stop All ends them
  cancelled with their done pages kept. *Built 2026-11-15:* the engine's `jobs.pause_all` / `continue_all` / `stop_all` (the `held_by` mark), the three routes and actions, the summary's `controls` and `stoppable`; the app's `ActivityRunControlsBar` at the far left of the Activity window and of every main window, over every open project, Stop asking once. *Not yet:* one undo step across projects (each project's Pause All is its own step); a real-run check. *Test:* `fichero-server/tests/unit/execution/test_pause_all_continue_all_6588.py`,
  `fichero/Tests/Unit/general/Views/Activity/Pane/ActivityRunControlsTests.swift`.
- `activity.pane.row-controls` — **[OK]** (#6588; decision 31) the selected or hovered row's trailing cell shows its own
  Play/Pause (by its state, `ActivityPaneVerb.pause` / `.resume`) and Stop, small, borderless, through the one verb list;
  nothing for a row neither allows. The toolbar holds no selection verbs; the context menu and Project › Activity keep them.
  *Built 2026-11-15:* `ActivityMonitorRow.rowControls` (Pause or Continue by state, Stop; never what the worded button offers) drawn as small borderless icons in the State cell of the selected or hovered row (the hover is each cell's own state, `ActivityHoverTrackingView`, so a hover redraws one cell, not the table). *Test:* `fichero/Tests/Unit/general/Views/Activity/Pane/ActivityRowControlsTests.swift`.
- `activity.window.sidebar` — **[PARTIAL]** (#6588; decision 32; supersedes `activity.window.toolbar-tabs`) the Activity window
  is a `NavigationSplitView`: a source list (Runs, Files, Recipes, Cost; Models, a section of its own,
  `activity.window.models-tree`; Archived), the table, the Inspector. Each item is a grouping plus a column set over the
  same rows (Runs, Files, Cost as the tabs had them; Archived the archived rows by run); the item is remembered per window;
  each item's count of rows needing you is its badge. Acceptance: choosing Files lists by file; Archived lists only archived rows and Show Archived leaves the More
  menu. *Built 2026-11-15:* the window is a `NavigationSplitView` laid out by the pane (sidebar, centre, the window's Inspector beside the centre); the source list Activity (Runs, Files), Resources (Cost, Where), Archived (`ActivityPane.Tab.archived`: the archived rows only); Runs badged with the rows needing you (`ActivityPane.needsYouCount`); the tabs left the toolbar, which leads with the run controls (`docs/assets/activity-pane/window-sidebar.png`). *Built since:* Recipes (`ActivityPane.Tab.recipes`, `activity.window.recipes`) and the models under Where (`ActivityPane.Tab.place`, `activity.window.models-tree`). *Not yet:* Show Archived leaving the More menu (still in it, `ActivityPaneView+Chrome.swift`). *Test:* `ActivityWindowSidebarTests.swift`. *Built 2026-11-16, #6661:* opening the window ended the app with "more Update Constraints in Window passes than there are views in the window", because the centre runs under the sidebar and the Inspector, so the minimum it reports is its own plus both side columns' widths, and the window counts the sidebar again; a centre minimum read from the table did not fit the 980 pt window, and the passes looped. Every column's range is now fixed (`ActivityPaneView+WindowLayout.swift`: sidebar 180–260, Inspector 280–440, centre at least 160 × 300) and the window's minimum width is derived from them with each side column at its widest (1140 pt). *Test:* `fichero/Tests/Unit/general/Views/Activity/Pane/ActivityWindowLayoutTests.swift`.
- `activity.window.models-tree` — **[PARTIAL]** (#6588; decision 33) the sidebar's Models section is place › provider › model:
  **This Mac** (Kraken, each embedding model, MLX and Ollama models), **Remote** (another Mac by name, a cluster: ACENET),
  **Cloud** (Anthropic, OpenAI, Hugging Face, …), from the engine's one list `GET /api/activity/models`: each model's id,
  name, place, provider, `loaded` (held in memory, this Mac's from the model registry; a remote one's as its host says),
  `active` (a call or page in flight now), the rows it runs now, and today's pages and calls. Its icon: filled when loaded,
  hollow when not; a green dot (animated while working) when active. Choosing a model lists the rows it ran or runs (by
  `model` and `runs_on`); choosing a provider or place lists all of theirs. A model used today and not loaded stays listed,
  hollow. Acceptance: with Kraken reading and an embedder loaded idle, Kraken is filled with the dot, the embedder filled
  without, a cloud model used this morning hollow. *Built 2026-11-15:* the engine's `GET /api/activity/models` (`workflows/activity_models.py`: the job rows' model and each call's provider, model and place; `models_held`; Kraken's memory the size its load is given, marked estimated) and the sidebar's Models section, place › provider › model, read every ten seconds, the icon filled while loaded, a green dot while working, the memory beside it; a model or provider picked filters the centre by `model:`. *Ruled 2026-11-16, the owner's words paraphrased:* the places are the children of **Where** in the sidebar, and every place work can run is listed before anything ran there: this Mac, another Mac, a cluster (ACENET), the cloud; the models on this Mac are listed loaded or not. *Built 2026-11-16:* the engine's answer carries `places` (this Mac always; another Mac by the host of a provider row whose Server URL is off this Mac; each cluster set up by its name, a read on it named the same; each cloud provider set up) and lists every model installed on this Mac (the local catalogue's Kraken, MLX, spaCy and Whisper models, read once a minute), not loaded until held; the sidebar's Where row discloses place › provider › model, a place or provider set up with nothing under it listed on its own, and the separate Models section folded into it. *Not yet:* a model's Inspector; listing by `runs_on` as well as the model's name; Ollama's own model list (it needs a call to the server); seen on screen (the night's run lost the screen to the lock). *Test:* `fichero-server/tests/unit/api/test_activity_models_6588.py` (`test_a_model_installed_and_not_held_is_listed_not_loaded`, `test_every_place_set_up_is_listed_used_or_not`),
  `ActivityModelsTreeTests.swift` (`placesSetUp`, `answersMerged`).
- `activity.window.graph-on-every-view` — **[OK]** (#6588; decision 34; extends `activity.window.bottom-panel`) the bottom
  panel is on every sidebar item, 180 pt tall by default, its divider dragged and its height kept per window: Runs and
  Files as built; Recipes pages per minute by recipe; Cost as built; a model or place its pages and calls per minute
  (`/api/activity/history` grouped by model). Acceptance: every item draws a graph; the height survives a relaunch.
  *Built 2026-11-15:* every sidebar item draws its graph, with time and count axes, under the rows in a `VSplitView` whose divider the person drags (`docs/assets/activity-pane/window-graphs.png`). *Not yet:* the height kept across relaunch; Recipes' and a model's own graphs. *Test:* `ActivityBottomPanelTests.swift` extended. *Built 2026-11-16, #6661:* the `VSplitView` is gone (an AppKit split view inside the window's split view re-reported its panes' sizes every pass); the rows over the graphs are `ActivityGraphsSplitStack`, drawn in SwiftUI, its divider dragged or adjusted by VoiceOver, the height kept per window (`@SceneStorage`) and clamped so both panes keep their minimums. *Test:* `fichero/Tests/Unit/general/Views/Activity/Pane/ActivityWindowLayoutTests.swift`. *Built 2026-11-16:* the engine's history answers `by_recipe` (pages per minute by the recipe a page ran under: a recipe run's steps are the project's recipe, a workflow run on its own its workflow, `activity_recipes.recipe_of_run`) and `by_model` (pages and calls per minute by the model's id in the Models tree); Recipes draws its pages stacked by recipe, and a model, provider or place picked under Where draws its own pages (bars) and calls (a line) with "12 pages · 30 calls in the last hour". *Test:* `fichero-server/tests/unit/api/test_activity_history_6588.py` (`test_pages_and_calls_by_recipe_and_by_model_land_in_their_minutes`), `ActivityBottomPanelTests.swift` (`recipesGraph`, `pickedModelGraph`, `seriesMerged`).
- `activity.pane.columns-from-the-header` — **[OK]** (#6588; decision 35; supersedes the Metadata button of
  `activity.pane.bottom-bar-like-every-pane`) the columns are chosen from a column header's context menu, and their
  visibility, widths and order are kept per sidebar item (`TableColumnCustomization`, stored with the pane's prefs); the
  bottom bar holds the filter only. Acceptance: a column widened stays widened after a relaunch; the bar has no Metadata
  button. *Built 2026-11-15:* the Metadata button is gone; the table's `TableColumnCustomization` (kept per item in the pane's prefs) gives the header's column menu and keeps widths and order. *Test:* `fichero/Tests/Unit/general/Views/Activity/Pane/ActivityToolbarTabsTests.swift` (`rememberedPerTab`).
- `activity.log.like-xcode` — **[OK]** (#6588; decision 36; extends `activity.log.raw-always-rendered`) the Inspector's log is
  a list, one engine line per row (time, level glyph, text, monospaced, long lines wrapped); a click selects a line, shift
  and command select many; ⌘C and Copy copy the selected lines (all when none); the log's find field highlights each match
  and steps through them; the level filter stays. Not editable. *Built 2026-11-15:* `ActivityLogLinesView` (number, level glyph, time, text; click, shift, command; ⌘C; the find bar with "2 of 5" and up/down) over `ActivityLogList`'s rules; Copy Log becomes Copy Lines while lines are selected (`docs/assets/activity-pane/inspector-log.png`). *Test:* `fichero/Tests/Unit/general/Models/ActivityLogListTests.swift`.
- `activity.window.recipes` — **[PARTIAL]** (#6588; decision 37; an exception to `activity.pane.children-are-what-it-works-on`'s
  two levels) the Recipes item lists each recipe (name and version) with its runs under it and each run's steps under
  that. A recipe row: runs, pages done and failed, failed %, seconds a page (median), cost a page, last run. A run row: its
  scope (folder), started, outcome, the same rates. A step row: its node's name, model and place, pages done and failed,
  seconds a page, tokens, cost. The Inspector of a run draws its graph as the node editor does (the run's stored
  `workflow_snapshot` / `diagram_mermaid`), each node with its done, failed and seconds; of a recipe, its runs' rates side by
  side. Engine: `GET /api/activity/recipes?days=30` answers it from what is kept (the runs' timelines and usage,
  `run_view.step_timing`), no new recording. Acceptance: two runs of one recipe, one with Kraken (3 of 20 failed) and one
  with Qwen (0 failed), read 15% and 0% failed with each step's model; the run's Inspector draws its nodes with counts.
  *Built 2026-11-15:* the engine's `GET /api/activity/recipes` (`workflows/activity_recipes.py`, from the run records and each run's job tree) and the sidebar's Recipes item: an outline table recipe › run › step (Runs, Model, Pages, Failed, Failed %, A Page, Cost a Page, When) over the graphs (`ActivityRecipesView`). *Ruled 2026-11-16, the owner's words paraphrased, looking at the Recipes item:* the step runs of a recipe run are its steps, in order, and the recipe is the project. *Built 2026-11-16:* a workflow run whose job hangs under a `run-a-recipe` job is one STEP row of that recipe run (its workflow's name, model and place, pages, time, tokens, cost), the steps in the order they ran, and the recipe runs list under the project's recipe (the project's name, `activity_recipes.project_recipe_name`); a workflow run on its own is still its own recipe. *Not yet:* the recipe's version; the run's node graph in the Inspector. *Test:* `fichero-server/tests/unit/api/test_activity_recipes_6588.py` (`test_a_recipe_runs_steps_are_its_steps_in_order_under_the_project`), `ActivityRecipesViewTests.swift`.

- `activity.window.centre-views` — **[PARTIAL]** (#6588; decisions 38-39) the centre's head carries a view picker, **Table |
  Graph | Visual**, per sidebar item and remembered: Table is the rows (every item); Graph the item's rows over time (the
  history, `GET /api/activity/history`, by the item's grouping: Runs and Recipes pages per minute, Cost spend, a model or place
  its pages, calls and memory); Visual draws the selection: a run as its node graph (`activity.window.recipes`'s Inspector
  drawing, full size), work as a timeline of bars per lane or per model (each row a bar from start to end, coloured by state),
  a cluster its jobs on a timeline (queued, then running). An item with no Visual meaning offers Table and Graph. Acceptance:
  Runs offers all three; choosing Visual on a run draws its nodes; the choice survives a relaunch. *Test:*
  `ActivityCentreViewsTests.swift`. *Built 2026-11-16:* the window's centre carries the picker (`ActivityCentreView`: Runs, Files, Archived and Where offer Table, Graph and Visual; Recipes and Cost Table and Graph), the choice kept per item in the pane's prefs (`centreViews`); Table is the rows (or Recipes' outline) over the graphs as before, Graph the item's graphs full size, Visual a timeline (`ActivityTimeline`: each row's work a bar from its start to its end, a run drawn by its pages, on the line of its lane or its model, coloured by state). *Built 2026-11-17:* Recipes offers Visual too: each recipe's newest run drawn as its steps, node after node in the order they ran, each with its model, pages done and failed and time a page, tinted by how it went (`ActivityRunGraph`, from the Recipes answer). *Not yet:* a run's node graph on the node editor's own canvas (it needs the run's stored workflow, which the Recipes answer does not carry), a cluster's jobs on a timeline (its phases), seen on screen. *Test:* `ActivityCentreViewsTests.swift` (`offered`, `remembered`, `timeline`).
- `activity.window.views-are-panes` — **[PARTIAL]** (#6588; decision 40; `panes.chrome.one-filter-pattern`) the Activity
  sidebar, the centre (with its views) and the graphs are pane kinds of the app's pane system, with its head and its footer
  (`PaneFilterBar`), and the Activity window is those panes in its own
  layout; no Activity-only chrome. No main window shows any of them (owner 2026-12-10, `activity.main-window.no-pane-kind`,
  which takes back the offer built below). Acceptance: the Activity window's centre and its graphs are the same view type,
  with the app's pane head and footer. *Test:* `ActivityPaneKindsTests.swift`. *Built 2026-11-16:* the pane kind `activityGraphs` ("Activity Graphs"; `PaneKind`, `PaneSpec.Kind`, `PaneFocus`) is this: a main window's kind menu offers it beside Activity, a workspace keeps it, and focused it is its own kind for Split and Close; it is `ActivityPaneView` in its graphs-only mode (the app's pane head with its kind switcher, its lens the item whose graphs it draws, the history read as the window reads it), so the window's centre and the pane are one view type. *Not yet:* the Activity window's sidebar as a pane of its own; the window assembled from pane-list leaves rather than its own split view; seen on screen. *Test:* `ActivityPaneKindsTests.swift` (`offered`, `kept`, `focused`), `PaneHeadKindSwitcherParityTests.swift`.
- `activity.graphs.own-pane` — **[OK]** (in the Activity window only since 2026-12-10: a main window opening the graphs as a pane goes with `activity.main-window.no-pane-kind`) (#6588; decision 41; supersedes the fixed panel of `activity.window.bottom-panel` and
  the fixed height of `activity.window.graph-on-every-view`) the graphs are a pane: under the centre by default, its divider
  dragged, and maximised full size like any pane (and back); it follows the sidebar's selection. Acceptance: maximising it
  fills the window's centre; restoring it gives the height it had. *Built 2026-11-15:* the graphs' Full Size button fills the centre with them (kept per window, `@SceneStorage`) and Show the Table brings the rows back. A main window opening it as a pane is `activity.window.views-are-panes`, below. *Test:* `ActivityBottomPanelTests.swift` extended. *Built 2026-11-16, #6661:* the graphs' height is kept per window by `ActivityGraphsSplitStack` (`@SceneStorage`), so Full Size and back gives the height it had. *Test:* `fichero/Tests/Unit/general/Views/Activity/Pane/ActivityWindowLayoutTests.swift`. *Built 2026-11-16:* a main window opens the graphs as a pane of its own, "Activity Graphs" (`activity.window.views-are-panes`). *Test:* `ActivityPaneKindsTests.swift`.
- `activity.resources.everything-measured` — **[PARTIAL]** (#6588; decision 42; `activity.window.models-tree`) the engine answers,
  per model, `memory_bytes` (a process of its own: its resident size, `execution/models_held.py`; Kraken's readers: the size
  the throttle gives them, marked `estimated`), `loaded_at`, and today's `pages`, `calls`, `seconds`; per cluster job (the
  remote jobs, `workflows/remote_jobs.py`), `queued_seconds`, `run_seconds` (from its phase history), node hours and cost when
  the cluster reports them; per Mac, memory used of its total, processor, lanes busy of their width. The Inspector of a model,
  a cluster job or a place shows them; the Models tree's rows show memory; the Graph view draws them over time. What nothing
  measures is "—", never 0. Acceptance: an embedder loaded shows its resident megabytes; Kraken shows "~2.5 GB (estimated)";
  a cluster job of 40 min queued and 12 min run reads both. *Test:* `fichero-server/tests/unit/api/test_activity_models_6588.py`
  extended, `test_cluster_job_times_6588.py`. *Built 2026-11-16:* a remote read stamps each shard when it is sent, first seen running and seen ended, and its status answers `times` (time queued and time run summed over its shards, node hours, and cost where the target has a price), drawn in the run's Inspector ("40 min queued · 12 min run · 0.2 node-hours"); the Models answer carries `this_mac` (memory used of its total from the kernel's share free, the processor's last-minute load over its cores, each lane's jobs running of its width), drawn on This Mac's row under Where with the busy lanes in its help; each model's memory as before. *Not yet:* `loaded_at` (nothing records when a model loaded); the Inspector of a model or a place; the Graph view of them over time; a cluster's own report of node hours and cost (Slurm's accounting); seen on screen. *Test:* `fichero-server/tests/unit/remote_read/test_cluster_job_times_6588.py`, `test_activity_models_6588.py` (`test_this_mac_is_measured_or_says_it_is_not`), `ActivityResourcesMeasuredTests.swift`. *Built 2026-11-20:* (#6745) `models_held` also lists each loaded YOLO layout model, with no size (nothing measures it); test `test_a_loaded_kraken_and_yolo_model_are_listed_loaded_6745`.

### Ruled 2026-12-10: Activity is a window only (decisions 43 and 44)

These lines take out of the main window what the lines above put there. Each is **[GAP]** until the app code it names is
gone. The work is one issue, "Remove the Activity and Models panes from the main window (owner ruling 2026-12-10)", filed from
`_issue-actions/activity-pane.txt` when this spec lands (it has no number before that); #6441 and #6588 are the issues that
built what goes. The Models pane goes in the same change (`models-and-compute-window.md`, `models.main-window.no-models-pane`).
Paths are under `fichero/fichero/`.

- `activity.main-window.no-pane-kind` — **[GAP]** (#6441, #6588; decision 43; supersedes the main-window half of
  `activity.pane.is-a-pane-kind`, `activity.window.views-are-panes` and `activity.graphs.own-pane`; app) no pane head of a
  main window offers Activity or Activity Graphs in its kind switcher, no main window mounts `ActivityPaneView`, and a
  workspace holds no Activity or Activity Graphs leaf (what a workspace saved with one does on restore is question 12).
  The kind stays only as what the Activity window is built from. Hosted today, and removed by this line:
  `Views/Shell/ContentView/Layout/PaneSpec.swift` (`Kind.selectableKinds` offers `activity` and `activityGraphs`),
  `Views/Shell/PaneHead/PaneChromeMenu.swift` (the kind rows built from that list),
  `Views/Shell/ContentView/Layout/ContentView+PaneSpecs.swift` (the two leaves that mount `ActivityPaneView` and the focus
  they set), `Views/Shell/ContentView/Layout/PaneFocus.swift` (`activity`, `activityGraphs`),
  `Views/Shell/ContentView/ContentView+StateDisplay.swift`, `App/Menus/UndoRouting.swift`,
  `App/Menus/WorkspacesMenuBody.swift` and `Views/Shell/WindowLayout/WorkspaceLayoutPreview.swift` (the arms that name the
  two kinds in a main window), and `fichero-core/Sources/FicheroCore/Panes/PaneKind.swift` (`PaneKind.activity` and `.activityGraphs` as leaves a main
  window's pane list may hold). Acceptance: the kind menu of every pane head in a main window lists neither Activity nor
  Activity Graphs; the main window's view tree holds no `ActivityPaneView`; the Activity window still shows its table,
  its graphs and its Inspector. *Test:* MainWindowHasNoActivityPaneTests (fichero/Tests/Unit/general/Views/Shell/, to
  write); `ActivityPaneKindsTests.swift`, `ActivityPaneKindTests.swift` and `PaneHeadKindSwitcherParityTests.swift`
  changed to say the kinds are not offered.
- `activity.main-window.no-sidebar-mode` — **[GAP]** (#6441; decision 43; supersedes the re-homing of
  `activity.pane.is-a-pane-kind`; the carried section's open question 5 asked whether the mode is kept; app) the main
  window's sidebar has no Activity mode and no row that lists runs or jobs: nothing a person chooses in the sidebar puts
  Activity's table or a run's details in the main window's panes. Hosted today, and removed by this line:
  `Models/SidebarViewTypes.swift` (`.activity(ActivitySelection?)`), `App/ViewModeTypes.swift` (`activity`),
  `Models/SidebarItem.swift` (`activity`, `activityRun`), `Views/Sidebar/State/SidebarStateManagers.swift`
  (`SidebarBrowserDestination.activity`), `Views/Shell/ContentView/ContentView+Navigation.swift` (the `.activity` arm,
  lines 369 to 390: the mode's `ActivityPaneView` and `ActivityDetailsView`),
  `Views/Shell/ContentView/Layout/ContentView+DetailLayout.swift` (the `.activity` arms, lines 202 to 283 and 528),
  `Views/Shell/PaneContentPlan.swift` (`activityRun`) and `Views/Shell/ContentView/ContentView+Persistence.swift` (a session
  saved in the Activity mode, or as "batches" or "batch", restores to the Library, not to `.activity`). The compact
  stack's Activity screen, which a device with one window uses, is question 13. Acceptance: the sidebar of a main window
  lists no Activity; a session saved in the Activity mode opens on the Library. *Test:* MainWindowHasNoActivityModeTests
  (fichero/Tests/Unit/general/Views/Shell/, to write).
- `activity.main-window.no-inspector-section` — **[GAP]** (#6441; decision 43; supersedes the main-window clause of
  `activity.pane.inspector-shows-the-selected-row` and of `activity.window.is-the-pane-plus-inspector`; app) a main
  window's Inspector never shows the Activity section; the section belongs to the Activity window's Inspector alone.
  Hosted today, and removed by this line: `Views/Shell/ContentView/Layout/ContentView+DetailLayout.swift` (lines 548 to
  563: `ActivityInspectorSection(pick:)` and `inspectsActivity`), `Models/WindowState.swift` (`activityPick`) and its
  writers in `ContentView+Navigation.swift` and `ContentView+PaneSpecs.swift`. Acceptance: with a run going, a main
  window's Inspector shows the document's sections whatever pane has the focus; the Activity window's Inspector shows the
  selected row as before. *Test:* MainWindowHasNoActivityPaneTests (the same file, to write);
  `ActivityInspectorSectionTests.swift` unchanged.
- `activity.main-window.opens-the-window` — **[GAP]** (#6441; decision 44; `activity.popover.summary`) what a main window
  keeps of Activity only opens the Activity window: the toolbar's status item shows that work is going, its popover is the
  summary, and Show and Open Activity in it always open the window (today they first look for an Activity pane in the
  front window: `Views/Shell/Toolbar/ActivityStatusToolbarItem.swift`, lines 175 and 183, and `revealActivityPane` in
  `Views/Shell/ContentView/ContentView+EventHandlers.swift`, which goes); Show in Activity on a page or a folder writes the
  window's selection and opens the window, as built; Window › Activity (⌥⌘0) is unchanged. The global run controls of
  decision 30 stay in the main window's toolbar (`ContentView+Toolbar.swift`, `ActivityRunControlsBar`): they act on all
  work and show none of Activity's rows. Acceptance: Show in the popover opens the Activity window from a main window in
  any layout; no command in a main window changes what its own panes show to Activity. *Test:*
  `ActivityWindowIsAPaneTests.swift` (changed: Show opens the window), MainWindowHasNoActivityPaneTests (to write).

### Proposed 2026-12-11 (surface review; DRAFT until the owner rules): the job kinds and their names

The Fichero Server surface review of 2026-12-10 found that no spec names a job kind, though `activity.every-kind-reports`
is about that list. This is the list, read from the registry (`fichero-server/src/fichero_server/execution/jobs.py`,
`register_kind`, `kind_name`) with every module's kinds loaded. The review counted 47 kinds; the registry holds 52 today:
`convert-a-model`, `find-lines`, `find-regions`, `read-a-line`, `read-a-page` and `workflow-step` are registered and were
not in its list, and its `worker` is not a registered kind.

How to read it. **Name in Activity** is what a row of the kind shows: the recipe job's name where the recipe's job list
has one for the kind, else the name the kind registers, else its id. **Lane** is the queue it waits in (the nine lanes of
"Never in the way: lanes and throttling"). **Model** is the model it declares, so that work for one model is grouped.
**Row**: a *queued* kind is run by its lane; a *handed in* kind is run by something else (a recipe run, a provider call)
and reports its row. **Stops while running**: the kind has a stop of its own that reaches running work. Every queued
kind pauses, resumes, cancels and retries while it waits, through the one job API (`activity.pause.per-job`,
`fichero-server/tests/unit/jobs/test_every_kind_has_its_controls.py`); `run-a-recipe` and `workflow` also pause while
they run. **Proposed name** is given only where this spec proposes a change.

| Kind | Name in Activity | Lane | Model | Row | Stops while running | Proposed name |
|---|---|---|---|---|---|---|
| `arrange-folder` | Keep a synced folder arranged | database | — | queued | — | — |
| `ask-a-model` | (none: the row shows `ask-a-model`) | local-ml | — | handed in | — | Ask a model |
| `batch` | Batch | local-ml | — | handed in | — | — |
| `chain` | Chain run | local-ml | — | handed in | yes | — |
| `check` | Check | remote | — | queued | yes | — |
| `check-lines` | Check lines against the page | local-ml | — | queued | yes | — |
| `cloud-batch` | Cloud batch | remote | — | queued | yes | — |
| `compare-line-finders` | Compare the line finders | local-ml | — | queued | — | — |
| `convert-a-model` | Convert a model for MLX | local-ml | — | handed in | — | — |
| `cut-into` | Cut into words or characters | database | — | handed in | — | — |
| `download-model` | Download a model | network | — | queued | yes | — |
| `edited-picture` | Make edited pictures | images | — | queued | — | — |
| `embed` | Embed for search | embed | embedder | queued | — | — |
| `embed-knowledge` | Embed claims and entities for search | embed | embedder | queued | — | Embed statements and entities for search |
| `evaluate-models` | Evaluate models on held-out pages | local-ml | — | queued | yes | — |
| `find-documents-in-a-folder` | Find documents in a folder | images | — | queued | yes | — |
| `find-lines` | Find lines | local-ml | — | handed in | — | — |
| `find-models` | Find reading models online | search | — | queued | — | — |
| `find-regions` | Find regions | local-ml | — | handed in | — | — |
| `gather-reasons` | Gather a palaeographer's reasons | remote | — | queued | yes | — |
| `image-operation` | Image operation | images | — | queued | — | — |
| `import-folder` | Import a folder | database | — | queued | — | — |
| `import-iiif` | Import from IIIF | network | — | queued | — | — |
| `kg_metrics` | Recompute knowledge-graph figures | database | — | queued | — | — |
| `make-a-vector` | Make vectors for search | embed | embedder | queued | — | — |
| `metrics` | Recompute library figures | database | — | queued | — | — |
| `nlp-draft` | Read names (NLP draft) | embed | spacy | queued | — | Read names |
| `read-a-line` | Read each line | local-ml | — | handed in | — | — |
| `read-a-page` | Read the whole page | local-ml | — | handed in | — | — |
| `read-at-scale` | Read at scale | remote | — | queued | yes | — |
| `read-from-folder` | Read back a synced folder | database | — | queued | — | — |
| `read-names-again` | Read names again after a correction | embed | spacy | queued | — | — |
| `reanchor` | Check page shapes against their images | database | — | queued | — | — |
| `reasons-ab` | Measure the reasons A/B | remote | — | queued | — | — |
| `reindex` | Reindex search | embed | embedder | queued | — | — |
| `repair` | Repair the library | database | — | queued | — | — |
| `repair-reading-fields` | Put back the text of reading fields (repair) | database | — | queued | — | Put back the text of reading fields |
| `retrain-link-predictor` | Retrain the link predictor | local-ml | — | queued | — | — |
| `run-a-recipe` | Run the recipe | recipes | — | queued | yes | — |
| `segment-lines` | Find lines | local-ml | kraken:blla | queued | — | Find lines on imported pages |
| `thumbnail` | Make thumbnails | images | — | queued | — | — |
| `tidy-the-run-history` | Tidy the run history (housekeeping) | database | — | queued | — | Tidy the run history |
| `tie-text-to-lines` | Tie text to lines | local-ml | — | queued | yes | — |
| `train-a-model` | Train a model | remote | — | queued | yes | — |
| `train-on-this-mac` | Train a reader on this Mac | local-ml | kraken:train | queued | yes | — |
| `train-regions-on-this-mac` | Train a layout model on this Mac | local-ml | yolo:train | queued | yes | — |
| `try-a-stage` | Try a stage on the sample pages | tries | — | queued | — | — |
| `vector_repair` | Repair search vectors | embed | embedder | queued | — | — |
| `workflow` | Workflow run | local-ml | — | handed in | yes | Recipe run |
| `workflow-step` | Step | local-ml | — | handed in | — | — |
| `write-kept-export` | Update kept export | database | — | queued | — | — |
| `write-to-folder` | Write to a synced folder | database | — | queued | — | — |

41 kinds are queued and 11 handed in; 15 stop while running. One row stands for many jobs:
"Processing imported pages" is the queue `derivatives` (`thumbnail`, `embed`, `nlp-draft`, `segment-lines`).

- `activity.kinds.the-table-is-the-registry` — **[GAP]** (#5359) every registered job kind is a row of the table above,
  with its name, its lane and what it is; a kind added, renamed or moved to another lane without its row fails a test.
  Today the table is written by hand from one reading of the registry and nothing compares the two. Acceptance: the
  test loads every module's kinds and fails naming a kind that has no row, a row that has no kind, or a name or lane
  that differs. *Test:* to write, test_every_job_kind_is_in_the_spec_table (`fichero-server/tests/unit/jobs/`).
- `activity.kinds.every-kind-has-a-name` — **[BROKEN]** (#5359) every kind has a name in words, so no row shows an id.
  Today `ask-a-model` registers no name and the recipe's job list has none for it, so its row reads "ask-a-model".
  Acceptance: no registered kind's name equals its id, and none holds a hyphen-joined or underscore-joined id.
  *Test:* to write, test_every_job_kind_has_a_name_in_words (`fichero-server/tests/unit/jobs/`).
- `activity.kinds.names-in-the-products-words` — **[GAP]** (#6441) a kind's name uses the words of the Recipe Designer
  (recipe, step, tool) and of the graph (statement), says what is done and not how, and is the name of one kind only.
  Today: "Workflow run" beside "Run the recipe"; "Embed claims and entities for search"; "Read names (NLP draft)",
  "Put back the text of reading fields (repair)" and "Tidy the run history (housekeeping)" carry a note in brackets;
  `find-lines` and `segment-lines` are both "Find lines". "Chain run" and "Batch" stay as they are until chains and
  batches are settled (`architecture/one-path.md`, its question 4). Acceptance: the names in the Proposed column are
  the registered names, and no two kinds share a name. *Test:* to write, test_job_kind_names_use_the_products_words
  (`fichero-server/tests/unit/jobs/`).

### Ruled 2026-12-21 (owner, #8347; DRAFT for review): Where lists every place, and choosing a place is not a typed filter

The owner's rulings of 2026-12-21, paraphrased; each line is DRAFT until reviewed. They extend the 2026-11-16 ruling
recorded under `activity.window.models-tree` (the places are the children of Where, listed before anything ran
there). Two things change in it: a place that is not set up is listed too, and the `model:` token that a picked
place or provider puts in the bottom bar's filter field is no longer shown.

- `activity.where.every-place-from-the-one-source` — **[GAP]** (#8347; Fichero Server and app; owner 2026-12-21;
  DRAFT) Where lists every place work can run, from the same source Models & Providers reads
  (`models.place.every-place-listed` in `models-and-compute-window.md`), in four groups: **This Mac**; **Other Macs**;
  **Cloud**, the providers paid per request (OpenRouter, Hugging Face inference); **Clusters**, batch jobs on rented
  or shared machines (Hugging Face Jobs, ACENET and other HPC). The two windows never disagree about which places
  exist, because neither keeps a list of its own. *Test (to write):* test_activity_where_lists_every_place.py
  (fichero-server/tests/unit/api/), test_where_and_models_providers_list_the_same_places; ActivityWhereTests,
  whereHasFourGroupsInOrder.
- `activity.where.a-place-not-set-up-is-shown` — **[GAP]** (#8347; Fichero Server and app; owner 2026-12-21; DRAFT) a
  place that is not set up is listed, never hidden: its row says "Not set up" and offers the way to set it up (the
  place's sheet in Models & Providers). This holds for each cluster kind (Hugging Face Jobs, ACENET) before any
  cluster was added. *Test (to write):* test_activity_where_lists_every_place.py,
  test_a_cluster_not_set_up_is_listed_as_not_set_up; ActivityWhereTests, aPlaceNotSetUpSaysSoAndOffersSetUp.
- `activity.where.choosing-a-place-scopes-the-list` — **[GAP]** (#8347; app; owner 2026-12-21; DRAFT) choosing a place,
  or a provider or model under it, shows in the centre only the work that ran or runs there; choosing Where itself
  shows the work of every place. *Test (to write):* ActivityWhereTests, choosingAPlaceShowsOnlyItsRows.
- `activity.where.scope-is-not-a-typed-filter` — **[GAP]** (#8347; app; owner 2026-12-21; DRAFT; supersedes the shown
  `model:` token of `activity.window.models-tree`) where the scope of a chosen place works through a filter, that
  filter is hidden. The bottom bar's filter field (`activity.pane.bottom-bar-like-every-pane`) shows only what the
  person typed: choosing Hugging Face Jobs in Where never writes "model: Hugging Face Jobs" there, and clearing the
  field never clears the place's scope. What the person typed narrows the rows inside the chosen place. *Test (to
  write):* ActivityWhereTests, choosingAPlaceLeavesTheFilterFieldAsTyped and clearingTheFieldKeepsThePlacesScope.

## The one job model, the lanes, the throttle, durability and automatic work (carried from the former Activity spec, merged 2026-11-18)

The former Activity spec (#5352, APPROVED 2026-10-27) was the spec of the one job model, the Activity window, the lanes and
throttle, durability and automatic work. The owner closed its umbrella issues as superseded by this spec (#6441) on 2026-11-18 and asked
for one owning spec per area, so everything still live in it moved here unchanged (ids, tags, citations and issue numbers intact): its
intent and rulings, the design, behaviour sections A to I and the details view, the migration order, the compute-per-engine proposals,
its test matrix, a11y ids, open questions, requests, sources and the engine-responsiveness lines. Its build order became Stages 6 to 12
of this file's (its Stage N is Stage N+5 here; every step keeps its issue numbers). Its section J (failure alerts) went to
`compute/runner-reliability.md`: the table of thirteen kinds was superseded by the contract's sixteen (`runner.kinds.one-table`,
`run.fail.kinds-table`) and is gone; three behaviours moved there (`activity.failure.credit-exhausted-pauses`,
`activity.failure.partial-results-kept`, `activity.failure.cancelled-is-not-a-failure`); nine were deleted as superseded, each named with
its successor in that file. Not carried: the "What exists today (verified 2026-10-01)" code survey (nothing normative; the reviews of
2026-10-27 and 2026-11-18 supersede it) and its Stage 7 steps (the alert; the contract's Stages 1, 4 and 5 are those steps). Where a
carried line and a line above disagree, the line above (the owner's rulings of 2026-11-13 to 2026-11-16) wins, as before.

### Intent

Fichero does a great deal of work in the background: importing, making thumbnails, embedding,
finding lines with Kraken, reading pages with a vision model, extracting people and claims,
converting old geometry, downloading models, syncing with another Mac. Today each of these
reports (or does not) in its own way. The maintainer's direction is that this is far too
complicated, and that it should feel like a new Mac indexing itself with Spotlight: the work
grinds away for hours or days, never gets in the way, survives every quit, sleep and crash, and
one window says plainly what is happening.

So:

1. **One kind of thing: a job.** Every piece of background work, of every kind, is a job in one
   table in the engine, with the same fields: what it is, what it is working on, its state,
   progress, time, cost, errors, who or what started it. A job can have child jobs (a run has
   steps; a step has pages), so the same row expands from "Transcribe 400 pages" down to "page
   212, line 14 failed".
2. **One window.** The Activity window is a table of every job in every open project, now and
   recently, expandable row by row. Nothing else invents its own progress list.
3. **One pause.** A single *Pause Background Work* stops everything that runs by itself, and stays
   paused across relaunch until the person resumes it. Each job also has its own pause, resume and
   cancel.
4. **It never gets in the way.** Background jobs run at low priority, in bounded lanes,
   and slow down or wait on battery, under heat or memory pressure, and while the person is
   working hard. Work a person is waiting on goes first.
5. **It is durable.** The queue lives in the project's database. Quit mid-job, crash, or pull the
   plug: on the next launch every job is where it was, paused jobs are still paused, and no
   page is done twice.
6. **It is automatic.** When something is **added**, the project's recipe says what runs on it.
   When something is **changed**, whatever was made from it is marked out of date and remade.
   Correcting a page's text remakes its embedding, its entities and its claims, without anyone
   asking; what a person has already curated is kept and flagged, never overwritten.

#### Ruled 2026-10-04 (the maintainer, after the spec audit; paraphrased)

- **One tree, one queue, one start and stop.** Every kind of work (Kraken, spaCy, models served on
  this Mac, cloud calls, Hugging Face and ACENET jobs, downloads, training) is a row in one tree,
  queued in one place, started and stopped one way. A run's tree follows the path its graph took,
  branches and sub-workflows included, and each running row says what it is doing now.
- **The measures that matter** for a run, a step and a page are time to run, cost, greenhouse gas,
  images run and steps run, rolled up the tree; they are the table's main columns. Greenhouse gas
  is an estimate from energy and grid intensity, always with its basis, never invented.
- **Times are absolute** everywhere.
- **The popover is a summary**: running, waiting and the main reason, the last three errors, and
  the Mac's state (memory pressure, heat, battery, in use); CPU and GPU figures come later.
- **The Mac's own work** (downloads, installs, model loads) is global, not a project's; the window
  can group by project, with the Mac's work as its own group.
- **A run started by hand** waits only for memory and heat, and its row says so.
- **Pins before OK:** a scheduler behaviour is re-tested through a route, an action or a real run
  before it is tagged OK (see "Pinning").
- `ui/activity.md` is folded in here (section I).

#### Ruled 2026-10-09 (the maintainer, testing the Dev Embedded build; paraphrased)

- **One Start / Stop control, in two places**: a button in the main window's toolbar, next to the
  Activity indicator, and the same control in the Activity window. Start means *go ahead although I
  am using the Mac*: the holds for the person at the Mac and for battery are lifted for the waiting
  work until the control is pressed again, which goes back to automatic. Stop pauses all the work.
  The toolbar button shows at a glance which it is: running, held, or paused. One engine action
  behind both (`activity.mode.start-stop`).
- **Memory safety is never lifted**: forced work still never runs two heavy jobs at once while
  memory is tight, and the app manages that, not the person (`activity.throttle.one-heavy-when-memory-tight`).
- `activity.throttle.hold-when-swapping` — **[PARTIAL]** (#6075, ## 1095; the owner's engine was killed with the Mac at 15 GB of swap) the memory check (`throttle.memory_short`, the one rule the lane and Kraken's guard both ask) also holds new heavy work while this Mac is PAGING NOW under memory pressure at warn or above: pages written out (`vm_stat` Pageouts) or swap in use grew by 64 MB within the last minute (`throttle.paging_now_on_this_mac`, built from the samples each check leaves, one every 2 s at most; the first check after a start has no history and says no), in words. STATIC swap never holds, however large: macOS keeps swap it has written long after the pressure is gone, and a 16 GB Mac sits at warn with swap in use all day (the 2026-09-28 ruling: refusing at warn made Kraken unusable). The same condition limits Kraken to ONE page at a time whoever started the run (`kraken_runtime.pages_at_once`). A caller that supplies its own readings (a test) is not judged on the real Mac's paging. Pinned by `fichero-server/tests/unit/jobs/test_kraken_holds_under_swap_and_pressure_6075.py` (static 15 GB swap does not hold, growing swap or pageouts does, growth older than the window is forgotten) and `tests/unit/jobs/test_engine_memory.py` (throttle and guard agree). The popover's Mac row shows a tinted "Paging" reading only while it happens: `GET /api/activity/jobs` serves `machine.paging` from the same `paging_now_on_this_mac` (`test_the_jobs_route_says_when_the_mac_is_paging_now`; Swift `ActivityTableTests.testActivityPopoverSummary_pagingIsShownOnlyWhileItHappensAndTintedAsAProblem`, unrun). *Not built:* a hold on the model servers' own loads beyond `memory_short`.
- **The control's words and look** (later the same day): its menu is a choice with a tick beside the
  current mode, *Run Now*, *Run Automatically*, *Pause All*; the toolbar button is an icon only (play
  filled while work runs, play outline while idle, an orange hourglass while work waits, pause while
  paused), with the words in its help and accessibility label. "Held" is said *Waiting*. After
  *Pause All* the button must say paused at once and stay so (it kept showing running, #5621).
- **Clear Failed clears what is failed**, every failed row the window shows, and says what it
  cleared (#5634). **The popover's Mac state is a row of symbols**, not a column of text (#5635).

#### Ruled 2026-10-19 (the maintainer, finding Activity and its logs cluttered; paraphrased)

What the person sees first, top to bottom, and how the window reads. The behaviours are in section B ("The Activity
window, ruled 2026-10-19") and the details view; where one of them replaces an older line, that line says
*superseded by Ruled 2026-10-19*.

- **What is working now comes first:** the recipe, the stage it is in and the workflow that stage runs.
- **What it acts on:** which files and folders and how many in all ("Read: 7 of 20 pages, folder X"), with the whole
  list of pages opening under it, each with its state. Not the next three rows.
- **What comes next, in run order.** Waiting things look waiting (no spinner) and say what they wait for.
- **Layout:** one live block per project at the top (Recipe › Stage › Workflow, a count of done, failed and left, the
  folders, opening to the files); background work (thumbnails, embeddings, Run automatically) in its own group below,
  one row per kind with its total; finished, stopped and interrupted runs fold into a History group, which Clear
  Finished empties.
- **Logs:** the default log is the person's: one line per page when it is done or failed, one per stage; one sentence per
  event, in local time, never repeated, never inside another job's line. The "Node … started" lines and the like go to a
  Developer level that is off by default.
- **Stop and Restart:** Stop on a page skips it and the run goes on; Stop on a run stops all of it and every row agrees
  (`activity.stop.page-skips-run-stops-children`, the bugs lane's); Restart on a page retries it within its run
  (`activity.retry.page-within-run`).
- **The toolbar popover follows the same rules** (live Recipe › Stage › Workflow with its pages and folder, one line per
  background kind, waits that look waiting, no stale or interrupted runs, Open Activity), and it and the window read ONE
  engine summary, so they always agree.

Issues: #5839 (order and rows), #5850 (logs), #5851 (layout: background and History groups), #5852 (one summary for the
popover and the window), #5853 (Stop and Restart; Stop is the bugs lane's entry). Already in flight with the bugs lane, not re-specified here: Stop on a
page or a run, Restart within a run, the embed after reading, one live run per project.

#### Reviewed 2026-10-27 (the run system, verified against origin/integration 864293bd3)

The one job model is real for everything that touches a model, with four forks. Paths are relative to
`fichero-server/src/fichero_server/`.

| Work | A row? | Lane (width) | Gate and throttle | Not done twice | Where |
|---|---|---|---|---|---|
| Recipe run | yes, `run-a-recipe` | `recipes` (1) | its steps' pages take the lanes below; Pause parks between steps | `source.recipe.done-is-not-redone` | `recipes/runner.py:1818`, `_run_batch_steps` `:1444` |
| Workflow run (by hand, the bar, a batch, a chain, a schedule, a trigger) | yes, `workflow`, mirrored from the run record | **none of its own**: it runs on the engine's loop | only the slots its pages take (#4740) | the node cache: text steps keyed on the text, image readers on the file (`workflows/cache.py:78`) | `execution/jobs.py:456-475`, `execution/runner.py:129` |
| Kraken page (`find-regions`, `find-lines`, `read-a-line`) | yes | `local-ml` (1 heavy model) | pages at once (gated at 2 until #5929 is fixed, then sized from the machine, #5931, `activity.lane.pages-at-once-sized-from-the-machine`), 1.5 GB a page, `throttle.decide`; pages at once and threads a page from the fit record (`activity.lane.fit-learned-from-runs`, proposed 2026-10-27) | the step skips done pages | `llm/kraken_runtime.py:875-906, 1020-1035` |
| Served model page or text call (MLX, Ollama, a cloud model) | yes, `read-a-page` / `ask-a-model` | `local-ml` on this Mac, else `network` (4) | one served model; reads follow memory; idle stop 600 s | the node cache | `llm/__init__.py:1636-1646` |
| spaCy at import and after a correction | yes, `nlp-draft`, `read-names-again` | `embed` (1) | spaCy's turn lock, people first | `nlp_text_sha` | `importers/derivatives.py:1207`, `actions/page_text_cache.py:516` |
| spaCy inside a workflow step (the Names step) | **no row** | none: the run's own thread | `_spacy_lock` only | the node cache | `workflows/tools/entities.py:35`, `knowledge/spacy_ner.py:231` |
| Embed for search | yes, `embed` | `embed` (1), a child process | waits for the reading; memory, battery, heat | once per text version | `importers/derivatives.py:1200` |
| Thumbnails | yes | `images` (2) | first; a job stuck 60 s loses its slot | the file exists → done | `importers/derivatives.py:1195` |
| Reading on Hugging Face or a cluster | yes, `read-at-scale` | `remote` (2) | the far side's state; one kind for both targets; a cluster's key is not built (#5238) | shards recorded | `remote_read/job.py:30, 147-184, 477` |
| Training on this Mac (Kraken) | yes, `train-on-this-mac` | `local-ml` (`kraken:train`) | utility QoS; holds at every batch; resumes from `last.ckpt` | the checkpoint | `training/local.py:46, 233, 282` |
| Training on Hugging Face or a cluster (Kraken, vision LoRA) | yes, `train-a-model` | `remote` | the far side's state; never retried in place | — | `training/job.py:48, 415` |
| A model download | yes, `download-model` | `network` | — | cached files | `llm/local_models.py:794` |
| Reindex, repair, metrics | yes | `database` (1) or `embed` | — | — | `workflows/task_workers.py:612` |

**The four forks.** (1) A workflow run's state lives in three places: the runner's in-memory
`_running_workflows` (`execution/runner.py:129`), the run record (`workflow_runs`), and the `jobs` row
that mirrors it (`_RUN_STATES`, `execution/jobs.py:473`); Pause and Stop have a job route and a run
route each (`activity.pause.one-start-stop`). (2) A recipe run's status is its own
(`recipes/runner.py:1739` `status`) plus the run account; Activity's list reads both
(`activity.run.row-matches-details`). (3) A workflow run has no lane; a recipe run has one. (4) spaCy
in a step is not a row (`activity.every-worker-is-a-row`). None of the four needs a new system; each
is a line below with its issue.

**The slow-downs, as built** (`execution/throttle.py`): in use = any input in the last 30 s
(`IDLE_BEFORE_HEAVY_SECONDS`); a build = `pgrep xcodebuild|swift-build|swift-frontend|clang`, read
every 10 s; battery or Low Power Mode; memory = free under the model's need (Kraken 2.5 GB), pressure
critical, or pressure warn with 64 MB paged in the last minute; heat = thermal state serious (2 of 0–3).
Memory and heat hold everything; battery holds background work and slows a person's; in use and a
build never hold, they slow background work to the lowest class (`decide`, `throttle.py:540`), which
for Kraken is half the performance cores (`compute_preferences.apply_to_this_thread`, since #6229; was a
quarter: one thread on a 4-core Mac), at utility QoS since the 2026-10-20 ruling. What is left is
`activity.throttle.in-use-slows-to-half` (#6230) and `activity.lane.cores-are-used` (#6229).

#### Ruled 2026-11-13 (the owner, after a run failed quietly when a provider's credit ran out; paraphrased)

- **A run never fails silently.** When a run, a step or a job of its own fails for any reason, the
  person gets an alert that says what went wrong in plain words and what they need to do to fix it.
  The case: a cloud provider's monthly credit ran out mid-run and the run simply stopped; the only
  trace was a failed row in a window that was not open (the same event as #5459, a 402 from a
  provider). Silent failure is bad design. The behaviours are section J (`activity.failure.*`,
  #6354); the engine classifies, the app only displays; a run that CAN pause instead of failing
  (no credit, a refused key) pauses and keeps what it finished.
- **Answers (owner 2026-11-13, to open question 13):** (1) out of credit and a rate limit PAUSE the
  run at its checkpoint, the finished pages are kept, Resume carries on, and the person is always
  told by the alert: a pause is never silent either. (2) A provider that is down and a lost network
  pause too. (3) When the app is frontmost, the alert is a sheet if the person is looking at that
  project or at Activity, else a banner. (4) "Add credit" depends on the cause, and the engine's
  kind tells the two apart: a spending cap set IN Fichero (the monthly or weekly limit) is
  `cap-reached` and its fix is Settings › AI; a provider account with no credit is `out-of-credit`
  and its fix is the provider's billing page. The manager's defaults, which the owner may change:
  the same failure alerts again after ten minutes; an unknown kind's report is a file; iPhone and
  iPad ask for notification permission at the first run start.
- **Delete works, and nothing comes back by itself (owner 2026-11-13, night; #6583, #6584).** A person
  can delete any item in Activity: a finished, failed, paused or queued run or job, and a whole group
  (a kind's row, a run with its steps); what is deleted stays gone. On relaunch only work that was
  RUNNING when the app quit, and that the person has not cancelled or deleted, carries on. A run
  that failed stays failed, shown with its reason and a Restart, and is never run again by itself;
  a pause asked before the quit (by the person, or by the engine for a cause: credit, a cap) is
  still a pause after it. Found: a recipe run's pause lived only in memory, so the open put its row
  back to waiting and the lane carried it on; a document whose derivative had failed was queued
  again at every open. Consistent with the former failure-alerts spec decision 2 (a run paused for a cause
  stays paused, with its alert): the pause now survives the relaunch too. Behaviours:
  `activity.window.delete-any-row`, `activity.relaunch.only-running-work-resumes`.

### Prior art (what we build on, and what we do differently)

- **macOS Spotlight indexing and Photos analysis.** The model for the whole feel. Both run at
  background QoS on efficiency cores, defer on battery and thermal pressure, pause while the
  person is busy, resume after reboot, and say little: a progress line in Spotlight settings,
  "Paused, will resume when connected to power" in Photos' library status. We adopt: background
  QoS, deferral on power/thermal/memory, plain-language "why it is waiting" text, resumption
  across reboot. We differ: researchers want to *see* the work (which page, which model, what it
  cost), so the table is richer than Photos' single status line.
- **Time Machine.** One global on/off, backups that resume where they stopped, and an honest
  "Preparing… / Waiting / Last backup failed because…". We adopt the single global switch and the
  waiting reasons. Time Machine's menu-bar "Skip This Backup" is the model for per-job cancel.
- **Activity Monitor.** A sortable table, one row per process, expandable trees, columns the user
  can show or hide, a selected row's details below. We adopt the table and the disclosure tree
  (SwiftUI `Table` with `children:`).
- **Xcode's activity view and Report navigator.** A small summary in the toolbar ("Indexing |
  Processing files 120 of 900"); the full log of every build and its steps in a navigator. We
  adopt the split: the toolbar island summarises, the window has the detail. The status island
  already does the first half.
- **Finder's copy window.** Each copy is a row with its own progress bar, time remaining and a
  stop button; several copies stack in one window. We adopt the per-row cancel and the "time
  remaining" estimate.
- **Celery, RQ, Sidekiq and other durable queues.** Tasks are rows; a worker *claims* a row with
  a lease, heartbeats it, and a row whose lease expires goes back to the queue; retries with
  backoff; a poison item is set aside after N tries. We adopt lease-and-heartbeat, idempotency
  keys and bounded retries. We do not adopt a broker (Redis, RabbitMQ): Fichero is one process
  per Mac and the project database is already durable, so the queue is a table in it (the same
  choice `workflows/tasks.py` already made).
- **Temporal-style durable execution.** A long workflow records each completed step, and after
  a crash it replays to the last recorded step instead of starting again. LangGraph's
  checkpointer is this idea, and Fichero already persists its checkpoints to DuckDB
  (`workflows/checkpointer.py:76`). We adopt "resume from the last checkpoint after a restart";
  today the engine throws that away (see below).
- **make, Bazel and incremental build systems.** Every output records exactly which inputs (and
  which version of the tool) produced it; a change to an input marks precisely the outputs that
  depend on it as stale, and only those are rebuilt; an output whose inputs have not changed is
  never rebuilt. We adopt this for derived data: each derived row names what it was made from
  and a fingerprint of it, and invalidation walks those edges. We differ in one important way:
  a build system overwrites its outputs, but a person may have curated a derived claim, so a
  stale output that a person has touched is **flagged**, not replaced.
- **W3C PROV** (already adopted in `safety/undo-trash-rollback.md`): a job is an `Activity`; what it made
  `wasGeneratedBy` it and `wasDerivedFrom` its inputs. The derivation edges here are PROV's
  `wasDerivedFrom`, stored.

### The design (proposed)

#### 1. One job model, in the engine

A **job** is one row in a `jobs` table in the project database (and, for work that belongs to the
Mac rather than a project, such as model downloads and runtime provisioning, the same table in the
engine's global library). Fields, in plain terms:

| Field | Meaning |
|---|---|
| `id`, `parent_id` | a job may have children: run → step → page (→ line, only when useful) |
| `kind` | from one registry: `import`, `thumbnail`, `embed`, `nlp-draft`, `find-lines` (Kraken), `read` (vision model: MLX, cloud, Apple), `extract` (entities and claims), `workflow`, `workflow-step`, `convert`, `reindex`, `repair`, `download-model`, `provision-runtime`, `export`, `snapshot`, `sync`, `remote` |
| `subject` | what it works on: project, folder, document, page, segment or pass ids |
| `inputs_fingerprint` | a hash of exactly what it reads (the page text's hash, the pass version, the model and prompt): the idempotency key together with `kind` and `subject` |
| `state` | `waiting` · `running` · `paused` · `done` · `failed` · `cancelled` · `skipped` (inputs unchanged) |
| `waiting_reason` | plain words: "Paused by you", "Waiting for power", "Waiting for Kraken (another page is using it)", "Waiting for the network", "Waiting for model download" |
| `lane`, `priority` | which resource it needs (below) and whether a person is waiting on it |
| `progress` | current, total, and **what it is working on now** ("page 212 of 400: f. 103r") |
| `working_on` | for a run, its current step; for a step, its current page and tool; for a page, the model it is calling or the lane it waits for |
| measures | time to run, cost, greenhouse gas (with its basis), images run, steps run; each rolled up the tree |
| `started_at`, `finished_at`, `elapsed`, `estimate` | time, and time remaining once there is a rate |
| `cost` | tokens and money from the vendored price list (`llm/model_types.py`), summed up the tree |
| `error` | the reason in words, and on which child |
| `started_by` | a person, the project's recipe ("automatic"), a schedule, a trigger, an assistant session |
| `run_id` | the one stamp from `safety/undo-trash-rollback.md` (`safety.run.one-stamp`, #5245): a job's outputs carry it, so a job can be taken back |
| `lease_owner`, `lease_until`, `attempts` | durability (below) |

**Iterate, do not replace.** The task queue (`workflows/tasks.py`, `background_tasks` table) is
already a persistent queue that resumes pending work; it grows into `jobs`. The derivative pool
keeps its bounded executor but takes its work from `jobs` rows instead of from
`Status.pending`. Workflow runs keep LangGraph for what happens inside a run; the run, its steps
and their pages are jobs, written by the progress callback that already exists for cancellation
(`builder.py`'s shared per-item callback). The legacy chain executor (system 3) is retired, as
`source.chain.is-a-workflow` (#4949) already proposes. Every other system above becomes a
producer that enqueues and reports through the one API; their private dicts, TTL maps and
status routes go.

The engine owns all of it (four architecture rules: logic in the engine). One route family,
`/api/jobs` (a tree, paged, filtered and sorted by the engine), one change event `job.updated`
naming the job ids that changed, one app store `JobsStore` that patches rows in place.

#### 2. One window: the Activity table

The Activity window (`ActivityMonitorWindow.swift`) becomes a SwiftUI `Table` with disclosure rows:

- **Main columns, the measures** (ruled 2026-10-04): Time to run · Cost · Greenhouse gas · Images
  run · Steps run, each rolled up the tree. **Then:** Name · Project · State (with its lane and
  the waiting reason) · Working on · Started (an absolute time) · Started by · Errors. Columns can be
  hidden and sorted, like Activity Monitor; sorting and filtering are engine work (#5415).
- **Rows** are every job of every kind in every open project and the Mac's own work, live first,
  then recent, grouped by project when the person asks, the Mac's work as its own group. A row
  expands, with a disclosure triangle, into its children along the path its graph took
  (`activity.jobs-follow-the-graph`): a run into its steps (branches taken, branches skipped,
  sub-workflows), a step into its pages and remote jobs; a page's failed line shows its error.
- **Groups, not filters:** the list is three groups, NOW · UP NEXT · DONE TODAY (`activity.window.three-groups`, #5960); there is no filter bar. A search field stays.
- **Toolbar:** *Pause Background Work* / *Resume*; per-selection Pause, Resume, Cancel, Restart
  Failed, Show What It Made (opens the take-back list, `safety/undo-trash-rollback.md`), Delete from
  history.
- **Selecting a row** shows its detail: one view for a run, a step, a page or a job, read from the
  row's own job record, with its log under it ("The details view (#5561)" below). The five tabs
  of the old `ActivityDetailView` are gone (#5561).
- The **toolbar status island** stays as the summary ("Reading 212 of 400 · 3 waiting"), reading
  the same store. Its **popover is a summary, not a list** (ruled 2026-10-04): what is running, what
  is waiting and the main reason, the last three errors, and the Mac's state (memory pressure,
  heat, battery, in use), read from the engine (`activity.popover.summary`). The separate lists — `ActivityJobRow` in the sidebar mode, `IngestProgressView`,
  `ConversionNotice`, Settings' download bars, `BackendWorkPill` — become views of the same rows or
  are retired. Whether the `.activity` sidebar mode survives at all is an open question. (Answered 2026-12-10: it does not, `activity.main-window.no-sidebar-mode`.)

#### 3. Pause and start: global and per job

- **Global:** one switch, *Pause Background Work* (Activity toolbar, the Fichero menu and the
  status island's menu). While paused, nothing that started by itself runs: recipe work, schedules,
  triggers, re-processing, downloads queued by automation. Running jobs stop at their next item
  boundary and say "Paused by you". The switch is stored in app settings and **survives relaunch**:
  a Mac that was paused at quit is paused at launch, and says so in the island.
- **Per job:** Pause, Resume, Cancel on any row, applying to its children. Cancel stops at the next
  item; a long single call (a 60-second vision request) is cancelled, not waited for (the open half
  of `workflows.run.controls-are-fire-and-forget`, #4402). Controls are actions in the audited
  action layer, so they are reachable from the window, MCP and the command line alike.
- **Work a person starts by hand while globally paused** runs, and the row says "Running although
  background work is paused". A run started by hand waits only for memory and heat, never for
  battery or for the person being at the Mac, and its row says which (ruled 2026-10-04,
  `activity.throttle.hand-started-waits-for-memory-and-heat`).
- **One start and stop:** every kind is started, paused, resumed, cancelled and retried through the
  job routes and actions; a kind's own routes call them or are retired (`activity.pause.one-start-stop`).

#### 4. Never in the way: lanes and throttling

Jobs run in a few **lanes**, each with its own concurrency, chosen by the job kind's declared
resource:

| Lane | Kinds | Concurrency | Why |
|---|---|---|---|
| local ML | Kraken, MLX, spaCy, embeddings, Apple Vision | 1 heavy at a time (the existing Kraken lock and embed gate become this lane) | memory: a second model doubles it (#4987) |
| images | thumbnails, renditions, conversion | 2 (`MAX_CONCURRENT_DERIVATIVES`, the #1400 hazard) | window-server stability |
| network | cloud model calls, downloads, sync | a few, per provider rate limit | the limit is the provider's, not the CPU's |
| database | reindex, repair, metrics | 1 | one writer |

**Load once, use fully, one heavy model at a time** (ruled 2026-10-01). Reloading a model for
every page is waste: today Kraken reloads its segmenter and reader on each page, Whisper starts a
process per file, the Apple bridge a process per call (#5370). And running two heavy models at
once (MLX and Kraken together) is worse: on a Mac's shared memory they fight, swap, and each runs
slower than alone. So the local ML lane schedules **by model**, not by job:

- A heavy model is **loaded once and kept resident** while there is work for it, and fed in batches
  (many pages per call, many lines per call where the model takes lines).
- The lane **groups waiting work by the model it needs**: it runs all the Kraken pages that are
  ready, then switches to the MLX reader for all the lines that are ready, rather than alternating
  page by page. A switch unloads the old model first.
- **Two heavy models run together only when both fit** in this Mac's memory with room to spare
  (measured resident sizes from the model cards, `source.model.runs-here`). On an 8 GB Mac that is
  never; on a large Mac a small Kraken and a small reader can overlap, which is when pipelining
  pages between stages pays.
- A model nobody needs is unloaded after a short idle time, so the Mac gets its memory back.
- **Watch the processors, not only memory** (2026-10-01). The engine measures what each job uses
  (CPU cores, GPU, the Neural Engine, memory) and shows it in the job's row. The lane uses it to be
  efficient: two steps that compete for the **same** processor wait for each other, but a step that
  is CPU-bound (Kraken's line post-processing, measured at about 10 s a page on one core) can run
  beside one that is GPU-bound (an MLX reader) when memory allows, so neither sits idle. Busy CPU
  work is spread over the performance cores up to the lane's limit rather than left on one thread.

Priorities: a job a person is **watching** (they pressed Run, they opened the page being read) goes
to the front of its lane. The light lanes (images, database) run at background QoS on the
efficiency cores (`core/background_compute.py`). The **local ML lane does not**: Kraken measured
23 s a page at utility QoS and 426 s at background (#4959, `llm/kraken_runtime.py:527-530`), so
background QoS would turn an hour's job into a day. Heavy work runs at utility QoS with its
concurrency bounded by the lane, and yields to the person by holding the lane back, not by moving
to the efficiency cores (corrected 2026-10-01; see "Workflow runs inside the one job model").
The dispatcher **slows or waits** on the conditions Spotlight and Photos honour, and says which in
`waiting_reason`: Low Power Mode or on battery below a threshold, thermal state serious or
critical, memory pressure (the existing Kraken guard generalised), and — for the heaviest lane —
the person actively using the Mac. No setting is added for any of this (dead-simple UX).

#### 5. Durable: nothing lost, nothing done twice

- **The queue is rows.** Enqueueing writes a row in the same transaction as the change that caused
  it (the transactional-outbox pattern), so a crash can never lose the "remember to re-extract"
  that a correction implies.
- **Claim with a lease.** A worker claims a `waiting` row, sets `lease_until`, and renews it while it
  works. On launch, a `running` row whose lease has lapsed goes back to `waiting` with `attempts+1`
  — never to `failed`. After three attempts on the same item, that item fails with its reason and
  the parent carries on (a poison page does not stop a 400-page run).
- **`paused` survives relaunch as `paused`.** This replaces `recover_stale_runs` flipping paused and
  running runs to `failed` (`workflows/activity.py:658`). A workflow run resumes from its DuckDB
  LangGraph checkpoint; the documents it held at `processing` stay with it rather than being
  settled as dead.
- **Exactly-once effect.** A child job writes its output and marks itself `done` in one
  transaction, so a crash between the two cannot happen. A job whose `(kind, subject,
  inputs_fingerprint)` already has a `done` row is `skipped`, not re-run: re-adding the same file,
  or reopening a project mid-import, does nothing twice. This makes today's "each stage happens to
  be idempotent" (`db/manager.py:222-228`) a property of the system.
- **Sleep and quit.** On quit the engine stops dispatching, lets running items reach their
  boundary for a few seconds, and exits; anything unfinished is simply `waiting` next time.

#### 6. Automatic: added things are processed, changed things are re-processed

**Derived data names its inputs.** Every derived row — embedding, NLP draft, entity mention, claim,
extracted date, thumbnail, line geometry from Kraken, a reading from a vision model — records what
it was derived from: the input's kind and id, and the `inputs_fingerprint` it saw (for a claim: the
page, the text's hash and derivation version, the span; for an embedding: the text's hash; for a
reading: the image rendition and the model). This extends `source.derived.recomputable` (#4925)
from pictures, search entries, vectors and word analysis to the knowledge layer. Claims already
carry most of it (`source_document_id`, offsets, excerpt); what is missing is the text fingerprint
and the run that made it.

**Each job kind declares what it consumes and produces** in the engine's registry (the typed
"jobs" of `source/models-chains-and-projects.md`: `extract` consumes `page.text`, produces
`entity-mention`, `claim`; `embed` consumes `page.text`; `find-lines` consumes `page.image`,
produces `segments`; `read` consumes `segments` + `image`, produces `readings` → `page.text`). That
declaration *is* the dependency graph; nobody writes it twice.

**A change invalidates exactly its dependents.** The hook already exists: `ActionRegistry.invoke`
calls the page-text cache writer for every action. It grows into one invalidation step: when an
action changes an input, look up the rows derived from it whose fingerprint no longer matches,
mark them `stale` (with the reason, "page text changed on 1 Oct"), and enqueue one recompute job
per (kind, subject). Coalescing: a scholar correcting line after line produces one `extract` job
for the page, enqueued after a short quiet period (the debounce `embed_after_commit` already does
for embeddings, made durable). Chained effects follow naturally: a new Kraken pass → new readings
→ new page text → re-embed and re-extract.

**People's work is never overwritten.** When the recompute finishes:

- machine-made rows from the old text that a person never touched are **withdrawn** (kept in the
  record, findable, reversible — never hard-deleted) and replaced by the new ones;
- a row a person curated, confirmed or edited is **kept** and flagged "the text under this changed"
  with old and new excerpt, for the person to decide (`curation_guard`'s conflict tracking is the
  existing mechanism);
- the swap is one recorded step with the job's `run_id`, so it can be taken back like any run.

**What runs on add.** The project's recipe names the job kinds that run automatically when a
source is added (for example: thumbnail, embed, find-lines with Kraken, read with the project's
model, NLP draft, extract). What runs on *change* is not listed by hand: whatever kinds are on for
the project are kept current through the dependency graph. A kind that is off is never run
automatically, and its stale rows simply stay marked stale.

#### 7. Recipes tie in

A recipe (`source.recipe.is-a-file`, #4950) already names a project's chain. It gains one short
section, `automatic`, listing which job kinds run on add (and so are kept current on change), with
whether each may use the cloud. The onboarding review in progress generates the recipe; the first
automatic run asks once and waits (`source.project.automatic-after-first-yes`, #4951); after that
the global pause is the only switch a person needs. The workflow bar and Run menu keep running any
workflow by hand: a hand run is a job like any other.

> Companion (2026-11-08, #6441): `activity-pane.md` holds the delta that makes Activity a PANE KIND (the generic window = the pane + the Inspector; one outline table grouped by run or by file; versions as siblings; history filterable; Run Automatically a setting). The behaviours below stand; where the companion supersedes a clause it says so.

### Behaviors

#### A. One job model

- `activity.one-job-model` — **[PARTIAL]** (#5353) every kind of background work, in every
  project and the app, is a row in one `jobs` table with the same fields, read through one route
  family and one change event. Built (2026-10-03, 2026-10-04): the `jobs` table in each project
  database and one engine-wide scheduler (`execution/jobs.py`); its rows are listed by
  `/api/activity/jobs` and a job and everything under it by `/api/activity/jobs/{id}`. The kinds on
  it: the correction re-embed, import stages (thumbnail, embed, NLP draft), Kraken pages, pages and
  text calls of local and cloud models, the task kinds, synced-folder writes and reads, training
  here and on Hugging Face, reading at scale, workflow runs with their steps, and batches (see
  `activity.every-worker-is-a-row` for which workers are rows and which are not). Still a gap: the
  Mac's own table for global work (`activity.global-work-is-the-macs`), the workers not yet on it,
  and one change event `job.updated`.
- `activity.jobs-are-a-tree` — **[PARTIAL]** (#5353) a job's children (steps, pages) are jobs;
  progress, time, cost and errors roll up the tree. Built (2026-10-04): a workflow run is a job row
  (its id is its thread id), each step a child, each page a step hands to a lane a grandchild;
  `GET /api/activity/jobs/{id}` returns the tree with pages done and in all rolled up; Pause and
  Stop on the run's row reach the run and its waiting pages (`fichero-server/tests/unit/jobs/test_runs_are_jobs.py`). The rows follow the
  run's own record (spec step 3, read-only). Built (2026-10-04): a text model's calls in a run
  (entity and claim extraction, summaries, every tool that calls `llm.chat` or its structured
  forms) are rows under their step, kind `ask-a-model` (`fichero-server/tests/unit/jobs/test_text_calls_on_the_lane.py`). Built (2026-10-04): time,
  cost and errors roll up: each row has its `seconds`, the pages under it that `failed` (each with
  its reason), its `tokens`, and its `cost_usd` from the vendored price list, null unless every
  call under it is priced (`fichero-server/tests/unit/jobs/test_run_tree_rolls_up.py`). Chat's model calls are rows too, outside any run
  (`fichero-server/tests/unit/jobs/test_chat_on_the_lane.py`). A batch is a job whose children are its runs (`fichero-server/tests/unit/jobs/test_batches_are_jobs.py`).
- `activity.lane.embed-after-reading` — **[OK]** (owner, 2026-10-19 16:27) Embed for search and the NLP name draft work on the text,
  so they come after the reading: a background one on the embed lane waits ("Waiting for reading to finish") while
  any Find Lines, Read or model-reading page of the library is queued or running, whatever was queued first, and
  it never takes the reading lane. A person's own (a correction's re-embed) does not wait
  (`fichero-server/tests/unit/jobs/test_embed_after_reading.py`).
- `activity.lane.held-embed-says-why` — **[PARTIAL]** (#8112; owner 2026-12-18; app and engine) an embed job held back for a run (`runner.local.embed-once-the-run-settles`, `runner.memory.background-embed-never-unloads-a-user-run`) is a row in Activity, shown as waiting with the reason in words ("Waiting for Kraken run on Letters to finish"), never as running and never hidden; it starts when the run settles. *Tests:* `fichero-server/tests/unit/execution/test_a_held_embed_says_which_run_it_waits_for_8112.py`; Swift `ActivityHeldEmbedRowTests`, `aHeldEmbedShowsWaitingWithItsReason` are owed. Built: `embed_hold.held_embed_reason`, called from `jobs.waiting_reason`, names the run in the held embed row's `waiting_reason`; the engine sends it; the app showing it is owed.
- `activity.stop.page-skips-run-stops-children` — **[OK]** (#5935; owner, 2026-10-19 16:27) Stop on one page
  skips that page: its row ends `cancelled`, "Stopped by you" (not failed), and its run carries on with the
  next page. Stop on a run stops everything under it: its steps, sub-runs and every waiting or paused page end
  `cancelled`, so no child row reads running or waiting while the run says Stopped. Stop on a page that is
  mid-read answers `stopping` ("Stopping: what it reads is not kept"): the model cannot be interrupted midway, so
  the page finishes its call, its result is dropped (nothing is saved), its row ends `cancelled`, and the run goes
  on to its next page; a page a lane thread is running when its RUN is stopped likewise settles its own row (`fichero-server/tests/unit/jobs/test_stop_a_page_skips_it_stop_a_run_stops_all.py::test_stop_on_a_run_leaves_no_child_reading_running_or_waiting`, `::test_stop_on_a_page_mid_read_drops_its_result_and_the_next_page_runs`). A page stopped alone is never recorded as its file's error by a tool that reads a list of pages in one node (the vision reader's per-file handlers let the stop through, so the page is `cancelled` and does not count toward "all pages failed"; `fichero-server/tests/unit/workflows/test_a_stopped_page_is_not_a_failed_page_5935.py::test_the_readers_per_file_handler_lets_a_stopped_page_through`, `::test_a_page_stopped_alone_is_skipped_cancelled_and_the_run_completes`, #5935).
- `activity.stop.pause-in-fan-out-keeps-mid-read-pages` — **[OK]** (#5932; the recipe-step case is #5933, activity.recipe-run.pause-reaches-its-step) A Pause in a fan-out lets pages mid-read finish and keeps their result; Resume does not read them again (the runner keeps driving its event stream while `builder.pages_reading` is non-zero). *Test:* `fichero-server/tests/unit/workflows/test_runner_pause_keeps_reading_pages_5932.py`.
- `activity.recipe-run.stop-reaches-its-step` — **[OK]** (#5609) Stop on a recipe run's row
  (`POST /api/activity/jobs/{id}/cancel`) stops the run: a waiting one ends `cancelled` at once; a running one
  answers `stopping`, its row says "Stopping at its next step", the step it is running is stopped through that
  step's own Stop (a workflow run, its pages waiting for a lane withdrawn; a check; a Find the Documents run,
  which stops before its next folder or page and keeps what it proposed for the folders it finished; a search
  step stops waiting and leaves its pages' embed jobs, which a correction may share, to finish); a step the run
  does itself stops before its next page: the entries step (its account counts the pages it split), prepare
  (its account counts the pages it looked at), and publish (the site is not finished); export only ties a
  folder or queues its rewrites, which is over at once. The stopped step says `cancelled`, "Stopped by you"; no step after it runs (each says "not run", "the run was stopped before this step"), and the row
  ends `cancelled`, "Stopped by you; N of M steps done". A run left stopping when the engine went away (or its
  project closed) is not taken up again on the next open. The list drops it and its tree says how it ended.
  Before: the cancel answered `running` and the run went on to its next step; then a Find the Documents step and
  the entries, prepare and publish steps ran to their end before the run stopped
  (`fichero-server/tests/unit/jobs/test_cancel_recipe_run_5609.py`,
  `fichero-server/tests/unit/recipes/test_stop_reaches_inline_steps_5609.py`). **(2026-10-11)** Checked live on a
  scratch engine: Stop on a running recipe run answered `stopping`, its running step's workflow run ended
  `cancelled` and the run ended `cancelled`, "Stopped by you; 1 of 2 steps done". The row now says who stopped it:
  the person's own Stop "Stopped by you"; through the MCP server or the command line "Stopped by you, through an
  agent (MCP)" or "… the command line"; another account by its name (`jobs.note_stopper`, `jobs.stopped_by`;
  `fichero-server/tests/unit/jobs/test_a_stopped_run_says_who_stopped_it.py`).
- `activity.recipe-run.stopped-by-unknown-says-stopped` — **[OK]** (#6005) a system stop with no known stopper reads "Stopped", never "Stopped by you"; the person's own Stop still reads "Stopped by you". Built: `jobs.note_stopper` records the engine's own stop (the action's actor "system", no client) as nobody, and `jobs.stopped_by` then says "Stopped". The engine's own stops name nobody too: `jobs.stop_everything` (a restore, a bulk Undo) keeps a stop someone already asked for, else "Stopped"; a run's step stopped because its run was (`runner.request_cancel`, `runner._stop_child_if_asked`) names whoever stopped the run (`jobs.pass_stopper`). Tests: `fichero-server/tests/unit/jobs/test_a_stopped_run_says_who_stopped_it.py::test_a_system_stop_with_no_known_stopper_says_stopped_6005`, `::test_a_restores_stop_of_every_job_names_nobody_6005`, `::test_a_runs_step_stopped_with_its_waiting_run_says_who_stopped_the_run_6005`, `::test_a_running_runs_step_stopped_at_its_next_look_says_who_stopped_the_run_6005`.
- `activity.recipe-run.stop-reaches-its-step-8505` — **[PARTIAL]** (#8505) a Stop (`POST /api/workflow-execution/threads/{id}/cancel`, `workflow stop`) given a recipe run's id reaches the step run the recipe is parked on: the recipe's id is a `run-a-recipe` job, not a workflow thread, so it has no registry entry and no run row, and the call used to answer `not_running` while the paused step run kept its "waiting" row forever. Rule: when the id is a recipe job, the call acts on the step run that job is waiting on (its running child job) and answers `cancelled` under the recipe's id; an id that is neither a workflow thread nor a recipe job still answers `not_running`. The step run is settled as in `activity.recipe-run.pause-reaches-its-step`. Not built yet: the step's row saying "paused" rather than "running" after a spend-cap pause. Tests: `fichero-server/tests/unit/api/test_recipe_cancel_reaches_its_step_8505.py` (`test_a_stop_on_a_paused_recipe_job_settles_the_step_run_it_waits_on`, `test_an_unknown_id_that_is_no_recipe_job_is_still_not_running`). Built: the recipe-id lookup is `recipe_step_run` in `fichero-server/src/fichero_server/execution/cancellation.py`, called from `cancel_workflow`.
- `activity.recipe-run.pause-reaches-its-step` — **[OK]** (#5933, Fable runner review 2 HIGH 2; found 2026-10-20) Pause on a recipe run's row did nothing (the kind had no pause, so the call answered `running` and nothing happened), and a step's run paused through its own Pause read as FAILED: the recipe said "the engine stopped while this was running; try it again", carried on to the next step and batch with those pages unread, and ended "Done with failures". Rule: Pause on a running recipe row asks the recipe to pause (it waits at its next step) and pauses the step's run in flight, and says so on the row ("Pausing at its next step"); Resume on that row lets the recipe go on and resumes the step's run from its checkpoint. A step whose run is paused (by the recipe's Pause, or by a person on that run's own row) is WAITING, never failed and never moved on from, and it does not hold the lane while it waits (the recipes lane is one wide, so a sleeping recipe would block every other one; ## 656): the recipe PARKS, going back to waiting with "Paused with its run" and leaving the lane, and is taken up again (looking every few seconds while the run stays paused) when the run is resumed, at the step it parked on, adopting that run instead of starting another so nothing is read twice. Resume on the recipe row clears its pause, takes it up at once and resumes the run in the background (the call answers at once; a resume that fails is said on the row). Resume on a parked recipe whose awaited run a person paused resumes that run too (## 660). If only the run's JOB ROW is gone but the run's own state is not, the recipe keeps waiting on that run and adopts its outcome when retaken (nothing is read twice; ## 666). If that run's row is gone with its state, Resume says so on the row ("Its step run is gone; the recipe starts that step again") and the recipe starts the step again; it never answers 500 (## 663). The recipe's Pause between steps says "Paused between steps", not "Paused with its run". A failed resume is said through the store's own connection, not the request's (the callback runs on another thread). A Stop on a parked recipe ends it now and stops that run too. The same holds for a step that joined another live run which then pauses (`_join_live_run`). A Pause during a sub-workflow's fan-out is kept as `activity.durable.paused-stays-paused` says: the pages of a CHILD run are counted under the top run, so the runner does not cut them mid-read either (## 652). A model call's slot row whose body is ended by its run's Pause or Stop ends `cancelled` ("Paused with its run" / "Stopped by you"), never `failed` with the pause's words; Resume makes a new row for the call, the cancelled one stays as the record (#5936; `fichero-server/tests/unit/jobs/test_a_paused_call_is_not_a_failed_slot_5936.py`). Tests: `fichero-server/tests/unit/recipes/test_recipe_pause_5933.py` (16 with #5932's, green 2026-10-27).
- `activity.job-tree-to-a-depth` — **[OK]** (#5605) `GET /api/activity/jobs/{id}?depth=N` returns the job
  and N levels under it (`depth=1`: a run and its steps); each row it cuts keeps its rolled-up counts and
  says how many children it left out (`children_omitted`). Without `depth`, the whole tree. An agent reads a
  large run this way: a 214-page recipe run's whole tree was 235k characters, over an MCP answer's size
  (`fichero-server/tests/unit/jobs/test_run_tree_rolls_up.py`).
- `activity.jobs-follow-the-graph` — **[PARTIAL]** (#5353, #5415) a run's tree follows the
  path its graph took: one step for every node that ran, in order; a conditional route shows the
  branch taken and the branches skipped (as skipped, not absent); parallel branches are siblings
  under their run; a fanned-out step's pages are its children; a sub-workflow is a child run under
  the step that called it, with its own steps and pages; a remote job a step sent is under that step
  (`activity.remote-under-its-step`). Every running row says what it is **working on now**: a run,
  its current step; a step, its current page and tool; a page, the model it is calling or the lane
  it waits for. Built: run → step → page, and a sub-workflow as a child run with its steps and
  pages (`fichero-server/tests/unit/jobs/test_runs_are_jobs.py`, `fichero-server/tests/unit/jobs/test_sub_workflows_are_child_runs.py`). Built (#5561): a running or
  paused row's `working_on` names its running child and what that one works on (`execution/jobs.py`, the tree's
  roll-up; `fichero-server/tests/unit/jobs/test_activity_details_5561.py::test_activity_details_engine_carries__working_on_names_the_running_page`).
  Still a gap: routing nodes are dropped, so the branch taken is not recorded (`execution/jobs.py` `_ROUTING_NODES`,
  skipped in the step recorder); skipped branches are not shown.
- `activity.every-worker-is-a-row` — **[PARTIAL]** (#5359) every worker the engine runs is a row
  with its state, lane and why it waits. Rows today: Kraken pages (`find-lines`, `read-a-line`),
  pages and text calls of models served on this Mac and of cloud models (`read-a-page`,
  `ask-a-model`, chat's calls included), embeddings (`embed`, `make-a-vector`, the reindex task),
  the NLP draft at import (`nlp-draft`), the task kinds, synced-folder writes and reads, training here
  and on Hugging Face (`train-on-this-mac`, `train-a-model`), reading at scale (`read-at-scale`),
  gathering reasons, converting a model, workflow runs, steps and batches, downloads of spaCy,
  Whisper and embeddings models (`download-model`; Whisper and embeddings since 2026-10-08, they ran on
  FastAPI `BackgroundTasks`, `fichero-server/tests/unit/api/test_routes_local_models.py`) and the
  link-predictor retrain after review decisions (`retrain-link-predictor`, 2026-10-08,
  `fichero-server/tests/unit/kg/test_review_queue.py`). **Not yet rows:** the
  built-in Apple calls (Vision, Foundation Models: `llm.model_call_slot` takes no slot for a
  built-in provider), spaCy, Whisper and other non-model tools inside a workflow (only their step
  is a row), ACENET jobs (not sent:
  `remote_read/slurm.py` describes them), MLX model downloads and the Kraken model fetch (in-memory
  jobs of the Mac's model stores, `llm/mlx_model_store.py`, `llm/local_model_catalog.py`), runtime
  provisioning (`llm/mlx_runtime.py`) and model loads (`activity.global-work-is-the-macs`), conversion
  on open (`maintenance/conversion_on_open.py`, a thread), ingest progress (`api/routes/ingest/core.py`,
  `BackgroundTasks`), legacy chains (`api/routes/workflow/chains.py`, → #4949), the companion thumbnail
  or display picture warmed after a picture request (`api/routes/system/storage.py`), and the inline
  re-embed of a direct text edit (`activity.auto.reembed-on-change`).
- `activity.remote-under-its-step` — **[PARTIAL]** (#5240, #5353, #5740) a remote job a run starts (a Hugging
  Face Job, a cluster job) is a child of the step that sent it, its far-side state its own row's. Built (engine):
  `ReadAtScaleRequest.parent_job_id` hangs the run under its step (`jobs.set_parent`); the Activity row (`GET
  /api/activity/jobs`, `BackgroundJob.remote`) says target, far-side state (queued / running / landing / done / failed),
  shards done of total, pages landed, and what it offers; the Inspector's status (`GET
  /api/reading-at-scale/jobs/{id}`) lists each shard (state, tries, reason, last lines, seconds) and sets the
  estimate (pages, shards, GPU-hours from a pilot's rate) beside the actual. Built: the recipe step passes its id (`recipes/runner.py` sends `parent_job_id`;
  `tests/unit/recipes/test_recipe_remote_placement.py::test_start_sends_the_read_to_huggingface_as_one_run_under_its_step`).
  Not yet: the Swift row and Inspector. Built: far state `landing` while a shard's pages are being landed (`landing_now`). Test:
  `fichero-server/tests/unit/api/test_remote_runs_in_activity.py`,
  `fichero-server/tests/unit/remote_read/test_read_at_scale_job.py` (#8391: the status shows a packaging failure's cause as `package_error`).
- `activity.remote.actions` — **[PARTIAL]** (#5740) Cancel (`POST /api/reading-at-scale/jobs/{id}/cancel`, cancels the
  far-side shards), Retry failed shards (`.../resend-failed`, only those) and Catch up (`.../catch-up`: a live run
  skips its next wait; a run the scheduler dropped is queued again and carries on from its recorded shards), the
  same for Hugging Face and a cluster. Not yet: the buttons (Swift). Test:
  `fichero-server/tests/unit/remote_read/test_read_at_scale_job.py`.
- `activity.jobs.failed-at` — **[OK]** (2026-10-11) every job in `GET /api/activity/jobs` (`BackgroundJob`)
  carries `failed_at`: for a failed job, when it failed (ISO 8601, UTC; a queued job's end, a workflow run's
  completion); null for any other, and null again once it is retried. So the popover's recent errors say when each
  happened rather than guess. Test: `fichero-server/tests/unit/jobs/test_failed_at_on_the_jobs_list.py`.
  **Built 2026-10-11 (app, #5666):** `ActivityJob.failedAt`; the popover's recent-errors window dates each failure
  by it (`ActivityErrorLedger.note(failed:)`), the first time the app saw it standing in only when it is null.
  Pinned by `fichero/Tests/Unit/general/Models/ActivityPopoverRunTests.swift`.
- `activity.persists-from-any-thread` — **[OK]** (2026-10-11) an Activity written from a job or timer thread
  with no event loop is kept: it is saved on that thread (`ActivityTracker._schedule_activity`,
  `ActivityStore.save_now`). Before, it was dropped with "Activity could not be persisted: no running event loop",
  as the import queue's "Processing imported pages started" and "stalled" rows were. Test:
  `fichero-server/tests/unit/workflows/test_activity_persists_from_any_thread.py`.
- `activity.global-work-is-the-macs` — **[GAP]** (#5359) downloads, installs, runtime provisioning
  and model loads belong to the Mac, not a project: they are rows in the Mac's own jobs table (the
  engine's global library), shown in the window's Global group. Today they are in-memory jobs shown
  only in Settings (system 12 above). Absorbs the request `activity.first-use-download-is-a-job`
  (`ai/local-runtimes.md`): a model fetched on first use is one of these rows, and the step that
  needs it waits on it, saying so. Stage 9 note 2026-11-23: stays GAP. Not built: needs the owner's decision to move these rows into the engine's global library's jobs table and a Global group in the window; today the `download-model` rows are the project's own.
- `activity.task-queue-grows-into-jobs` — **[OK]** (#5353) the task queue is already
  a persistent queue that resumes pending work (`workflows/tasks.py:153-176`); it becomes the jobs
  table rather than a thirteenth system being built beside it. Found 2026-10-03: nothing in the
  engine calls `init_task_queue`, so the task queue never starts and its routes answer 503; and its
  table lives in a file of its own, not the project's database. The `jobs` table was therefore
  started in the project database (open question 1). Built (2026-10-03): the six kinds are job
  kinds (`workflows/task_workers.py`: reindex and vector repair on the model lane as embedder
  work, metrics, repair, KG metrics and re-anchor on a one-wide database lane), and `/api/tasks`
  creates and reads job rows, so its routes work for the first time and a task is durable,
  pausable and shown in Activity (`fichero-server/tests/unit/jobs/test_tasks_on_the_lane.py`).
  The `TaskQueue` class it replaced (APScheduler, its own `background_tasks` table in a file of its
  own, never started) is deleted, with the tests that pinned it; the workers' own tests run them on
  their job host (`fichero-server/tests/unit/models/test_background_tasks.py`).
- `activity.every-kind-reports` — **[PARTIAL]** (#5359) every kind of work reports through
  `/api/activity/jobs`, not a route or list of its own. Built: everything that is a row
  (`activity.every-worker-is-a-row`) is listed there, with its state and reason
  (`fichero-server/tests/unit/jobs/test_derivatives_on_the_lane.py`, `fichero-server/tests/unit/jobs/test_tasks_on_the_lane.py`). Still a gap: ingest
  progress, conversion on open and model downloads report elsewhere.
- `activity.kraken-mlx-inference-visible` — **[PARTIAL]** (#5359) Kraken and MLX
  inference shows as its workflow run's row, failures with their reason; which page it is on, and
  "waiting for Kraken", are not shown. Built (2026-10-03): every Kraken page a workflow reads
  (Transcribe in Kraken mode, economy HTR) is a job row (`find-lines`, `read-a-line`) naming its
  page and reader, with its state and reason (`fichero-server/tests/unit/jobs/test_kraken_on_the_lane.py`); a page read by a model
  served on this Mac (MLX, Ollama, LM Studio) is a `read-a-page` row named by its model
  (`fichero-server/tests/unit/jobs/test_local_model_pages_on_the_lane.py`), and under their run's step in its tree (`fichero-server/tests/unit/jobs/test_runs_are_jobs.py`).
- `activity.model-work-visible` — **[OK]** (#5359) a model download, a Kraken
  model fetch from Zenodo and MLX runtime provisioning appear in Activity, not only in Settings. Built (found 2026-11-23 to be already so): a download of a Whisper or embedding model, a Kraken model fetch and the MLX runtime's setup are each one `download-model` row, one waiting row per model (`local_models.enqueue_download`); test `fichero-server/tests/unit/llm/test_model_work_is_activity_rows_5359.py`; the MLX route case is `test_one_download_path_5620.py`.
- `activity.nlp-visible` — **[PARTIAL]** (#5359) the NLP draft stage is counted and
  shown; today it is deliberately left out of the queue's progress (`importers/derivatives.py:150-157`).
  Built (2026-10-03): each page's NLP draft is a job ("Read names (NLP draft)"), counted and
  shown in Activity with its state (`fichero-server/tests/unit/jobs/test_derivatives_on_the_lane.py`). Still a gap: the import progress bar
  ("37 of 252 pages") still counts embeds only.
- `activity.nlp.one-page-drafted-once` — **[OK]** (#6223; 4b7bd5c01) one page's names draft runs one at a time:
  the import's draft and a run's read-names-again for the same document never both read one text (the check of
  `nlp_processed_at` and the draft were a check-then-act race; a lock per document, striped, in
  `derivatives._nlp_stage`). *Test:* `fichero-server/tests/unit/api/test_names_read_once_when_two_jobs_race.py`.
- `activity.correction-reembed-visible` — **[OK]** (#5359) the re-embed after a
  correction is a queued, visible job, not a raw daemon thread. Built (2026-10-03): kind
  `make-a-vector`, written in the correction's own transaction, shown by `/api/activity/jobs`,
  held by the pause, run by the scheduler (`fichero-server/tests/unit/jobs/test_job_queue.py`).
- `activity.one-reindex` — **[OK]** (#5363) there is one reindex: `/api/search/reindex`
  queues the task queue's `reindex` job, the same one `/api/tasks/reindex` queues, so it shows in
  Activity, obeys the pause and survives a quit, and asking twice while it waits is one job. Built
  (2026-10-08): it used to run on FastAPI `BackgroundTasks`, invisible and unresumable
  (`fichero-server/tests/unit/api/test_routes_search.py`).
- `activity.legacy-chain-retired` — **[OK]** (#4949; 2026-10-28) a chain runs only through the one runner: `/chains/{id}/execute`
  and `/execute-steps` start each step as a real run, under a `chain` row in Activity (`activity.run.one-way-to-run`). The old
  `ChainExecutor`, which ran with no thread ids, no stream and no Activity record, is deleted with its passthrough to the
  standalone executor and its graph-only helpers (output paths, transforms, conditions). *Test:*
  `fichero-server/tests/unit/api/test_routes_chains.py` (`test_the_legacy_chain_executor_is_retired`, and the `/execute` tests).

#### B. The window

##### The Activity window, ruled 2026-10-19

Engine tests under `fichero-server/tests/unit/jobs/`; app tests drive the real window through the real environment
builder (not injected services) under `fichero/Tests/Unit/general/Models/`.

<!-- The approved one-bar Activity design (#5960; source: the Fable UX review of 2026-10-20). App-side lines first, then what the engine must provide. -->
- `activity.window.three-groups` — **[PARTIAL]** (#5960, one-bar design approved 2026-10-20; app) the window is ONE list in three groups with no table header: NOW (what runs), UP NEXT (what waits, in the order the lanes will take it), DONE TODAY (collapsed, with its count). A group with nothing in it is not drawn; a window with nothing at all is blank, with no sentence. Replaces the nine-column table as the first thing seen (`activity.window.table` stays as the opened row's Details). Model only so far (no view yet; Swift, needs compile): `ActivityWindowGroups` and `ActivityMonitorRow.oneButton`, test `ActivityWindowGroupsTests.swift (deleted with the section rows, #6441)`. View built (Swift, needs compile; no UI test yet): `ActivityGroupsView` draws the groups in `ActivityMonitorWindow` in place of the table, the live section and the History section; the Group by Project toggle and the two Clear toolbar buttons are gone (Clear is on the DONE TODAY heading); an opened run replaces the list with a back arrow over the existing details. Not yet: the stage bar, the page grid, the new opened-run look.
- `activity.window.one-row-per-run` — **[PARTIAL]** (#5960, one-bar design approved 2026-10-20; app) a run is ONE row, never a live block and also a table row (today the window draws both). Steps are the segments of its bar and a page's steps are its dots, so neither is a list row. Model only so far (no view yet; Swift, needs compile): `ActivityWindowGroups` and `ActivityMonitorRow.oneButton`, test `ActivityWindowGroupsTests.swift (deleted with the section rows, #6441)`. Gap named: a run seen as a job of its own as well is listed once, as the run (done); a run drawn as a live block AND a row stays until the engine's `activity.summary.one-row-per-run-in-list` lands.
- `activity.window.stage-bar` — **[PARTIAL]** (#5960, #5871, one-bar design approved 2026-10-20; app) a recipe run's row carries one segmented bar, the recipe's stages in Set Up's order. A segment fills by pages done; a FINISHED stage's segment stays full (a stage that has ended is never drawn less than full, even when the run's own count moves, so the row never looks as if it went back, #5871); a red tick in it is a failed page (one tick per failed page, placed along the filled part and at most 5 drawn; a finished stage with failed pages is drawn FULL and HATCHED, partial, never as if unfinished); a hatched segment (striped, not a solid colour) is partial; each segment's VoiceOver label is its stage, its state ("partial" when hatched) and "N failed"; an empty one is waiting. There is no spinner anywhere: running is the filling bar. Clicking a segment filters the opened run's page grid to that stage. Built, unbuilt/unrun until the builder compiles and the M4 runs `fichero/Tests/Unit/general/Models/ActivityStageBarTests.swift`; every project's recipe row has the bar, read from the row's own library store.
- `activity.window.row-subtitle` — **[PARTIAL]** (#5960, one-bar design approved 2026-10-20; app) under the name, one line: counts, the time left ("about 12 min left", from the engine's own pace), the model and where it runs ("Kraken on this Mac", "Claude in the cloud"). The cost is at the right edge, only when it is more than nothing. Started, Time, Errors and the model ids are not columns: they are in the opened run. Test: `fichero/Tests/Unit/general/Models/ActivityRowSubtitleTests.swift`. Built 2026-11-02 (Swift, not compiled): the live block's counts line carries the time left from the engine's `seconds_left` and the cost at the right edge when it is more than nothing (`ActivityPopoverSummary+Pace.swift`, drawn in `ActivityPopoverBlockView`), beside the model and where it runs. Not built: the same line under a row of the window's table, the background lines' time left, and the kind's median pace. Manager's ruling 2026-11-23 (manager): the flat table stands (`activity.pane.one-outline-table`): a table row has no subtitle, the trail is its one progress, so the table half of this line is superseded; the one-bar design lives in the Inspector and the popover, where the line is built.
- `activity.window.one-button` — **[PARTIAL]** (#5960, one-bar design approved 2026-10-20; app) each row has ONE button: Pause while it runs, Resume while it is paused, Restart when it came out partial or failed, Show when it is done. Stop (a run), Show the Pages, Show the Trace and Delete are context-menu items. What does not apply is absent, never disabled. Model only so far (no view yet; Swift, needs compile): `ActivityWindowGroups` and `ActivityMonitorRow.oneButton`, test `ActivityWindowGroupsTests.swift (deleted with the section rows, #6441)`. View built (Swift, needs compile; no UI test yet): `ActivityGroupsView` draws the groups in `ActivityMonitorWindow` in place of the table, the live section and the History section; the Group by Project toggle and the two Clear toolbar buttons are gone (Clear is on the DONE TODAY heading); an opened run replaces the list with a back arrow over the existing details. Not yet: the stage bar, the page grid, the new opened-run look.
- `activity.window.project-prefix` — **[PARTIAL]** (#5960, one-bar design approved 2026-10-20; app) with one project's work in the window a row carries no project name; with several, the project leads the name. There is no Group by Project toggle. Built (Swift, unrun): `ActivityMonitorRow.displayName(showsProject:)` (`ActivityMonitorModel.swift`), drawn by the pane's table (`ActivityPaneView+Table.swift`); there is no Group by Project toggle in the app. Owed: a test (`ActivityWindowGroupsTests` and `ActivityGroupsView` were deleted with the section rows, #6441; no test calls `displayName(showsProject:)`).
- `activity.window.up-next` — **[PARTIAL]** (#5960, one-bar design approved 2026-10-20; app) UP NEXT lists the runs and stages not yet started in the order the lanes will take them (`activity.lane.model-order`, person first), each with what it waits for in grey words ("after Read", "waiting for the model lane: notebook-corpus box is reading", "waiting: memory is tight"). A waiting row never ticks a timer (`activity.window.waiting-looks-waiting`). (`activity.lane.model-order` is on `m-bugs-efficiency`; the next candidate takes that branch before this one.) Built (Swift, needs compile: builder; unrun): the group is drawn by `ActivityGroupsView` from `ActivityWindowGroups` (`ActivityWindowGroupsTests`), and below its rows the engine's `up_next` items that are not rows (a running run's stages not yet started, "after Read") as grey lines, selectable by no one, each stage line naming its run (and its project when the list is grouped) by the item's `run_id`. The popover's three lines name their run the same way (`ActivityPopoverSummary.upNextLine`, `ActivityPopoverSummary+UpNext.swift`; `fichero/Tests/Unit/general/Models/ActivityPopoverUpNextTests.swift` `firstThree`). Gone since: `ActivityGroupsView`, `ActivityWindowGroups`, `ActivityPopoverSummary.upNextLines` and the `windowLines` test (the section rows were deleted, #6441), so the window's UP NEXT group is owed or superseded by the flat table (`activity.pane.one-outline-table`).
- `activity.window.done-today` — **[PARTIAL]** (#5960, one-bar design approved 2026-10-20; app) DONE TODAY has one line per run: "Partial: 3 of 203 pages could not be read" with Restart, "Done · 120 People · 40 Places · 14:02, $0.31" with Show, "<the engine's reason as sent> · 89 of 203 pages" ("Stopped by you", "Stopped through an agent (MCP)": the engine records who stopped a run) with Show. Partial is said, never a green check. Clear Failed and Clear Finished are in a Clear menu on this heading, not in the toolbar (`activity.window.clear-finished`, `activity.window.clear-failed` keep their rules). Built (Swift, needs compile: builder; unrun): the group, its collapsible heading with a count and the Clear menu (Clear Failed, Clear Finished…) are drawn by `ActivityGroupsView` from `ActivityWindowGroups` and `ActivityMonitorRow.oneButton`, test `ActivityWindowGroupsTests.swift (deleted with the section rows, #6441)`. Partial is said as the engine words it (`ActivityMonitorRow.partialWords`, never a green check). The lines: "<the engine's reason as sent> · 89 of 203 pages" ("Stopped by you", "Stopped through an agent (MCP)": the engine records who stopped a run) and "Done · 14:02" (`ActivityMonitorRow.endedLine`, `ActivityWindowGroupsTests.endedLines`; the cost stays at the row's right). Not built: what the run made in the Done line ("120 People · 40 Places": the row has no such counts, they come from the run's summary read), and the app never rewrites the engine's words for a stopped run (ruled 2026-10-21, ## 960). DONE TODAY goes by when the run ENDED (the engine's finished time, else the failure time, else start plus duration), so an overnight run that ended today is there; a row whose end is not known is listed, last, rather than lost; a Not run row settled today stays, with its reason. Engine: every ended job in `GET /api/activity/jobs` carries `finished_at` (done, failed, stopped or interrupted; null while waiting, running or paused), so DONE TODAY never guesses a day; a new response field: an OpenAPI regen (held, in the batch). Until the app reads it a row with no known end is NOT in DONE TODAY. Test: `fichero-server/tests/unit/jobs/test_failed_at_on_the_jobs_list.py`. View built (Swift, needs compile; no UI test yet): `ActivityGroupsView` draws the groups in `ActivityMonitorWindow` in place of the table, the live section and the History section; the Group by Project toggle and the two Clear toolbar buttons are gone (Clear is on the DONE TODAY heading); an opened run replaces the list with a back arrow over the existing details. Not yet: the stage bar, the page grid, the new opened-run look. Not built until the regen: a finished JOB of its own (not a run) has no end time the app can read, so it is not in DONE TODAY (a finished run is, from the runs table's `completed_at`, and the window pages older runs in until today is whole). Delete (⌫ or the context menu) acts on the multi-selection; Edit › Delete in the menu bar is not wired to the new list yet.
- `activity.window.open-a-run` — **[PARTIAL]** (#5960, one-bar design approved 2026-10-20; app) opening a row (a double-click, or its Show button; a single click selects, so rows multi-select and Delete acts on the selection as in Finder) replaces the list with the run, a back arrow at top left (as Photos' import does): the name and its one button, the stage bar, the subtitle with who started it and when, the PAGE GRID, the pages that could not be read each with ONE reason and a "Read them again" button, and WHAT IT MADE (lines on N pages, read N, People, Places, dates). Details (elapsed, tokens, peak memory) and Log are disclosures, closed by default and remembered. One scroll view; the log is not a list inside another scroll. Built (Swift, needs compile: builder; unrun): the opened run is the existing details view, now with the stage bar after the heading, the page grid (`activity.window.page-grid`), the failed pages with Read Again and what the run made (the run summary), and Details and Log as disclosures closed by default and remembered (`ActivityDetailsDisclosure`), the log no longer a list inside the scroll, and a LIVE run's log follows its newest line while the Log is open and the person has not scrolled up from the end (`ActivityLogFollow`, `ActivityLogFilterTests.follows`; a finished run's stays put); the closed Log says how many problems it has ("3 problems", `ActivityLogFilter.problemCountWords`, from a Problems read); the back arrow and the double-click already open it (`ActivityMonitorWindow`). Test: `fichero/Tests/Unit/general/Models/ActivityOpenedRunTests.swift` (a source pin: layout rules). The subtitle names the project, the model, who started the run and when (`ActivityDetails.startedAtWords`, `ActivityOpenedRunTests.startedAt`). The failed pages are listed with ONE reason each (the engine's) and carry the run's one "Read them again" (`ActivityDetailsFailedPages`; the actions row no longer repeats Read Again while that section shows; `ActivityOpenedRunTests.oneReadThemAgain`, a source pin). The page grid has a stage chooser (All stages, or one of the run's stages that ran; `ActivityStore.pageGridKey`, `ActivityLogAndGridStoreTests.testPageGrid_aStageAsksForThatStageAndIsKeptApart` (`fichero/Tests/Unit/general/Models/ActivityLogAndGridStoreTests.swift`)). Not built: each stage's own Read Again in the run summary is still there for a run with failed pages in several stages.
- `activity.window.page-grid` — **[PARTIAL]** (#5960, one-bar design approved 2026-10-20; app) the opened run shows one dot per PAGE for the chosen stage: done, running, waiting, failed. Waiting dots are in lane order. Hovering a failed dot says the page and its reason; clicking a dot opens the page. It replaces the 270 page rows and the list of queued pages. Built (Swift, needs compile: builder; unrun): the dots from `GET /api/activity/jobs/{id}/pages` in the engine's order, a failed or waiting dot's hover with its reason, a click opens the page (`ActivityPageGrid`, `ActivityStore.loadPageGrid`, `ActivityPageGridView`, mounted in the run's details beside the stage cards), test `fichero/Tests/Unit/general/Models/ActivityPageGridTests.swift`. The grid is ONE VoiceOver element with a summary ("92 pages: 80 read, 3 failed, 9 waiting") and an Open action for each page that needs a look, failed first, labelled "p12.jpg, failed", and one "Show the run's pages…" action that selects the pages the grid shows in the project (the run's pages, at most the 2,000 it reads; not every page of the project), so the done ones are reachable without a pointer (at most 50 Open actions; `ActivityPageGrid.actionPages`, `ActivityPageGridTests.accessibleOpen`); a click opens any dot. A stage chooser above the dots (All stages, or one stage that ran) asks the engine for that stage (`ActivityStore.pageGridKey`, `ActivityLogAndGridStoreTests.testPageGrid_aStageAsksForThatStageAndIsKeptApart` (`fichero/Tests/Unit/general/Models/ActivityLogAndGridStoreTests.swift`)). Not built: the 270 page rows and queued-page list are still there. The opened-run page this lives on is `activity.window.open-a-run`.
- `activity.window.no-empty-prose` — **[PARTIAL]** (#5960, one-bar design approved 2026-10-20; app) an empty window, an empty group and an empty details pane say nothing (the "No Runs Yet" and "Nothing running." sentences go). Machine state ("memory pressure warn, thermal fair") is not on a job: a problem is one grey line on the row it holds back, in words. Built (Swift, needs compile: builder; unrun): the window was already blank; "Nothing running." leaves the popover, and the details pane and the details window draw nothing when they have no row. Not yet: the machine-state line on the row it holds back (engine `whyWait` per job). Test: `fichero/Tests/Unit/general/Models/ActivityNoEmptyProseTests.swift` (a source pin: no Activity view says an empty state in words).
- `activity.popover.now-plus-next` — **[PARTIAL]** (#5960, one-bar design approved 2026-10-20; app) the toolbar popover is the NOW group, one grey line for each of the first three UP NEXT items, the Mac's problem when there is one ("memory is tight"), and the last three failures in words. It reads the same engine summary as the window (`activity.popover.same-summary`, #5852); the import-error, Importing…, BackendWorkPill and CPU% rows go. Built (Swift, needs compile: builder; unrun): the first three `up_next` items as grey lines (`ActivityPopoverSummary.upNext`, the engine's `why` as sent, no wording rebuilt), test `fichero/Tests/Unit/general/Models/ActivityPopoverUpNextTests.swift`. Not built: the import-error, Importing…, BackendWorkPill and CPU% rows still show; the Mac's problem is the existing held-back line; the last three failures are the existing error rows.
- `activity.log.person-reads-like-a-copy-history` — **[PARTIAL]** (#5960, one-bar design approved 2026-10-20; app) the person's log has one line per stage start and end, one per FAILED page (never per done page), and one per wait longer than a minute; local time with no date (a date only at a day boundary), no level word, no file paths. A filter row reads All · Problems (the default when any exist) · Everything (the developer's raw log, with dates and level words restored, copyable). Engine lines such as "Node 'x' started in 8123ms" and "Batch item 3 started" are in Everything only. Test: fichero-server/tests/unit/api/test_person_log_one_line_per_page_5960.py. (Retagged from GAP to PARTIAL by the spec cleanup of 2026-11-18: the cited test file exists, so the citation guard refuses the old tag beside it; whether it runs green is unverified, the owner to confirm.) Stage 8 note 2026-11-23: built (Swift, not compiled): a log line's time is local with no date and a date only on the first line of a new day (`ActivityLogList.timeWords`, `ActivityLogTimeWordsTests`); the filter row and Copy were already built. Stays PARTIAL: no file paths and one line per wait over a minute are not verified in the engine's person lines.
- `activity.summary.stage-counts` — **[OK]** (#5960, one-bar design approved 2026-10-20; engine) each live block carries `stages: [{stage, state, done, failed, total}]` in Set Up's order (done, partial, running, waiting, skipped, failed), so the bar is drawn from the list read, without opening the run. New field: an OpenAPI regen (held). Test: `fichero-server/tests/unit/api/test_live_block_stage_counts_5960.py`. Built 2026-11-02 (engine): `LiveBlock.stages` (`StageCount`: stage, title, state, done, failed, total) in Set Up's order from `recipes/live_stages.stage_counts`; a stage the plan skipped says `skipped`. Contract regenerated. Verified 2026-11-23 (Stage 7): `fichero-server/tests/unit/api/test_live_block_stage_counts_5960.py` green; `recipes/live_stages.stage_counts` is the whole of it.
- `activity.summary.eta-basis` — **[OK]** (#5960, one-bar design approved 2026-10-20; engine) each live block and background line carries `seconds_left` (the run account's own pace, else the kind's median per item) and `eta_basis` ("this run's pace" or "the last 50 of this kind"); the app already has `QueueSummary.seconds_left` and never reads it. Regen. Test: `fichero-server/tests/unit/api/test_live_block_stage_counts_5960.py`. Built 2026-11-02 (engine): `LiveBlock.seconds_left` and `eta_basis` ("this run's pace", from the running stage's account). Built 2026-11-02 (engine): the background lines carry `seconds_left` at the kind's median per item (`jobs.seconds_per_item`) with `eta_basis` "the last 50 of this kind" (`test_background_line_eta_basis_5960.py`). Built 2026-11-23 (engine): a live block with no page done yet falls back to the median seconds per page job of its running stage's kind times the pages left (`live_stages.eta(status, per_item)`; an item of a run is a page), basis "the last 50 of this kind"; `test_live_block_eta_basis_5960.py` (fallback and own-pace-wins cases).
- `activity.summary.where-and-model` — **[PARTIAL]** (#5960, one-bar design approved 2026-10-20; engine) each live block names the model in words and where it runs (this Mac, an own machine, a provider), from the running stage's job rows. Built (engine): `LiveBlock.model` (the model by its own name: a row running now, else the last that names one) and `LiveBlock.where` ("on this Mac", "on your own machine", "in the cloud": the place most of the stage run's calls went to), from the running stage run's job rows through `where_and_model`, read at most once in ten seconds for a run. The rows are read by `jobs.model_and_places`, not the run's tree (#7088): its walk carries each row's places alone and counts them in the database, so a run of 20,000 pages with 380 MB of detail is answered under DuckDB's 256 MiB floor (`fichero-server/tests/unit/api/test_activity_summary_many_rows_7088.py`); with no row running the model is the newest row's that names one. Test: `fichero-server/tests/unit/api/test_live_block_where_and_model_5960.py` (written, UNRUN until the gate ends). Built (Swift, needs compile: builder; unrun): the live block's subtitle line, the engine's `model` and `where` as sent (`ActivityPopoverSummary.Block.subtitle`, drawn in the popover and the window's live block; `ActivityPopoverUpNextTests.subtitle`). NOT built: an own machine NAMED ("on Maya's Mac") and a provider NAMED ("in Anthropic's cloud"): the rolled-up places count only this_mac, own_machine and provider, with no name; naming them needs the usage entry's server and provider carried up the tree. Regen: the new fields.
- `activity.summary.up-next` — **[PARTIAL]** (#5960, one-bar design approved 2026-10-20; engine) the summary carries `up_next: [{id, name, stage, after, why, run_id}]`, the not-yet-started work in lane order, each with what it waits for in words. Regen. Built (engine): `up_next` on `ActivitySummary` from the ordered job list (`up_next(jobs, statuses)`): each waiting row with `why` (its reason, else "in the queue") and `stage` (Set Up's stage title for a stage kind), and, under a recipe run that is going, each of its stages not yet started with `after` = the stage before it, read from the run's steps (a field, never parsed out of a sentence). `run_id` is the recipe run's job id for a stage line (null for a waiting row, which is a row of its own), so an app never parses the id. Test: `fichero-server/tests/unit/api/test_summary_up_next_5960.py` (ran 2026-11-28 on the worker Mac: 6 passed). Built 2026-11-28: the contract carries it (`ActivitySummary.up_next`, `UpNextItem` with id, name, stage, after, why, run_id, in `docs/contributor_manual/api-reference/openapi.json`). A waiting row of its own has a null `after`: a waiting run or a queue kind has no stage before it. Not yet: the app side. `check_spec_app_evidence.py` asks a line that names the app for a Swift test; `fichero/Tests/Unit/general/Models/ActivityPopoverUpNextTests.swift` exists and was not run on the worker Mac, which cannot compile Swift, so the engine half is done and the line waits for that run.
- `activity.summary.cost-so-far` — **[OK]** (#5960, one-bar design approved 2026-10-20; engine) each live block carries `cost_usd` so far (null when unpriced), rolled up from its stages' usage. Regen. Test: `fichero-server/tests/unit/api/test_live_block_stage_counts_5960.py`. Built 2026-11-02 (engine): `LiveBlock.cost_usd`, the stages' priced calls summed (`live_stages.cost_so_far`), null when unpriced. Verified 2026-11-23 (Stage 7): `fichero-server/tests/unit/api/test_live_block_cost_5960.py` green (`live_stages.cost_so_far`).
- `activity.summary.one-row-per-run-in-list` — **[PARTIAL]** (#5960, one-bar design approved 2026-10-20; engine) a run that is a live block is NOT also a `jobs` row; the list's rows are the blocks, the background lines, up-next and history. Test: `fichero-server/tests/unit/api/test_run_is_not_also_a_jobs_row_5960.py`, `fichero/Tests/Unit/general/Models/ActivityLiveRunRowsTests.swift`. Built 2026-11-02: the engine's `GET /jobs` no longer lists a working, waiting or paused recipe run (`is_live_recipe_run`; the summary still names it as a live block, built before the drop); the app turns each live block that names a recipe back into the one row (`ActivityJob.withLiveRuns`, applied where the snapshot is read), so the window, popover and details are as before. Swift not compiled. Not built: the window reading blocks directly instead of through that row; CLI/MCP consumers of `jobs` see a live run only in `activity.live`. Stage 7 note 2026-11-23: engine half verified green (`test_run_is_not_also_a_jobs_row_5960.py`); stays PARTIAL. Not built: needs a decision whether CLI/MCP `jobs` consumers should list a live run as a row (today it is only in `activity.live` of the same response), and the app's window reading blocks directly (Swift).
- `activity.run.page-states` — **[PARTIAL]** (#5960, one-bar design approved 2026-10-20; engine) `GET /jobs/{id}/pages?stage=` returns one entry per PAGE (not per step row): document id, name, state per stage, at most one reason; paged. The ORDER is first appearance: the order the lanes first handled the pages, not Finder order (`source.recipe.pages-in-finder-order` is the document list's rule, not this read's); the list is built once for the pages of one read (a 2-second window), and a page two runs of one stage reach keeps the worst state AND that cell's reason. The page grid reads this, never the step tree. New route: regen. Built (engine): `fichero_server/api/routes/system/activity_pages.py` `page_states(tree, stage)` (a page once for every step row the lanes handled; its state in each stage by Set Up's stage id; the worst state wins, failed then running then waiting then done; one reason; the order the lanes first handled them) and the route `GET /api/activity/jobs/{id}/pages?stage=&offset=&limit=` (limit 500, at most 2000), over the job tree the details read. Test: `fichero-server/tests/unit/api/test_run_page_states_5960.py` (6 passed over written-out trees; the route through a real run is not tested). Not built: the Swift page grid; the contract regen.
- `activity.run.failed-pages-paged` — **[OK]** (#5960, one-bar design approved 2026-10-20; engine) the run account's `failures` (capped at 10) is complemented by a paged read of every failed page with its one reason, so "and 14 more" is never the only answer. Test: `fichero-server/tests/unit/api/test_run_failed_pages_paged_5960.py`. Built 2026-11-02 (engine): `GET /api/activity/jobs/{id}/failed-pages?stage=&offset=&limit=` lists every failed page with its one reason (the page-states list, failed only; `activity_pages.failed_only`). Contract regenerated; the app still shows the account's first ten. *Built (app, 2026-11-04, Swift not compiled here): the run details' failed-pages section says "Show the N more" and reads them all (`ActivityStore.loadFailedPages`, `ActivityStore.failedRows`, `ReadyReadsTests.swift`).* Verified 2026-11-23 (Stage 7): `fichero-server/tests/unit/api/test_run_failed_pages_paged_5960.py` green.
- `activity.log.one-line-per-page` — **[OK]** (#5960, one-bar design approved 2026-10-20; engine) the log writer keys its lines by (run, stage, page): one line per stage start and end and one per failed page, never a "Done: <file>" per lane row (today a page recurs once per step). Test: `fichero-server/tests/unit/api/test_person_log_one_line_per_page_5960.py`. Built 2026-11-02 (engine): `_job_rows_log` keys by (stage, page): a stage says its start and end once, a page that finished says nothing, a failed page is one line a stage. Built 2026-11-23 (engine): the activity events the log also merges are collapsed too: an event about a page (`document_id`, else `file_path` in its metadata) is one line per (node, page, level) (`one_event_per_page`); an event about no page is kept as is. Test: `test_person_log_one_line_per_page_5960.py`.
- `activity.log.problems-first` — **[PARTIAL]** (#5960, one-bar design approved 2026-10-20; engine) `GET /jobs/{id}/log?level=problems` returns warnings and errors only, newest last. New parameter: regen. Built (engine): `level=all|problems` on the log route, `problem_lines` keeps warning, error and critical lines in the log's order; the contract needs the regen. Test: `fichero-server/tests/unit/api/test_log_problems_first_5960.py` (3 passed). Built (Swift, needs compile: builder; unrun): the app's filter row Problems · All · Everything in the details' Log (`ActivityLogFilter`; Problems reads `level=problems`, Everything is the Developer level, the default is Problems while the log has a warning or an error, else All; the old Developer toggle is gone; the choice is per row, so it resets to the default when another row is selected, and Everything, once chosen, is remembered across rows as the toggle was), tests `fichero/Tests/Unit/general/Models/ActivityLogFilterTests.swift` (`effective`) and, for the store's `jobLogHasProblems` update, `ActivityDetailsTests.testActivityDetailsLog_theStoreKnowsWhetherARowsLogHasAProblem`.
- `activity.window.live-block` — **[PARTIAL]** (#5851, #5839) one live block per project at the top: Recipe › Stage ›
  Workflow, a count (done, failed, left) and the folder(s), opening to the files. Supersedes the flat table of every
  job as the first thing seen (`activity.window.table` keeps the rows underneath). Engine side: `activity.live` in the jobs
  response is one `LiveBlock` per live recipe run (recipe, the stage running, its workflow, done / failed / left, folders done
  of total) and per workflow run outside a recipe (`fichero-server/tests/unit/jobs/test_activity_summary_one_source.py`).
  The window no longer draws a block of its own: the one-bar design's NOW section (`activity.window.now-upnext-done-today`) shows the live runs, and the popover draws this block (`ActivityPopoverBlockView`; `fichero/Tests/Unit/general/Models/ActivityPopoverAgreesWithWindowTests.swift`; counts use the singular for 1, and a job of a kind the summary has a line for is not also a running row). Not yet: opening it to the files. That opening is `activity.window.acts-on`.
- `activity.window.acts-on` — **[PARTIAL]** (#5839) the live block says what it acts on with counts ("Read: 7 of 20 pages,
  folder X"), and the whole list of pages expands under it, each with its state (the list is `activity.window.expands-to-pages`). Supersedes the next-three-rows view in
  `activity.run.says-what-it-reads` and `activity.window.expand` for a recipe run. (Layout test still to write: `ActivityLayoutTests`.) Manager's ruling 2026-11-23 (manager): the pane's file rows under a run row ARE this list; the counts are the Trail and the time left is Time. Test: `fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneOutlineTests.swift` (`runRowOpensToItsFilesWithStateAndReason`: a running recipe run's row says its stage and count in the trail and opens to its files, each with its state, a failed page's reason on its row). Stays PARTIAL until `runRowOpensToItsFilesWithStateAndReason` has run green.
- `activity.window.expands-to-pages` — **[PARTIAL]** (#5839) a kind's row (a waiting or paused row of one kind, id `waiting:<kind>` / `paused:<kind>`) opens, in its details, to the pages queued behind it, each a line in the order the lane will pick them, running first, each with its state and why. Engine side built: `GET /api/activity/jobs/kind/{kind}/items` (answers the list envelope `{items, count}`, never a bare array, #6101; `limit`, `offset`; pinned by `fichero-server/tests/unit/jobs/test_queue_summary_and_items_5839.py`). App side written 2026-10-20 (needs compile, unrun): `ActivityService.listQueuedItems` through the generated client, `ActivityStore.loadQueuedItems(rowId:)` into `queuedItems[kind]` (a store read, never a hand URL), and a Pages list in the row's details that reads the first 50 and says "and N more" from the kind row's own count; it is re-read whenever that row's count, state or reason changes (`ActivityStore.queueKey`), so a done page leaves the list (`testQueuedKindRow_aPageThatDrainedLeavesTheList`) (`ActivityDetailsTests.testQueuedKindRow_readsItsPagesThroughTheStoreInTheOrderServed`). Owed: paging past 50 in the list; the view drawn through the environment builder is not tested here (no mounted-view harness in this target), a live check later; the KNOWN_GAPS entry of `check_endpoint_coverage_matrix` is removed in this commit, on the app now calling the endpoint; it stands only if the regenerated client names the operation differently.
- `activity.window.now-upnext-done-today` — **[PARTIAL]** (#5960; owner ruling 2026-10-20: Fable design approved; built after #5853 and the Activity honesty fixes #5957, #5958, #5959) the window is three sections, NOW, UP NEXT and DONE TODAY, with ONE row per run: a segmented stage bar (one segment per stage, filled as pages finish), page dots under it, and ONE button (Pause, Resume or Restart, whichever applies). Test (Swift, unrun): `fichero/Tests/Unit/general/Models/ActivityOneBarTests.swift` (`segments`, `sections`, `button`): a three-stage run is one row in NOW with three segments; a waiting run is in UP NEXT; a finished run is in DONE TODAY; the row has exactly one button whose label follows the run's state. Built 2026-11-02 (Swift, not compiled): the view-model `ActivityOneBar` (segments from the live block's `stages`, the section, the one button; `ActivityOneBarTests`). Not built: the three sections drawn in the window, the page dots, and the button's action. Manager's ruling 2026-11-23 (manager): the flat table stands (`activity.pane.one-outline-table`: no section rows, no stage bar, no subtitle; the trail is the one progress), so the three sections and the stage bar are superseded for the table; the one-bar design lives in the Inspector and the popover.
- `activity.window.next-in-run-order` — **[PARTIAL]** (#5839) what comes next is listed in run order; a waiting row has no
  spinner and says what it waits for (`activity.waiting-says-why`). Engine side: `GET /api/activity/jobs` ranks every row
  by its state, a live run first, then the queues beside it, then what has ended, and gives each row `group` ("live" or
  "earlier"); pinned by `fichero-server/tests/unit/api/test_activity_order_live_run_first.py`. Not yet: a run's steps in
  run order and each step's pages in reading order from the job tree, and the no-spinner row
  (a layout test, `ActivityLayoutTests`, not yet written).
- `activity.window.background-group` — **[PARTIAL]** (#5851) background work (thumbnails, embeddings, Run automatically) is a
  group of its own below the live blocks, one row per kind with its total. Supersedes
  `activity.window.grouped-by-project` as the way the Mac's own work is shown. Engine side: `activity.background` is one
  `BackgroundLine` per kind (state, the reason a wait gives, done, total), never a run or an ended row
  (`fichero-server/tests/unit/jobs/test_activity_summary_one_source.py`). The popover draws the group; the window does not since the one-bar design (`ActivityLiveSection` was removed as dead code), so background work in the window is not built. Per-kind totals only; the Mac's per-project grouping toggle stays for the table.
- `activity.window.history-group` — **[PARTIAL]** (#5851) finished, stopped and interrupted runs fold into a History group;
  Clear Finished empties it (`activity.window.clear-finished`). No stale or interrupted run is in the live area or the
  popover. Engine side: every ended row, of any kind (a stopped or failed workflow, batch, recipe run, try or queue row),
  comes back with `group` = "earlier" and last, so none stays in the live area
  (`fichero-server/tests/unit/api/test_activity_order_live_run_first.py`). Swift so far (needs compile): the store splits its one read into `liveJobs` and `historyJobs` on the engine's `group` (`fichero/Tests/Unit/general/Models/ActivityHistoryGroupTests.swift`); the window lists `liveJobs` in its groups and the engine's ended job rows under a "History" heading (`ActivityMonitorWindow`, needs compile). The window's own finished, stopped and failed runs (from `store.runs`) now sit under History too, and Clear Finished clears them (needs compile). Not yet: Clear Finished does not remove the ended QUEUE rows in History (thumbnails, embeds); the engine has no clear for those but Clear Failed.
- `activity.log.persons-log` — **[PARTIAL]** (#5850) the default log is the person's: one line per page when it is done or
  failed and one per stage, one sentence per event in local time, never repeated, never nested inside another job's line.
  Supersedes `activity.details.log-filtered-newest-last` for what the log holds. Engine side: `GET /api/activity/jobs/{id}/log`
  returns only `detail` = "person" lines by default (a row's end, warnings and errors, a failed node), each sentence once
  per row (`fichero-server/tests/unit/jobs/test_person_log_levels.py`). Today this is every activity event that is not a Node start or finish, plus a row's end, deduped: the "one line per page done or failed, one per stage" is not enforced yet. The window shows each line's time in this Mac's local time (`ActivityJobLogLine.plainText`, already built).
- `activity.log.developer-level` — **[PARTIAL]** (#5850) the "Node … started" and other debug lines are a Developer level, off
  by default; the log shows the person's lines until it is switched on. Engine side: `?detail=developer` adds the debug lines
  ("Node 'x' started", "completed in", a row's start, what a row waits for now, a server's output), each line tagged
  `detail` (`fichero-server/tests/unit/jobs/test_person_log_levels.py`). The details view's log has a Developer switch (`ActivityDetailsLog`, off by default, remembered; needs compile)
  (`fichero/Tests/Unit/general/Models/ActivityDetailsTests.swift`).
- `activity.retry.page-within-run` — **[OK]** (#5853) Restart on a page retries it within its run, not as a new run
  (`activity.retry.one-row` keeps a whole failed run's Restart). Restart is for a page that failed or was stopped; a done
  page answers in words ("This page is already read") and does nothing. A run that has ended reopens for the page: the
  same run id goes back to running over all its pages with the node cache on, so only the retried page calls the model
  and the other pages keep their readings and counts; a STOPPED run, whose other pages were never read, reopens over
  the pages it read plus this one (the done pages are cache hits, the never-read ones are skipped by name, `only_doc_ids`, and are neither done nor failed nor counted by the step's
  aggregator, and the list is dropped from the snapshot before the next Restart: the
  checkpoint keeps the run's whole file list, so selecting fewer documents does not narrow it) and its checkpoint is
  never touched, since its account and its offer to read the rest are built from it. A run still going takes the page into its queue (no 409): the page row waits
  ("Retried by you; waits in its run") and the run reopens for it when its pass ends. Pinned by
  `fichero-server/tests/unit/jobs/test_retry_page_within_run.py` and, against the real graph (one model call, the run
  id and record kept, done == total), `fichero-server/tests/unit/jobs/test_retry_page_within_run_real_graph.py` (both branches), green on the M4 at `c7cc86d09` (REALGRAPH, 3-page stopped test included).
- `activity.engine.keychain-cached` — **[OK]** (owner, 2026-10-19: "Compare on These Pages" spun while `keychain.lookup_api_key` ran a
  `security` subprocess on the event loop) a key the keychain answered (found or absent) is kept 30 seconds, so a repeated lookup
  spawns no subprocess (a stale one is returned at once and re-read on a thread; a key deleted outside the engine reads as found for
  at most that long); a refusal (UNREADABLE) is kept 5 seconds and then re-read on a thread like any stale answer, so a locked keychain never runs `security` on the caller's thread on each lookup, and a refused re-read replaces the old found answer, never served on (#4534, 435); saving or deleting a key
  drops its entry, and a read begun before it never stores its old answer; at startup only the providers the person has set up (the
  app's own record, enabled and not on-device) are read, never every provider type (#4534: a Keychain dialog per unread item)
  (`fichero-server/tests/unit/core/test_keychain_and_child_counts_off_the_loop.py`; the 5-second refusal in `::test_an_absent_key_is_cached_too_and_an_unreadable_one_is_kept_5_seconds_then_asked_again_off_the_thread`).
- `activity.engine.embedder-model-missing-says-so` — **[PARTIAL]** (P2; the engine half is built and tested; no Swift test shows the reason in the Activity window; tests `fichero-server/tests/unit/db/test_embedder_model_missing_says_so.py`, `fichero-server/tests/unit/db/test_embedder_model_missing_defers_the_job.py`, `fichero-server/tests/unit/db/test_search_model_downloads_in_the_app.py`, `fichero-server/tests/unit/db/test_embedder_cache_names.py`, not yet run on the M4; built in `db/embed_process.py`, `llm/model_downloads.py`, `api/routes/ai/models.py`) when the search model is not in the cache and cannot be fetched, the embed job fails with "Search can't index yet: its model isn't downloaded, and fetching it failed. Check the internet connection; it tries again later" as its reason in Activity, never fastembed's "Could not find the model tar.gz". When the embed job defers for the missing model it also queues a `download-model` row for it (`embeddings:<search model>`, one waiting job per model; not again while one runs or within an hour of one that failed offline, so retries leave one row, and not when the files are already cached, where the load failure is said instead) on the in-app models path; the row reads "Downloading X, N s in" (also before the first byte and on each retry), the finished download clears the embedder's 120 s back-off, and a Mac with no connection at all is told "X can't be downloaded: this Mac looks offline. It tries again by itself when the internet is back." A silent server is retried after 20 s, not 60 (#5865; test `fichero-server/tests/unit/db/test_search_model_downloads_in_the_app.py`, `fichero-server/tests/unit/llm/test_a_silent_server_is_tried_again_at_once.py`, not yet run on the M4). The Hugging Face model-search routes say "Could not reach Hugging Face: …", never an empty error.
- `activity.engine.embedder-model-with-symlinked-data-loads` — **[OK]** (#6024) a search model whose weights file sits in the cache as a symlink (the Hugging Face cache layout) loads and the embed job makes its vectors; it is not reported as missing (`fichero-server/tests/unit/db/test_embedder_onnx_data_symlink_6024.py`).
- `activity.engine.child-counts-off-the-loop` — **[OK]** (owner, 2026-10-19) `GET /documents/{id}/children` counts each child's
  children on a worker thread, not the event loop (`fichero-server/tests/unit/core/test_keychain_and_child_counts_off_the_loop.py::test_get_children_counts_children_off_the_loop` for the helper, `::test_the_children_route_counts_through_the_off_the_loop_helper` for the route).
- `activity.engine.auth-never-hangs` — **[PARTIAL]** (#5889; owner, 2026-10-19 18:11: the engine stopped answering and was respawned; review 317:
  the dumps' holder is the `is_paused` claim thread inside `app.py` `get_setting`'s execute, with `app_db._lock` AND `_heavy_pick`
  held for 3+ minutes, one DuckDB call stuck under a Python `isinstance` (ABC) callback) the two flags every claim reads
  (`jobs.is_paused`, `is_started`) are read from the app database once, then only replaced by `set_paused` / `set_mode`; `_claim`
  warms them BEFORE it takes `_heavy_pick`, so no app-DB call happens under it. Auth's device and user lookups run on a worker
  thread (never the event loop), wait at most 5 s for the app-DB lock, and answer 503 `app_db_busy` in words, never a hang.
  A try's page in its scratch library resolves to a person through `person_waits_on` (its run row's starter, the try's job
  being in the project's database). Pinned by `fichero-server/tests/unit/jobs/test_app_db_lock_never_hangs.py`
  (8 passed on the worker Mac 2026-11-28, as recorded under `activity.engine.app-db-lock-names-its-holder`). [PARTIAL] while the stuck DuckDB call itself is not explained.
- `activity.engine.app-db-lock-names-its-holder` — **[PARTIAL]** (#5890; owner, 2026-10-19 18:12: a lane
  thread waited on `AppDatabase._lock` holding `_heavy_pick`, and no thread was visible inside it) every wait on the app-DB lock
  that lasts more than 5 s logs one warning per 5 s naming the thread that holds it and its stack (or that no Python thread
  holds it), and keeps waiting; the next hang names its holder. `get_setting` reads each key from the database once and then
  from memory (`set_setting` / `delete_setting`, its only writers, replace the cached value), so none of its 28 callers
  (`_use_multiuser_auth` runs on the event loop for every request) waits on the lock again
  (`fichero-server/tests/unit/jobs/test_app_db_lock_never_hangs.py`; `fichero-server/tests/unit/llm/test_providers.py::TestAppDatabase::test_get_setting_reads_from_memory_and_takes_no_lock`). Built 2026-11-28: both ran on the worker Mac: `fichero-server/tests/unit/jobs/test_app_db_lock_never_hangs.py` 8 passed (`test_a_long_wait_on_the_app_db_lock_logs_who_holds_it`, `test_get_setting_reads_the_database_once_and_never_waits_on_the_lock_again`), the `test_providers.py` case 1 passed. Not yet: `check_spec_app_evidence.py` reads the word app in this line's text and asks a done line for a Swift test; the behaviour is engine only and has none, so the tag waits for a ruling on the guard or the wording. The engine tests named above ran green on the worker Mac 2026-11-28.
- `activity.throttle.person-heavy-first` — **[OK]** (owner, 2026-10-19: "Compare on These Pages" spun for ever while the
  project's thumbnails, 47-61 s each, took every heavy slot in turn) while memory is busy and only one heavy job runs at a time,
  a heavy lane's background work steps aside for a page handed in on another heavy lane whose run a PERSON started and that the
  throttle lets go now, for at most 20 s in a row (a background run's page, or a person's page that cannot start, never makes it
  yield), so that page takes the next slot (`fichero-server/tests/unit/jobs/test_person_heavy_first.py`).
- `recipes.try.says-what-it-waits-for` — **[OK]** (owner, 2026-10-19) the try's result (`GET /api/recipes/stages/{stage}/try`)
  carries `waiting_for`, in words, while its job waits or runs ("Copying the sample pages for Find Lines", "Waiting for the model
  lane: …", "Trying Read: …"), so the stage page never shows a spinner with no words (`fichero-server/tests/unit/jobs/test_person_heavy_first.py::test_a_try_waiting_or_running_says_what_for_in_a_field_beside_its_spinner`; the waiting words in `fichero-server/tests/unit/recipes/test_a_waiting_try_says_why_5837.py`). The stage page shows
  it: Set Up's Swift (`fichero/fichero/Models/SetupStageTryStore.swift` reads `waiting_for`).
- `activity.run.strip-tells-the-truth` — **[PARTIAL]** (→ #5540, the archive-scale run it belongs to; day goal 3, 2026-10-21; Activity side of "a recipe runs through to completion") the project's run strip goes by the freshest of the run's tree and the polled jobs list: a run the list says ended or failed is never shown as running because its tree read failed (the tree carries the summary, and a read that errors keeps the last tree); a run the list says is stalled reads "Recipe run stalled" with its reason, not "starting" or "waiting"; an ended run with no account of what it made says so ("What it made could not be read just now. Show Details has the log.") instead of a bare "finished". Built (Swift, needs compile, unrun): `ProjectRunStrip.effectiveState`; tests `fichero/Tests/Unit/general/Models/ProjectRunStripTests.swift` (`ProjectRunStripStateTests`). Not built: the engine saying WHY the summary could not be made (today a summary that raises fails the whole tree read; that is the engine side of the stall fix), and a retry of the tree read when the list says the run ended.
- `activity.popover.same-summary` — **[PARTIAL]** (#5852) the popover and the window read ONE engine summary and always
  agree (section A's one-summary rule); the popover shows the live Recipe › Stage › Workflow with "7 of 20 pages · folder
  …", one line per background kind, waits that look waiting, no stale runs, and Open Activity. Supersedes the content of
  `activity.popover.summary`. Engine side: `activity` (live blocks, background lines, the History count) is built once from the
  ordered job list and rides in the one jobs response both read
  (`fichero-server/tests/unit/jobs/test_activity_summary_one_source.py`). Swift (needs compile): the popover reads it, showing the live blocks and the background lines first
  (`fichero/Tests/Unit/general/Models/ActivityPopoverAgreesWithWindowTests.swift`). Not yet: the window reads the same
  blocks, and the old per-job popover rows are not retired.
- `activity.window.all-projects` — **[PARTIAL]** (#5354) the Activity window merges
  every open library and the global one (`ActivityMonitorWindow.swift`); unpinned.
- `activity.window.table` — **[PARTIAL]** (#5415, #5354) the window is a table of every job of
  every kind. **Built 2026-10-04:** a SwiftUI `Table` (`Views/Activity/Window/ActivityMonitorWindow.swift`)
  of every open library's runs plus each one's jobs of their own from `GET /api/activity/jobs` (a
  page under a run is not listed twice). Columns: name, state, progress, started, time, cost,
  errors, model, each sortable, and Pause or Resume and Stop on a row through the job routes
  (`activity.pause.per-job`). A run's row is updated in place: its tree is read when the row is
  first drawn and again when the change stream names its run (`ActivityStore.applyActivityEvent`),
  one key patched. Pinned by app tests through the real store and the real decoding of a run tree
  recorded from the engine's route (`fichero/Tests/Unit/general/Models/ActivityTableTests.swift`:
  `testActivityWindowTable_aChangeEventRereadsOnlyItsOwnRunsTree`,
  `testActivityWindowTable_rowsSortByAColumnAndTheirChildrenToo`,
  `testActivityWindowTable_pauseOnAStepRowSetsThatOneRowsState`,
  `testActivityWindowTable_aJobOfItsOwnIsARowAndAPageOfARunIsNot`). Not yet seen in the app: no
  test drives the real window. Still a gap: ingest progress, conversion and downloads
  (`activity.window.one-surface`), and filters.
  *Superseded by Ruled 2026-10-19 in part:* the table is no longer the first thing seen; the live block, the background group and History sit above and around it (`activity.window.live-block`, `activity.window.background-group`, `activity.window.history-group`).
- `activity.window.expand` — **[PARTIAL]** (#5415, #5354) a row expands, with a disclosure triangle,
  into its children as `activity.jobs-follow-the-graph` defines them; a failed page shows its
  reason. **Built 2026-10-04:** a run's row opens into its steps and their pages from
  `GET /api/activity/jobs/{id}`; a run the engine has no tree for keeps its row and is asked once
  (`ActivityTableTests` `testActivityWindowExpand_aRunRowOpensIntoItsStepsAndTheirPages`,
  `testActivityWindowExpand_aRunTheEngineHasNoTreeForStillHasItsRowAndIsNotAskedAgain`). Not yet
  seen in the app. Still a gap: branches skipped and remote jobs, which the tree does not carry.
  *Superseded by Ruled 2026-10-19 in part:* for a recipe run the expansion is the live block's list of pages with each page's state (`activity.window.acts-on`).
- `activity.window.working-on` — **[PARTIAL]** (#5415, #5354) a running row says what it is
  working on now (as defined in `activity.jobs-follow-the-graph`) and how long remains.
  **Built 2026-10-04:** a running row's state reads "Running: <step>" (the live run's step, or
  the tree's running node) and its progress "1 of 2, 0s left" at the pace so far
  (`ActivityTableTests` `testActivityWindowWorkingOn_aRunningRowSaysWhatItIsOnAndHowLongRemains`).
  Not yet seen in the app.
- `activity.window.cost` — **[PARTIAL]** (→ #4343, #5415) a row shows what it cost, summed up
  the tree. Built in the engine: each node of `GET /api/activity/jobs/{id}` has `cost_usd`, null
  unless every call under it is priced (`fichero-server/tests/unit/jobs/test_run_tree_rolls_up.py`).
  **Built 2026-10-04** in the window: the Cost column shows it in dollars, "Not priced" when a call
  under it has no price, and nothing when no model was called, never "$0"
  (`ActivityTableTests` `testActivityWindowMeasures_theColumnsCarryTimeCostErrorsAndModelRolledUp`).
  Not yet seen in the app.
- `activity.window.clear-finished` — **[PARTIAL]** (#5016) *Clear Finished…* in the window's toolbar,
  after one confirmation, soft-deletes every ended run (completed, failed, stopped) in every open
  project, the same delete as Delete (`deleteRuns(statuses:)`); runs still going stay. ⌘A then Delete
  already works on the table (`.onDeleteCommand`). Pinned by `ActivityClearFinishedShapeTests`. Not
  yet seen in the app. Left: the first row drawn under the title bar (needs a screen). **Widened (owner 2026-11-13 night,
  #6583):** Clear Finished… covers every ended row, workflow runs AND jobs of their own, through `job.delete` as well
  (`activity-pane.md` `activity.pane.automatic-runs-easy-to-delete`); **renamed Archive Finished… the same night** (the review's
  item 1): archiving hides and keeps, Delete removes (`activity.pane.archive-old-runs`).
- `activity.jobs-added-columns` — **[OK]** (#5814) A library made by an older release reads its jobs without
  error: the columns later releases added to `jobs` (`target`, `detail`, `parent_id`, `run_after`, `watched`,
  `cleared_at`) are applied when the library opens (on the write connection, `Database._apply_added_jobs_columns`) and once per CONNECTION after that, so a connection that came back after an invalidated one, or a
  library opened afresh at the same path, is altered again. Before: once per process per path, so after a reconnect
  every poll of `GET /api/activity/jobs` failed with "column cleared_at not found" (352 times in one log). A column that cannot be added is logged once per library and statement. Only `cleared_at`, the newest, degrades: the
  list still reads (every failed job is shown, none can be marked cleared) instead of raising on every poll. The older
  columns are required: a failure that hits them all (a read-only file, a lock) would stop the job writes too, and a list
  that degraded would hide a library that cannot work.
  Test: `fichero-server/tests/unit/jobs/test_added_columns_survive_a_reconnect_5814.py`. The cause on the owner's
  library is the likeliest of the issue's suspects, not read off that file.
- `activity.window.clear-failed` — **[PARTIAL]** (#5634, ruled 2026-10-09) *Clear Failed* in the
  window's toolbar clears every failed row the window shows, in every open project and this Mac's
  own: failed workflow runs (`workflow_run.delete` with a status filter, soft-deleted as before) and
  failed jobs of their own (a recipe run, a model download, Detect Regions…), which are dismissed:
  kept in the jobs table and the record, never listed again by `GET /api/activity/jobs`, so the
  toolbar's error glyph clears too (the audited `job.clear_failed`, `POST /api/activity/jobs/clear-failed`;
  open question 8, "failed jobs stay until dismissed"). A job retried after it was dismissed is
  listed again. A run deleted while its execution is still in the app's memory does not come back on
  the next reload. The window then says what it cleared ("Cleared 2 failed runs and 3 failed jobs."),
  or that there was nothing to clear, or why it could not. Before (#5634): it deleted only workflow
  runs, so failed jobs stayed forever, a run that failed in this session came back, and a failure
  was silent. The button is enabled while any failed run or failed job is shown. Built
  (2026-10-09): engine `execution/jobs.py` `clear_failed`
  (`fichero-server/tests/unit/jobs/test_clear_failed_5634.py`); app `ActivityStore.clearFailed`
  (`ActivityTableTests` `testActivityWindowClearFailed_*`). Not yet seen in the app; the Swift is
  not compiled by the worker.
- `activity.window.delete-any-row` — **[PARTIAL]** (#6583, owner 2026-11-13) Delete (the context menu, the Delete key, ⌘A then Delete)
  works on EVERY row the window lists, not only on workflow runs: a finished, failed, paused or queued job of its own (a
  recipe run, a download, a try), a kind's row (`waiting:<kind>`, `paused:<kind>`: every job of the kind not running), and a
  run with everything under it. A deleted row is kept in the table and the record (a tree, an audit and a Restart still
  read it) and is never listed again, in any state: the mark is `cleared_at`, the one Clear Failed uses, on the row and
  every row under it; a waiting or paused job deleted is cancelled first ("Deleted by you"), so no lane picks it; a job
  RUNNING now is skipped and the footer says so ("1 run still running — not deleted."), as for runs. Deleted work never
  comes back: not on the next poll, not after a relaunch (`activity.relaunch.only-running-work-resumes`); a Restart on a
  deleted failed row (from its tree) lists it again, as after Clear Failed. Workflow runs keep their soft delete
  (`workflow_run.delete`). Acceptance: a failed recipe run, a paused download, a queued group of thumbnails and a done
  try selected and deleted: all four leave the list and the engine answers their ids as deleted; the paused and queued
  rows read `cancelled` in the table; a relaunch lists none of them; a running run in the same selection is answered as
  skipped and stays. Built (2026-11-13): engine `jobs.delete_jobs`, the audited `job.delete`,
  `POST /api/activity/jobs/delete` (`fichero-server/tests/unit/jobs/test_delete_any_row_6583.py`); the jobs list hides
  cleared rows of every state. App: the window's Delete sends its job rows there and its run rows to the runs delete
  (`ActivityStore.deleteJobs`, `ActivityTableTests` `testActivityWindowDelete_*`). Not yet seen in the app; the Swift
  is not compiled by the worker. Left: the pane's one table (`activity-pane.md`) inherits this through the same store.
  **REDEFINED (review 2026-11-13 night, item 1; `activity-pane.md` `activity.pane.archive-old-runs`):** what this bullet built
  — a mark that hides the row and keeps it — is ARCHIVE; Delete REMOVES the row from every list, Show Archived and Restart lists
  included (the record kept for the audit, `deleted_at`), with Undo in session. The route and `job.delete` keep their names until
  the archive routes land; a deleted row never reappears, not after a relaunch, not in a Restart list (owner, 23:30).
  **Built (2026-11-13 night):** `deleted_at` beside `cleared_at`; Delete marks both, Restart refuses a deleted row, no list shows
  it; Undo through `job.undelete` (`activity.pane.archive-old-runs`, `test_archive_old_runs_6583.py`).
- `activity.window.started-by` — **[PARTIAL]** (#5354) a row says who or what started
  it: a person, the recipe, a schedule, a trigger, an assistant. Built: the engine sends `started_by` on every row and tree node, and the opened run's heading words it (`ActivityDetails.startedByWords`, `ActivityStartedByTests`). Built 2026-11-23 (Swift, not compiled): the window's table Started By cell says the same words (`ActivityPane.startedByLine`); test `fichero/Tests/Unit/general/Models/ActivityStartedByTests.swift` (`ActivityStartedByRowTests`). Stays PARTIAL until that test has run green.
- `activity.window.one-surface` — **[PARTIAL]** (#5354) ingest progress, the conversion
  pill, Settings' download bars and the jobs list are views of the same rows or are retired; no
  surface keeps its own progress list. Manager's ruling 2026-11-23 (manager): Settings' download bars already follow the model's `download-model` job (`ModelDownloads`); the line under a model says what that job says and keeps no count of its own (`fichero/Tests/Unit/general/Models/SettingsModelDownloadLineTests.swift`). Not built: ingest progress and the conversion pill read a job row only after the engine writes one (Step 8.4); a row is never made up in Swift from `ImportService.activeIngest` or `ConversionStatusStore`.
- `activity.window.honest-state` — **[PARTIAL]** (→ #4346, #4384, #5431) a spinner only for a job that is
  running now. The run list's own honesty behaviours are in section I
  (`activity.spinner-reflects-process-liveness`, `activity.stale-runs-settle-across-restarts`).
  A failed load says what failed and clears itself. The refusal that used to stick was a 401
  `bootstrap_mismatch`: the app's first requests after an engine respawn still carry the previous
  token (#5431). The footer names the cause (Fichero Server refused the app's credentials, or could not
  be reached) rather than only a library. A later successful load clears it, and it is retried on
  reconnect. **Built 2026-10-04** for the failed load: `ActivityService.listWorkflowRuns` throws a
  401/403 as a typed `AccessError`; `ActivityStore.runLoadFailureMessage` names the cause, keyed by
  library, so the next good load clears that library's line; the window's reload key carries each
  store's `refreshToken`, which the change stream's reconnect resync bumps
  (`Views/Activity/Window/ActivityMonitorWindow.swift`). Pinned by app tests
  (`fichero/Tests/Unit/general/Models/ActivityStoreRunsTests.swift`
  `testActivityWindowHonestState_aFailedLoadNamesItsCauseAndClearsOnTheNextSuccess`;
  `fichero/Tests/Unit/general/Models/ActivityWindowTimesAndStateTests.swift`
  `ActivityWindowHonestStateTests`) and by the engine test that the respawned engine's 401 names its
  branch (`fichero-server/tests/unit/security/test_auth_refusals_say_why.py`). A refusal that stands is
  logged once, when its footer line starts or changes, not on every tick of the jobs poll
  (`testAStandingJobsPollRefusalIsSaidOnce`, #6588). Still to check: the
  spinner half (#4346, #4384).
- `activity.no-project-label-for-the-always-there-project` — **[PARTIAL]** (#5655) *Built 2026-10-10
  (app), not yet seen:* the always-there project has no name, so a run or job in it carries no
  project label: the sidebar's Activity row draws no project line, the details' subheading leaves the
  project out, and a failed load reads "Couldn't load activity: <cause>", never "from : …"
  (`ActivityRun.projectLabel`, `ActivityStore.projectName`, `ActivityStore.runLoadFailureMessage`;
  the Activity window's rows already drew no empty project, and its group reads This Mac). Pinned by
  `fichero/Tests/Unit/general/Models/ActivityWindowTimesAndStateTests.swift`
  (`noProjectLabelForTheUnnamedProject`, `refusedLoadForTheUnnamedProjectNamesNoProject`).
  *Not pinned: the drawn rows.*
- `activity.window.refusal-names-its-cause` — **[OK]** (#5469) a refused project says why, from
  the engine's typed error body, not a guess: a 403 coded `library_outside_allowed_locations` (the
  roots check) reads "Fichero Server isn't allowed to open the project from where it's saved"; another
  coded refusal reads as the engine wrote it; a 401, or a 403 with no code, reads "Fichero Server refused
  the app's credentials". The jobs poll (`GET /api/activity/jobs`) and the run list feed the same
  footer: `ActivityService.getBackgroundJobs` throws a refusal as a typed `AccessError` like
  `listWorkflowRuns`, and `ActivityStore` keeps one line per library and read (the same cause says
  it once), cleared by that read's next good load. A jobs poll that fails for any other reason (an
  engine restarting) stays quiet and recovers on the next tick. Pinned by
  `fichero/Tests/Unit/general/Models/ActivityStoreRunsTests.swift`
  (`testRunListRootsRefusalSaysTheProjectsLocation`, `testRunListCredentialsRefusalSaysCredentials`,
  `testJobsPollRefusalReachesTheFooterAndClearsOnTheNextGoodPoll`).
- `activity.window.what-it-made` — **[PARTIAL]** (→ #5245) a finished job opens the list of what it made
  and can be taken back (`safety/undo-trash-rollback.md`). Manager's ruling 2026-11-23 (manager): the list only; Take Back is not offered and `entity.take_back_run` is not called. Built (Swift, not compiled): the list is built: a recipe run lists from its summary (`ActivityDetailsSummary`), a workflow run from its artifacts (`GET /api/artifacts/?run_id=`, one read through `ActivityStore.loadRunMade`, read again when its row changes): each artifact's name and type, opening its document, then "and N more" from the engine's count, nothing at 0. Test: `fichero/Tests/Unit/general/Models/ActivityWhatItMadeTests.swift`. Not built: taking a run back waits for `safety/undo-trash-rollback.md` (#5245).
- `activity.document.what-has-been-run` — **[PARTIAL]** (#5434) the reverse of
  `activity.window.what-it-made`: each document has a history of every step that has touched it
  (split, lines, read, names, statements, check). Each entry gives the model, the provider, the
  time (`activity.window.absolute-times`), the cost (null unless priced) and the outcome, as
  recorded when the step ran. One engine read serves two views:
  - the library table's **Done** column, one badge per step that has run with its outcome;
  - the document Inspector's "What has been run" section, newest first.
  The read is batched for the visible rows, never one call per row. It is built from job rows and
  run records, and nothing is stored only for display. Built (2026-10-08): the engine read,
  `GET /api/documents/run-history?ids=…` — for many documents in one call, each document's job rows
  (those named after it in `subject`: its pictures, embeddings, names, line finding and page reads,
  with the model the row recorded, the state, the reason and the job it ran under) and the workflow runs
  recorded on it (model and provider as recorded), newest first, with an absolute UTC time and cost
  null; a document the caller may not read is withheld and counted
  (`fichero-server/tests/unit/api/test_document_run_history.py`). No schema change: the join is on
  `subject`. Built (2026-10-08, app): the document Inspector's Source › Info shows "What has been run",
  newest first, each entry's name, outcome, model and provider, absolute time, reason and cost when
  priced, read through the project's `RunHistoryStore` in one call for many documents, each document's
  key set on its own (`fichero/Tests/Unit/general/Models/RunHistoryStoreTests.swift`; not yet seen in
  the app). Still a gap: the Done column (the library table has no batched per-visible-row read to
  mirror, so it is more than a column), cost for priced runs,
  the provider of a job row (only its model is recorded), and job rows whose subject is not a document
  id (a page read from a file with no document names the file).
- `activity.document.outcome-per-entry` **[GAP]** (#8349) — each entry of "What has been run" shows its outcome: done; failed, with the one-line reason and a way to open the run in Activity; stopped or paused; running. A failed run never reads as done, and "No reading yet" stays true for a page whose runs all failed. Counts ("3 runs") separate done from failed. Owner report 2026-12-21: every Transcribe run on a page had failed (#8348, a model not installed) yet all were listed as having run. Test (to write): test_run_history_shows_each_outcome_and_failed_runs_leave_reading_state_8349: a page with one done and two failed runs shows three entries with the right outcome and reason, and the page's reading state is unchanged.

- `activity.window.measures` — **[PARTIAL]** (#5415) the measures that matter, per run, step and
  page, rolled up the tree, are the table's main columns: **time to run, cost, greenhouse gas, images
  run and steps run**. Built in the engine: each node of `GET /api/activity/jobs/{id}` has `seconds`,
  `cost_usd` (null unless every call under it is priced), `tokens`, `failed`, and pages done and in
  all (`fichero-server/tests/unit/jobs/test_run_tree_rolls_up.py`). **Built 2026-10-04** in the
  window: time, cost, errors, progress (pages done of all) and model are the table's columns, read
  from each node of the tree, a run's model being the models its pages used (`ActivityTableTests`
  `testActivityWindowMeasures_theColumnsCarryTimeCostErrorsAndModelRolledUp`). Not yet seen in the
  app. Still a gap: greenhouse gas (`activity.ghg.estimate-with-its-basis`), and images run and
  steps run as counted measures of their own.
- `activity.ghg.estimate-with-its-basis` — **[PARTIAL]** (#5420) Built: the arithmetic and the roll-up (`execution/ghg.py`, pinned by `fichero-server/tests/unit/jobs/test_ghg_estimate_with_its_basis_5420.py`): power x time x grid intensity, a missing figure is unknown never 0, a roll-up sums the known parts and takes the weakest basis. Still a gap: nothing reads the Mac's power draw, a target's rated hardware or a grid-intensity table into it, and no job row or window shows it. each run, step and page carries its
  greenhouse gas, rolled up the tree: an estimate from the energy it used times the grid intensity
  where that energy was drawn. Energy on this Mac is its power draw over the job's time; on a remote
  target, the target's stated hardware over the job's time. The figure always says its basis
  (measured, estimate or unknown) and is never invented: the same rule as cost and as
  `source.onboard.routes-for-the-volume`. A cloud call whose provider publishes no figure is unknown.
- `activity.window.absolute-times` — **[PARTIAL]** (#5415, #5432) times are absolute everywhere
  (started at a clock time, finished at a clock time, elapsed and remaining as durations); no "just
  now". Every row used to say "just now", even for a run a day old: the engine sends `started_at`
  as aware UTC with microseconds (the store's row mapper attaches the zone, #4347), the app read it
  with a default `ISO8601DateFormatter`, which refuses fractional seconds, and put `Date()` in its
  place; the rows then built relative words by hand.
  The rule: every timestamp the engine returns is UTC with its zone. The app parses it with the
  one engine-date parser. A time that cannot be parsed is shown as no time, never as now.
  **Built 2026-10-04:** `ActivityStore` reads `started_at` with `parseEngineDate` and logs a time it
  cannot read; `ActivityRun.timestamp` and `SelectedActivityRun.timestamp` are optional; the rows
  write the start through `ActivityTimeText.absolute` ("14:32", "Yesterday 09:10", "28 Sep 11:15",
  "Time unknown"), and a live row adds its elapsed time as a timer. Pinned by:
  - an engine contract test
    (`fichero-server/tests/unit/api/test_activity_window_absolute_times.py`
    `test_activity_window_absolute_times__every_run_time_carries_its_zone`): `started_at` and
    `completed_at` from `GET /api/workflow-execution/runs` and `GET .../threads/{id}/run` parse
    with a UTC zone. `GET /api/activity/jobs` carries no time fields today;
  - app tests (`fichero/Tests/Unit/general/Models/ActivityWindowTimesAndStateTests.swift`
    `ActivityWindowAbsoluteTimesTests`): an engine string of today's shape, an hour old, renders
    as its clock time; and `ActivityStoreRunsTests`
    `testActivityWindowAbsoluteTimes_theEngineTimeShapeIsReadNotReplacedByNow`.
  The table (2026-10-04) shows each row's time to run (a live run's as a timer) and a running
  row's remaining time (`activity.window.working-on`). Still a gap: a finish time, which
  `GET /api/activity/jobs/{id}` does not carry.
- `activity.window.grouped-by-project` — **[PARTIAL]** (#5415) the window can group its rows by
  project; the Mac's own work (`activity.global-work-is-the-macs`) is a group of its own.
  **Built 2026-10-04:** a *Group by Project* toolbar switch (kept across launches) puts each open
  library's rows in a section of its own, the global library's titled "This Mac"
  (`ActivityTableTests` `testActivityWindowGroupedByProject_eachLibraryIsAGroupAndTheGlobalOneIsTheMacs`).
  Not yet seen in the app.
  *Superseded by Ruled 2026-10-19 in part:* the Mac's own and background work is the background group, not "This Mac" (`activity.window.background-group`).
- `activity.window.row-shows-lane-state-reason` — **[PARTIAL]** (#5415) every row shows its state,
  its lane and, while it waits, why. Built: rows carry `state` and `reason`, and waiting rows say
  why ("Paused by you", "Waiting for Kraken", "Waiting: memory is tight", "Waiting: you're using
  the Mac"). **Built 2026-10-04** in the window: the State column gives a failed row its reason and
  a waiting row what it waits for (`ActivityTableTests`
  `testActivityWindowRowShowsReason_aFailedRowSaysWhy`,
  `testActivityWindowRowShowsReason_aWaitingJobSaysWhatItWaitsFor`). Not yet seen in the app.
  Still a gap: no row carries its lane (neither the `jobs` table nor `JobTree` nor `BackgroundJob`
  has it, `api/routes/system/activity.py:127-146`).
- `activity.run.says-what-it-reads` — **[PARTIAL]** (#5685) while a recipe run's step reads its pages, the run's
  line names the step by what it does and who does it, and counts its pages, never its step ids or folders:
  "Reading the lines with Kraken: 56 of 87 pages, about 12 min left" (the step's own account's pages and time
  left, the words of Find Regions' line, #5689). A page waiting its turn behind the run's own pages is not
  something the run waits for: the run says nothing of a lane only its own pages hold ("Waiting for the model
  lane: Transcribe (Kraken) is reading" was the run waiting for itself). *Test:*
  `fichero-server/tests/unit/mcp/test_run_says_what_it_reads_5685.py`, through MCP on the real scheduler, caught
  mid-read.
  *Superseded by Ruled 2026-10-19 in part:* the run's line is the live block's count and folder (`activity.window.acts-on`).
- `activity.waiting-says-why` — **[PARTIAL]** (#5606) a waiting row says what it truly waits for
  now, and never has no reason: paused by you, when paused; the lane and what holds it, when the
  lane is full (#5622: it names what the row would still wait for if the person stepped away; rows
  read "you're using the Mac" while two heavy runs were plainly working); the throttle's reason only
  while the throttle gives it now ("Waiting: you're using the Mac" only while the Mac reads as in use, the
  same reading as `machine.in_use`, and never while the mode is *started*); one heavy job at a time
  while memory is busy (`activity.throttle.one-heavy-when-memory-tight`); thumbnails first ("Waiting:
  thumbnails are made first", #5585); the lane is named "Waiting for the model lane: Paleographer
  Review is reading", the holder named by the run it reads for, else by its kind; a reason the job recorded
  itself; else its turn on its lane. The import's "Processing imported pages" row, while none of
  its stages runs, is `waiting` with the same reason. It counts pages, each once: a page with its own text is
  one page, and only a PDF's pages add to the count (#5690: a 92-page project counted 178, each page once when
  queued and again for its embed; `fichero-server/tests/unit/importers/test_imported_pages_counted_once_5690.py`).
  Its NLP drafts are background work at spaCy's one lock: a recipe's Names step a person started waits only for
  the page in hand, and the drafts wait while it waits (#5690: Names sat at 0 of 92 for 15 minutes with no row to
  say why, the drafts taking the unfair lock again page after page; `knowledge.spacy_ner._turn`,
  `fichero-server/tests/unit/importers/test_names_step_not_starved_by_drafts_5690.py`). Before: a throttle scan's words stayed on
  the rows after the Mac went idle (embeds said "you're using the Mac" with `in_use` false while
  a recipe's reading held the lane), and the import's row sat at 100 of 406 with reason null.
  Built: one function decides every waiting row's reason when it is read (`execution/jobs.py`
  `waiting_reason`), used by the jobs list, a run's waiting reason and the import's row. Tested
  through `GET /api/activity/jobs` with the real lanes, a lane held by a real page of a run
  (`fichero-server/tests/unit/jobs/test_waiting_says_why.py`). Not yet seen in the app. The job
  tree (`GET /api/activity/jobs/{id}`) asks the same function for each waiting row it returns
  (`activity.list-and-tree-agree`).
- `activity.list-under-a-second` — **[PARTIAL]** (#8457) the background-jobs list (`GET /api/activity/jobs`) answers in under 1 s at
  p95 with 1,000+ jobs. A caller of a running poll waits at most `single_flight.DEADLINE_S`; after that it gets the last good
  answer with `stale: true`. A run's checkpoint is read through one reader per library, kept for the process, not one per run per
  poll. Built: the deadline and the kept reader; tests `fichero-server/tests/unit/api/test_list_under_a_second_8457.py`
  (1,200 jobs and 50 runs under 1 s; a 5 s query and the second caller's stale answer; one checkpointer over five polls).
  Built (#9437): a poll that took over `single_flight.WARN_MS` is not run again, on `list_background_jobs` only (`single_flight(backoff=True)`), for as long as it took (at most
  `STALE_MAX_AGE_S`); callers get the last good answer with `stale: true`. Test: `fichero-server/tests/unit/core/test_single_flight_backoff_9437.py`.
  NOT built (#9437): a slow run that raises sets no backoff; the DuckDB budget split, idle shrink/close, retry on out-of-memory, the summary-row poll, list projections.
  Not yet done: the slow-poll log of the owner's library has not been read to name any further slow subquery.
- `activity.list-and-tree-agree` — **[PARTIAL]** (#5606) a row has one state and one reason, whichever
  surface reads it: the jobs list (`GET /api/activity/jobs`) and the job tree
  (`GET /api/activity/jobs/{id}`) give every row the same state and reason, decided in one place
  (a waiting row's reason by `waiting_reason`, as `activity.waiting-says-why` says). A recipe run
  (`run-a-recipe`) that the engine's restart interrupted reads the same in both while it waits
  (paused, or for its lane) and after it carries on. Before: after a restart a recipe run's tree
  said "waiting — Interrupted; carries on" while the list gave the same row as running with reason
  null. Built: one function gives a row's state and reason (`execution/jobs.py` `state_and_reason`:
  a waiting row's reason from `waiting_reason`, any other row's as stored); a recipe run's both
  surfaces take it from `_recipe_state` (`api/routes/system/activity.py`: that, and while it runs,
  what its running stage waits for); the tree's other waiting rows from `state_and_reason`. Tested
  through `GET /api/activity/jobs` and the tree with the real recipes lane: a run interrupted by
  the engine's own `resume`, read while paused, as it carries on and while it runs
  (`fichero-server/tests/unit/jobs/test_activity_one_truth_5606.py`). Not yet seen in the app.
- `activity.ended-run-reads-ended` — **[OK]** (#5615) a run that has ended reads ended, in words, on every
  surface, with what it offers. Seen in the MCP review of 2026-10-08: a recipe run failed "Interrupted 3 times; set
  aside" while its Correct stage still said running and its names stage waiting; the list named it
  `run-a-recipe`; the reason gave no cause, time or next step; failed rows stood at 100 % with nothing done; a
  page's `parent_id` looked like an id glued to a label; a page's run history said
  `process_died_recovered_on_library_open`, and a completed Transcribe run recorded provider and model empty.
  Now: a recipe run that has ended leaves no stage waiting or running: each says "not run" and why (the run ended
  before it, or it was stopped when the run ended, with the run's own reason; `recipes/runner.status`). Its row in
  the list is named by its recipe, "Run the recipe: <the recipe's title>", with the pages it runs over as its
  `total` and its furthest stage's pages done as `current` (`runner.name_and_pages`); every kind is named in words
  even when nothing waits, and Restart works then too (`jobs.load_kinds`: the lanes loaded the kinds only when one
  started). A job set aside after its interruptions says what interrupted it (the engine stopped: the app quit, or
  the engine or the Mac stopped), when its last try started and when it was found stopped, and the row offers
  Resume (`offer`, done by `POST /api/activity/jobs/{id}/retry`, which carries it on from where it was;
  `jobs.set_aside_reason`, `jobs.offer_for`). A row's percent is its pages done over its pages, whatever its state:
  a failed run with nothing done is at 0. A page's `parent_id` stays its step's row id, "<run id>:<step name>"
  (every step row is written under that id, and the tree and log find steps by it), and is looked up like any job;
  each row under a run also carries `run_id`, the run's own id. A run's reason recorded on its pages is words ("The
  engine stopped while this run was going …"; an old row's code is read as those words), a page's run history
  gives each recorded run's own outcome (failed, cancelled; before, every one read done), and a run records the
  provider and model it ran with: the run's own choice (a recipe step's model) before the workflow's default
  (`execution/runner._ran_with`). Tested through the routes in
  `fichero-server/tests/unit/recipes/test_ended_run_reads_ended_5615.py`. Not yet seen in the app.
- `activity.popover.summary` — **[PARTIAL]** (#5415) the toolbar popover is a summary, not a list:
  what is running, what is waiting and the main reason why, the last three errors, and the Mac's
  state (memory pressure, heat, battery, in use), read from the engine. CPU and GPU percentages
  join it with `activity.lane.measures-processors`. **Built 2026-10-04:** the popover
  (`Views/Shell/Toolbar/ActivityStatusToolbarItem.swift`, `Views/Activity/ActivityPopoverSummary.swift`)
  says what runs now, how many wait and the main reason, the last three errors with why, whether
  heavy work is held back and why (paused by you, or the throttle's reason a waiting job gives),
  the process CPU, and has Open Activity; all from `GET /api/activity/jobs` through the store the
  window reads (`ActivityTableTests` `testActivityPopoverSummary_saysWhatRunsWhatWaitsAndWhyAndTheLastThreeErrors`,
  `testActivityPopoverSummary_pausedBackgroundWorkIsSaidFirst`,
  `testActivityPopoverSummary_nothingHeldBackWhenNothingWaitsOnTheMac`). Not yet seen in the app.
  Toggle (#7090): the Activity button, beside the engine status button in the same toolbar group (#8343, owner 2026-12-21; it was at the far right), opens the popover on one click and closes it on the next click or Esc
  (`ActivityStatusToolbarItem.popoverAfterClick`, pinned by `ActivityToolbarPopoverClickTests`); a
  click never leaves a second popover up.
  The engine serves the Mac's own state (2026-10-04): `GET /api/activity/jobs` carries `machine`
  (memory pressure normal/warn/critical, thermal state nominal/fair/serious/critical, on battery,
  in use, and `why_wait`, the throttle's current reason heavy work is held back), read through
  the same readings the throttle acts on (`execution/throttle.py` `machine_state`;
  `tests/unit/api/test_activity_machine_state.py`). The popover shows it (2026-10-04): a "This
  Mac" block (memory pressure, heat, on battery or power, in use or not), a reading the engine
  could not take (null) left out, and `why_wait` said as why heavy work is held back ahead of a
  waiting job's reason (`ActivityStore.machine`; `ActivityTableTests`
  `testActivityPopoverSummary_saysThisMacsStateAndHidesAReadingTheEngineCouldNotTake`). Not yet
  seen in the app. Still a gap (#5415): nothing reads the GPU.
  *Superseded by Ruled 2026-10-19 in part:* what the popover shows, and that it reads the window's summary, is `activity.popover.same-summary`.
- `activity.popover.at-most-five` — **[PARTIAL]** (#5635) (owner 2026-11-13) the popover names at most five pieces of work: the
  engine's live blocks first, then the runs in hand, then the background kinds, then the running items, in that order,
  five lines in all; the rest are one line, "N more in Activity", which opens the Activity monitor as Open Activity
  does. Seen 2026-11-13: every local workflow run was listed and the popover filled up. Up next, waiting, held back,
  the Mac's state and the errors (already capped at three) are not work lines and keep their places.
  *Built:* `ActivityPopoverSummary.workShown`, `ActivityPopoverSummary.WorkCap`, the view's cap and its line.
  *Not built:* a look on screen. *Tests:* `Views/Activity/ActivityPopoverWorkCapTests.swift`.
- `activity.popover.mac-state-row` — **[PARTIAL]** (#5635, ruled 2026-10-09) the popover shows this
  Mac's state as one compact row of symbols with short values, not a column of text: memory
  (`memorychip`: OK, High, Critical), heat (`thermometer.medium`: OK, Warm, Hot, Critical), power
  (`battery.50percent` "Battery" or `powerplug` "Power"), the person at the Mac (`person.fill` "In
  use" or `person` "Away") and the app's CPU (`cpu`, "2%"). Each has help text and an accessibility
  label with the full reading (for the CPU, of how many cores' worth). Only a reading that is a
  problem is tinted: memory pressure high or critical, the Mac hot or critical. A reading the engine
  could not take (null) is left out. The recent errors stay, three at most, each one line (its name
  and reason, truncated), the full name and reason in its help. Built (2026-10-09):
  `ActivityPopoverSummary.macReadings` and `ActivityMacStateRow`
  (`Views/Activity/ActivityPopoverSummary.swift`), with a #Preview; `ActivityTableTests`
  `testActivityPopoverSummary_saysThisMacsStateAndHidesAReadingTheEngineCouldNotTake`,
  `testActivityPopoverSummary_aReadingIsTintedOnlyWhenItIsAProblem`. Not yet seen in the app; the
  Swift is not compiled by the worker.

#### The details view (#5561)

**What was there before #5561 (verified 2026-10-06, read-only; replaced by the one view below, the files named here are deleted).** Double-clicking a row in the Activity
table, or pressing its ⓘ button (#5560), opens the Activity Details window
(`ActivityDetailWindow.swift (deleted, #6441: the details are the Inspector's)`), which mounts `ActivityDetailView`
(`Views/Activity/Detail/ActivityDetailView.swift`); the same view is mounted in the Preview pane
of the `.activity` sidebar mode (`ContentView+DetailLayout.swift:285`) and in the compact flow
(`ContentView+Navigation.swift:374`). It is a stats bar and **five sections**: Overview, Console,
Progress, Trace and Log (`ActivityChildType`, `Models/SidebarViewTypes.swift:60-83`). They read
**three different records** of the same run and show the same facts several times over:

| Section | Reads | Repeats |
|---|---|---|
| Stats bar (`ActivityDetailView.swift:136-262`) | the live `WorkflowExecution` if any, else the persisted run (`GET /workflow-execution/threads/{id}/run`), else the row snapshot | status, started, finished, progress bar, "x of y files", current file, error count, controls |
| Overview (`Overview/ActivityOverviewView.swift`, `+Cards.swift`) | the live execution; the activity events (`GET /api/activity?thread_id=`) | status card (status, started, finished again), progress bar and counts again, current file again, a files × steps grid, a timing card, every activity event as a list |
| Console (`ActivityConsoleView.swift`) | the live execution's node states, else the activity events | node states with success counts and errors (the Progress tab's rows again); the current file a third time; the events the Overview already listed |
| Progress (`Progress/ActivityProgressView*.swift`) | the live execution, else seeds one from the persisted run | progress bar and counts a third time; node rows again; "Recent Files". Its historical branch is dead: `progressTimeline` is declared and never assigned (`ActivityProgressView.swift:19`, `+DataLoading.swift:19-30`), so it always falls to "Progress data not available" |
| Trace (`Trace/RunTraceView.swift`) | its own fetch of the persisted run plus the episode ledger | the steps' states, time and cost a second way (per-node `progress_timeline`, not the jobs tree) |
| Log (`ActivityLogView.swift`) | its own fetch of the persisted run; or the live `logLines` | status header with cost and time a fourth time; the log, as one string (copyable) or as streamed lines (not copyable) |

None of the five reads the one record the table reads: the run's job tree
(`GET /api/activity/jobs/{id}`, `ActivityMonitorModel.swift:215-242`). So the table and the window
can disagree: the table's Errors column is the tree's `failed` count, the window's badge is the
live node states' error count or the number of error-level events (`ActivityDetailView.swift:36-42`).

**Why it is unreliable.**

- *It freezes at open.* The window follows a `SelectedActivityRun` whose `status` and `isLive` are
  `let`s copied from the row when it was double-clicked (`SidebarViewTypes.swift:92-94`,
  `ActivityMonitorWindow.swift:271`). `isLive` means "an execution this window started"
  (`ActivityStore.swift:341-361`), so a run started from another window, the CLI or a schedule is
  treated as history: its events are fetched once (`ActivityDetailView.swift:347-389`) and never
  again, because the task is keyed on an id that does not change (`:86`). A live run is the
  opposite: the fetch is skipped (`:348-351`), so Overview and Console are empty until it is
  reopened. The Log tab decides live or done from the same frozen flag (`ActivityLogView.swift:68, 85`).
- *Three transports, none of them the table's.* The table is updated by the jobs poll and the
  change stream (`ActivityStore.swift:132, 456-458`). The window neither polls nor listens to
  either; it opens a per-thread SSE subscription of its own, only when the snapshot said running
  or paused (`ActivityDetailView.swift:334-345`), and otherwise shows what it fetched once.
- *The start time can be now.* Subscribing seeds an execution with `startTime: Date()`
  (`WorkflowExecutionStore.swift:101-115`), and seeding from the persisted run falls back to
  `Date()` when the time does not parse (`:540`); the stats bar prefers the live execution's start
  (`ActivityDetailView.swift:52-60`). This is the "just now" defect of
  `activity.window.absolute-times` (#5432), still alive in the window.
- *Which tab you open first changes what the others show.* The Progress tab seeds the shared
  store (`WorkflowExecutionStore.seedFromPersistedRun`, `:184-196`) with empty node states and
  document progress; the Console and Overview then take the live branch on an execution with no
  content (`ActivityConsoleView.swift:18-21`, `ActivityProgressView.swift:26-29`), which is the
  blank console already patched once.
- *Three cost figures.* The Log header shows the run's `run_usage` with the estimate
  (`ActivityLogView.swift:207-243`), the Trace popover shows per-node timeline cost
  (`RunTraceModel.swift:257-260`), the table shows the jobs tree's `cost_usd`
  (`execution/jobs.py:405-408`); they are summed from different records.
- *Ids where names belong.* Console and Progress rows fall back to `nodeId`
  (`ActivityConsoleView.swift:88`, `+LiveProgress.swift:72`); a page's name is whatever the job's
  `subject` holds (`ActivityMonitorModel.swift:300-309`), not the document's title, which the
  historical Progress view had to look up itself (`+HistoricalProgress.swift:197-212`).
- *It is only ever a run.* Double-clicking a step or a page row opens the run that owns it
  (`ActivityMonitorWindow.swift:130-133, 198-205`); a job of its own (an embedding queue) has no
  details at all (`runRowID` nil). The one shared selection (`ActivityWindowSelectionState.shared`,
  `ActivityViewHelpers.swift:3-21`) resolves its library from the run, else the current library,
  else the global one (`ActivityDetailWindow.swift:12-22`), so a run whose library id is missing is
  read through another library's services.
- *What the engine knows and no view shows:* the run's peak memory, the engine's and the model
  servers' (`RunUsageResponse.engine_peak_memory_bytes`, `model_server_peak_memory_bytes`,
  `api/routes/workflow_execution/threads.py:122-127`, measured since #5537); a waiting row's reason
  with the Mac's numbers (`MachineState`, `activity.py:149-160`); the failed pages under a row with
  each one's reason (`JobTree.failed`, `activity.py:192`).

**The design: one view, one record.** The details of a selected row, whatever its kind (a run, a
step, a page, a job of its own), is one scrolling view with no tabs, read from the row's own node
of the job tree (`GET /api/activity/jobs/{id}`) and one filtered read of its log. Top to bottom:

1. **Heading.** What it is, in words: "Transcribe · 40 pages", "Read a page · f. 103r of
   Diary 1918", "Find lines · page 12 of letter_0417.pdf", "Embedding queue". The project, the
   model it used (or the models under it), who or what started it (`activity.window.started-by`).
   Names, never ids or upload temp names.
2. **State, and why.** One line, the same words as the table's State column: "Running: Entities,
   page 212 of 400"; "Waiting: memory is tight (pressure warn, 1.2 GB free)"; "Paused by you";
   "Failed: the provider refused this page (429)"; "Stopped by you"; "Done". A failed row names
   the cause the engine recorded; a waiting row names the throttle's reason and the Mac's reading
   it rests on.
3. **Progress.** Pages done · failed · left, a bar, and time left at the pace so far; for a row
   with no pages (a single page, a job of its own with no total) the counts are omitted, not
   "0 of 0". Under it, the **failed pages** by name, each with its reason, and the action
   *Read the N pages that failed again* (#5555), which retries only those.
4. **Log.** Every line the engine wrote for this row and the rows under it, filtered to this row
   only, newest last, auto-following while it runs, selectable and copyable as plain text. The
   log is the only part of the view that scrolls on its own.
5. **Resources.** Started at and finished at (absolute, `activity.window.absolute-times`),
   elapsed; tokens and cost as the table shows them (null stays blank, never "$0"); the peak
   memory of the engine and of the model servers during the run, from the run's usage record; a
   figure the engine did not measure is left out.
6. **Actions.** Pause or Resume, Stop, Restart on a failed or stopped row (the row's own job routes,
   `activity.pause.per-job`);
   *Read the N pages that failed again*; *Open the page* on a page row, *Show the pages* on a step
   or run row (the Library selects them); *Show the trace* on a run row, which opens the existing
   `RunTraceSheet` as a sheet; *Show what it made* (`activity.window.what-it-made`). An action
   that does not apply is absent, not disabled.

The view follows the selected row: picking another row changes it; the table's in-place update of
that row (tree re-read on the change stream) is the view's update; it opens no stream and no poll
of its own. It is reached by the ⓘ button and by double-click (#5560), and the same view is the
detail below the table, in the Preview pane and on the compact stack.

**What is deleted.** `ActivityChildType` and the section bar; `ActivityOverviewView` and
`+Cards`; `ActivityConsoleView`; `ActivityProgressView` and its three files, including the dead
timeline branch; `ActivityLogView`'s two-headed live/persisted log; the stats bar's second copy of
status, time, progress and errors; `ActivityViewHelpers.selectedRunStatus` and the
`SelectedActivityRun` snapshot (the selection becomes a job id and its library);
`WorkflowExecutionStore.seedFromPersistedRun` and the detail's subscribe-on-select; the
"Compare Runs…" button (it moves into the trace sheet). `RunTraceView` stays, as a sheet, because
the artifact Inspector opens it too (`RunTraceSheet`, #4319).

**What the engine must carry for it** (today missing from `JobTree`, `activity.py:179-198`,
`execution/jobs.py:360-413`): `started_at` and `finished_at` on every node (only `seconds` is
rolled up now); `working_on`; the page's document id and display name beside `subject`; the
run's peak memory on the run node (it lives only in `run_usage`); `started_by`; a log read by job
id (the run log is one `execution_log` string per run, and activity events are keyed by thread
and node, not by job); a retry action for failed pages.

- `activity.details.what-it-works-on-now` — **[PARTIAL]** (#5623) a running row's details say at a
  glance that it is working: what it works on now (the page and the step: "Embed for search ·
  p12.jpg"), its stages each with its state and counts, the recent lines of its log, and its controls
  (Pause or Resume, Stop) beside the Start / Stop mode control. The import's "Processing imported
  pages" row has a tree like any job (`GET /api/activity/jobs/derivatives`): one child per
  stage (Make thumbnails, Embed for search, Read names), each with its state, why it waits, its pages
  done, failed and in all for the import in hand, and its running and most recent pages under it; its
  log (`GET /api/activity/jobs/derivatives/log`) is those pages' lines (started, done,
  failed and why, waiting and for what), newest last. A kind's counted row (`waiting:<kind>`) reads
  the same way. Before: the row showed a bar, "97 done · 0 failed · 49 left" and "Log: Nothing
  written for this row yet". Built (2026-10-09): `execution/jobs.py` `queue_tree`, tested through
  the routes (`test_start_stop_mode.py`); app: the details' "Working on" line and Stages list from
  the tree (`ActivityTableTests` `testActivityDetailsWhatItWorksOnNow_theImportRowSaysItsPageItsStagesAndOffersItsControls`; its Pause and Stop `testActivityWindowTable_pauseOnTheImportRowGoesToItsIdAndTheJobsReadFollows`). Not yet seen in the app; the Swift is not compiled by the worker.
- `activity.details.one-view` — **[OK]** (#5561) the details of a selected row, whether a run,
  a step, a page or a job of its own, is one scrolling view with no tabs or sections to choose
  between; the Overview, Console, Progress, Trace and Log sections are gone. Built: `Views/Activity/Detail/ActivityDetailsView.swift`; the five sections' files are deleted (pinned: `ActivityWindowSelectionStateTests`). *Test (cited for the guard, 2026-11-18):* `fichero/Tests/Unit/general/Views/Activity/ActivityWindowSelectionStateTests.swift`.
- `activity.details.one-record` — **[OK]** (#5561) everything the view shows is read from the
  row's own node of `GET /api/activity/jobs/{id}` and one filtered log read, never from a live
  `WorkflowExecution`, a persisted `WorkflowRunResponse` and the activity events side by side; the
  Errors, Progress, Cost and Model figures it shows equal the table row's. Built: `ActivityDetails` words the table's own row for the job (pinned: `fichero/Tests/Unit/general/Models/ActivityDetailsTests.swift`).
- `activity.details.heading-names-not-ids` — **[PARTIAL]** (#5561) the heading says what the row is,
  on which file or page by its display name, with which model and started by whom; no thread id,
  node id or upload temp name appears anywhere on the view. Built for runs, steps and pages read by a lane (pinned: `fichero/Tests/Unit/general/Models/ActivityDetailsTests.swift`, `fichero-server/tests/unit/jobs/test_activity_details_5561.py`). Left: a model call a text step makes names no page (its caller passes none; the file being read is known only in `workflows/builder.py`), so its row says its kind, not the page.
- `activity.details.state-says-why` — **[OK]** (#5561) the state line uses the table's State
  column words and adds the reason: a failed row its recorded cause, a waiting row the throttle's
  reason with the Mac reading it rests on, a running row what it is working on now. Built: the State column's words (`ActivityMonitorRow.stateText(phase:…)`), and a waiting row adds the Mac's reading (pinned: `fichero/Tests/Unit/general/Models/ActivityDetailsTests.swift`).
- `activity.details.progress-counts` — **[PARTIAL]** (#5561, #5555; the recipe-row rule changed to counted-once and is unrun until the M4 runs `test_recipe_row_counts_each_page_once_5871.py`) a row with pages shows pages
  done, failed and left with the time left at the pace so far; a row with no pages shows no counts
  rather than "0 of 0". Pinned: `fichero/Tests/Unit/general/Models/ActivityDetailsTests.swift`.
  A recipe run's row counts each page once across its stages (`activity.run.pages-counted-once`, #5959): the least of the workflow stages' pages, 0 while a stage has not started; never the stages added (Fable #13 summed them, 92 of 184);
  `fichero-server/tests/unit/recipes/test_recipe_row_counts_each_page_once_5871.py`.
  A try's row has no child rows (its pages live in a scratch copy that is deleted when it ends), so it keeps the
  pages made and tried on its own detail and the tree reads them (Fable review 2026-10-19 #3, built 2026-10-20);
  `fichero-server/tests/unit/jobs/test_a_try_row_counts_its_pages_2026_10_20.py`.
- `activity.details.failed-pages-by-name` — **[OK]** (#5561, #5555) the failed pages under the
  row are listed by display name, each with its own reason, and *Read the N pages that failed
  again* enqueues only those pages and nothing else. Pinned: `fichero/Tests/Unit/general/Models/ActivityDetailsTests.swift`; the retry is the run's `read-again` (#5555).
- `activity.details.log-filtered-newest-last` — **[OK]** (#5561) the log shows only the lines the
  engine wrote for this row and the rows under it, newest last, following the end while the row
  runs, and copies as plain text with one command. Built: `GET /api/activity/jobs/{id}/log` (pinned: `fichero-server/tests/unit/jobs/test_activity_details_5561.py`, `fichero/Tests/Unit/general/Models/ActivityDetailsTests.swift`).
  *Superseded by Ruled 2026-10-19 in part:* what the log holds is the person's log, with debug lines at a Developer level (`activity.log.persons-log`, `activity.log.developer-level`).
- `activity.details.resources` — **[OK]** (#5561, #5555, #5537) the view shows started at and
  finished at as absolute times, elapsed, tokens and cost as the table does, and the engine's and
  model servers' peak memory during the run; a figure the engine did not measure is omitted, never
  shown as zero or as now. Pinned: `fichero/Tests/Unit/general/Models/ActivityDetailsTests.swift`.
- `activity.details.actions-are-the-rows` — **[OK]** (#5561) Pause, Resume and Stop on the view
  are the same job routes the row's buttons call, and an action that does not apply to this row's
  kind or state is absent. Pinned: `fichero/Tests/Unit/general/Models/ActivityDetailsTests.swift`.
- `activity.details.recipe-run-by-setup-stage` — **[OK]** (#5670; added 2026-11-30 from the milestone mapping) the details of a
  recipe run are laid out by stage, like Set Up, in words without step ids: each stage says its state and what it made,
  and a skipped stage says why in one short sentence. (The Organise stage's own line is `finddocs.review.activity` in
  `source/finding-documents.md`.) Built: `fichero/fichero/Views/Activity/Detail/ActivityDetails+RunStages.swift`
  (`stageCards`), drawn by `fichero/fichero/Views/Activity/Detail/ActivityDetailsStageCards.swift`. Tests:
  `fichero/Tests/Unit/general/Models/ActivityStageCardsTests.swift`, `fichero/Tests/Unit/general/Models/ActivityPopoverRunTests.swift`.
- `activity.details.open-in-the-app` — **[PARTIAL]** (#5561, #5560) a page row offers *Open the page*
  and a step or run row *Show the pages*, which select those documents in the Library window. Built: *Open the page* (`UIVerbs.openNode`) and *Show the pages* (`UIVerbs.selectNodes`); their presence is pinned, the Library's selection after them is not.
- `activity.details.follows-the-row` — **[OK]** (#5561) the view follows the selected row: it
  changes when another row is selected, updates when the table's tree re-read updates that row,
  and opens no stream, poll or fetch of its own beyond the log read. Pinned: `fichero/Tests/Unit/general/Models/ActivityDetailsTests.swift` (a tree re-read on the change stream updates the same selection; no other read).
- `activity.details.one-mount` — **[OK]** (the mount in the Preview pane of the `.activity` mode goes with the mode, `activity.main-window.no-sidebar-mode`, 2026-12-10) (#5561, #5560) the ⓘ button, double-click, the detail
  below the table, the Preview pane of the `.activity` mode and the compact stack all mount this
  one view for the row's job id and library, and a job of its own has details like any run. Built: the details window, the detail below the table, the Preview pane, the compact stack, and the Reader (its log alone); a job of its own has details (pinned: `fichero/Tests/Unit/general/Models/ActivityDetailsTests.swift`, `ActivityTableTests`).
- `activity.details.engine-carries-what-it-shows` — **[OK]** (#5561) every node of
  `GET /api/activity/jobs/{id}` carries `started_at`, `finished_at`, `working_on`, `started_by`,
  the page's document id and display name, and the run node its peak memory; the engine serves a
  log filtered by job id and a retry action for a row's failed pages; the view adds nothing the
  engine does not record. Pinned: `fichero-server/tests/unit/jobs/test_activity_details_5561.py`; the run node's peak memory rides on its `account` (#5537), the retry is `read-again`.

#### C. Pause and start

- `activity.pause.global` — **[PARTIAL]** (#5355) one *Pause Background Work* stops every
  job that started by itself, at its next boundary, and the island says so. Built (2026-10-03):
  `PUT /api/activity/jobs/paused`; while paused the scheduler starts nothing and a waiting job says
  "Paused by you"; `/api/activity/jobs` reports `paused` (`fichero-server/tests/unit/jobs/test_job_queue.py`). The derivative stages
  are held too (`fichero-server/tests/unit/jobs/test_derivatives_on_the_lane.py`). The engine starts no workflow run
  by itself outside the queue (2026-10-08): a recipe run is a `recipes` job, held like any other, and
  the schedule and file-trigger managers are never started (`init_scheduler`, `init_file_watcher`
  have no caller). The Mac control is built: Settings › General › Background Work (`RunAutomaticallySetting`), Project › Activity › Pause Automatic Work (`FocusedAutomaticWorkButtons`) and the Activity pane's Pause All (`ActivityRunControlsBar`), pinned by `fichero/Tests/Unit/general/Models/RunAutomaticallySettingTests.swift` and `fichero/Tests/Unit/general/Views/Activity/Pane/ActivityRunControlsTests.swift`. Still a gap: the island (`StatusIslandToolbarItem` says nothing of a pause).
- `activity.pause.global-survives-relaunch` — **[PARTIAL]** (#5355) a Mac paused at quit is
  paused at launch. Built: the switch is an app setting (`background_work_paused`), read by the
  scheduler before every job (`fichero-server/tests/unit/jobs/test_job_queue.py`). Pinned (2026-10-08): after a
  relaunch the open's resume puts interrupted jobs back to waiting without starting them, and
  `/api/activity/jobs` says `paused` and "Paused by you" until the switch is turned off
  (`test_job_queue.py::TestPause::test_pause_survives_a_relaunch_and_activity_says_so`). Still a gap:
  the click-around leg.
- `activity.pause.per-job` — **[PARTIAL]** (#5356) Pause, Resume and Cancel on any row, applying
  to its children. Built (2026-10-03, 2026-10-04): any row in the `jobs` table can be paused,
  resumed and cancelled (`PUT /api/activity/jobs/{id}/paused`, `POST /api/activity/jobs/{id}/cancel`);
  a run's row reaches the run and its waiting pages and its sub-workflows; a training Job is
  cancelled on Hugging Face (`fichero-server/tests/unit/jobs/test_job_queue.py`, `fichero-server/tests/unit/jobs/test_runs_are_jobs.py`,
  `fichero-server/tests/unit/jobs/test_sub_workflows_are_child_runs.py`). The window's rows carry
  Pause or Resume and Stop through these routes (2026-10-04, `ActivityTableTests`
  `testActivityWindowTable_pauseOnAStepRowSetsThatOneRowsState`; not yet seen in the app); a job of
  its own from the jobs read has them too (2026-10-09, #5621, `activity.pause.per-queue`). Built (2026-10-08): retry, `POST /api/activity/jobs/{id}/retry`
  (`job.retry`): a failed or stopped job goes back to waiting with its attempts cleared and carries on from
  its own checkpoint; refused, with the reason, for work a run hands in (retry the run), a training on
  Hugging Face (start a new one) and work already waiting again. Stop on its row now reaches a running
  check, line check, tie-text, reading at scale and gathering of reasons. Every kind is pinned to the four
  controls (`fichero-server/tests/unit/jobs/test_every_kind_has_its_controls.py`). Built (2026-10-08,
  app): a failed or stopped row in the window, a job of its own too, offers Restart through this route; the
  engine's answer is set on that one row in place, and a refusal is shown in the engine's words
  (`ActivityTableTests` `testActivityWindowTable_retryOnAFailedPageRowSetsThatOneRowsState`,
  `testActivityWindowTable_aRefusedRetrySaysTheEnginesWordsAndChangesNothing`,
  `testActivityWindowTable_aStoppedJobOfItsOwnOffersRetryAndARunningOnePauseAndStop`; not yet seen in the
  app). Still a gap: pausing
  every waiting job of one kind at once; a running reasons A/B cannot be stopped; and kinds keep stop
  routes of their own beside it (`activity.pause.one-start-stop`).
- `activity.mode.start-stop` — **[PARTIAL]** (#5621, ruled 2026-10-09) one control says how
  background work runs on this Mac, in one of three modes: **automatic** (the throttle holds heavy
  work while the person uses the Mac or it is on battery, and lets it go the moment that clears),
  **started** (*Start*: those two holds are lifted for all waiting work until the control is pressed
  again; memory and heat still hold), and **paused** (*Stop*: Pause Background Work, nothing that
  runs by itself starts and running work stops at its next boundary). The mode is an app setting, so
  it survives relaunch like the pause. One audited, undoable action (`background.mode`,
  `PUT /api/activity/jobs/mode`) behind the main window's toolbar button and the Activity window's
  toolbar; `GET /api/activity/jobs` reports `mode`, and `machine.why_wait` is null while started
  unless memory or heat holds. The control's menu is an inline choice with the current mode ticked:
  *Run Now* (started), *Run Automatically* (automatic), *Pause All* (paused); a click on the button
  itself runs now from automatic and goes back to automatic otherwise. The toolbar button is an icon
  only, its words in its help and accessibility label (`Background work: <state>`): *Running* (play
  filled, work runs now), *Idle* (play outline, nothing runs), *Waiting* (orange hourglass:
  automatic or run now, and the throttle holds waiting work now, with why in its help), *Paused*
  (pause). The mode the button shows is the one the engine last answered: a jobs read that began
  before a mode was set is older than the engine's answer to it and never puts the old mode back
  (`ActivityStore.refreshBackgroundJobs`; #5621, where after Stop the button kept saying running).
  The Activity window's button reads a project's store that polls the jobs read, so it follows a
  change made elsewhere. Built (2026-10-09): engine (`execution/jobs.py` `set_mode`, `execution/throttle.py`
  `why_wait`), tested through the route with the real lanes (`fichero-server/tests/unit/jobs/test_start_stop_mode.py`);
  app: `ActivityModeButton` in the main toolbar and the Activity window, driven by
  `ActivityStore.setBackgroundMode` (`ActivityTableTests` `testActivityMode_*`, and
  `testActivityMode_aJobsReadBegunBeforePauseAllDoesNotPutTheOldModeBack` for the stale read). Not yet seen in the app; the Swift is not compiled by the worker.
- `activity.throttle.recheck-when-it-clears` — **[PARTIAL]** (#5621) work held for battery, for the
  person at the Mac, or for memory or heat starts by itself once the hold clears, with no new work
  queued and nothing pressed: the model lane looks again every few seconds while it holds work, and
  the battery reading is trusted for at most 10 s. Tested (`test_start_stop_mode.py`
  `test_work_held_for_battery_starts_when_power_returns`). Not yet seen in the app.
- `activity.pause.per-queue` — **[PARTIAL]** (#5621) a row that stands for many jobs (the import's
  "Processing imported pages", or one kind's waiting jobs counted on one row) has Pause, Resume and
  Stop like any other row: they apply to every job it stands for that has not started (running ones
  finish their item). Paused jobs are counted on one row per kind too, so pausing 137 pages does not
  list 137 rows. Built (2026-10-09): `pause_job` / `cancel_job` take the row's id
  (`derivatives`, the import's row in the project the request names; `waiting:<kind>`, `paused:<kind>`), through `job.pause` / `job.cancel`
  (`test_start_stop_mode.py`). The cheap snapshot (#5843) once listed no `paused:<kind>` row for an ordinary kind; pinned by `test_the_import_row_pauses_resumes_and_stops_its_stages` (`test_start_stop_mode.py`) and `test_the_real_snapshot_sql_runs_on_duckdb_with_watched_and_person_started_jobs` (`test_poll_pile_up_5843.py`). Not yet seen in the app.
- `activity.pause.cancel-long-call` — **[OK]** (→ #4402) cancel is checked at every per-item
  boundary (`execution/cancellation.py`, `builder.py`), and a Stop no longer waits for a single long call
  (2026-10-28); Pause still lets a page in flight finish (`activity.stop.pause-in-fan-out-keeps-mid-read-pages`).
  Owned by `activity.run.stop-reaches-in-flight-calls`; this line points there. *Test (cited for the guard, 2026-11-18):* `fichero-server/tests/unit/jobs/test_stop_ends_a_running_call_5392.py`.
- `activity.pause.controls-are-actions` — **[PARTIAL]** (#5356) pause, resume, cancel
  and retry are audited actions, reachable from the window, MCP and the command line. Built: the
  global pause is the audited, undoable action `background.pause` (`fichero-server/tests/unit/jobs/test_job_queue.py`); per job, `job.pause`
  (undoable) and `job.cancel`; MCP tools `fichero_jobs`, `fichero_pause_background_work`,
  `fichero_job_pause`, `fichero_job_cancel` (`fichero-mcp/tests/test_mcp_server.py`); retry is the
  action `job.retry` (2026-10-08), reachable from MCP and the command line through the tools generated
  from its route, and from the window's Restart on a failed or stopped row (2026-10-08).
- `activity.pause.one-start-stop` — **[PARTIAL]** (#5356) every kind of job is started, paused,
  resumed, cancelled and retried through one pair of routes and actions (`/api/activity/jobs/{id}/…`,
  `job.pause`, `job.cancel`); a kind's own routes are callers of it or are retired. Built: pause and
  cancel on every row (`fichero-server/tests/unit/jobs/test_job_queue.py`, `fichero-server/tests/unit/jobs/test_runs_are_jobs.py`). Still a gap: runs keep their
  own pause and stop routes (`/api/workflow-execution/…`), training its own cancel
  (`/api/training/jobs/{id}/cancel`), gathering reasons its own (`/api/training/reasons/{id}/cancel`),
  batches their own (`/api/batches/{id}/pause|cancel`), each beside the job route; and there is no
  start on it (retry is, 2026-10-08).

#### D. Throttling

- `activity.throttle.background-qos` — **[PARTIAL]** (#5358) background work runs at background
  QoS on the efficiency cores, and heavy local work at utility QoS bounded by its lane. Built: every
  job kind declares its QoS (background by default, `execution/jobs.py` `Kind.qos`); the derivative
  stages, the correction re-embed, the task kinds and synced-folder work are background; Kraken
  pages, local-model pages and training are utility, bounded by the local-model lane; a job a
  person waits on runs at utility (`activity.throttle.watched-first`). Still a gap: workflow runs
  started by themselves (schedules, triggers) are held by nothing of their own beyond the lanes
  their model calls take (→ #4740).
- `activity.throttle.lanes` — **[PARTIAL]** (#5358) jobs run in lanes by resource with bounded
  concurrency, and a waiting job says what it is waiting for. Built: the local-model lane (one heavy
  model at a time), images (two), network (four, with a share per provider), database (one),
  remote, and recipes (`execution/jobs.py` `LANES`); a waiting job says why ("Waiting for Kraken",
  "Paused by you", the throttle's reasons) (`fichero-server/tests/unit/jobs/test_job_queue.py`, `fichero-server/tests/unit/jobs/test_provider_share.py`).
  Still a gap: the row does not show its lane (`activity.window.row-shows-lane-state-reason`), and
  the scheduler behaviours are pinned below the public surface (see "Pinning").
- `activity.lane.load-once` — **[PARTIAL]** (#5358, #5370) a heavy model is loaded once and kept resident
  while work for it remains, fed in batches; it is never reloaded per page or per call. Built for
  Kraken: its line finder and reader stay resident (`llm/kraken_runtime.py` `_resident`), and the
  lane runs a folder's pages for one reader together (`fichero-server/tests/unit/jobs/test_kraken_on_the_lane.py`). Still a gap: batching, and
  the other runtimes.
- `activity.lane.kraken-stays-while-a-run-has-pages` — **[OK]** (#6178; `fichero-server/tests/unit/llm/test_kraken_stays_resident_while_a_run_has_pages_6178.py`) the idle release (120 s without a page) never lets go of Kraken's reader while a Kraken run still has pages in flight or waiting at its gate: a slow page is not an idle spell; the timer looks again later. Ann's engine reloaded Kraken 23 times in a day.
- `activity.file-time-is-the-files-own` — **[OK]** (#6178; `fichero-server/tests/unit/activity/test_file_time_is_per_file.py`) a file's time in the log and the run record counts from when it got its slot (the `file_running` event, sent inside the concurrency slot), not from when the fan-out started: every file of a fan-out starts at once, so the old time was the run's cumulative one (6,541,168 ms for "one file"). A file with no slot event falls back to its start.
- `activity.lane.group-by-model` — **[PARTIAL]** (#5358) the local ML lane runs ready work grouped by the model it
  needs, switching models only between groups and unloading the old one only when the next does not fit beside it (`activity.lane.one-model-at-a-time`, the later ruling; Apple and spaCy never evict). Built: queued jobs
  for the model last used run before any other model's (`fichero-server/tests/unit/jobs/test_job_queue.py`), Kraken pages
  included, named by reader (`kraken:<reader id>`); leaving Kraken for another heavy model frees
  Kraken's resident models first; the embedder is never "the loaded model" but is never loaded beside Kraken either: a Kraken load frees an idle embedder
  and waits while an embed holds it, and an embed's load frees Kraken's resident models and waits while a page runs; a
  background job for another heavy model waits for 20 s of quiet on the loaded one, so bursts do
  not swap models page by page, while work a person waits for switches at once
  (`fichero-server/tests/unit/jobs/test_kraken_on_the_lane.py`). The quiet spell is not the only hold (#5846,
  `fichero-server/tests/unit/jobs/test_model_lane_affinity_5846.py`): while Kraken is loaded and a Kraken page
  waits in any open project, or a run has one at the page gate, no other heavy model takes the lane, so Kraken loads
  once for a run. Over a whole Kraken run that means the embeds for search (an import's, or one a person starts
  without waiting on it) wait for the run's pages; they go ahead 5 minutes after Kraken last ran, so queued Kraken
  work that cannot run never holds them for good. Work a person waits for, and a try a step hands in, switch at
  once. Every model load and unload is one engine log line, `model-lane: load …` or `model-lane: unload … (why)`,
  so reloads can be counted. Pages read by a model served on this Mac hold the same lane
  (`fichero-server/tests/unit/jobs/test_local_model_pages_on_the_lane.py`). Still a gap: stopping a local model server on a switch (its restart costs
  30-300 s). A text model served on this Mac holds the lane like a page, called in a run
  (`fichero-server/tests/unit/jobs/test_text_calls_on_the_lane.py`) or by chat (`fichero-server/tests/unit/jobs/test_chat_on_the_lane.py`).
- `activity.lane.model-order` — **[PARTIAL]** (#5939, #5963, owner efficiency ruling 2026-10-20) on the MODEL lane (`local-ml`) the order is Kraken's block first, then the served language model (MLX); spaCy and the embedder run on the embed lane, which is already held behind reading, so they are not ordered against the model lane's groups. A later model waits while Kraken work keeps arriving (the loaded-work hold, `LOADED_WORK_HOLD_SECONDS`, and the quiet spell). The loaded model still goes first of all, and work a person waits for goes before every group. Built (unrun): `jobs.MODEL_ORDER`, `_model_rank` (across libraries) and `_model_rank_sql` (inside one library's pick); the spaCy and embedder ranks only break a tie if they are ever put on the model lane. Not built: the same order within one batch's pages is `_run_batch`'s step-major question (#5939, the owner's). Tests (unrun, M4): `fichero-server/tests/unit/jobs/test_model_order_5939.py`.
- `activity.lane.co-run-only-if-it-fits` — **[PARTIAL]** (#5358) two heavy models run at once only when their
  measured resident sizes fit this Mac's memory with headroom; on an 8 GB Mac, never. Built: never,
  for now: queued heavy jobs run one at a time and wait while a Kraken page holds Kraken's lock
  (`fichero-server/tests/unit/jobs/test_job_queue.py`); a workflow's Kraken pages are on the same lane, and a vision
  model reading Kraken's lines waits on the network off it (`fichero-server/tests/unit/jobs/test_kraken_on_the_lane.py`). Still a gap:
  measuring, and co-running when both fit. One model is not two (#5654): several reads of the one model the
  engine's model server has loaded run at once, as many as `compute.memory.reads-follow-memory` allows, and
  nothing else runs beside them (`fichero-server/tests/unit/jobs/test_model_lane_reads_what_the_plan_says_5654.py`).
- `activity.lane.embed-off-the-heavy-lane` — **[OK]** (speed review 2026-10-19, #5847) the search embedder is a child
  process, so its jobs (Embed for search and the like) run on a lane of their own, "the small-model lane" (`embed`, one
  at a time), not on the model lane (`local-ml`). An embed beside a Kraken page neither waits for the model lane nor
  unloads Kraken's models, so a step followed by an embed keeps Kraken resident and the next step does not reload the line
  finder and the reader. Only battery, memory and heat hold the lane, as they hold the model lane; a build or the person
  using the Mac slows its jobs and never holds them (`activity.throttle.use-means-slower`), and they stay background work. Pinned by
  `fichero-server/tests/unit/jobs/test_embed_off_the_reading_lane.py` (a step followed by an embed keeps Kraken resident;
  an embed runs beside a Kraken page; the real embed kinds are on the embed lane and stay background). Ruled
  2026-10-27 (decision 3 of the run-system review): the embedder stays here, on its own lane; the ask to put it
  through the model lane (#6176) is closed as superseded by this line.
- `activity.lane.each-unit-its-own-lane` — **[PARTIAL]** (#5863) (speed round 2, `briefs/bugs-vision-alongside-2026-10-19.md`) each compute unit has its
  own lane and they run at once: Kraken on the CPU, Apple Vision on the Neural Engine, MLX on the GPU, hosted readers on the
  network. Apple Vision runs beside Kraken: an Apple page takes no model-lane job, does not count as a "local page in flight"
  against Kraken's memory fan-out (`kraken_runtime.page_fan_out`), and never waits for a Kraken page; its own gate
  (`vision_base._APPLE_VISION_GATE`, at most 2, one when memory is short) bounds it. Already true, pinned by reading the code:
  the Vision bundle and its locales load once per engine at startup, off the loop (`warm_supported_locales`), and one
  `VNRecognizeTextRequest` per page carries the lines and the words (a per-line Apple read is a different feature, and gap
  escalation adds a request only for a band Vision missed)
  Hosted part **[OK]**: a hosted model's call never waits for a local page: `llm.model_call_slot` puts it on the network lane (4 wide), not the model lane (`fichero-server/tests/unit/jobs/test_hosted_page_beside_local_5863.py`, unrun). NOT done, the owner's call: Kraken (CPU) beside MLX (GPU) bends the one-model-at-a-time ruling. Limit: the lane picks in order, so a hosted page behind a waiting local page is not reached until that one starts
  (`fichero-server/tests/unit/workflows/test_apple_vision_runs_beside_kraken.py`; the job lane already runs a Vision page beside a Kraken page, `tests/unit/jobs/test_one_model_at_a_time_on_the_lane.py`).
  Built 2026-11-27, #7105. The Vision locale load runs in the warm-up after the app is ready and idle (`_warm_workflow_stack`), not before the lifespan yields.
- `activity.lane.same-model-pages-together` — **[PARTIAL]** (#5846) (speed round 2 (b); r1's measurement: two Kraken pages at once with five
  threads each took 6.3 s a page against 9.7-10.2 s one after the other) built in two halves, merged together; not yet run on the
  M4. The lane: `_Lane.may_start` admits a second page of the SAME model on the model lane when a person started its run
  (`person_waits_on`) and `kraken_runtime.pages_at_once(True)` (fast priority, cores, memory for both) says two; never while
  memory is busy (`one-heavy-when-memory-tight` stands); a third page waits, a different model waits, background stays at one
  (`fichero-server/tests/unit/jobs/test_same_model_pages_together.py`, work faked). The page waiting on that cap says so in words, "Waiting: two pages of this model are already reading", with the real count (`jobs.pages_at_cap_reason`, the existing reason field; the same test file). The bench that turns this [PARTIAL] into [OK]: `fichero-server/scripts/bench_same_model_pages.py` (1 against 2 pages at once through the real lane and gate; M4, owed). The gate (r1, `source.read.two-pages-at-once`):
  `kraken_runtime._INFERENCE_LOCK` is a page gate that lets `pages_at_once` pages read together and, taken whole
  (`_release_kraken`, `local_inference.release_idle_engine_models`), waits for them all. `locked()` is true while ANY page reads, so
  a queued page's "is a page outside the queue reading" check is `_kraken_busy(queued)`, which does not count the lane's own other
  Kraken pages (same test file).
- `activity.engine.first-request-logged` — **[OK]** (#5868; green on the Pro, single file, 2026-10-21, r1-steps-c15: `fichero-server/tests/unit/api/test_first_request_logged_5868.py::test_each_transport_is_named_once_and_only_by_name`) the engine logs `first request on <uds|https|http> after start` once per transport per engine life (`transport_diagnostics.note_first_request`, called by one middleware in `api/main.py`): the transport's name only, no path, address, header or token, so a repro can tell requests that never arrived from ones that arrived and failed. Uvicorn gives a Unix socket a `(path, None)` server and a TCP listener a port; the scheme names https against plain http (`fichero-server/tests/unit/api/test_first_request_logged_5868.py`, unrun).
- `activity.stream-reconnects-after-a-sharing-switch` — **[PARTIAL]** (#5912; release bar #5910 item 7; Swift, built, unrun until a Pro build; tests `fichero/Tests/Unit/general/Models/ActivityStreamRecoveryTests.swift`) after Sharing or Multi-user is switched and the engine restarts (#5909), Activity's live stream comes back by itself and the person relaunches nothing. Today's jobs read already says so and re-reads (`activity.reconnects-after-engine-restart`); the live stream (`/api/activity/stream`) now does the same: each failed attempt re-resolves the endpoint (the engine may now be dialled another way, as for the jobs read), the first successful connect after a drop reads the run list again (events sent while it was away are not replayed, so the list is read, not assumed), and while it is down Activity's pill says "Reconnecting to Fichero Server…" with a "Reconnect now" button beside it (`ActivityStore.livePillMessage`: only while the stream retries by itself; a refused stream and every other screen's pill keep "Live updates paused"). Re-reading the endpoint is a no-op unless it changed (`FicheroClient.reconfigure` returns early when URL and mode are the same), and the run-list re-read patches rows in place (`patchRun`), never a wholesale replace. A clean server-side rotation is not a drop and re-reads nothing. A 403 is still terminal (`activity.window.honest-state`). *Not built: the two-engine test that switches Sharing mid-run and sees the run's next event arrive (#5911's harness); the owner's live try.*
- `activity.reconnects-after-engine-restart` — **[PARTIAL]** (#5868) (owner, 2026-10-19 20:14, P1: Activity could not load after Sharing was
  turned on; `briefs/activity-after-sharing-restart-2026-10-19.md`) after the engine restarts, Activity loads again without the
  person doing anything: a jobs read that finds the engine not there (a `URLError`, or the socket layer's `NIOCore.IOError`,
  "error 1") says so in the footer in words ("Couldn't load activity: Fichero Server could not be reached"), never the raw socket
  text; reads again after 2, 4, 8, 16, then every 30 s; and when one answers, the footer line clears and the run list is
  read again (`ActivityStore.jobsPollFailed` / `jobsPollSucceeded`, the window reloads on `refreshToken`); and each failed read re-resolves the endpoint (`FicheroClient.reconfigure(baseURL:transportMode:)` from `EngineConfig`: a changed socket path, or a move between the socket and the https listener, gets a new transport and pool instead of redialling the first connect's) (`fichero/fichero-api-client/Tests/FicheroAPIClientTests/TransportModeTests.swift`)
  (`fichero/Tests/Unit/general/Models/ActivityReconnectTests.swift`; needs compile). NOT shown to be the cause: why the
  requests never reached the engine at all (the log has none after the restart); this makes the app keep trying and say so, it does
  not explain an `EPERM` on a stale or sandboxed dial. The live stream treats a 403 as terminal only on the third in a row with no connect between (the first answer after a restart can be a 403 while the session re-forms), and every start or revival after a grant begins that count again (`ActivityStreamService.noteDenial` / `resetDenials`, `ActivityStreamRecoveryTests`). Its engine-side log has its own entry, `activity.engine.first-request-logged`. Open: should turning Sharing on restart the engine (its graceful shutdown
  timed out and cancelled work in flight)? That is the owner's call. WHY THE ENDPOINT WAS STALE (read from the code, 2026-10-19; NOT reproduced): the two paths that rebind the clients when the host
  changes, `AppState.reconfigureGeneratedClientsForCurrentHost` and `LibraryManager`'s `reconfigureBackendHost`, passed only the
  base URL (`reconfigure(baseURL:)`), which returns early when the URL is unchanged and never rebuilds the transport. A change in HOW
  the engine is dialled (its socket path, or the socket against its https listener, as turning Sharing on does) was therefore
  never applied to the clients built at the first connect; Activity kept the old one while a store built afterwards got the new
  one. Fixed: every host-change rebind now passes `EngineConfig.transportMode` too (AppState, LibraryManager, KnownLibraryRegistryStore, AppleScriptSupport, IntegrationsService, ModelComparisonService, LooveCoverageService), and the host-only `reconfigure(baseURL:)` is DELETED from `FicheroClient` and `APIClient`, so a new rebind that forgets the mode does not compile; pinned by the `transportMode == EngineConfig.transportMode` expectations in `ServiceHostReconfigurationTests`. Not proven: that this is the EPERM (macOS answers a refused
  sandbox connect with EPERM, and the engine log showed the same socket path), which needs the M4 repro: turn Sharing on with
  Activity open, then read the app log for `endpoint re-resolved … (was …)`, which now names the old and the new mode.
  Stale rows (Fable #10, built and tested): the store flags its rows stale only after three failed reads in a row (`ActivityStore.rowsAreStale`, pinned by `fichero/Tests/Unit/general/Models/ActivityReconnectTests.swift`, `rowsAreStaleOnlyAfterThreeFailedReadsInARow`), and the window greys its background rows while they are stale (`fichero/fichero/Views/Activity/ActivityViewHelpers.swift`, not pinned by a test (a view modifier): a look on the Pro with the engine stopped is the check).

- `activity.read.page-read-once` — **[PARTIAL]** (#5846) (owner, 2026-10-19 20:29, `briefs/kraken-slow-respawn-2026-10-19.md`) a page is read ONCE. A
  GET never runs a model: `GET /api/segments/document/{id}/text` (`document_text`) only derives the text from the passes the page
  already has, so opening a page's text while a run reads it starts no recognise (`fichero-server/tests/unit/api/test_document_text_never_reads.py`).
  The 20:24 dumps show ONE recognise (the lane's job, `jobs._work` -> `recognize_to_geometry`; the second `recognize_to_geometry`
  frames are the same job's waiting thread), and the request thread in `working_pass` only deriving text; what held the loop
  8-10 s was the route being `async def` and running that derivation (library DB queries, the library lock behind the lane's
  writes) ON the event loop; it runs on a worker thread now, one derivation at a time, and callers asking for the same page's text at once share one (`single_flight`): three GETs beside a Kraken read starved the GIL (blla is mostly single-threaded; r1's profile). Same test file, with the loop's longest stall measured beside the call. NOT built: the owner's "the view shows the page as
  waiting or reading in that run, and a page nothing covers queues one de-duplicated job on the model lane". The text view has no
  such state today (a page with no pass answers an empty text); it needs the product shape first.
- `activity.read.get-runs-no-model` — **[PARTIAL]** (#5843) (manager ruling, 2026-10-19) a GET never runs a model, at any depth: it never starts a
  read, an embedding or any derivation that loads one. It returns what is stored, or says it isn't ready (503, in words). Two
  guards. The scan: it fails when a GET handler's own body calls a model entry point (`recognize_*`, `segment_to_geometry`,
  `apple_vision_ocr*`, `_embed_text*`, `get_embedder`, `run_on_lane`, a model's `.encode(`)
  (`fichero-server/tests/unit/api/test_no_model_work_in_gets.py`). The runtime guard, for what two calls down the scan cannot
  see: a middleware marks every GET/HEAD request (`core/no_model_in_get.py`, a `ContextVar` that threads started with
  `asyncio.to_thread` or the threadpool inherit), and `kraken_runtime._kraken_call`, the embedder (`_embed_text`, `_embed_texts`)
  and `jobs.run_on_lane` / `run_on_lane_blocking` raise `ModelWorkInGet` there, answered 503 with the words
  (`fichero-server/tests/unit/api/test_no_model_work_in_gets_at_any_depth.py`). Built: `GET /api/claims/{id}/similar` reads the
  claim's stored vector. The mark ends when the response's last byte is sent, so a `BackgroundTasks` function or a task the GET left running runs free after it (work awaited inside the request, `asyncio.to_thread` included, is the GET). LIMITS: a thread started with `run_in_executor` or `threading.Thread` does not inherit the mark (the
  scan and review cover those); Apple Vision and the MLX servers are not guarded yet; the bench (GETs firing during a read, on
  the M4, `briefs/tester-gets-bench-2026-10-19.md`) is pending. What the request awaits (its tasks, a `single_flight` flight, a `gather` branch, `asyncio.to_thread`) keeps the mark; the three
  fire-and-forget sites (the auto-embed `create_task`, the activity tracker's recovery, `on_background_loop` at a library open)
  are spawned with a fresh context (`spawn_free`) and run their model call. Pinned by
  `test_what_the_request_awaits_keeps_the_mark_and_the_known_spawn_sites_run_free` and
  `test_on_background_loop_is_spawned_free`.
- `activity.read.get-embeds-its-own-query` — **[OK]** (#5899) (manager ruling on review 361, 2026-10-19) a GET may embed its OWN
  query text, one short vector, and nothing else: `GET /api/kg/claim-search?q=`, `GET /api/kg/entities/semantic?q=` (and
  `/api/search`) answer with a query embedding. The embed is bounded (`QUERY_EMBED_SECONDS`, 5 s): if the embedder is busy
  or cold past the bound the GET answers 503 in words ("The search model is busy …, try again"), never hangs; the late embed
  finishes on its own thread and the next GET finds the model loaded. It never unloads a heavy model; when Kraken is loaded the embedder is not
  loaded beside it, so a search during a Kraken run answers the 503 "the search model is busy". A passage embed (`role="passage"`, the batch
  `_embed_texts`) stays refused. Pinned by `fichero-server/tests/unit/api/test_get_embeds_its_own_query.py` (a answers,
  b busy answers in words within the bound, c the loaded heavy model is still loaded). Built 2026-11-28: the file ran on the worker Mac: 9 passed (a `test_a_get_answers_claims_and_entities_with_a_query_embedding`, b `test_with_the_embedder_busy_past_the_bound_the_get_answers_in_words_within_it`, c `test_the_loaded_heavy_model_is_untouched_by_a_get_that_embeds`).
- `activity.read.get-keeps-kraken-and-lane-refused` — **[OK]** Kraken, recognise and `run_on_lane` stay refused in every GET
  (`fichero-server/tests/unit/api/test_no_model_work_in_gets_at_any_depth.py`: a GET reaching Kraken through a helper thread, `::test_a_get_recognising_lines_is_refused_too` for recognising lines, the embedder and the lane refuse inside a GET and not outside).
- `activity.read.claims-backfill-is-a-lane-job` — **[OK]** (#5899) a GET never embeds the claims that lack a vector. It
  searches the vectors that exist, says how many claims are not embedded yet (`not_embedded` on the response, absent when
  none), and queues ONE background job (kind `embed-knowledge`, subject `claims` or `entities`, the embed lane, so the throttle applies); a second GET while
  that job waits or runs queues nothing. An auto-embed that finds no event loop inside a GET (a `to_thread`) queues the same job for the
  kind it was asked to embed (claims or entities), so no vectors are lost. Pinned by `test_a_get_with_unembedded_claims_queues_the_backfill_once` and `test_auto_embed_with_no_loop_inside_a_get_queues_the_backfill_instead_of_losing_the_vectors` (claims and entities). NOTE:
  no GET embedded claims before this (the reindex action is a POST), so this is the count and the queue, not a move. Built 2026-11-28: both named tests ran on the worker Mac in `fichero-server/tests/unit/api/test_get_embeds_its_own_query.py` (9 passed).
- `activity.engine.warm-up-failures-are-said` — **[PARTIAL]** (#4420, the swallowed-exception seam; written 2026-10-20, unrun) a start-up warm-up that fails (the Keychain's API keys, Vision's locales) leaves its lookups to read on demand, and says so: `GET /api/health` carries it in its free-form `dependencies` map (`provider_keys`, `vision_locales`: `failed: <ExceptionClass>`, never its text, since health is unauthenticated; absent when fine), kept by `startup_warnings.note`, so a skipped warm-up is distinguishable from one that never ran and no only-log handler is added to the seam's baseline (`tests/unit/api/test_warm_up_failures_reach_health_4420.py`). No schema change (the About box reads `dependencies` by its own keys and ignores these). Owed: the app showing a failed warm-up;.
- `activity.engine.restart-says-why` — **[PARTIAL]** (#5843) (overnight P1, 2026-10-19) when the app restarts its engine because its
  health checks went unanswered, the connection detail says why in words: how many seconds were missed, and that an import was
  running, then "Reconnecting…" (`AppState.restartSentence`, `ConnectionPresentation.lastRestartReason`, cleared when the
  engine answers). Pinned by `fichero/Tests/Unit/general/App/EngineRestartSaysWhyTests.swift` (needs compile). LIMIT: it says
  the engine did not answer, not what held the loop (the engine log's `loop_lag` dump names that). Engine half (#5843): the
  watchdog thread writes the last stall (`<N>s`, `module:function` only: no paths, arguments or locals) atomically to
  `previous_stall.json` under `$FICHERO_BASE_PATH`, never on the event loop; the NEXT engine reads it once at start, reports
  `GET /api/health` `dependencies['previous_stall']` = `'<N>s in <module:function>'` and deletes the file, so it shows for one
  engine life only. While the hold lasts the record is rewritten every 2 s (seconds and the frame the loop is in now). Only a stall the engine DIED in survives: the watcher deletes the file when the loop answers again and on a clean stop. A corrupt, path-bearing or missing file is ignored (logged). Pinned by
  `fichero-server/tests/unit/api/test_previous_stall_in_health_5843.py` (unrun). App half built, needs compile (Swift, HELD): `AppState.restartSentence(previousStall:)` appends "The last time it got stuck was <N>s in <module:function>." and the health read keeps `dependencies['previous_stall']` (the generated client's existing map, no regen) in `ConnectionPresentation.lastPreviousStall`; pinned by `fichero/Tests/Unit/general/App/EngineRestartSaysWhyTests.swift`. LIMIT: the engine reports a stall only in the life AFTER it, so the sentence for the restart in progress cannot carry it (that engine is down); it is added to the NEXT restart sentence and logged when read. It is said once: the sentence takes the kept stall and clears it (`AppState.takeRestartSentence`), so a later restart without a new stall says nothing about it (`stallIsSaidOnce`). RULED (2026-10-20, the lead): that is all. The restart sentence is the `.unreachable` detail (`ConnectionPresentation.failureDetail`), and the supervised auto-restart shows the booting splash (`.starting`) before it respawns the engine, so the sentence is gone before the new engine's first health exists; the previous stall therefore is NOT added to a notice on screen and no new UI is built for it. What the app does: when it reads `dependencies['previous_stall']` it writes one warning to the log, keeps the stall, and adds it to the NEXT restart sentence, once; the sentence takes it and clears it, so a later restart without a new stall says nothing about it.
- `activity.jobs-poll-off-the-loop` — **[PARTIAL]** (#5860; Fable runner review #2, 2026-10-19; the app polls `GET /api/activity/jobs` every 2 s) the poll never holds the
  event loop. Already so on the chain head: the app-DB flag reads are cached (`is_paused`, `is_started`, the settings), auth waits off the
  loop, `snapshot`, `waiting_reason_of`, `read_again_runs` and the summary run on threads. Route guard (#5860): `fichero-server/tests/unit/api/test_activity_jobs_off_the_loop_5860.py` (unrun on the Pro, M4): no database or queue call is made straight in the async route, and each named read goes through `to_thread`. Added: the per-row reads (`name_and_pages`,
  `_remote_row`), the process-tree walk (`ps`) and the machine readings run on threads too, and a battery reading taken on an event loop
  serves the last value and refreshes on a thread, so `pmset` is never waited for there. Pinned by
  `fichero-server/tests/unit/jobs/test_activity_jobs_get_off_the_loop.py` (an AST check that no blocking reading is called in the
  handler's own body; a slow-`pmset` loop test). NOT covered: `_recipe_state` (async, reads the run's tree) and the one DuckDB read inside
  `run_account`; a measured loop stall under a 50-row queue is the M4 bench.
- `activity.lane.pick-holds-no-lock-across-slow-probes` — **[OK]** (#5869; green on the Pro, single file, 2026-10-21, r1-steps-c15: `fichero-server/tests/unit/jobs/test_pick_holds_no_lock_across_slow_probes.py::test_the_battery_is_read_before_the_heavy_pick_lock_is_taken`; Fable runner review #11, 2026-10-19; the lock-P1 family) a heavy
  lane's pick holds neither `_heavy_pick` nor its own lock across a slow probe. The flags (`is_paused`, `is_started`) were already
  read before the lock; the battery reading (`pmset`, up to 5 s) is now taken there too, so the pick reads a fresh cache; and the
  held reason is written to the waiting rows once per change (again after 30 s), not once per scan per open project. Pinned by
  `fichero-server/tests/unit/jobs/test_pick_holds_no_lock_across_slow_probes.py::test_the_battery_is_read_before_the_heavy_pick_lock_is_taken`. NOT done: the held-reason write still happens
  inside the lane's pick when it does happen, and the thermal and memory probes are read in place (cheap sysctls).
- `activity.lane.hung-call-says-so` — **[OK]** (#5874; green on the Pro, single file, 2026-10-21, r1-steps-c15: `fichero-server/tests/unit/jobs/test_pick_holds_no_lock_across_slow_probes.py::test_a_model_call_that_does_not_answer_says_so_on_its_row`; Fable runner review #16) a model call that holds the lane's slot and does not
  answer says so on its row after 60 s and at each minute after ("Waiting for the model to answer (2 min so far)"), instead of the last
  reason for up to 15 minutes. Pinned by `test_a_model_call_that_does_not_answer_says_so_on_its_row` (same file). NOT done: the 15-minute
  hold limit is not yet the call's own timeout plus a margin (no per-call timeout is traced for the local servers). Stop reaching a
  call already in flight is `activity.run.stop-reaches-in-flight-calls` [OK].
- `activity.window.every-state-has-its-words` — **[PARTIAL]** (#5957, Fable Activity UX review; Swift, needs compile; test `fichero/Tests/Unit/general/Models/ActivityStateWordsTests.swift`) every state the engine reports has its own words and mark in Activity's list, details and stage cards: `partial` reads "Partial", `interrupted` "Interrupted", `not run` "Not run", `skipped` "Skipped". The transient states `stopping`, `pausing`, `resuming` and `retrying` stay live (with the engine's reason as their words). A state the app does not know reads "unknown state <name>" with a neutral mark, never Done, and counts in its own bucket (`ActivityRunStatus.unknown`), never as running (a green check on a state nobody read is a lie). A row part-way through Stop, Pause, Resume or Restart (engine states stopping, pausing, resuming, retrying) reads "Stopping", "Pausing", "Resuming" or "Retrying" while it stays live, never plain "Running" (## 697; test `transientStatesHaveTheirOwnWords`, Swift, needs compile).
- `activity.window.waiting-run-reads-waiting` — **[PARTIAL]** (#5958; Swift, needs compile; test `fichero/Tests/Unit/general/Models/ActivityStateWordsTests.swift`) a run the engine reports `waiting` (or `accepted`, `queued`) is drawn waiting, with the engine's reason and no ticking timer, in the table, the details and the run strip; only `running` reads Running.
- `activity.run.pages-counted-once` — **[OK]** (#5959, #5871; tests `fichero-server/tests/unit/jobs/test_pages_are_counted_once_5959.py`, `fichero-server/tests/unit/recipes/test_recipe_row_status_5870_5871.py` and `fichero-server/tests/unit/recipes/test_recipe_row_counts_each_page_once_5871.py`, unrun on the full run) a page is one page however many steps read it: a run's tree counts each page (document) once, and a page is done when every step that read it is done AND it has been reached by every step that has not finished (a page missing from a finished step was skipped there by design; from an unfinished step it is not done yet, so a run whose first stage is done and whose other stages have not started reads 0 of N), so a 92-page run over three stages reads "36 of 92" in the table as in the live block, never "184 of 276". A step counts its own pages. A page that failed at any step counts failed. Built 2026-11-28: the three test files ran on the worker Mac: 4, 12 and 4 passed.
- `activity.run.bar-never-goes-back` — **[PARTIAL]** (#7208, owner 2026-12-03, manager's rule; engine tested, the row's words in the app are not changed) a recipe run's bar is the run's fraction, (finished steps + the working step's pages done / pages in all) / the number of steps; done, partial and skipped steps are finished, paused, stopping and retrying steps count their fraction, and a step put back to running for the next batch never lowers the bar (`activity._recipe_bar_percent`, served as the row's `percent`, with the run's highest bar kept). It only rises and claims no page count, so `activity.run.pages-counted-once` holds. The row's words name the step and that step's pages ("Step 2 of 3 · Read · 0 of 92"); they may restart per step, the bar never goes back. Test: `fichero-server/tests/unit/recipes/test_run_bar_never_goes_back_7208.py`. *Not built: the "Step 2 of 3 ·" wording on the row (the reason still reads "Read each line: 20 of 20 pages"); the app is unchanged.*
- `activity.run.refusal-is-recorded` — **[PARTIAL]** (#6354; a run never fails silently, owner 2026-11-13; engine) a step
  refused before it ran (the validation of its workflow: a model the project does not allow, a missing reader) has a run
  row of its own, `failed`, whose `error` and Activity reason are the refusal's words, so Activity and the step's popover
  never say "No reason was recorded" for a refusal. A chain's refused step is recorded under the chain's row. Built for
  a chain's steps (`chains._record_step_run_refused`), tested in
  `fichero-server/tests/unit/api/test_chain_step_project_and_refusal_6354.py`. *Not built: the alert the person sees when
  a run fails (separate work); a direct `POST /execute` refused by validation still answers 400 with the words and records
  no row.*
- `activity.run.row-matches-details` — **[PARTIAL]** (#6125; owner 2026-10-25, Test 17; engine tested, app unchanged) A recipe run's row in the Activity window shows the numbers its Details show for the stage working now: while a workflow stage runs, the row reads that stage's pages done and in all (Read running 20 of 20 reads "20 of 20", never "0 of 23" while Find Lines is done and Read is working), and the one-count-per-page rule above applies when no stage is running (between stages, or a finished run). A workflow a recipe runs for one of its stages (Transcribe HTR for Read) is part of the recipe's row, not a second top-level row: a workflow run whose job is under the recipe run, or that its status names as a stage's run, is left out of the list (`activity._recipe_progress`, `_run_ids_under`; `test_recipe_row_counts_each_page_once_5871.py`). The row names the stage in words with its pages through its reason ("Read each line: 20 of 20 pages", #5685, #6091): while a run runs and nothing waits, the row's reason is the status's (`run_view.with_accounts`), not the stored "Running step 2 of 5" (`activity._recipe_state`; `test_a_running_recipe_row_names_its_stage_and_pages_6125`). *Not reproduced on the owner's run: why the stage's account was missing from the row's status while Details had it; the ownership is now taken from the job tree as well as the status.*
- `activity.up-next.follow-on-work-is-folded-into-a-live-run` — **[PARTIAL]** (#6126; owner 2026-10-25, Test 17; engine tested) The work a recipe run causes for its own pages (embedding for search, tying text to lines, the NLP draft, the import's derivative queue) is the run's: while ANY recipe run is going (running or paused; one still queued has caused nothing yet; the filter is by kind, not by which run's pages; a page's own owner is not looked up) it is not a top-level Up Next row (they read as if they ran before or beside Read and duplicated the recipe's own Search stage); the run's row and its Details show it under the stage it belongs to. With no recipe going, each waits as its own row and says what it waits for. One owner embeds a page: the Search stage's embed job leaves a page already embedded from its current text alone (`runtime.embed.once-per-text-version`, #5954), so the stage and the background embed never embed a page twice (`activity._FOLLOW_ON_KINDS`; `test_activity_summary_one_source.py`). *Not built: keying the fold to the run's own pages (an import running beside a recipe on other pages folds too); the import's derivative row naming its trigger ("Thumbnails for the 20 pages you added"); the Background group still lists these kinds' totals.*
- `activity.run.folder-steps-done` — **[PARTIAL]** (#5642; the owner's 100k north star; lane B, ruled 2026-10-28; `compute.recipe.folder-shows-steps-done` points here) each folder a recipe run covers shows which of its steps are done on it: per step, its pages done there of the pages it works on there (a page it leaves out, a blank verso or a recording, is not counted), current while the run goes. The count comes from the done state (`recipes/done.split_done`), taken once as each step starts on a batch (what was already done) and once as it ends (the pages it ran on, as they now stand), a step that notes each page (Names, Leave Out) adding each page as it finishes; it is kept on the run (`runner._count_on_the_folder`, folded as each batch ends, `_fold_the_batch`), so a poll reads it and never the pages, and a resumed batch counts no page twice. A folder counts its own pages, not its folders'; a page in no folder has no folder row; Publish and Catalogue, over the whole run, are not counted. Served on the run status as `folder_steps` (`[{folder_id, steps: [{steps, done, of}]}]`; `done` null: the step cannot tell). Test: `fichero-server/tests/unit/recipes/test_folder_shows_steps_done.py`. The app (Swift, needs compile): the folder's row in the library list and table carries a quiet mark while a run has counted it (a dashed circle, a check once every step is done), its tooltip one line a step ("Find lines and Read each line: 12 of 20 pages", "Find names: done"), read from the same status poll as the run's folders and patched per folder (`RecipeFolderSteps`, `ActivityStore.recipeFolderSteps`, `LibraryRowStatusMark`); test `fichero/Tests/Unit/general/Models/ProjectRunStripTests.swift` `testEachFolder_saysWhichStepsAreDoneOnIt_fromTheRunsStatus`. Library open (`ActivityStore.foldNewestRunFolderSteps`, from `restoreProjectRun`): the app reads `GET /api/recipes/project/runs` once and folds the NEWEST run's `folder_steps` into `recipeFolderSteps`, from the list item when it has them, else from that run's status by id; older runs are not folded and a failed read keeps what is shown; test `ProjectRunStripTests.testRelaunch_aRunThisSessionNeverPolled_marksItsFolders`. How a remote stage writes the done state is lane A's (`compute.recipe.done-is-landed`). Manager's ruling 2026-11-23 (manager): the engine serves `folder_steps` for any run; the app reads it at library open. Stays PARTIAL until `testEachFolder_saysWhichStepsAreDoneOnIt_fromTheRunsStatus` and `testRelaunch_aRunThisSessionNeverPolled_marksItsFolders` have run green.
- `activity.run.stages-before-search-do-not-embed` — **[PARTIAL]** (#6126; owner 2026-10-25, restated) While a recipe run is going, a page it covers that Search has not yet embedded is not queued for its own embed by the stages before Search (the workflow save's tail embed, `derivatives.queue_embedding`): Search embeds each page once, from its text at that point. A page outside the run (a separate workflow on other pages, an import) still embeds at once, a page Search has embedded embeds again at once when a later stage changes its text, and a person's correction still re-embeds at once. A run that ends before Search reached a page (stopped, failed, interrupted) queues the embeds of the pages whose own embed it had left to Search (a pause ends the run's turn too, so it queues them early; the embed job is idempotent, Search then finds them embedded), so a skipped embed is deferred, never dropped (`runner.start_search_watch`, `leave_embed_to_search`, `search_embedded`, `end_search_watch`; `test_stages_before_search_do_not_queue_embeds_6126.py`). *Ceiling:* the watch is in memory, so a run cut off by the engine dying loses its list and those pages wait for their next text change to embed. *Not built:* the import's derivative row naming its trigger ("Thumbnails for the 20 pages you added"); the Background group still lists these kinds' totals.
- `engine.run-account-reads-off-the-loop` — **[PARTIAL]** (#6176, #6178; Opus review 2026-10-26) a run's account (`workflows/run_account.run_account`, behind the Activity list and every run's Details) reads the project's rows (what a page waits for, the failed pages' titles) on a worker thread, never on the event loop: a writer holding the transaction gate stalled the loop for up to 17 s, `/api/health` answered late, and the app restarted the engine. *Test:* `fichero-server/tests/unit/workflows/test_run_account_reads_off_the_event_loop_6176.py`. *Not built:* a measured health answer under a 10 s writer on a quiet machine (the other sync reads the review named are settled, see the note). Note 2026-11-28, on the worker Mac, an M1 at a load average of 96 to 129; no `async def` in `api/routes/system/recipes.py` calls `_start_plan` directly and `_folders_covering` is gone (`fichero-server/tests/unit/recipes/test_variant_a_cost_before_the_run.py`, 12 passed); the measurement is written, `fichero-server/tests/unit/api/test_health_answers_while_a_writer_holds_the_gate_6178.py::test_health_answers_within_the_ping_deadline_all_through_a_ten_second_writer`, marked `timing`, each answer under 2 s, the app's ping deadline; 9 runs of 10 passed there and one answer took 3.68 s, so it owes a run on a quiet machine before this line is done.
- `activity.run.step-honest-about-lost-pages` — **[PARTIAL]** (#5758) (engine written, test `fichero-server/tests/unit/recipes/test_a_step_that_loses_pages_is_partial.py` not yet run on the M4; the Swift stage card knows `partial`: state, words and bar label, `ActivityStateWordsTests`) a recipe step that loses pages is never `done`: it ends `partial` with `why` ("2 of 5 pages done; 3 failed: IMG_001: Kraken could not read its lines; ...") and `failed_pages` (each page with its reason); a later clean batch does not wipe it, a failed batch outranks it, a later step may use what it gave, Restart offers it again. The Activity stage card draws `partial` as not complete with that sentence (GAP: Swift).
- `activity.runner.killed-batch-not-a-page` — **[OK]** (#5865) reopening a project does not word a killed batch's row like a page: it reads "The engine stopped before this batch finished"; runs are settled by `mark_interrupted_runs`. Test: `fichero-server/tests/unit/jobs/test_fable_runner_p2.py::test_resume_does_not_word_a_batch_row_like_a_page` (Pro single file, 2026-10-21, r1-steps-c15).
- `activity.runner.stuck-row-ends-on-current-connection` — **[OK]** (#5866) a row stuck running after the connection is replaced ends on the connection the project has now. Test: `fichero-server/tests/unit/jobs/test_fable_runner_p2.py::test_a_job_ends_on_the_connection_the_project_has_now_not_only_the_one_it_started_on` (Pro single file, 2026-10-21, r1-steps-c15).
- `activity.runner.stale-run-sweep-on-background-loop` — **[OK]** (#5873) the stale-run sweep runs on the engine's background loop, not on whichever loop made the tracker. Test: `fichero-server/tests/unit/jobs/test_fable_runner_p2.py::test_the_stale_run_sweep_is_scheduled_on_the_background_loop` (Pro single file, 2026-10-21, r1-steps-c15; run again 2026-11-28 on the worker Mac, passed).
- `activity.runner.reopen-deferral-not-an-attempt` — **[OK]** (#5872) a deferral during a reopen is not counted as an attempt. Test: `fichero-server/tests/unit/jobs/test_fable_runner_p2.py::test_a_job_ends_on_the_connection_the_project_has_now_not_only_the_one_it_started_on` (Pro single file, 2026-10-21, r1-steps-c15).
- `activity.runner.snapshot-lists-batch-once` — **[OK]** (#5878) `snapshot` lists a batch once (its own record). Test: `fichero-server/tests/unit/jobs/test_fable_runner_p2.py::test_a_batch_is_listed_once_not_as_its_record_and_its_row` and `fichero-server/tests/unit/jobs/test_fable_runner_p2.py::test_every_run_kind_is_listed_once_not_as_its_record_and_its_row` (bugs 062245070) (Pro single file, 2026-10-21, r1-steps-c15; run again 2026-11-28 on the worker Mac, passed).
- `activity.runner.dead-lane-thread-wakes-lane` — **[OK]** (#5879) a lane thread that dies on an error wakes the lane again, so waiting jobs do not sit until the next enqueue. Test: `fichero-server/tests/unit/jobs/test_fable_runner_p2.py::test_a_lane_thread_that_dies_on_an_error_wakes_the_lane_again` (Pro single file, 2026-10-21, r1-steps-c15; run again 2026-11-28 on the worker Mac, passed).
- `activity.runner.waiting-page-poll-backoff` — **[PARTIAL]** (#5876) a page waiting for the lane looks less often the longer it waits; the full fix (wake on the run's Stop, not poll) is not done. Test: `fichero-server/tests/unit/jobs/test_fable_runner_p2.py::test_a_page_waiting_for_the_lane_looks_less_often_the_longer_it_waits` (Pro single file, 2026-10-21, r1-steps-c15); not on the green list.
- `activity.runner.lane-wait-says-what-it-waits-for` — **[OK]** (#5877) the reason is written before the lane takes a family's lock to release it, so the row does not sit silent. Test: `fichero-server/tests/unit/jobs/test_fable_runner_p2.py::test_the_reason_is_written_before_the_lane_takes_a_familys_lock_to_release_it` (Pro single file, 2026-10-21, r1-steps-c15).
- `activity.runner.embed-timeout-defers` — **[OK]** (#5881) an embed batch that times out while memory is tight is deferred, not failed. Test: `fichero-server/tests/unit/jobs/test_fable_runner_p2.py::test_an_embed_batch_that_times_out_while_memory_is_tight_is_deferred_not_failed` (Pro single file, 2026-10-21, r1-steps-c15).
- `activity.run.stage-by-stage-no-model-juggling` — **[PARTIAL]** (owner, 2026-12-08: pages flow between stages and a model loads once a run, not once a batch: `recipes-run.speed.pages-flow-between-stages`, `recipes-run.speed.model-loaded-once-per-run`; the batch-wise text below is the order until they land) (#5939; owner rule 2026-10-20, from #5920 and Fable runner review 2 MED 3) a run does not juggle its OWN models: each heavy model step it needs loads once per batch and does ALL of the batch's pages (a folder, or up to ~50 pages) before the next heavy step loads, then the next batch (owner ruling 2026-10-21, `activity.run.step-major-per-batch`); within a batch the run goes stage by stage across its pages, never page by page across models, and the model lane never swaps models per page for it. Kraken's segmentation and recognition models count as ONE heavy model (the Kraken step keeps both resident and segments then reads each page, two pages at once overlapping them), so a Kraken step followed by a local vision model on MLX is two stages. The one exception is pre-emption under `activity.lane.one-model-at-a-time`: work a person started or watches may unload a background run's model mid-stage; the run's model then reloads once per pre-emption when the lane returns to it, and that reload is said in the run's Activity row. Pages handed in to a run while a stage is going join that stage's model hold (the lane's claim for the loaded model, so the lane does not switch away while they are queued); a page handed in after the stage ended waits for the run's next pass of that step, which loads the model once for all such pages. While a busy Kraken stage keeps the lane, another background run's stage on a different heavy model waits as long as that Kraken work is queued (the lane's grace refreshes with each page, so the wait has no fixed cap); by design, and the waiting row says so in words (waiting for Kraken to finish <run>). MLX vision models run one call at a time on the GPU; spaCy (CPU, small) may run its pages in parallel and is not a heavy model for this rule. Test: the lane half is `fichero-server/tests/unit/execution/test_stage_by_stage_no_juggling_5939.py`; still to be covered: a three-stage run on 6 pages (Kraken, an MLX reader, spaCy) loads Kraken and the MLX model exactly once each, counted at the loader, including pages handed in mid-stage; and with a person's job pre-empting mid-stage, exactly one extra reload, said in the row. Stage 9 note 2026-11-23: built (found already so): the lane takes a run's pages queued page by page across Kraken and an MLX model as Kraken's block then the MLX block, one model change, and the run's batch is step-major (`activity.run.step-major-per-batch`); test `fichero-server/tests/unit/execution/test_stage_by_stage_no_juggling_5939.py`. Not built: counting at the model loader across a whole three-stage run with spaCy and pages handed in mid-stage, and the pre-emption reload said in the run's row (needs the M4 run and the owner's wording for that row).
- `activity.machine.models-held` — **[PARTIAL]** (#6129; engine built: `fichero-server/tests/unit/execution/test_models_held_6129.py`, `test_activity_machine_state.py`; the app's popover reading built 2026-10-25, Swift, needs compile: builder: one `Models` reading with the total of the sizes it knows (else how many) and, in its help, each model with its size, the engine's names as sent, `ActivityPopoverSummary.heldReading`, `fichero/Tests/Unit/general/Models/ActivityModelsHeldTests.swift`) `GET /api/activity/jobs` carries, in `machine.models_held`, each model the engine holds in memory now: its name, what holds it (the search embedder, Kraken) and `memory_bytes` (the embedder child's resident size; null where the model lives in the engine's own memory). It is read from what is loaded, never loading anything to answer. Beside `machine.why_wait` it shows what the engine itself could hand back when "memory is tight" (the lane frees idle models first, `jobs.release_idle_models`).
- `activity.run.stage-names-each-reader` — **[PARTIAL]** (#6134, #6121; engine built: `fichero-server/tests/unit/recipes/test_reader_per_material_to_spec.py`; the app's row built 2026-10-25 (Swift, needs compile: builder): `ActivityRecipeStage.readerSentences`, `ActivityDetails.readerLines`, `fichero/Tests/Unit/general/Models/ActivityStageReadersTests.swift`) a stage that reads with a reader per kind of material lists each reader in the run status (`steps[].readers[]`, `StageReader`: material, pages, model, state, `card_id`, `note`, `runs_on`, and `sentence`, the plan's own text for it, "Also reads print pages with Apple Vision", the same text as `RecipeStep.readers[].sentence` on the Ready page). The app's Activity stage row shows `sentence` as it stands, one line per reader, and nothing extra for a stage with a single reader (the engine owns the wording). The same readers are on the Activity job tree: the stage's main run node carries `readers[]` (`JobTree.readers`, `ActivityJobNode.readers`: material, card id, note, runs_on, sentence, model, pages, state), empty on any other row. `stages[].readers` is what the stage row draws; `children[].readers` is for the tree view.
- `activity.service.refusals-in-the-engines-words` — **[PARTIAL]** (#6109) every call `ActivityService` makes that gets an undocumented answer reads its body once and says what the engine said (`ActivityServiceError.failure(statusCode:payload:)`: an access denial, else the engine's own `detail` as the refusal, else the status), never a bare "Unexpected response: HTTP 500" that drops the engine's words; no `.undocumented` branch binds `_` for its payload. Test: `fichero-server/tests/unit/test_activity_service_says_the_engines_words_6109.py` (scans every `ActivityService*.swift`; the run list's behaviour is `RecipeRunVisibleTests.testActivityService_aRefusalWithABodySaysTheEnginesWordsOnEveryUndocumentedBranch`). Swift, needs compile: builder.
- `activity.run.partial-said-on-a-done-row` — **[PARTIAL]** (#5937, Fable runner review 2 MED 6; owner call 2026-10-20; test `fichero-server/tests/unit/jobs/test_partial_is_said_on_a_done_row_5937.py` unrun, M4) a workflow run that finishes with some pages failed (not all: all failed is `failed`), and a batch that ends `partial_failure`, never read plain Done: the job row's state stays `done` and its reason says "Partial: N of M pages read (N failed, N stopped)" (a page a person stopped counts as not read; lead's call, ## 669); Activity's list and Monitor show that sentence in place of Done/Completed (Swift, `ActivityMonitorRow.partialWords`, test `fichero/Tests/Unit/general/Models/ActivityPartialOnDoneRowTests.swift`, needs compile) (a batch: "Partial: some of its runs failed"). Follow-up: a real `partial` job state needs a new enum value and so an OpenAPI regen; it waits for the regen batch (the recipe step already has its own `partial`, `activity.run.step-honest-about-lost-pages`).
- `activity.lane.hold-limit-keeps-the-slot` — **[PARTIAL]** (#5938, Fable runner review 2 MED 7; lead's call at ## 668; test `fichero-server/tests/unit/jobs/test_hold_limit_says_what_happened_5938.py` unrun, M4) a model call that is still live when its slot reaches the hold limit (15 min) KEEPS the slot: no other heavy job starts beside it and no model unloads under it until its body returns. Only the row's words change ("This call has run N min and keeps its place; Stop ends it"); there is no per-call ceiling for a body that runs in this process (a Kraken page cannot be interrupted safely mid-call), so a hung one holds the local-model lane until a person stops it (## 670); the call's own timeout or a Stop ends it. The row never says its run had ended, which is not true of a live call. Built: the engine keeps the slot; the test passed locally (2 passed) and again on the worker Mac, an M1 (2026-11-28, 2 passed); the M4 run is still to do.
- `activity.lane.one-model-at-a-time` — **[PARTIAL]** (owner rulings 2026-10-19, speed review; #5920 fix built, test unrun: [OK] when the M4 is green) the model lane loads one heavy
  model at a time. Its next background job is the oldest for the model already loaded; it switches to another heavy
  model only when the loaded one has nothing queued (a short grace after its last page covers a run's next page, and a
  page a run has taken up but not yet queued counts as queued). Work a person started or watches goes first, at a page
  boundary, and its own model then becomes the loaded one, so its queued pages follow it. A choice is only acted on if the lane is as it was when the scan began (its loaded model, what is running, and whether a Kraken run has a page in its gate: a hold is never worked out from a stale idle state; `fichero-server/tests/unit/jobs/test_lane_rescans_when_the_state_moved_5920.py::test_a_scan_that_straddles_a_kraken_page_taking_up_is_made_again`, ## 983): a scan that ran beside a job finishing (the lane's other thread scans while the running job ends and its model becomes the loaded one) is thrown away and made again (at most eight times in a row, then the lane looks again in a moment), so the lane rarely starts the old model's page from a decision about a lane that no longer exists (#5920: the M4 saw A, A, then B after a person's job in 3 runs of 4; `fichero-server/tests/unit/jobs/test_lane_rescans_when_the_state_moved_5920.py`). Honest limit: the writers of `loaded_model` and `running` do not take `lane.pick`, so this narrows the window, it does not close it; a page of the old model can still start if the lane moves between the check and the start. The loaded model is unloaded
  only when the next one does not fit beside it (the throttle's one memory rule: Kraken's need is its small working need
  while its models are resident, else the cold figure, a served model's own size); when both fit they stay loaded
  together, and the engine log says which (`model-lane: keep … loaded beside …`, or the unload with the memory it
  needed). Small models (spaCy) run beside the big ones and are never "the loaded model", the embedder never loads beside Kraken (owner 2026-11-19); Apple Vision is
  built in, takes no lane and evicts nothing. Pinned by
  `fichero-server/tests/unit/jobs/test_one_model_at_a_time_on_the_lane.py` (vision work during a Kraken run
  unloads nothing; an embed during a Kraken run waits for it and unloads nothing; a VLM and Kraken that both fit stay loaded; when they do not, ten interleaved pages cause at most two
  swaps; embed, Kraken and a VLM interleaved load each heavy model once; a person's job for another model goes at the
  next page boundary and its pages follow it). Find Regions' Kraken segmenter is a lane job too (`find-regions` for `kraken:blla`, one per page, hanging under the recipe run's own row so the run's tree, its starter and its Stop are the page's: an automatic run's segmenter pages do not rank or hold as a person's; a job already running on the lane runs such a call in place), not work on the recipes lane's own thread beside whatever the lane has loaded (Fable runner review #5, 2026-10-19; `test_the_segmenter_runs_through_the_model_lane_not_beside_it` in `fichero-server/tests/unit/recipes/test_regions_one_pass_5689.py`). The bookkeeping half of #5 (loaded model set only by heavy families, a switch releasing only on memory need) was ALREADY on the chain: see this entry. Not pinned by a test: the short grace after a model's last page, a page a run has taken up but not yet queued counting as queued, and the `model-lane: keep … loaded beside …` log line.
- `activity.summary.counts-in-two-queries` — **[OK]** (#6001; retagged 2026-10-28, its test passes) a recipe run's summary (`recipes/run_view.summary`, behind Activity's recipe block and `GET /api/recipes/project/runs/{id}`) takes the reading counts of all its pages (pages fully read, lines unread and why, lines seen blank, pages read nothing) from TWO set-based reads of the run's pages (their lines and their readings, `db.query_in`), not from one or two queries per page per count: today it makes about ten database calls a page, each through the connection's transaction gate, so a 200-page run takes the gate over two thousand times a poll, queueing behind the writers (Kraken saves, a kept-text export, an import). A page with no lines keeps its own check. The numbers do not change. *Test:* `fichero-server/tests/unit/recipes/test_run_summary_counts_6001.py`. Built: the whole behaviour (`fichero-server/tests/unit/recipes/test_run_summary_counts_6001.py`, passes). Not built: nothing.
- `activity.summary.off-the-loop` — **[OK]** (#6001; retagged 2026-10-28, its tests pass) the counts above are taken on a worker thread (`run_view.counts_off_the_loop`), never on the event loop: the loop-lag watchdog caught the recipe summary holding the loop for 3.7 to 4.4 s at a time on 2026-10-21 (health late, thumbnails and the Activity polls 4.9 s, the quit's graceful shutdown overrun, the engine restarted), the frame being the per-page `unread_reasons` waiting on the transaction gate. An `async def` of the recipe run view or the Activity routes never calls a per-page counting helper directly. *Test:* the same file (the counts run in another thread while the loop answers; an AST guard on the async functions of `recipes/run_view.py` and `api/routes/system/activity.py`). Every database read of the summary runs on a worker thread, not only the counts: the run's pages, names and documents (`_head`), and the pages with lines, the review, the project's setup and the downloads (`_tail`); a page with no lines is checked for a reading in two reads for all such pages (`done.pages_with_readings`). *Test:* `fichero-server/tests/unit/recipes/test_run_summary_counts_6001.py` (50 pages with no lines take at most 10 database calls; no async function of `run_view` or `activity` calls a database helper). Built: the whole behaviour (`fichero-server/tests/unit/recipes/test_run_summary_counts_6001.py`, passes). Not built: nothing.
- `activity.summary.never-fails-the-tree` — **[OK]** (#6001; bugs' ask 2026-10-21; retagged 2026-10-28, its tests pass) a summary that raises does not fail the run's tree read: the tree comes back whole with `summary` null and `summary_unavailable` saying in words that it is tried again on the next read (an API field, in the contract). The app then reads the tree again when the list says the run ended (`ActivityStore.refreshBackgroundJobs`: a run that leaves the jobs list has its tree read once more; pinned by `fichero/Tests/Unit/general/Models/ProjectRunStripTests.swift`, `testStrip_whenTheRunEnds_saysWhatItMadeAndReadsTheFailedPagesAgain`). *Test:* `fichero-server/tests/unit/recipes/test_run_summary_counts_6001.py::test_a_summary_that_raises_leaves_the_tree_whole_with_a_reason`. Built: the engine half (`fichero-server/tests/unit/recipes/test_run_summary_counts_6001.py`, passes). Not built: nothing in the engine; the app's re-read is pinned by its own Swift test.
- `activity.lane.small-mac-one-heavy-model` — **[PARTIAL]** (built, its tests pass, 2026-10-28; owed: the M4 run; #6000, #5358, #5920; owner ruling via the manager 2026-10-21: one heavy model at a time) on a Mac with 16 GB of memory or less the model lane NEVER keeps two heavy models loaded: before a heavy Kraken load it stops the served MLX model, and before a served model it frees Kraken, whatever the free-memory reading says (`macOS's "free"` counts compressible pages and file cache, so it read adequate while swap was full: the Pro on 2026-10-21 ran Kraken beside a 7B MLX reader at 0.1 tok/s, the engine log showing the lane loading Kraken at 07:21 and 07:36 with the MLX model still served). Built: `_RELEASE["local-model"]` is `_stop_local_model_server`, which stops the engine-started served model (it starts again on the next request, 30 to 300 s; runs are step-major, so switches are rare), and `_fits_beside` answers no at 16 GB or less; above 16 GB the rule above stands (both stay when both fit). *Tests:* `fichero-server/tests/unit/jobs/test_one_model_at_a_time_on_the_lane.py` (the small-Mac cases) and `fichero-server/tests/unit/api/test_served_model_released_for_kraken.py`. **The release waits for calls in flight (## 822):** a call from outside the lane (a Set Up try, a chat) may be reading from the served model when the lane switches to Kraken; the release waits for the reads in flight to end (`local_inference.reads_in_flight`, the holders of a read slot, `SERVED_RELEASE_WAIT_SECONDS` = 180 s) rather than kill them, and past that the server stays loaded and the reason is logged ("N call(s) still using it"). *Tests:* `fichero-server/tests/unit/api/test_served_model_released_for_kraken.py` (waits then stops; a call that does not end keeps the server and says why; the count of live holders).  **No new read enters while it waits, and nothing loads beside a server that was not released (## 844):** a release in progress holds the read slot back (`local_inference.begin_release`/`release_pending`; a served-model call's readiness check waits for it too), so a read cannot start between the count reaching zero and the stop and be killed. The release says whether it freed the server (`release_served_models`, True or False); when it did not, the job that wanted Kraken keeps waiting with the reason "a call is still using the model", asks again every second for up to five minutes (`RELEASE_RETRY_SECONDS`, `RELEASE_KEEP_WAITING_SECONDS`), then goes back to waiting; Kraken is never loaded beside the 7B on a 16 GB Mac. *Tests:* `test_served_model_released_for_kraken.py` (a read that starts during the wait waits and is not killed; a release that could not free says so), `fichero-server/tests/unit/jobs/test_one_model_at_a_time_on_the_lane.py` (Kraken does not load beside an unreleased served model, then does when it is freed). Stays [PARTIAL] until a run on a 16 GB Mac shows one heavy model at a time in the engine log. Built: the engine half (`fichero-server/tests/unit/jobs/test_one_model_at_a_time_on_the_lane.py`, `fichero-server/tests/unit/api/test_served_model_released_for_kraken.py`, both pass; manager 2026-11-23, Stage 6 status). Not built: the run on a 16 GB Mac whose engine log shows one heavy model at a time. **A switch to another local model waits for the reads too (#9373):** `manager_serving` waits for `reads_in_flight` before it stops the served model, up to `SERVED_RELEASE_WAIT_SECONDS`; past that the switch is refused with the model's name and "still reading", and the server keeps running. *Tests:* `fichero-server/tests/unit/llm/test_switch_waits_for_reads_9373.py`. **A run keeps the model it loaded until it ends (#9373):** the run that loads the served model holds it (`_SERVED_HOLDER`); another run's switch to a different model waits while that run is live and is refused naming it past the limit. Activity shows it on the run's call row: the holder reads "Holds the local model server (<model>)", a waiting run reads "Waiting for the local model server: <holder> holds <model>". *Tests:* `fichero-server/tests/unit/llm/test_a_run_keeps_the_local_model_9373.py`. **A per-machine switch turns local models off (#9385):** the app setting `local_models_enabled` set to off refuses every local model request with the reason and the cloud offered; unset means on. *Tests:* `fichero-server/tests/unit/llm/test_local_models_off_9385.py`.
- `activity.lane.memory-look-again-follows-the-throttle` — **[OK]** (speed review 3c) a page held for memory goes on the
  moment the throttle's one decision (`decide`) lets it, asked again every quarter second inside the look-again time, not
  after a fixed five seconds; a resident model's page, sized by its small working need, does not wait at all, and one
  really held goes the moment it fits. Under *warn* memory pressure a Kraken page no longer waits for an embed (the embed
  lane is not a heavy lane). Pinned by `fichero-server/tests/unit/jobs/test_embed_off_the_reading_lane.py` (a resident
  models' page does not pay the five-second look-again; a page held for memory goes the moment it fits; under warn
  pressure a Kraken page runs while an embed runs).
- `activity.lane.thumbnails-first` — **[PARTIAL]** (#5585) a new import's thumbnails are made before
  heavy local work queued after them: they are cheap, and they are what the person sees. The local
  ML lane takes no job of a library while a thumbnail job of that library queued at or before it is
  still waiting or running, so a reading started on a new box and the import's own embeds wait for
  the box's thumbnails; work queued earlier keeps its place. While Background Work is paused the hold
  is off (paused thumbnails never run, and a page a person waits for still does). A held row says
  "Waiting: thumbnails are made first". Built as the smallest change on the existing lanes: the
  thumbnail kind is `first` (`execution/jobs.py` `Kind.first`); thumbnails already had their own
  images lane, but nothing ordered the heavy lane behind them, and the reading took the Mac while
  the box stayed blank (2026-10-07, 100 of 251 after 30 minutes). Tested through the real
  `import.folder` action, thumbnail stage and lanes (`fichero-server/tests/unit/jobs/test_thumbnails_first.py`);
  not yet seen in the app. Still a gap: a reading on a cloud model (the network lane) is not held,
  and the small display image is made on first view, not at import. **Built (#8220):** a job a person started
  (starter person, owner, correction or ui) or watches is never held by the thumbnails; a run's page row and
  background work still are (`fichero-server/tests/unit/jobs/test_thumbnails_first.py`,
  `test_a_job_a_person_started_is_not_held_behind_500_thumbnails_8220`).
- `activity.lane.measures-processors` — **[PARTIAL]** (#5358) each job's row shows what it uses (CPU, GPU, Neural
  Engine, memory), measured by the engine. Built: the engine's CPU %, memory and energy (watts) are measured
  process-wide, the last two summed over its child processes (`process_tree_rusage`), the last two from `proc_pid_rusage` RUSAGE_INFO_V6, which needs no root (probed on the M4), and
  ride on `GET /api/activity/jobs` (`fichero-server/tests/unit/jobs/test_process_rusage_5358.py`). Still a gap:
  per-job attribution, and GPU and Neural Engine use (the OS gives no per-process figure without root).
- `activity.lane.overlap-different-processors` — **[GAP]** (#5358, #5370; ruled 2026-10-27) a CPU-bound step and a GPU-bound
  step can run at the same time when memory allows; two steps on the same processor do not. A GPU step (MLX)
  has its own pages-at-once budget from GPU memory and a CPU step (Kraken) its own from the performance cores
  and free memory (`activity.lane.pages-at-once-sized-from-the-machine`), so the two run side by side; neither
  budget borrows from the other. The sum is bounded by one memory rule (#6000): free memory less Kraken's need, the served weights, the CPU pages at their measured peak and the GPU reads at their margin stays above the reserve; on a 16 GB Mac or less one heavy model at a time, so side by side is only above 16 GB, and only once measured: the M4's line-finder knee at two is a shared-hardware limit, and a GPU model beside it draws on the same unified memory, so each may slow the other (unmeasured; M4 under "The review's evidence" in the compute-per-engine section; proposed 2026-10-27, awaiting the maintainer). Not built: needs Step 6.10's fit record (manager 2026-11-23).
- `activity.lane.cores-are-used` — **[PARTIAL]** (#6229; run-system review 2026-10-27, read from the code) a
  Kraken page uses the Mac's performance cores: the threads a page gets are the performance cores divided by the
  pages at once, whatever its priority, and the run's grey line says it ("2 pages at once, 2 threads each").
  Today (`core/compute_preferences.py` `apply_to_this_thread`): a person's run gets every performance core
  (`fast`); an automatic run gets half of them while the Mac is idle (`balanced`, the default setting) and a
  QUARTER, never below one thread, while the Mac is used or a build runs (`background`, lifted to utility QoS);
  then `kraken_runtime.py` ~1022 splits that by the pages inside the gate. On a 4-core Mac an automatic run reads
  one page on one or two threads, and only the run's log says so (`Threads: …`). Built (#6229): `background` gives
  half the performance cores, as `balanced` does, at its own QoS class; a 4-core Mac's automatic page reads on two
  threads. Left: the run's grey line naming pages at once and threads each (`recipes-run.memory.threads-fill-the-cores`). Priority is to change the QoS
  class, not the thread count below half the cores. Measure: `fichero-server/scripts/bench_priority_qos.py` and
  the per-page log line (`kraken page …: total … | priority= qos= threads=`). *Test (to write):*
  `fichero-server/tests/unit/jobs/test_automatic_kraken_runs_at_utility_5819.py` (a case: the threads of an
  automatic page on a 4-core Mac are two, not one). Built: the threads half (`fichero-server/tests/unit/jobs/test_automatic_kraken_runs_at_utility_5819.py`, passes; manager 2026-11-23, Stage 6 status). Not built: the run's grey line naming pages at once and threads each (`recipes-run.memory.threads-fill-the-cores`).
- `activity.lane.pages-at-once-sized-from-the-machine` — **[GAP]** (#5931, after #5929; ruled 2026-10-27, replacing the
  report's decision 2; reworded 2026-10-27 by the compute-per-engine review (its evidence under "The review's evidence" below),
  awaiting the maintainer) how many pages a step reads at once (N), and how many threads each gets (T), is the measured
  best for this machine, this step kind and this model, never a formula from the core count alone: the fit record
  (`activity.lane.fit-learned-from-runs`) holds the N and T that gave the most pages a minute and, among those within 5%
  of the fastest, the fewest cores (N × T). The core count is a ceiling, not the answer: on the M4 Air the line finder
  plateaus at two pages at once in processes and in threads alike (`briefs/gil-proof-result-2026-10-20.md`), a shared
  hardware limit, so more pages only burn CPU. Until a fit is measured the prior is per engine (superseded by `recipes-run.speed.scales-to-the-machine` and `recipes-run.speed.calibrated-per-place`, which size from the measured machine and a per-place calibration; these constants are the fallback until they land): Kraken's line finder
  N = 2, T = 1; Kraken's reader N = 1 and T = the performance cores (recognise scales with torch threads, segmenting
  does not); an MLX reader one model with `reads_at_once_for` sequences on the GPU; spaCy and the embedder one call at
  a time. The machine still bounds it: N × T never exceeds the performance cores (`cores_available`), N never exceeds
  what free memory holds at a page's measured peak (`page_fan_out`), and a GPU step's budget is its own
  (`activity.lane.overlap-different-processors`). The in-use rule applies on top (half the performance cores while the
  Mac is used, `activity.throttle.in-use-slows-to-half`), as do the memory, battery and heat holds; the run's grey line
  says the numbers and where they came from (`activity.lane.cores-are-used`: "4 pages at once, 1 thread each; fastest
  measured on this Mac"). A cluster job or a container has no fit record: one page pipeline a task with the cores it
  was given, its parallelism array tasks (`source.read.threads-fit-the-machine`). Order: the exit-time crash is fixed
  first (`activity.lane.kraken-threads-exit-clean`, #5929), and only then is the fixed 2
  (`kraken_runtime.PAGES_AT_ONCE_GATE_5929`) lifted; the gate's code line is `source.read.pages-at-once-scales` in
  `source/recipes-run.md`, which this ruling sizes. *Test (to write):*
  `test_pages_at_once_sized_from_the_machine_5931.py` (to write, under `fichero-server/tests/unit/jobs/`) (a faked 12-core, 32 GB Mac with a
  stored fit of 4 × 2 reads four at once; with no fit it reads the engine's prior; a faked 4-core, 8 GB Mac reads one;
  in use halves the cores first; a GPU step's budget is untouched by the CPU step's).
  Not built: needs Step 6.10's fit record (manager 2026-11-23).
- `activity.lane.kraken-threads-exit-clean` — **[PARTIAL]** (#5929; run-system review 2026-10-27; the cause read
  2026-10-27 from `ai/local-runtimes.md` `runtime.torch.exits-cleanly` and the M4 crash reports; wording awaiting the
  maintainer) the engine, and every process it starts that loads Kraken, exits clean (rc 0) after reading pages on
  threads. The rc=139 and rc=134 exits are NOT a thread fault: all 25 M4 crash reports fault on the main thread in
  torch's static destructor (`MetalShaderLibrary::~MetalShaderLibrary` from `exit()`), after every row had printed,
  and the isolated trigger is Kraken's model load through vgsl and coremltools, on the CPU as on MPS. The GEOS
  TopologyException lines before it are warnings about degenerate line polygons during the run, not the crash; shapely
  calls GEOS through its reentrant API with a context per thread. `gil_proof.py procs` "never crashed" because its
  parent never imports torch and it joins its children without reading their exit codes, so their exits were not seen.
  Built: the engine leaves by `fichero-server/src/fichero_server/core/fast_exit.py` `leave` (every DuckDB checkpointed
  and closed, then `os._exit`), green on the M4 at `bf3d1a721`; the Kraken scripts leave the same way
  (`gil_proof.py`, `bench_reading.py`, `bench_same_model_pages.py`, `ab_kraken_cloud.py`). No engine subprocess
  loads Kraken's model (training runs in the engine's process; Kraken's line-extraction children load none), so
  none needs it. Owed: one engine run at N=4, clean mid-run, which is what lifts the gate (on this Mac: the owner
  ruled 2026-10-27 that the M4 is not used). *Tests:*
  `fichero-server/tests/unit/llm/test_torch_exit_5929.py` (M4; `mps-kraken-blla-left-by-the-engines-exit` is the fix),
  `fichero-server/tests/unit/core/test_fast_exit_5929.py`, and
  `fichero-server/tests/unit/jobs/test_kraken_threads_exit_clean_5929.py` (a subprocess that loads the segmenter, reads
  two faked pages on threads and leaves by `fast_exit` exits 0; on the Pro the bare exit is 0 too, so it pins the way
  out, not the abort). Run 2026-11-23 on the builder's worker Mac without Kraken: the fast-exit tests pass; the Kraken-loading cases skip because Kraken is not installed here, so the exit-clean claim for Kraken's load is unproven off the M4. Not built: the one engine run at N=4.
- `activity.throttle.in-use-slows-to-half` — **[OK]** (#6230; ruled 2026-10-27: half the performance cores, not a
  quarter; the holds stay; Pause All gives the whole Mac) while the Mac is
  in use (any input in the last 30 s, `throttle.IDLE_BEFORE_HEAVY_SECONDS`) or a build runs, automatic work
  slows to HALF the performance cores at utility QoS, never to one thread and never to the background class;
  the holds (battery, memory, heat) stay as they are, and Pause All stays the way to have the Mac to oneself.
  Today "slow" is the lowest class (`throttle.decide`, `throttle.py:540`), a quarter of the cores for Kraken,
  measured about 18x slower at the background class (#4959); a person reading pages beside a recipe keeps the
  Mac in use for the whole sitting. Built (#6229): the threads are half the cores, never a quarter (an import's
  automatic Kraken at utility QoS). Ruled 2026-11-23 (manager): other automatic work in use stays at the background class, as `test_other_automatic_work_in_the_same_state_still_picks_background` pins. *Test:* `fichero-server/tests/unit/jobs/test_using_the_mac_means_slower_5819.py`, `fichero-server/tests/unit/jobs/test_automatic_kraken_runs_at_utility_5819.py`.
  A recipe run a person started (`run-a-recipe`, `owner` or `owner on <device>`) begins at once with the Mac in use and on battery:
  `test_a_started_recipe_run_begins_while_in_use_6263.py` pins the run row. **Open (#6263):** the Air's run sat with every step
  waiting 83 s until Run Now; the hold is inside the steps, not the row, and was not reproduced (needs that run's step reasons).
- `activity.lane.idle-unload` — **[OK]** (#5358, #5529) a resident model with no work is unloaded after a short idle
  time. Kraken's line finder, reader and the reader's two line-extraction processes are let go after 120 s without a
  page (`llm/kraken_runtime.py` `IDLE_RELEASE_SECONDS`, `_release_if_idle`); an embedding model no embed holds after
  600 s (`db/embeddings.py` `EMBEDDER_IDLE_SECONDS`, `release_idle_embedders`); an engine-started local model server
  after 600 s (`api/routes/ai/local_inference.py` `IDLE_STOP_SECONDS`). Was: the Kraken constant is now `MODEL_IDLE_GRACE_SECONDS`. Tests: `fichero-server/tests/unit/jobs/test_engine_memory.py`,
  `fichero-server/tests/unit/db/test_embedding_model_only_while_needed.py`.
- `activity.throttle.watched-first` — **[PARTIAL]** (#5358) a job a person is waiting
  on goes first in its lane at utility QoS. Built (2026-10-04): handed-in work (a page of a run a
  person started) is ordered first on the local-model lane, and a long background job (training)
  steps aside for it at its next batch (`fichero-server/tests/unit/jobs/test_training_on_this_mac.py`). Built (2026-10-04): a
  queued job can be marked watched, and goes first in its lane at utility QoS; a person's own small change marks its
  synced-folder rewrite so (`fichero-server/tests/unit/jobs/test_synced_folder.py`). Still a gap: other work a person
  waits for that is not handed in (an opened page). **Built:** (#7197) the utility-QoS throttle test is macOS-only, skipped elsewhere with its reason.
- `activity.throttle.person-started-first` — **[OK]** (#5820) on a shared lane the order is: work a person
  started (a run, a try, a Start; any starter but the engine, a synced folder or a kept export) or marked watched,
  then background work (embedding, derivatives, indexing). A queued person-started job never waits behind
  queued background work; behind a RUNNING background job it waits only for that one item (a job is one page's
  embed), then it is the next pick, before the background work queued after it; background work resumes after.
  Its waiting line names the holder ("Waiting for the model lane: Embed for search is running")
  (`fichero-server/tests/unit/jobs/test_person_started_work_goes_first_5820.py`).
- `activity.throttle.try-ahead-of-bulk` — **[OK]** (#5839) a person's stage try is watched, and so are the model-lane rows its steps hand in (`jobs.person_is_waiting()`: its Kraken pages were `started_by` "workflow", equal to the bulk recipe run's, so they queued behind it in creation order). The pick order is three-ranked: watched, then a person's started work, then background, each oldest first; the waiting rows in Activity are listed in that rank, then oldest first (a library's share, the attached-first rule and the loaded model, which the lane also weighs, aside), not by creation. While a try's page waits for the lane the try's own row says "Waiting: <the page's reason>" and is listed as waiting, reading running only once the page starts (`jobs.person_is_waiting(db, job_id)`). A job already running is never preempted. Pinned by `test_person_started_work_goes_first_5820.py`. *Test (cited for the guard, 2026-11-18):* `fichero-server/tests/unit/jobs/test_person_started_work_goes_first_5820.py`.
- `activity.window.waiting-looks-waiting` — **[PARTIAL]** (#5839) **Built 2026-10-19 (app), not yet seen:** a row that has not started looks it: a grey clock and grey "Waiting: <reason>", no progress count and no ticking timer (`ActivityMonitorRow.looksWaiting`: the engine lists the row as waiting; a running job that waits for the lane, Kraken or memory is listed so by its `waiting_on`, set when the wait starts and cleared when it ends, never by the words of its reason). The table's default order is running work first, then waiting work in the engine's list order, which is the lane's pick order (`activity.throttle.try-ahead-of-bulk`), then the rest newest first. Pinned by `ActivityWaitingLooksWaitingTests`.
- `activity.foreground.open-jumps-the-queue` — **[PARTIAL]** (#6352, engine half and the Preview built under #6442; owner 2026-11-03) engine and app. What the person has OPEN jumps the engine's queue of background work. "Open" is one of three things, each reported by the app: a page or image shown in the Preview (and, for a folder shown as its canvas, list or table, the pages visible in that pane); a folder open in the browser (its visible rows); and a run whose results the person is looking at in Activity or the Reader (its pages). The app reports the set with one call, `PUT /api/activity/foreground` `{client, items: [{subject, rank}]}`, sent on every selection change after a 300 ms settle and again every 30 s as a heartbeat; the engine marks every WAITING job whose subject is in the set as foreground (the existing `watched` rank of `activity.throttle.watched-first`, with a `foreground_rank` beside it) so each lane picks it before person-started and background work, oldest first within the same rank. Looking at a thing creates no job: foreground reorders what is queued (a thumbnail, the working rendition, the enhancement steps, Find Regions and Find Lines, a reading) and never starts work the person has not asked for. Work already running is never killed or pre-empted; a heavy lane steps aside for a foreground page the way it already does for a person's page (`activity.throttle.person-heavy-first`). Acceptance: with 40 pages' thumbnails and readings queued as a background run, opening page 23 in the Preview makes page 23's waiting thumbnail the next pick on the images lane and its waiting reading the next pick on the model lane, with the running job finishing first; a page with nothing queued gets no job; the call returns 200 within 50 ms and carries no library work. *Decided here:* build on `watched` and the three-ranked pick (`activity.throttle.try-ahead-of-bulk`), not a fourth queue, because the ranks, their QoS and their Activity wording already exist and the gap the watched-first line names is exactly "an opened page". *Built 2026-11-16 (#6442):* `PUT /api/activity/foreground` (`api/routes/system/activity.py` `put_foreground`, `execution/jobs.py` `set_foreground`), the `foreground_rank` column and the lane's pick by it; the app reports only the Preview's page and its neighbours (`fichero/fichero/Views/Activity/PageInViewReporter.swift`, from `ContentView+RootLayout.swift`). *Test:* `fichero-server/tests/unit/execution/test_page_in_view_first_6442.py::test_the_waiting_rows_of_the_page_in_view_are_ranked_in_step_order_and_nothing_else_moves`, `::test_the_lanes_next_pick_is_the_page_in_view`, `::test_the_route_ranks_and_answers_how_many`. Owed: the browser's visible rows and a run open in Activity or the Reader as foreground sources.
- `activity.foreground.order-is-the-views` — **[PARTIAL]** (#6352; step order and the Preview built under #6442) engine and app. Within one open thing the jobs run in the order the view needs them: for a page, the thumbnail, then the working rendition, then the enhancement steps in the suite's order, then Find Regions, Find Lines, then the reading (the pipeline order the kinds already declare, `KINDS`); across the pages of a view, the visible pages first in reading order, then the nearby ones (the page before and the five after in the Preview; the next screen of rows in a browser), the app's `rank` saying which. Acceptance: with a folder of 100 pages shown as a table scrolled to rows 30-45, the foreground set carries those rows ranked 0-15 and rows 46-60 after them; the images lane's next picks are the thumbnails of rows 30-45 in order; in the Preview on page 23 with its neighbours' readings queued, page 23's reading runs, then 22, then 24-28. *Decided here:* one page before and five after, because people page forward; a browser sends one screen ahead, because a scroll settles in under 300 ms. *Built 2026-11-16 (#6442):* waiting jobs of a page in view are ranked by view place then step place in `KINDS` order (`execution/jobs.py` `_apply_foreground`, `_step_order`); the Preview sends the page, the one before and the five after (`fichero/fichero/Views/Activity/PageInView.swift`). *Test:* `fichero-server/tests/unit/execution/test_page_in_view_first_6442.py::test_the_waiting_rows_of_the_page_in_view_are_ranked_in_step_order_and_nothing_else_moves`. Owed: the browser's screen of rows and its screen ahead.
- `activity.foreground.drops-back-when-moved-on` — **[PARTIAL]** (#6352; the engine half built under #6442; the app's report of its set and its heartbeat have no Swift test yet (the build order owes `ForegroundReportTests.swift`)) engine. When the person moves on, the earlier item's promoted jobs drop back to the rank they had: the next `PUT` from the same client replaces that client's set, and a client that has not reported for 90 s (three missed heartbeats: the window closed, the app quit, the Mac slept) loses its set; a job stays foreground while ANY client still names it, and a job that was watched for another reason (a handed-in page of a person's run, a person's own small change) keeps that. Running work is untouched by a drop-back. Acceptance: open page 23, then page 60: page 23's still-waiting jobs lose the foreground mark and page 60's gain it on the same call; close the window: after 90 s nothing of that client's is foreground; a page named by two windows stays foreground until both move on; a handed-in run page that was also open stays watched after the person moves on. *Built 2026-11-16 (#6442):* a client's next set replaces its last and a set not reported for 90 s lapses (`execution/jobs.py` `set_foreground`, `expire_foreground`, `FOREGROUND_EXPIRES_SECONDS`); the rank is its own column, so `watched` and running jobs are untouched. *Test:* `fichero-server/tests/unit/execution/test_page_in_view_first_6442.py::test_the_waiting_rows_of_the_page_in_view_are_ranked_in_step_order_and_nothing_else_moves` (page 60 replaces page 23), `::test_a_page_two_windows_name_stays_first_until_both_move_on_and_a_quiet_client_lapses`, `::test_an_engine_restart_leaves_no_stale_rank`.
- `activity.foreground.background-never-starved` — **[PARTIAL]** (#6352; built under #6442, one test owed) engine. Foreground work never starves the rest: on every lane, one pick in four goes to the oldest non-foreground job that is runnable while foreground work waits, and a background job that has waited longer than five minutes behind foreground work is taken on the lane's next pick as if foreground, once. The person's own run keeps its place in the person-started rank; a bulk run keeps moving. Acceptance: with a 1,000-page background run queued and the person paging through the Preview continuously, the run advances at least one page per four lane picks on each lane, and no waiting page of it is older than five minutes behind foreground picks; a lane with no foreground work picks as today. *Decided here:* one in four and five minutes, because the owner's rule is "never starved forever" and a page a person opens must still feel instant; both are constants a test pins and a ruling can move. *Built 2026-11-16 (#6442):* after three foreground picks one goes to the oldest non-foreground job (`execution/jobs.py` `FOREGROUND_PICKS_BEFORE_ONE_OTHER` = 3), and a job aged five minutes behind foreground goes next once (`_aged_behind_foreground`, `FOREGROUND_AGE_SECONDS` = 300). *Test:* `fichero-server/tests/unit/execution/test_page_in_view_first_6442.py::test_a_bulk_run_behind_the_page_in_view_still_advances_one_pick_in_four`. Owed: a test pinning the five-minute age.
- `activity.foreground.shown-in-activity` — **[GAP]** (#6352) app and engine. The Activity window shows the jump: a promoted waiting row's state reads "Next: open in Preview" (or "open in the browser", "its run is open"), the lane's waiting rows are listed in pick rank (`activity.throttle.try-ahead-of-bulk`), the window's queue summary says "N for what you're looking at, M more" while foreground work waits, and a row that dropped back reads as it did before. The Preview's own page shows nothing new: the thumbnail, rendition or reading simply arrives sooner. Acceptance: open page 23 with its reading queued: its row in Activity reads "Next: open in Preview" within one refresh and sits first among the model lane's waiting rows; the summary line counts it; move to page 60 and page 23's row reads "Waiting" again. a11y ids: `activity.row.foreground` (the state text), `activity.summary.foreground`.
- `activity.lane.no-wait-on-a-job-that-will-not-run` — **[PARTIAL]** (#5845, #6203) heavy work queued after thumbnails waits for them (`activity.lane.thumbnails-first`), so a thumbnail job that will never run must not hold it: on opening a project every thumbnail job waiting or set aside whose thumbnail file already exists ends `done` (`settle_made_thumbnails`), and Stop on a failed or set-aside job ends it `cancelled` (Delete and Stop work on it; a cancelled job offers nothing, `test_a_cancelled_set_aside_job_offers_nothing`). A restart is all it needs. The false "queue stalled" alarm is #5807. `test_stuck_thumbnail_waiters_5845.py`. **PARTIAL (#6203):** a thumbnail job left `running` that no lane thread of this engine runs (a worker that died or hung) no longer holds the gate: the lane scan sets it back to `waiting` after 60 s (`requeue_orphaned_first`; on open `resume` already did). `test_thumbnail_claims_requeued_6203.py`. NOT covered, not reproduced from code: a lane thread that is itself stuck (blocked in the database) still holds its slot and the gate behind it; a lane held for another project ("work in another project is running") is not released; a project release refused for a workflow run whose threads are all terminal; pages with no thumbnail file and no job are not re-queued.
- `activity.lane.one-model-hold-holds-handed-in-pages` — **[OK]** (#5934, built under #5939: `_next`'s hold applies to the attached rows too) (distinct from activity.lane.one-model-at-a-time: this is the hold for pages a run hands in) The one-model hold holds a page a run hands in, so two background runs on different heavy models do not swap per page; a person's page still goes first. *Test:* `fichero-server/tests/unit/jobs/test_a_run_does_not_juggle_models_5939.py::test_a_handed_in_page_of_another_model_waits_while_the_loaded_models_work_is_queued` (#5934's repro: Kraken loaded, a Kraken page in the gate, one handed-in VLM page waiting: nothing is picked). Built: the whole behaviour (`fichero-server/tests/unit/jobs/test_a_run_does_not_juggle_models_5939.py`, passes). Not built: nothing.
- `activity.window.one-row-per-kind` — **[OK]** (#5839) Activity lists ONE row per kind of queued work per project (a recipe run and a try keep a row each), with the whole queue's total and what is done of it ("Make thumbnails: 12 of 41", `done` since its oldest queued job was queued); the row reads Running only while a job of the kind is really going (not waiting on the lane, Kraken or memory), else Waiting. `test_person_started_work_goes_first_5820.py`. *Test (cited for the guard, 2026-11-18):* `fichero-server/tests/unit/jobs/test_one_heavy_when_memory_tight.py`.
- `activity.window.queue-summary` — **[PARTIAL]** (#5839) **Built 2026-10-19 (engine; the app's line waits on the route regen):** `GET /api/activity/jobs` carries `summary`: what is done, what is left across every kind's row, and about how long is left, from each kind's measured median time per item (its latest 50 finished); the time is absent when nothing queued has been measured, never guessed. `activity.window.expands-to-pages`: `GET /api/activity/jobs/kind/{kind}/items` lists a row's queued jobs in the order the lane picks them, running first, paged. `test_queue_summary_and_items_5839.py`.
- `activity.set-aside-said-once` — **[OK]** (#5844) a job set aside after its interruptions says it once and short, with no clock: "Stopped 3 times by the engine stopping; set aside. Resume to carry on." (a row stored before reads "Interrupted 3 times: …" and still offers Resume); a job held behind a set-aside thumbnail says "Waiting for thumbnails (set aside)" and does not repeat the reason. `fichero-server/tests/unit/jobs/test_set_aside_said_once_5844.py::test_a_set_aside_reason_is_one_short_sentence_with_no_clock`, `::test_the_row_still_offers_resume_and_a_row_stored_before_still_does`, `::test_a_job_waiting_on_a_set_aside_thumbnail_does_not_repeat_its_reason`. *Test (cited for the guard, 2026-11-18):* `fichero-server/tests/unit/jobs/test_set_aside_said_once_5844.py::test_a_set_aside_reason_is_one_short_sentence_with_no_clock`.
- `activity.throttle.hand-started-waits-for-memory-and-heat` — **[PARTIAL]** (#5358, #5862) a run a person
  started by hand waits only for memory and heat, never for battery or for the person being at
  the Mac, and its row says which it waits for. Built: a page a person waits for is held only by
  memory pressure and a serious thermal state (`fichero-server/tests/unit/jobs/test_throttle.py`); Find Regions in a hand-started
  run and in a Set Up try holds the same way (`fichero-server/tests/unit/recipes/test_a_hand_started_regions_run_waits_only_for_memory_and_heat_2026_10_20.py`). Still a gap: it is pinned
  below the public surface (see "Pinning"), and the window shows no waiting reason.
- `activity.throttle.one-heavy-when-memory-tight` — **[PARTIAL]** (#5622) while this Mac's memory
  pressure is at warn or above, the heavy lanes (the model lane and the images lane) run **one job at
  a time between them**, whatever started it and in whichever project: the images lane drops to one,
  and neither lane starts a job while the other runs one. A row held so says "Waiting: memory is
  busy, so heavy work runs one job at a time: <what runs> is running". Work started with *Start*
  obeys it too. Before: two projects' "Processing imported pages" ran together (thumbnails on the
  images lane, embeds on the model lane) at pressure warn and 312% CPU. Pressure warn does not hold
  work outright (#5524); it only stops heavy work running side by side. Built (2026-10-09):
  `execution/jobs.py` `_Scheduler._claim`, tested with the real lanes (`fichero-server/tests/unit/jobs/test_one_heavy_when_memory_tight.py`).
  Not yet seen in the app.
- `activity.throttle.use-means-slower` — **[OK]** (#5819, owner rulings 2026-10-19) ONE rule for the Mac being used, a
  build, battery, memory and heat, taken by every caller from `throttle.decide` (Find Lines, the lane scheduler,
  derivatives, embeddings, training, Kraken's threads, the machine state; `why_wait` is its holds). *Run
  automatically* keeps working while the person uses the Mac **or a build runs** (`throttle.a_build_is_running`:
  xcodebuild, swift-build, swift-frontend, clang, what runs only while compiling, one `pgrep`, never Xcode merely being
  open): slower, at the lowest priority (background QoS, few threads), never held. Background work holds fully only on
  the Mac on battery or in Low Power Mode, memory pressure, or a serious thermal state, and the waiting line says which
  ("Waiting: the Mac is on battery", "Waiting: memory is tight", "Waiting: the Mac is hot"). Work a person started (a run
  they Started, a try, a watched job; the RUN's starter decides, not each page's own row: an import's own recipe run,
  a synced folder and a kept export are background) goes flat out: fast priority, every core, no waits for use or a
  build; memory and heat hold it, and the Mac on battery slows it (balanced) and says so ("The Mac is on battery:
  going slower"). Leaving the hold resumes. This supersedes the "input in the last 30 s" hold below
  (`fichero-server/tests/unit/jobs/test_using_the_mac_means_slower_5819.py::test_leaving_the_hold_resumes`, `::test_a_build_slows_background_work_and_never_holds_it`, `::test_each_of_the_three_holds_background_work_with_its_sentence`; `fichero-server/tests/unit/jobs/test_one_throttle_rule_5819.py::test_every_caller_gives_the_same_hold_slow_or_fast_answer`; `fichero-server/tests/unit/jobs/test_kraken_never_waits_on_use_or_build_5819.py::test_a_person_started_run_over_3_pages_finishes_without_waiting_on_use_or_a_build`, `::test_on_battery_slows_a_person_started_run_and_says_so_but_does_not_stop_it`). Low Power Mode reads as "on battery" (`throttle.battery_or_low_power`, `fichero-server/tests/unit/jobs/test_activity_jobs_get_off_the_loop.py::test_a_battery_reading_never_blocks_a_running_loop`).
  - *Amended 2026-10-20 (owner ruling).* An import's AUTOMATIC Kraken reading, while the Mac is used or a build runs, goes at the middle priority (utility QoS) and keeps the same few threads, not at the lowest class; the lowest class was far too slow for the one job an import always starts (the old measurement was about 18 times slower for Kraken, `fichero-server/scripts/bench_priority_qos.py` re-measures it). All other automatic work stays at the lowest class. Built (engine): `kraken_runtime.set_page_priority` lifts only a page that would have run at background and was not started by a person, via `compute_preferences.apply_to_this_thread(lift_to_utility=True)`; the page's log line prints the class it really got (pinned by `fichero-server/tests/unit/jobs/test_automatic_kraken_runs_at_utility_5819.py::test_automatic_kraken_while_the_mac_is_used_is_utility_with_few_threads`).
  - *Note 2026-11-08 (#6384).* An image operation job queued or run with no starter is recorded as a person's (`started_by` "person", no longer "ui"), as the other person literals are, so this one rule decides every `started_by` literal. Test: `fichero-server/tests/unit/api/test_image_operation_job.py::test_a_job_asked_for_with_no_starter_is_a_persons`.
  - *Note 2026-11-08 (#6446).* The polled queries are cheap on a large library: `/api/stats` counts committed documents instead of hydrating every row, and `/api/stats` and the Start plan (`/api/recipes/project/start`) are kept until the library announces a change (at most 15 s), answer `304` to a caller holding the current `ETag` (the tag also changes every 15 s and with each engine run, so a 304 never outlives the ceiling or a restart), and a poll over 1 s logs a warning naming the library. Tests: `fichero-server/tests/unit/api/test_poll_cache_6446.py::test_stats_answers_304_to_the_current_etag_and_200_after_a_change`, `::test_a_poll_over_a_second_warns_with_the_library`, `::test_the_start_plan_answers_304_to_its_current_etag_until_the_library_changes`. Left: the app and a paired Mac still send the polls (send `If-None-Match`, no polling from a hidden window, a remote client polling less and batching its startup requests): Swift and the host/remote path (lane-sharing).
  - *Note 2026-11-09 (#6446).* A window nobody can see does not poll: the jobs read waits at least 30 s while the app is hidden or every window is covered or minimised (`ActivityStore.jobsPollWait`, pinned by `ActivityReconnectTests.aWindowNobodyCanSeeWaitsAtLeastThirtySecondsBetweenJobsReads`). The other pollers, `If-None-Match` from the client and a slower, batched remote client are still open. Seen only through the unit test.
  - *Note 2026-11-09 (#6446, later).* The app's client sends `If-None-Match` on the tagged pollers (`GET /api/stats`, the recipes Start plan) and a `304` comes back to the caller as the held `200` (`ConditionalGetMiddleware`, keyed by path and library; pinned by `ConditionalGetMiddlewareTests`, run with `swift test` in `fichero-api-client`). Still open: a slower, batched remote client, and the connected-versus-disconnected measurement.
- `activity.throttle.power-heat-memory` — **[PARTIAL]** (#5358) background lanes slow
  or wait in Low Power Mode, on low battery, under serious thermal state or memory pressure, and
  say so; no setting. Built (2026-10-04): the local-model lane holds a background job while
  macOS's memory pressure is at warn or above, the thermal state is serious, the Mac is on battery
  or in Low Power Mode, or there was input in the last 30 s; the row says which ("Waiting: memory
  is tight", "Waiting: you're using the Mac") and the job runs when it clears. A page a person is
  waiting for waits only for memory and heat (`execution/throttle.py`,
  `fichero-server/tests/unit/jobs/test_throttle.py`). A long job checks at its own boundaries: training on this Mac holds
  at every batch while the Mac is in use, hot or on battery, and lets memory go when it is tight
  (`fichero-server/tests/unit/jobs/test_training_on_this_mac.py`). Still a gap: slowing rather than waiting, and the other lanes.
  **[OK]** (#5685) a recipe step that reads pages inside the run (Find Regions) checks before each page: while
  the throttle holds it, the run's row says so and holds, Stop still heard. What holds is the RUN's starter's (not the
  page row's): a run a person started by hand (and a Set Up try, which a person presses and watches) waits only for memory and heat,
  and on battery goes on slower and says so (#5819); a background run is also held by battery ("Waiting: the Mac is
  on battery") and slowed while the Mac is used (Fable review 2026-10-19 #4, ruled by the manager;
  `fichero-server/tests/unit/recipes/test_a_hand_started_regions_run_waits_only_for_memory_and_heat_2026_10_20.py`); between pages it counts pages, not folders ("Finding regions: 3 of 92 pages"). Before, the row said
  "Running step find-regions: 0 of 1 folder done" while `machine.why_wait` said wait (the 2026-10-11 MCP walk);
  `fichero-server/tests/unit/recipes/test_regions_step_waits_and_counts_pages_5685.py`.
  **[OK]** (#5702) a long job that stops to wait (memory tight, the Mac in use) is always looked at again: its
  project stays on its lane though a scan while the job ran (its row `running`, nothing else waiting) had
  forgotten the project as idle. Before, the lane's thread then ended and the job waited for an unrelated wake;
  training on this Mac failed to resume about 1 run in 5
  (`fichero-server/tests/unit/jobs/test_training_on_this_mac.py`).
  **[OK]** (#5654) a job waiting for memory on the model lane names its own model and that model's own need:
  a call to a model on this Mac's model server its need ("Qwen2.5-VL 3B (OCR) needs about 3.9 GB …"), or,
  with that model already loaded, one more read's margin; a Kraken page "Kraken needs about 2.5 GB …". Before,
  every job said Kraken's floor ("Kraken and the other local models need about 2.5 GB", seen during an MLX
  step on the 2026-10-10 demo). `throttle.model_need`; tests:
  `fichero-server/tests/unit/jobs/test_memory_wait_names_its_model_5654.py`.
  **[OK]** (2026-10-11) a deliberate wait is not a stall: the import queue's watchdog ("Processing imported pages
  stalled at N of M") says nothing while the throttle holds background work, whose rows already say why, and looks
  again a minute later (`derivatives._arm_stall_watchdog`; seen when the queue sat at "Waiting: you're using the
  Mac" and was called stalled every minute). Test: `fichero-server/tests/unit/jobs/test_deliberate_wait_is_not_a_stall.py`.

#### E. Durability

- `activity.relaunch.only-running-work-resumes` — **[OK]** (#6584, owner 2026-11-13) what a library open takes up again
  (`jobs.resume`) is exactly the work that was RUNNING when the engine stopped and that nobody cancelled or deleted:
  such a row goes back to waiting ("Interrupted; carries on", set aside after `MAX_ATTEMPTS`, as before). Everything
  else keeps its state: a failed row stays failed with its reason and offers Restart, and is never run again by itself; a
  cancelled row stays cancelled; a waiting row waits (it was queued and not withdrawn); a row deleted in Activity
  (`cleared_at`) that was still waiting, paused or running ends cancelled ("Deleted by you") instead of coming back; a
  pause asked before the quit is still a pause after it: a recipe run that was pausing at its next step, parked on its
  paused step run ("Paused with its run") or paused between steps reads `paused` after the open, with its own words
  (a pausing one now "Paused by you"), and only Resume lets it go. Before: the recipe run's pause was a flag in memory
  (`execution/cancellation.py`), so the open put the row back to waiting and the lane carried the run on, whether a
  person or the spend cap had paused it. The open's recovery of stranded pages (`queue_derivatives`, `arrived=False`)
  no longer queues a document whose derivative already failed (`derivative_error`): it said why, and its Restart runs it;
  before, it failed again at every launch. Acceptance: rows left running, pausing, parked, paused between steps,
  failed, cancelled, waiting and deleted at quit; after `resume` only the running one is waiting, the three paused ones
  are paused, the failed one is failed with its reason, the deleted ones are cancelled and unlisted; a pending document
  with `derivative_error` gets no job at open while one without does. Test:
  `fichero-server/tests/unit/jobs/test_relaunch_resumes_only_running_work_6584.py`.
  **SUPERSEDED the same night (owner 2026-11-13, 22:50):** even the work that was running at quit does not carry on by itself;
  the open pauses it with "Stopped when Fichero quit" and the launch alert asks (`activity-pane.md`
  `activity.launch.nothing-starts-one-alert`). The failed, cancelled, deleted and derivative halves of this bullet stand.
- `activity.durable.reopen-leaves-live-jobs` — **[OK]** (review 278) a job a lane thread is running ends only when the
  engine does. Opening a library again (`resume`) leaves every job a lane thread of this engine is running alone: its
  row stays running, an attached Kraken page is not cancelled and no row is reset to waiting or set aside; only an engine
  restart ends them, and the next open then settles them (`activity.durable.queue-is-rows`). The release of a stale
  lane holder is gone, as it could free a lane under a running thread; a lane's holder in the waiting words is named
  only while its row is running. Pinned by
  `fichero-server/tests/unit/jobs/test_only_a_running_job_holds_a_lane.py` (reopening during a live attached page leaves it
  running and the lane held; the waiting words name only a running holder).
- `activity.durable.queue-is-rows` — **[PARTIAL]** (#5357) the task queue and batches
  persist rows; the derivative queue uses `Status.pending` as its queue (`db/manager.py:222-243`);
  ingest, chains, downloads, the re-embed thread and reindex are in memory. Built (2026-10-03):
  the derivative stages and the correction re-embed are rows in `jobs`, and an import's stages
  survive a quit (`fichero-server/tests/unit/jobs/test_derivatives_on_the_lane.py`). The open-time `Status.pending` re-queue stays for libraries
  imported before; it no longer runs anything twice. Still a gap: ingest tasks, chains, downloads,
  reindex.
- `activity.durable.enqueue-with-the-change` — **[PARTIAL]** (#5357) the job a change
  implies is written in the change's own transaction. Built for the correction re-embed
  (`ActionRegistry.invoke`, `fichero-server/tests/unit/jobs/test_job_queue.py`) and an import's derivative stages, which commit or roll
  back with the documents (`fichero-server/tests/unit/jobs/test_derivatives_on_the_lane.py`).
- `activity.durable.lease-not-fail` — **[PARTIAL]** (#5357) after a crash or quit, an
  interrupted job goes back to waiting and resumes. *Quit — built 2026-10-18:* a quit records each live run that has a checkpoint
  `paused` and the next open resumes it (`activity.run.quit-pauses`); a paused run is not swept on reopen
  (`activity.durable.paused-stays-paused`). *Crash — built 2026-11-21 (#6732, owner: interrupted runs resume from the launch
  alert):* a run that was `running` or `accepted` when the engine died, and has a checkpoint, is held `paused` at the next
  open, not flipped to `failed`; the launch alert lists it and its Continue resumes it in place from its last finished page
  (`activity.launch.nothing-starts-one-alert`). Only a resume that cannot proceed fails it, with the reason. A run with no
  checkpoint is still failed "Interrupted: the engine stopped at HH:MM" and offers to read its pages not done as a new run
  (`compute.run.interrupted-on-start`, #5555). Not yet: seen in a live soak on a scratch engine.
- `activity.durable.dies-with-the-engine` — **[OK]** (2026-10-11) when the engine dies mid-job (killed, not closed),
  nothing reads "running" after it starts again: on the project's open a queued job (an import's page, a model
  download, a recipe run) goes back to waiting, "Interrupted; carries on", and is taken up again from its own
  checkpoint; one interrupted three times is set aside, failed, saying what interrupted it and when, with
  `failed_at` and Resume (`POST /api/activity/jobs/{id}/retry`, which puts the same row back to waiting: one row,
  no `failed_at`); a workflow run reads failed, "Interrupted: the engine stopped at HH:MM, before this run
  finished", and offers its pages not done. Checked live on a scratch engine killed during an import, a recipe run
  and its workflow step (the recipe run carried on and could then be stopped). Fixed with it: the model download's
  and Find the Documents' runners were not registered when the queue first looked after a restart, so their rows
  waited with no runner, named by their id and with no Resume (`jobs._KIND_MODULES`, guarded). Pinned by
  `fichero-server/tests/unit/jobs/test_a_job_that_dies_with_the_engine.py`.
- `activity.retry.one-row` — **[OK]** (2026-10-11) Restart on a failed row (`POST /api/activity/jobs/{id}/retry`) runs it
  again and Activity still shows one row: a queued job's row goes back to waiting with the same work, its
  `failed_at` cleared; a failed or stopped workflow run is run again over the pages it did not do, with the same
  workflow and model, as a new run (the answer's `id`, with `replaces` naming the old run) that takes the old one's
  place in the list (`workflow_execution.core.read_again`, shared with Read Again). Before, Restart on an interrupted
  workflow run's row was refused as "work a workflow run handed in", though the row was the run. Pinned by
  `fichero-server/tests/unit/jobs/test_retry_is_one_row.py` and `test_a_job_that_dies_with_the_engine.py`.
  A retried run reads with the nodes (their settings, provider and model) the original run ran with, kept on its
  record, not with the workflow as it is stored now: a workflow edited after the failure is not what Restart runs, and a
  recipe step's settings carry over, so the retry has the same reader as the recipe and joins a live read of the same
  pages rather than reading them again (`activity.run.one-live-read-per-page`, #5848). The record keeps a node's id,
  tool, label, settings, inputs and provider and model names; anything else on a node is not carried.
- `activity.run.one-live-read-per-page` — **[OK]** (#5848) A page is read by one live run at a time. A run of the same
  workflow with the same reader (every node's settings, the provider and the model) on pages a live run reads
  joins that run for those pages: a Start, a Restart or a resumed recipe step does not read them again, and reads
  only the rest if the live run covers some of them; a start that is wholly covered answers with the live run.
  A recipe step waits for the run it joined, then reports its outcome, naming the run by its workflow. A paused run
  is not live (Pause then Start reads), and a different model or setting is a different read, never joined. Matched
  by the page ids each run recorded: a run started on a folder and one on its pages do not match.
  Pinned by `fichero-server/tests/unit/recipes/test_one_live_read_per_page_5848.py`.
- `activity.durable.paused-stays-paused` — **[PARTIAL]** (#5357; #5919 fix built, test unrun: [OK] when the M4 is green) a paused job is still
  paused after relaunch. Holds for rows in the `jobs` table (`fichero-server/tests/unit/jobs/test_job_queue.py`) and,
  since 2026-10-08, for workflow runs: the reopen sweep and the interrupted-run marking take only
  running and accepted runs, a paused run is listed in Activity as paused, and its Resume carries on
  from its checkpoint (`fichero-server/tests/unit/jobs/test_durable_5357.py`). A page waiting for the lane when its run is paused is paused with it, never recorded as that page's error, even when the run's pause flag is already cleared (`fichero-server/tests/unit/jobs/test_a_paused_waiter_is_paused_not_failed.py`). The same holds for a page of a run's parallel fan-out that the pause cut short, whether it waited for the lane or was in the middle of its read (#5919, found by the M4 on 2026-10-20: 5 runs in 6 resumed with a page never read, the run "completed", its two cut pages recorded as errors): it raises the pause, so the checkpoint keeps it as not done and Resume reads it; only a page that finished is skipped on Resume. A page already reading when the pause lands is not cut off: the pages that were only waiting for the lane hold their pause until every page still reading has finished (up to ten minutes), so its paid result is kept with the checkpoint and Resume reads each page once (M4 2026-10-20: with the pause raised at once the in-flight page was read again, 4 calls for 3 pages). A Stop while the pause waits ends the run at once. At the ten-minute cap the page still reading is cut off and read again on Resume (a second paid call): the cap, not the rule. Not built: Activity saying "pausing: waiting for N pages to finish" while the pause waits (the row reads Paused only when it has settled). Test: `fichero-server/tests/unit/workflows/test_pause_keeps_finished_pages_5919.py` (no timing: the pages are driven by events). The REAL runner honours this end to end (#5932, Fable runner review 2: the runner returned from its event stream at the first event after a Pause, which cancelled the pages mid-read, so Resume read them again and their lane rows said "Its run had ended"): while pages of a fan-out are still reading, the runner keeps driving the stream, and records the run as paused only when the fan-out has raised the pause (or no page is reading). Pinned by `fichero-server/tests/unit/workflows/test_runner_pause_keeps_reading_pages_5932.py` (through the real runner; not yet run).
- `activity.durable.run-deletable-after-a-crash` — **[OK]** (#5644) a failed run from a session the engine did not close cleanly can be deleted or cleared, and the project stays usable. Deleting it used to raise DuckDB's FATAL "Failed to delete all rows from index" on a stale index and shut the database for the session. Pinned by `fichero-server/tests/unit/db/test_saved_is_found_after_a_crash.py::test_a_failed_run_can_be_deleted_after_the_engine_was_killed`.
- `activity.durable.poison-item` — **[PARTIAL]** (#5357) an item that fails three times is
  set aside with its reason and the job carries on. Built: a queued job interrupted by a quit or
  crash goes back to waiting and is set aside after three (`fichero-server/tests/unit/jobs/test_job_queue.py`); a job that raises fails
  at once, with its reason.
- `activity.durable.nothing-twice` — **[PARTIAL]** (#5357) a job whose kind, subject and
  inputs fingerprint already finished is skipped; today the derivative stages happen to be
  idempotent and the NLP stage skips marked pages, while re-running a workflow has three different
  behaviours (`safety/undo-trash-rollback.md`). Built: queuing a page whose stage is already waiting
  reuses that job (`fichero-server/tests/unit/jobs/test_derivatives_on_the_lane.py`); a paused run resumed after a
  relaunch does not read again the page it read before the pause (`fichero-server/tests/unit/jobs/test_durable_5357.py`).
  Still a gap: the inputs fingerprint, and a per-kind check that each queued kind is safe to run twice.

#### F. Automatic processing

- `activity.auto.on-add` — **[PARTIAL]** (#5362) on import, thumbnails and
  embeddings always run; the NLP draft only behind a setting that is off by default
  (`nlp_draft.py:61`); Kraken never runs at import despite the 2026-09-04 ruling. Since 2026-10-07
  the project's recipe runs on an import after Start (`activity.auto.on-add-from-recipe`).
- `activity.auto.on-add-from-recipe` — **[OK]** (→ #4950, #4951) what runs when a source is added is
  what the project's recipe lists, after the first yes. Built by `runner.material_arrived`:
  `source.onboard.just-do-it`, `source.onboard.auto.runs-by-itself-honoured`,
  `source.onboard.auto.on-add-refusal-said` (`source/models-chains-and-projects.md`), tested in
  `fichero-server/tests/unit/recipes/test_every_step_runs_to_spec.py` and `test_run_visible_to_spec.py`.
- `activity.auto.what-runs-by-itself` — **[PARTIAL]** (#5362) the project says, in one engine
  read the app and MCP can show, what runs by itself on an import and on a correction, each kind of
  work with whether it runs and why. Built (2026-10-08, engine): `GET /api/recipes/project/automatic`
  (`runner.what_runs_by_itself`), read from the same gates the import and the correction use
  (pictures and search always; the NLP draft and the re-read of names by the Ingestion setting; the
  recipe's steps by its first yes, purposes, What runs by itself and the Start plan, a skipped step
  with the plan's why); an import after Start runs exactly the steps it names
  (`fichero-server/tests/unit/recipes/test_what_runs_by_itself_5362.py`). Still a gap: the app's setup
  and Activity do not show it.
- `activity.auto.reembed-on-change` — **[OK]** (#5360) a reading or segment change
  re-derives the page text and re-embeds it. Built: the re-embed is a queued job written in the
  change's own transaction (`activity.correction-reembed-visible`, `actions/page_text_cache.py:366-376`).
  A direct text edit (`PUT` of `page_content`) queues the same job instead of embedding on the request
  (`fichero-server/tests/unit/jobs/test_text_edit_reembed_is_a_job_5360.py`).
- `activity.auto.reextract-on-change` — **[PARTIAL]** (#5361) after a person
  corrects a page's text, its entities and claims are remade from the corrected text. Built
  (2026-10-03): where the library reads names automatically, a correction takes back the page's
  untouched NLP draft through the audited purge and reads it again; the draft records the text it
  read (`nlp_text_sha`), so unchanged pages and the open-time resume never re-read; a re-run
  extraction workflow misses the cache on changed text
  (`fichero-server/tests/unit/api/test_names_follow_a_correction.py`,
  `fichero-server/tests/unit/workflows/test_cache_key_follows_the_page_text.py`). Built
  (2026-10-08): the re-read is a job of its own, `read-names-again`, queued in the change's own
  transaction by a reading correction and by a direct text edit (no more daemon thread), one
  waiting job per page, shown in Activity and held by the pause; nothing is queued where the
  library does not read names (`fichero-server/tests/unit/api/test_names_follow_a_correction.py`).
  Still a gap: claims from LLM workflows are not withdrawn when the workflow re-runs.
- `activity.derived.names-its-inputs` — **[PARTIAL]** (→ #4925, #5360) pictures,
  search entries, vectors and word analysis name what they were made from (`source.derived.recomputable`);
  claims name their page and offsets but not the text version; entity mentions and NLP drafts name
  nothing.
- `activity.derived.stale-is-marked` — **[PARTIAL]** (#5360) a change marks exactly
  the rows derived from it stale, with the reason, and the Inspector shows "out of date" on them
  until they are remade. Built: the engine reports which stored vectors are stale and why
  (`text-changed`, `model-changed`, `not-embedded`) from the stored text and model
  (`fichero-server/tests/unit/db/test_stale_vectors_marked_5360.py`). The entity Inspector response carries it as `stale_reason`
  (`fichero-server/tests/unit/api/test_routes_entity_inspector.py`). Still a gap: the Mac Inspector does not show
  "out of date" yet, and other derived rows (claims, mentions) have no marker.
- `activity.derived.coalesced` — **[OK]** (#5360) many corrections to one page
  make one recompute job after a short quiet period. Built: one waiting job per kind and page
  (`fichero-server/tests/unit/jobs/test_job_queue.py`); the page's re-embed waits QUIET_SECONDS and each correction pushes it later
  (`fichero-server/tests/unit/jobs/test_reembed_waits_for_a_quiet_period_5360.py`). Built 2026-11-28: the names re-read job (`read-names-again`) waits for the same quiet period and is pushed later by each correction (`page_text_cache.queue_reread_names`; the same file, `test_the_names_reread_waits_for_the_same_quiet_period_and_is_pushed_later_too`; 2 passed on the worker Mac, with `fichero-server/tests/unit/jobs/test_job_queue.py` 15 passed).
- `activity.derived.person-work-kept` — **[PARTIAL]** (#5361) a recompute withdraws
  only untouched machine rows; a row a person curated is kept and flagged with old and new excerpt.
  Built: the purge removes only draft rows nobody checked, linked or annotated (and keeps an entity
  another page's claims name); every surviving claim is marked `text_changed_at`. Still a gap: the
  old and new excerpt, and showing the flag in the Inspector. Ruling (2026-10-03): machine rows
  are deleted through the audited purge for now; a reversible `withdrawn` claim state is an option
  to add later. **Built:** (#8610) a corrected page's re-read gives a purged entity its old id back when the new text still holds its name and type (claims repointed, aliases kept), so ids a person's links point to survive; test `fichero-server/tests/unit/workflows/test_entity_ids_stable_across_rerun_8610.py`.
- `activity.derived.recompute-is-one-step` — **[GAP]** (→ #5245) a recompute's swap is one recorded
  step with its run id and can be taken back.
- `activity.redo.one-way-per-step` — **[PARTIAL]** (#6231; folder menu built under #6170; run-system review 2026-10-27, approved 2026-10-27) one control redoes a recipe
  step on pages already done: Redo this step on Set Up's stage page and on the run's stage row, which is
  `runner.enqueue(redo=[step])` on the project or the folder (built in the engine as Start's `redo`; the project's setup lists the steps a folder can run again,
  `api/routes/system/recipes.py` `RedoStep`, `redo_steps`; the app's folder menu "Run a Step Again on This Folder",
  `FocusedCommandButtons+Recipe.swift`); the row
  says it runs on done pages and why. What redoes by itself on a change stays as built: the re-embed and the
  names re-read after a correction (`activity.auto.reembed-on-change`, `activity.auto.reextract-on-change`). *Test:* `fichero-server/tests/unit/recipes/test_step_rerun_on_folder.py::test_one_step_runs_again_on_one_folder_as_a_new_pass`,
  `::test_the_steps_to_run_again_come_with_the_project_not_a_plan`, `fichero/Tests/Unit/general/Models/RecipeSetupStoreTests.swift`.
  Owed: the control on Set Up's stage page and on the run's stage row, and the row saying it runs on done pages and why.
- `activity.run.trashed-pages-leave-the-run` — **[PARTIAL]** (#6232; run-system review 2026-10-27, approved 2026-10-27; see
  `safety.trash.dependants-go-with-their-source`, `safety.trash.put-back`,
  `recipes-run.journey.run-again-on-what-was-missed`) a queued page whose document is in the Trash ends
  `skipped`, "Skipped: the page was moved to the Trash", and the run goes on; a page mid-read finishes and its
  result stays hidden with the page, so Put Back costs no model pass, embed or thumbnail; the summary counts the
  skipped pages under that reason and offers Run again on what was missed, which after Put Back reads only what
  was not done. Built: delete is soft and keeps every derived row and job row (`documents.py:3223`), Put Back
  queues nothing (`:3321`), a Start after the delete plans live pages only (`Database.unit_of_work_ids`), the
  derivative stages skip a trashed page (`derivatives.py:771, 858, 984, 1048`). Not built (INFERRED, no
  `deleted_at` check in `execution/jobs.py`, `workflows/builder.py`, `vision_base.py`): a Kraken, served-model or
  fan-out page already queued keeps reading a trashed page, and Activity says nothing of the Trash. Built since
  (#6232): a page handed to the lane whose document is in the Trash when the lane claims it is never read; its row
  ends `cancelled`, "Skipped: the page was moved to the Trash" (`jobs.TRASHED_PAGE`), and the caller skips it as a
  stopped page, so the run goes on. Left: a stored page job (not handed in); the run's summary counting those pages
  under that reason with Run again on what was missed. *Test:*
  `fichero-server/tests/unit/jobs/test_trashed_page_leaves_the_run_6232.py`.
- `activity.run.cloud-batch` — **[PARTIAL]** (#6233, #6234; ruled 2026-10-27, answering the report's decision 5) a recipe
  step runs in the cloud BY DEFAULT, with a per-step choice of local or cloud on Set Up's stage page, and the cost
  of each step is shown beside its time (`recipes-run.timing.cost-per-step`, #6234). A step a person is not waiting
  for goes to the provider's Batch API where the provider has one (half price, answered within a day), said on the
  row; a provider without one is called page by page, and the network lane's width is the provider's stated limit,
  not four. Built: a cloud step is the same run model (a row on the
  network lane per page or call, `llm/__init__.py:1636-1646`, four at once per Mac with a provider share, its
  cost on the row); a batch-only model is refused (`workflows/validation.py:337`). Where the line is drawn
  (lines local, the text steps to the cloud when the local pace is slow) is answered by the ruling above: cloud by
  default, local by choice per step; the recipe's step kinds that have no cloud form (lines, regions) stay local.
  The line (owner, 2026-10-27): finding lines stays local (Kraken); Read, Translate, Names, Statements and Catalogue
  default to cloud. Built (#6233): `recipes/assemble.py` `CLOUD_DEFAULT_JOBS` picks the cheapest adequate cloud model for
  translate, names, statements and catalogue where the pages may leave and a key is set, even when a local model fits
  (the reason says so and that choosing another model keeps the pages on this Mac); Correct still prefers a fitting
  local model; the per-step choice and per-step cost already exist. Parked 2026-11-02 (open question): the Batch API for the text steps (Translate, Names, Statements, Catalogue) is not built. Page reads batch today (`llm/provider_batch.py`'s seam sits in `llm.vision` only). A text step's capture run answers calls with stand-ins and relies on `is_capturing()` guards that exist only in `vision_base` and `observability/episodes`, so capturing a text step would save junk readings unless every text tool's write path is guarded first; its calls go through `chat` / `chat_structured` / `translate_text` (structured outputs need their own stand-ins). Unverified: all of it, and cost and replay against a real provider key. Order when taken up: guard sweep, seam on the text entry points, Translate, then the structured steps, then a real-key run. Left: the provider's Batch API, the network
  lane's width at the provider's stated limit. Read's default is already the spec's own reader choice
  (`source.recipe.reader-pick-from-the-material`): handwriting that may leave with a frontier key reads in the cloud; printed
  and typescript stay on Kraken or the local reader, as that line says.
- `activity.recipe.declares-automatic` — **[GAP]** (→ #4950) a recipe lists the job kinds that run on
  add; the dependency graph comes from the job kinds' declared inputs, never written twice.

### Workflow runs inside the one job model

A review of the workflow runner on 2026-10-01 read it end to end, ran the scheduled path, and
timed Kraken on this Mac. This section says what a workflow run becomes in the job model, lists the
runner's defects as behaviours that must hold, and gives the order to fix them in. Server paths
are relative to `fichero-server/src/fichero_server/`.

#### What a workflow run becomes

- **A run is a parent job** (`kind = workflow`). It carries what `workflow_runs` carries today: the
  definition snapshot, the resolved scope, the chosen model, the estimate and the usage.
- **Each step is a child job** (`kind = workflow-step`), one per graph node.
- **Each page in a fanned-out step is a grandchild job** (`kind = page`, or the step's own kind
  such as `find-lines` or `read`), with `(kind, subject, inputs_fingerprint)` as its key. A page
  job writes its output and marks itself `done` in one transaction. On resume a `done` page is
  skipped. This key replaces the node cache, so it is keyed on the text and image the page reads,
  not on the file's path and time or on the workflow and node ids.
- **The jobs table, not LangGraph, is the record** of progress, state and resumption. LangGraph
  stays inside a run as the graph engine: `build_graph`, `Send` fan-out, cross-step state in the
  DuckDB checkpointer, and `interrupt()` for review steps. Because finished pages are rows, the
  checkpointer only needs cross-step state: keep the last checkpoint per run, delete them all when
  the run is done.
- **Leases, not a sweep.** The run job holds a lease while its worker lives. On launch a run whose
  lease has lapsed goes back to `waiting` and re-enters through the resume path, with its snapshot
  and its chosen model; a `paused` run stays `paused` (section 5).
- **Progress is written on purpose.** The per-item callback that today checks pause and cancel
  becomes "update the page job, renew the lease, check pause and cancel". The Activity row, the
  trace and the SSE stream are views of job rows and `job.updated`, not of a replay buffer.
- **Pages flow between steps.** A page goes on to the next step as soon as its last step is done,
  within the residency rules of section 4: the model is loaded once, work is grouped by model, two
  heavy models run together only if both fit, and steps overlap only when they use different
  processors.

**What is deleted.** Six ways to execute a workflow become one, the runner, entered through one
enqueue:

| Today | Becomes |
|---|---|
| the runner (`execution/runner.py`) | **kept**: the one path, writing jobs |
| batch items (`execution/batch.py`, its own `astream` loop) | a batch is a parent job whose children are run jobs; its tables stay only as a migration source |
| the legacy chain executor (`execution/chaining.py` → `workflows/executor.py`, and `/chains/{id}/execute`) | deleted; a chain is a workflow (#4949) |
| chain steps run one after another through the runner (`api/routes/workflow/chains.py`) | a chain is a workflow, so a step is a step job |
| `builder.execute_workflow` (`workflows/builder.py`), used by schedules and triggers | deleted; a schedule or trigger enqueues a run job |
| a sub-workflow's `ainvoke` with no checkpointer (`workflows/subworkflow.py:466-468`) | a child run job of the step that called it, so pause, cancel and the record reach it |

Also deleted or folded: the three cancel registries and two pause registries (the runner's
`_running_workflows` flag, `execution/cancellation.py`, the batch's own events) become job rows and
one in-process wake event; `_generate_workflow_python_code` and the mermaid diagram built per run
go (the diagram is drawn on demand from the snapshot); `recover_stale_runs` failing runs is
replaced by lease expiry; the app's client-side chain loop `runStagedChainClientSide`
(`ContentView+WorkflowBar.swift:166-242`) goes, since it is logic outside the engine and a second
code path.

#### G. Workflow runs: defects

- `activity.run.review-step-pauses` — **[PARTIAL]** (#5371, #5429) a review step pauses the run and
  waits for the person's answer, and the answer reaches the tool when the run resumes. Built
  (426fd3e8f): LangGraph's interrupt passes the node wrapper untouched, the runner settles a run
  whose stream ends on an interrupt or a breakpoint as paused ("awaiting_review", with the
  question), and resuming with the answer continues from the checkpoint
  (`fichero-server/tests/unit/workflows/test_review_step_pauses_the_run.py`). Still a gap: the test
  builds the graph by hand. Pinned through the routes too: a run started with `POST /execute` settles `paused`,
  and `POST /threads/{id}/resume` with an answer delivers it to the tool and completes
  (`fichero-server/tests/unit/workflows/test_review_step_pauses_through_the_routes_5429.py`). Still a gap: the
  question reaching the app on the stream's `pause` event is not pinned (#5429).
  (Corrected 2026-10-04: this line said BROKEN after #5371 had landed.)
- `activity.run.scheduled-runs-execute` — **[OK]** (#5372) *Built (2026-10-04): a schedule's run and a file
  trigger's runs start through `runner.start_run` (`runner.run_and_wait`), the way a run by hand
  does, with their record, steps, usage and job row (`started_by` schedule or trigger), on the
  engine's background loop rather than the request's; and a file trigger fires at all (its
  watcher's thread asked for an event loop it did not have, which ended the watcher, and an
  extension named with its dot matched nothing) (`fichero-server/tests/unit/jobs/test_scheduled_and_triggered_runs.py`).* a scheduled or file-triggered run
  executes through the same path as a run started by hand.
- `activity.run.resume-once` — **[OK]** (#5373) resuming a run that is already running is
  refused with 409, so two clicks never start two workers on one checkpoint thread; pinned by
  `fichero-server/tests/unit/workflows/test_resume_once_5373.py`.
- `activity.run.resume-default-workflow` — **[OK]** (#5373) a paused run of a shipped default
  workflow resumes: resume finds the workflow as `/execute` does, falling back to the default; pinned by
  `fichero-server/tests/unit/workflows/test_resume_default_workflow_5373.py`.
- `activity.run.resume-from-snapshot` — **[OK]** (#5373) a run resumes on the graph it started
  with, built from its own snapshot (`workflows/resume_snapshot.as_started`: the snapshot's nodes and edges over the stored
  workflow, so an edit made while paused changes nothing under the checkpoint); pinned by
  `fichero-server/tests/unit/workflows/test_resume_from_snapshot_5373.py`.
- `activity.run.resume-keeps-model` — **[OK]** (#5373) a resumed run uses the provider and model the person chose when it started, read from the run's own snapshot; pinned by
  `fichero-server/tests/unit/workflows/test_resume_keeps_model_5373.py`.
- `activity.run.batch-off-the-request` — **[OK]** (#5374) *Built (2026-10-04): a batch runs on a worker
  thread of its own and its event stream follows it, so a client that disconnects stops listening, not
  the batch; each item is a run started by `runner.start_run`, the way every run by hand starts, with its
  run record, steps, usage and timeline; the batch is a job whose children are its runs; and the
  batch routes use the library's own database (they used the app's, where no workflow is) (`fichero-server/tests/unit/jobs/test_batches_are_jobs.py`).* a batch runs on the engine's work
  path, not on the API's event loop, survives the client disconnecting, and writes a run record per
  item.
- `activity.run.stop-reaches-sub-workflows` — **[OK]** (#5375) *Built (2026-10-04): a sub-workflow's run is
  linked to the run that called it (`cancellation.link_child`), so the parent's Stop and Pause reach
  the child's checks; a page of the child waiting for a lane is held by its parent's row too; and
  the child is a run row under the step that called it, its steps and pages under it (`fichero-server/tests/unit/jobs/test_sub_workflows_are_child_runs.py`).* Stop and Pause reach a
  sub-workflow.
- `activity.run.stop-reaches-economy-htr` — **[OK]** (#5375) Stop (and Pause) take effect between
  files in economy HTR: each file is read off the run's event loop and the step checks for a stop or pause before the next
  (`workflows/tools/economy_htr.py`); pinned by `fichero-server/tests/unit/workflows/test_economy_htr_stops_5375.py`.
- `activity.run.stop-reaches-in-flight-calls` — **[OK]** (#4402; #5392 and #5375 closed) Stop ends an
  in-flight Kraken page or model call rather than waiting for it. Before 2026-10-03 nothing passed cancellation
  into a Kraken page or a model's HTTP call; the waiters are now `execution/jobs.py` `_stop_the_page` and `lane_slot`.
  Built (2026-10-03): Stop reaches a Kraken page still waiting for the lane: its row is cancelled
  ("Stopped by you") and the step ends as stopped, not as a file error (#6005, built: a system stop with no known stopper reads "Stopped")
  (`fichero-server/tests/unit/jobs/test_kraken_on_the_lane.py`). Built (2026-10-20, unrun): a model call already RUNNING (a hosted
  or local model's page, which holds its slot while its body awaits the answer in the caller's loop) ends when its run is stopped:
  while the call runs, a guard task in that loop looks at the run's in-memory stop signal (`cancellation_requested`; it never
  queries DuckDB on the loop) every `STOP_POLL_SECONDS`, cancels the awaiting call, and `lane_slot` raises `WorkflowCancelled`; the
  slot's row ends `cancelled` ("Stopped by you"), not `failed`, the slot is released (the next page starts), and the guard ends with (#6005, built: a system stop with no known stopper reads "Stopped")
  the call, never outliving the slot. A stopped CLOUD call still books its cost on its row: when no usage came back it is booked as
  an estimate (kind `stopped`, `estimated`, a floor of `STOPPED_CALL_INPUT_TOKENS` = 1,000 input tokens: the provider never said
  what it billed and the prompt's size is not known at the lane), so a Stop never hides spend; when usage did come back, that is the
  figure, and the row's log says so in words ("booked as an ESTIMATE, a floor of 1000 input tokens, not what it billed"). A callee that swallows the cancel and returns normally still ends in the stop (the guard's `fired` flag is checked after the call too). LIMIT: the cancel closes only OUR side of the request; a local model server may keep generating for a while after a Stop, so the next page on that server can queue behind the abandoned one (nothing here stops the server) (`fichero-server/tests/unit/jobs/test_stop_ends_a_running_call_5392.py`). Built (2026-10-28): a Kraken page already running
  is not waited for (C code on a thread: it cannot be interrupted): Stop raises `WorkflowCancelled` in its waiter at once, its
  result is dropped (the page wrote nothing; its caller saves what it returns), and the page ends on the lane inside Kraken's own
  page gate, so memory is never doubled (`jobs._stop_the_page`, both lane waiters); economy HTR's Kraken page carries its run, so
  Stop reaches it, and its per-file catch passes a Stop or Pause on rather than calling it the file's error
  (`fichero-server/tests/unit/jobs/test_kraken_on_the_lane.py`: `test_stop_does_not_wait_for_a_page_already_running`,
  `..._from_a_thread_either`, `test_stop_reaches_economy_htrs_kraken_page`). LIMIT: the stopped page's CPU goes on until it ends.
- `activity.run.record-keeps-all-history` — **[OK]** (#5376) a long run's record keeps every
  step and page from the start: the event hub keeps every event but the log lines for the saved timeline
  (`WorkflowEventHub.record`), while a late viewer's replay stays the newest 2,000; pinned by
  `fichero-server/tests/unit/execution/test_record_keeps_all_history_5376.py`.
- `activity.run.log-is-bounded` — **[OK]** (#5376) a run's log is bounded in memory and
  appended, not rewritten. *Built 2026-10-18:* the log is a `BoundedLog` (`execution/run_log.py`: the first 200 and the latest
  1,800 lines held, the middle counted; a node boundary appends only the lines since its last flush; the final text says
  how many it leaves out); the node-boundary append was built in #5645; pinned by `test_run_log_bounded_5376.py`.
  The `complete` frame carries each final-state value only when its JSON is within 2,000 characters, else its size
  (`run_log.bounded_final_state`; the same test file). The full state stays on the run's checkpoint. *Test (cited for the guard, 2026-11-18):* `fichero-server/tests/unit/execution/test_run_log_bounded_5376.py`.
- `activity.run.checkpoints-pruned` — **[PARTIAL]** (#5376) only the last checkpoint per run is
  kept, and all are deleted when the run is done. *Built 2026-10-18:* the run path's checkpointer is built with
  `keep_last_only`, so a save drops the thread's earlier checkpoints and their writes (`workflows/checkpointer.py`;
  `test_checkpoints_pruned_5376.py`); thread history then lists one checkpoint. *Not built, and not safe to build yet:*
  deleting the last one when the run is done. Tried and reverted 2026-10-18: the last checkpoint is the run's final state, and
  it is read after the run is done, by the status route's `current_state` (the review-step test checks the answer reached the
  tool through it, `test_review_step_pauses_through_the_routes_5429.py`), by the run's account (pages done, failures) and by a
  group run's member pages (`test_run_on_any_level_5604.py`). Deleting it needs each of those to read the saved final state
  instead; until then one checkpoint per run is what is kept (it is what bounds the growth). Resume reads the last checkpoint
  of a paused run (#5373).
- `activity.run.live-run-never-evicted` — **[OK]** (#5376) a live run is never dropped from
  the engine's run registry: the cap evicts only runs that have exited (`execution/runner.py`
  `_cap_workflow_state_registry`); pinned by `fichero-server/tests/unit/workflows/test_live_run_never_evicted_5376.py`.
- `activity.run.quit-pauses` — **[PARTIAL]** (#5357) quitting pauses running runs at their next
  boundary, and they carry on at the next launch. *Built 2026-10-18 (engine):* on shutdown each live run with a checkpoint on
  disk is recorded `paused` (`runner.pause_live_runs_for_shutdown`, before the streams close), and a paused run is not swept on
  reopen (`activity.durable.paused-stays-paused`), so it waits for Resume; pinned by `test_quit_pauses_runs_5357.py`.
  *Built (engine):* the quit records the reason (`runner.QUIT_PAUSED_ERROR`) and the library's next open resumes the runs that
  carry it, clearing the reason first so a later pause by a person is left for Resume; a resume that fails leaves the run paused
  with why (`activity.resume_quit_paused_runs`; `fichero-server/tests/unit/workflows/test_quit_paused_runs_resume_5357.py`).
  **SUPERSEDED in part (owner 2026-11-13 night, #6584):** the quit still pauses the runs, but the next launch does NOT resume them:
  nothing starts by itself at launch; the person is asked once (`activity-pane.md` `activity.launch.nothing-starts-one-alert`).
  `activity.resume_quit_paused_runs` is kept but resumes nothing when the launch calls it (no runs named); it resumes only the
  runs the person chose in the alert's Continue (`api/routes/system/activity.py` `continue_after_quit`); pinned by
  `test_launch_resumes_nothing__continue_resumes_only_the_chosen_runs_the_quit_paused` (`fichero-server/tests/unit/workflows/test_quit_paused_runs_resume_5357.py`).
  The quit then waits up to `runner.BOUNDARY_GRACE_SECONDS` (1 s; the app kills the engine soon after) for each asked run to reach
  its boundary and settle `paused`; one that does not is covered by the `paused` record (`test_quit_paused_runs_resume_5357.py`).
  *Not built:* a step that runs longer than the grace is still cut at exit, so its checkpoint is the last one written.
- `activity.run.cache-keyed-on-content` — **[PARTIAL]** (#5360, #5361) a step re-runs when the
  text or image it reads has changed, and is reused when it has not, in any workflow. Built
  (2026-10-03): a text-reading step's key carries a fingerprint of the page's current text, so a
  correction re-runs extraction; image readers keep the file key
  (`fichero-server/tests/unit/workflows/test_cache_key_follows_the_page_text.py`). Still a gap: the
  key includes the workflow and node ids, so the same page and model in another workflow is never
  reused.
- `activity.run.one-way-to-run` — **[PARTIAL]** (#5374, → #4949; the remaining gap, one chain per detached run (create, execute-steps, delete), is tracked in #4949 until the clerk files its own issue) every run, whether by hand, batch,
  chain, schedule, trigger or sub-workflow, goes through the runner and writes jobs. Built
  (2026-10-04): by hand, a batch's items, a schedule and a file trigger all start through
  `runner.start_run` (`fichero-server/tests/unit/jobs/test_batches_are_jobs.py`, `fichero-server/tests/unit/jobs/test_scheduled_and_triggered_runs.py`); a sub-workflow runs inside the
  step that called it, as a child run of it in the job table, reached by its Stop and Pause
  (`fichero-server/tests/unit/jobs/test_sub_workflows_are_child_runs.py`). **Built 2026-10-20 (engine):** a chain's `/execute` and `/execute-steps` start the same way: each step a real run of the runner, in list order, under a `chain` row in Activity ("Chain run") with the step runs as its children; Stop on that row (or `DELETE /api/chains/executions/{id}`) stops the steps not yet started and asks the run in flight to stop (`fichero-server/tests/unit/jobs/test_a_chain_is_a_run_with_its_steps_under_it_2026_10_20.py`, `fichero-server/tests/unit/api/test_routes_chains.py`). The old executor's graph semantics (conditions, `entry_step`, output mappings) are not applied by `/execute` any more: the steps run in list order, as the workflow bar's chain always has, and a chain that uses any of them is refused in words (422) rather than run in a different order. A step stopped by a person ends `cancelled` with no error (not failed), and the chain row carries no failure reason. App (needs compile): the bar's own chain no longer falls back to a client loop (an engine without the step route, or no open project, is said in words: `fichero/Tests/Unit/general/Services/ChainStepExecutionServiceTests.swift`); still broken: the concurrent detached runs (`launchDetachedRun`) use the client loop, because the engine's one persisted "Workflow Bar" chain cannot carry several at once; the fix is one chain per detached run (create, execute-steps, delete), not tonight (#4949).
- `activity.run.where-and-estimate` — **[GAP]** (#5240) before a run starts, the person can see where
  it can run (this Mac, Hugging Face, ACENET, a cloud model) and, for each, its time to run, cost
  and greenhouse gas, each measured, estimated or unknown, never invented. For a whole volume the
  same figures come from `source.onboard.routes-for-the-volume`; `compute.job.choose-where` is the
  chooser and cites this line.
- `activity.run.account` — **[OK]** (#5555, #5498 ruling: Activity is the run's account) a run's status
  and its row in Activity read one account (`workflows/run_account.py`): pages done, failed and left;
  each failed page with its reason (and whether it was read twice); what a page is waiting for (a memory
  wait says "Waiting: memory is tight: … needs about X GB, this Mac has about Y GB free"); the time left
  at the run's own pace; the engine's and the model servers' peak memory (so far, while it runs);
  interrupted, with when the engine stopped; and the offer "Read the N pages that failed". The run's
  node in `GET /api/activity/jobs/{run}` counts its pages from it, and `GET /api/activity/jobs` lists a
  running or failed run with it; the run's status (`/threads/{id}/status`) carries the same `account`.
  Before, Activity read the run's saved timeline and showed a ten-page run as "running, total 0" while
  only the status counted pages. The Activity row shows the failures, the wait, the estimate, the peak
  memory and a *Read the N pages that failed* button (`compute.run.read-failed-again`).
  Tests: `fichero-server/tests/unit/jobs/test_run_account_5555.py`; the row's words,
  `ActivityTableTests` (Swift, `testActivityRunAccount_*`).
  **[OK]** (#5654) one count of failed pages: the account and the job tree said pages_failed 0 and failed 1
  for one run (2026-10-10 demo). In the tree a page's row read again (after a passing cause) counts once, by
  its last attempt, as the account counts it; and the account reads the per-page results of a step that read
  all its pages in one call (not fanned out), so a page that step failed is counted and listed. Tests:
  `fichero-server/tests/unit/jobs/test_run_failures_one_truth_5654.py`.
  **[OK]** (#5654) a recipe run's status points at the step it is running: while a step runs, its
  `child_id` is the step's own job (the recipe run's newest job not yet ended) and a workflow step carries
  that run's account (before, both were null until the step ended). Tests:
  `fichero-server/tests/unit/jobs/test_recipe_status_points_at_running_step_5654.py`.
- `activity.window.icons-names-info` — **[OK]** (#5560) every row of the table shows an SF Symbol for its kind
  (a run, a step, a page, a model load, training, other work) beside its name and one for its state
  (running, waiting, paused, failed, stopped, done) beside its state; a page is named by its file
  (a test page), from the `display_name` (with its `document_id`) the engine's tree gives each page's node (#5561's fields), never by its id (the id
  stays in the details); double-click opens the row's run log and details, and an ⓘ (`info.circle`) button at
  the far right of each row of a run opens the same. Tests: `fichero-server/tests/unit/jobs/test_run_account_5555.py`
  (the page's `display_name`); `ActivityTableTests` (Swift, `testActivityWindowIcons_*`). Not covered: the drawn table
  (no mounted-view harness).

#### H. Workflow runs: efficiency

These follow the residency rules of section 4 (load once, group by model, co-run only if it fits,
measure the processors). The timings are from the 2026-10-01 review on this Mac: Kraken segmenting
took 17–20 s a page on the CPU and was no faster on the GPU; about 10 s of that is single-threaded
line post-processing. For 200 handwritten pages the stages today add up rather than overlap.

- `activity.run.pipeline-pages` — **[GAP]** (#5370, #5358) a page moves to the next step as soon
  as its last step is done, so a CPU-bound Kraken step runs under a GPU-bound reading step and the
  first page is readable in about a minute. Today every step waits for all pages, because per-page
  streaming is built but behind a flag that is off (`workflows/builder.py:383-395`). Estimated
  saving on 200 pages: about an hour, 30–45% of the run.
- `activity.run.kraken-workers` — **[GAP]** (#5370) Kraken runs in two or three worker
  processes, each gated by the memory guard and each loading its models once. Today one process
  lock serialises every Kraken page (`llm/kraken_runtime.py:496`), and the segmenter and reader are
  reloaded on every page (`llm/kraken_runtime.py:579-588`, `:599`).
- `activity.run.lines-batched-per-call` — **[GAP]** (#5370) when a recipe reads Kraken lines with
  a vision model, several line crops (or the page with its line boxes) go in one call, with the
  local model server kept warm between steps. One call per line would be 25 calls a page.
- `activity.run.lane-cap-per-mac` — **[PARTIAL]** (#5358) *Built (2026-10-04) for vision pages: every page a cloud model
  reads is a job on the network lane, four at once for the whole Mac, shared by every run (`fichero-server/tests/unit/jobs/test_runs_are_jobs.py`);
  a local model's page holds the local-model lane. Built (2026-10-04) for text-model calls in a
  run too: each holds the same lane, cloud on the network lane, a model served on this Mac on the
  local-model lane (`fichero-server/tests/unit/jobs/test_text_calls_on_the_lane.py`). Built (2026-10-04): a share per provider: while another provider's
  call waits, one provider's calls hold at most all but one of the network lane's slots, so a
  provider stuck on a rate limit gives a slot to another's as soon as one of its calls ends; with
  no other provider waiting, it keeps the whole lane (`fichero-server/tests/unit/jobs/test_provider_share.py`). Its ceiling: a newcomer
  that arrives while one provider holds every slot waits for that provider's next call to end, which
  for a stuck call is as long as its timeout. Chat's calls take the same lanes and share the same cap
  (`fichero-server/tests/unit/jobs/test_chat_on_the_lane.py`). Still a gap: a provider's own stated rate limit.* the cap on concurrent model calls is one per
  Mac, shared by every run. Today it is per run: the semaphore is rebound to each run's event loop
  (`workflows/builder.py:91-127`), and three runs measured 12 calls at once against a cap of 4.
- `activity.run.utility-qos-bounded` — **[OK]** (#5358) heavy local work runs at utility QoS in
  a bounded lane, and yields to the person by holding the lane back. It never drops to background
  QoS, which measured about 18 times slower for Kraken (`llm/kraken_runtime.py:527-530`). Needs its test defined: a run at utility QoS with the Mac in use lowers its concurrency and finishes (manager 2026-11-23). Built: the behaviour was already in `compute_preferences.apply_to_this_thread` and `kraken_runtime.set_page_priority`; pinned by `fichero-server/tests/unit/jobs/test_automatic_kraken_runs_at_utility_5819.py::test_a_run_at_utility_with_the_mac_in_use_lowers_its_concurrency_and_never_drops_to_background` (passes). Not built: nothing.
- `activity.run.progress-on-purpose` — **[GAP]** (#5376) a run reports progress it writes on
  purpose (graph updates and explicit progress), not by translating LangGraph's every internal
  event (`execution/runner.py:305-316`, `:1677-1683`). Stage 9 note 2026-11-23: stays GAP. Not built: needs the owner's decision on the explicit-progress contract (what a node writes and where, in place of the runner's translation of every LangGraph event); a change to the runner's event loop with no agreed shape is not safe to guess.

#### I. The run list (folded from `ui/activity.md`, 2026-10-04)

`ui/activity.md` owned the run list's honesty. It is folded in here and deleted; its behaviours keep
their ids. The run list is `ActivityStore.rebuildRuns` (`fichero/fichero/Models/ActivityStore.swift`),
which merges live executions with each library's history and collects a library's load failure in
`runLoadFailures`; `ActivityViewHelpers.swift` renders it.

How the list is laid out (a live block per project, a background group, finished and interrupted runs in History) is
*Ruled 2026-10-19* (`activity.window.live-block`, `activity.window.history-group`); the assembly rules below stand.

- `activity.store-owns-run-assembly` — **[PARTIAL]** (#3231, #493) `ActivityStore.rebuildRuns` merges live
  and historical runs, sorts and dedupes; the view only renders `runs` and `runLoadFailures`. Pinned
  by fichero/Tests/Unit/general/Models/ActivityStoreRunsTests.swift (testRebuildRunsPatchesEachFreshRowIntoRuns,
  testLoadMoreRunsAppendsWithoutDisturbingExistingRows); the live-over-historical dedupe has no test of its own yet.
- `activity.load-failures-are-honest` — **[OK]** (#3231) a library's failure to load its history
  is collected into `runLoadFailures` and shown as a warning row naming the library, never dropped;
  pinned by fichero/Tests/Unit/general/Models/ActivityStoreRunsTests.swift
  (testActivityWindowHonestState_aFailedLoadNamesItsCauseAndClearsOnTheNextSuccess,
  testJobsPollRefusalReachesTheFooterAndClearsOnTheNextGoodPoll).
- `activity.change-events-patch-not-reload` — **[OK]** an activity change event updates the affected
  row in place; only a real domain mutation goes to the domain stores; neither bumps
  `refreshToken`. Pinned: `ActivityStoreTests.swift`, "folded change frame does NOT bump
  refreshToken (no wholesale run reload)" (`fichero/Tests/Unit/general/Models/ActivityStoreTests.swift:177`).
- `activity.spinner-reflects-process-liveness` — **[PARTIAL]** (#4346) a spinner means the run is
  alive and working now; after a run stops, its row has been seen keeping a spinner. Built (2026-10-28, Swift uncompiled
  here): the project's run strip spins only while its run is running (`ProjectRunStrip.spins`); a paused, waiting or stalled
  run stays on it, live and not closable, under a still symbol (`fichero/Tests/Unit/general/Models/ProjectRunStripTests.swift`,
  `testOnlyARunningRunSpins_aPausedWaitingOrStalledOneStaysOnTheStripStill`); a pause in the polled jobs list wins over a
  tree read still saying running, so a paused run never spins (`effectiveState`,
  `testAPauseInTheListShowsAsPaused_neverAsASpinningRun`; Swift, needs compile). Owed: the observation #4346 asks for (stop a
  running workflow and watch every Activity row settle).
- `activity.stale-runs-settle-across-restarts` — **[OK]** (#4384, #5357, #6732) a run that died with its
  process is settled at the next launch, and a paused or resumable run is not. Built (2026-10-08): a
  paused run is not settled (`fichero-server/tests/unit/jobs/test_durable_5357.py`). Built (#6732): a run the engine's stop
  cut off that has a checkpoint is held `paused` at the next open for the launch alert, not failed; one with no checkpoint is
  still marked interrupted, failed (`workflows/run_account.py` `_hold`, `held_at_open`;
  `fichero-server/tests/unit/api/test_interrupted_run_held_at_open_6732.py`).
- `activity.cancellation-boundary-generalized` — **[PARTIAL]** (→ #4402) Stop's check covers every
  per-item tool loop, and Pause shares it. Owned by `activity.run.stop-reaches-in-flight-calls`.
- `activity.standalone-window` — **[PARTIAL]** (#1264, #1559) a standalone Activity window, opened from
  the Window menu, independent of the library window. Built: the window exists
  (`Views/Activity/Window/ActivityMonitorWindow.swift`), a list of workflow runs across every open
  library. What it shows is `activity.window.table` and the behaviours under it (#5415).
- `activity.delete-by-workflow-run` — **[GAP]** (#1830) a run's outputs can be taken back without
  touching sources or other runs. Owned by `safety/undo-trash-rollback.md`, reached from the window as
  `activity.window.what-it-made`. Manager's ruling 2026-11-23 (manager): stays [GAP]; the window offers no take-back and calls no `entity.take_back_run` until `safety/undo-trash-rollback.md` (#1830) defines it.
- `activity.columns-move-into-activity-view` — **[GAP]** (#2277) a run's progress and state
  columns live in the Activity window, not in the workflow node editor. Answered by
  `activity.window.measures` and `activity.window.table` (#5415).
- `activity.step-click-jumps-to-comparison` — **[GAP]** (#2277) clicking a step opens a comparison of
  what it made. Undecided: comparison is now panes and a diff lens (`modes-to-panes.md`), so whether
  a step opens that is open question 11.

#### Migration order

Each step lands with the tests that pin it, under a new `jobs` test folder in the engine's unit
tests or beside the module.

1. **Fix the independent defects first.** None of these needs the job model. Let LangGraph's
   interrupt pass through the node wrapper and record the run as paused awaiting an answer; skip the
   missing-exit check when the last checkpoint has a pending interrupt. Stop the reopen sweep
   touching paused runs. Make resume refuse a live run, fall back to shipped defaults, rebuild from
   the snapshot and carry the model. Send schedules and triggers through the runner. Move batches
   off the request. Pins: `test_interrupt_pauses_not_fails`, `test_paused_survives_relaunch`,
   `test_resume_twice_is_refused`, `test_resume_default_workflow`,
   `test_resume_keeps_model_override`, `test_resume_uses_snapshot_not_edited_workflow`,
   `test_scheduled_single_run_executes` (a real `_run_single` on a stored workflow; it fails today),
   `test_batch_survives_client_disconnect`, `test_cancel_reaches_subworkflow_child`,
   `test_cancel_reaches_economy_htr_between_files`.
2. **Key the cache on content.** The input's text or image hash, the tool, the model, the prompt
   and the config; not the file's time, not the workflow or node. Pins:
   `test_cache_misses_on_corrected_text`, `test_cache_hits_across_workflows_same_inputs`.
3. **Add the jobs table** by growing `workflows/tasks.py`. The runner writes the run and step jobs;
   the per-item callback writes page jobs. Read-only at first: Activity reads it. Pin:
   `test_run_record_keeps_all_page_steps_beyond_2000_events`.
4. **Leases and resume on launch.** At start-up a run whose lease has lapsed re-enters through the
   resume path; done pages are skipped; checkpoints are pruned. Pins:
   `test_sigkill_mid_run_resumes`, `test_checkpoints_pruned_after_done`.
5. **Lanes.** One lane per resource for the whole Mac in place of per-run semaphores; Kraken worker
   processes; per-page streaming on and its flag deleted. Pins: `test_global_lane_cap_across_runs`
   (three runs never exceed the cap), `test_kraken_model_loaded_once_per_worker`, and a 20-page
   pipelined run with fake tools whose time is close to the slowest step, not the sum.
6. **Fold batch, chains and automation into jobs** and delete the dead executors. Pin: each entry
   point (hand, batch, chain, schedule, trigger, sub-workflow) produces the same job tree for the
   same workflow.
7. **Replace the event firehose** (`astream_events`) with graph updates and explicit progress.
   Pin: the job tree and the SSE stream match for one run, before and after.

**The test that matters most** is `test_sigkill_mid_run_resumes`: start a run over many pages in an
engine subprocess, kill it with `SIGKILL` mid-run, relaunch, and assert the run resumes, every page
is done exactly once, and no artifact is written twice.

### Proposed for the maintainer (compute per engine, 2026-10-27)

Written read-only by the compute-per-engine review (its per-engine answers, what is measured and what inferred, the
measurements to run and its ten decisions are under "The review's evidence" at the end of this section). Nothing here is approved yet.
The reworded lines above (`activity.lane.pages-at-once-sized-from-the-machine`, `activity.lane.kraken-threads-exit-clean`,
the sentence on `activity.lane.overlap-different-processors`) and the lines and build steps below take effect on the
maintainer's word; until then the ruled text of 2026-10-27 stands.

The rule in one paragraph: maxing a machine is not using every core. Each engine has its own knee, found by measuring
pages a minute on the machine it runs on and kept in a fit record per machine, step kind and model. Kraken's line
finder is Python and GEOS under the GIL around a small torch forward, and plateaus at two pages at once on the M4 Air in
processes as in threads (a shared hardware limit, not the GIL); Kraken's reader is torch that releases the GIL and
scales with its threads; spaCy is one pipeline that is neither thread-safe nor forkable here; an MLX reader is one model
on the GPU with its pages batched as sequences, bounded by memory not cores; the embedder is a forked child with ONNX
threads; a cloud call costs no cores and only needs the loop free. The core count and free memory are ceilings; the fit
is the answer; the grey line says both.

- `activity.lane.fit-learned-from-runs` — **[GAP]** (#5931; proposed 2026-10-27, decision 1 and 2 of the review) a fit
  record per machine, step kind and model (`compute.fit.<kind>.<model-id>` in the app settings: pages at once N, threads
  a page T, pages a minute, cpu-seconds a page, a page's peak bytes, when, and whether a run or a measurement made it)
  is learned from real runs, not from an idle calibration job: the first run of a model on a machine starts at the
  engine's prior, reads a window of about eight pages, then tries one step up (N + 1 at the same T, then T + 1 at the
  same N; never past N × T ≤ the performance cores, never past what free memory holds at the page's measured peak) for
  the next window, keeps a step only when pages a minute gain at least 10%, and stops at the first step that does not.
  Best is the most pages a minute; among configurations within 5% of that, the fewest cores, cpu-seconds a page the
  tie-break. Every window a step down (N or T one down, the fit untouched: a slow window under pressure is not a
  measurement) when the Mac is paging, thermal state is serious, it is on battery, or pages a minute fall more than
  10% under the fit; a step up only on a clean window and only at ≥10%; the fit is measured again when the core count
  or memory differs from the record's. While the Mac is in use the fit under the halved cores is a second record, so an
  in-use run does not re-learn. A cluster task or container keeps no fit. The run's grey line says the numbers and the
  source ("4 pages at once, 1 thread each; fastest measured on this Mac" / "2 pages at once; not yet measured on this
  Mac"). *Test (to write):* `test_compute_fit_learned_from_runs_5931.py` (to write, under `fichero-server/tests/unit/jobs/`) (a faked run
  whose windows gain 30%, 12% then 4% stops at the third; a window under paging steps down and leaves the fit; a 5%
  slower configuration with fewer cores is the one kept; the grey words).
- `activity.lane.torch-threads-set-once-per-plan` — **[OK]** (#6229; proposed 2026-10-27; built: `kraken_runtime.threads_each(cores, pages_at_once)`, set only when it or torch changes) the torch thread count is
  set once for a plan (N pages at once, T threads each, from the fit) when the gate's plan changes, never per page:
  `torch.set_num_threads` is process-wide, and today `kraken_runtime.py` ~1020-1035 sets it on every page from the
  pages inside the gate, so a page that entered alone at four threads drops to two when a second page enters and stays
  there after it leaves; `set_num_interop_threads` may only be set once, and the OpenMP and BLAS variables are
  `setdefault`, so only the first value ever holds. The per-page log line keeps saying the threads the page ran with.
  *Test:* `fichero-server/tests/unit/llm/test_torch_threads_set_once_per_plan_6229.py` (a fake torch
  records every `set_num_threads` call: two pages through the gate under one plan make one call; a plan change makes
  one more). #7197: the test now patches `kraken_runtime._kraken_call` and `_shim_cross_for_2d` too, so it never reaches the real kraken package.
- `activity.lane.embedder-forks-before-threads` — **[PARTIAL]** (#6237; proposed 2026-10-27, decision 3 of the review)
  a worker process the engine needs (the search embedder first; Apple Vision's worker the same way) is forked from a
  seed process that the engine forks once at start, before uvicorn's loop, LanceDB's background loop or any other
  thread exists, and that does nothing but fork on request over a pipe; never from the running engine. Today
  `RemoteEmbedder._start` forks the engine itself at first use, after those threads exist, so the child inherits a dead
  kqueue and LanceDB's loop in it dies with EBADF (the M4 106-page run). The shipped engine cannot spawn: its
  `sys.executable` is the sandboxed stub (`loaders/kreuzberg_cache._fork_worker`). Inside the child the embedder keeps
  `embed_threads` ONNX intra-op threads, one batch at a time. Built (2026-10-28) for the embedder: `main()` forks the
  seed (`embed_process.start_seed`) before it starts any thread (after only the `FICHERO_RUN_MODULE` CLI/MCP branch,
  which needs none); `RemoteEmbedder._start` asks it for a worker over a Unix socket, handing it the worker's pipe end
  (`socket.send_fds`) and the engine's environment; the seed forks `_serve`, answers its pid, lets the system reap it,
  and leaves when the engine's end closes, so a worker of a killed engine is re-parented and leaves as before. Without a
  seed (a test, a dev server not started by `main`) the engine forks the worker itself, as before. Test:
  `fichero-server/tests/unit/db/test_embedder_forks_before_threads_6237.py` (the worker is the seed's child, a crashed
  worker is asked of the seed again, `main` makes the seed before any thread). Apple Vision's worker (#5392) is forked
  the same way (`embed_process.fork_from_seed`, a named target run in the engine's environment as it is now; its stuck
  call still kills it and the next one is the seed's child again; same test file). *Not built:* a run in the shipped
  engine (owed: the M4 e2e with Search, booked).
- `activity.lane.ort-telemetry-off-before-fork` — **[OK]** (#6286) the engine sets `ORT_DISABLE_TELEMETRY=1` (assigned, not defaulted) when `db/embed_process` is imported, before the seed forks and before anything imports onnxruntime (fastembed in the embed worker, kreuzberg). ORT's telemetry starts a Network.framework path monitor on import, which SIGSEGVs in a forked child (the 2026.10.28 M1 Air crash). Built: `fichero_server/__init__.py` assigns it, and the package runs before any of its modules (`db/embed_process` included). Test: `fichero-server/tests/unit/db/test_onnxruntime_telemetry_off_in_forks_6286.py::test_the_engine_turns_ort_telemetry_off_even_if_inherited_on`, `::test_forked_child_imports_onnxruntime_and_exits_zero`.
- `activity.lane.spacy-threads-one-pipeline-each` — **[PARTIAL]** (#5956, #6236; proposed 2026-10-27, revised the same
  day from the explorer's measurement) spaCy pages run on threads, each thread with its own copy of the pipeline, never
  two threads on one `Language` object (not thread-safe: two pages on the one cached pipeline crashed, hence today's
  `_spacy_lock`) and never `nlp.pipe(n_process=…)` (spawn runs `sys.executable`, the sandboxed stub). Measured (M1 Air
  4P+4E, `es_core_news_sm`, one `nlp` a thread): 3152 docs a minute at 1 thread, 4550 at 2, 6790 at 4 (2.15x), about
  55 MB a copy. The thread count is the fit's N (`activity.lane.fit-learned-from-runs`; prior: the performance cores ÷ 2),
  bounded by memory per copy, on the embed lane, a person's step first at the turn (`knowledge/spacy_ner.py` `_turn`).
  The names step's time is not the parse but its writes (`activity.lane.writer-batched-per-page`, #6236). Built: one
  pipeline per language, the lock, the fair turn. Not built: the copies, the thread count, the per-copy memory bound.
  `nlp.pipe` batching inside one thread stays as `runtime.spacy.batched-and-off-the-loop` says (only if
  `fichero-server/scripts/bench_spacy_pipe.py` clears 1.5x). *Test (to write):*
  `test_spacy_threads_one_pipeline_each_5956.py` (to write, under `fichero-server/tests/unit/knowledge/`) (two pages at once run on two
  copies, never one; N follows the fit and the memory bound; no `n_process`).
- `activity.lane.opencv-threads-one-page-a-task` — **[GAP]** (#6192; proposed 2026-10-27 from the explorer's measurement)
  an image step on OpenCV (Cleanup's find page, crop, straighten, enhance; the derivatives) runs on threads, one page a
  task, with `cv2.setNumThreads(1)`, N from the fit's rule: measured (M1 Air 4P+4E) 124 pages a minute at one thread,
  285 at four, 406 at eight; cv2's own threads stop paying past two (1 × 4 = 200, 1 × 8 = 194); processes reach 343 and
  double the memory (3.85 GB against 2.06). The old code did the same with workers = max(2, cores ÷ 2) and model work on
  a 640 px copy. The fit's ceiling is the performance cores by the ruling; whether light image work may take the
  efficiency cores at background QoS (1.4x measured) is decision 9 of the review. *Test (to write):*
  `test_opencv_threads_one_page_a_task_6192.py` (to write, under `fichero-server/tests/unit/importers/`) (cv2 threads are set to one before
  the first page; N pages run on N threads; never a process).
- `activity.lane.mlx-one-model-batched-on-the-gpu` — **[PARTIAL]** (#5641, #5370; proposed 2026-10-27) a local MLX
  reader is one model served once in the engine (`llm/mlx_in_process.py`), its pages batched as sequences
  (`MLX_VLM_MAX_NUM_SEQS` = `reads_at_once_for`: half the Mac's memory less the weights, at the read margin, at most
  four), never a second copy of the weights: on unified memory the weights are the scarce thing and one decode step
  reads them once for every page in the batch. Its budget is GPU memory, not cores, separate from the CPU step's
  (`activity.lane.overlap-different-processors`). Built: one server, the sequence count from memory. Not measured:
  s/page at one, two and four sequences, and the cost of a Kraken page beside it (`fichero-server/scripts/mlx_order_proof.py`
  was written and never run; no MLX number exists in the tree). *Test (to write):*
  `test_mlx_one_model_batched_5641.py` (to write, under `fichero-server/tests/unit/llm/`) (a second load of the same model is refused in
  favour of the served one; the sequence count follows memory; the fit record is not consulted for a GPU step).
- `activity.run.records-what-it-chose-per-page` — **[PARTIAL]** (#6215, #6229; proposed 2026-10-27, after the manager's
  correction: a quiet M4 segments the 106 large pages in about 5 s a page and reads them in about 6 s; the morning's
  39 s a page overlapped a Time Machine restore) every run records, on each page's row and served with the run status,
  what it chose for that page: threads, QoS class, pages at once, the throttle's state (go, slow and why, hold and why),
  the fit's source (measured best, prior, stepped down and why) and the milliseconds its writes held the database, so two
  runs can be compared page for page. Today the per-page log line has threads and QoS, the `Threads:` note is in the
  call log only. Built: a running run's status serves `pages_at_once`, `pages_at_once_reason` (which hold makes it one) and
  `threads_each` (the threads the pages inside Kraken read on now) (`recipes/run_view.py`, `RecipeRunPagesAtOnce` in the app;
  `fichero-server/tests/unit/recipes/test_run_says_pages_at_once.py`). Owed: the record on each page's row, the QoS class, the
  throttle's state per page, the fit's source and the milliseconds its writes held the database. *Test (to write):* `test_run_records_what_it_chose_per_page_6215.py` (to write, under `fichero-server/tests/unit/recipes/`)
  (two faked pages under different throttle states serve different records; the record is on the page row).
- `activity.lane.fit-skips-a-busy-machine` — **[GAP]** (#5931; proposed 2026-10-27) a calibration window is not a
  measurement while the machine is busy with something else: the one-minute load average above the performance cores,
  `backupd`, `mds`, `mds_stores` or `photoanalysisd` busy (read as the build probe reads `xcodebuild`), or the Mac
  paging; such a window runs at the current fit, is marked "measured while the Mac was busy" on the page record, and is
  never stored as the best. *Test (to write):* `test_compute_fit_learned_from_runs_5931.py` (to write, under `fichero-server/tests/unit/jobs/`)
  (a window under a faked Time Machine restore leaves the fit untouched and says so).
- `activity.lane.compute-shown-graphically` — **[GAP]** (#6229; proposed 2026-10-27, the owner's addition) the compute
  choice is drawn, not written: one small view, in the project window's run strip (`ProjectRunStrip`, extending the
  pages-at-once words it already shows from `RecipeRunPagesAtOnce`) and in the opened run's details (live, and the last
  value once ended), in the idiom of the popover's Mac state row (`ActivityMacStateRow`: SF Symbols, `.caption`,
  `.secondary`, orange only for a problem, the full reading in help and in one accessibility label). It shows: one small
  square per core, performance cores first (filled while a page thread runs on it, outlined when free) and the
  efficiency cores after, always outlined; one page glyph per page in flight up to the fit's N, dimmed for a slot
  memory or the in-use rule took away; a short bar for the GPU share while an MLX step runs (sequences in flight over
  `reads_at_once_for`); and the fit's state: a seal mark when it is the measured best on this Mac, a down arrow in
  orange when stepped down with the cause's symbol beside it (paging, heat, battery, in use), a question mark while not
  yet measured. No text in the view beyond the two counts; the words are the accessibility label ("4 pages at once on
  4 of 4 performance cores, 1 thread each; measured best on this Mac" / "2 pages at once on 2 of 4 performance cores;
  slowed, the Mac is in use"). The engine serves the fields beside `pages_at_once` on the run status. The Activity
  window's rows are one line and do not get it; the Mac state row stays as it is. *Tests (to write):*
  `ComputeChoiceViewTests.swift` (to write, under `fichero/Tests/Unit/general/Views/Activity/`) (the label from each state; the core squares
  from P, E and threads in use; the dimmed slot) and `test_run_status_serves_the_compute_choice_6229.py` (to write, under `fichero-server/tests/unit/recipes/`).
- `activity.lane.writer-batched-per-page` — **[PARTIAL]** (#6236, #6212; proposed 2026-10-27, the owner's question on
  DuckDB's one writer) built (0549999af, `test_names_page_in_one_transaction_6236.py`): the names step writes a page's names in one
  short transaction under the upsert lane, and each vector is embedded once after it commits; not built: `save_many(new=True)` for fresh
  rows, and the page record's milliseconds held at the gate. As first written: every write of every page goes through one connection, one lock and one transaction gate per
  library (`db/manager.py`, `db/__init__.py` `transaction()`), so pages read side by side still save one at a time, and
  pages at once cannot help past the point where N × a page's write time nears one page's model time. For Kraken that
  point is far off (writes under 1% of a page, measured 2026-10-20: a few `db.save` calls a page); for the names step
  it is already here: `workflows/tools/_entity_writer.py` writes one autocommitted ON CONFLICT `db.save` per entity,
  claim, mention and match candidate (twelve call sites, tens of lock trips a page) against a parse of about a second,
  and #6236's 20-minute spin is a lookup against the growing entity table. Required: a page's results are handed to
  the writer as ONE batch per page and per step (one transaction, `save_many(new=True)` for fresh rows so DuckDB 1.5's
  ~32 KB per column per new ON CONFLICT row until commit is not paid, updates after), never a row at a time; a worker
  never holds the gate while a model runs; the page record says the milliseconds its writes held the gate
  (`activity.run.records-what-it-chose-per-page`). Not a writer thread: the one connection is already the serial point;
  fewer, larger transactions and the reads off the gate (#6178, built) are what help. Vectors already append once per
  batch outside the gate (`embed_many`). *Measure:* M8 under "The review's evidence" below
  (1000 single saves against one `save_many` on a scratch library; the page record's db column over an e2e run).
  *Test (to write):* `test_names_step_writes_one_batch_per_page_6236.py` (to write, under `fichero-server/tests/unit/knowledge/`) (a page
  with 30 entities and 40 claims opens one transaction; a model call never runs inside it).
- `activity.lane.scale-out-batches-and-result-files` — **[GAP]** (#5642, #5398, #6233; proposed 2026-10-27, the
  owner's scale-out addition; builds on `remote_read/job.py`, `slurm_target.py`, `sizing.size_run` and the lines of
  `compute/hpc-runner-acenet.md`, which keep their ids) at scale the rule has two layers and one design for Hugging
  Face Jobs and ACEnet/Slurm. Inside a task: the per-engine knee rule with the cores the task was given
  (`core/cores.py`: `SLURM_CPUS_PER_TASK`, or the container's cgroup quota) and its GPU; no fit record; one page
  pipeline a task. Across tasks: scale out, never up: P pages become K = ceil(P ÷ S) tasks, S from `size_run` (the
  measured per-page time from a pilot task of about 20 pages, or the local fit's rate as the first estimate, sized to
  80% of the shortest walltime class), throttled by the queue's limit (`--array=0-K%M` on Slurm, `max_in_flight` on
  HF); a task that fails is retried once by itself for NODE_FAIL and PREEMPTED, with a half-size slice for OUT_OF_MEMORY
  and TIMEOUT, and set aside after two failures, offered as "Read these pages again"; the same words for an HF Job. No
  database over the network: each task writes its result files beside the job (PAGE XML per page, one JSON record per
  page with its compute record, vectors as one Parquet shard per task, one tar per task); the library imports each
  returned task in ONE batched pass (`save_many` and `embed_many` in one transaction per task), as it returns, so
  partial returns land and count; a returned page is never rerun (`compute.land.idempotent`, #6127). Before anything
  is sent, one sheet for either place: pages, tasks and their size, the array or flavor line, the time (tasks ÷ the
  throttle × the walltime, plus the queue wait from `sinfo` or HF's own), the cost (HF: the flavor's price an hour ×
  GPU-hours, `price_per_hour`; ACEnet: allocation GPU-hours, the queue wait in words) and the local estimate beside
  them (pages ÷ the local fit's pages a minute). Progress is drawn: one run row with a strip of K small cells in the
  status colours (done, running, queued, failed) and "3,400 of 6,000 pages landed", from the one status call. The
  place per step: cloud by default per step (`activity.run.cloud-batch`) picks the model's place; among machines,
  cheapest and local first: local when the local estimate finishes within an hour or the run is under 200 pages, else
  the cheapest remote that is set up and may receive the pages (`compute.leave.one-gate`), HF with a key and a budget,
  ACEnet with a cluster; the stage page shows the three estimates and the person overrides per step. *Tests (to
  write):* `test_scale_out_batches_6233.py` (to write, under `fichero-server/tests/unit/remote_read/`) (K and S from a faked rate and queue
  limit; the retry ladder; a returned page is not resent; the sheet's three estimates; the place chosen from the
  estimates) alongside the existing `fichero-server/tests/unit/remote_read/test_sizing.py` and `fichero-server/tests/unit/remote_read/test_slurm_target.py`.

#### The review's evidence (folded 2026-12-04 from the compute-per-engine brief of 2026-10-27)

Measured means a number from a run, an issue comment or a crash report; inferred means read from the code or the library.

- Kraken line finder (blla), cProfile on one 3265x2202 page, one torch thread (measured): the network forward 45%, the
  vectorizer 33% (scikit-image's `sato` ridge filter alone 6.6 s), the polygonizer 18% (shapely 2.4 s over 452k calls).
  Everything outside the forward is single-threaded numpy, scipy and shapely, so torch threads barely help (1 to 4:
  4.6 to 4.9 pages a minute on an M1 Air). Downscaling first gains nothing (blla resizes to 1800 px itself). Both
  threads and processes plateau at two pages at once (processes 16.0, 27.7, 26.4, 27.1 pages a minute at N = 1, 2, 4,
  6; threads 16.2, 24.3, 22.7, 21.1): the limit is shared hardware, not the GIL. MPS for the network alone is 28% faster
  a page with the same lines, but ran out of memory on a third page under load on a 16 GB Mac; the engine passes no
  `device=` (`kraken_runtime.py`).
- Kraken reader (measured): 4.17 s a page at one thread, 4.21 s at the default count for twice the CPU; a batch of one
  line is the fast setting (#5854).
- A quiet M4 segments the 106 large pages of the e2e run in about 5 s a page and reads them in about 6 s; the earlier
  39 s a page overlapped a Time Machine restore and is not used.
- The names step: the parse is 1 to 4 s a page; the writer is its knee (one autocommitted `db.save` per entity, claim,
  mention and candidate, 20 to 80 lock trips a page). Kraken's writes are under 1% of a page, so the writer is never its
  knee on a Mac (it would be past N of about 50).
- Priors until a fit exists, per machine (superseded by `recipes-run.speed.scales-to-the-machine` and `recipes-run.speed.calibrated-per-place`; the fit replaces them after the first run; always capped by memory): line
  finder `N = min(4, max(1, P ÷ 2))`, `T = 1`; reader `N = 1`, `T = P`; spaCy and the embedder N = 1 thread each at
  first; MLX `reads_at_once_for` sequences. So: M1 Air 4P+4E 2 × 1 (N = 1 at 8 GB); M1 Pro 8P+2E 4 × 1; M4 Air 4P+6E
  2 × 1 (measured knee; fanless, so the heat step-down matters); a 24 GB M5 2 × 1 learned up, its cores confirmed with
  `sysctl hw.perflevel0.physicalcpu hw.perflevel1.physicalcpu` before its first run; an Ultra-class Mac 4 × 1 learned up;
  a cluster task or container one pipeline a task, T = the cores given, no fit.
- Measurements still owed, one job at a time on AC with the engine stopped and a scratch base: M0 the per-page log lines
  of the M4 run (threads a page, the segment and recognise split); M1 segment and predict seconds at T = 1, 2, 4
  (`fichero-server/scripts/gil_proof.py profile`); M2 the N × T grid on the engine seam (`gil_proof.py engine`); M3 the
  shared limit with numpy only (a `gil_proof.py micro` mode, not written); M4 MLX beside Kraken
  (`fichero-server/scripts/mlx_order_proof.py`, never run); M5 #5929 closed on evidence
  (`fichero-server/tests/unit/llm/test_torch_exit_5929.py`, then the script leaving by `fast_exit.leave` with rc 0); M6
  spaCy batching (`fichero-server/scripts/bench_spacy_pipe.py`); M7 energy with `powermetrics` where sudo needs no
  password; M8 1000 single `db.save` calls against one `save_many(new=True)` on a scratch library, then the page
  record's db milliseconds summed per step over an e2e run.
- The review's decisions for the owner, each with its recommendation, none ruled yet: (1) calibrate from real runs, no
  idle job; (2) best is the most pages a minute, fewest cores within 5%, cpu-seconds the tie-break, priority changing QoS
  and the in-use ceiling, never the fit; (3) a seed process forked before any thread is the only way the engine makes
  worker processes (built for the embedder and Apple Vision); (4) lift the gate of 2 (`recipes-run.speed.scales-to-the-machine` now owns the sizing) after the scripts and children
  leave by `fast_exit` and one clean N = 4 engine run on the M4; (5) the compute graphic in the run strip and the opened
  run, not the Activity rows; (6) the writer fix is one batch per page and step, not a writer thread, the names step
  first; (7) local when the local estimate ends within an hour or the run is under 200 pages, else the cheapest remote
  set up, the three estimates always shown; (8) the priors above for every Mac, no hand-tuning; (9) image steps alone may
  take the efficiency cores at background QoS (1.4x measured from 4 to 8 threads); (10) a bounded MPS trial for blla on
  the M4 (N = 2, the memory guard on, 50 pages sampled) before any default changes.

### Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Backend (pytest) | y | job rows, lease recovery, paused-stays-paused, nothing-twice, invalidation edges, re-extract on correction | `fichero-server/tests/unit/jobs/**` (new), extending `test_page_content_is_a_cache.py`, `test_activity_jobs.py`, `test_run_lifecycle_vocabulary.py` |
| Pure rule (Swift) | y | table row model, roll-up, column formatting off-main | a new `JobsStoreTests.swift` under `fichero/Tests/Unit/general/` |
| MCP / CLI | y | list jobs, pause all, pause/cancel one | `fichero-mcp/tests/test_mcp_generated.py`; CLI generated from OpenAPI |
| Click-around (Mac) | y | pause all → island says paused → relaunch → still paused | `fichero/Tests/UI/…` |
| Load (#4634) | y | 10,000 queued pages: bounded memory, no CPU peg, table pages | `fichero-server/tests/perf/…` |
| iPhone / iPad | n | jobs are seen on the Mac first | — |

The crash leg is the one that matters most: kill the engine mid-run with `SIGKILL`, relaunch, and
assert every job resumed, none failed for being interrupted, none produced a duplicate row.

#### Pinning (ruled 2026-10-04)

A behaviour here is tagged **[OK]** only when a test proves it through the public surface: a route,
an audited action, an MCP tool, or a real run started the way the app starts one. Several
scheduler behaviours are pinned today only by tests that drive the queue directly with made-up job
kinds (`fichero-server/tests/unit/jobs/test_job_queue.py`: lanes, group-by-model, two heavy jobs
never together, the poison item, a waiting job surviving a restart; `test_throttle.py`: the
throttle's signals). They stay **[PARTIAL]** until the first slice after this spec's edit re-tests
each one through a route, an action or a real run (#5429).

### Accessibility identifiers

Identifiers: `activity.window` · `activity.table` · `activity.row.<jobId>` · `activity.row.<jobId>.disclosure`
  `activity.toolbar.pauseAll` · `activity.toolbar.resumeAll` · `activity.filter.<name>`
  `activity.mode.button` (main toolbar and Activity window: Run Now / Run Automatically / Pause All) · `activity.toolbar.clearFailed` · `activity.details.workingOn`
  `activity.row.<jobId>.pause` · `.resume` · `.cancel` · `.retry` · `.whatItMade`
  `activity.group.<projectId>` · `activity.group.mac` · `activity.popover` · `activity.popover.macState` (the row) · `activity.popover.macState.<reading>` · `activity.popover.errors`
  `activity.row.<jobId>.details` · `activity.details` · `activity.details.heading` · `activity.details.state`
  `activity.details.progress` · `activity.details.failedPages` · `activity.details.log` · `activity.details.log.copy`
  `activity.details.resources` · `activity.details.retryFailed` · `activity.details.openPage` · `activity.details.showPages`

### Open questions (with recommendations)

1. **Answered** (this spec, ruled 2026-10-04): The Mac's own work is global; the window groups by project with the Mac's work as its own group. **One table for the whole Mac, or one per project?** *Ruled 2026-10-04:* the Mac's own work
   (downloads, installs, model loads) is global, in the Mac's table, and the window groups by
   project with the Mac's work as its own group. *Recommended before:* one `jobs` table per project
   database plus the same table in the global library for Mac-level work (downloads, runtimes);
   the window merges them, as it already merges libraries. A project carries its own queue when it
   moves to another Mac.
2. **Answered** (this spec, ruled 2026-10-04): A hand-started run waits only for memory and heat, and says so. **Does a hand-started run obey the global pause?** *Ruled 2026-10-04:* a run started by hand
   waits only for memory and heat, and says so. *Recommended before:* no. Pausing means "stop working
   by yourself"; a run the person just pressed is what they asked for. The row says it is running
   although background work is paused.
3. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. Model extraction runs only if the recipe has it on and the project allows the cost. **Re-extract after every correction, or only after the person leaves the page?** *Recommend:*
   a quiet period (a minute after the last change to that page) or leaving the page, whichever is
   first; cheap NLP immediately, LLM extraction only if the recipe has it on and the project allows
   the cost.
4. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: kept, re-found, flagged only if it cannot be found; never withdrawn automatically. **What happens to a claim a person confirmed when the text under it changes?** *Recommend:* keep
   it, re-find its excerpt in the new text the way highlights are re-found (`highlight_reanchor.py`),
   and flag it only if it cannot be found. Never withdraw a person's claim automatically.
5. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation (one path): retired once the window has the table. The owner's ruling of 2026-12-10 retires it (`activity.main-window.no-sidebar-mode`). **Is the `.activity` sidebar mode kept?** *Recommend:* retire it once the window has the table;
   the island and the window are enough (modes → panes ruling: nodes, not modes).
6. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: a line of the starter recipes for handwritten material, so it is per project. **Kraken at import: on by default?** The 2026-09-04 ruling says yes; the code never wired it.
   *Recommend:* it becomes one line of the starter recipes for handwritten material, so the
   decision is per project, not a global toggle.
7. **Answered** (design lead 2026-10-04, applying the spec's lean): Yes, for the local-ML lane only. **Should throttling yield to the person actively typing?** Spotlight does; it costs a little
   throughput. *Recommend:* yes for the local-ML lane only.
8. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **How long is history kept?** *Recommend:* done jobs collapse to their top row after a day and
   are kept for 30 days; failed jobs stay until dismissed; the record (audit log) keeps everything
   regardless.
9. **Answered** (this spec, ruled 2026-10-01): One global queue for everything; remote jobs are rows with lane remote. **Remote jobs: a cluster, a Docker server, a GPU service.** *Ruled 2026-10-01 (the
   maintainer): one global queue for everything, tied into HPC and Docker.* A job sent to a Slurm
   cluster (ACENET), to Fichero's own server image running in Docker on another machine, or to a
   GPU service (Hugging Face Jobs) is a row in the same queue with `lane = remote` and its target
   named; the states `compute/jobs-and-fine-tuning.md` defines map onto `waiting_reason`; no second
   job model. Global pause stops new submissions and polling; it never kills a job already running
   on a cluster (that costs allocation). Cancel on the row cancels it there. Its errors (the
   cluster's own message, the log tail) show in the row like any other. Its result lands through
   the one landing path (`compute.land.*`). The same inputs fingerprint stops a training or
   inference job being sent twice for unchanged inputs.
10. **Answered** (design lead 2026-10-04, applying the spec's lean): The graph, fan-out, cross-step state and interrupt for review steps stay, and nothing else. **How much of LangGraph stays once runs are jobs?** *Recommend:* the graph, `Send` fan-out,
    cross-step state and `interrupt()` for review steps; nothing else. Page jobs carry durability
    and idempotency, so checkpoints shrink to the last one per run. If review steps are rare in the
    shipped recipes, a later review can ask whether a review step could itself be a job that waits
    on a person, which would leave LangGraph as the graph alone.
11. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: "Show what it made" opens the take-back list; comparing is the panes' diff lens, not a second path. **Does clicking a step open a comparison of what it made?** (from `ui/activity.md`, #2277)
    Comparison is now panes and a diff lens (`modes-to-panes.md`), not the chat tab the issue was
    written for. *Recommend:* a step's row offers "Show what it made", which opens the take-back list
    (`activity.window.what-it-made`); comparing two runs' outputs is the panes' diff lens, opened
    from there, not a second path.
12. **Answered** (this spec, 2026-10-06, #5561): one details view for any row, read from the row's
    job record, with the log under it; a page's row offers *Open the page*. **What does clicking a
    row open?** (from `ui/activity.md`, #1264, #1559) *Recommended before:* its detail below the
    table (§2); a page's row also offers "Open the page".
13. **Answered** (owner 2026-11-13; the answers are in "Ruled 2026-11-13" and section J). **Failure
    alerts (section J, #6354):** (1) out of credit pauses with Resume, the pages kept, the alert
    raised: *pause*. (2) provider-down and network pause too: *yes*. (3) sheet or banner: *sheet* when
    the person is looking at that project or at Activity, *banner* otherwise, a notification
    off-window. (4) the same failure alerts again after *ten minutes* (manager's default, open to
    the owner). (5) "Add credit": *the provider's billing page* when the provider's account is out
    (`out-of-credit`); *Settings › AI* when a cap set in Fichero stopped it (`cap-reached`); the
    engine's kind tells them apart. (6) the unknown kind's report is *a file* (manager's default).
    (7) iPhone and iPad ask for notification permission at *the first run start* (manager's default).

### Requests to other specs (for the manager to route)

- `ui/workflows.md`: `workflows.run.pause-is-dead-end` and `.stuck-processing-on-cancel-fail` are
  answered by section E; `workflows.defaults.chains-not-persisted` (#3181) by retiring the legacy
  chain executor.
- `ui/automation.md`: schedules and triggers enqueue jobs; their own run histories become filters
  on the one table; `automation.unattended-throttle` (#4740) is answered by section D.
- `source/models-chains-and-projects.md`: recipes gain an `automatic` section; job kinds declare
  inputs and outputs (already proposed there as typed jobs).
- `source/segments-and-geometry.md`: `source.derived.recomputable` widens to the knowledge layer.
- `safety/undo-trash-rollback.md`: a job is a run; `run_id` is the one stamp.

Stale tags found by the 2026-10-01 workflow-runner review (corrections for those specs' owners):

- `ui/workflows.md`, `workflows.run.provenance-run-id-on-artifacts` is tagged GAP but is mostly
  built: the run id is set as the task id (`execution/runner.py:1561-1565`, #4313) and fan-out
  carries it. Retag PARTIAL; the gaps are sub-workflow children (their own task id) and the
  scheduled path (#5372).
- `ui/workflows.md`, `workflows.run.pause-is-dead-end` is stale wording: a paused run can be
  cancelled, deleted (`workflows/run_status.py:57-62`) and resumed within one engine lifetime. The
  dead ends now are relaunch (#5357) and review steps (#5371).
- `ui/workflows.md`, `workflows.run.stuck-processing-on-cancel-fail` is tagged GAP but is built for
  the runner and batches (#4315, #4379); still open for schedules and triggers (#5372).
- `ui/workflows.md`, `workflows.run.trace-view` is tagged GAP; `RunTraceModel.swift` exists, so it
  is at least PARTIAL.
- `ui/workflows.md`, `workflows.run.cost-tracking-per-node` is tagged GAP; per-node usage is
  recorded at each step's end (`execution/runner.py:1640-1658`) with a run usage column, so it is
  PARTIAL.
- `ui/workflows.md`, `workflows.run.controls-are-fire-and-forget`, and
  `activity.cancellation-boundary-generalized` (section I; both PARTIAL): accurate but understated; Stop does
  not reach sub-workflows or economy HTR (#5375).
- `ui/workflows.md`, `workflows.defaults.chains-not-persisted`: accurate. The app comment in
  `ContentView+WorkflowChainEngine.swift:9-12` that says chains persist is wrong; the engine's chain
  store is in memory (`execution/chaining.py:831-868`).
- `ui/automation.md`, `automation.run-now`, `automation.run-history.backend` and
  `automation.schedule.crud` are tagged OK, but a scheduled or triggered single run crashes at graph
  build (#5372); only the routes are pinned. Retag `automation.run-now` BROKEN citing #5372.
- Section I, the stale-runs behaviour: BROKEN for a new reason (the settle now exists, and it
  settles too much, failing paused and resumable runs, #5357). Done in the fold.

### Sources

Code read 2026-10-01: `api/routes/system/activity.py`, `importers/derivatives.py`,
`importers/nlp_draft.py`, `actions/page_text_cache.py`, `actions/highlight_reanchor.py`,
`actions/registry.py:255-310`, `db/manager.py:205-260`, `workflows/activity.py:655-760`,
`workflows/activity_store.py:1456-1500`, `workflows/run_status.py`, `workflows/tasks.py`,
`workflows/task_types.py`, `execution/cancellation.py`, `execution/batch.py`,
`api/routes/workflow/chains.py`, `api/routes/ingest/core.py`, `maintenance/conversion_on_open.py`,
`api/routes/search/core.py`, `llm/kraken_runtime.py`, `llm/mlx_model_store.py`,
`llm/local_model_catalog.py`, `api/routes/ai/local_models.py`, `api/routes/ai/local_inference.py`,
`models/knowledge.py:1719-1900`, `core/background_compute.py`; app: `Models/ActivityStore.swift`,
`Views/Activity/Window/ActivityMonitorWindow.swift`, `ActivityJobsView.swift (deleted, #6441)`,
`Views/Activity/RunControls.swift`, `Views/Components/LiveUpdatesPausedPill.swift`,
`App/FicheroApp.swift:646-690`. Specs: `ui/workflows.md`, `ui/automation.md`,
`safety/undo-trash-rollback.md`, `compute/jobs-and-fine-tuning.md`,
`source/models-chains-and-projects.md`, `source/segments-and-geometry.md`.

Workflow-runner review, 2026-10-01 (read, one scheduled run reproduced, Kraken timed on this Mac):
`execution/runner.py`, `workflows/builder.py`, `workflows/cache.py`, `workflows/checkpointer.py`,
`workflows/scheduler.py`, `workflows/file_watcher.py`, `workflows/subworkflow.py`,
`workflows/executor.py`, `execution/chaining.py`, `api/routes/workflow_execution/core.py`,
`api/routes/workflow_execution/threads.py`, `api/routes/workflow/batch.py`,
`workflows/tools/economy_htr.py`, `workflows/tools/catalogue.py`, `api/main.py:1015-1025`.

### Future (ideas, not scheduled)
- (#4044) A bottom Xcode-debug-area style strip showing multiple running agents' progress and tool calls; new chrome, not current work.
- (#5021) a spec-first 'ready to run' review: one pre-run check (sources, model, language, machine, cost) replacing the one-offs; parked by the maintainer, nearest existing line `activity.run.where-and-estimate`.

### Triaged from the backlog (2026-10-04)
- `activity.voiceover-announcements` — **[PARTIAL]** (#3724) import, indexing and workflow runs post an AccessibilityNotification announcement on started, completed and failed. Built: the jobs read every kind of work reports through says it, at the transitions only (a job of its own starting, failing with its reason, finishing or leaving the list; never a progress tick, a page's step, or what was running when the app first looked), several in one read as one announcement (`ActivityStore.announcement(from:to:)`, `ActivityAnnouncementTests`). Owed: hearing it with VoiceOver, and `.accessibilityValue` on the progress views.
- `activity.run-control-is-global` — **[GAP]** (#5116) one global start, stop and pause over every file's steps, with per-file step tracking, for a library left running for days.
- `activity.simple-for-its-reader` — **[GAP]** (#5117) Activity is redesigned from who reads it, not from the existing views.
- `activity.window.newest-first-and-clear-all` **[PARTIAL]** (#5016): the engine lists finished jobs newest first (pinned by fichero-server/tests/unit/jobs/test_activity_newest_first_5016.py); still owed on the Swift side, which needs a screen check: the window lists the newest run at the top, offers a way to delete every run at once, and its first row is never drawn under the title bar. (The 'just now' half is `activity.window.absolute-times`, built 2026-10-04.)
- `activity.refused-key-says-restart` — **[PARTIAL]** (#6030): an engine whose cached key was replaced in the shared key file by another engine (#5419) refuses the app's current key with `stale_bootstrap_token` ("restart it"), not a bare `bootstrap_mismatch`; Activity's footer says that refusal in words, once (pinned by fichero-server/tests/unit/security/test_auth_refusals_say_why.py).

### Engine responsiveness and model residency (owner 2026-10-26, #6178)

- `engine.loop-never-blocked-by-db` — **[PARTIAL]** (#6178; a run account reads off the loop, `fichero-server/tests/unit/workflows/test_run_account_reads_off_the_event_loop_6176.py`; the other sync reads are owed) (#6178) no async handler runs a synchronous database call on the event loop: the activity polls (`activity.get_job_tree`, `list_background_jobs`, `waiting_reason`), `recipes _start_plan` and every other route read through the single-flight, off-loop reader and answer within 1 s while a long job writes; a poll that cannot be answered in time returns its last answer marked stale, never waits. `core/loop_lag.py` logs any hold over 1 s with the culprit, and the guard fails a test run that sees one over 2 s. *Test:* `tests/unit/core/test_loop_lag_activity_polls.py` (a held writer; the poll returns in under 1 s; the loop's lag stays under 200 ms).
- `engine.health-answers-under-load` — **[PARTIAL]** (#6178, #6176) the engine's health answer does not depend on the database or on a running job; the app restarts the engine only after a stated number of missed answers, with backoff, and never starts a second engine while the first lives. Built (2026-10-28): health with a project's header counts its documents on the committed read connection (`Database.count_committed`), never behind a writer's transaction gate (`fichero-server/tests/unit/api/test_health_answers_while_a_writer_holds_the_gate_6178.py`); the embedder child lets go of the socket (#6176's test, `fichero-server/tests/unit/db/test_embedder_child_does_not_outlive_the_engine_6176.py`). Owed: the app's restart half, `engine.restart-waits-for-the-work`. Built: the engine half (`fichero-server/tests/unit/api/test_health_answers_while_a_writer_holds_the_gate_6178.py`, `fichero-server/tests/unit/db/test_embedder_child_does_not_outlive_the_engine_6176.py`, `fichero-server/tests/unit/core/test_loop_lag_activity_polls.py`, all pass; manager 2026-11-23, Stage 6 status). The app's restart half is `engine.restart-waits-for-the-work` ([PARTIAL]).
- `engine.file-time-is-per-file` — **[OK]** (#6178; retagged 2026-10-27: it is the same rule and the same test as `activity.file-time-is-the-files-own`, `fichero-server/tests/unit/activity/test_file_time_is_per_file.py`) Activity and the log show each file's OWN elapsed time and the job's elapsed time under separate names; "(6541168ms)" as a file's time was the job's cumulative time. *Left, owed to #6178:* a file slower than 10x the median is not yet flagged.
- `engine.model-stays-for-the-job` — **[PARTIAL]** (#6178; retagged 2026-10-27) a model a running job uses (Kraken, spaCy, an embedder, MLX) is held for the whole job and unloaded only when no job needs it and a grace period has passed; never unloaded and reloaded between files of one job; at most ONE local model resident (`designer.model.one-resident-local-model`); each load/unload is one `model-lane:` log line with its reason. Built: the Kraken half (`activity.lane.kraken-stays-while-a-run-has-pages`, `fichero-server/tests/unit/llm/test_kraken_stays_resident_while_a_run_has_pages_6178.py`) and the log line (`activity.lane.group-by-model`). Left: the served model and the embedder under one job (`test_kraken_runtime_residency.py` (to write, under `tests/unit/llm/`), a 20-file fake job loads once, to write).
- `engine.duckdb-memory-cap-applies` — **[OK]** (#6177; `fichero-server/tests/unit/core/test_duckdb_memory_budget.py::test_a_refused_spill_directory_does_not_stop_the_cap_from_applying`) (#6178) the DuckDB memory limit and temp directory are set when the connection opens, before first use, so the cap holds; the warning "Cannot switch temporary directory" never appears in a normal run. *Test:* `fichero-server/tests/unit/core/test_duckdb_memory_budget.py::test_temp_directory_is_set_and_not_a_bare_tmp`, `::test_four_open_databases_on_16_gib_stay_within_the_budget`. Built (#8291): `core/duckdb_session.py` remembers the newest connections of one file, so a file reopened more than four times keeps its cap; test `fichero-server/tests/unit/core/test_duckdb_memory_budget.py::test_a_file_reopened_more_times_than_the_remembered_connections_stays_capped`.
- `engine.kraken-page-time-is-seconds` — **[GAP]** (#6178) on an M-series Mac a Kraken page (segment and read) takes seconds, not minutes: the job reports pages per minute, and a page over 30 s raises an Activity note naming the cause (contention, a reload, swap). *Test:* measured on a scratch library with the real model on the M4 (e2e, overnight).
- `engine.no-orphan-keeps-the-socket` — **[PARTIAL]** (#6176; the embedder child lets go and exits with its engine, `fichero-server/tests/unit/db/test_embedder_child_does_not_outlive_the_engine_6176.py`; owed: `loaders/kreuzberg_cache._fork_worker`, the skipped-spawn marker, a Dev Embedded smoke) (#6176, #6178; Opus review `agent-work/status/briefs/engine-respawn-root-cause-2026-10-26.md`) a child the engine forks (the embedder, the kreuzberg worker) never inherits the engine's listening socket or the parent's pipe ends, and exits when its parent dies (also on SIGKILL); after the engine stops, no process of this app still listens on its socket, so a new engine starts and exactly ONE engine runs. *Test:* fork a RemoteEmbedder with the fake model, SIGKILL the parent, the child exits within 5 s and holds no socket.
- `engine.restart-waits-for-the-work` — **[PARTIAL]** (built, Swift uncompiled: `EngineRestartPolicy` (`shouldRestart`; a paired remote Mac keeps a short 3-ping threshold, the app cannot restart it; the running-jobs count is jobs in state running, not queued) — a missed ping is only logged as busy, the app restarts only after 36 missed pings in a row (3 minutes) and 120 (10 minutes) while an import or an Activity job is running, `EngineRestartPolicy.runningJobs`; `AppState.offlineFlipThreshold` (2) is gone.; the health GET answers within 2 s or counts as a missed ping (`EngineReadinessProbe.healthTimeout`, `answerWithin`; before it a hung engine held each ping for the transport's 60 s deadline); the #2611 supervisor (`EngineLifecycleController.handleSupervisedBackendDropped`) tries 5 restarts, backing off 10 s doubling to 5 minutes (`EngineRestartPolicy.backoffSeconds`; was 3 tries at 1/2/4 s), then the Retry/Quit modal; a restart sends SIGTERM and waits up to 30 s before a SIGKILL (`TerminationDeadlinePolicy.restart`; quit keeps its 2 s); `EngineRestartPolicy.decide`: a spawned engine whose process is gone is restarted at the next missed ping, and a silent window ends in a restart only when the process used under 2 s of CPU and 1 MB of disk in it (`EngineWorkSample`, `proc_pid_rusage`; log writes are disk), else the window starts again; the Activity popover says "The engine is busy: no answer for N s" while pings are missed (`AppState.engineBusySentence`). Not built: no spawn marker for a skipped spawn; a real hung/dead run in the shipped app) (#6176; owner 2026-10-26: "far too aggressive") the app never kills a live engine for being slow. The heartbeat still pings every 5 s, but a miss only turns the status to "busy" (shown in Activity, no action). The app restarts the engine only when it is DEAD (the process is gone) or HUNG: no health answer for 3 minutes while the process shows no CPU, no disk and no log activity, and with a running job 10 minutes. Before any restart it asks the engine to stop gracefully and waits 30 s (no SIGKILL of a process still writing), says why in Activity, and never starts a second engine (`engine.no-orphan-keeps-the-socket`). Backoff between restarts doubles from 10 s to 5 minutes and stops after 5 tries with the Retry/Quit modal. The health GET has a 2 s timeout, a skipped spawn writes no "engine spawn" marker. *Test:* `fichero/fichero-core/Tests/FicheroCoreTests/EngineRestartPolicyTests.swift` (cases naming app-only types moved to `fichero/Tests/Unit/general/Services/EngineRestartControllerTests.swift`; Swift, uncompiled here: 30 missed pings with CPU busy: no restart; process gone: restart; hung 3 minutes: graceful stop first) and a Python health-under-load test.
- `engine.stop-names-who-asked` — **[PARTIAL]** (#6732; owner 2026-11-19: Deleting many runs, the engine log showed a clean shutdown by its host 23 s into a stall, the window closed, no crash report) every stop of the app's own engine logs the file that asked for it (`EmbeddedBackendService.beginStop(askedBy:)`: "Stopping embedded backend (PID: N), asked by <file>"), so a shutdown the owner did not choose is traceable; the app has no code that quits itself or closes a window for a slow engine (only the Quit button of the restart modal and the user's own Quit call terminate), and the heartbeat waits 3 or 10 minutes (`EngineRestartPolicy`) before it restarts, so a 23 s stall cannot have caused it. Built: engine side, `POST /api/actions/invoke` runs the action off the event loop (`fichero-server/tests/unit/api/test_actions_invoke_runs_off_the_loop_6732.py`), a run's step records name only the documents they point at (`test_run_step_records_reads_named_documents_6732.py`), a 6000-page run's job tree reads in under 1 s (`tests/unit/execution/test_a_large_runs_tree_reads_fast_6732.py`). Owed: the cause of the owner's window closing, to be read from the new log line on the next occurrence (Swift uncompiled). *Spec-change: owner.*

### What Activity shows of the place a call ran at (carried from `ai/where-models-run.md` §G, 2026-11-18)

- `ai.where.activity-shows-the-place` — **[GAP]** (#5582) Activity's rows and run account show the
  place for every call and the cost per place.

## Build order

### Stage 1 — Activity as a pane

#### Step 1.1 — the pane kind, the sidebar mode re-homed (#6441)
- Behaviours: `activity.pane.is-a-pane-kind`
- Tests: fichero/Tests/Unit/general/Views/Shell/PaneHeadKindSwitcherParityTests.swift, fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneKindTests.swift
- Depends on: none
- Size: M

`PaneKind.activity` with its scope; the kind switcher lists it; the sidebar mode's content becomes the pane; `ActivityJobsView` and the "activity-browser" opening selection deleted. Since 2026-12-10 Step 14.1 takes back the kind switcher's offer and the sidebar mode; the kind stays as what the Activity window is built from.

#### Step 1.2 — the one outline table, versions as siblings (#6441)
- Behaviours: `activity.pane.one-outline-table`, `activity.pane.versions-are-siblings`
- Tests: fichero/Tests/Unit/general/Models/ActivityTableTests.swift, fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneOutlineTests.swift, fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneVersionsTests.swift
- Depends on: 1.1
- Size: M

`ActivityMonitorWindow`'s `Table` moves into the pane; the version level is built from the tree's attempts and the run record in the store, one function.

#### Step 1.3 — Group by Run or by File over the same data (#6441)
- Behaviours: `activity.pane.group-by-run-or-by-file`
- Tests: fichero/Tests/Unit/general/Models/ActivityTableTests.swift, fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneGroupByFileTests.swift
- Depends on: 1.2
- Size: M

The join by document id in the store; the `document_id` filter on the jobs route only if measured too slow.

#### Step 1.4 — the Inspector shows the selected row; the window is the pane plus the Inspector (#6441)
- Behaviours: `activity.pane.inspector-shows-the-selected-row`, `activity.window.is-the-pane-plus-inspector`
- Tests: fichero/Tests/Unit/general/Models/ActivityDetailsTests.swift, ActivityInspectorSectionTests.swift (not yet written), fichero/Tests/Unit/general/Models/ActivityPane/ActivityWindowIsAPaneTests.swift
- Depends on: 1.2
- Size: M

The details view mounted once in the Inspector; the Activity Detail window and `ActivityWindowSelectionState` retired; the window scene becomes a one-leaf pane list.

#### Step 1.5 — history kept and filterable (#6441)
- Behaviours: `activity.pane.history-kept-and-filterable`
- Tests: fichero/Tests/Unit/general/Models/ActivityHistoryGroupTests.swift, fichero-server/tests/unit/api/test_activity_order_live_run_first.py, fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneFiltersTests.swift
- Depends on: 1.3
- Size: M

#### Step 1.6 — Run Automatically a setting; every verb through the command table (#6441)
- Behaviours: `activity.pane.run-automatically-is-a-setting`, `activity.pane.commands-through-the-table`
- Tests: fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, fichero/Tests/Unit/general/Models/RunAutomaticallySettingTests.swift, fichero/Tests/Unit/general/Models/ActivityPane/ActivityCommandsTests.swift
- Depends on: 1.4
- Size: M

The command table of `menus-and-commands.md` gains the Activity rows in the same commit; the toolbar mode button goes with the setting's arrival, not before.

#### Step 1.7 — less text, more indicator: one glyph per state, six default columns, the error row, the text budget (#6441)
- Behaviours: `activity.pane.one-glyph-per-state`, `activity.pane.default-columns`, `activity.pane.error-row-shape`, `activity.pane.text-budget`
- Tests: fichero/Tests/Unit/general/Models/ActivityTableTests.swift, fichero/Tests/Unit/general/Models/ActivityDetailsTests.swift, fichero/Tests/Unit/general/Models/ActivityRowSubtitleTests.swift, fichero/Tests/Unit/general/Models/ActivityPane/ActivityStateGlyphTests.swift, fichero/Tests/Unit/general/Models/ActivityPane/ActivityDefaultColumnsTests.swift, fichero/Tests/Unit/general/Models/ActivityErrorRowTests.swift, fichero/Tests/Unit/general/Models/ActivityPane/ActivityTextBudgetTests.swift
- Depends on: 1.2
- Size: M

The glyphs and the budget are on the row model, so the window, the pane and the Inspector's heading all obey them from one place; the fix buttons read the typed refusal's offers and add none.

#### Step 1.8 — the page in view first: a rank on the job row, the pick, the bump of existing waiting jobs in step order, the revert, one glyph (#6442)
- Behaviours: `activity.foreground.rank-on-the-row-and-the-pick`, `activity.foreground.one-glyph-not-words`
- Tests: fichero-server/tests/unit/jobs/test_person_started_work_goes_first_5820.py, fichero/Tests/Unit/general/Models/ActivityTableTests.swift, fichero-server/tests/unit/execution/test_page_in_view_first_6442.py, ActivityForegroundGlyphTests.swift
- Depends on: 1.7
- Size: S

The engine half of the former Activity spec Step 1.14 (#6352), done small: one column, one `ORDER BY`, one UPDATE on the existing waiting rows, the revert and the aging 1.14 already fixes; the foreground report route is 1.14's one addition and this step adds none. Code by the lane after approval; not in the dev build.

### Stage 2 — Nothing starts by itself, one cap, the table that says what ran on what (owner 2026-11-13 night)

The order for the night of 2026-11-13: 2.1, 2.2, 2.3 (with Archive), 2.4, 2.5 (engine); 2.6 (the table) after Stage 1's 1.2 and 1.4.

#### Step 2.1 — the launch starts nothing; the one alert (#6584)
- Behaviours: `activity.launch.nothing-starts-one-alert`, `activity.run.failed-is-never-requeued-by-itself`
- Tests: test_launch_starts_nothing_6584.py (not yet written), test_failed_is_never_requeued_6584.py (not yet written), fichero-server/tests/unit/jobs/test_relaunch_resumes_only_running_work_6584.py, fichero-server/tests/unit/workflows/test_quit_paused_runs_resume_5357.py, ActivityLaunchAlertTests.swift (not yet written)
- Depends on: none
- Size: M

`jobs.resume` pauses instead of requeueing; `resume_quit_paused_runs` is retired; the two routes; `pause_recipe` stays paused when
the step run is gone; the app's alert.

#### Step 2.2 — one cap per kind, back off then pause, load a model once (#6584)
- Behaviours: `activity.limits.one-cap-per-kind-across-everything`, `activity.limits.rate-limit-backs-off-then-pauses`, `activity.limits.load-a-model-once`
- Tests: test_one_cap_per_kind_6584.py (not yet written), test_rate_limit_backs_off_then_pauses_6584.py (not yet written), test_load_a_model_once_6584.py (not yet written), fichero-server/tests/unit/jobs/test_kraken_page_gate_two_at_once.py, fichero-server/tests/unit/jobs/test_throttle.py
- Depends on: none
- Size: L

#### Step 2.3 — delete, pause, stop, continue solid in every state; never repeat done work (#6583, #6584)
- Behaviours: `activity.pane.row-actions-on-the-table`, `activity.pane.automatic-runs-easy-to-delete`, `activity.run.never-repeats-done-work`
- Tests: fichero-server/tests/unit/jobs/test_delete_any_row_6583.py, test_delete_is_undoable_6583.py (not yet written), test_every_state_takes_its_verbs_6583.py (not yet written), test_continue_makes_only_the_missing_calls_6584.py (not yet written), fichero/Tests/Unit/general/Models/ActivityDeleteAnyRowTests.swift, fichero/Tests/Unit/general/Models/ActivityPane/ActivityRowActionsTests.swift
- Depends on: 2.1
- Size: M

#### Step 2.4 — errors carry their solution, in the row (#6354)
- Behaviours: `activity.pane.failure-with-its-fix-in-the-row`
- Tests: test_every_failure_kind_has_a_fix_6354.py (not yet written), fichero/Tests/Unit/general/Models/ActivityErrorRowTests.swift
- Depends on: none
- Size: S

#### Step 2.5 — the engine half of the table: ran_on, stages and model on every row; the icon and archive mappings (#6441, #6583)
- Behaviours: `activity.pane.row-says-what-ran-on-what`, `activity.pane.icons-say-source-and-kind`, `activity.pane.archive-old-runs`
- Tests: test_row_says_what_ran_on_what_6441.py (not yet written), ActivityStepTrailTests.swift (not yet written), ActivityRowIconsTests.swift (not yet written), ActivityCostColumnTests.swift (not yet written), fichero/Tests/Unit/general/Models/ActivityPane/ActivityWindowIsAPaneTests.swift, fichero/Tests/Unit/general/Models/RunAutomaticallySettingTests.swift, fichero/Tests/Unit/general/Models/ActivityTableTests.swift
- Depends on: none
- Size: M

#### Step 2.6 — the table half: one flat table, the trail cell, cost, one window, one place for Automatic (#6441)
- Behaviours: `activity.pane.less-is-more-table`, `activity.pane.cost-per-row-and-totals`, `activity.one-window`, `activity.automatic.one-place`, `activity.pane.row-actions-on-the-table`
- Tests: ActivityLessIsMoreTests.swift (not yet written), ActivityStepTrailTests.swift (not yet written), ActivityCostColumnTests.swift (not yet written), fichero/Tests/Unit/general/Models/ActivityPane/ActivityWindowIsAPaneTests.swift, fichero/Tests/Unit/general/Models/RunAutomaticallySettingTests.swift, fichero/Tests/Unit/general/Models/ActivityPane/ActivityRowActionsTests.swift, fichero/Tests/Unit/general/Models/ActivityTableTests.swift
- Depends on: 1.2, 1.4, 2.5
- Size: L

### Stage 3 — blockers, downloads that work, names (owner 2026-11-14)

#### Step 3.1 — models that download and load (#6588)
- Behaviours: `activity.download.installed-means-it-loads`, `activity.download.says-bytes-and-time-left`
- Tests: test_model_installed_means_it_loads_6588.py (not yet written), test_embeddings_load_from_one_folder_6588.py (not yet written), test_every_download_reports_bytes_6588.py (not yet written)
- Depends on: none
- Size: M

First, because every new install hits it: one real folder per model, load-checked before installed, bytes on the row.

#### Step 3.2 — blocked work under its blocker; no raw text (#6588)
- Behaviours: `activity.pane.blocked-under-its-blocker`, `activity.failure.no-raw-text-ever`
- Tests: fichero-server/tests/unit/jobs/test_blocked_work_waits_on_its_blocker_6593.py, ActivityBlockedRowsTests.swift, fichero-server/tests/unit/llm/test_every_failure_kind_has_a_fix_6354.py
- Depends on: 3.1
- Size: M

#### Step 3.3 — the row names what it works on (#6588)
- Behaviours: `activity.pane.names-what-it-works-on`
- Tests: ActivityNamesWhatItWorksOnTests.swift (not yet written), fichero-server/tests/unit/jobs/test_row_says_what_ran_on_what_6441.py
- Depends on: 2.5
- Size: M

### Stage 4 — the Activity Monitor window (owner 2026-11-14 afternoon)

#### Step 4.1 — honest rows: green done, short times, Free and blank cost, honest source, row and Inspector agree (#6588)
- Behaviours: `activity.pane.done-is-green`, `activity.pane.row-and-inspector-agree`, `activity.pane.started-by-is-honest`
- Tests: fichero/Tests/Unit/general/Models/ActivityPane/ActivityStateGlyphTests.swift, fichero/Tests/Unit/general/Models/ActivityPane/ActivityDefaultColumnsTests.swift, fichero/Tests/Unit/general/Models/ActivityRowIconsTests.swift
- Depends on: none
- Size: S

#### Step 4.2 — the toolbar: verbs and the four tabs (#6588)
- Behaviours: `activity.window.toolbar-verbs`, `activity.window.toolbar-tabs`
- Tests: fichero/Tests/Unit/general/Views/Activity/Pane/ActivityToolbarVerbsTests.swift, fichero/Tests/Unit/general/Views/Activity/Pane/ActivityToolbarTabsTests.swift
- Depends on: 4.1
- Size: M

#### Step 4.3 — the history and the bottom panel (#6588)
- Behaviours: `activity.window.bottom-panel`
- Tests: fichero-server/tests/unit/api/test_activity_history_6588.py, fichero/Tests/Unit/general/Views/Activity/Pane/ActivityBottomPanelTests.swift
- Depends on: 4.2
- Size: M

#### Step 4.4 — the raw log; kept exports one row each (#6588)
- Behaviours: `activity.log.raw-always-rendered`, `activity.kept-export.one-row-per-export`
- Tests: test_kept_export_one_row_6588.py (not yet written)
- Depends on: none
- Size: M

### Stage 5 — the owner's window (2026-11-15 morning)

#### Step 5.1 — global run controls and the row's own (#6588)
- Behaviours: `activity.window.run-controls`, `activity.pane.row-controls`
- Tests: fichero-server/tests/unit/execution/test_pause_all_continue_all_6588.py, ActivityRunControlsTests.swift, ActivityRowControlsTests.swift
- Depends on: none
- Size: M

#### Step 5.2 — the sidebar (#6588)
- Behaviours: `activity.window.sidebar`
- Tests: ActivityWindowSidebarTests.swift
- Depends on: none
- Size: M

#### Step 5.3 — the Models tree (#6588)
- Behaviours: `activity.window.models-tree`
- Tests: fichero-server/tests/unit/api/test_activity_models_6588.py, ActivityModelsTreeTests.swift
- Depends on: 5.2
- Size: M

#### Step 5.4 — graphs on every view; columns from the header (#6588)
- Behaviours: `activity.window.graph-on-every-view`, `activity.pane.columns-from-the-header`
- Tests: ActivityBottomPanelTests.swift, ActivityPanePrefsTests.swift
- Depends on: 5.2
- Size: M

#### Step 5.5 — the Recipes view (#6588): the engine's route, then the view and the run's graph
- Behaviours: `activity.window.recipes`
- Tests: fichero-server/tests/unit/api/test_activity_recipes_6588.py, ActivityRecipesViewTests.swift
- Depends on: 5.2
- Size: M

#### Step 5.6 — the log like Xcode's (#6588)
- Behaviours: `activity.log.like-xcode`
- Tests: ActivityLogListTests.swift
- Depends on: none
- Size: M

#### Step 5.7 — the centre's views: Table, Graph, Visual (#6588)
- Behaviours: `activity.window.centre-views`
- Tests: ActivityCentreViewsTests.swift
- Depends on: 5.2
- Size: M

#### Step 5.8 — Activity's views are panes; the graphs a pane of their own (#6588)
- Behaviours: `activity.window.views-are-panes`, `activity.graphs.own-pane`
- Tests: ActivityPaneKindsTests.swift, ActivityBottomPanelTests.swift
- Depends on: 5.2, 5.4
- Size: M

#### Step 5.9 — every resource measured: model memory, cluster times, this Mac (#6588)
- Behaviours: `activity.resources.everything-measured`
- Tests: test_activity_models_6588.py, test_cluster_job_times_6588.py
- Depends on: 5.3
- Size: M

The stages below are the former Activity spec's build order, carried on 2026-11-18 (its Stage N is Stage N+5 here; its
Stage 7, the failure alert, is `compute/runner-reliability.md` Stages 1, 4 and 5). Every step keeps its issue numbers; a step whose
behaviours are all [OK] is history, kept so the issues it names still read against a step.

Written 2026-10-27, approved the same day; the migration order above is the history it grew from. BROKEN
lines first, then the GAP lines, each in one step with the test that pins it; the gate work (1.8) comes
after the exit-time crash (1.7). The PARTIAL lines are placed in Stage 6, five a step, grouped by their
issue: each is the rest of something partly built, and burns down with its issue. Recipes-run's own steps (`source/recipes-run.md`) run first, in its order;
nothing here depends on them except where said.

### Stage 6 — Broken first: the engine answers, one heavy model, Stop reaches the call

#### Step 6.1 — The recipe summary off the loop and never failing the tree (#6001)
- Behaviours: `activity.summary.counts-in-two-queries`, `activity.summary.off-the-loop`, `activity.summary.never-fails-the-tree`
- Tests: fichero-server/tests/unit/recipes/test_run_summary_counts_6001.py
- Size: S

#### Step 6.2 — Health answers under load (#6178, #6176)
- Behaviours: `engine.health-answers-under-load`
- Tests: fichero-server/tests/unit/core/test_loop_lag_activity_polls.py, fichero-server/tests/unit/db/test_embedder_child_does_not_outlive_the_engine_6176.py
- Depends on: 6.1
- Size: S

#### Step 6.3 — One heavy model on a small Mac; the hold holds handed-in pages (#6000, #5934)
- Behaviours: `activity.lane.small-mac-one-heavy-model`, `activity.lane.one-model-hold-holds-handed-in-pages`
- Tests: fichero-server/tests/unit/jobs/test_one_model_at_a_time_on_the_lane.py, fichero-server/tests/unit/api/test_served_model_released_for_kraken.py
- Size: M

#### Step 6.4 — Stop and Pause reach the call in flight; a stopped run says who (#4402, #5932, #6005, #4346)
- Behaviours: `activity.run.stop-reaches-in-flight-calls`, `activity.stop.pause-in-fan-out-keeps-mid-read-pages`, `activity.recipe-run.stopped-by-unknown-says-stopped`, `activity.spinner-reflects-process-liveness`
- Tests: fichero-server/tests/unit/jobs/test_stop_ends_a_running_call_5392.py, fichero-server/tests/unit/workflows/test_runner_pause_keeps_reading_pages_5932.py, fichero-server/tests/unit/jobs/test_a_stopped_run_says_who_stopped_it.py
- Size: M

#### Step 6.5 — The cores are used (#6229, #6230, #5358)
- Behaviours: `activity.lane.cores-are-used`, `activity.throttle.in-use-slows-to-half`, `activity.run.utility-qos-bounded`
- Tests: fichero-server/tests/unit/jobs/test_automatic_kraken_runs_at_utility_5819.py, fichero-server/tests/unit/jobs/test_using_the_mac_means_slower_5819.py
- Size: S

#### Step 6.6 — The legacy chain executor retired (#4949)
- Behaviours: `activity.legacy-chain-retired`
- Tests: fichero-server/tests/unit/api/test_routes_chains.py
- Size: S

#### Step 6.7 — Kraken's threads exit clean (#5929)
- Behaviours: `activity.lane.kraken-threads-exit-clean`
- Tests: fichero-server/tests/unit/llm/test_torch_exit_5929.py, fichero-server/tests/unit/core/test_fast_exit_5929.py, fichero-server/tests/unit/jobs/test_kraken_threads_exit_clean_5929.py
- Size: M

#### Step 6.8 — The pages-at-once gate sized from the machine; CPU and GPU steps side by side (#5931, #5358, #5370)
- Behaviours: `activity.lane.pages-at-once-sized-from-the-machine`, `activity.lane.overlap-different-processors`
- Tests: fichero-server/tests/unit/jobs/test_pages_at_once_sized_from_the_machine_5931.py
- Depends on: 6.7, 6.5
- Size: M

#### Step 6.9 — Threads set once per plan; the embedder forks before threads (proposed 2026-10-27) (#6229, #6237)
- Behaviours: `activity.lane.torch-threads-set-once-per-plan`, `activity.lane.embedder-forks-before-threads`
- Tests: fichero-server/tests/unit/llm/test_torch_threads_set_once_per_plan_6229.py, fichero-server/tests/unit/db/test_embedder_forks_before_threads_6237.py
- Depends on: 6.5
- Size: M

#### Step 6.10 — The fit learned from runs, per engine (proposed 2026-10-27) (#5931, #5956, #5641)
- Behaviours: `activity.lane.fit-learned-from-runs`, `activity.lane.spacy-threads-one-pipeline-each`, `activity.lane.mlx-one-model-batched-on-the-gpu`, `activity.lane.fit-skips-a-busy-machine`
- Tests: fichero-server/tests/unit/jobs/test_compute_fit_learned_from_runs_5931.py, fichero-server/tests/unit/knowledge/test_spacy_threads_one_pipeline_each_5956.py, fichero-server/tests/unit/llm/test_mlx_one_model_batched_5641.py
- Depends on: 6.8, 6.9
- Size: M

#### Step 6.11 — The run records what it chose, and shows it graphically (proposed 2026-10-27) (#6215, #6229)
- Behaviours: `activity.run.records-what-it-chose-per-page`, `activity.lane.compute-shown-graphically`
- Tests: fichero-server/tests/unit/recipes/test_run_records_what_it_chose_per_page_6215.py, fichero-server/tests/unit/recipes/test_run_status_serves_the_compute_choice_6229.py, fichero/Tests/Unit/general/Views/Activity/ComputeChoiceViewTests.swift
- Depends on: 6.10
- Size: M

#### Step 6.12 — The writer takes one batch per page; image steps on threads (proposed 2026-10-27) (#6236, #6212, #6192)
- Behaviours: `activity.lane.writer-batched-per-page`, `activity.lane.opencv-threads-one-page-a-task`
- Tests: fichero-server/tests/unit/knowledge/test_names_step_writes_one_batch_per_page_6236.py, fichero-server/tests/unit/importers/test_opencv_threads_one_page_a_task_6192.py
- Depends on: 6.5
- Size: M

#### Step 6.13 — Scale-out on Hugging Face Jobs and ACEnet: batches, result files, one import (proposed 2026-10-27) (#5642, #5398, #6233)
- Behaviours: `activity.lane.scale-out-batches-and-result-files`
- Tests: fichero-server/tests/unit/remote_read/test_scale_out_batches_6233.py, fichero-server/tests/unit/remote_read/test_sizing.py, fichero-server/tests/unit/remote_read/test_slurm_target.py
- Depends on: 6.10, 6.12
- Size: M

#### Step 6.14 — Foreground first: what the person opens jumps the queue, in the view's order, and drops back (#6352)
- Behaviours: `activity.foreground.open-jumps-the-queue`, `activity.foreground.order-is-the-views`, `activity.foreground.drops-back-when-moved-on`, `activity.foreground.background-never-starved`, `activity.foreground.shown-in-activity`
- Tests: fichero-server/tests/unit/jobs/test_person_started_work_goes_first_5820.py, test_foreground_first.py (not yet written), ForegroundReportTests.swift (not yet written), ActivityForegroundRowTests.swift (not yet written)
- Depends on: 6.5
- Size: M

Engine first: the `foreground_rank` on the row, the `PUT /api/activity/foreground` route with its per-client sets and the 90 s expiry, the pick order (foreground, then watched for another reason, then person-started, then background; one in four to the rest; the five-minute age), each with its test red then green; then the app: one `ForegroundReporter` fed by the Preview, the browser and the Activity selection, debounced 300 ms with the 30 s heartbeat, and the Activity row and summary wording. Nothing here creates work; the recipe designer's and the editor's own triggers stay where they are (`source/image-enhancement.md` Stage 5).

- test (to write): `test_foreground_first.py` in fichero-server/tests/unit/jobs/ (the set marks and unmarks; rank order within a page and across pages; the running job is untouched; one in four and the five-minute age; a second client; expiry)
- test (to write): `ForegroundReportTests.swift` in fichero/Tests/Unit/general/App/ (what each view reports and in what rank; the debounce; the heartbeat; two windows)
- test (to write): `ActivityForegroundRowTests.swift` in fichero/Tests/Unit/general/Views/Activity/ (the row's "Next: open in Preview" and the summary line)

### Stage 7 — The summary the window reads (engine)

#### Step 7.1 — Stage counts, pace and cost on the live block (#5960)
- Behaviours: `activity.summary.stage-counts`, `activity.summary.eta-basis`, `activity.summary.cost-so-far`
- Tests: fichero-server/tests/unit/api/test_live_block_stage_counts_5960.py, fichero-server/tests/unit/api/test_live_block_eta_basis_5960.py, fichero-server/tests/unit/api/test_live_block_cost_5960.py
- Size: M

#### Step 7.2 — One row per run; every failed page; one line per page (#5960)
- Behaviours: `activity.summary.one-row-per-run-in-list`, `activity.run.failed-pages-paged`, `activity.log.one-line-per-page`
- Tests: fichero-server/tests/unit/api/test_run_is_not_also_a_jobs_row_5960.py, fichero-server/tests/unit/api/test_run_failed_pages_paged_5960.py, fichero-server/tests/unit/api/test_person_log_one_line_per_page_5960.py
- Size: M

#### Step 7.3 — Pause reaches a recipe's step (#5933)
- Behaviours: `activity.recipe-run.pause-reaches-its-step`
- Tests: fichero-server/tests/unit/recipes/test_recipe_pause_5933.py
- Size: S

### Stage 8 — The window (app)

#### Step 8.1 — Three groups, one row, one subtitle, the person's log (#5960, #5839)
- Behaviours: `activity.window.now-upnext-done-today`, `activity.window.row-subtitle`, `activity.window.acts-on`, `activity.log.person-reads-like-a-copy-history`
- Tests: ActivityWindowGroupsTests.swift (deleted with the section rows, #6441), fichero/Tests/Unit/general/Models/ActivityRowSubtitleTests.swift
- Depends on: 7.1, 7.2
- Size: M

#### Step 8.2 — Started by; one surface; what it made (#5354, #5245, #1830)
- Behaviours: `activity.window.started-by`, `activity.window.one-surface`, `activity.window.what-it-made`, `activity.delete-by-workflow-run`
- Tests: fichero/Tests/Unit/general/Models/ActivityDetailsTests.swift, fichero/Tests/Unit/general/Models/ActivityTableTests.swift
- Size: M

#### Step 8.3 — Each folder says which steps are done on it (#5642)
- Behaviours: `activity.run.folder-steps-done`
- Tests: fichero-server/tests/unit/recipes/test_folder_shows_steps_done.py, fichero/Tests/Unit/general/Models/ProjectRunStripTests.swift
- Size: M

#### Step 8.4 — An import and a conversion are job rows (engine, then app) (#5354)
- Behaviours: `activity.window.one-surface`
- Tests: `test_import_is_a_job_row_5354`, a file in fichero-server/tests/unit/api (to write)
- Size: M

Each writes ONE row to the jobs table (kinds `import` and `convert-library`: name, ran_on, done/total, state, reason, started_by). `IngestProgressView` and `ConversionNotice` then read that row. The app never invents a row.

### Stage 9 — The Mac's own work, and the lanes' efficiency

#### Step 9.1 — The Mac's own work is rows (#5359)
- Behaviours: `activity.global-work-is-the-macs`, `activity.model-work-visible`
- Tests: fichero-server/tests/unit/api/test_routes_local_models.py
- Size: M

#### Step 9.2 — Stage by stage, no juggling (#5939)
- Behaviours: `activity.run.stage-by-stage-no-model-juggling`
- Tests: fichero-server/tests/unit/jobs/test_model_order_5939.py, fichero-server/tests/unit/jobs/test_one_model_at_a_time_on_the_lane.py
- Depends on: 6.3
- Size: M

#### Step 9.3 — Pages pipeline between steps; a Kraken page takes seconds (#5370, #6178)
- Behaviours: `activity.run.pipeline-pages`, `engine.kraken-page-time-is-seconds`
- Tests: fichero-server/tests/perf/test_recipe_run_100_pages.py, fichero-server/scripts/bench_same_model_pages.py
- Depends on: 6.5, 9.2
- Size: M

#### Step 9.4 — Kraken workers; lines batched per call (#5370)
- Behaviours: `activity.run.kraken-workers`, `activity.run.lines-batched-per-call`
- Tests: fichero-server/tests/unit/jobs/test_kraken_on_the_lane.py
- Depends on: 9.3
- Size: M

#### Step 9.5 — Progress written on purpose (#5376)
- Behaviours: `activity.run.progress-on-purpose`
- Tests: fichero-server/tests/unit/execution/test_record_keeps_all_history_5376.py
- Size: S

#### Step 9.7 — Cloud by default per step; batch where the provider has it (#6233, #6234)
- Behaviours: `activity.run.cloud-batch`
- Tests: fichero-server/tests/unit/jobs/test_provider_share.py
- Depends on: 6.4
- Size: S

### Stage 10 — Parked: owned elsewhere

#### Step 10.1 — Where and estimate; the recipe declares what runs by itself (#5240, #4950, #5245)
- Behaviours: `activity.run.where-and-estimate`, `activity.recipe.declares-automatic`, `activity.derived.recompute-is-one-step`
- Tests: fichero-server/tests/unit/recipes/test_what_runs_by_itself_5362.py
- Size: M

#### Step 9.6 — Trashed pages leave the run; Redo a step (#6232, #6231)
- Behaviours: `activity.run.trashed-pages-leave-the-run`, `activity.redo.one-way-per-step`
- Tests: fichero-server/tests/unit/recipes/test_step_rerun_on_folder.py, fichero-server/tests/unit/recipes/test_start_stop_restart_resumes.py
- Depends on: 6.4
- Size: M

#### Step 10.2 — The folded asks (#2277, #5116, #5117)
- Behaviours: `activity.columns-move-into-activity-view`, `activity.step-click-jumps-to-comparison`, `activity.run-control-is-global`, `activity.simple-for-its-reader`
- Tests: ActivityWindowGroupsTests.swift (deleted with the section rows, #6441)
- Size: S

### Stage 11 — The PARTIAL lines: finishing what is partly built (placed on approval, 2026-10-27)

Each step is the unbuilt rest of five lines, in issue order; a step's tests are the tests its lines
already name. Nothing here blocks Stages 1 to 5; a step burns down with its issues.

#### Step 11.1 — The rest of #4343, #4346, #4402, #4420, #4925
- Behaviours: `activity.window.cost`, `activity.window.honest-state`, `activity.pause.cancel-long-call`, `activity.engine.warm-up-failures-are-said`, `activity.derived.names-its-inputs`
- Tests: fichero-server/tests/unit/jobs/test_run_tree_rolls_up.py, fichero-server/tests/unit/security/test_auth_refusals_say_why.py, fichero/Tests/Unit/general/Models/ActivityStoreRunsTests.swift, fichero/Tests/Unit/general/Models/ActivityWindowTimesAndStateTests.swift
- Size: S

#### Step 11.2 — The rest of #5016, #5240, #5353
- Behaviours: `activity.window.clear-finished`, `activity.remote-under-its-step`, `activity.one-job-model`, `activity.jobs-are-a-tree`, `activity.jobs-follow-the-graph`
- Tests: fichero-server/tests/unit/api/test_remote_runs_in_activity.py, fichero-server/tests/unit/jobs/test_batches_are_jobs.py, fichero-server/tests/unit/jobs/test_chat_on_the_lane.py, fichero-server/tests/unit/jobs/test_run_tree_rolls_up.py
- Size: S

#### Step 11.3 — The rest of #5354, #5355, #5356
- Behaviours: `activity.window.all-projects`, `activity.pause.global`, `activity.pause.global-survives-relaunch`, `activity.pause.per-job`, `activity.pause.controls-are-actions`
- Tests: fichero-server/tests/unit/jobs/test_derivatives_on_the_lane.py, fichero-server/tests/unit/jobs/test_every_kind_has_its_controls.py, fichero-server/tests/unit/jobs/test_job_queue.py, fichero-server/tests/unit/jobs/test_runs_are_jobs.py
- Size: S

#### Step 11.4 — The rest of #5356, #5357
- Behaviours: `activity.pause.one-start-stop`, `activity.durable.queue-is-rows`, `activity.durable.enqueue-with-the-change`, `activity.durable.lease-not-fail`, `activity.durable.paused-stays-paused`
- Tests: fichero-server/tests/unit/jobs/test_a_paused_waiter_is_paused_not_failed.py, fichero-server/tests/unit/jobs/test_derivatives_on_the_lane.py, fichero-server/tests/unit/jobs/test_durable_5357.py, fichero-server/tests/unit/jobs/test_job_queue.py
- Size: S

#### Step 11.5 — The rest of #5357, #5358
- Behaviours: `activity.durable.poison-item`, `activity.durable.nothing-twice`, `activity.throttle.background-qos`, `activity.throttle.lanes`, `activity.lane.load-once`
- Tests: fichero-server/tests/unit/jobs/test_derivatives_on_the_lane.py, fichero-server/tests/unit/jobs/test_durable_5357.py, fichero-server/tests/unit/jobs/test_job_queue.py, fichero-server/tests/unit/jobs/test_kraken_on_the_lane.py
- Size: S

#### Step 11.6 — The rest of #5358
- Behaviours: `activity.lane.group-by-model`, `activity.lane.co-run-only-if-it-fits`, `activity.lane.measures-processors`, `activity.throttle.watched-first`, `activity.throttle.hand-started-waits-for-memory-and-heat`
- Tests: fichero-server/tests/unit/jobs/test_chat_on_the_lane.py, fichero-server/tests/unit/jobs/test_job_queue.py, fichero-server/tests/unit/jobs/test_kraken_on_the_lane.py, fichero-server/tests/unit/jobs/test_local_model_pages_on_the_lane.py
- Size: S

#### Step 11.7 — The rest of #5358, #5359
- Behaviours: `activity.throttle.power-heat-memory`, `activity.every-worker-is-a-row`, `activity.every-kind-reports`, `activity.kraken-mlx-inference-visible`, `activity.nlp-visible`
- Tests: fichero-server/tests/unit/api/test_routes_local_models.py, fichero-server/tests/unit/jobs/test_deliberate_wait_is_not_a_stall.py, fichero-server/tests/unit/jobs/test_derivatives_on_the_lane.py, fichero-server/tests/unit/jobs/test_kraken_on_the_lane.py
- Size: S

#### Step 11.8 — The rest of #5360, #5361, #5362
- Behaviours: `activity.derived.stale-is-marked`, `activity.derived.coalesced`, `activity.auto.reextract-on-change`, `activity.derived.person-work-kept`, `activity.auto.on-add`
- Tests: fichero-server/tests/unit/api/test_names_follow_a_correction.py, fichero-server/tests/unit/api/test_routes_entity_inspector.py, fichero-server/tests/unit/db/test_stale_vectors_marked_5360.py, fichero-server/tests/unit/jobs/test_job_queue.py
- Size: S

#### Step 11.9 — The rest of #5362, #5415
- Behaviours: `activity.auto.what-runs-by-itself`, `activity.window.table`, `activity.window.expand`, `activity.window.working-on`, `activity.window.measures`
- Tests: fichero-server/tests/unit/jobs/test_run_tree_rolls_up.py, fichero-server/tests/unit/recipes/test_what_runs_by_itself_5362.py, fichero/Tests/Unit/general/Models/ActivityTableTests.swift
- Size: S

#### Step 11.10 — The rest of #5415, #5420
- Behaviours: `activity.window.absolute-times`, `activity.window.grouped-by-project`, `activity.window.row-shows-lane-state-reason`, `activity.popover.summary`, `activity.ghg.estimate-with-its-basis`
- Tests: fichero-server/tests/unit/api/test_activity_window_absolute_times.py, fichero-server/tests/unit/jobs/test_ghg_estimate_with_its_basis_5420.py, fichero/Tests/Unit/general/Models/ActivityWindowTimesAndStateTests.swift
- Size: S

#### Step 11.11 — The rest of #5434, #5540, #5561
- Behaviours: `activity.document.what-has-been-run`, `activity.run.strip-tells-the-truth`, `activity.details.heading-names-not-ids`, `activity.details.progress-counts`, `activity.details.open-in-the-app`
- Tests: fichero-server/tests/unit/api/test_document_run_history.py, fichero-server/tests/unit/jobs/test_a_try_row_counts_its_pages_2026_10_20.py, fichero-server/tests/unit/jobs/test_activity_details_5561.py, fichero-server/tests/unit/recipes/test_recipe_row_counts_each_page_once_5871.py
- Size: S

#### Step 11.12 — The rest of #5585, #5606, #5621
- Behaviours: `activity.lane.thumbnails-first`, `activity.waiting-says-why`, `activity.list-and-tree-agree`, `activity.mode.start-stop`, `activity.throttle.recheck-when-it-clears`
- Tests: fichero-server/tests/unit/importers/test_imported_pages_counted_once_5690.py, fichero-server/tests/unit/importers/test_names_step_not_starved_by_drafts_5690.py, fichero-server/tests/unit/jobs/test_activity_one_truth_5606.py, fichero-server/tests/unit/jobs/test_start_stop_mode.py
- Size: S

#### Step 11.13 — The rest of #5621, #5622, #5623, #5634, #5635
- Behaviours: `activity.pause.per-queue`, `activity.throttle.one-heavy-when-memory-tight`, `activity.details.what-it-works-on-now`, `activity.window.clear-failed`, `activity.popover.mac-state-row`
- Tests: fichero-server/tests/unit/jobs/test_clear_failed_5634.py, fichero-server/tests/unit/jobs/test_one_heavy_when_memory_tight.py
- Size: S

#### Step 11.14 — The rest of #5655, #5685, #5740, #5758, #5839
- Behaviours: `activity.no-project-label-for-the-always-there-project`, `activity.run.says-what-it-reads`, `activity.remote.actions`, `activity.run.step-honest-about-lost-pages`, `activity.window.expands-to-pages`
- Tests: fichero-server/tests/unit/jobs/test_queue_summary_and_items_5839.py, fichero-server/tests/unit/mcp/test_run_says_what_it_reads_5685.py, fichero-server/tests/unit/recipes/test_a_step_that_loses_pages_is_partial.py, fichero-server/tests/unit/remote_read/test_read_at_scale_job.py
- Size: S

#### Step 11.15 — The rest of #5839, #5843
- Behaviours: `activity.window.next-in-run-order`, `activity.window.waiting-looks-waiting`, `activity.window.queue-summary`, `activity.read.get-runs-no-model`, `activity.engine.restart-says-why`
- Tests: fichero-server/tests/unit/api/test_activity_order_live_run_first.py, fichero-server/tests/unit/api/test_no_model_work_in_gets.py, fichero-server/tests/unit/api/test_no_model_work_in_gets_at_any_depth.py, fichero-server/tests/unit/api/test_previous_stall_in_health_5843.py
- Size: S

#### Step 11.16 — The rest of #5845, #5846, #5850
- Behaviours: `activity.lane.no-wait-on-a-job-that-will-not-run`, `activity.lane.same-model-pages-together`, `activity.read.page-read-once`, `activity.log.persons-log`, `activity.log.developer-level`
- Tests: fichero-server/tests/unit/api/test_document_text_never_reads.py, fichero-server/tests/unit/jobs/test_person_log_levels.py, fichero-server/tests/unit/jobs/test_same_model_pages_together.py, fichero/Tests/Unit/general/Models/ActivityDetailsTests.swift
- Size: S

#### Step 11.17 — The rest of #5851, #5852, #5860
- Behaviours: `activity.window.live-block`, `activity.window.background-group`, `activity.window.history-group`, `activity.popover.same-summary`, `activity.jobs-poll-off-the-loop`
- Tests: fichero-server/tests/unit/api/test_activity_jobs_off_the_loop_5860.py, fichero-server/tests/unit/api/test_activity_order_live_run_first.py, fichero-server/tests/unit/jobs/test_activity_jobs_get_off_the_loop.py, fichero-server/tests/unit/jobs/test_activity_summary_one_source.py
- Size: S

#### Step 11.18 — The rest of #5863, #5865, #5868, #5873, #5876
- Behaviours: `activity.lane.each-unit-its-own-lane`, `activity.engine.embedder-model-missing-says-so`, `activity.reconnects-after-engine-restart`, `activity.runner.stale-run-sweep-on-background-loop`, `activity.runner.waiting-page-poll-backoff`
- Tests: fichero-server/tests/unit/db/test_embedder_model_missing_says_so.py, fichero-server/tests/unit/db/test_search_model_downloads_in_the_app.py, fichero-server/tests/unit/jobs/test_fable_runner_p2.py, fichero-server/tests/unit/jobs/test_hosted_page_beside_local_5863.py
- Size: S

#### Step 11.19 — The rest of #5878, #5879, #5889, #5890, #5899
- Behaviours: `activity.runner.snapshot-lists-batch-once`, `activity.runner.dead-lane-thread-wakes-lane`, `activity.engine.auth-never-hangs`, `activity.engine.app-db-lock-names-its-holder`, `activity.read.get-embeds-its-own-query`
- Tests: fichero-server/tests/unit/api/test_get_embeds_its_own_query.py, fichero-server/tests/unit/jobs/test_app_db_lock_never_hangs.py, fichero-server/tests/unit/jobs/test_fable_runner_p2.py, fichero-server/tests/unit/llm/test_providers.py
- Size: S

#### Step 11.20 — The rest of #5899, #5912, #5920, #5937, #5938
- Behaviours: `activity.read.claims-backfill-is-a-lane-job`, `activity.stream-reconnects-after-a-sharing-switch`, `activity.lane.one-model-at-a-time`, `activity.run.partial-said-on-a-done-row`, `activity.lane.hold-limit-keeps-the-slot`
- Tests: fichero-server/tests/unit/jobs/test_hold_limit_says_what_happened_5938.py, fichero-server/tests/unit/jobs/test_lane_rescans_when_the_state_moved_5920.py, fichero-server/tests/unit/jobs/test_one_model_at_a_time_on_the_lane.py, fichero-server/tests/unit/jobs/test_partial_is_said_on_a_done_row_5937.py
- Size: S

#### Step 11.21 — The rest of #5939, #5957, #5958, #5959, #5960
- Behaviours: `activity.lane.model-order`, `activity.window.every-state-has-its-words`, `activity.window.waiting-run-reads-waiting`, `activity.run.pages-counted-once`, `activity.window.three-groups`
- Tests: fichero-server/tests/unit/jobs/test_model_order_5939.py, fichero-server/tests/unit/jobs/test_pages_are_counted_once_5959.py, fichero-server/tests/unit/recipes/test_recipe_row_counts_each_page_once_5871.py, fichero-server/tests/unit/recipes/test_recipe_row_status_5870_5871.py
- Size: S

#### Step 11.22 — The rest of #5960
- Behaviours: `activity.window.one-row-per-run`, `activity.window.stage-bar`, `activity.window.one-button`, `activity.window.project-prefix`, `activity.window.up-next`
- Tests: fichero/Tests/Unit/general/Models/ActivityStageBarTests.swift, ActivityWindowGroupsTests.swift (deleted with the section rows, #6441)
- Size: S

#### Step 11.23 — The rest of #5960
- Behaviours: `activity.window.done-today`, `activity.window.open-a-run`, `activity.window.page-grid`, `activity.window.no-empty-prose`, `activity.popover.now-plus-next`
- Tests: fichero-server/tests/unit/jobs/test_failed_at_on_the_jobs_list.py, fichero/Tests/Unit/general/Models/ActivityNoEmptyProseTests.swift, fichero/Tests/Unit/general/Models/ActivityOpenedRunTests.swift, fichero/Tests/Unit/general/Models/ActivityPageGridTests.swift
- Size: S

#### Step 11.24 — The rest of #5960, #6109
- Behaviours: `activity.summary.where-and-model`, `activity.summary.up-next`, `activity.run.page-states`, `activity.log.problems-first`, `activity.service.refusals-in-the-engines-words`
- Tests: fichero-server/tests/unit/api/test_live_block_where_and_model_5960.py, fichero-server/tests/unit/api/test_log_problems_first_5960.py, fichero-server/tests/unit/api/test_run_page_states_5960.py, fichero-server/tests/unit/api/test_summary_up_next_5960.py
- Size: S

#### Step 11.25 — The rest of #6125, #6126, #6129, #6134
- Behaviours: `activity.run.row-matches-details`, `activity.up-next.follow-on-work-is-folded-into-a-live-run`, `activity.run.stages-before-search-do-not-embed`, `activity.machine.models-held`, `activity.run.stage-names-each-reader`
- Tests: fichero-server/tests/unit/execution/test_models_held_6129.py, fichero-server/tests/unit/recipes/test_reader_per_material_to_spec.py, fichero/Tests/Unit/general/Models/ActivityModelsHeldTests.swift, fichero/Tests/Unit/general/Models/ActivityStageReadersTests.swift
- Size: S

#### Step 11.26 — The rest of #6176
- Behaviours: `engine.run-account-reads-off-the-loop`
- Tests: fichero-server/tests/unit/workflows/test_run_account_reads_off_the_event_loop_6176.py
- Size: S

#### Step 11.27 — A refused step records why, #6354
- Behaviours: `activity.run.refusal-is-recorded`
- Tests: fichero-server/tests/unit/api/test_chain_step_project_and_refusal_6354.py
- Size: S

#### Step 11.28 — The rest of #5635: the popover names at most five pieces of work
- Behaviours: `activity.popover.at-most-five`
- Tests: fichero/Tests/Unit/general/Views/Activity/ActivityPopoverWorkCapTests.swift
- Size: S

#### Step 11.29 — Delete on every row, the archive mark beside it (#6583; built 2026-11-13 night, PARTIAL: the app's Undo and Show Archived)
- Behaviours: `activity.window.delete-any-row`
- Tests: fichero-server/tests/unit/jobs/test_delete_any_row_6583.py, fichero-server/tests/unit/jobs/test_archive_old_runs_6583.py, fichero/Tests/Unit/general/Models/ActivityDeleteAnyRowTests.swift
- Depends on: 11.13
- Size: S

The redefinition (Delete removes, Archive hides) and the rest of the verbs live in `activity-pane.md` (`activity.pane.archive-old-runs`, Stage 2).

### Stage 12 — A row says its step (design review 2026-12-10; DRAFT until the owner rules)

After `source/recipes-run.md` Step 7.1, which serves the name these rows show.

#### Step 12.1 — Step rows, Tool rows and the made list say the step and the tool in words; the workflow's name only in the Details
- Behaviours: `activity.names.step-row-says-the-step`, `activity.names.tool-row-says-the-tool-in-words`, `activity.names.workflow-name-only-in-the-details`
- Tests: ActivityStepRowNameTests, ActivityToolRowNameTests, ActivityDetailsToolsLineTests (fichero/Tests/Unit/general/Views/Activity/, to write); test_job_tree_step_rows_carry_the_step_name (fichero-server/tests/unit/execution/, to write)
- Size: M

### Stage 13 — What the tree still hides (conventions review 2026-12-10; DRAFT until the owner rules)

After the tree lines of "Ruled 2026-12-08" (#7330), which give the rows these steps act on.

#### Step 13.1 — A cut reason is readable on the row; a fold row opens; no project says so
- Behaviours: `activity.pane.cut-reason-is-readable-on-the-row`, `activity.pane.no-project-says-so`
- Tests: ActivityRowReasonTests, ActivityMenuWordsTests (fichero/Tests/Unit/general/Views/Activity/Pane/, to write); fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneOutlineTests.swift, fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneFiltersTests.swift (extended)
- Size: M

#### Step 13.2 — A file row's verbs (after question 10)
- Behaviours: `activity.pane.file-row-has-its-verbs`
- Tests: fichero/Tests/Unit/general/Views/Activity/Pane/ActivityRowControlsTests.swift (extended)
- Depends on: 13.1
- Size: S

### Stage 14 — Activity leaves the main window (owner 2026-12-10)

Beside the other stages: it removes code and waits on none of them. Steps 1.1 and 5.8 built the offer this stage takes
back. The Models pane goes in the same change (`models-and-compute-window.md`, Step 6.5).

#### Step 14.1 — No Activity pane, mode or Inspector section in a main window; what is left opens the window (#6441)
- Behaviours: `activity.main-window.no-pane-kind`, `activity.main-window.no-sidebar-mode`, `activity.main-window.no-inspector-section`, `activity.main-window.opens-the-window`
- Tests: MainWindowHasNoActivityPaneTests, MainWindowHasNoActivityModeTests (fichero/Tests/Unit/general/Views/Shell/, to write); fichero/Tests/Unit/general/Models/ActivityPane/ActivityPaneKindTests.swift, fichero/Tests/Unit/general/Models/ActivityPane/ActivityWindowIsAPaneTests.swift, fichero/Tests/Unit/general/Views/Shell/PaneHeadKindSwitcherParityTests.swift (changed)
- Size: M

### Stage 15 — The job kinds and their names (surface review 2026-12-10; DRAFT until the owner rules)

Beside the other stages: it changes names and adds tests, and waits on none of them.

#### Step 15.1 — Every kind has a name in the product's words, and the table is kept by a test
- Behaviours: `activity.kinds.every-kind-has-a-name`, `activity.kinds.names-in-the-products-words`, `activity.kinds.the-table-is-the-registry`
- Tests: test_every_job_kind_has_a_name_in_words, test_job_kind_names_use_the_products_words, test_every_job_kind_is_in_the_spec_table (fichero-server/tests/unit/jobs/, to write)
- Size: S

### Stage 16 — Where lists every place; a place's scope is not a typed filter (owner 2026-12-21, #8347; DRAFT for review)

Beside the other stages. Fichero Server first, then the app.

#### Step 16.1 — Where lists every place from the one source, a place not set up included (#8347)
- Behaviours: `activity.where.every-place-from-the-one-source`, `activity.where.a-place-not-set-up-is-shown`
- Tests: test_activity_where_lists_every_place.py (fichero-server/tests/unit/api/, to write), ActivityWhereTests (to write)
- Size: M

#### Step 16.2 — Choosing a place scopes the list, and the filter field shows only what was typed (#8347)
- Behaviours: `activity.where.choosing-a-place-scopes-the-list`, `activity.where.scope-is-not-a-typed-filter`
- Tests: ActivityWhereTests (to write)
- Depends on: 16.1
- Size: S

## Test matrix

Fixture: two recorded job trees from the engine's route (a recipe run with two steps, one step retried on one page and re-run with another model; a second run touching one of the same pages), the run records behind them, and a pane list with one Activity leaf. Every test above reads these; none drives a live engine.

## Decisions

- 2026-11-28 owner: q.29 Split `activity-pane.md` and `models-chains-and-projects.md`, and merge the segment and training specs (6)? Answer: yes, one spec lane, in Phases 1 and 2. (moved from the questions list, #8514)
- 2026-11-28 manager (#7119): The fix for the spinners is one source: the engine's job tree. Run, Step, File, Tool (#7118) needs an engine tool-level change first, then the outline. (moved from the master plan of 2026-11-28, §4.5, #8514)
- 2026-12-13 owner: Ruled 2026-12-13: Activity says what is done and on what; the run's row is the recipe's name alone. (moved from the old build order, §Milestone audit (2026-12-03), #8514)
- 2026-12-10 owner: The main window hides the Activity pane and the Models pane, each in its own window only, with no windowing redesign; the 15 task routes fold into activity jobs, each start an action that reports as a job. (moved from the old build order, §In order, #8514)

## Open questions — answered (the review's proposals, accepted by the manager 2026-11-13 night)

1. A FILE row is the document with its page count ("Register 3 · 120 pages"); pages under a disclosure.
2. The `document_id` filter: measure first; the bar is a join over 200 ms on the 100k-page fixture.
3. The automatic kinds at launch are paused like everything; the alert rolls them into one line; Continue All includes them.
4. Compare two runs: dropped; the Inspector's versions section shows the figures side by side.
5. No automatic Continue after a rate limit: the back-off is the automatic retrying; the row's fix is "Wait 2 minutes, then
   Continue", its button enabling when the wait is up.
6. Provider cap: a setting; the default is the network lane's width (8), since a smaller cap held a lane slot while a call
   waited for a provider slot (`test_provider_share.py`).
7. Undo of Delete: yes; `workflow_run.delete` becomes undoable too.
8. `unexpected`: "Something went wrong in Fichero, not in your files." + Try Again + Report Bug; the exception type only in Copy
   Details.

## Open questions — for the owner

9. **Ruled** (manager 2026-11-30; the owner may change it): not built. Question 8 above sets how long history is kept; no setting is added until someone asks for one. Auto-archive of finished runs after N days: a setting, default OFF; wanted at all, and N?
10. **A file row's verbs (UX review 2026-12-10).** `activity.run.failed-page-inline` gives a failed page "exactly Restart and Show Page". Should every file row offer Show Page, and a failed one Copy Details as well, in its context menu and in Project › Activity (`activity.pane.file-row-has-its-verbs`)? Recommended: yes.
11. **Where the Table / Graph / Visual switch sits (UX review 2026-12-10).** In the content above the table, as built, or in the window's toolbar? Recommended: the toolbar (no main window has the pane, decision 43).
12. **A workspace saved with an Activity, Activity Graphs or Models leaf (2026-12-10).** Once no main window shows those panes, what does such a workspace do when it is restored? Recommended: it opens without that leaf, the neighbouring pane taking its room, and nothing else opens by itself.
13. **The compact stack's Activity screen (2026-12-10).** An iPhone, and an iPad in one narrow window, have no second window to open. Does the compact stack keep its Activity screen there? Recommended: yes, on a device with one window only; the Mac's main window loses it with the mode.
14. **The names of the job kinds (surface review 2026-12-10).** The table under "the job kinds and their names" proposes seven new names. Are they right, and should the two ids spelled with an underscore (`kg_metrics`, `vector_repair`) be respelled with a hyphen like the rest, which changes stored rows? Recommended: take the seven names; leave the two ids, which no person sees.

## Open questions

- The table of job kinds (52 kinds) has three draft lines the owner approves: one kind shows its id for a name, seven names are proposed. (asked 2026-12-11 in the old build order, §In order; moved #8514)
