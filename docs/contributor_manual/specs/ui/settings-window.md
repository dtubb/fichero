# UI — The Settings window — Design Spec (#7396)

> Milestone: settings-window
> Manual: TBD — a "Settings" section: how to open it (Fichero › Settings…, Command-comma), what each pane holds
> (General, Reading, AI, Knowledge, Sharing, Accounts, Server), that a change takes effect at once, and where the things
> that are not preferences live (models and keys in Models & Providers, a project's snapshots and history with the project).

> **Status: DRAFT — awaiting approval before tests/code.** Written 2026-12-09 from the code at `origin/integration`
> (4e3fcbf32f). The Mac Settings window never had a spec; its parts are owned by other specs, which this one points at
> and does not repeat: `ai/ai-settings.md` and `ui/models-and-compute-window.md` (models, providers, keys, downloads,
> clusters, Allow cloud and the caps: all in the Models & Providers window, owner ruling 2026-12-09),
> `source/sharing-two-macs.md` (Server, Sharing, Accounts, pairing), `importer/capture-and-clip.md` (capture rules),
> `ui/activity-pane.md` (Run automatically), `safety/undo-trash-rollback.md` (snapshots), `kg/kg-enrichment.md`
> (enrichment sources), `ui/research.md` (MCP servers), `ui/about.md` (About and the build lines),
> `harness/release-channels-and-feature-tiers.md` (the update channel), `ui/search.md` (the default search scope).

## Intent (the design)

Settings is one Mac Settings window with a sidebar. A person opens it from Fichero › Settings… or with Command-comma,
sees seven rows in the sidebar, and each row's pane is a short grouped form whose every control does what its label says, at
once, with no Apply button. A link from elsewhere in the app (an alert's fix button, a pairing link) opens the window
on the pane and the control it names.

Settings holds only preferences. A preference is a choice about how Fichero behaves that has no state of its own: a
switch, a size, a default. A thing that has a state of its own, that is listed, added, removed, started or watched (a
model, a provider, a server, a snapshot, a change in the record), lives in the window that shows such things, and
Settings at most links there. A choice that belongs to one project lives with the project. A layout a person changes
many times a day (which panes show, how the library is drawn) is the View menu's, not a preference.

Two kinds of preference, two stores. A choice about this device's screen (a text size, the search scope, a
notification) is kept on the device, in `UserDefaults`. A choice that every device on the project must agree on (Run
automatically, sharing, accounts, the enrichment sources) is kept by Fichero Server and reached through the generated
client; the pane only shows it.

The words on screen are plain: Fichero Server, never engine or backend; recipe, never workflow.

Today the window has the right shape and the wrong contents. It is a sidebar split view after System Settings
(`SettingsView.swift`, a `NavigationSplitView`; kept, owner ruling 2026-12-09, as #3679 chose), with a hand-made back
and forward header (`SettingsDetailHeader.swift`), eleven rows in five groups, and it mixes four working preferences with dead controls, live layout state, and five panes of things that
have a state of their own. This spec inventories each control from the code, says where each pane goes, and cuts the
work into small steps.

Files: `fichero/fichero/Views/Settings/**` (the window and its panes), `fichero/fichero/FicheroApp.swift` (the
`Settings` scene), `fichero/fichero/App/AppState/AppState.swift` (`SettingsTab`, `selectedSettingsTab`),
`fichero/fichero/App/AppState/AppState+Settings.swift` (`openSettings(tab:)`), `fichero/fichero/App/ViewSettings.swift`
(the text sizes), `fichero/fichero/Models/KnowledgeSettingsStore.swift`,
`fichero/fichero/Models/FeatureManager+Accessors.swift` (the seven `isSettings…TabEnabled` flags),
`fichero/fichero/Views/Connect/IOSConnectionMenu.swift` (what iPhone and iPad have instead).

## Prior art / best practices (don't invent from scratch)

- **Apple's Human Interface Guidelines, Settings.** Command-comma opens the one settings window, a change applies at
  once with no Apply button, and the window's title names what is shown. We adopt all of it.
- **System Settings' sidebar** (#3679; kept, owner ruling 2026-12-09): a source list of rows, each a tinted glyph and a
  name, never collapsible, the detail a grouped form. System Settings has back and forward buttons because its panes
  push sub-pages; Fichero's panes push none and all seven rows are always in view, so the hand-made header and its
  history stack are redundant and go, and with them the second copy of the pane's name above the form.
- **SwiftUI's `Settings` scene** gives the menu item, the chord and the one window. `@Environment(\.openSettings)` and
  `SettingsLink` open it from a view. Today the app opens Settings by sending the private `showSettingsWindow:`
  selector from two places (`AppState+Settings.swift`, `ActivityPaneView+Actions.swift`); views use the public action,
  and code that is not a view goes through one opener.
- **Xcode › Settings › Components and Accounts**: lists of things with state do appear in a Settings window when they
  are app-wide and few (accounts, sharing). The owner-approved Server, Sharing and Accounts design
  (`sharing.settings.three-panes`) is that case and stays.
- **What we do differently.** Nothing new. The one judgement is which panes are preferences; the table below makes it
  per pane, ruled 2026-12-09 (Rulings, at the end).

## What is in Settings today, and where each pane goes

The sidebar today, top to bottom (`SettingsView.body`), with the verdict. **Stays** = a row of the window.
**Moves** = leaves for the window named. **Goes** = deleted.

| Pane today | What it holds | Verdict | Owner of what it holds |
|---|---|---|---|
| General | search scope, Run automatically, notifications, Software Update; five groups of dead controls; the build lines | **Stays**, without the dead controls and the build lines | this spec; `search.settings.default-scope`; `activity.automatic.one-place`; `channel.the-choice-is-in-settings` |
| AI | the link "Open Models & Providers…", and under it the old providers list on builds with the Models flag | **Stays** as the link only | `models.providers.settings-links-here`, `models.settings.keeps-preferences` (`ui/models-and-compute-window.md`) |
| Knowledge | the SPARQL endpoints enrichment queries, the default one, add and remove | **Stays** | `kg.enrich.sources.settings` (`kg/kg-enrichment.md`, #4757) |
| Views › Library | one picker, "Default layout" | **Goes** | the View menu (`ui/library-view-modes.md`) |
| Views › Source | one picker, the Source pane's position | **Goes** | the View menu (`ui/panes-workspaces.md`) |
| Views › Reader | Transcript layout, Font size, Wrapping | **Stays**, merged into Reading | this spec; `reader.fonts-and-colors-settings` (`ui/reader-view.md`, #3411) for what is added later |
| Views › Inspector | Editor font size | **Stays**, merged into Reading | this spec |
| Agents › MCP (Alpha builds) | the MCP servers: list, add, remove, each one's state, tools and "Available to chat" | **Moves** to the Research window; stays here until that window exists | `mcp.client.*` (`ui/research.md`) |
| System › Server (not in Release builds) | status and Restart, the addresses, storage, the Server URL, who has connected | **Stays** | `sharing.settings.three-panes`, `sharing.settings.server-url-one-writer`, `sharing.settings.server-pane-load-errors`, `sharing.settings.visible-in-release` (`source/sharing-two-macs.md`) |
| System › Sharing (not in Release builds): People, Devices, Capture behind a segmented picker | accounts and roles; the sharing switch, devices, pairing, Connect to Another Mac; capture rules per person | **Stays** as two rows, Sharing and Accounts, with no picker; capture is a button on a person's row | `sharing.settings.*`, `sharing.people.settings-screen` (`source/sharing-two-macs.md`); `capture.rules.by-person` (`importer/capture-and-clip.md`, #2380) |
| History | who changed what in the open project, with Undo | **Moves** to a History window on the project, Window › History | the record is `harness/audited-action-layer.md`'s; no spec owned the viewer until this one |
| Snapshots | the open project's snapshots: take, restore, delete | **Moves** to the project's own settings; stays here until they exist | `safety.snapshot.listed-and-restored-in-settings` (`safety/undo-trash-rollback.md`) |
| About (iPhone and iPad only) | the About screen | **Goes** from Settings; the Connection screen links to it | `about.settings.touch-tab` (`ui/about.md`) |
| Integrations (no row; opened only by code) | three "Coming Soon" panels | **Goes** | nobody |

Not a pane, but filed under `Views/Settings/Tools/`: the Install Command-Line & MCP Tools window (Fichero menu), owned
by `openapi.mcp.installed-from-the-app` (`harness/surfaces-from-openapi.md`). It is not part of Settings and stays as
it is; its file moves out of the Settings folder with Step 1.4.

The sidebar, top to bottom: **General · Reading · AI · Knowledge**, then under System: **Sharing · Accounts · Server**.

## What the person sees

- **Where it opens.** Fichero › Settings… or Command-comma opens the one Settings window; a link elsewhere (an
  alert's Open Settings…, a pairing link) opens it on the pane it names. The sidebar lists General, Reading, AI,
  Knowledge, Sharing, Accounts, Server; the window's title is the pane's name.
- **A pane.** A grouped form. A change applies at once; there is no Apply, Save or Reset button.
- **Empty.** No pane this spec owns can be empty: General and Reading always have their controls. A pane that would
  have nothing on this build is not in the sidebar.
- **Loading.** General and Reading read the device's own store and never wait. Run automatically shows the server's
  value once the project is open; with no project open its section is not drawn. The panes that read Fichero Server
  (Knowledge, Sharing, Accounts, Server) show their own loading lines, their owners' to word.
- **Error.** A switch Fichero Server refuses goes back and one orange line under it says why, in the server's words
  (Run automatically does this today). Settings raises no alert of its own.
- **Acceptance.** On a Release build with one project open: Command-comma opens Settings on General; every control in
  General and Reading changes what its label says, at once, and is the same after a quit and relaunch; no control is
  stored and unread; no sentence says engine, backend or workflow; AI holds one button, which opens Models & Providers.

## Behaviors

Tags from the code as read on 2026-12-09. A control another spec owns is in the pointer table at the end of its
section, not a bullet here: one home per behaviour.

### A. The window

- `settings.window.opens-with-command-comma` — **[PARTIAL]** (#7403; app) Fichero › Settings… and Command-comma open
  the one Settings window, and a second press brings it forward. *Built:* the `Settings` scene in `FicheroApp.swift`
  gives the menu item and the chord. *Not built:* no test opens it. *Tests owed:* the click-around test.
- `settings.window.native-sidebar` — **[PARTIAL]** (#7401, #3679; app; owner ruling 2026-12-09: the sidebar stays)
  the window is a sidebar and a detail: a standard source list of seven rows, each a tinted glyph and a name, that
  cannot be collapsed; the detail is the row's grouped form and nothing above it; the window's title is the row's
  name; the window resizes, from a 720 by 520 minimum. There are no back and forward buttons and no second copy of
  the pane's name. *Built:* the `NavigationSplitView`, the tinted rows, the sidebar that cannot be hidden (#3812), the
  minimum size. *Not built:* `SettingsDetailHeader` (chevrons over a history stack, `SettingsNavigationHistory`) and
  `SettingsSectionOrientationHeader` (the name a second time) are still drawn and are deleted; the title is always
  "Settings"; Sharing is one row with a segmented picker (`SettingsGroupContainers.swift`), which goes.
- `settings.window.pane-list` — **[GAP]** (#7401; app) one value lists the panes and their order: General, Reading,
  AI, Knowledge, then Sharing, Accounts, Server under the heading System (`sharing.settings.three-panes`). The sidebar,
  the deep links and the tests read that list. A pane that is
  hidden on a build (Server and Sharing in Release, until `sharing.settings.visible-in-release` lands) is left out of
  the list, never drawn empty. Today the order is written out in `SettingsView.body`, the titles and symbols in
  `SettingsSectionInfo`, and the pane for each tab in a third switch.
- `settings.window.remembers-pane` — **[PARTIAL]** (#7401; app) the window reopens on the pane it last showed, across
  quits. *Built:* within one run (`AppState.selectedSettingsTab`). *Not built:* it is not stored, so every launch
  starts on AI.
- `settings.window.opens-on-general` — **[BROKEN]** (#7400; app) the first time it opens, and whenever the pane asked
  for is not on this build, Settings shows General. Today the default, the fallback for no selection and the fallback
  for a hidden pane are all the AI pane (`selectedSettingsTab = .aiModels`, `sidebarSelection`,
  `resolvedSettingsTab`), which holds one link.
- `settings.window.general-in-every-build` — **[BROKEN]** (#7400, #5299; app) General is drawn on every build and
  channel. Today its row is behind `FeatureManager.isSettingsGeneralTabEnabled`, a Beta-tier flag (`features.yaml`,
  `settingsGeneralTab`), so on the Release channel there is no way to reach Run automatically, Software Update or the
  notification switch.
- `settings.window.deep-link-lands` — **[PARTIAL]** (#7402, #6354; app) one function opens Settings on a pane and a
  control; a view calls the system's open-Settings action, and the one opener for code that is not a view is the only
  place that may send the selector, if no public call reaches it; the window comes forward on that pane with the control in view.
  A control the Models & Providers window owns opens that window instead (`models.settings.deep-links-still-land` owns
  that half). *Built:* `AppState.openSettings(tab:)` selects the pane and opens the window; a pairing link opens
  Sharing with the link filled in (`FicheroApp.handleOpenURL`). *Not built:* `SettingsTab.holding(control:)` knows
  only the prefix `settings.ai.`; nothing scrolls to a control; two call sites send the private `showSettingsWindow:`
  selector themselves.
- `settings.window.controls-named` — **[GAP]** (#7403; app) every control in the panes this spec owns has the
  accessibility identifier `settings.<pane>.<control>`, a label and a help line, and each sidebar row has
  `settings.pane.<name>`. Today two controls have an identifier (`settings.general.run-automatically`,
  `settings.ai.openModelsWindow`).
- `settings.window.dead-code-removed` — **[GAP]** (#7399, #4694; app) what nothing reaches is deleted:
  `IntegrationsSettingsView` and `IntegrationsPlaceholderContent` (three "Coming Soon" panels with no row);
  `AppState.showFolderWatchers`, `showAppObservers` and `showAutomationRules`, which open it and which nothing sets;
  the tab cases `backend`, `users`, `capture` and `integrations`; the flags `isSettingsBackendTabEnabled`,
  `isSettingsEngineTabEnabled`, `isSettingsShareTabEnabled`, `isSettingsUsersTabEnabled` and
  `isSettingsCaptureTabEnabled`, which no view reads; the comments that describe a tab view the window no longer is.
  `Views/Settings/Tools/InstallToolsWindow.swift` moves out of the Settings folder.
- `settings.words.fichero-server` — **[BROKEN]** (#7398; app) no sentence a person reads in Settings says engine or
  backend; it says Fichero Server. Today: "Backend not connected" (Knowledge); "No user accounts were returned by the
  engine." (Accounts); "The engine did not answer." (Server); "Use It as This Mac's Engine" (Connect to Another Mac);
  "Fichero's engine isn't running", "connected to an engine elsewhere", "needs a running engine", "This engine was
  started outside Fichero", "Start the engine from Fichero", "any work running in the engine" (the pairing card's
  blockers and the Add Device sheet); "Couldn't start the engine" (Sharing).
- `settings.words.recipe` — **[BROKEN]** (#7398; app) no sentence in Settings says workflow; it says recipe. Today:
  the Notifications switch and its caption; Capture's "Workflow" row, "Choose Workflow", "No Workflows" and "Add
  workflows to this project first."

### B. General

- `settings.general.notifications` — **[PARTIAL]** (#7398; app) one switch, "Notify when a recipe finishes", with one
  sentence under it; off means no system notification when a run completes or fails. *Built:* the switch and its
  reader (`WorkflowCompletionNotifier.enabledDefaultsKey`). *Not built:* the words (it says workflow).
- `settings.general.software-update` — **[PARTIAL]** (#7407; app) on a build with an update feed: "Check for updates
  automatically", "Download and install automatically", the version, and Check Now…; on a build with no feed the
  section is not drawn. The channel popup is `channel.the-choice-is-in-settings`'s. *Built:* all of it, passed
  straight to the updater's own preferences. *Tests owed:* that the section is drawn only with a feed.
- `settings.general.build-lines` — **[PARTIAL]** (#7407; app; manager ruling 2026-12-09: About only) General does not show the build's lines (commit, date,
  the server's version); About shows them (`ui/about.md` owns the lines). Today General ends with a Build section of
  the same lines.
- `settings.general.thumbnail-size` — **[BROKEN]** (#7396, #4694; app) there is no Thumbnail Size slider in Settings.
  Today the slider stores `thumbnailSize` and nothing reads it; the library's own zoom control sets the size.
- `settings.general.typography` — **[BROKEN]** (#7396, #3411; app) there is no Font, Font Size, Line Spacing or
  Margins control in General. Today `editor.fontName`, `editor.lineSpacing`, `editor.marginHorizontal` and
  `editor.marginVertical` are stored and read by nothing; `editor.fontSize` is read by three knowledge views
  (`EntityKindRow`, `KnowledgeGraphInspectorSection`, `ClaimSummaryCardView`) with a default of 13 where the pane's is
  14, so the pane shows a size the views do not use until it is touched. Those views take the Editor text size
  (`settings.reading.editor-text-size`) instead. Fonts and colours, when built, are
  `reader.fonts-and-colors-settings`'s, in the Reading pane. The font a reading is drawn in is never a preference of the
  app: it is the project's, the recipe's or the source's (`source/languages-scripts-signs.md`, "Fonts"; owner 2026-12-13).
- `settings.general.import-mode` — **[BROKEN]** (#7396; app) there is no "When adding files" picker. Today it stores
  `defaultImportMode` and nothing reads it; File › Import has Link Files…, Copy Files… and Move Files… as three
  commands, which is the choice (manager ruling 2026-12-09: deleted; a default for files dragged in would be the importer's spec's).
- `settings.general.ingestion-toggles` — **[BROKEN]** (#7396; app) there are no "Auto-extract text" and "Auto-create
  search embeddings" switches. Today both are stored and read by nothing; Run automatically is the one switch for
  background work (`activity.automatic.one-place`).
- `settings.general.reset` — **[BROKEN]** (#7396; app) there is no Reset to Defaults button. Today it resets eight
  values, all of them the dead controls above, and none of the pane's working preferences.

| Control in General, owned elsewhere | Behaviour | State there |
|---|---|---|
| Search: "When performing a search" | `search.settings.default-scope` (`ui/search.md`) | OK |
| Background Work: "Run automatically" and its sentence | `activity.automatic.one-place`, `activity.pane.automatic-work-setting-and-row-verbs` (`ui/activity-pane.md`, #6441) | PARTIAL: the app's switch is built, a project's own copy is not |
| Software Update: the channel popup | `channel.the-choice-is-in-settings` (`harness/release-channels-and-feature-tiers.md`, #5287) | MISSING |

### C. Reading

- `settings.reading.one-pane` — **[GAP]** (#7397; app; the name is a manager ruling, 2026-12-09) one pane, Reading, holds how text is drawn: Reader text size,
  Editor text size, Wrapping. Today they are two panes under a Views heading, Reader and Inspector, the second with
  one control.
- `settings.reading.reader-text-size` — **[OK]** (app) a stepper from 80% to 200% in steps of 10 scales the Reader's
  text over the system's size, so it follows Dynamic Type; read by `AnnotatableTextView` and the web-drawn reader.
  Test: `fichero/Tests/Unit/general/App/ViewSettingsFontScaleTests.swift`.
- `settings.reading.editor-text-size` — **[OK]** (app) the same stepper for text a person edits (the page's
  transcript editor, the artifact panel), kept apart from the Reader's. Test:
  `fichero/Tests/Unit/general/App/ViewSettingsFontScaleTests.swift`.
- `settings.reading.wrapping` — **[PARTIAL]** (#7397; app) Wrapping chooses how a paragraph's last line is set, with
  one sentence that says what Tidy does. *Built:* the picker, read by the web-drawn reader (`DocumentKGWebPane`).
  *Not built:* the page reader (`AnnotatableTextView`) does not read it; the step makes it read it or the sentence
  says which view it applies to. *Tests owed:* the stored value reaches each reader that claims it.
- `settings.reading.transcript-layout` — **[BROKEN]** (#7397; app) Settings shows no Transcript layout picker until
  the Reader honours it. Today the picker (Diplomatic or Reading) and four lines of caption store
  `fichero.reader.transcriptLayout`, and nothing reads it (`TranscriptLayout.swift` says the reflow lands in a later
  slice, #3805). When the Reader can reflow, the choice is `ui/reader-view.md`'s and returns to this pane.
- `settings.views.library-default-layout` — **[BROKEN]** (#7397; app) there is no "Default layout" picker in
  Settings. Today it writes `ViewSettings.libraryLayout`, the same value the View menu writes: it changes the open
  windows at once, it is not stored, and the next launch is back to icons. It is live state named a default.
- `settings.views.source-position` — **[BROKEN]** (#7397; app) there is no Source position picker in Settings. Today
  it writes `ViewSettings.previewMode`, live and not stored, the same as the View menu.

### D. AI, Knowledge, Sharing, Accounts, Server (owned elsewhere)

These panes stay and this spec adds no behaviour to them beyond section A's (the pane list, the words, the names).

| Pane | Behaviours | Where |
|---|---|---|
| AI | `models.providers.settings-links-here` (the link, and no providers list), `models.settings.keeps-preferences` (nothing about models, keys, downloads, clusters, Allow cloud or the caps is reachable from Settings), `models.settings.deep-links-still-land` | `ui/models-and-compute-window.md` on `spec-models-window` |
| Knowledge | `kg.enrich.sources.settings` | `kg/kg-enrichment.md` |
| Sharing | `sharing.settings.three-panes`, `sharing.settings.add-device-sheet`, `sharing.settings.connect-sheet`, `sharing.settings.multiuser-out-of-sharing`, `sharing.settings.switch-disabled-says-why`, `sharing.settings.button-ellipsis`, `sharing.settings.visible-in-release` | `source/sharing-two-macs.md` |
| Accounts | `sharing.settings.three-panes` (the Accounts row), `sharing.settings.accounts-add-sheet`, `sharing.people.settings-screen`, `sharing.settings.project-share-sheet`; capture rules: `capture.rules.by-person`, `sharing.settings.capture-policy-in-engine` | `source/sharing-two-macs.md`, `importer/capture-and-clip.md` |
| Server | `sharing.settings.three-panes` (the Server row), `sharing.settings.server-url-one-writer`, `sharing.settings.server-pane-load-errors`, `engine.one-restart-path` | `source/sharing-two-macs.md`, `harness/engine-startup-lifecycle.md` |

What the code does against those lines, for their owners: Sharing is one sidebar row with a segmented picker (People,
Devices, Capture) where `sharing.settings.three-panes` asks for three rows and no picker; Step 2.1 draws Sharing and
Accounts as two sidebar rows from the same views and removes the picker, and Capture becomes the "Capture…" button
the Accounts row already has. The AI pane still draws `ProvidersView` under the link on builds with the Models flag.

### E. What moves out

- `settings.history.moves-to-window` — **[GAP]** (#7404; app; owner ruling 2026-12-09) the list of who changed what in the open project, with
  its detail and Undo where the change can be undone, opens from Window › History as a window on that project, one per project; Settings has no History pane. Today
  `AuditHistorySettingsTab` hosts `AuditHistoryView` in Settings, where it shows the front project's record or "Open
  a project to see its change history." The view and its store (`AuditStore`) do not change.
- `settings.snapshots.moves-to-project` — **[GAP]** (#7405, #4951; app; owner ruling 2026-12-09) a project's snapshots are listed, taken,
  restored and deleted from the project's own settings (`source.project.has-settings`), opened from the project's
  row; Settings has no Snapshots pane. Today `SnapshotsSettingsTab` hosts `SnapshotsView` in Settings for the front
  project. Until the project's settings exist the pane stays in Settings, after Server. The view and `BackupStore` do not change; the step rewrites
  `safety.snapshot.listed-and-restored-in-settings` to name the new place.
- `settings.mcp.moves-out` — **[GAP]** (#7406; app; owner ruling 2026-12-09) the MCP servers (the list, Add and Remove, a server's connection,
  its tools, "Available to chat") are a section of the Research window, whose chat is what uses them; Settings has no
  MCP pane. Today `MCPServersView` is Settings › MCP on Alpha builds. Until the Research window exists the pane stays
  where it is, last in the sidebar, on Alpha builds only.

### F. iPhone and iPad

- `settings.touch.connection-screen` — **[GAP]** (#7408, #5049; app; owner ruling 2026-12-09) iPhone and iPad have no Settings screen. What
  they need is on the Connection screen (`IOSConnectionMenu`): which Mac, People, Reconnect, Add or Change Server…,
  Forget This Mac, Share Log, and About. Text size is the system's Dynamic Type. Everything else is decided on the
  Mac and kept by Fichero Server, so the phone obeys it and shows no control for it: Run automatically, sharing and
  accounts, capture rules, the enrichment sources, models and the cloud caps. Today no touch screen presents
  `SettingsView`; its touch branches (the About row, the collapse to a navigation stack) are never reached, so About
  cannot be opened on a phone (`about.settings.touch-tab` is tagged OK from a source scan). The step adds About to
  the Connection screen and deletes the touch branches. There is no Settings sheet on the phone: People is already on
  the Connection screen and no control in General applies to a phone (`sharing.ios-settings-surface` says the same
  from 2026-12-09).

## Build order

Small steps, each landable alone. Stage 1 removes what is wrong today and needs no ruling. Stage 2 is the window
itself. Stage 3 is what moves out, as ruled 2026-12-09; Steps 3.2 and 3.3 wait until the new home exists.

### Stage 1 — What is there, made true

#### Step 1.1 — General loses the controls nothing reads (#7396)
- Where: app. `Views/Settings/General/GeneralSettingsView.swift`; the three knowledge views that read `editor.fontSize`.
- Behaviours: `settings.general.thumbnail-size`, `settings.general.typography`, `settings.general.import-mode`, `settings.general.ingestion-toggles`, `settings.general.reset`
- Tests: GeneralSettingsControlsTests.swift
- Size: S

#### Step 1.2 — One Reading pane; the layout pickers that are not preferences go (#7397)
- Where: app. `Views/Settings/SettingsViewPanes.swift`, `Views/Settings/TranscriptLayout.swift`, `Views/Reader/Page/AnnotatableTextView.swift`.
- Behaviours: `settings.views.library-default-layout`, `settings.views.source-position`, `settings.reading.one-pane`, `settings.reading.transcript-layout`, `settings.reading.wrapping`
- Tests: ReadingSettingsPaneTests.swift, fichero/Tests/Unit/general/App/ViewSettingsFontScaleTests.swift
- Size: S

#### Step 1.3 — Settings says Fichero Server and recipe (#7398)
- Where: app. The string literals under `Views/Settings/` (Knowledge, Sharing, Pairing, Engine, General, Capture).
- Behaviours: `settings.words.fichero-server`, `settings.words.recipe`, `settings.general.notifications`
- Tests: SettingsWordsTests.swift
- Size: S

#### Step 1.4 — The placeholder pane and the unused tabs and flags are deleted (#7399)
- Where: app. `SettingsViewPanes.swift`, `IntegrationsPlaceholderContent.swift`, `App/AppState/AppState.swift`, `Models/FeatureManager+Accessors.swift`, `features.yaml`, `Views/Settings/Tools/`.
- Behaviours: `settings.window.dead-code-removed`
- Tests: SettingsPaneListTests.swift
- Size: S

#### Step 1.5 — General is in every build, and Settings opens on it (#7400)
- Where: app. `SettingsView.swift`, `AppState.swift`, `AppState+Settings.swift`, `features.yaml`.
- Behaviours: `settings.window.general-in-every-build`, `settings.window.opens-on-general`
- Tests: SettingsPaneListTests.swift
- Depends on: 1.4
- Size: S

### Stage 2 — The window

#### Step 2.1 — The sidebar made native: seven rows from one list, no hand-made header (#7401)
- Where: app. `SettingsView.swift` (the split view stays), a new `SettingsPane` value in place of `SettingsTab` and `SettingsSectionInfo`; `SettingsDetailHeader.swift` and `SettingsGroupContainers.swift` deleted.
- Behaviours: `settings.window.native-sidebar`, `settings.window.pane-list`, `settings.window.remembers-pane`
- Tests: SettingsPaneListTests.swift, SettingsWindowUITests.swift
- Depends on: 1.2, 1.4, 1.5
- Size: M

#### Step 2.2 — A link into Settings lands on the control it names (#7402)
- Where: app. `AppState+Settings.swift`, `Views/Activity/Pane/ActivityPaneView+Actions.swift`, `Views/Shell/CloudRefusalAlert.swift`, `FicheroApp.swift` (`handleOpenURL`).
- Behaviours: `settings.window.deep-link-lands`
- Tests: SettingsDeepLinkTests.swift, SettingsWindowUITests.swift
- Depends on: 2.1
- Size: S

#### Step 2.3 — Every Settings control has a name a test can press (#7403)
- Where: app. The panes this spec owns (General, Reading, the sidebar's rows).
- Behaviours: `settings.window.controls-named`, `settings.window.opens-with-command-comma`
- Tests: SettingsWindowUITests.swift
- Depends on: 2.1
- Size: S

### Stage 3 — What moves out

#### Step 3.1 — History leaves Settings for its own window (#7404)
- Where: app. `Views/Settings/History/AuditHistoryView.swift` moves to `Views/History/`; a `Window` scene and a Window menu item in `FicheroApp.swift`.
- Behaviours: `settings.history.moves-to-window`
- Tests: HistoryWindowTests.swift, SettingsPaneListTests.swift
- Depends on: 2.1
- Size: S

#### Step 3.2 — Snapshots leave Settings for the project (#7405)
- Where: app. `Views/Settings/Snapshots/SnapshotsView.swift` moves beside the project's settings; `safety/undo-trash-rollback.md` names the new place. Waits on the project's settings (#4951).
- Behaviours: `settings.snapshots.moves-to-project`
- Tests: fichero/Tests/Unit/general/Models/BackupStoreTests.swift, SettingsPaneListTests.swift
- Depends on: 2.1
- Size: S

#### Step 3.3 — MCP servers leave Settings for the Research window (#7406)
- Where: app. `Views/Settings/MCP/**` moves under the Research window; `AppState.showMCPServers` opens that window. Waits on the Research window (`ui/research.md`).
- Behaviours: `settings.mcp.moves-out`
- Tests: ResearchToolsSectionTests.swift, SettingsPaneListTests.swift
- Depends on: 2.1
- Size: M

#### Step 3.4 — The Build lines leave General for About (#7407)
- Where: app. `GeneralSettingsView.swift`; `Views/About/AboutView.swift` if it does not yet show every line.
- Behaviours: `settings.general.build-lines`, `settings.general.software-update`
- Tests: fichero/Tests/Unit/general/Views/Settings/AboutSettingsSurfaceTests.swift, GeneralSettingsControlsTests.swift
- Depends on: 1.1
- Size: S

#### Step 3.5 — iPhone and iPad: the Connection screen is their Settings (#7408)
- Where: app. `Views/Connect/IOSConnectionMenu.swift`, the touch branches of `SettingsView.swift`.
- Behaviours: `settings.touch.connection-screen`
- Tests: ConnectionMenuUITests.swift, fichero/Tests/Unit/general/Views/Settings/AboutSettingsSurfaceTests.swift
- Depends on: 1.4
- Size: S

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Pure rule (Swift) | y | the pane list and its order per build; the first pane and the fallback; the pane and control a link names; the text-size clamp | `SettingsPaneListTests.swift`, `SettingsDeepLinkTests.swift` (to write, in `fichero/Tests/Unit/general/Views/Settings/`); `fichero/Tests/Unit/general/App/ViewSettingsFontScaleTests.swift` |
| Availability (Swift) | y | every key a pane stores has a reader outside `Views/Settings`; no on-screen string says engine, backend or workflow; General is drawn on every tier | `GeneralSettingsControlsTests.swift`, `ReadingSettingsPaneTests.swift`, `SettingsWordsTests.swift` (to write, source tests) |
| Backend (pytest) | n | this spec adds no route; the routes the panes call are their owners' | — |
| MCP | n | — | — |
| CLI | n | — | — |
| Click-around (XCUITest, Mac) | y | Command-comma opens the window; each sidebar row shows its form; the Reader text stepper changes the stored size; a deep link lands on its pane | `SettingsWindowUITests.swift` (to write, in `fichero/Tests/UI/mac/`, subclass `FicheroUISessionTests`) |
| iPhone (iOS) | y | the Connection screen lists About and opens it | `ConnectionMenuUITests.swift` (to write, in `fichero/Tests/UI/ios/`) |
| iPad | y | the same on iPad | `fichero/Tests/UI/ipad` (to write) |
| Load (#4634) | n | — | — |

Existing tests that already pin parts the owners' specs cite: `fichero/Tests/Unit/general/Settings/` (accounts,
add-device, connect and server models, the sharing pane's words), `fichero/Tests/Unit/general/Views/Settings/`
(the AI placement, About's surface), `fichero/Tests/UI/mac/SharingPaneUITests.swift`.

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | y | the maintainer's manual: a Settings section (the Manual line above) |
| Contributor | developer docs | y | this spec |
| AI / agent | MCP tool description | n | — |
| Scripter | CLI `--help` | n | — |
| Reference | capability/endpoint reference | n | — |

## Preview harness

`SettingsView.swift` already has `#Preview("Settings (all panes)")`, which builds the window with the environment the
`Settings` scene injects and so traps if a pane reads an object the scene does not give it (#2051). It stays, drawn
from the pane list of Step 2.1, with one preview per pane this spec owns (General, Reading) for the manual's
screenshots.

## Accessibility identifiers (required for the click-around leg)

- The sidebar: `settings.pane.<name>` for each row (`general`, `reading`, `ai`, `knowledge`, `sharing`, `accounts`, `server`).
- General: `settings.general.search-scope`, `settings.general.run-automatically` (exists),
  `settings.general.notify-recipe-finished`, `settings.general.update-check`, `settings.general.update-install`,
  `settings.general.update-check-now`.
- Reading: `settings.reading.reader-text-size`, `settings.reading.editor-text-size`, `settings.reading.wrapping`.
- AI: `settings.ai.openModelsWindow` (exists).
- The Sharing, Accounts, Server, Knowledge and capture identifiers are their owners' (`capture.settings.*` in
  `importer/capture-and-clip.md`; the sharing sheets in `source/sharing-two-macs.md`).

## UX completeness (required on EVERY surface)

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| `settings.general.search-scope` | When performing a search | Where a new search looks first | `settings.general.searchScope` | [MISSING] |
| `settings.general.run-automatically` | Run automatically | Process new and changed pages in the background | `settings.general.runAutomatically` | [MISSING] |
| `settings.general.notify-recipe-finished` | Notify when a recipe finishes | Show a notification when a run completes or fails | `settings.general.notifyRecipe` | [MISSING] |
| `settings.reading.reader-text-size` | Reader text size | Make the Reader's text larger or smaller | `settings.reading.readerSize` | [MISSING] |
| `settings.reading.editor-text-size` | Editor text size | Make text you edit larger or smaller | `settings.reading.editorSize` | [MISSING] |
| `settings.reading.wrapping` | Wrapping | How a paragraph's last line is set | `settings.reading.wrapping` | [MISSING] |
| `settings.ai.openModelsWindow` | Open Models & Providers… | Models, providers and keys are in the Models & Providers window | `settings.ai.openModels` | [MISSING] |

Settings asks for no decision, so it shows no alert of its own; a pane's failure (a switch the server refused) is one
orange line under the control, as Run automatically does today.

## Decisions

- 2026-12-09 manager: settings-window is placed in tier 7 after export-roundtrip, with the Settings window's first spec. (moved from the old build order, §Milestone audit (2026-12-03), #8514)

## Open questions for the creative director

None open. The eight asked on 2026-12-09 are ruled:

## Rulings (2026-12-09)

1. **Sidebar or toolbar** (owner): the sidebar stays, as #3679 chose, made native and tidy; seven rows. The
   hand-made back and forward header goes, since no pane pushes a sub-page (`settings.window.native-sidebar`).
2. **History** (owner): a History window per project, Window › History, the open project's changes with undo where
   allowed (`settings.history.moves-to-window`).
3. **Snapshots** (owner): the project's own settings; the pane stays in Settings until they exist
   (`settings.snapshots.moves-to-project`).
4. **MCP servers** (owner): the Research window; the pane stays in Settings until that window exists
   (`settings.mcp.moves-out`).
5. **iPhone and iPad** (owner): the Connection screen and About; no Settings sheet
   (`settings.touch.connection-screen`).
6. **A default for adding files** (manager): the dead picker is deleted (`settings.general.import-mode`).
7. **The build lines** (manager): About only (`settings.general.build-lines`).
8. **The text pane's name** (manager): Reading (`settings.reading.one-pane`).
