# Recipes that run by themselves — Design Spec (#4739, #7174)

> Milestone: automation
> Manual: TBD — a "Recipes that run by themselves" section: that a project's recipe can run when pages are added, when
> a reading is corrected or at a set time; where to set that; how to pause it or run it now; where its runs are listed;
> and that it never spends past the project's cap unasked.
>
> Design-led (Testing Constitution). **Status: DRAFT, written 2026-12-11 — not approved; the owner approves.** Written
> from the owner's rulings of 2026-12-10 (paraphrased, listed under "Rulings") and the design review of that day. The four
> questions of that review were ruled by the owner on 2026-12-13, each as the position this spec was written to; they
> are listed under "The four positions, accepted".
>
> **Owns / Does not own.** This spec OWNS what a person sets so that a recipe, a step or a tool runs unasked: the
> record Fichero Server keeps for it, its five actions, how each kind of "when" starts a run, the refusals, and where
> the app shows and sets it (a group in the Recipes window's Inspector, one sheet, a list in Activity). It replaces
> `../ui/automation.md`, whose lines describe the older schedules and file triggers until Stage 5 here removes them.
> It does NOT own: a recipe run itself (`recipes-run.md`); runs as jobs, the job kinds and Activity's list
> (`../ui/activity-pane.md`); tying a folder on disk to a project (`synced-folder.md`); the re-read of an edited line
> (`segment-actions.md`); the Recipes window (`../ui/recipes-window.md`); removing a run's results (#1832); the
> spending caps (`../ai/cloud-permission-and-spend.md`).
> Tags: [OK] built · [PARTIAL] exists in part · [GAP] not built. Each line says its half: **app** or **Fichero
> Server**. Ids here are `recipes.auto.*`.

## Rulings (owner, 2026-12-10; paraphrased)

1. **Schedules and triggers stay as a capability.** They need a UX of their own and a spec; this is the spec.
2. **Batches retire.** A recipe run over a selection is the batch, so nothing here starts a batch.
3. **Every write goes through the one action route**, audited.
4. **The words** are recipe, step, tool, instructions and ingredients, and what a person opens is a Project.

## The four positions, accepted (owner, 2026-12-13; Runs-by-itself questions 1 to 4)

| Question | The position this spec is written to | Where it is written |
|---|---|---|
| 1 | "Runs by itself" is the one name. No screen says Schedules, Triggers or cron. | `recipes.auto.words.runs-by-itself-is-the-one-name` |
| 2 | A trigger on a bare folder of the disk goes. A file starts a recipe only after it is a page, through the synced folder's intake and the importer. | `recipes.auto.record.scope-is-never-a-path`, `recipes.auto.app.a-disk-folder-is-not-chosen-here` |
| 3 | A set time missed while the project was closed runs once at open, at background priority, and waits for a yes only where it would spend money. | `recipes.auto.at.a-missed-time-runs-once-at-open` |
| 4 | "When another recipe finishes" is not in the first cut. It is the last step here and is built only when a project needs it. | `recipes.auto.after.another-recipe-finishes` |

## Intent

A historian who photographs a box every week wants the recipe to read the new pages without being asked, and to find
the work done in the morning. Fichero Server already does most of that through the job queue: the recipe runs on what
an import brings, a synced folder's files come in as pages, and a corrected line is read again. Beside it sits an
older system of schedules and file triggers, with its own scheduler and its own folder watcher, never released and
not on the action route. This spec keeps the capability and one idea on screen: **when a recipe runs by itself**. A
recipe in a project has a short list of "whens". Each is stored in one small record and run by the one job queue and
the one folder watcher. The older engine is removed in a later step.

## What exists today (checked 2026-12-11)

**The older system: schedules and file triggers.** Counted in the tree on 2026-12-11.

| Part | Where | State |
|---|---|---|
| Schedules, 9 operations under `/api/schedules` | `fichero-server/src/fichero_server/api/routes/workflow/schedules.py`, `workflows/scheduler.py` (on APScheduler), `models/schedules.py` | Works when called. Cron, interval or once. |
| File triggers, 8 operations under `/api/triggers` | `api/routes/workflow/triggers.py`, `workflows/file_watcher.py` (on watchdog), `models/file_triggers.py` | Works when called. Watches a folder of the disk and hands the recipe a file path; it does not import the file. |
| Start-up | `init_scheduler` and `init_file_watcher` are defined and nothing calls them | After Fichero Server restarts nothing fires until a client calls a schedules or triggers route for the project. |
| Action route, audit, undo | The action registry registers no schedule or trigger action | Against ruling 3 (`automation.audit-trail`, #4739). |
| Running on chosen pages | A schedule that names pages is refused with 422 | `automation.schedule.runs-on-chosen-documents`, #5410. |
| How a run starts | One file: the runner a person's run uses, with `started_by` "schedule" or "trigger". Several files: the batch manager | The batch path is the one ruling 2 retires. |
| The app | `fichero/fichero/Views/Library/Automation` (ten files), four `Automation*` files under `Services`, sidebar rows, Add menu items, menu verbs, a part of Settings | All behind one feature flag, off by default (`automation.feature-gated`). |
| MCP and the command line | None | |

**The newer system: what a project's recipe does by itself.**

| Part | Where | State |
|---|---|---|
| The recipe runs on what an import brings | `recipes/runner.py`, `material_arrived`, one job with `started_by` "import" | Built; gated by Set Up's Start and its "What runs by itself" answer. |
| A refused automatic run says why | `recipes/runner.py`, `refused`: one failed row in Activity with the reason | Built. |
| The project says what runs by itself | `GET /api/recipes/project/automatic` (`activity.auto.what-runs-by-itself`) | Built in Fichero Server; the app does not show it. |
| After a line is edited | The app collects edited lines and asks for a re-read (`SegmentRereadScheduler`; `segment-actions.automatic-rerun-after-an-edit`) | Partial; the app holds the rule. |
| A watched folder | The synced folder, all actions (`sync.tie`, `sync.intake`), read in through the importer | Built for the made folder (`synced-folder.md`). |
| Later, not sooner | Every job of the queue has `run_after` | Built. |

Run when pages are added, run on files that land in a watched folder and re-read after an edit already happen
through the job queue. Run at a set time exists only in the older system.

## What the person sees

The group on a recipe's Inspector in the Recipes window, and the same group on a step:

```
┌ Recipes ──────────────────────────────────────────────────────────────────────────┐
│ THIS PROJECT        │  Parish Registers          In Use  │ Parish Registers       │
│  ▾ Parish Registers●│                                    │                        │
│     Find Regions    │   Step             Ingredients     │ RUNS BY ITSELF         │
│     Find Lines      │  ☑ 1 Find Regions  Pages           │ ☑ When pages are added │
│     Read Each Line  │  ☑ 2 Find Lines    Regions         │     to this project    │
│     …               │  ☑ 3 Read Each …   Lines           │ ☑ Every night at 2:00  │
│                     │                                    │     on what is new     │
│ MY RECIPES          │                                    │     Next: tonight      │
│ BUILT-IN            │                                    │ ☐ When a line is       │
│ STEPS               │                                    │     corrected (paused) │
│ TOOLS               │                                    │ [+]  [−]  [Run Now]    │
│                     │                                    │ Last run: today 2:00,  │
│                     │                                    │ 212 pages  Show Runs   │
└─────────────────────┴────────────────────────────────────┴────────────────────────┘
```

The sheet behind [+] is one sentence with pop-ups, as a Mail rule is:

```
┌ Run by Itself ───────────────────────────────────────────────┐
│  Run   [ the whole recipe            ▾]                      │
│  when  [ pages are added             ▾]                      │
│          pages are added                                     │
│          a reading or a line is corrected                    │
│          at a set time…                                      │
│  in    [ this project                ▾]  (or a folder)       │
│                                                              │
│  [ at a set time: ]  Every [ day ▾]  at [ 2:00 ]             │
│                      ☑ Only what it has not done yet         │
│                                                              │
│  This will read about 40 pages a night on this Mac.          │
│  Cloud steps stay under the project's cap (CA$5 a week).     │
│                                        [Cancel]  [  Add  ]   │
└──────────────────────────────────────────────────────────────┘
```

- **Where it opens.** The group is on the Inspector of a recipe or a step selected under This Project. Project ›
  Recipe › Runs by Itself… opens the Recipes window on it. A folder's context menu has Run a Recipe When Pages Are
  Added…, which opens the sheet with the folder filled in. The main window's sidebar shows nothing of it.
- **Empty.** A recipe with no when shows "This recipe runs only when you run it" and the [+] button. A recipe under
  My Recipes or Built-in shows one line: "A recipe runs by itself in a project. Select it under This Project."
- **Loading.** The group draws from one read; the next time and the last run appear with it, and a running row
  updates from Activity's stream.
- **Error.** A when that Fichero Server refuses shows the server's sentence under the pop-ups and Add stays dimmed. A
  when that paused itself says why on its row ("Paused after three failures: the model is not installed").
- **Acceptance.** In a project whose recipe has been started and that has two hundred pages: the group lists "When
  pages are added to this project", ticked. Adding "at a set time, every day at 2:00, only what it has not done yet"
  shows the estimate before Add, then the row with "Next: tonight", and Activity lists "Parish Registers, waiting
  until 2:00". Run Now starts one run that Activity names with the when in its Started By column. Unticking the row
  removes the waiting row from Activity; ticking it puts it back. Quitting and reopening after 2:00 runs it once.
  Undo after Add removes the row. No label says schedule, trigger or cron.

## Behaviours

Every test named is owed. Fichero Server tests go in its `tests/unit/recipes/`, Swift tests in the app's
`Tests/Unit/general/Views/RecipesWindow/` and, for Activity, `Tests/Unit/general/Views/Activity/`.

### A. Fichero Server: the record

- `recipes.auto.record.one-per-recipe` — **[GAP]** (#4739; Fichero Server) a project keeps one "runs by itself"
  record for each of its recipes: the list of that recipe's whens. It replaces the schedule records and the trigger
  records. An entry has an id; a name made from its parts ("Parish Registers, every night at 2:00") unless a person
  typed one; what it runs; its scope; its kind of when; whether it is on, and who paused it when it is not; the job
  of its last run; and the time of its next. *Test (to write):* test_runs_by_itself_record, an entry set on a recipe
  reads back with a name made from its parts.
- `recipes.auto.record.what-it-runs` — **[GAP]** (#4739; Fichero Server) an entry runs the whole recipe, one step of
  it, or one tool. A tool is run as `recipes-window.tools.one-tool-runs-alone` runs it, and an entry that names a
  tool is refused until that exists. *Test (to write):* test_runs_by_itself_record, an entry that names a step runs
  that step alone.
- `recipes.auto.record.scope` — **[GAP]** (#5410; Fichero Server) an entry's scope is the project, one folder of it
  or a saved selection, with "only what this has not done yet", on by default. The run takes the scope as its own
  typed input, so a when on chosen pages runs on exactly those. *Test (to write):* test_runs_by_itself_scope, a when
  on one folder runs on that folder's pages and no other.
- `recipes.auto.record.scope-is-never-a-path` — **[GAP]** (#7174; Fichero Server; ruled 2026-12-13, Runs-by-itself question 2) a scope never names a path of the disk. A file starts a recipe only after it is a page:
  a folder tied to the project with intake on brings its files in through the importer
  (`synced-folder.md`), and the kind "pages are added" covers them. *Test (to write):* test_runs_by_itself_scope, an
  entry whose scope is a path is refused in words.
- `recipes.auto.record.kinds-of-when` — **[GAP]** (#7174; Fichero Server) an entry's kind is one of: pages are
  added (`added`), a reading or a line is changed by a person (`changed`), at a set time (`at`). A set time is every
  day, chosen weekdays, monthly or once, with the time and the time zone it was set in; the record holds no cron
  text. *Test (to write):* test_runs_by_itself_record, a set time on chosen weekdays reads back with its time zone.
- `recipes.auto.reads.list-one-and-runs` — **[GAP]** (#4739; Fichero Server) three reads, under the recipes area: a
  project's entries, bounded and paged; one entry; and an entry's runs, which are Activity's jobs filtered by the
  entry's id. There is no second history table. *Test (to write):* test_runs_by_itself_reads, an entry's runs are the
  jobs that carry its id.
- `recipes.auto.reads.what-runs-by-itself-lists-them` — **[GAP]** (#5362; Fichero Server) the project's one answer
  of what runs unasked (`activity.auto.what-runs-by-itself`) gains these entries, each with its next time, so one
  read still says everything that runs by itself. *Test (to write):* test_what_runs_by_itself_lists_the_entries.

### B. Fichero Server: five actions on the one action route

- `recipes.auto.actions.set` — **[GAP]** (#4739; Fichero Server) `recipes.auto.set` makes or changes an entry. It
  refuses a recipe that cannot run, in the recipe check's words, and a person who may not set one
  (`recipes.auto.refusal.who-may-set-one`). Undo restores the entry as it was, or removes a new one. *Test (to
  write):* test_runs_by_itself_actions, undo of a change restores the earlier time.
- `recipes.auto.actions.remove` — **[GAP]** (#4739; Fichero Server) `recipes.auto.remove` removes an entry and
  cancels its waiting job; undo puts both back. *Test (to write):* test_runs_by_itself_actions, undo of a remove
  restores the entry and its next time.
- `recipes.auto.actions.pause-and-resume` — **[GAP]** (#4739; Fichero Server) `recipes.auto.pause` switches an
  entry off and cancels its waiting job; `recipes.auto.resume` switches it on and queues the next. Both can be
  undone. *Test (to write):* test_runs_by_itself_actions, a paused entry has no waiting job.
- `recipes.auto.actions.run-now` — **[GAP]** (#4739; Fichero Server) `recipes.auto.run_now` starts the entry's run
  at once, at a person's priority since someone is waiting. It has no undo; the run is cancelled as any run is.
  *Test (to write):* test_runs_by_itself_actions, run now starts one job at a person's priority.
- `recipes.auto.actions.audited-and-in-every-door` — **[GAP]** (#4739; Fichero Server) the five actions are
  registered on the one action route, each call is one audit row, and MCP and the command line gain them by
  generation. No route writes an entry any other way. *Test (to write):* test_runs_by_itself_actions, each of the
  five writes one audit row.
- `recipes.auto.run.carries-its-entry` — **[GAP]** (#4739, #4740; Fichero Server) a run an entry starts carries
  `started_by` and the entry's id, runs at background priority, obeys the cloud spending caps, and writes its audit
  rows with the entry as the actor. *Test (to write):* test_runs_by_itself_run, a run's audit rows name the entry.

### C. Fichero Server: how each when runs

- `recipes.auto.added.the-import-reads-the-record` — **[GAP]** (#7174; Fichero Server) when pages arrive, the
  importer's call (`material_arrived`) reads the entries whose scope holds them, in place of the single Set Up
  answer. Set Up's "What runs by itself" becomes the recipe's first entry, written by Start. *Test (to write):*
  test_runs_by_itself_added, pages added to a folder start the entry on that folder and no other.
- `recipes.auto.changed.the-server-queues-the-re-read` — **[GAP]** (#6069; Fichero Server) the action that changes
  a reading or a line queues the re-read itself, with the quiet period as the job's `run_after`. Fichero Server
  holds the rule; the app's collector of edited lines goes (`segment-actions.automatic-rerun-after-an-edit` is that
  spec's line to reword when this is built). *Test (to write):* test_runs_by_itself_changed, two edits inside the
  quiet period queue one re-read.
- `recipes.auto.at.one-waiting-job` — **[GAP]** (#7174; Fichero Server) a set time is one waiting job of the
  queue, of a kind named "Runs at a set time", with `run_after` set to the next time. When it comes due it starts
  the run as its child and queues the next one. It is a row in Activity ("Waiting until 2:00"), so the queue's
  pause, the launch alert and the recovery after a restart apply to it as to any job. The kind joins the table of
  job kinds in `../ui/activity-pane.md`. *Test (to write):* test_runs_at_a_set_time, a due job starts one child run
  and queues the next time.
- `recipes.auto.at.armed-when-the-project-opens` — **[GAP]** (#7174; Fichero Server) opening a project queues the
  waiting job of every entry that is on and has none. Nothing waits for a client to call a route first. *Test (to
  write):* test_runs_at_a_set_time, a project opened after a restart has its waiting job.
- `recipes.auto.at.a-missed-time-runs-once-at-open` — **[GAP]** (#7174; Fichero Server; ruled 2026-12-13, Runs-by-itself question 3) a set time that passed while the project was closed runs once at open, at background
  priority, never once per missed time. Where that run would spend money it waits for a yes in Activity. *Test (to
  write):* test_runs_at_a_set_time, three missed nights start one run.
- `recipes.auto.after.another-recipe-finishes` — **[GAP]** (#7174; Fichero Server and the app; ruled 2026-12-13, Runs-by-itself question 4: not in the first cut) a fourth kind, `after`: the queue's finish of a recipe's
  run starts the entries that name that recipe, on the same pages, and the sheet's pop-up gains "another recipe
  finishes…". A step finishing is not a when: steps in order are what a recipe is. *Test (to write):*
  test_runs_by_itself_after, a finished run starts the entry that names its recipe.

### D. Fichero Server: refusals, each a sentence in Activity and on the entry

- `recipes.auto.refusal.the-recipe-cannot-run` — **[GAP]** (#4739; Fichero Server) a model that is not installed
  or a place that cannot be reached is one failed row in Activity with the fix, as `refused` writes for an import
  today, and the same sentence on the entry. *Test (to write):* test_runs_by_itself_refusals, a missing model is
  one failed row that names it.
- `recipes.auto.refusal.a-paid-step-waits-at-the-cap` — **[GAP]** (#4739; Fichero Server) a run whose paid step
  would pass the project's cap waits and says so; nothing is spent unasked. *Test (to write):*
  test_runs_by_itself_refusals, a run at the cap waits and spends nothing.
- `recipes.auto.refusal.a-damaged-ledger-pauses-paid-calls` — **[OK]** (#8187; Fichero Server) a spend ledger that exists but cannot
  be read or parsed pauses every paid call and says why; it never reads as nothing spent, a booking never overwrites it,
  and only a repair that states what was spent lets calls go on. A project with no ledger yet spends from zero. *Test:*
  `fichero-server/tests/unit/llm/test_cloud_spend_damaged_ledger_8187.py`.
- `recipes.auto.refusal.nothing-new-writes-no-row` — **[GAP]** (#4739; Fichero Server) with nothing new to do, an
  entry writes no row in Activity; its "last checked" time moves. *Test (to write):* test_runs_by_itself_refusals,
  a due time with nothing new adds no job.
- `recipes.auto.refusal.who-may-set-one` — **[GAP]** (#4739, #6325; Fichero Server) in a shared project only the
  owner or an editor may set, pause, resume, remove or run an entry; a when on a folder tied to the owner's disk is
  the owner's alone; a viewer reads the list. A recipe whose source names no page is refused at set for a person
  whose reads differ page by page. *Test (to write):* test_runs_by_itself_refusals, a viewer's set is refused and
  the list still reads.
- `recipes.auto.refusal.the-last-run-is-still-going` — **[GAP]** (#4739; Fichero Server) when an entry comes due
  and its last run has not ended, the new one is skipped, with a line on the entry. *Test (to write):*
  test_runs_by_itself_refusals, a second due time during a run starts nothing.
- `recipes.auto.refusal.three-failures-pause-it` — **[GAP]** (#4739; Fichero Server) after three failed runs in a
  row an entry pauses itself and says why; a person resumes it. *Test (to write):* test_runs_by_itself_refusals,
  the third failure switches the entry off with its reason.

### E. The app: the Inspector group, the sheet, Activity

- `recipes.auto.app.inspector-group` — **[GAP]** (#494; app) the Inspector of a recipe selected under This
  Project in the Recipes window has a group, Runs by Itself: one row per entry with its sentence, its next time and
  a checkbox that is pause and resume; add, remove and Run Now; the last run with its count and Show Runs, which
  opens Activity filtered to that entry. A step's Inspector has the same group for entries that run that step. The
  app computes no time and no count; it draws Fichero Server's read. *Test (to write):* RunsByItselfGroupTests,
  theCheckboxPausesAndShowRunsFiltersActivity.
- `recipes.auto.app.outside-a-project-says-so` — **[GAP]** (#494; app) a recipe under My Recipes or Built-in shows
  one line in place of the group: "A recipe runs by itself in a project. Select it under This Project." *Test (to
  write):* RunsByItselfGroupTests, aRecipeOutsideTheProjectShowsTheOneLine.
- `recipes.auto.app.sheet-is-one-sentence` — **[GAP]** (#494; app) the sheet behind add is one sentence with
  pop-ups: what runs (the whole recipe, a step, a tool), when (pages are added, a reading or a line is corrected,
  at a set time…), and in what (this project, a folder, a saved selection). A set time is chosen as every day,
  weekdays, monthly or once, with a time; "Only what it has not done yet" is ticked. Before Add the sheet shows the
  recipe plan's estimate and the project's cap, both from Fichero Server. *Test (to write):* RunsByItselfSheetTests,
  theSheetShowsTheEstimateBeforeAdd.
- `recipes.auto.app.a-refused-when-shows-the-servers-sentence` — **[GAP]** (#494; app) a when that Fichero Server
  refuses shows the server's sentence under the pop-ups, and Add stays dimmed until the sentence clears. *Test (to
  write):* RunsByItselfSheetTests, aRefusalIsShownAndAddIsDimmed.
- `recipes.auto.app.a-disk-folder-is-not-chosen-here` — **[GAP]** (#494; app; ruled 2026-12-13, Runs-by-itself question 2) the sheet offers no folder of the disk. Its scope pop-up lists the project's folders, a
  synced folder among them like any other; tying a folder to the project is the synced folder's control. *Test (to
  write):* RunsByItselfSheetTests, theScopeListsProjectFoldersAndNoOpenPanel.
- `recipes.auto.app.menus` — **[GAP]** (#494; app) Project › Recipe › Runs by Itself… opens the Recipes window on
  the group; a folder's context menu has Run a Recipe When Pages Are Added…, which opens the sheet with the scope
  filled. Nothing is added to the main window's sidebar. *Test (to write):* RunsByItselfMenuTests,
  theFolderItemOpensTheSheetWithItsFolder.
- `recipes.auto.app.activity-lists-them` — **[GAP]** (#5362; app) Activity's list of what runs by itself shows
  every entry with its next time, Pause and Run Now. Fichero Server answers the list
  (`recipes.auto.reads.what-runs-by-itself-lists-them`); the app half is not built. *Test (to write):*
  ActivityRunsByItselfTests, eachEntryHasItsNextTimePauseAndRunNow.
- `recipes.auto.app.activity-words` — **[GAP]** (#5362; app) a waiting time is a row named by its entry and time
  ("Parish Registers, waiting until 2:00"); a run an entry started says the entry's sentence in its Started By
  column ("Every night at 2:00"); a failure is an ordinary failed row. *Test (to write):* ActivityRunsByItselfTests,
  aWaitingRowAndAStartedByNameTheEntry.
- `recipes.auto.app.small-screens-read-and-pause` — **[GAP]** (#494; app) on iPhone and iPad the project's recipe
  screen lists the entries, read-only with pause and resume. Making one is on the Mac only for the first release.
  *Test (to write):* RunsByItselfSmallScreenTests, theListPausesAndOffersNoAdd.
- `recipes.auto.words.runs-by-itself-is-the-one-name` — **[GAP]** (#494; app; ruled 2026-12-13, Runs-by-itself question 1) every label for this says "runs by itself", the phrase Set Up and Activity use. "Schedule",
  "trigger", "automation" and "cron" appear in no string the person reads. *Test (to write):* RunsByItselfWordsTests,
  noLabelSaysScheduleTriggerOrCron (a check over the string keys).

### F. What goes: the older schedules and file triggers (a later step)

Removed in Stage 5, after the record, the set time and the app's group exist. The feature was never released, so
the removal changes no behaviour a released build has. Counted on 2026-12-11.

| Goes | Size | Replaced by |
|---|---|---|
| The 17 operations under `/api/schedules` (9) and `/api/triggers` (8) | | the five actions and three reads |
| `workflows/scheduler.py`, `workflows/file_watcher.py`, `api/routes/workflow/schedules.py`, `api/routes/workflow/triggers.py`, `models/schedules.py`, `models/file_triggers.py` | 2,616 lines | the record and one job kind |
| The batch path inside the scheduler and the watcher | | a recipe run over a scope |
| The `apscheduler` dependency | | none; `watchdog` stays, the synced folder uses it |
| `fichero/fichero/Views/Library/Automation` (ten files) | 1,578 lines | the Inspector group and one sheet |
| `AutomationAPIService`, `AutomationService`, their mappers and types | 916 lines | the generated client |
| The sidebar rows for schedules and triggers, the Automation view modes, New Schedule and New Trigger, the verbs under Project › Workflows, two View menu items, the part of Settings, the `automation` flag | | Project › Recipe › Runs by Itself… |
| `SegmentRereadScheduler` in the app | 28 lines | `recipes.auto.changed.the-server-queues-the-re-read` |

- `recipes.auto.removal.the-apps-surface-goes` — **[GAP]** (#494; app) the app's rows above are deleted in one
  step: the Automation views and services, the sidebar rows, the view modes, the Add menu items, the menu verbs, the
  part of Settings and the `automation` flag. After it the app calls no schedules or triggers operation. *Test (to
  write):* SchedulesAndTriggersAreGoneTests, noMenuSidebarRowOrSettingNamesAScheduleOrTrigger.
- `recipes.auto.removal.the-servers-surface-goes` — **[GAP]** (#7174; Fichero Server) the server's rows above are
  deleted in one step, with the contract, the generated client, the command line and MCP regenerated in it, and the
  lines of `../ui/automation.md` that describe the older surface deleted with it. Before any table is dropped the
  step counts the schedule and trigger rows in the owner's projects and reports them; a row found is carried into an
  entry or listed, never dropped unseen. *Test (to write):* test_server_api_shape, no path says schedules or
  triggers.
- `recipes.auto.removal.unblocks-batches` — **[GAP]** (#7174; Fichero Server) the scheduler and the watcher are
  the only callers that tie schedules and triggers to the batch manager. With the record, the set time and this
  removal landed, nothing here calls a batch, which is what `server-api.names.batches-go-schedules-run-as-jobs`
  waits on to retire batches. *Test (to write):* test_server_api_shape, no module under recipes imports the batch
  manager.

## What it replaces: `../ui/automation.md`, mapped

| Line there | Here |
|---|---|
| `automation.schedule.crud`, `automation.trigger.crud`, `automation.schedule.pause-resume`, `automation.run-now`, `automation.run-history.backend`, `automation.timezone-correctness`, `automation.feature-gated`, `automation.creation-affordance`, `automation.run-history.rendition`, `automation.sidebar-node.dead-end` | Describe the older surface. They stay there, with their tests, until Stage 5 deletes both. |
| `automation.audit-trail` (#4739) | Section B. |
| `automation.unattended-throttle` (#4740) | `recipes.auto.run.carries-its-entry`. |
| `automation.schedule.runs-on-chosen-documents` (#5410) | `recipes.auto.record.scope`. |
| `automation.run.history-inspector-tab` (#1474) | Not this spec's: removing a run's results is #1832. |
| The two `automation.applescript.*` lines | Not this spec's. They stay there until scripting has a spec of its own. |

## Build order

Smallest first; each step lands alone. Stages 1 and 2 are Fichero Server only. Stage 2 needs only the job queue,
so it can land in a tier 2 lane if one is free.

### Stage 1 — Fichero Server: the record and its five actions

#### Step 1.1 — The record and its reads
- Behaviours: `recipes.auto.record.one-per-recipe`, `recipes.auto.record.what-it-runs`, `recipes.auto.record.kinds-of-when`, `recipes.auto.reads.list-one-and-runs`, `recipes.auto.reads.what-runs-by-itself-lists-them`
- Tests: test_runs_by_itself_record, test_runs_by_itself_reads, test_what_runs_by_itself_lists_the_entries (to write)
- Work: counts the schedule and trigger rows in the owner's projects and reports them.
- Size: M

#### Step 1.2 — An entry's scope
- Behaviours: `recipes.auto.record.scope`, `recipes.auto.record.scope-is-never-a-path`
- Tests: test_runs_by_itself_scope (to write)
- Depends on: 1.1
- Size: S

#### Step 1.3 — The five actions
- Behaviours: `recipes.auto.actions.set`, `recipes.auto.actions.remove`, `recipes.auto.actions.pause-and-resume`, `recipes.auto.actions.run-now`, `recipes.auto.actions.audited-and-in-every-door`
- Tests: test_runs_by_itself_actions (to write)
- Depends on: 1.1
- Size: M

#### Step 1.4 — Pages added read the record; a run carries its entry; who may set one
- Behaviours: `recipes.auto.added.the-import-reads-the-record`, `recipes.auto.run.carries-its-entry`, `recipes.auto.refusal.who-may-set-one`, `recipes.auto.refusal.the-recipe-cannot-run`, `recipes.auto.refusal.nothing-new-writes-no-row`
- Tests: test_runs_by_itself_added, test_runs_by_itself_run, test_runs_by_itself_refusals (to write)
- Depends on: 1.2, 1.3
- Size: M

### Stage 2 — Fichero Server: a set time on the job queue

#### Step 2.1 — The waiting job, armed at open, a missed time
- Behaviours: `recipes.auto.at.one-waiting-job`, `recipes.auto.at.armed-when-the-project-opens`, `recipes.auto.at.a-missed-time-runs-once-at-open`
- Tests: test_runs_at_a_set_time (to write)
- Depends on: 1.3
- Size: M

#### Step 2.2 — The cap, a run still going, three failures
- Behaviours: `recipes.auto.refusal.a-paid-step-waits-at-the-cap`, `recipes.auto.refusal.the-last-run-is-still-going`, `recipes.auto.refusal.three-failures-pause-it`
- Tests: test_runs_by_itself_refusals (to write)
- Depends on: 2.1
- Size: S

### Stage 3 — The app

#### Step 3.1 — The Inspector group and the sheet
- Behaviours: `recipes.auto.app.inspector-group`, `recipes.auto.app.outside-a-project-says-so`, `recipes.auto.app.sheet-is-one-sentence`, `recipes.auto.app.a-refused-when-shows-the-servers-sentence`, `recipes.auto.app.a-disk-folder-is-not-chosen-here`
- Tests: RunsByItselfGroupTests, RunsByItselfSheetTests (to write)
- Depends on: 1.4
- Work: after the Recipes scene exists (`../ui/recipes-window.md` Step 1.2).
- Size: M

#### Step 3.2 — The menus and the words
- Behaviours: `recipes.auto.app.menus`, `recipes.auto.words.runs-by-itself-is-the-one-name`
- Tests: RunsByItselfMenuTests, RunsByItselfWordsTests (to write)
- Depends on: 3.1
- Size: S

#### Step 3.3 — Activity: the list, the waiting row's words, Started By
- Behaviours: `recipes.auto.app.activity-lists-them`, `recipes.auto.app.activity-words`
- Tests: ActivityRunsByItselfTests (to write)
- Depends on: 2.1
- Size: S

#### Step 3.4 — iPhone and iPad: the list with pause and resume
- Behaviours: `recipes.auto.app.small-screens-read-and-pause`
- Tests: RunsByItselfSmallScreenTests (to write)
- Depends on: 3.1
- Size: S

### Stage 4 — A corrected line is re-read by Fichero Server's rule

#### Step 4.1 — The action queues the re-read; the app's collector goes
- Behaviours: `recipes.auto.changed.the-server-queues-the-re-read`
- Tests: test_runs_by_itself_changed (to write)
- Depends on: 1.3
- Size: S

### Stage 5 — The older schedules and file triggers are removed

#### Step 5.1 — The app's Automation surface goes
- Behaviours: `recipes.auto.removal.the-apps-surface-goes`
- Tests: SchedulesAndTriggersAreGoneTests (to write)
- Depends on: 3.2, 3.3, 4.1
- Size: M

#### Step 5.2 — The 17 operations, the second scheduler and the second watcher go
- Behaviours: `recipes.auto.removal.the-servers-surface-goes`, `recipes.auto.removal.unblocks-batches`
- Tests: test_server_api_shape (to write)
- Depends on: 2.2, 5.1
- Size: M

### Stage 6 — When another recipe finishes (only when a project needs it)

#### Step 6.1 — The fourth kind of when
- Behaviours: `recipes.auto.after.another-recipe-finishes`
- Tests: test_runs_by_itself_after (to write)
- Depends on: 3.1
- Size: S

## Accessibility identifiers

`recipes.auto.group` · `recipes.auto.row.<id>` · `recipes.auto.row.<id>.on` · `recipes.auto.add` ·
`recipes.auto.remove` · `recipes.auto.run-now` · `recipes.auto.show-runs` · `recipes.auto.sheet` ·
`recipes.auto.sheet.what` · `recipes.auto.sheet.when` · `recipes.auto.sheet.scope` · `recipes.auto.sheet.time` ·
`recipes.auto.sheet.only-new` · `recipes.auto.sheet.estimate` · `recipes.auto.sheet.add`.

## Decisions

- 2026-12-11 manager: automation is placed in tier 5 after recipes-window as the review asks, not by its counts; ui/automation.md, which the new spec supersedes, is the line's Also until the older schedules and file triggers are removed. (moved from the old build order, §Milestone audit (2026-12-03), #8514)

## Open questions for the owner

None. The four questions were ruled by the owner on 2026-12-13 (paraphrased), each as the position written above:

1. "Runs by itself" is the one name; no screen says Schedules or Triggers.
2. A trigger on a bare folder of the disk gives way to the synced folder's intake.
3. A set time missed while the project was closed runs once at open, in the background, and asks only where it would
   spend money.
4. "When another recipe finishes" is out of the first cut; it stays Stage 6 here.
