# Release Notes

*Full commit-level history, day by day, lives in [`CHANGELOG.md`](CHANGELOG.md).*

## 2026.12.17.2
What changed since 2026.12.17.

### What's new

- No milestone: 5 things finished.
- code-organization: 3 things finished.
- image-enhancement: 1 thing finished.
- kg-confidence-and-provenance: 1 thing finished.
- data-layer: 1 thing finished.

### engine-startup-lifecycle

- 182 sites drop the engine's error body: case .undocumented(let statusCode, _) (#3931), in progress

### importer

- Migrate off PyMuPDF (AGPL) to pypdfium2 — commercial-lane blocker (#4609), in progress

### undo-trash-rollback

- Whole-library walks (db.all(Document)) may include deleted documents and workflow nodes (#5406), in progress

### code-organization

- code-organization Step 6.3: what services need leaves the routers, one area a batch (#7506), closed
- code-organization Step 0.2: the package, the move tool and the first cluster (#7513), in progress
- code-organization Step 1.3: the ratchets (#7520), in progress
- code-organization Step 1.5: dead code out (#7522), closed
- code-organization Step 6.1: the two guards, with the three counts as baselines (#7541), closed
- code-organization Step 6.3: invert the imports: what services need leaves the routers (one area a batch, readings first) (#7543), in progress

### image-enhancement

- Bleed-through suppression as an enhancement step: model-free first (background normalisation and ink-contrast threshold), optional mirrored verso registration when both sides are in the folder (#6196), closed

### kg-readable-representation

- KG paragraph asserts what a source states, and names no source (#7822), in progress

### kg-confidence-and-provenance

- KG teaching: every kg.teach behaviour has an app half a person can reach (precision view first) (#7758), closed

### Builder

- Builder: the rest of the self-healing behaviours (#6589), in progress

### Security and dependencies

- release-all: the DMG container itself is not code-signed (spctl: 'no usable signature'); the app inside is notarized (#4704), in progress

### No milestone

- image: remove-background on an 8 GB M1 Air times out and the engine connection drops; every other call (edit chain, artifacts, health, activity) fails while it runs (#6384), closed
- Kraken word segments get their word reading; the sidebar shows each word (#7332), in progress
- Builder throughput: check slots, tick time, rework, perf rung (review 2026-12-14) (#7762), in progress
- builder: a long message pasted into a worker's prompt is never submitted, and the loop thinks it was (sessions idle for hours) (#8014), closed
- Base red: check_engine_package_layout private-names 89 > baseline 88 (#8027), closed
- Base red (Swift): FicheroAPIClientTests crash the swiftpm test helper, so the tester's Swift runs hang or stop (#8035), closed
- Release: briefcase is pinned nowhere and no setup script installs it, so only a hand-set-up Mac can build the engine bundle (#8037), closed

### data-layer

- Engine won't start: app.duckdb WAL holds an ALTER ADD COLUMN that DuckDB cannot replay (release 2026.12.17) (#8041), in progress
- Engine segfaults in PDFium: concurrent FPDF_LoadPage on several threads (release 2026.12.17) (#8042), in progress
- App restarts a crash-looping engine forever: guard only trips on >5 crashes in 60 s (#8043), in progress
- Engine reports healthy when the app database failed to open (the failure is swallowed) (#8045), in progress
- After a crash, unique indexes are not rebuilt: an update through idx_references_doi/isbn raises FATAL and invalidates the library (#8046), in progress
- Write the data-layer spec (DuckDB, LanceDB, files, native libraries) as a DRAFT for approval (#8047), closed
- Kill matrix: every migration of both databases, child killed with -9, reopen, rows present (#8048), in progress
- Run the kill matrix and an upgrade-launch against the BUILT engine in release-all.sh and nightly (#8049), in progress
- Send every ALTER TABLE through one helper that checkpoints when the table has a non-constant default (#8050), in progress
- App database: back it up at each good start, keep its WAL short, and copy before a migration (#8052), in progress
- Route library merge, snapshot registry and received transfer through database_for_file (one Database per file) (#8056), in progress
- Vector replace is one Lance commit (merge_insert), not delete then add; drop the grace-0 compaction (#8057), in progress
- A broken project says what to do; a second DuckDB FATAL stops writes; a failed daily snapshot is noted (#8080), in progress
- Guard tests: one connect path, one managed Database; stop creating the empty lance/ folder (#8081), in progress
- A model reads as installed only when whole: Whisper and MLX completeness, hashes where published (#8084), in progress

### entities-things-and-places

- roadmap: the knowledge graph and the entity taxonomy come early, for Alpha (#7819), in progress

### roadmap

- Master plan: 2026-12-10 rulings, order not dates, entities earlier (#7493), in progress

### Specs

- docs/contributor_manual/specs/architecture/data-layer.md
- docs/contributor_manual/specs/harness/builder-throughput.md
- docs/contributor_manual/specs/harness/building-fichero-locally.md
- docs/contributor_manual/specs/harness/code-organization.md
- docs/contributor_manual/specs/harness/engine-startup-lifecycle.md
- docs/contributor_manual/specs/harness/security-and-dependencies.md
- docs/contributor_manual/specs/importer/importer.md
- docs/contributor_manual/specs/kg/entities-things-and-places-1-picture-and-statements.md
- docs/contributor_manual/specs/kg/kg-confidence-and-provenance.md
- docs/contributor_manual/specs/kg/kg-paragraph-realisation.md
- docs/contributor_manual/specs/kg/kg-rendering.md
- docs/contributor_manual/specs/kg/kg-store-and-query.md
- docs/contributor_manual/specs/kg/ontological-layer.md
- docs/contributor_manual/specs/safety/undo-trash-rollback.md
- docs/contributor_manual/specs/source/image-enhancement.md
- Spec change: add four bullets to engine-startup-lifecycle.md for behaviour already built, ruled by the manager
- Spec change: the acceptance text of data-layer lines was reworded in this batch (issue citations, the poison rule, the WAL set-aside, the failed app-database open, the PDFium, crash-loop and one-managed-database lines) to apply the 13 required fixes of the independent spec review, ruled by the manager in the brief for this step
- Spec change: the tell bullet now counts a collapsed [Pasted text marker as unsent, ruled by the manager
- Spec change: an unset FICHERO_DEV_IDENTITY stops the DMG script instead of using a default identity, ruled by the owner
- Spec change: tag PARTIAL to OK once both halves are built; the acceptance text is unchanged, ruled by the owner (2026-12-16 07:40)

## 2026.12.14
What changed since 2026.12.11.

### What's new

- Builder: 15 things finished.
- No milestone: 10 things finished.
- observable-data-layer: 5 things finished.
- importer: 5 things finished.
- audited-action-layer: 3 things finished.

### observable-data-layer

- [KG] DocumentKGWebPane should observe entity/claim mutations and re-inject via its JS API (reactive WebKit) (#1857), in progress
- Store-wrap the remaining app-facing endpoints that check_endpoint_coverage_matrix.py reports as store=N (#8141), in progress
- ARCHITECTURE: server-authoritative state and real-time change propagation to every client (#4427), closed
- Store in-place updates: sidebar multi-delete still refreshes per item; change-stream apply still reloads wholesale (#4824), closed
- Two windows on one library fight over ClaimStore's single scope: one window's entity claims can show in the other (#4913), in progress
- ArtifactStore, AnnotationStore and NoteStore splice a created or updated change event (#7234), closed
- ClaimStore, CitationStore, ReferenceStore and InterpretationStore splice a change event (#7235), closed
- ActionStore and ResearchStore splice a change event; the allowlist holds no apply entry (#7236), in progress
- The knowledge-graph stores' mutators splice the one row they changed (#7237), closed
- The action, backup, audit, batch and workspace stores' mutators splice (#7238), in progress
- The users, known-library, kept-export and models-window stores' mutators splice (#7239), in progress

### transport-http-uds

- Spawn supervisor keeps respawning after identityMismatch — six suicides against a foreign engine (#4561), closed

### audited-action-layer

- Contract tests: pin CLI auth/audit/authz semantics (part of #2888) (#2980), closed
- HELD(perimeter): actor_from_request() silently falls back to 'system' actor — attribution forgery risk (#2023) (#3129), closed
- SPEC: AppleScript as a door onto the audited action layer -- engine verbs from the registry/OpenAPI, gated like CLI and MCP; front-end hooks for app-only verbs (#5262), closed
- Undo coverage: every baseline gap records a decided reason, not 'no undo registration' (#7231), in progress

### engine-startup-lifecycle

- Guardrail red: check_engine_embed_filelist is stale — 19 engine sources not in the embed manifest (#4909), closed

### importer

- fix(import): PDF import must work from link and drag/drop (#2386), in progress
- Dock drop: dragging a folder onto the app icon needs to work reliably (#4182), in progress
- Row-per-record spreadsheet import is engine + CLI only, unreachable from the app (#4210), in progress
- Remote clients can only import one file at a time — no folder-upload endpoint exists (#4579), in progress
- Kraken segmentation does not run automatically at import (ratified: no toggle, auto-provisioned) (#4822), closed
- Folder import doesn't pair ALTO with its image when the stated filename differs in case (.JPG vs .jpg) (#5220), closed
- Derivative stage: source not found for SM_NPQ_C01_* on the Sergio library (#5408), closed
- Intake records a page only once it is copied or has a resolvable source (Copy, Leave in place, Move) (#5818), in progress
- Missing originals: ask once per open and after a relink, not per folder; give up on a slow volume after 10 s (#6828), closed
- Import: a nightly load leg (500 pages, kills mid-import and mid-thumbnails) against the 5,000-page budget (#6864), closed

### undo-trash-rollback

- Purge answers 503: 'no snapshot could be taken' because CHECKPOINT meets an open write transaction (test_purge_hard_deletes_document_and_kg_rows) (#5858), closed
- undo-trash-rollback Step 1.5 — the Trash opens a custom pane, not the folder view: remove TrashPane (#7253), in progress
- undo-trash-rollback Step 1.8 — a restore sets the current files aside where nothing can reach them: snapshot first instead (#7256), in progress
- undo-trash-rollback Step 2.5 — every changing answer names its audit rows in the contract (#7259), closed
- undo-trash-rollback Step 2.6 — the image editor has Redo (#7260), closed

### code-organization

- Simplify - drop the in-memory Python transport and commit the generated API client (faster Swift builds) (#7309), in progress

### source-model

- Kraken reading on handwriting: each line gets a second reading shifted across the break; ruled-paper lines read empty; no confidences (#5500), closed
- One failed step ends the whole run, and every later step repeats the raw error (Kraken dlopen failure: about 12 KB of dyld text) (#5684), closed
- Bug: the A/B (Compare) in Set Up does not work; reproduce it on a scratch project and pin it with a test (#5727), in progress
- R1: an assembled recipe is saved only with --recipe; saving answers alone leaves recipe None (#5747), closed

### recipes-run

- Recipes: out of credit or a credit limit pauses the run and asks (dialogue), never carries on (#6675), closed

### activity

- Activity pane: the rest of Stage 1 after the pane lands (#6588), in progress
- Runner solid: Kraken on 100 images fast, no embedder waits, steady progress, Activity shows the run (#7208), in progress
- Activity Runs table: show what a run is working on and its progress file by file (Run > Step > File rows, live) (#7224), in progress

### segment-representations

- segment.read.list: no endpoint to list a document/page's segments (#4762), closed
- segment.cli.get: no CLI command returns a segment with its representations (#4767), closed

### readers-measured

- Readers: Reader cards carry per-script corpus measurements (#6817), closed
- Readers: PP-OCRv6 card lists `Latf` and `Aran` (#6818), closed
- Readers: Reader memory: measured peaks on the cards, the page guard counts the reader, fat line shapes bounded (#6819), in progress
- Readers: Bake-off measures seconds (load apart) and peak memory (#6820), in progress
- Readers: Bake-off families for TrOCR, Kraken-on-Hub and trained readers (#6821), in progress

### recipe-designer

- [models+projects] Recipes as files beside the shipped default workflows (#4950), in progress
- Correcting a line: no 'correct this line' verb (three ids, six flags), and person corrections don't count as bake-off ground truth (#5499), in progress
- Teacher-line check: the run ends 'failed' with a self-contradicting memory message while its verdicts land; status counts stay 0; passing lines get no verdict (#5524), closed
- Setup/MCP rough edges from onboarding: save_project_setup drops omitted answers; no list of installed OCR/vision models; assemble marked as a write; ingest status lacks the folder id (#5584), closed

### automation

- automation.audit-trail — a scheduled or triggered run is not an audited actor (HARD rule: one audited action layer) (#4739), in progress

### workflows

- refactor: extract WorkflowExecutionObserver.swift types and event handling (#178), closed
- ui/workflows.md: 9 behaviors are implemented but unpinned — write the pinning tests (#4797), in progress

### kg-confidence-and-provenance

- KG: Graph search: fold accents and old spellings, authority names, one route, filters, a door in the app. (#6770), in progress

### kg-enrichment

- No way to find names with spaCy on a page: 'NER per-page (local)' is an LLM step, and a spaCy workflow 'completes' with 0 pages processed and no error (#5521), closed

### Sharing & Pairing — Dead-Simple UX

- A per-document access deny does not cover the document's artifacts fetched by id, and the ancestor lookup fails open (#4917), closed

### search-correct-and-fast

- Search: Saved search: rename overwrites the query (#6790), closed
- Search: Embedding time estimate (6/s) is 4–10× the measured M1 rate (#6792), in progress
- Search: Vector index and smaller vectors past ~500k rows (#6793), closed
- Search: Keyword-first results (#6794), in progress
- Source page overlays: turn off selection following, hide baselines, a readable selection, steady stroke width (#7200), in progress
- Crash: closing the Inspector while a toolbar search is in use (#7202), in progress
- Search: an opened result shows its matched segments in Source, Reader and the content view (#7203), in progress
- Spec: search scope, search mode vs folder mode, remembered views, smart folders edited in the Inspector, hits shown in every view (#7206), in progress
- Spec: the kinds of search (ask, keyword, segment, graph, metadata) and how they combine (#7207), in progress

### modes-to-panes

- EPIC: retire the sidebar modes into the pane system (one defect: the Library leaf mounts the old mode router) (#4705), in progress

### reader-view

- Reader transcript CLIPS on the left instead of wrapping when the pane is narrow (#3805), in progress
- Reader shows the whole PDF transcript when a single page is selected (#4559), in progress

### search

- EPIC: Search done right — always-visible field, unified results as library nodes, bbox heat-map navigation (#4604), in progress

### research

- Research lives in the main window (#6952), closed
- "Workspace" means a layout only (#6961), in progress
- Chat's chrome to the new UX (#6963), in progress

### release-and-versioning

- release-all: publish the GitHub release immediately after the DMG staples, before the TestFlight leg (#4272), closed

### Builder

- Builder: the rest of the self-healing behaviours (#6589), in progress
- Engine profiles: the nightly schedule entry behind the heavy lock, and a real run on the M4 (#6614), in progress
- builder-console Step 1.1: one state per step with an age; `why` is about the current state; paused and held are flags (#6643), closed
- Builder scale: each machine declares its sessions and builds; a rung goes to the least-busy runner (#6887), closed
- Builder: history views show time by phase, time by runner and landings with no check row (#7167), closed
- Builder: fix rounds are counted per step across sessions and capped (#7168), closed
- Builder: a WAITING that repeats an unanswered question is parked, and a 'still running' turn is nudged (#7169), closed
- Builder: a train that cannot load its rules follows the landed code and starts once more (#7170), closed
- Builder experiments ledger: what we try to land more for less, and what each measured (#7174), in progress
- Builder: recurring steps (a review or audit re-queues itself on a schedule) (#7179), in progress
- Hosted CI: engine tests red on GitHub Actions for environment reasons (#7197), in progress
- Builder: engine test rungs use every runner core (pytest-xdist), measured on the iMac and M4 Air (#7212), in progress
- builder: a rung thread that crashes counts as green (fail closed) (#7271), closed
- builder: the DONE prediction waits on the guards lock for at most 120 s, with a row (#7272), closed
- builder: the train's Swift rung waits for the canary thread for a bounded time (#7273), closed
- builder: a canary that only waited for a lock is unknown, never unfit (#7274), closed
- Builder: a cancelled, timed-out or infra train writes no reason in detail (#7303), closed
- Builder: a Swift-held train is its own result, its steps wait for a runner, and the probe keeps its timer (#7304), closed
- Builder: no second train on a probe train, while Swift is down, or after trains with no verdict (#7305), closed
- Builder: a running train's pinned copy is in use until its row is written (#7306), closed
- builder: a red the base never judged sends a step back (compile reds, base not run) (#7307), in progress
- builder: a per-tick helper that raises ends the loop (tick-helpers-are-guarded) (#7308), in progress
- Builder: an automatic Fable review when a spec milestone is done (bugs filed, behaviour tags checked, issues updated) (#7311), closed
- Builder: close a worker session while its step waits for a train (no tokens burnt waiting) (#7312), in progress
- Builder: commit trailer order checked and fixed before review (no model round) (#7313), in progress
- Builder: paste each cited issue's text and comments into its brief automatically (read-only; the workers jail stays without GitHub) (#7314), in progress

### Security and dependencies

- Builder: profile and security-scan every batch (perf + security review lenses, measured perf rung and security rung on committed baselines, sweep stream) (#6600), in progress
- Security review findings (harness security-review spec, 2026-12-01) (#7192), in progress
- Sharing: report the key exchange, then require hybrid; P-384 certificates and key rotation (crypto.tls.sharing-*, crypto.cert.*) (#7214), closed

### No milestone

- Recipe DISTIL step: a frontier model reads the first pages, a local model is trained and measured, the run switches within the noise band, with costs before and after (#6052), in progress
- Reader pane has no way to choose which reading order it follows (e.g. the new Kraken order) (#6576), in progress
- Reader content shows the neighbouring pages when one page is selected (#6579), in progress
- Source pane: left/right swipe no longer changes page (2026.11.22) (#7037), in progress
- Opening a project file: 'can't access original / thumbnails' because the engine has no access to the folder (2026.11.22) (#7038), in progress
- Pane head: the right-hand selector is one hierarchical menu, pane kind then its view (Items > List) (#7041), in progress
- Opening a project outside the container shows 'No access to live updates': the activity stream is asked before the folder grant lands, and its 403 is treated as final (#7092), closed
- A project stores its own files by absolute path, so a copied or moved project loses every original (#7093), closed
- Manage a page's layout orders and flows in one place: a Manage Orders… sheet, Artifacts grouped by kind, rename/duplicate/default/reorder and flow edit actions (#7109), in progress
- Integration red: 4 Swift tests fail on the base (6e510ed820) (#7172), in progress
- Status island: a long name is cut at the end; cut it in the middle like the item name (#7199), closed
- Sidebar rename no longer works (regression; drag to move also broken) (#7204), closed
- Foundations below the source model: audit and fix the basic operations in every layer, with tests (#7209), in progress
- Release: Mac TestFlight exports locally, then uploads with altool (#7226), closed
- builder: no probe train while the last Swift run was held before any build (#7269), closed
- Builder: simplicity-lens findings over ~20 lines are filed as Simplify issues on the milestone, never only a note (#7310), closed
- Builder: a canary crash from a stale Swift build triggers one clean rebuild before Swift-down (#7325), closed
- Run Step on a folder lists the steps already set up; no sheet to rerun one (#7327), closed
- Builder: every landing rewrites every step issue of each touched spec, holding up the loop (#7723), in progress
- Builder: a missing milestone makes the step sync retry its failing issue creates every tick (#7724), in progress
- Builder: the parked-step cursor rule can loop forever inside one tick (#7725), in progress
- Builder: a merge train can hang past [train].max_run_min with no process running (#7726), in progress
- harness: the merge train judges guards on the pinned guard data, ignoring a step's approved guard data (#7728), closed
- harness: the train step search cancels when a failing builder test is named without its folder (#7729), in progress
- harness: a merge train hangs after its security rung with no process running until the 75-minute timeout (#7730), in progress

### Bugs - Testing - Lint - SwiftUI

- 30 stale KNOWN_GAPS entries in the endpoint coverage matrix (#4212), closed
- Debug app overflows the main stack building ContentView, so the Swift canary never runs a case (#7750), in progress

### preview-image-editing

- Split Images stores PNG halves 2.4x the JPEG source and leaves a second copy in $TMPDIR; Prepare Images output is only in $TMPDIR (#5386), in progress
- Image enhancement: Rotate works once, then does nothing (#7210), in progress

### affordances-and-commands

- Affordances A1: The six silent `catch` blocks in views show an alert (#7121), closed
- Affordances A2: Deleting a layout order that fails shows an alert (#7109) (#7122), closed

### cand 16

- Reader edits do not stick: a Reader edit across lines is not yet one step on the page and app (#6074), in progress

### Bugs - Testing - Lint - Engine

- PAGE XML export writes Baseline on words, fails its own schema, and a run cannot start (#7751), closed

### Importer

- Enhance the JSONL manager to better support step-based processing workflows, ensuring step-specific metadata and status is tracked better. (#9), closed

### Inspector View - Knowledge

- Port remove_background.py to CLI (#14), closed

### Next release

- [Fable 2] GET /api/activity/jobs blocks the event loop every 2 s (app-DB lock, DuckDB reads, pmset) (#5860), in progress

### Reader View

- Task 10: Implement Transcription Pipeline
Port transcription scripts to CLI (#18), closed

### Reader View - Page

- Reader must wrap to available width and never scroll horizontally (#4385), closed

### SwiftUI/Engine - OpenAPI

- CLI generated from OpenAPI: help says only 'Request field: X'; lists need JSON; command names drop words; 'projects' is the KG, not the Project (#5501), closed

### UX - Mac

- Pane header: one … menu per pane (what it shows, pin, focus, split, close); drop the left X and kind icon; zoom in its own island (#6741), in progress

### UX - Toolbars & Mini Toolbars

- [Library UX] Type-to-select: jump to matching document by typing (#186), closed

### capture

- Add documents via HTTP / URL + share-in from other apps (Share extension / macOS Services) — cross-platform, no file picker (#2106), in progress

### roadmap

- Master plan: 2026-12-10 rulings, order not dates, entities earlier (#7493), in progress

### version-and-contract-integrity

- Lanes should verify their environment before working, deterministically and in one place (#5048), closed

### Issues not read

GitHub could not be read, so these are only numbers: #7413.

### Other changes

- fix: nightly: the release clone borrows objects from the Mac's own checkout when it has one

### Specs

- docs/contributor_manual/specs/ai/ai-settings.md
- docs/contributor_manual/specs/build-order.md
- docs/contributor_manual/specs/compute/training-and-evaluation.md
- docs/contributor_manual/specs/export/citations-and-bibliography.md
- docs/contributor_manual/specs/harness/audited-action-layer.md
- docs/contributor_manual/specs/harness/base-reds-log.md
- docs/contributor_manual/specs/harness/building-fichero-locally.md
- docs/contributor_manual/specs/harness/deterministic-conductor.md
- docs/contributor_manual/specs/harness/engine-startup-lifecycle.md
- docs/contributor_manual/specs/harness/github-ci.md
- docs/contributor_manual/specs/harness/observable-data-layer.md: now working: observable.kg-store-mutators-splice
- docs/contributor_manual/specs/harness/release-and-versioning.md
- docs/contributor_manual/specs/harness/security-review.md
- docs/contributor_manual/specs/harness/surfaces-from-openapi.md
- docs/contributor_manual/specs/harness/version-and-contract-integrity.md
- docs/contributor_manual/specs/importer/importer.md
- docs/contributor_manual/specs/kg/kg-confidence-and-provenance.md
- docs/contributor_manual/specs/kg/kg-entities-and-statements.md
- docs/contributor_manual/specs/kg/ontological-layer.md
- docs/contributor_manual/specs/kg/things-and-their-lives.md
- docs/contributor_manual/specs/safety/undo-trash-rollback.md: now working: safety.snapshot.restore-can-be-taken-back
- docs/contributor_manual/specs/source/attributes-and-prototypes.md
- docs/contributor_manual/specs/source/image-preparation.md
- docs/contributor_manual/specs/source/languages-scripts-signs.md
- docs/contributor_manual/specs/source/libraries-and-registry.md
- docs/contributor_manual/specs/source/models-chains-and-projects.md
- docs/contributor_manual/specs/source/moving-between-projects.md
- docs/contributor_manual/specs/source/processing-model.md
- docs/contributor_manual/specs/source/read-any-hand.md
- docs/contributor_manual/specs/source/readers.md: now working: readers.memory.guard-knows-the-reader, readers.catalogue.card-memory-is-measured, readers.catalogue.measured-per-script, readers.catalogue.not-usable-is-said, readers.catalogue.fraktur-and-nastaliq-get-ppocr
- docs/contributor_manual/specs/source/readings-and-apparatus.md
- docs/contributor_manual/specs/source/recipe-designer.md
- docs/contributor_manual/specs/source/recipe-tools.md
- docs/contributor_manual/specs/source/recipes-run-by-themselves.md
- docs/contributor_manual/specs/source/recipes-run.md
- docs/contributor_manual/specs/source/segment-actions.md
- docs/contributor_manual/specs/source/segment-editor-crud.md
- docs/contributor_manual/specs/source/sharing-two-macs.md
- docs/contributor_manual/specs/source/source-model.md
- docs/contributor_manual/specs/source/wide-onboarding.md
- docs/contributor_manual/specs/ui/activity-pane.md
- docs/contributor_manual/specs/ui/affordances-and-commands.md
- docs/contributor_manual/specs/ui/automation.md
- docs/contributor_manual/specs/ui/layers-on-the-source.md
- docs/contributor_manual/specs/ui/menus-and-commands.md
- docs/contributor_manual/specs/ui/models-and-compute-window.md
- docs/contributor_manual/specs/ui/panes-workspaces.md
- docs/contributor_manual/specs/ui/preview-surface.md
- docs/contributor_manual/specs/ui/reader-view.md
- docs/contributor_manual/specs/ui/recipes-window.md
- docs/contributor_manual/specs/ui/research-agent.md
- docs/contributor_manual/specs/ui/research.md
- docs/contributor_manual/specs/ui/search.md: now working: search.scale.vector-index-when-large
- docs/contributor_manual/specs/ui/settings-window.md
- docs/contributor_manual/specs/ui/training-window.md
- docs/contributor_manual/specs/ui/windows-models-recipes-training.md
- docs/contributor_manual/specs/ui/workflows.md
- Spec change: models.apple-intelligence.is-a-provider-and-a-model, models.providers.add-page-local-and-cloud, models.providers.add-button-at-sidebar-foot and models.providers.detail were reworded by the owner's rulings of 2026-12-13 (Apple Intelligence always listed; one + / − at the sidebar's foot; the key saved on paste), ruled by the owner
- Spec change: models.apple-intelligence.is-a-provider-and-a-model now lists Apple Intelligence where it cannot run and says why, in place of no row, ruled by the owner
- Spec change: models.providers.add-button-at-sidebar-foot becomes one + and - pair at the sidebar's foot, and models.providers.add-page-local-and-cloud drops the toolbar + and empty-section buttons for that foot menu, ruled by the owner
- Spec change: models.providers.detail hands the key's replace, remove and test to the new key-saves-on-paste behaviour (the key saved on paste), ruled by the owner
- Spec change: new line segment-actions.run-step-lists-every-step-run, ruled by the manager (#7327)
- Spec change: manager ruling 2026-12-04 for the owner: research views removed in research/1.1; acceptance text follows
- Spec change: reader.page.transcript-wraps-not-clips BROKEN to OK on the #4385 CSS and its tests; page-only-by-default and selected-page-scope GAP to PARTIAL, ruled by the manager
- Spec change: adds preview.image.original-refused-for-folder (folder named, one Grant Access button), ruled by the manager
- Spec change: the pane head is one "Kind > View" menu with the pane actions, Font leaves the pane, ruled by the owner
- Spec change: owner
- Spec change: a step sent back by a train does not re-board at the same head, ruled by the manager 2026-12-13.
- Spec change: a run holding a runner's heavy lock has a hard limit, ruled by the manager 2026-12-12
- Spec change: building-fichero-locally.md local.train.time-limit: the deadline reaches inside rungs and the base's build-lock wait (#7730)
- Spec change: preamble limit 650 -> 850 bytes to match the pinned-approval sentence integration added, ruled by the manager
- Spec change: building-fichero-locally.md step-search rerun bullet: a file named relative to its whole-tests dir is placed (#7729)
- Spec change: local.flow.idle-sessions-close now closes a train step with no flag and no handoff (#7312), ruled by the manager
- Spec change: manager 2026-11-21 spec bullets name tests that exist
- Spec change: local.train.keeps-approved-guard-data: the train's guards rung judges the candidate with each step's approved guard data
- Spec change: the builder spec lines follow the stall fixes for #7723-#7726, ruled by the manager 2026-12-12
- Spec change: findings carried as [GAP] lines with build steps, ruled by the manager 2026-11-30
- Spec change: unwritten test citations reworded so the citation guard holds, ruled by the manager 2026-11-30
- Spec change: new spec for the security surfaces and the scheduled security review, ruled by the manager 2026-11-30
- Spec change: the freeze reads origin and never touches the root checkout, ruled by the manager
- Spec change: the freeze resets its own release worktree to origin and never the root checkout, ruled by the manager
- Spec change: the orphan reaper's pane rule and the lanes it spares, ruled by the manager
- Spec change: the unattended-night behaviours (requeue of stranded train steps, parked-cursor visits, orphan reaping, gate-run sweep, release tree reset), ruled by the manager
- Spec change: compile-before-train builds in its own derived dir and a symbol mismatch rebuilds clean once, ruled by the manager (velocity-fix brief compile-own-derived)
- Spec change: a red daily build keeps its log and names the first real failure, ruled by the manager
- Spec change: the window is Models & Providers, not Models & Cluster, ruled by the owner
- Spec change: the route names on two behaviour lines and the ai-settings precedence sentence, ruled by the manager
- Spec change: add the logos and Local/Cloud add-page bullets and the toolbar + opener, ruled by the owner
- Spec change: owner (2026-11-27 audit)
- Spec change: the iOS compile is not a train's build; it is a daily build, ruled by the manager
- Spec change: the alert is raised once, on the first probe under the floor, ruled by the manager
- Spec change: new line local.pool.runner-system-disk-floor, ruled by the manager
- Spec change: a cleared step landed off the cursor never queues the verify-all, ruled by the manager
- Spec change: the off-cursor landing skips part2/left steps and blocks a conflict, ruled by the manager
- Spec change: new local.train.cleared-steps-land-off-cursor, ruled by the manager
- Spec change: import no longer segments pages; the recipe chooses the segmenter, ruled by the owner
- Spec change: the package-files-relative line now covers renditions and engine-written files, ruled by the owner
- Spec change: a selection that matched no test is no longer NOT RUN naming the selection; the whole suite runs in the same call, ruled by the manager
- Spec change: Hugging Face Jobs and clusters are runs_on cluster, named in the Where cell; Cloud is only a provider call, ruled by the owner
- Spec change: pinned approval by blob and tests of deleted symbols and routes are excused, ruled by the manager
- Spec change: review leaves out [land].review_generated paths whose drift guard is named, ruled by the manager
- Spec change: the pattern lines name two windows in place of three, because there is no Training window, ruled by the owner on 2026-12-10
- Spec change: the Recipes window lines are reworded and regrouped, and the training window's sections B and G, its line opening it from Models and decisions 1, 2, 9 and 10 are dropped, because training is part of a step and there is one Recipes window, ruled by the owner on 2026-12-10
- Spec change: the deleted pane is named `TrashPane`, not by its file path, because the file no longer exists; ruled by the manager (step 1.5 answer: delete TrashPane in this step)

### Test this

- Kraken reading on handwriting: each line gets a second reading shifted across the break; ruled-paper lines read empty; no confidences (#5500)
- CLI generated from OpenAPI: help says only 'Request field: X'; lists need JSON; command names drop words; 'projects' is the KG, not the Project (#5501)
- Teacher-line check: the run ends 'failed' with a self-contradicting memory message while its verdicts land; status counts stay 0; passing lines get no verdict (#5524)
- Setup/MCP rough edges from onboarding: save_project_setup drops omitted answers; no list of installed OCR/vision models; assemble marked as a write; ingest status lacks the folder id (#5584)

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
