# Release Notes

*Full commit-level history, day by day, lives in [`CHANGELOG.md`](CHANGELOG.md).*

## 2026.12.09
What changed since 2026.12.05.

### What's new

- No milestone: 12 things finished.
- undo-trash-rollback: 7 things finished.
- importer: 6 things finished.
- observable-data-layer: 5 things finished.
- audited-action-layer: 5 things finished.

### observable-data-layer

- Inspector: KG claim read/writes into ClaimStore; ContentV2 onto ArtifactStore; drop forwarded services; tests (#3186), closed
- Store in-place updates: sidebar multi-delete still refreshes per item; change-stream apply still reloads wholesale (#4824), closed
- BundledFonts fetches /api/fonts with a hand-built path; use the generated client (and declare the font-file route's reply as binary so it can) (#5263), closed
- Segment edits refresh by two routes: a NotificationCenter post beside the change stream (#7232), closed
- The view guardrails cite the old architecture document; point them at the spec and remove it (#7233), closed
- ArtifactStore, AnnotationStore and NoteStore splice a created or updated change event (#7234), in progress
- The users, known-library, kept-export and models-window stores' mutators splice (#7239), in progress
- The wholesale-reload allowlist holds no violation and the scan refuses a new one (#7261), in progress

### audited-action-layer

- Per-thread Database + per-thread RLock give zero cross-thread write serialization; mixed direct/DBWriter write model races (the #2430/#2462 class is systemic) (#2508), closed
- CLI keystone: route corpus importers + writes through the audited action registry (#1848) over HTTP under a real per-user token (#2888), closed
- Contract tests: pin CLI auth/audit/authz semantics (part of #2888) (#2980), in progress
- HELD(perimeter): actor_from_request() silently falls back to 'system' actor — attribution forgery risk (#2023) (#3129), in progress
- hygiene(engine): audit residual direct mutations after action migration (#4084), in progress
- Re-apply the recovered audited/invertible research tools onto the post-rename paths (#4435), closed
- One audited action layer: ~25 mutating kg / entity routes still bypass it (sweep after #4829) (#4831), in progress
- Two logs for one change: MutationLog and its undo route retire in favour of ActionAudit (#7228), closed
- Entity merge and split keep a third trail: EntityMergeAudit and /api/kg/entity-curation/audit fold into ActionAudit (#7229), closed
- Agent-write policy is a second gate that gates nothing: fold it into registry.invoke (#7230), in progress
- Undo coverage: every baseline gap records a decided reason, not 'no undo registration' (#7231), in progress

### engine-startup-lifecycle

- Confirm a cold embedded launch paints and stays responsive, with port-conflict semantics unchanged (#3928), in progress
- 182 sites drop the engine's error body: case .undocumented(let statusCode, _) (#3931), in progress
- Launch: 2 main-thread hangs (~601ms + ~991ms) during launch — Time Profiler (#3979), in progress
- Launch: pre-main ~2.9s (Dev) — Sparkle maps on main ~384ms, libSystem atfork static init ~729ms; the 1.69s debug-dylib map is dev-only (#3980), in progress
- EPIC: make library open/load/close TRANSACTIONAL — one explicit per-library state machine (the ready-edge, done right) (#3989), in progress
- Ratchet app launch time: pre-main and time-to-first-frame on a release build (#4441), in progress
- Launch takes ~36s to 'first authenticated ready' in Dev Local (LibraryManager init at ~19s) — profile and ratchet it (#4538), in progress
- Crash on launch: AppKit 'too many Update Constraints passes' while SwiftUI measures a move-transitioned AppKit control (2026.09.20, macOS 27.0.1) (#5628), in progress
- Port 8765 'Use it' adopts an engine with no contract check (sibling of #6244) (#6262), closed
- Dev engine restarted 6 times in one day, each time rotating the launch secret, so a running app can't authenticate (#6532), in progress
- Dev Local: Run in Xcode should start its engine by itself (#7104), in progress
- Engine restart is written six times outside the lifecycle controller: keep one restart path (#7244), closed
- Dev engines start by a second route that skips main(): keep one engine start route (#7247), closed
- Launch: one summary line with each step's time and budget, held on a release build (#7262), in progress
- Refusals the app reads are declared: a check on app-called operations that send a sentence (#7265), closed

### importer

- Import: dead/duplicated FE surface — unused DragDropModel, two conflicting IngestMode enums ("LINK" vs "link"), legacy ImportService types, name-matched Inbox routing (#3288), closed
- Migrate off PyMuPDF (AGPL) to pypdfium2 — commercial-lane blocker (#4609), in progress
- Folder import doesn't pair ALTO with its image when the stated filename differs in case (.JPG vs .jpg) (#5220), closed
- Import: The edited-image cache is a full-size PNG per page per edit version, made in the request, never removed (#6834), closed
- Import: one body imports a file; uploads and the research save go through import.file (#7240), closed
- Import: one set importer; staged uploads are handed to import_file_set (#7241), closed
- One language detector: lang_detect and spacy_ner use multilingual.detect_language (#7242), closed
- PDF pages render through pypdfium2 (first half of #4609) (#7243), in progress

### undo-trash-rollback

- Purge answers 503: 'no snapshot could be taken' because CHECKPOINT meets an open write transaction (test_purge_hard_deletes_document_and_kg_rows) (#5858), closed
- Canvas: a card move cannot be undone with ⌘Z (moves register on an undo manager ⌘Z never reaches) (#6552), closed
- undo-trash-rollback Step 1.2 — the daily snapshot has never run: nothing sets a project's snapshot interval (#7250), closed
- undo-trash-rollback Step 1.3 — Settings calls snapshots 'backups': one name, and the tab shows the daily ones (#7251), closed
- undo-trash-rollback Step 1.4 — the engine lists a project's Trash in the folder listing's own shape (#7252), closed
- undo-trash-rollback Step 1.6 — two app undo paths beside the engine's: canvas card moves and the workflow canvas (#7254), closed
- undo-trash-rollback Step 1.7 — two engine undo doors beside the audited one: KG mutation undo and image batch undo (#7255), closed

### code-organization

- Dead Swift code: delete DragDropModel and PageImageGrid with their tests (#6606), closed
- Code organisation V1: V1 — the swift-openapi-generator range cap (spec `harness/code-organization.md`, Step 1.4) (#6608), in progress
- code-org Step 0.1 — the host-less rung, on the package that exists (#7318), closed
- code-org Step 0.2 — the package, the move tool and the first cluster (#7319), in progress
- code-org Step 0.3 — the boundary guard (#7320), in progress
- code-org Step 0.4 — the measure and the two direction ratchets (#7321), in progress

### source-model

- Check every caller of copy_pages_into_project (MCP, CLI, app); regen its new description (#5906), in progress

### recipes-run

- Re-run Steps (context menu): stale steps after a recipe edit; no multi-folder, recursive, or selected-items run (#6744), closed

### activity

- Activity pane: the rest of Stage 1 after the pane lands (#6588), in progress

### segment-representations

- Regions get SegmOnto kinds from a historical-documents layout model, and carry metadata (#6749), in progress

### image-enhancement

- Three doors, one function: each enhancement step is a workflow node, an editor operation and a rendition writer with the same parameters, through one engine function per step (#6194), closed

### kg-rendering

- App KG: One sure-or-unsure mark for every surface, decided by the engine (#6775), in progress
- App KG: Timeline and map marks select an entity and do not open the statement (#6776), closed
- App KG: "Show in Graph" opens the Entities table (#6777), closed
- App KG: The graph is not reachable by keyboard or VoiceOver. Existing issues reused in the spec: #5008, #5037, (#6779), in progress

### kg-confidence-and-provenance

- KG: Calibration from the check set and decisions (#6763), closed
- KG: Two thresholds per kind from the fit (#6766), in progress
- KG: Authority candidates by evidence and type (#6769), in progress

### cloud-permission-and-spend

- Hand-run paths: a run refused by a cap or the images rule shows which limit and offers raise / allow once / open Settings, never a silent fail (#6349), in progress

### Sharing & Pairing — Dead-Simple UX

- Test Mac-to-Mac pairing on real hardware (#5040 + #5041 are fixed but unproven on two machines) (#5049), in progress

### export-roundtrip

- Export: IIIF export (#6806), closed

### search-correct-and-fast

- Search: Saved search: rename overwrites the query (#6790), closed

### modes-to-panes

- EPIC: retire the sidebar modes into the pane system (one defect: the Library leaf mounts the old mode router) (#4705), in progress

### research

- "Workspace" means a layout only (#6961), in progress

### ai-settings

- A model's place is decided by its address, not its provider type (a remote Ollama/LM Studio skips the egress gate, holds the local lane and is priced free) (#5586), closed

### Builder

- Spec: capability-aware machine pool for the builder (placement, parallel gate, no home-folder litter) (#6356), in progress
- Builder: the rest of the self-healing behaviours (#6589), in progress
- Builder scale: each machine declares its sessions and builds; a rung goes to the least-busy runner (#6887), closed
- Builder scale: a cadence key per rung in the rules file, and a daily or nightly red bisected by train, then by member (#6890), in progress
- Builder experiments ledger: what we try to land more for less, and what each measured (#7174), in progress
- Nightly: fail fast (the DMG waits for a green check) and a full check during the day, so a red is seen hours before the freeze (#7180), in progress
- builder tests: every test gets its own state dir; the suite fails if it writes the real one (#7270), in progress
- builder: a rung thread that crashes counts as green (fail closed) (#7271), in progress
- builder: the DONE prediction waits on the guards lock for at most 120 s, with a row (#7272), in progress
- builder: the train's Swift rung waits for the canary thread for a bounded time (#7273), in progress
- builder: a canary that only waited for a lock is unknown, never unfit (#7274), in progress
- Builder: a cancelled, timed-out or infra train writes no reason in detail (#7303), in progress
- Builder: a Swift-held train is its own result, its steps wait for a runner, and the probe keeps its timer (#7304), in progress
- Builder: no second train on a probe train, while Swift is down, or after trains with no verdict (#7305), in progress
- Builder: a running train's pinned copy is in use until its row is written (#7306), in progress
- builder: a red the base never judged sends a step back (compile reds, base not run) (#7307), in progress
- builder: a per-tick helper that raises ends the loop (tick-helpers-are-guarded) (#7308), in progress
- Builder: an automatic Fable review when a spec milestone is done (bugs filed, behaviour tags checked, issues updated) (#7311), in progress
- Builder: a train whose runner is stuck or gone re-routes or restarts itself at once, never waits out its limit (#7315), closed
- Builder: a review judges only the step's own commits, not ones already on integration (#7322), closed

### Security and dependencies

- Privacy guarantee: nothing goes online without explicit user consent (local-only/no-cloud + indicator) (#2063), in progress
- build: macOS + iOS/iPad code-signing certificates (#2581), in progress
- Embedded transport: UDS-default (no port), TCP+TLS only when sharing is on (#4037), in progress
- hygiene(cli): reconcile typed client transport with pinned HTTPS (#4083), in progress
- keys.remote-engine-not-app-business: no test proves the remote-engine guard short-circuits (#4820), in progress
- No-leak caplog test for route-level set_provider_api_key_impl logging (#4821), closed
- App Store channel: exclude Sparkle at link level for the App Store configuration; run a real build and archive (#5121), in progress
- ACCESS CONTROL (design): engine-wide stores are not gated per library (#5181), in progress
- SPEC SLICE: Remote Compute — Targets, installing and connecting (#5238), in progress
- [privacy] The egress gate cannot be set and has gaps: local_only_ai is never written; chat falls back silently to openai/gpt-4o-mini (#5368), in progress
- [providers] Key status ignores app-supplied keys (working keys show Needs API Key); Add Provider writes keys into the engine keychain (#5369), in progress
- DMG engine signing rung 2: sign the embedded engine with the sandboxed entitlements, not FicheroEngine.entitlements (#5741), in progress
- Show a pending or failed device-token migration in the app's engine status (#5799), in progress
- Set Up asks whether pages may leave this Mac (cloud models): explicit, default no, audited, changeable; cloud cards say allowed or not by that answer (#5810), in progress
- Keychain key reads as found after it is deleted or unreadable (stale cache up to 300 s); api_key_state lies (#5882), in progress
- A trained-* YOLO model.pt is loaded from an open project's folder (Ultralytics unpickles it): a received project could run code in the engine (#5983), closed
- Owner key stored in the Keychain on the Alpha/Beta Embedded builds (keychain-access-groups entitlement, needs ruling) (#6374), in progress
- Builder: profile and security-scan every batch (perf + security review lenses, measured perf rung and security rung on committed baselines, sweep stream) (#6600), in progress
- Mac TestFlight build 47 crashes at launch: dyld 'Library missing' Sparkle.framework (App Store config deletes it, binary still links it) (#7106), in progress
- Security review findings (harness security-review spec, 2026-12-01) (#7192), in progress
- Engine TLS: embedded OpenSSL 3.5+ and hybrid post-quantum key exchange (crypto.tls.engine-*) (#7213), in progress
- Sharing: report the key exchange, then require hybrid; P-384 certificates and key rotation (crypto.tls.sharing-*, crypto.cert.*) (#7214), closed

### No milestone

- P1: Sharing / Multi-user switch restarts the engine: start() is a silent no-op while a start is in flight, so a switch can leave no engine (#5909), closed
- Run a recipe on one selected file or folder: context-menu item and a keyboard shortcut (#6411), in progress
- Segments show only on the original rendition; readers should be given the edited rendition's segment crops (#6420), in progress
- Fichero quits (SIGABRT): constraints-update exception from a SwiftUI layout loop with several libraries open (#6447), in progress
- Locate Originals: relinking fails with a security-access error in the released app (sandbox scope) (#7076), closed
- Recipe model finder hides suitable models: no way to choose McCATMuS for read-a-line (top 5 per tier, no Show All) (#7085), closed
- Source view: when the original is unavailable, the thumbnail fallback disables the toolbar and hides segments (#7101), closed
- Canvas: a single click on an item makes the Reader and Inspector follow that item, not the folder (#7114), in progress
- Activity: a run expands to its recipe steps, then each file/page being processed, then each action, live (#7118), in progress
- Runner: Kraken and the search embedder take turns, so a recipe's reading crawls (one page per 5-9 min) (#7187), closed
- Status island: a long name is cut at the end; cut it in the middle like the item name (#7199), in progress
- Sidebar rename no longer works (regression; drag to move also broken) (#7204), closed
- Builder: the train runs no UI tests, so sidebar regressions pass every check (#7205), closed
- Runner solid: Kraken on 100 images fast, no embedder waits, steady progress, Activity shows the run (#7208), in progress
- Foundations below the source model: audit and fix the basic operations in every layer, with tests (#7209), in progress
- Image enhancement: Rotate works once, then does nothing (#7210), in progress
- builder: swift-tests rung reports green for a 'whole: more than 150 suites' selection that runs nothing (#7219), in progress
- Run a recipe or a single step on any selection (file, files, folder, nested folders) from the sidebar, item list, canvas and every list surface (#7223), in progress
- Activity Runs table: show what a run is working on and its progress file by file (Run > Step > File rows, live) (#7224), in progress
- Release: Mac TestFlight exports locally, then uploads with altool (#7226), in progress
- builder: a worker whose run goes silent while its step is sent is killed and restarted (uds-path-fits sat 2 h) (#7267), closed
- builder: a Swift runner fault benches the whole machine for 2 h; its canary ends no down fact (#7268), closed
- builder: no probe train while the last Swift run was held before any build (#7269), in progress
- Base red: test_editor_rotate_route_reaches_the_rotate_step fails on integration (#7316), in progress
- Base red: three Swift unit tests fail on integration in every train (ActivityWindowSelectionState, LogExport, MenuTerminologyBoundary) (#7323), in progress
- Builder: a train bisect gives up when the rest without the failing step is still red (#7324), closed
- Builder: a canary crash from a stale Swift build triggers one clean rebuild before Swift-down (#7325), closed
- Run Step on a folder lists the steps already set up; no sheet to rerun one (#7327), in progress
- Activity shows what Prepare Images is doing: step, file, progress (#7328), in progress
- Recipe runner speed: pages flow through stages, cloud pages in parallel, warm models, honest progress (#7329), in progress
- Activity Runs: steps sit under their recipe run; State and Steps never overlap (#7330), in progress
- Recipe: an already-done stage shows Failed; one failed page must not stop the later stages; page failures keep their error (#7334), in progress
- Kraken: 6-8 pages at once on one loaded model (batched segment + read, parallel post-processing) (#7335), in progress
- Cloud steps: 8 pages in flight, prompt caching, one call for all normalise outputs, optional batch API (#7336), in progress
- Crash (SIGABRT) while entering a provider API key: split-view constraint loop in Models › Providers (#7337), closed

### UX - Mac

- Pane header: one … menu per pane (what it shows, pin, focus, split, close); drop the left X and kind icon; zoom in its own island (#6741), in progress
- Toolbar breadcrumb truncates in the middle, so the page number at the end always shows (#6743), closed

### Agent View - Researcher

- Can't add a Researcher / Research project from the UI (#1614), closed

### Library View

- Canvas & Space: arrangements that propose — by similarity, by a model's grouping, other orders, pieces put back together (#5550), in progress

### Performance - Engine

- Crash ~25 s after launch with saved scene state: No Observable object of type WorkflowExecutionObserver (main window hosting view) (#4703), in progress

### capture

- Add documents via HTTP / URL + share-in from other apps (Share extension / macOS Services) — cross-platform, no file picker (#2106), in progress

### iPhone

- iOS: review every CRUD path (connections, libraries, projects, items); keep several connections, add and remove one (#6124), in progress

### preview-image-editing

- Readers send the original photograph, not the edited image: Preview edits (edit chain) and Prepare Images renditions are ignored by the model steps (#6296), closed

### Issues not read

GitHub could not be read, so these are only numbers: #7062, #7176, #7177.

### Other changes

- fix: builder: the Swift run goes only to [check].build_remotes, never to the least-loaded check runner they left out
- fix: builder: a failed Swift run read as the runner's fault when Xcode 27 marks it with a symbol, not the cross, and lists failures on stderr
- feat: builder: [train].overlap_min_green: the second train's green bar is a setting, 0 = whenever a build runner is free (owner 2026-12-06: use every machine)
- fix: builder: train merges are authored by the GitHub App bot, so GitHub shows the builder did the work
- fix: app: the Models window removes its commands; only three scenes replace .newItem (launch stack overflow in scenesDidChange)

### Specs

- docs/contributor_manual/specs/OPEN-QUESTIONS.md
- docs/contributor_manual/specs/ai/ai-settings.md
- docs/contributor_manual/specs/ai/local-runtimes.md
- docs/contributor_manual/specs/ai/where-models-run.md
- docs/contributor_manual/specs/architecture/one-path.md
- docs/contributor_manual/specs/build-order.md
- docs/contributor_manual/specs/explore/connections-across-corpora.md
- docs/contributor_manual/specs/export/public-site.md
- docs/contributor_manual/specs/harness/audited-action-layer.md: now working: audit.research-source-actions
- docs/contributor_manual/specs/harness/base-reds-log.md
- docs/contributor_manual/specs/harness/building-fichero-locally.md
- docs/contributor_manual/specs/harness/code-organization.md
- docs/contributor_manual/specs/harness/dependencies.md
- docs/contributor_manual/specs/harness/deterministic-conductor.md
- docs/contributor_manual/specs/harness/dev-orchestration-harness.md
- docs/contributor_manual/specs/harness/engine-startup-lifecycle.md: now working: engine.port-8765-use-it-checks-the-contract, engine.library-scope-stopped-on-every-removal, engine.one-start-route, engine.one-restart-path
- docs/contributor_manual/specs/harness/observable-data-layer.md
- docs/contributor_manual/specs/harness/release-and-versioning.md
- docs/contributor_manual/specs/harness/spec-pipeline.md
- docs/contributor_manual/specs/importer/capture-and-clip.md
- docs/contributor_manual/specs/importer/importer.md: now working: importer.language-detection-says-not-reliable, importer.dead-fe-surface-cleanup, importer.one-path.local-client-sends-paths, importer.copy-mode-drop-pairs-layout-with-image, importer.one-path.one-set-importer, importer.one-path.one-file-import-body
- docs/contributor_manual/specs/kg/kg-confidence-and-provenance.md
- docs/contributor_manual/specs/kg/kg-rendering.md: now working: kg.render.show-in-graph-shows-a-graph
- docs/contributor_manual/specs/release/platform-floor-and-ci.md
- docs/contributor_manual/specs/safety/undo-trash-rollback.md: now working: safety.trash.listed-like-a-folder, undo.one-path.one-engine-door, safety.snapshot.one-name, safety.snapshot.daily
- docs/contributor_manual/specs/source/build-notes-identity-and-storage.md
- docs/contributor_manual/specs/source/build-notes-readings-cascade-orders.md
- docs/contributor_manual/specs/source/build-notes-shapes-and-anchor.md
- docs/contributor_manual/specs/source/cataloguing.md
- docs/contributor_manual/specs/source/editable-reader.md
- docs/contributor_manual/specs/source/engine-silent-failures.md
- docs/contributor_manual/specs/source/finding-documents.md
- docs/contributor_manual/specs/source/formats-and-training.md
- docs/contributor_manual/specs/source/ground-truth.md
- docs/contributor_manual/specs/source/historical-text-normalization.md
- docs/contributor_manual/specs/source/image-enhancement.md
- docs/contributor_manual/specs/source/image-preparation.md
- docs/contributor_manual/specs/source/models-chains-and-projects.md
- docs/contributor_manual/specs/source/moving-between-projects.md
- docs/contributor_manual/specs/source/recipes-run.md
- docs/contributor_manual/specs/source/rights-and-access.md
- docs/contributor_manual/specs/source/segment-actions.md
- docs/contributor_manual/specs/source/segment-editor-crud.md
- docs/contributor_manual/specs/source/segment-editor.md
- docs/contributor_manual/specs/source/segment-metadata.md
- docs/contributor_manual/specs/source/segments-bar-and-display.md
- docs/contributor_manual/specs/source/sharing-two-macs.md
- docs/contributor_manual/specs/source/source-model.md
- docs/contributor_manual/specs/source/structured-data.md
- docs/contributor_manual/specs/source/synced-folder.md
- docs/contributor_manual/specs/source/wide-onboarding.md
- docs/contributor_manual/specs/transport/cryptography-policy.md
- docs/contributor_manual/specs/transport/ios-sign-in.md
- docs/contributor_manual/specs/transport/multiuser-always-on.md
- docs/contributor_manual/specs/transport/transport-http-uds.md
- docs/contributor_manual/specs/ui/about.md
- docs/contributor_manual/specs/ui/activity-pane.md
- docs/contributor_manual/specs/ui/affordances-and-commands.md
- docs/contributor_manual/specs/ui/automation.md
- docs/contributor_manual/specs/ui/catalogue-table.md
- docs/contributor_manual/specs/ui/iphone-ipad.md
- docs/contributor_manual/specs/ui/menus-and-commands.md
- docs/contributor_manual/specs/ui/models-and-compute-window.md
- docs/contributor_manual/specs/ui/panes-workspaces.md
- docs/contributor_manual/specs/ui/preview-magnifier.md
- docs/contributor_manual/specs/ui/research.md
- docs/contributor_manual/specs/ui/search.md
- docs/contributor_manual/specs/ui/sidebar-crud.md
- docs/contributor_manual/specs/ui/windows-models-recipes-training.md
- docs/contributor_manual/specs/ui/workflows.md
- Spec change: models.providers.detail no longer lists the long-page layout test as not built; it names ProviderDetailSplitLayoutTests, ruled by the owner 2026-12-08
- Spec change: the Test clause drops "no split child has a minimum width without a maximum" (that source check was removed) and names the real ProvidersView laid out in its own split view, ruled by the manager
- Spec change: new behaviour line for key entry in the provider page, ruled by the manager
- Spec change: Models & Cluster hosts providers as sidebar rows and pages instead of the Settings AI form, ruled by the owner
- Spec change: the segments Run Step menu is offered on every selection, not only when the project has steps, ruled by the owner
- Spec change: the one-rule-document acceptance text no longer quotes the removed document's path, because the step requires that no file name it, ruled by the manager
- Spec change: moves the package-only train sentence of code-org.core.rung into the new code-org.core.train-skips-hosted so the unbuilt rule stays [GAP], ruled by the manager
- Spec change: audit.one-log-not-two acceptance text states the deleted writes and the open merge/split writes instead of citing the deleted module, ruled by the manager
- Spec change: manager 2026-12-06: the one-file-import-body bullet is marked built and cites its tests (#7240)
- Spec change: panes.status-island.message-budget's verification clause cites the current StatusIslandToolbarItem.swift lines after dropping itemName, ruled by the manager (NOT READY message 54)
- Spec change: Dismiss no longer parks a step; a parked step takes its dependents behind it, ruled by the manager
- Spec change: a Swift run is "ended early" only on a listed case that never ran, an early base judges by what ran, a no-suite base run is not green, and local.train.unresolved-rides-alone is new; ordered by the owner through the manager
- Spec change: adds the behaviour for the builder-fetched milestone issues and the applied _issue-actions file, ruled by the manager
- Spec change: a missing feed folder on stop means the session is already gone: one stop row, feed cleared, no exception, ruled by the manager
- Spec change: milestone briefs carry context by path, not pasted text, ruled by the manager
- Spec change: local.train.red-goes-to-its-step allows a prefix bisect of a red rest no step touches, ruled by the manager
- Spec change: Run the Recipe is no longer one-folder-only; it acts on any selection and says what it acts on, ruled by the owner (2026-12-05, #7223)
- Spec change: the probe-train hold lasts the longer of 20 min and swift_probe_min and the canary hold 20 min, ruled by the manager
- Spec change: the hold lasts [train].swift_probe_min, whatever the pinned harness.toml sets, ruled by the manager
- Spec change: the held-before-any-build hold lasts [train].swift_probe_min (120 committed) instead of 20 min, ruled by the manager
- Spec change: the swift-tests GUI line names the runner build-tree path as configuration, ruled by the manager
- Spec change: local.flow.one-router and local.flow.swift-tests-need-an-unlocked-gui name the Swift unit tests as needing a reachable runner row, not a GUI proof, ruled by the manager
- Spec change: new local.check.no-foreign-commits-skip-landed; a landed commit is never another lane's, ruled by the manager
- Spec change: new local.train.swift-tests-need-no-gui-proof; the Swift unit tests no longer need a GUI proof of the runner, ruled by the manager
- Spec change: socket path fallback for homes over the 104-byte sun_path limit, ruled by the manager
- Spec change: the index and its "To the manager" list gain two issues; no acceptance text changes, ruled by the manager
- Spec change: a step heading and its behaviour list gain an issue and a behaviour id; no acceptance text changes, ruled by the manager
- Spec change: the security milestone's issues are placed by their owner specs' build orders; no acceptance text changes, ruled by the owner 2026-12-05 (work runs spec, steps, issues)
- Spec change: tier-by-tier spec pass on the manager's delegation from the owner (2026-12-06): reviewed against the code, shrunk to the template, five duplicate paths tagged BROKEN with keep-one steps, APPROVED
- Spec change: manager-approved fix, step Tests lines name test files by repo path
- Spec change: owner ruling 2026-12-06 (tier-by-tier spec pass: one snapshot model, per-item versions dropped) and manager approval of the fold; seven safety specs become one APPROVED spec, and the unbuilt versions, run take-back and record behaviours are removed
- Spec change: manager asked for test paths in every step so the builder can write step briefs
- Spec change: manager instruction 2026-12-06: build-order steps name test files by path; owner ruling recorded on the agent-write policy line
- Spec change: manager-approved Fable review of the importer spec; acceptance rewritten to the template, one import path per job added
- Spec change: owner ruling 2026-12-06 on the two open questions; no behaviour or step changes
- Spec change: tier-by-tier spec pass (owner ruling 2026-12-06, manager approves): audited-action-layer shrunk to template form and APPROVED; duplicate logs and undo routes become BROKEN steps
- Spec change: manager-approved review on the owner's delegation; behaviours retagged against the code, one folded into Intent, four one-path items added
- Spec change: the Build order of source-model.md gains a step for each open issue of the milestone, with lists for the owner and the manager; no behaviour's acceptance text changes, ruled by the owner
- Spec change: the probe train never takes a stacked step and counts for the base probe's timer and the 2 h alert, ruled by the manager
- Spec change: while Swift is down a train can be a one-step probe (timer or nothing else can board), ruled by the manager
- Spec change: release lane, the Mac TestFlight step exports then uploads with altool, ruled by the manager
- Spec change: the router no longer reaps on its own; reaping is the probe's, ruled by the manager
- Spec change: the GUI proof stands per ssh target instead of per gate dir; the probe reaps BackgroundShortcutRunner storms and marks load_suspect, ruled by the manager
- Spec change: owner (2026-11-27 audit)
- Spec change: a red that named its culprits and landed the rest keeps the size and counts for the gate, ruled by the manager
- Spec change: spec-no-milestone skips OPEN-/SPEC- files and specs without behaviours and counts TBD as missing; issue-no-behaviour passes an issue a spec cites or a behaviour id names, ruled by the manager
- Spec change: planned milestones stay notes as well as counts; behaviour-no-issue needs an open issue, ruled by the manager
- Spec change: a whole-tests rung that ran no case is NOT RUN and an owed-not-run step waits max_wait_min with an alert on the second, ruled by the manager
- Spec change: local.train.swift-down-holds-app-steps gains the probe, the 20 minute rate and the 2 h alert, ruled by the manager
- Spec change: one-area-per-train definition now matches area_of and names_for, ruled by the manager
- Spec change: docs means docs/ or top-level .md and a docs train keeps the security rung, ruled by the reviewer
- Spec change: the line is built and tested, ruled by the manager
- Spec change: open questions of three draft specs ruled by their stated picks, ruled by the manager 2026-11-30
- Spec change: eighteen duplicate behaviour bullets in the source build notes folded into pointers to the owning spec, ruled by the manager 2026-11-30
- Spec change: open questions closed by citation or by adopting the spec's stated lean, ruled by the manager 2026-11-30
- Spec change: the Pro is no longer the fallback for a busy pool and the pool lines read role/slots instead of tags, ruled by the manager

### Test this

- A model's place is decided by its address, not its provider type (a remote Ollama/LM Studio skips the egress gate, holds the local lane and is priced free) (#5586)
- Readers send the original photograph, not the edited image: Preview edits (edit chain) and Prepare Images renditions are ignored by the model steps (#6296)
- undo-trash-rollback Step 1.4 — the engine lists a project's Trash in the folder listing's own shape (#7252)

## 2026.11.12
What changed since 2026.10.30.

- iPad and iPhone: the app launches again, a device paired to a Mac opens that Mac's library, and the iOS build compiles again.
- Segments, Reader and Inspector: a filter bar, facts after each row, other readers' words under each row, the Inspector in grouped boxes, and region-coloured hover in the Preview.
- Sidebar and library: a faster folder click, the Trash as a disclosure group, and table column widths remembered across windows.
- Canvas: a click never continues the last drag, one rubber band everywhere, and ⌘-scroll zoom that never snaps.
- Sharing: the pane title says what it shows.

## 2026.10.30
What changed since 2026.10.28.

- Reading at scale: a step of 100 pages or more can go to the provider's batch service (Anthropic, OpenAI, Gemini) at the batch price; the next batch is sent ahead while this Mac works; a cluster read is one Slurm array per stage; a restart or a failed row no longer cancels or re-sends a read that is still out.
- Catalogue: each folder read in full gets its catalogue even when another batch failed, and the skipped folders are named; a folder's run catalogues only that folder (it used to take the whole project); the catalogue is a folder's own record; dates are normalised as intervals and many Spanish forms are read.
- Names and statements: months, dates and bare roles are no longer names; a chosen Sonnet names step is no longer skipped because of a free spaCy draft, and a failed or stopped run marks nothing done.
- Blank pages: a redo reads the pages sorting called blank; a page with lines is never blank; the Start plan says how many pages it leaves out as blank.
- Start plan and cost: a batched page read is priced on the page image; a folder-scoped Start is faster; the plan says which reader reads which kind of page, and Apple Vision no longer reads handwriting beside a page reader; a refused Start keeps your yes to an unpriced model; an older saved model no longer hides its family's current one.
- Word export: `include_images: false` leaves the scans out of a transcript.
- Reliability: a closed library stays closed; the onnx crash in a forked child is fixed; the gate now runs the recipes tests.

## 2026.10.28
What changed since 2026.10.27.

- Set Up: the search model is chosen on the Search step, never on the first screen. Every step that runs a model offers Choose a Model…. A second Review the reading model can run after the first, and the reading steps say what they do (Read each line, Read the whole page, Review the reading).
- Start shows what it will cost before it runs: the estimate is per provider (Claude's capped page image, the measured figure for Gemini and the rest), a model with no listed price never blocks Start (the plan lists it apart and Start is your yes), and the cloud spend cap is set beside the estimate. The price list is dated and offers the current Claude and Gemini models.
- Transcribe is lines alone by default; a page reader and reviewers are add-ons you tick. Use This and a folder's page reader add the page step, and un-ticking it drops only its reader.
- Review instructions show one pass at a time from a picker.
- Add Material says what a project already holds, and adding more is optional. The hands are one column. Find lines has a menu on the plan and offers Kraken.
- Excel export: the Documents sheet carries the catalogue's attributes as columns, folder rows included.
- Runs: each folder says which steps are done on it; a page with lines but no live readings is not read again; a page a Stop dropped ends cancelled, not done; Stop does not wait for a Kraken page already running.
- The engine restarts itself: a gone engine restarts at once, up to five times with growing waits, waits 30 s for a clean stop, and the health check answers within 2 s. Activity says busy, and a paused run no longer spins.
- Safety: the sandboxed engine reaches only the folders you pick, and an import judges a link by where it points, so a shortcut in Documents cannot reach outside it.
- Under the hood: workers are forked before any thread starts, the engine's thread counts are set once per plan, and health counts documents without waiting on a writer.

## 2026.10.27
What changed since 2026.10.26.

- Recipe runs read several pages at once, and the run says how many pages and how many threads each. While you use the Mac an automatic page reads on half the performance cores; when the Mac is busy paging it reads one page at a time and says why.
- A finished run offers Run again on what was missed, in Activity, on the project's run strip and beside Start on the setup page. It reads only the pages that were missed.
- Importing the same unchanged file again no longer makes a second page or reads it again.
- Each step of a run shows its cost beside its seconds, and the summary names the dearest step.
- Activity, the list of runs and a run's status answer while the library is busy writing, with what was already saved.
- Long runs no longer slow down page by page: the names step, the page grid and the status checks stay flat over an 86-page run.
- A step that stalls is skipped with a plain reason and the run goes on; a Kraken page that is slow is no longer taken for stuck, and a page moved to the Trash while waiting is skipped.
- A run stopped by Fichero says "Stopped", not "Stopped by you".
- The sidebar's Delete removes a mixed or multi-library selection as one undoable step per library and leaves a row inside a folder that is also going.
- Under the hood: the engine logs slow database statements, models loaded again mid-run, and memory use, so a slowdown can be traced.

## 2026.10.26
What changed since 2026.10.24.

- Several readers can read the same page side by side, and the page's text always comes from the hosted reader when one is chosen. Fichero no longer runs a reader you did not choose. (check owed)
- Search: you choose the search model when you make a project, and the Ready page says which one will be used. Changing it later is a re-embed run that says what it will do first.
- Review: the stage is now "Review the Reading", and it picks its instructions from the project's script, language and date. You can read and edit each pass's instructions on the review's page in Set Up. (check owed)
- iPhone: Forget This Mac now asks the Mac to remove the phone from its device list, then forgets the pairing on the phone. (check owed on a real iPhone and Mac)

**Set Up.**
- Cancelling Set Up for a new project no longer leaves a half-made project behind.
- The hands offered for a page follow the writing (a Spanish, Latin-script page is no longer offered Kurrent), with Palmer and Modern cursive added.
- A stage page no longer asks you to tick a model when there is only one to choose.
- A reader you choose for one folder is used for that folder when you press Start; folders with a reader of their own are left out of the project-wide run of that step.
- The Catalogue's description of a folder is saved as the folder's content, and its fields become the folder's attributes.

**Activity.**
- A run's rows name each reader of a stage that reads with several. (check owed)
- Pages that came back blank are no longer counted as failed.
- When memory is tight, idle models are unloaded before the work waits, and Activity can say what is loaded.

**Models.**
- Re-downloading a model, or making it global, keeps the evaluations already recorded on its card. Model cards are written safely, so a crash can no longer leave half a file.
- Apple Vision: a step that needs a prompt it cannot take is refused once, at the start, instead of failing page by page.

**Under the hood.** Fixes for the reader's WebKit probe on a sandboxed shell, tests that no longer read this Mac's live model price cache, and the engine's words reaching more error messages in Activity.

**Known.** The Mac App Store (TestFlight) build of this release is held up by a crash inside Apple's upload tools in the Xcode 27.0 beta; the Mac build is available by download and update, and the iPhone TestFlight build is not affected. Without a key set, the Economy preset can no longer run its free Apple + local reading draft (it is refused at the start with the reason): say if that is not wanted.

## 2026.10.24

What changed since 2026.10.11. (2026.10.22 was prepared but never published; its changes are listed here too.)

- A new Set Up window takes you from a first launch to a running project: name it, add your pages, say what they are, choose the stages and a model for each, check the plan, and press Start.
- One Start runs every stage you chose, from finding lines to the catalogue, and runs again on what you add later. A stopped run, or one cut short by a quit, carries on where it left off.
- A new Activity window: Now, Up Next and Done Today, one row per piece of work with one button, and a stage bar for each project run.
- Two new stages: Leave Out, and Catalogue, which describes each folder.
- Share a project with another Mac or an iPhone from Settings › Sharing, with a QR code or a link.

**Set Up.** On a first launch, Set Up Fichero welcomes you, asks where AI work may run (this Mac only, unless you allow more), and offers to set up your first project. Set Up a project at any time from File › Set Up New Project… or Project › Set Up…. Its pages, in order:
- *Your Project*: a name, and where it lives (inside Fichero, or a location you choose).
- *Add Material*: add files or folders, and say whether to copy them, leave them in place, or move them.
- *About the Material*: the languages and writing systems, or "Not sure", and Fichero works them out from the pages.
- *Choose the Stages*: start from a goal, or tick the stages you want, from preparing images through finding lines, reading, translating and names to search and the catalogue. A stage that another needs stays ticked.
- *A page for each stage*: which model does it, a try on a sample page, and Compare to see models side by side. Names lets you choose the kinds of name to find.
- *Ready*: the plan from your answers, one numbered step each with its model, what it will cost and where it runs. Nothing runs before you press Start. If Start is greyed out, the reason is beside it.

Start closes Set Up and opens the run in Activity.

**One Start, every stage.** Start runs the stages in turn. Add pages or a folder later and only the new material runs. Stop, quit, or lose the engine part-way, and Start again carries on: pages already read are not read again, so a cloud reader is not paid twice for the same line.

**Activity.** The window lists work in three groups: Now, Up Next, and Done Today (folded away, with Clear Failed and Clear Finished…). Each row says what it is, its state, its counts and the time left, and shows the cost when there is one. It has one button (Pause, Resume, Retry or Show), and the rest is on its menu. A project run has one bar with a segment per stage, in Set Up's order. A finished stage stays full, and a stage with failed pages is hatched. Pages are counted once, not once per stage. Show Details opens the run's own window: its stages ("12 of 40 pages"), what it made, what it skipped, and its log. When a read fails, the details give the engine's own words. A run says plainly when it is Partial, Interrupted, Stopping or Retrying.

**Leave Out.** After lines are found, lines too small to read, off the page, or likely ink showing through from the other side are marked as left out, with the reason. Nothing is deleted: choose Mark as Text on a line's menu to bring it back.

**Catalogue.** Each folder gets a description of the material, as long as its fields need (up to about 500 words). A folder is described again only when something in it changed.

**Models for each step.** Each step names its model, and you can change it. The model finder lists your cloud models first, searches online as it opens, and Compare on These Pages shows candidates side by side, with Use This One. Kraken finds lines when it is installed. When the project allows cloud models and a key is set, Fichero picks the cheapest cloud model good enough for Translate, Correct and Catalogue, unless a local one is good enough. A project can cap its monthly cloud spend; the plan prices only the pages still to do. A model its provider has retired is not offered. On a 16 GB Mac, Fichero runs one large model at a time, and new heavy work waits while the Mac is short of memory.

**Sharing and accounts.** Settings › Sharing has a switch, your devices, Add Device… (a QR code and a code that expires in 10 minutes) and Connect to Another Mac…. Invites can be revoked. Settings › Accounts lists the people who can open your library, and you can share a single folder with Share… on its row. Shared projects are marked in the sidebar and the Inspector. A stale key now says so instead of failing quietly.

**Reading.** Phone photos taken sideways are read upright. Apple Vision can read single lines. Readings follow the page's reading order, with columns in the page's direction. Each line is read once, and the Inspector says who read it, with View Run. Corrections in the Reader save, the Inspector follows them, and an edit across lines is one undo.

**The Inspector, Preview and Library.** Select several lines to change their hand, certainty, rights or language at once, with one undo. Delete selected lines or boxes from any view. The Preview draws every page's boxes during and after a run, and clicking a folder shows its canvas. Drag items to another project to move them (hold Option to copy). Dragging in the Inspector no longer hangs the app.

**Settings.** Settings › Server is one pane with its status and Restart, and Settings › AI has a Cloud switch.

**Errors.** When the engine refuses something, the app shows its words. A refused cloud request says whether you are out of credit, the key was refused, or the provider asked Fichero to slow down.

**Under the hood.** Folders with accented names (ñ, é) can be added. Gemini 3's replies are read correctly. A rare engine start failure, when two parts opened the app database at once, is fixed.

**Known.** A crash seen once while pinching the item strip has a fix in this build; it stays open until it is confirmed. Mac users get this release by download or by update; the Mac App Store build follows.

## 2026.10.22 (not published)

What changed since 2026.10.11, the day before.

- Recipes choose the model for each step: Fichero proposes one for the step and your pages, and you can change it. On a 16 GB Mac, Fichero keeps to what the Mac can hold at once.
- The engine could, now and then, fail to start when two of its parts opened the app database at the same moment. It no longer does.
- Activity shows one row per run, with a stage bar; problems show first, and a partly done run says it is partial and why.
- When a provider refuses a request, Fichero says which of three things happened and what to do: out of credit (add credit, or choose another model); the key was refused (check it in Settings › AI); or the provider asked Fichero to slow down (try again in a few minutes).
- Stalls in the engine leave one record of the threads' stacks, not a stream of them.

**Models for each step.** Each step of a recipe names the model it will use. Fichero proposes one for the step from the pages in the project, and you can change it. On a 16 GB Mac, Fichero runs one large model at a time, so the Mac does not run out of memory.

**Activity.** A run is one row with one stage bar. Problems show first. A partly done run says it is partial, and why.

**Quotas and keys.** A refused request says which of three things happened, and what to do next: out of credit (add credit, or choose another model); the key was refused (check it in Settings › AI); or the provider asked Fichero to slow down (try again in a few minutes).

**Under the hood.** The engine could, now and then, fail to start when two of its parts opened the app database at the same moment. It no longer does. Stalls leave one record of the threads' stacks.

## 2026.10.11

What changed since 2026.10.10, the day before.

- Updates: from this version on, Fichero updates itself from the app (Fichero › Check for Updates…). 2026.09.20 and older could not install an update, so this one had to be installed by hand.
- Trash: every project has its own Trash in the sidebar, with Put Back and Empty Trash….
- Undo: ⌘Z takes back what you did in the front window first, and the Edit menu names it.
- Set Up: normalise into several levels at once; choose who finds names; compare readers on your pages; every button does something.
- Downloads survive a dropped connection, and the engine no longer crashes when several connections open a project at once.

**Trash.** Each project, and the always-there project at the top of the sidebar, has a Trash row.
It lists what was deleted, when, by whom and where it was. Put Back returns an item to its folder,
or to Sources if that folder is gone, and says which. Empty Trash… asks first and names anything
that was moved to another project; it is the one step that cannot be undone. Statements and names
that rest only on pages in the Trash are hidden until the pages come back.

**Undo.** ⌘Z and ⇧⌘Z act on the steps taken in the front window first, and the Edit menu names
them ("Undo Merge"). When something you did has been changed since, by you or anyone else, Fichero
says so in a sentence and leaves it, rather than overwriting the later work.

**Set Up.** "Into what" takes several levels at once: as written, abbreviations expanded,
normalised spelling, modernised, and a translation; each becomes its own run. Find names can be
run by spaCy, an MLX model, Claude or Apple Intelligence, and the ones that cannot run here say why.
Find a Reader says plainly what ships with Fichero, what is on this Mac and what would download,
searches Hugging Face for manuscript readers, and keeps the reader you chose. Compare on your pages
measures each reader (Kraken, Apple Vision, an MLX model, Claude) by character and word error on
pages you have corrected, and the line finders by how many corrected lines each finds. Start stays
available while a model downloads; its steps wait for it. "Review the licence…" opens the licence
and accepts it for the step.

**Activity.** A failed run reads as failed: its stages say "not run" and why, its percentage
follows the pages actually done, and a job set aside offers Resume. Start's counts match what ran.

**Under the hood.** Moving and copying between projects works in the engine, the command line and
MCP (the drag in the sidebar comes next). Model downloads resume after a dropped connection, can be
stopped and restarted, and name the model as you see it. A project's database is no longer
rebuilt by two threads at once, which could stop the engine.

## 2026.10.10

Everything since 2026.09.20, the last public release.

- Launch: Fichero no longer stops at start with "Fichero Server Couldn't Restart", and starts in about half the time.
- Setting up a project: Set Up asks four short questions, proposes a plan you can edit, and Start runs it all — reading, then organising (Find the Documents).
- A Project menu: Set Up…, Start (⇧⌘↩), Find the Documents (⇧⌘D) and Run the Recipe on This Folder….
- Big projects run a folder at a time, and Activity says how many folders are done.
- Models: one way to find, download and choose a model for any step; YOLO finds a page's regions and can be trained on yours.
- Archive model: names, statements, quotations, dates and attributes sit on their line and say who set them.
- Editing pages like Preview, import of paired files, a Reader with one line per manuscript line, and pairing a second Mac fixed.

**Launch.** A project that was running a recipe when Fichero last quit could stop the engine at
start: the run resumed while the sidebar loaded, the two waited for each other, and the app said
"Fichero Server Couldn't Restart". They no longer can. Launch is also about twice as fast: on a Mac
with five projects open, the first is usable in about five and a half seconds. Hold Shift while
Fichero launches to start with nothing open and the window layout forgotten; your projects are not
changed.

**Set Up and Start.** A new project is set up in four steps: your project, your material, what you
want to do, and Ready. The goals read in order — transcribe, search, translate, then the knowledge
graph with entities and statements under it — and the script is proposed from the language. Ready
shows the plan, what will not run and why, and what to download first; a step can be taken out and
put back. Start then runs everything: pages are sorted (blank, typed, handwritten) and each is read
by a reader for its kind, faded pages are prepared first, diaries split into dated entries, names
and dates are found, and then Find the Documents organises the pages. Every project has a Sources
folder, where new material lands.

**The Project menu and running on a folder.** Set Up…, Start and each stage's commands are in one
Project menu. Right-click a folder to Find the Documents in it or to Run the Recipe on This Folder…
alone. A large project — hundreds of folders of a few hundred pages each — is worked through a
folder at a time (at most 500 pages), every step finishing a folder before the next begins, so the
first volume is readable early; Activity says "3 of 800 folders done", and a run that stops picks
up where it left off without redoing anything.

**Find the Documents.** It proposes where each document starts and ends, what kind it is, and which
documents belong to one case, with its reasons. A folder's Inspector lists the proposals to Accept,
Reject or Accept All above a level you choose; one Undo restores the folder. It now runs after names
and dates are found, so the people named group documents into cases and dates put them in order; a
judge or notary who signs most of a folder links nothing. It records who decided each document and
who chose each kind, refuses a proposal a later run replaced or whose pages you have regrouped since,
and accepts nothing by itself until it has been checked against a box a person sorted.

**Models.** Download works from Set Up, Settings and the Inspector through one path, and shows as an
Activity job with its progress. Choose a model… opens the model finder for that step, with installed
and downloadable models, their size, licence and where they run. Text steps use the MLX or Ollama
models already on this Mac; a model elsewhere is used only when it is free and you agree. A YOLO
layout model can find a page's regions as a recipe step, and can be fine-tuned on this Mac on the
regions you corrected; a Kraken reader trains here on the same schedule as on Hugging Face. The
search models you already have now show as installed.

**Activity.** A Start / Stop button in the main toolbar and the Activity window: Start runs waiting
work even while you use the Mac or it is on battery, Stop pauses everything, and pressing again goes
back to automatic. Work held for battery or use starts by itself when the hold clears; when memory is
short, heavy work runs one job at a time. A waiting row says what it really waits for.

**The archive.** Names, statements, quotations and diary entries sit on the line and reading they
came from; a correction to a line shows in the entry without re-running. Attributes and dates say
whether a person or a run set them, and a run never overwrites a person. Correct a name or a
statement from its mark in the Inspector. Exports carry dates, attributes, readings and mentions.
Agents can do all of this through MCP.

**Editing, importing and reading** (from the 2026.09.29 build). Segments are drawn as their shapes
and edited the way Preview does: a Shape tool, Reshape, eight resize handles, and a Segment menu with
Delete, Join, Split, Direction and Language. Files dropped together import as one set, so an image
pairs with its PAGE, ALTO, hOCR, TEI, .box or .txt file. The Reader shows one line per manuscript line
in its own direction, and scripts macOS lacks draw with bundled fonts.

**Fixed.** PDFs no longer bring up "libpdfium.dylib Not Opened". A redo that the project has moved
past is refused in words. Pairing a second Mac works again, over Tailscale and on a signed build
(from the 2026.09.26 build). Recordings are left out of steps that read page images, and M4A audio
transcribes in the app.

## 2026.09.29

- Launch: Fichero is usable in about half the time it took, and the engine starts while the window is still opening.
- Editing pages: draw, reshape and resize segments the way Preview does, with a Segment menu and a pass you can delete.
- Import: files dropped together pair with their layout files, as a folder does; Tesseract .box and plain-text transcriptions import.
- Reading: one line per manuscript line in its own direction, and fonts for scripts macOS lacks.

**Launch is about twice as fast.** On a Mac with five libraries open, the first library is usable
at about five and a half seconds and all of them at about seven, where it took ten or more. The
engine now starts before the window is drawn rather than after it; the first library loads the
moment the engine answers, without waiting for other housekeeping; the other libraries load
together rather than one after another; and work that can wait (warming the workflow tools, the
search index) waits until the libraries are open. Opening a library no longer visits every entity
in it, which made a large knowledge graph slow to open.

**Editing a page.** Segments are drawn as their shapes. The Shape tool draws a polygon or a
baseline, Reshape moves, adds and removes points, and a selected segment resizes by eight handles
as in Preview. A Segment menu in the menu bar holds Delete, Join, Split, Direction and Language.
The Inspector's Making section can delete a pass, and asks first if it is the pass you are working
in. Every one of these can be undone.

**Importing.** Files dropped together are imported as one set, so an image and its PAGE, ALTO,
hOCR, TEI, .box or .txt file pair exactly as they do when their folder is dropped. A Tesseract
.box becomes character segments, and a .txt beside its image becomes its transcription.

**Reading.** The Reader shows one line per manuscript line, each in its own direction, and
highlights find their text across line breaks. Medieval abbreviations (MUFI), Syriac, Mongolian,
Coptic and Cherokee draw with bundled fonts instead of boxes.

## 2026.09.26

- Connections: pairing a second Mac works again, over Tailscale and on a signed build.

**Pairing a second Mac works again.** Two separate faults were stopping it, and each one hid
the other.

A shipped build could not save the key it had just been given. The keychain item asked for a
protection class that, on a Mac, sends it to a keychain only entitled apps may write — an
entitlement development builds have and released ones do not. So pairing appeared to succeed on
the Mac sharing the library while the joining Mac quietly stored nothing, and every request
afterwards arrived unauthenticated. The key now goes to the login keychain where it belongs, and
if a keychain ever does refuse, the message says what it actually said rather than a bare number.

Connecting over Tailscale was refused outright. The invitation carried a fingerprint of the
sharing Mac's own certificate, but a Tailscale address answers with Tailscale's certificate — so
the joining Mac checked a fingerprint against the wrong certificate and, quite correctly, refused
to connect. An invitation for such an address no longer claims a certificate the Mac does not
hold, and a Mac receiving one ignores a claim an older build may still send. An ordinary address
still requires its fingerprint, and an invitation without one is still refused.

## 2026.09.20

- Knowledge: click a sentence to see its source; Entities and Claims panes work as master and detail; a folder shows the people in its subfolders.
- Panes: each Library pane shows the kind its own chip says.
- Models: one picker in the workflow bar, with your role defaults alongside named models.
- Segmentation: Kraken works on a PDF page, and its boxes appear when the run finishes.

**Clicking a sentence takes you to its source.** Click a sentence in an entity's biography and
the claim editor opens with the source highlighted, in one step — the Inspector stays on the
entity instead of losing focus. Clicking a claim shows its source in both the Reader and Preview
without losing your place.

**Search finds a page before it's fully processed.** A page you'd just imported, not yet added
to the search index, used to vanish from results the moment any other page matched the same
word — even while the Inspector was showing you that exact text. Search now finds it.

**Editing a statement, right from its sentence.** You can edit a statement directly from where
it appears — the change saves the same way every other edit does, updates in place, and lets you
set a date and pick who it's about. Changing who a statement is about also updates the name and
the sentence together.

**Entities and claims read more honestly.** A biography now states each claim's own subject —
never borrowing the page's name, never falling back to a vague "they." A folder that holds only
subfolders now shows its full list of people, matching what the Inspector already showed for it.
Deleting or merging an entity now cleans up every field a claim carries about it, not just the
obvious one. A source written in a language Fichero has no model for is now told apart from one
it does — it no longer gets silently read with the wrong grammar.

**A Library pane now shows what its own label says.** Set a pane to Claims and it shows Claims,
not whatever the sidebar last had selected — choosing a specific kind for a pane sticks, the same
way choosing any other kind does.

**Entities and Claims panes work together.** Select an entity in one pane and a Claims pane
narrows to that entity's claims, under a header naming who it's about — a pane-local "Show All"
returns to the folder's full list.

**Provenance.** Every claim now says truthfully whether a person, the app itself, or an AI made
it — a machine-written claim can no longer default to looking human-made.

**Selecting a workflow from the Library.** Clicking a workflow's row in the Library now opens
its editor in place, the same as picking it from the sidebar.

**The Knowledge Graph sidebar mode has retired.** Entities and Claims now live as Library
tables; the SPARQL console has its own window.

**One model picker everywhere.** The workflow bar's model control now matches the picker used
elsewhere in the app, and it offers your role defaults ("small," "large," "vision small," and so
on) alongside named models — pick a role and it always follows whatever you've set as current.

**Kraken segmentation.** Kraken can now segment a single page of a PDF, matching what Apple
Vision could already do. A finished workflow run now tells the app what it saved, so a
segmentation overlay can appear on its own instead of waiting for a click.

**Also in this build (build 11).**

- **Kraken comes with the app.** Kraken segmentation is now installed inside Fichero, so there
  is nothing to download before a run. If your Mac is short of memory, Kraken says so plainly and
  waits for you, rather than risking a crash.
- **Faster knowledge.** Opening an entity no longer reads the whole library first: a large
  library that took seconds now answers at once.
- **Activity.** The Activity window and its toolbar popover show the same list of runs, and
  finished runs can be deleted.
- **Safer upgrades.** When an update changes a library's database, each change now completes
  fully or not at all, and a failure is reported instead of passing silently. The old command
  that erased a library's whole knowledge graph in one step has been removed.
- **Panes.** Dragging a divider now resizes only the panes on either side of it, a split no
  longer leaves an empty band, and the bottom Library strip can be resized.
- **Fewer repeated loads.** Clicking an item in another library, or turning to the next page,
  no longer asks for the same data several times over.

**Known issues in this build.** A second Library pane can show a different kind of item than
its label says. Splitting a pane can leave its two halves unequal. The Claims list can appear
empty at the top folder of a library that has claims. Some entity biographies put a date where
the person should be. These are being worked on.

## 2026.09.18

- Workspaces: one pane model, persisted across relaunch; stable divider positions; Split from the menu.
- Menus: shortcut collisions fixed; real Redo; Zoom to Fit is ⌘9.
- AI selector: consistent rows everywhere; a failed model fetch never changes your selection.
- Launch: roughly 10 seconds faster to ready on the development machine.

**It opens, and the panes behave.** A crash on launch is fixed: a window could die before it drew
anything. Workspaces settled into **five** layouts on **⌘⌥1–5** — Read (your table over the reader,
the page beside it), Browse, Transcribe, Transcribe · Tall, and Compare. *(Yesterday's note promised
six on ⌘⌥1–6; Catalogue and Claims were dropped — browsing claims is a way of filtering your library,
not a layout.)*

Panes now do what you'd expect. Split one and close half of it, and only that half closes. Drag the
dividers to resize. In Transcribe and Compare the strip of pages along the bottom is a **narrow film
strip** instead of eating a third of the window. The icon at the left of a pane's header changes what
that pane shows, so you can turn a reader into a page view without rebuilding your layout. Headers
are quieter too — the hairline under them is gone, so every pane reads like the page view did.

**Marks land where you put them.** Highlights, bounding boxes and transcribed words no longer drift
on pages you had flipped or auto-cropped — Fichero was drawing them against the original pixels.

**Choosing a model takes one step.** Settings, chat and workflow nodes all use the same picker now:
one list, with the model's family, price and whether it can read images — no more choosing a provider
and then hunting through a second menu.

**Finding things.** ⌘F searches your library; ⌘⌥F finds inside the page you're reading; full-screen
reading moved to ⌃⌘F. New Folder and Import now sit in the File menu. Holding ⌥ with a keyboard
shortcut no longer summons the loupe by mistake.

**Workflow nodes.** Applying a model from Compare now updates the node instead of looking like it did
nothing; nodes using a capability like *large* or *vision* show that on the canvas instead of a blank
line; the entity-extraction node gained its prompt box; and simply opening a node no longer quietly
rewrites its settings.

## 2026.09.16

**Workspaces you can trust.** Switching workspaces no longer crashes — the ⌘⌥1–6 shortcuts move
between six redesigned layouts (a Mail-style default: your library table with the reader below and
the page beside it; icon-browsing; transcription; side-by-side compare; and an inspector layout for
related files). Menus are reorganized too: the View menu is tidied into submenus, and new **Read**
and **Knowledge** menus gather the reading and knowledge commands.

## 2026.09.15

**Workspaces, one system.** The window's layouts are now a single, coherent set of six
workspaces — Read, Browse, Transcribe, Compare, Catalogue, and Claims — each a real two-dimensional
arrangement of panes, and each switchable from the keyboard with ⌘⌥1 through ⌘⌥6 (or the Workspaces
menu). The old, overlapping "show/hide" presets are gone; there's one way to arrange the window now.

**The Compare workspace no longer freezes.** Opening two documents side by side used to spin the
beachball; that whole class of multi-pane hang is fixed, and closing a pane now closes just that
pane instead of the whole column.

Under the hood this release adds a suite of tests that *apply* each workspace and check the app stays
responsive — so this kind of freeze gets caught automatically from now on, rather than in use.

## 2026.09.08

Two builds in one day. An earlier rebuild fixed a packaging regression —
shipped builds had been carrying Xcode's debug layout (a 296MB debug
library, unoptimized code); the app is now compiled with real
optimizations, dramatically smaller and faster. Then a full night of live
testing turned up a punch-list, every item root-caused and fixed.

**The reader opens the page you picked.** Clicking a search result — or
any page — now scrolls the reader to that exact page and lands find on
it, every match highlighted and counted. Manifest-imported image pages
(which carry no page number of their own) used to strand the reader on the
folder's first page; it now finds the page by its own identity.

**Everything busy shows in Activity.** Embedding, importing, and Kraken
segmentation now appear in both the toolbar Activity popover and the full
Activity viewer, with progress, live CPU%, and — when something fails — a
clear Failed state naming the cause. A job that didn't take is obvious
instead of silently missing.

**The machine stays yours while it works.** Bulk embedding no longer pegs
the CPU: it runs background-nice on spare cores and yields to whatever
you're doing. Folder clicks that took 34 seconds during a big import are
back to a fraction of a second, and embedding resumes exactly where it
left off after a quit.

**Workflows run on what you meant.** "This folder" runs on the folder
itself, not silently on every file inside it; you can stop a running
chain; and the bar spells out folder-versus-children scope. A second
spaCy pass started while one is running now waits its turn instead of
failing.

**Selection stays visible.** An active selection is no longer hidden in
the status island by continuous background work — that work has its own
Activity indicator, so the island shows what you have selected.

**Image navigation is smoother.** Descending into a folder no longer
flashes an empty frame, page-to-page slides are snappier, and every
rendition — including each redraw — is its own clearly-labeled row in the
rendition menu.

**Paleography.** Kraken can detect regions (baselines and boxes) and run
per-line handwriting recognition tied to those lines; a new step aligns an
existing transcript to the detected lines, and the overlay appears on its
own when detection finishes. Recognition never overwrites good transcript
text.

**Knowledge quality.** Statements are extracted a page at a time, which
removes the cross-product of subjects and objects that produced nonsense
triples; people with different surnames stay distinct; and a Merge/Dedup
pass collapses name collisions automatically.

**Library cloning (early).** The groundwork for copying a library to
another machine over the network — resumable, pull-only — ships behind
`fichero library clone`.

**About.** The "Built on" list now shows the live versions of the
open-source libraries the running engine actually loaded.

## 2026.09.05

An overnight release from a full evening of live testing — ninety-plus
commits, every fix root-caused and tested.

**Updating works now.** The in-app updater could fail at the install step
on macOS; the missing installer permissions ship in this build (install
this one manually; updates take care of themselves from here). Auto-check
and auto-download default on, and Settings ▸ General gains a Software
Update section.

**Statements got honest.** Extracted statements (who did what, where,
when) are now gated twice before they're stored: every quote must be a
real span of the page, and the grammar must actually support the subject —
a first-person verb can no longer be stamped with a bystander's name.
The garbled-text bug (`ca'f1istin`) is fixed at extraction and a repair
heals existing rows. spaCy ships built in as the free grammar layer.

**Statements lead somewhere.** Click a statement and you land on its
source page with the passage highlighted — in the reader and the preview.
Click a name and you get every source that mentions it. A statement
attested in several places shows them all, each one visitable. One chip
rule everywhere: nouns navigate, verbs edit, the sentence goes to the page.

**The reader compares properly.** Diff up to five artifacts as columns
you read across, aligned on the one you were reading. CSV files from
Excel render as tables. Artifacts group by run, newest first, labeled
"(latest)". Related documents update live and joined the reader's lenses.

**PDFs transcribe at image speed.** A PDF's pages were paying for the
whole document over and over — text extracted once per page instead of
once per document, pages uploaded as multi-megabyte PNGs instead of
JPEGs, and files still in iCloud silently stalling the run. All fixed;
an unavailable file now says exactly what's wrong and which file.

**The little things.** Pane layout survives quit and relaunch. Knowledge
surfaces read the library you're looking at (merges can no longer write
to a graph you weren't). Search tier menus show their checkmarks, and
results excerpt the sentence that matched. Word boxes the engine wasn't
sure of draw dashed; geocoded map pins draw open with their source named
— the app stopped drawing guesses as though they were measurements.

## 2026.09.04

An overnight fix release built from one evening of live testing — nearly
fifty root-caused fixes.

**Two downloads, from this release on.** **Fichero.dmg is the Public
Alpha** — the recommended build: every feature that has proven itself
(reading, search, markup, workflows, local and cloud AI models, the full
Settings surface). **Fichero-dev.dmg is the Dev build** — the kitchen sink:
all experimental surfaces on (chat, agents, spatial canvas, unfinished
tools), sharp edges included. When alpha features prove out they graduate
to beta; until then, Alpha is the public face. Both builds update
themselves on their own channel.

**Search finds, and shows you why:**
- Fixed: Clicking a search result now opens the reader ON the matched
  passage, highlighted — and the reader stays on the result instead of
  snapping back to the containing folder's first page.
- Fixed: Result badges say what really matched (entity, claim, text) —
  "graph" only appears when the knowledge-graph leg actually ran.
- Fixed: The search scope chip names the library you are actually in.
- New: Search options are also on the toolbar's magnifying glass.

**Markup follows your hand:**
- Fixed: Marquee, word-select, and annotate land exactly under the
  pointer — the drift that grew toward the corner was a hidden scale
  error between the scroll view and its clip view.
- Fixed: Regions you drew and saved can no longer be buried by a later
  machine pass — human-curated geometry now outranks every machine run.
- Fixed: Annotations remember which image variant they were drawn on.
- Fixed: The inspector's edit-steps list shows the steps (two separate
  editor models could not see each other's work).
- New: Original ↔ edited flips with the same up/down swipe as any
  rendition, and edited pages open showing their edited face.
- Fixed: Thumbnails refresh immediately after an edit.

**PDFs behave like documents:**
- Fixed: Image editing on a PDF page works at all (every edit used to
  fail with "source file not available").
- Fixed: Text boxes on PDF pages are no longer sideways — and no longer
  one page's boxes painted over every page.
- Fixed: A big PDF import shows real per-page progress ("pages", counted
  as pages) instead of sitting at 0% — and an import that cannot read
  its source says so loudly instead of hanging silently.

**Workflows that work:**
- Changed: Catalogue is now literally the chain of its six numbered
  stages — and stage 3 finally writes date claims, so timelines fill.
- Fixed: Translation works — four independent causes down, including a
  crash that killed every "Translate the Reviewed Transcription" run.
- Changed: One Extract family — Extract Data folded in, Extract Table
  and Extract Geo moved home.
- Fixed: Recombine Segments saves its result into the library instead of
  a temp folder the cleaner sweeps.
- Fixed: A step that uses no model no longer claims one in the workflow
  bar's sentence.
- New: The artifact picker names each artifact by its model and time,
  and any artifact row offers "Run Workflow on This".
- Fixed: Table extraction can answer "no table" — it no longer invents a
  table out of the ruler lying in the scan margin.
- New: Clean Up Text has a real programmatic mode — dehyphenation,
  paragraph reflow, page-header stripping — no AI required.

**Local AI, actually local:**
- Fixed: On-device OCR models work — vision models were being served by
  a text-only server that rejected every image.
- New: Whisper audio transcription runs in the managed MLX runtime; the
  download buttons that could never work now work (or say why not).
- Fixed: Downloaded models appear in the model pickers.
- Fixed: The model picker no longer shows an eternal "Loading models…" —
  loading, failed, and empty are three different, honest states.
- New: The model catalog states each model's real size, memory floor,
  and whether it has been verified on this app's own tasks.

**Honest accounting:**
- New: Every run records what it actually spent — provider-reported
  tokens, priced per model — shown beside its duration in Activity.
  On-device runs say "Free"; unknown models say "Unpriced", never $0.00.
- New: Export what you are reading as Markdown or Word, from the File
  menu or the reader itself.
- Fixed: Whole-library exports no longer silently drop entities and
  claims that have no source document.
- New: DeepL is configured in Settings → Providers like every other
  provider (the env variable remains as a fallback).
- Fixed: The About box's license link says AGPL-3.0, like the license.
- New: Help → Fichero User Manual.

## 2026.09.03

**First public build.** Versioning starts fresh: the version is the date,
the build is a plain counter — this is 2026.09.03 (1).

**Reading and markup:**
- New: The Select tool is on from the first click — click, ⇧-click, or drag
  a band to select regions; drag a selected region to move it; double-click
  a drawn selection to name and save it.
- Bug: Regions you draw no longer vanish after saving.
- Bug: Selecting regions in the artifacts browser now highlights them on
  the page.
- New: ▲▼ rendition stepping sits by the breadcrumb; swipe up/down still
  flips renditions.
- Bug: Word-box labels never truncate with "…" — they fit their box.
- New: Show/hide word boxes per pane, so a split can compare marked and
  clean views of the same page.
- Loupe: parks where you leave it; ⌥-move or ⌥-click moves it; scroll over
  it zooms it.

**Library:**
- Bug: ⌘A selects all in every view mode, including lists.
- Bug: List scrolling is smooth in both directions; clicking a row no
  longer stalls or jumps the view.
- New: Choose what rows show (status, date, and 2/4/6 lines of text) from
  the metadata menu. Your metadata choices reset once with this build (the
  new defaults apply); set them again from the same menu.

**Search:**
- Bug: Searching again actually refreshes the results.
- New: Result rows show the matched text with your terms highlighted;
  swiping left/right in results steps through the results themselves.
- New: Search scope reads as the breadcrumb — whole library or the folder
  you're in.

**Workflows and AI:**
- Bug: A generative step never lands on Apple Vision by mistake.
- New: When comparing models, a failed model says why — the others keep
  going.
- New: Workspaces restore what was open, including the markup and workflow
  bars, with icons in the menu.

**Image editing:**
- Bug: Background-removed images show a white ground everywhere —
  thumbnails included — instead of black.
- Bug: Thumbnails refresh immediately after edits like rotate.
- New: Edit steps can be re-opened and adjusted in place, Lightroom-style;
  Copy Edits / Paste Edits applies one image's recipe to others.

## 2026.08.27

**Sharing, CLI, and MCP:**
- New: The Sharing toggle now serves the `fichero` command-line tool and MCP
  clients from the running app — no separate engine to start. The toggle's
  description names all three.
- Bug: Turning Sharing on no longer shows "HTTP 400: Unexpected response";
  the pairing QR appears reliably.
- Bug: Sharing to another device on your network (the QR's `.local` address)
  now actually listens on the network — pairing from iPhone/iPad reaches the
  Mac instead of "Could not connect to the server."

**Stability:**
- Bug: A crash in the stall diagnostics (debug tooling) at first stall is
  fixed.
- Bug: Rendition downloads no longer fail with a server error in the
  sandboxed app.

**Library:**
- Bug: Names with numbers sort naturally — "page2" before "page10" — in the
  library, bookmarks, and exports.

**iPhone and iPad:**
- This build restores iPhone/iPad TestFlight (three build errors fixed) and
  adds left/right stepping within a multi-item selection.

## 2026.08.26

**Library:**
- Bug: For New Libraries the save dialog remembers your last folder.
- Bug: Creating a library in a synced location (iCloud Drive, Dropbox, Google Drive, Box)
  warns first — a live database that is being synced is a bad idea.
- Bug: Open Recent in File Menu works: closed libraries stay in the menu.
- Bug: Ghost  "Untitled" entries and duplicate rows in the sidebar are gone.
- Bug: a brand-new library can run workflows immediately — no relaunch.

**Workflows:**
- Bug: Run Workflow runs on what you selected: the long-standing bug where a
  run landed on the parent folder instead of the selected page is fixed.
- the toolbar picker now resolves its scope at the moment it opens.
- Bug: Multi-select reading: select several pages and the reader shows exactly
  those pages in the real WebKit transcript — with the pane's header,
  lens switcher and breadcrumbs intact. Mixed selections get a clean
  archival-order list.
- Bug: Split on a page works: parts are attached as child nodes with regions
  (they used to be cut, written, and silently lost).
- Bug: Transcriptions don't get the script classification at the beginning any more.
  The "[Script: …]" classification line the paleography prompts request is stored as 
  metadata, not in the content.
- Honest boxes (bbox step 4): a maintenance pass marks renditions whose
  pixels can't be matched to a recorded frame, and overlays render
  unanchored on them.
- Under the hood: the engine no longer opens duplicate connections for
  one library reached by two path spellings; library context menus gain
  New Folder / Import Files; a 12-second launch stall moved off the main
  thread; live model catalogs stay per-provider live.

## 2026.08.22

**Bounding-boxes**
- A page's alternative pixels — archival original,
contrast-enhanced, background-removed — are now first-class renditions:
imported from staging sidecars, produced by the image workflows
themselves, listed and served by the engine, and flipped in the preview
with a vertical swipe (↑/↓ keys and chevrons too). Splits made in the
app, by a workflow, or in staging all record one identical geometry, so
"undo the split" is one mechanism and a box drawn on a part means the
same thing everywhere.

**Renditions:**
- To Test: Flip a spread between original / enhanced / split with word boxes showing, and the boxes stay on the words — has NOT yet been run. Everything below is verified in isolation; that flip is the acceptance test for this program and needs a live session.
- Renditions: engine list + content routes; preview flip via vertical
  swipe/↑↓/chevrons with a slide transition; indicator names the
  rendition and marks cropped/deskewed frames.
- Image workflows persist what they make: enhance, fuzzy-clean,
  prepare, rotate, remove-background write renditions (never primary,
  provenance-stamped); split/segment create child nodes with real
  regions; a part that fails to store reaches the caller — no more
  green ticks on runs that changed nothing.
- One geometry: in-app crop/split/segment write region_in_parent with
  measured confidence, converged with staged sidecars.
- Preview: boxes exact at first fit and at zoom-out; boxes survive page
  steps; tall pages fit both axes; page steps land with the image
  ready; entry highlight is a soft wash behind the words; page arrows
  on images match PDFs; fitted images no longer bounce under
  two-finger swipes; pinch snaps to fit.

**Canvas**
- Canvas: ⌘-scroll and pinch zoom into the cursor; double-click zooms
  a card to full view and back (context menu too); ⇧⌥ rubber-band in
  3D; drag stays in the board plane with z behind ⌥; render cap
  10,000; halved edge margins; empirical scroll-sign fixes.

**Libraries**
- Bug: Access: libraries survive relaunch (pre-auth grant race fixed);
  link-mode imports ask to persist folder access; a failed original
  prompts for its folder right in the preview; File ▸ Grant Folder
  Access… for manual grants.
- Artifacts: drag to Finder/apps exports text or .txt; drop on a
  folder/library promotes to a provenance-stamped node; inspector rows
  select on the name click.
- Workflows: force-image-processing genuinely re-runs past the
  skip-if-done cache; transcription geometry survives page steps.

## 2026.08.20

### Dev build

- The speed build: a night of profiling the live library corpus (4,169
documents) and removing whole-collection costs the logs surfaced,
plus the day's live-testing fixes.

- **Browsing stays fast while the engine works.** Folder listings read the
last-committed snapshot instead of queueing behind an import's embedding
transactions (worst case measured: 12 seconds); each row hydrates once,
without its full page text, through a memoized field plan; vector writes
no longer block database reads; and a new index backs every parent-folder
lookup. Listing routes run off the event loop, so concurrent requests
stop serializing.

- **Thumbnails land as they're made.** The derivative queue renders a
folder's thumbnails before starting its slower text embeddings, announces
each image the moment it exists, and reports its progress in the toolbar
island ("Processing imported pages — 42%") instead of claiming Ready.
Quitting mid-import is safe: interrupted work resumes on the next launch.
The thumbnail endpoint serves interactive requests instantly and sheds
import-storm misses to the queue (previously: 15,565 calls averaging
784ms, worst 60 seconds).

- **One request where there were a thousand.** The change-stream patch
flush, workflow-completion refresh, and search resolution now fetch
documents in one batched call each; a live session had issued 1,001
sequential single-document requests.

- **Search results are nodes.** Every hit — document, person, place, claim,
artifact — resolves into the library grid as a clickable node that
preview, reader, inspector, workflows, and Select All all agree on. The
reader follows result clicks and scrolls to the page; clicking a page in
the reader selects its result row.

- **Canvas input works like it should.** Two-finger scroll pans both
canvases (the old overlay never received scroll events), arrow
keys nudge the camera, ⌘A selects every node, and page thumbnails load
from the library you're in — a wrong-library lookup had silently failed
all 1,500 texture loads in a session. The render cap rises to 1,500.

- **The reader scrolls like Safari.** Off-screen pages skip layout and
paint entirely, page positions are measured once instead of per scroll
frame, and hidden panels (graph, timeline, map) render only when opened —
crossing a page boundary used to re-run a force-directed graph layout for
a panel that wasn't visible.

- **Corrections from live testing.** Default workflows appear in every
library again (a legacy flag heal); grouped items stack in place instead
of vanishing to the library root; deleting a corpus can no longer be
raced by its own background embeds resurrecting pages; a stale bookmark
that resolves into the Trash is dropped rather than followed (a library
reference had silently moved to iCloud's Trash); the preview background
follows dark mode; dataset views remember sort and text depth; dataset
cards and sheet rows gain Run Workflow and exclusion menus.

## 2026.08.17

**Drop a corpus, get a corpus.** Dragging a staged folder with a
`manifest.jsonl` into a library imports everything it describes — pages,
transcripts as each page's text, deduped entities, renditions — with real
progress counts, thumbnails, and the corpus landing under the folder you
dropped it on. Re-dropping an already-imported corpus repairs it instead
of silently doing nothing. All 29 diary volumes are staged and ready.

**Sidecars carry their own facts.** A `x.jpg.transcript.txt` beside an
image becomes its text on any plain folder drop; an `.iffy.json` stating
`original_date` dates the document on arrival — no Extract Dates run
needed for corpora that already know their dates.

**One selection, four views.** Clicking a row in the Sheet (né Grid), a
day in the Calendar, an entry in the Timeline or Cards routes preview to
the source page with its bounding box, reader to the text, and the
inspector to the entry itself — not its parent. Arrow keys walk the
chronology; ⇧ extends; the status line says "1 of 160 dates selected —
January 14, 1918" instead of counting a list you aren't looking at.

**The calendar is the display.** Day cells grow with the window and carry
the day's words; the below-the-grid list is gone. The Sheet ships Date
first, Text second, Name hidden — with native column show/hide and drag
reordering, and multi-line text on demand.

**Diary extraction honesty.** Entry spans survive line breaks (far more
entries get boxes), printed date headings are stripped structurally for
old and new data alike, and the prompt now forbids moving one day's
writing under another day's heading.

## 2026.08.15

A folder of scanned diary pages now turns into data
you can  read: run Diary Entries on a page and each day becomes its
own node, dated, carrying the text and the exact region of the scan it came
from.

**The Data view modes land.** Grid (a spreadsheet with in-place cell
editing), Cards, Timeline, Calendar, and Map are each a top-level view mode
over whatever the selected folder contains. Clicking the folder shows the
whole folder's data, recursively; clicking a single page scopes to that
page, and selecting an extracted entry shows the dataset it belongs to
instead of a blank pane.

**An entry always points home.** Every extracted row carries its source
reference: selecting a diary entry previews the ORIGINAL page image with
that entry's bounding box highlighted, while the reader shows the entry's
text — where it came from and what it says, side by side. "Show Source
Page" does the same from any renderer's context menu.

**Filters that are facts, not text.** The data views get their own facet
strip: All/Dated/Undated, and a Type facet when a folder mixes document
types. Filters follow you between cards, timeline, and calendar, and a
filtered-to-nothing pane says so and names the way back.

**Entries pop in live.** While a workflow runs over a folder, new entries
and transcripts appear in the data views as they land, instead of waiting
for you to click away and back.

**Workflow runs state their scope before they start.** A right-click run
that reaches beyond the clicked row — a folder's descendants, or a live
multi-selection — now says "Runs on N documents" in the menu itself, and
records why it was that wide. A one-file run stays a one-file run.

**Honesty fixes from live testing.** Finished runs read "Finished," not
"Stopped." Reopened runs keep their console and progress. Text you edited
by hand outranks machine OCR when a workflow re-reads a page. Diary entry
bodies stop repeating the date their title already states. Deleting a
folder names the folder and counts its children first.

## 2026.08.06

### Dev build

A day of live testing turned into a day of fixes. The theme, over and over,
was the app knowing exactly what went wrong and then saying something else.

**Libraries you create now work.** Creating a library outside the app's own
container produced "No Access — Library path is not in an allowed location"
for a folder you had just picked in a save panel. The engine runs sandboxed,
so its idea of your home folder is the app container, and no real location
could ever be served. Fixed at both ends: the grant handoff no longer depends
on a build flag that had stopped tracking whether the process is sandboxed,
and creating a library now mints the access that only opening one used to.

**Imports stop lying about failing.** A 50-page scan took 61 seconds and the
client gave up at 60, so a successful import was reported as "All 1 import(s)
failed" while the document sat in the library with all its pages. Ingest now
gets a deadline that scales with the document. The failure alert also shows
the per-file reasons it had been assembling and discarding, and the progress
label no longer claims to be "preparing" an import it finished a minute ago.

**PDFs get their text back.** The PDF text extractor downloaded a library at
runtime, which macOS quarantines and Gatekeeper then refuses to load — so
PDFs imported as page images with no searchable text, on every machine. It now
ships inside the app, signed with it.

**Transcription keeps the whole page.** Workflows that magnify a page into
strips transcribed every strip and then overwrote each with the next, keeping
only the last. Every piece is now kept and joined in order. The paleography
ensemble's steps also say what they do instead of showing internal ids.

**Errors say why.** A permission failure reports the reason the engine gave
rather than a guess. Startup tells apart "nothing is listening", "the engine
crashed", "another engine has the socket" and "your credentials were
rejected" — four situations with four different remedies that used to share
one message. An API key that cannot be read is no longer reported as absent.
Drag-and-drop outcomes survive in the log where they can be read back, and
the engine log is no longer erased by the restart that follows a crash.

**Windows recover.** Closing the last library left no way to open a window;
File-menu commands now work with no window open. Models & Providers shows the
provider list again after a layout bug collapsed it to nothing.

## 2026.08.04

**Libraries & Access**

- A library you create is one the engine can actually read. The sandboxed engine's
  `Path.home()` is the app container, so every home-derived allowed root pointed
  inside the container and no library outside it could be served. Two defects, both
  required: the bookmark handoff was gated on a build flag that stopped tracking
  whether the process is sandboxed, and the *create* path never minted a bookmark
  at all (only *open* did).
- A refused library now says what is wrong and where, instead of failing to load
  silently. A 403 reports the engine's own reason rather than a guess.

**Import**

- A 61-second import is no longer reported as a failure. File ingest rides a
  deadline that scales with the document instead of the 60-second bound meant for
  quick requests; the same applies to starting a workflow run.
- The failure alert shows the per-file reasons it was already assembling, and the
  progress label stops claiming a phase the app cannot observe.
- pdfium ships inside the bundle, signed with the app, instead of being fetched at
  runtime into a quarantined temp copy Gatekeeper refuses to load — which left
  every PDF imported as images with no searchable text.

**Workflows**

- A tiled page keeps every strip, in order. Tiling paired all N strips with one
  document and each transcription overwrote the last, so a ten-strip page kept
  only the tenth. Joined once, ordered by file index, after the concurrent
  fan-out completes.
- The paleography ensemble's steps say what they do instead of showing graph ids.

**Windows & Diagnostics**

- File-menu commands work with no window open, so ⌘N can recover from zero windows.
- Models & Providers shows the provider list again (a layout collapse hid it).
- An unreadable API key is no longer reported as an absent one.
- Engine startup distinguishes "nothing listening", "our child died", "another
  engine holds the socket" and "the engine rejected our token" instead of
  reporting one message for all four.
- `engine.log` appends, so a crash's evidence survives the restart that follows it.
- Sidebar drop outcomes persist in the log; readiness polling stopped flooding it.

**Transport & Data Loading**

- Add a pluggable `ClientTransport` seam for the engine connection: macOS local
  builds dial the embedded engine over a Unix domain socket (UDS), iOS/iPad and
  remote/sharing use HTTPS, and an experimental in-process ASGI transport
  (PythonKit) can run the engine inside the app on Dev/DMG builds
  ([#4037](https://github.com/dtubb/fichero/issues/4037)).
- Route all image, media, and WebKit storage loading through the transport via a
  `fichero-res://` scheme (`URLProtocol` + `WKURLSchemeHandler` +
  `AVAssetResourceLoaderDelegate`), so assets load identically over UDS,
  in-memory, and HTTPS — no component builds a raw `127.0.0.1:8765` URL.
- Route the engine readiness probe through the transport, so launch reaches
  "ready" over any transport rather than a hard-coded TCP probe.
- Grant loopback-owner auth to UDS and in-process connections via an ASGI
  `scope["fichero.transport"]` marker; fixes authenticated requests returning
  401 over UDS.
- Shorten the UDS socket path to fit the AF_UNIX `sun_path` limit inside the App
  Store sandbox container.

**Notes**

- The in-memory / PythonKit transport is a Dev/DMG experiment only — signed App
  Store builds cannot disable library validation, which loading an external
  `libpython` requires.
- A launch-time import-deferral optimization was shelved pending investigation
  of an async-test hang it exposed.

## 2026.08.02

### Dev build

The overnight build: 122 commits on top of the morning's 2026.07.29
release — the workflow-trust overhaul, the iPhone launch fix, and a
night-long bug sweep. Internal TestFlight + DMG dev prerelease from
green `integration` (1,990 XCTests + 1,927 Swift Testing + 8,500+
Python tests, 0 failures).

### Workflows you can trust

**Every run tells you what it did.** Artifacts now record which run and
step produced them; the artifact browser groups results by run in
pipeline order with "Produced by → View Run" navigation; and a new
Trace tab on every run shows the executed graph — each node colored by
what happened, with the provider and model used, timings, and
per-step outputs one click away.

**Results land where you're looking.** Transcriptions appear in the
content pane the moment a workflow writes them — no reselecting, from
any window, even runs launched from the CLI.

**Honest lifecycle.** Cancel stops multi-file steps within one file;
paused runs can be resumed, cancelled, or deleted; failed runs release
their documents instead of spinning forever; Cancelled shows as
Cancelled; and Pause/Resume/Stop buttons visibly do what they say.

**A node editor that explains itself.** Ports and connection types are
finally visible with distinct parallel edges, fan-out badges reflect
real behavior, execution order is numbered on the canvas, a Tidy
command lays the graph out, drops land under the cursor, and the
palette only offers tools that run. Zoom nodes show a live
tile-grid preview.

**Works out of the box.** A fresh install with no API keys runs every
default workflow on-device; a workflow that needs a missing key says so
before running, naming the provider. Default presets cleaned up
(internal components hidden from Run menus, explicit routing, real
source nodes).

### Fixed

**iPhone launches again.** The iOS TestFlight build crashed instantly at
launch: the shell's fully composed view type overflowed the iPhone's 1MB
main-thread stack during type-metadata instantiation (macOS's 8MB stack
absorbed the identical code). Bounded type-erasures at the compact layout's
chokepoints fix it (#4331).

**Edits can no longer vanish.** A rejected page-content save silently marked
the buffer clean, so the next refresh replaced your edit with stale content.
Saves are now transactional: a failure keeps the buffer dirty, shows an
inline error, and retries — and write conflicts with a running workflow
resolve with retries server-side instead of surfacing as an unexplained
error (#4285, #4286).

**Table sorting can't crash.** Sorting by Name crashed the app when the
persisted sort field had no matching table column; sort state now only emits
column-backed descriptors (#4282).

**Sidebar behaves.** Chevron prefetch restored (#4294), selection survives
tree rebuilds (#4297), drop-hover highlights only the target row instead of
washing the whole subtree (#4229), folders dropped at the library root import
at the root instead of vanishing into Inbox (#4274), and per-row progress
spinners reflect actual running work regardless of selection (#4295).

**Workflows tell the truth.** Single-page runs no longer widen to the whole
PDF (#4298); runs where every file failed record as failed with the real
error instead of a green checkmark (#4283); newly added AI providers appear
in the Run Workflow menu immediately, from any window or device (#4276); and
a connection error in the status island clears itself once the server is
reachable again (#4296).

### New

**iPhone essentials.** Tapping a document on iPhone opens the reader again
(#2666), first-run setup skips the Mac-only steps (#2807), and list rows get
native swipe-to-delete (#2501).

**Recognized-text boxes.** Every OCR/transcription pass now stores the text's
bounding geometry, and the reader gains a Text Boxes overlay showing exactly
where each recognized line sits on the page (#4309).

**Convert to Markdown, HTML, and SVG.** New AI conversion workflows render a
page into portable formats, viewable in place — flip a page between its image
and its generated rendition in the reader (#4329).

**Chat with your library.** The research chat now answers through audited,
read-only library tools with each tool call visible and attributed, and
creating a chat works without an AI provider configured (#2067, #4308).
## 2026.07.29

### Dev build

Internal TestFlight + DMG dev prerelease cut from green `integration` — the
first release gated end-to-end by the new serialized test harness (full unit,
engine, transport-matrix, and UI-session legs all green).

**Fixed**
- Sidebar rows no longer jump after the list loads; root ordering is stable.
- Sidebar clicks are faster: the selection path uses an O(1) index instead of
  re-walking the whole tree, prefetch batches its cache writes, and disclosure
  toggles no longer trigger needless preference writes.
- Folder selection and drops show a loading/importing state immediately
  instead of a dead interval or a false "No Documents".
- Import status can no longer stick at "5/5" after an import finishes.
- Thumbnails: intermittent 500s fixed (alias sync is idempotent and atomic);
  imported images now get thumbnails via a background derivative stage instead
  of staying "Pending"; HEIC photos are supported.
- Legacy .doc files that failed with "Malformed MiniFAT" now extract via a
  fallback reader.
- iCloud placeholder files are refused loudly at import instead of importing
  as empty records.
- Ingest and serving path rules are unified — anything importable is servable.
- Canvas (2D/3D) view modes share the library selection with the list views.
- Engine startup prints a transport diagnostic naming exactly what bound
  where and what a client must set (ends the socket-path guessing game).

**App icon**
- New Icon Composer app icon.

## 2026.07.26

### Dev build

Internal TestFlight + DMG dev prerelease cut from green `integration`.

### New

**Instant launch.** The window mounts real content on the first frame:
saved libraries materialize before the scene graph builds, and nothing
waits for the engine health probe anymore — data streams in as the
engine connects (#4036). Warm first frame dropped from ~1.9s to ~1.4s,
and it shows your library shell instead of a spinner.

**Xcode-style status island.** Engine state, background activity, and
errors now live in one center toolbar island beside the title — a
message area ("Starting engine…", import progress, running workflows,
errors in red) flanked by the engine button (connection details +
Retry) and the activity button (task list). The full-window
"Connecting to backend…" takeover and the login-wall flash at launch
are gone; a broken connection is visible chrome, never a blocked app.

**Finder-grade sidebar.** The full drag grammar landed: insertion-line
drops, Option-drag copies (through the audited `document.duplicate`
deep-copy action), Finder-style aliases (badge, target resolution,
Make Alias), Duplicate parity for workflows, saved searches, and
conversations, multi-item drop feedback, count-aware Delete, and
right-arrow handing keyboard focus from a leaf row to the content
pane. Every library gets its own header row, and the pinned bottom
navigation rows are retired. Document-scoped chat is back on Mac as a
context-menu command on the document ("Add to Chat").

### Fixed

- **100% CPU at idle** — a per-frame UserDefaults write spun the
  AttributeGraph; the app idles at 0% again.
- **Default Workflows tree** — presets seed into the global library
  only, subfolder ids route correctly (no embedded slashes), legacy
  preset folders that lingered at the sidebar's top level re-home
  under the locked "Default Workflows" container on next open, the
  container's read-only lock is enforced on document actions, and
  re-seeding no longer resurrects soft-deleted workflow mirrors.
- **One path, not four** — the location breadcrumb renders only in the
  toolbar; the duplicate in-window path bars are gone and the bottom
  status bar is Finder-style (what's selected, not where it is).
- **Cycle-creating document moves are rejected** by the engine.
- Restored-selection reconcile + launch invalidation storm fixed.

### Under The Hood

The macOS verify leg is genuinely green: a MainActor-isolation crash
that killed the test host mid-run, three stale contracts hidden from
failure greps, and a sub-millisecond Date flake are fixed. New engine
tests cover the Default Workflows tree heal.

## 2026.07.24

### Dev build

Internal TestFlight + DMG dev prerelease cut from green `integration` after
fast-forwarding it into `main` via the new `scripts/merge-integration-to-main.sh`
pre-step. Not promoted to production.

> **Note:** the `v2026.07.23` tag was cut from `main@d141bc139` (the
> 2026.07.22-beta code) before the `integration` lane was merged, so its build
> did **not** contain the workflow sidebar nodes or the chat-tools agent loop.
> `2026.07.24` is the first release that ships that work.

### New

**Workflow nodes in the library sidebar.** Workflows now render as real nodes
under their folders in the library sidebar tree (#4 / #2081) — previously only
the folders showed.

**Read-only chat-tools agent loop.** A read-only agentic chat loop
(`chat_tools.py`) is wired into `/api/chat` behind the `FICHERO_CHAT_TOOLS`
flag (#3 / #1847 / #1848). The model acts as a user issuing audited MCP tools.

### Under The Hood

**Release infra.** `scripts/release-all.sh` now takes `--dev` / `--tier
<release|beta|alpha|dev>` to bake the full dev feature surface (Dev Embedded
mac config + dev `FICHERO_FEATURE_TIER` on iOS), not just stripped release
features. `scripts/merge-integration-to-main.sh` fast-forwards `integration`
into `main` and pushes as the pre-step before a release — so releases no longer
ship without the lane's work.

## 2026.07.23

### Dev build

Internal TestFlight + DMG dev prerelease cut from green `integration`. Not
promoted to production.

### Under The Hood

**Connection hygiene complete.** Every app↔engine call now routes through the
centralized `FicheroClient` transport (UDS / HTTPS-when-sharing / in-memory) —
no remaining hand-rolled `URLSession` bypasses. `EntityService` (the inspector's
"0 entities" bug), `ImageEditingService` preview, the knowledge-graph web pane,
and the workflow diagram were all migrated. The KG web pane works over UDS via a
`WKURLSchemeHandler` bridge (no new network listener), and the workflow diagram
now renders live mermaid (`mermaid.js` in a `WKWebView`) instead of a broken
JSON-as-image.

**Legible failures.** A typed `ConnectionError` classifies transport failures by
`{transport, operation, cause}` so an error names itself instead of a bare
`NSURLErrorDomain -1004`. A wrapped-cancellation fix (`Error.isCancellationError`
across ~60 sites) stops superseded inspector/store loads from mislogging as
failures.

**Fixes.** Sidebar folder-node click (workflow/search/chat folders showed
nothing) now navigates correctly.

**Engine cleanup + speed.** The 61 flat re-export shims left by the package reorg
were removed and 487 callers repointed to the restructured paths; `cryptography`
was deferred off the startup import graph (−50 modules). ModelComparison moved to
an `@Observable` store (#1863). Full engine suite green (7955 passed / 0 failed).

## 2026.07.21-beta

### Dev build

Internal TestFlight + DMG dev prerelease cut from green `main` for Daniel's
testing. Not promoted to production.

### Under The Hood

**Engine hygiene reorg landed on `main`.** The engine's top-level packages were
reorganized into `mcp/`, `security/`, `llm/`, `db/`, `models/`, and `kg/` using
identity-preserving `sys.modules` shims, so every existing import keeps
resolving. Full engine suite green (8048 passed / 0 failed). Route count held at
360 and guardrail allowlists were repointed to the new package paths.

**Transport architecture done.** A pluggable `ClientTransport` seam routes the
app↔engine connection by platform: Unix domain sockets for local Mac, HTTPS
for iOS / remote / sharing / Debug, and in-memory for the Mac Dev/DMG path.
Loopback + UDS/in-memory connections are owner-scoped with no login wall;
`AuthTokenMiddleware` recognizes `http+unix` for bootstrap tokens.

**Crash self-heal.** The embedded engine auto-restarts on an unexpected crash
with a crash-loop guard (max 5 restarts / 60 s, then `.failed`) instead of
needing a manual Retry.

**Test reliability.** Auth middleware now attaches at conftest load, before any
module can start the shared app, fixing the "Cannot add middleware" cascade in
verify-all. `library_discovery.py` (dead home-crawl) was removed; the
recents-registry is the list source.

## 2026.07.20-beta

### New

**Workflow nodes in the sidebar.** Saved workflows now appear in the library
tree. Built-in presets are grouped under a locked **Default Workflows**
hierarchy; duplicate a default to create an editable library copy.

### Improved

**Settings navigation.** The Settings detail pane now has System
Settings-style back and forward controls plus a clearer section header.

### Testing Build

This prerelease uses Fichero's development feature tier, exposing every
implemented app surface and workflow tool for testing.

### Under The Hood

Large SwiftUI files across the app shell, library, sidebar, previews,
Inspector, services, and platform bridges were split into focused extensions
without changing behavior. Source-contract tests were updated to follow the
new file boundaries.

## 2026.07.19.2

### Improved

**RealityKit canvas rendering.** The 2D Canvas and 3D Space views now use the
RealityKit renderers by default. The previous renderers remain available as a
revert path while the new interaction and visual behavior is validated.

**Clearer Settings.** Settings now uses a System Settings-style sidebar with
clearer section names, colored icons, and pairing controls grouped under
Sharing.

### Fixed

- Release builds now reconstruct the embedded Briefcase engine from current
  source every time instead of reusing a potentially stale staged bundle.
- The app, embedded engine bundle, and installed Python package now carry the
  same release version.
- Newest-first activity ordering now handles ISO 8601 timestamps both with and
  without fractional seconds.
- Switching libraries now preserves the app's configured secure network
  session, and Boolean activity metadata displays as `true`/`false` instead of
  `1`/`0`.
- Invalid action payloads now fail safely instead of crashing the app. Legacy
  decomposed library paths normalize correctly, and whitespace-only searches
  remain a local no-op instead of reaching the engine.

### Under The Hood

The Inspector, embedded-engine lifecycle service, chat views, and entity
service were split into smaller concern-focused files without changing their
behavior. The release gate also resolves the shared project Python correctly
when run from a git worktree.

## 2026.07.19

### Improved

**Faster, more reliable local startup.** Fichero now owns the embedded engine at
the app level instead of tying it to a window. Heavy AI, workflow, image, and
network imports are deferred until they are needed; TLS preparation, token
reads, and package creation no longer block the first frame; and a proven local
readiness result is reused without leaking across a host switch.

**Safer imports and library lifecycle.** Path-based imports are confined to
approved roots, Move and Link modes reach the engine intact, route-based ingest
now emits audit and change events, and completed ingest tasks are bounded. When
a library closes in the app it also closes in the engine.

**More dependable workflows, exports, and knowledge data.** Every bundled
workflow preset now passes the execution validator, including the paleography
ensemble workflow. Parent-document exports include page-child transcription,
repeated knowledge claims are stored once with a mention count, and incomplete
task results fail instead of being reported as successful.

### Fixed

- Embedded-engine shutdown now drains live-update streams instead of force
  killing the process after a timeout.
- A broken iPhone or iPad pairing can return to the QR setup screen, and a
  single transient connection blip no longer immediately opens the outage pane.
- Paired remote devices can again load their permitted libraries and live
  update streams.
- Spawned engines no longer inherit environment flags that can disable
  authentication, while app-wide authorization-library requests no longer
  carry an unrelated library header.
- Cancelled thumbnail requests are no longer logged as image failures.

### Under The Hood

The dormant Swift test target was restored and expanded, and the frontend
source tree was reorganized by app surface without changing behavior. The
release gate now covers the real macOS test plan and the current per-platform
Xcode schemes.

## 2026.07.17.2

### Improved

**Faster engine launch.** The engine now defers optional workflow, MCP, and
provider imports until they are needed, reducing the work required before the
local API becomes available.

## 2026.07.17

### Improved

**Faster embedded-engine startup.** The bundled engine ships with precompiled
Python bytecode, waits until it is ready before restoring saved libraries, and
binds before optional heavyweight work. It no longer opens every known library
or warms embeddings during local startup.

**Faster library UI.** This build removes an artifact/entity N+1 fetch, avoids
unnecessary sidebar rebuilds, moves full-image decoding off the main thread,
and improves library filtering, reader, and knowledge-graph work.

**Paleography workflows.** New zoom/image-preparation tools, ensemble
transcription, and deterministic consistency checks are available in the
workflow library.

### Fixed

- Fixed local and embedded engines incorrectly showing a sign-in wall. A
  loopback engine now treats its host as the owner and keeps library-scope
  failures scoped to that library instead of calling them authentication
  failures.
- Fixed healthy launches briefly rendering as `Backend Not Connected` and
  removed a launch-blocking move-to-Applications modal.
- Fixed sandboxed builds opening a library added after engine launch, and
  hardened App Store helper signing and embedded-engine packaging.
- Fixed workflow selection so one click opens the selected workflow in the
  node editor.

## 2026.07.13.4-beta

Inspector and startup hardening after the first notarized beta.

### Improved

**Document Inspector.** Artifact, entity, claim, citation, annotation, note, and
knowledge-graph inspector paths are more consistent. Inspector selections now
preserve focus across tab routing, entity merges, and refreshes. Artifact clicks
route into inspector detail, entity names route into library search, and the
knowledge-graph browser warns when a cap truncates results.

**Mac shell polish.** Toolbar IDs, mini-toolbar chrome, split focus, sidebar PDF
drop targeting, empty activity windows, and live-update pause behavior were
tightened for the internal Mac test build.

**Connection and launch recovery.** Startup errors are classified more clearly,
library live-update streams wait until the backend is ready, and sandbox token
sync handles the UUID container path used by signed/sandboxed app launches.

### Fixed

- Fixed several inspector regressions around artifact selection, entity merge
  refresh, lower-detail layout, outline disclosure, and source routing.
- Fixed catalogue/page-level workflow output refresh so inspector content tracks
  page-scoped workflow results.
- Fixed local pairing QR PIN lookup and kept the shared engine bound to
  loopback unless sharing is intentionally enabled.
- Repaired Swift build and guardrail drift after the inspector and feature-tier
  batches.

## 2026.07.10-beta

The first notarized build, auto-updating via Sparkle.

### New

**Local models, managed for you.** Fichero can now download, store, and run
local models itself — a supervised MLX sidecar with its own isolated runtime,
gated on hardware that can run it. No terminal, no separate server.
Apple Intelligence and Apple Vision remain fully on-device options.

**Knowledge Graph, grown up.** Claims and entities now carry attribution —
speaker, quotation kind, language, audience, genre, and the source of the
confidence score. Claims link to other claims. Everything scopes to a page, a
document, or a folder, and keeps the passage it came from. Entities
de-duplicate; conflicting types get flagged rather than silently merged.

**Document Inspector V2.** Tabbed Info / Metadata / Content / Artifacts /
Knowledge Graph, alongside a multi-pane reading layout with a PDF page view and
per-page artifacts. Content is editable in place.

**Canvas and Space.** Library contents arrange on a 2D canvas or in a 3D space,
with layouts that persist per library.

**Translation.** Translate a document into a language you choose. The
translation is stored as its own artifact, embedded so it turns up in search,
and listed by language in the reader alongside the source. The immersive reader
gains a Source / Diplomatic selector, and every machine-made representation
carries its provenance and an **AI unreviewed** badge until a person says
otherwise.

**Bibliography.** A reference panel that extracts citations from a document,
resolves their metadata from a DOI or ISBN, lets you edit it in a native form,
imports references in bulk, and exports BibTeX. Deletes are undoable.

**Search.** Results show the matched excerpt in context, not just a filename.
Typos are tolerated, and exact matches rank above semantic neighbours.

**Users and sharing.** Fichero now has real user accounts. Libraries can be
shared, access granted and revoked per folder, and every mutation is recorded
with the account that made it. Off by default — a single-user library behaves
exactly as before.

**Device pairing.** Pair your own Macs and iPads over the local network with a
QR code and per-device tokens.

**Static export.** Export a library as a browsable, offline-searchable static
site with per-entity knowledge pages.

**`fichero` command line.** A typed command surface mirroring the engine's HTTP
API — engine lifecycle, library management, import, and a persisted registry of
known libraries.

**Primary Language setting**, and NFC path normalization so accented filenames
round-trip correctly between Finder, the database, and disk.

### Improved

**Chat** has a cleaner header, conversation-scoped attachments, and a compact
layout for iPhone and iPad.

**Cancellation.** Workflows can be cancelled mid-run, and workflow execution
moved off the main event loop — a slow node no longer freezes the engine.

**Multilingual catalogue reliability.** When Apple Intelligence refuses a
locale or trips a safety filter, the run falls back to your configured cloud
model instead of returning an empty catalogue.

**Undo** reaches the surfaces that promised it: documents, images, knowledge
graph and artifacts, claim links, annotations, classifications, snapshots,
bookmarks. Every audited action is recorded centrally, so ⌘Z works across the
app rather than in a handful of places — and when an undo fails it says so
instead of quietly doing nothing.

**Reading layouts.** Multi-page PDFs can be read one page at a time or several
up, with a layout picker in the reader.

**Knowledge graph housekeeping.** A possible-duplicates surface merges entities
in one click, with a picker for which record survives. Repeated claims from
different sources fold into a single canonical row.

**Errors say what happened.** Service, research, and per-library history
failures now surface the real message instead of a generic Cocoa error, and the
engine re-probes with backoff to recover a healthy connection rather than
failing the launch outright.

### Security

**Per-launch API token.** The engine binds loopback-only (`127.0.0.1`) and
requires a startup-generated bearer token
(`~/Library/Application Support/Fichero/.api-key`, mode `0600`). Fichero is not
reachable from the internet or your local network; the token closes the
remaining gap of other apps running as you on the same Mac.

**Audited writes.** Every backend mutation routes through one audited action
layer that records what changed and which account changed it.

**Path confinement.** A lexical `..` traversal in the library path allowlist is
closed, and the QuickLook preview sanitizes a server-supplied filename before
using it as a path. Annotation geometry and colour are validated on the way in.

**Fail loud, not quiet.** Export provenance gaps, importer degradation, and
startup misconfiguration now surface as errors instead of silently substituting
a default. A workflow fan-out that fails completely reports the failure rather
than returning an empty result, and values the pipeline cannot interpret are
routed to human review instead of guessed at.

### Fixed

- **Launch crash.** Opening a library window could crash the app: SwiftUI was
  registering the search field twice, once globally and again in individual
  mode views. Per-view search now defers to the single toolbar search, and the
  first-run provider sheet waits until the toolbar has laid itself out.
- **The app could not open its own library.** A sandboxed build was denied
  access to its container path, and a stale API token produced an
  authorization failure on a freshly started engine.
- **Activity progress and log** stream correctly. The workflow event stream was
  a single-consumer queue that starved a second subscriber, leaving 0% progress
  and an empty log; it is now a fan-out broadcaster with a replay buffer.
- **Chat** no longer blocks while the model is thinking, and it remembers the
  conversation — earlier turns are included in the prompt, and context survives
  a retry.
- **Knowledge Graph and the document reader** render again over the pinned
  engine connection.
- **Per-page transcription** applies across every Transcribe and Catalogue
  preset.
- **Shell**: iPhone inspector opens full-height; the macOS sidebar selection
  updates the view; the iOS reader hides desktop zoom on compact widths.
- Backend 500s on list endpoints, knowledge-graph cascade deletes, LanceDB
  fork-safety, a DuckDB upsert crash, re-OCR of already-digital PDFs, keyword
  over-extraction, and an assortment of inspector, thumbnail, and activity bugs.

### Under the hood

- Every list endpoint speaks one OpenAPI envelope contract, guarded by a
  permanent endpoint-walker test.
- The Swift app talks to the engine through generated, typed operations rather
  than hand-written requests.
- `scripts/verify_all.sh` (SwiftLint + Xcode test suite + backend contract
  tests) is the single answer to "is it green", wired to ⌘U, and renders its
  failures to an HTML dashboard.
- In Debug the engine runs externally; a Release build embeds and launches it,
  signed with hardened-runtime entitlements.
- A launch-crash smoke test boots the built `.app` and asserts it survives.
- Graph retrieval no longer scans the whole table; citation and reference
  filters run in the database.

### Known issues

- The live-updates event stream (`/api/changes/stream`) fails TLS on a
  self-signed `.local` certificate.
- IIIF endpoints are staged behind `FICHERO_FEATURE_TIER=dev` and are off in a
  release build.
