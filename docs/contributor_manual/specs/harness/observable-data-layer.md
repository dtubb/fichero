# Observable Data Layer — Design Spec (#4824)

> Milestone: observable-data-layer
> Manual: docs/contributor_manual/guide/13-swiftui-standards.md

> Design-led (Testing Constitution). **Status: APPROVED - 2026-12-06, reviewed by Fable, approved by the manager on
> the owner's delegation.** Kept and shrunk: the rule is how the code already works (the two view guardrails are
> green, the change stream reaches every window, a failed refresh keeps its rows), so the spec is the rule in short
> plus the debt that is still live, cut into steps.
> Tags: **[OK]** built and tested · **[PARTIAL]** built in part, the rest named · **[GAP]** wanted, not built ·
> **[BROKEN]** the code contradicts the rule, or two paths do one job.

## Intent (the design)

The frontend has one reactive data layer. A view never talks to the engine: it observes an `@Observable` domain
store and draws what the store publishes. The store is the one endpoint accessor. It loads once, then keeps itself
current from the engine's per-library change stream (`LibraryChangeStream`,
`fichero/fichero/Services/LibraryChangeStream.swift`), so a change made in this window, another window, a background
run or an agent arrives the same way. When one item changes, the store updates that one item in place, with a stable
identity; it replaces its whole published collection only when the collection's own identity changed (a new scope,
query or sort, or a resync the person asked for). A wholesale rebuild of a `List(selection:)`'s backing collection
resets the selection and redraws every row, which is what a list that flashes, a click that lands on the wrong row
and a stalled main thread all traced back to.

The server is the one authority: a client draws server state and sends intents, and never computes an outcome a
second time, because two clients with the same logic drift and two clients drawing the same state cannot. That is a
rule for every spec, not a step here; what it asks of this layer is that a change event says enough for a store to
stay correct without recomputing, which is Stage 2 below.

The stores are the `@Observable` classes under `fichero/fichero/Models/` (78 at this review, most on
`ObservableDomainStore`). The engine side is `fichero-server/src/fichero_server/api/change_stream.py` (`ChangeEvent`,
`CHANGE_ID_LISTS`, `emit_change`).

## Prior art / best practices

- Apple's Observation framework (`@Observable`, `@Environment(Type.self)`), one store per domain injected through
  the environment; the contributor guide page named in the Manual line is the rule in prose for a contributor.
- Server-sent events for the change stream, the pattern the workflow-run stream already used.
- The original architecture document for the stores and the stream is deleted; this spec is the rule and the only
  list of what is still owed.
- No plan or status note on this subject is left in `agent-work/`. `agent-work/source-model/recon-slice-2.md`
  (deleted earlier) is where the one-tuple id-list design came from; it is built (`CHANGE_ID_LISTS`).
- Closed issues counted as built here, after reading the code: #6309 (the hub's key), #4825 and #4906 (the two view
  guardrails went green), #4348 (a failed refresh keeps its rows), #1973 (a change-event storm coalesces into one
  trailing reload, `ObservableDomainStore.scheduleReload`).

## Behaviors

### The rule, built

- `observable.views-never-call-endpoints-directly` — **[OK]** a view never calls the generated client, opens a raw
  `URLSession`, or constructs a transport service; only a store or a service may. *Pinned:*
  `scripts/check_view_endpoint_access.py` (0 violations, 0 known) and `scripts/check_swift_hand_rolled_urls.py` (no
  literal engine path outside its three baselined WebKit and bookmark sites), both in the `check_*.py` sweep.
  *Tests:* `fichero-server/tests/unit/scripts/test_check_swift_hand_rolled_urls.py`,
  `fichero-server/tests/unit/scripts/test_guardrails_scan_floor.py`. Built note (#8071): the matrix and undo guards also scan `fichero/fichero-core/Sources`.
- `observable.wholesale-replacement-only-on-identity-change` — **[OK]** a store replaces its whole published
  collection only when the collection's identity changed: its scope, its query, its sort order, or an explicit
  resync. The allowlist holds these as `by-design` entries (21 at this review), each with a reason naming the axis
  that changed, and refuses one on a single-item verb without that reason. *Pinned:*
  `fichero-server/tests/unit/scripts/test_check_store_wholesale_reload.py::test_by_design_entry_passes_and_is_not_counted_as_debt`,
  `::test_by_design_on_single_item_verb_without_justification_fails`, `::test_stale_by_design_entry_fails`.
- `observable.no-per-item-refresh-loop` — **[OK]** a caller never refreshes a store once per changed item. The
  sidebar's catch-up after a burst is one batched fetch and one splice (`DocumentStore.flushPendingPatches`), and a
  batch delete takes its rows out together before the engine is asked and refreshes once, only when the engine kept
  some (`SidebarActions.performDeleteBatch`). *Pinned:*
  `fichero/Tests/Unit/general/Models/DocumentStoreCatchUpTests.swift::testABurstOfChangedDocumentsIsFetchedInOneRequestNamingEveryId`,
  `fichero/Tests/Unit/general/Views/Sidebar/SidebarDeleteTests.swift::aMultiSelectionLeavesTheStoreTogetherBeforeTheEngineIsAsked`,
  `fichero/Tests/Unit/general/Models/SidebarInPlaceChangeTests.swift`. No standing scan for a refresh inside a loop:
  one is added only if the fault comes back.
- `observable.failed-refresh-keeps-stale-rows` — **[OK]** a re-fetch that fails never clears rows the store already
  loaded for the same scope; they stay under an error banner. `StaleDataPolicy.onFailure` is the one decision
  (`ignore`, `keepStale`, `clear`) and `ArtifactStore`, `InterpretationStore` and `ObservableDomainStore` route
  through it. *Pinned:* `fichero/Tests/Unit/general/Models/StaleDataPolicyTests.swift`.
- `observable.live-updates-reach-the-window` — **[OK]** the hub emits under the key a window subscribes with; a
  drift is reported, never silent. Owned by `engine.silent.change-hub-key-drift` in
  `source/engine-silent-failures.md`. *Pinned:*
  `fichero-server/tests/unit/api/test_change_hub_key_drift_is_degraded.py`.
- `observable.segments-appear-as-written` — **[OK]** a producer of a page's segments during a run publishes its
  change event as it writes that page, with the library path set, never once at the end of the run. *Pinned:*
  `fichero-server/tests/unit/api/test_segments_event_per_page_7115.py::test_each_page_a_run_writes_publishes_its_own_segments_event`.
  What the Source pane does with the event is `source.segment.live-during-a-run` in `source/segment-editor.md`, which
  owns the rest of that issue.

### One path for one job

Each of these is two live paths doing one job. The first stage keeps one and deletes the other.

- `observable.one-refresh-route` — **[OK]** (#7232) a change reaches a store by the change stream and by no
  second route. Today a segment edit made in a window also force-reloads the page's segments and posts
  `SegmentEditRunner.didChange` (and `SourceDirection.didChange` for a direction set on a source), and
  `SegmentChangeObserver` and `ReadingOrderStore` re-read on the post, while the stream carries the same change
  with its segment ids and `SegmentStore.apply` patches the named rows. Kept: the stream. Deleted: the two
  notification names, `SegmentChangeObserver`, and the forced reload; the surfaces that listened observe the store.
  **Built 2026-12-06 (#7232), landed:** the two names, `SegmentChangeObserver` and the forced
  reload are deleted; the Reader and `ReadingOrderStore` follow `SegmentStore`'s revision for their page, and a
  `source_setting` event for a folder now names every page below it. *Tests:*
  `fichero/Tests/Unit/general/Models/OneRefreshRouteScanTests.swift`,
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift::testADirectionSetItsUndoAndItsRedoLeaveTheReReadToTheStore`,
  `fichero/Tests/Unit/general/Models/ReadingOrderStoreTests.swift`,
  `fichero-server/tests/unit/api/test_source_setting_event_names_the_pages_below.py`.
- `observable.inspector-kg-section-reads-claim-store` — **[OK]** (#3186) the Inspector's knowledge-graph
  section reads and writes claims through `ClaimStore` alone. Today `KnowledgeGraphInspectorSection` observes
  `ClaimStore.changeToken` and also takes `entityService`, `artifactService` and `kgCurationService` and runs its
  own claim fetch and grouping. Kept: the store. Deleted: the three forwarded services and the section's own fetch.
  *Tests:*
  `fichero/Tests/Unit/general/Views/Inspector/KnowledgeGraphInspectorSectionTests.swift::testInspectorSectionTakesNoServiceAndReadsTheStoreGraph`,
  `fichero/Tests/Unit/general/Models/ClaimStoreGraphTests.swift`,
  `fichero/Tests/Unit/general/Models/ClaimStoreRoutingTests.swift::testInspectorPruneRoutesThroughTheStore`.
  **Built 2026-12-07 (#3186), landed:** the section takes no service and reads
  `ClaimStore.graphs.graph(for:)`, one grouped read per document and scope, so the Inspector and the Reader
  do not overwrite each other; curation, delete, merge and the change-stream delete patch every held graph in place.
- `observable.fonts-fetched-through-the-generated-client` — **[OK]** (#5263) `BundledFonts` lists and fetches
  the bundled faces through the generated operations alone. Today the list goes through `listFontsApiFontsGet` and
  each file through `requestData(path:)` on the url the list names; the engine already declares the font-file reply
  as binary so the generated client can decode it. Kept: the generated operation. Deleted: the `requestData` call.
  *Built:* `BundledFonts` calls `listFontsApiFontsGet` and `fontFileApiFontsNameGet` (body `fontOtf`); no
  `requestData(path:)` remains in `fichero/fichero`.
  *Tests:*
  `fichero-server/tests/unit/api/test_bundled_fonts.py::test_the_font_file_route_declares_a_binary_reply_so_the_generated_client_can_decode_it`.
- `observable.one-rule-document` — **[OK]** (#7233) the rule is written in one place, this spec. Today
  `scripts/check_view_endpoint_access.py` and `scripts/check_observer_pattern.py` name
  the removed architecture document as the rule. Kept: this spec. Deleted:
  the architecture document, once both scans name the spec.
  *Built:* both scans' `RULE_DOC` is this spec and the document is deleted.
  *Tests:* `fichero-server/tests/unit/scripts/test_guardrails_scan_floor.py::test_the_view_scans_name_the_spec_as_the_rule`,
  `fichero-server/tests/unit/scripts/test_guardrails_scan_floor.py::test_no_file_names_the_removed_architecture_document`.

### A change names its rows

- `observable.change-events-carry-item-ids` — **[OK]** (#4427) a change event names the items it touched, not
  only their documents, so a store can update those rows alone. *Built:* `ChangeEvent` carries one typed list per
  kind from the one tuple `CHANGE_ID_LISTS` (entity, claim, document, artifact, citation, reference, interpretation,
  segment, pass, note, annotation, action, research), mirrored in `ChangeEvent` on the app side; the artifact, note,
  annotation, action and research routes fill their list, and a scan test fails when an emitter of a domain names no
  row. One exemption: `kg/curation_rules.py` emits `claim.updated` for suppression rules, which are not claim rows,
  so those events carry no `claim_ids`. *Tests:* `fichero-server/tests/unit/api/test_change_stream_segment_ids.py`,
  `fichero-server/tests/unit/api/test_routes_artifacts.py`,
  `fichero/Tests/Unit/general/Transport/ChangeEventIdListsContractTests.swift`.
- `observable.document-scoped-stores-splice-events` — **[OK]** (#7234) `ArtifactStore`, `AnnotationStore` and
  `NoteStore` apply a `created` or `updated` event by fetching the named rows in one request and splicing them, with
  no scope reload. *Built:* `GET /api/artifacts/`, `/api/notes` and `/api/annotations` take repeated `ids`; each
  store's `apply` drops the rows a `deleted` event names, and fetches and splices (replace in place, or insert a
  row of the current scope) the rows a `created` or `updated` event names; an event that names no row changes
  nothing. *Tests:* `fichero/Tests/Unit/general/Models/ArtifactStoreTests.swift::testAnUpdatedEventSplicesTheNamedRowFromOneByIdsFetch`,
  `fichero/Tests/Unit/general/Models/NoteStoreTests.swift::testACreatedEventFetchesTheNamedNoteByIdAndSplicesIt`,
  `fichero/Tests/Unit/general/Models/AnnotationStoreTests.swift::testACreatedEventFetchesTheNamedAnnotationByIdAndSplicesIt`.
- `observable.kg-stores-splice-events` — **[PARTIAL]** (#7235) `ClaimStore`, `CitationStore`, `ReferenceStore` and
  `InterpretationStore` apply a `created`, `updated`, `merged` or `linked` event to the named rows alone. *Built:*
  an event carries `row_kind`; the claim, citation, reference, interpretation and action lists take repeated `ids`;
  each store's `apply` fetches the named ids in one request and splices them, and removes the ids a `deleted` event
  names (a `merged` event also drops the named ids the server no longer returns). `CitationStore` has one `row_kind`
  ("citation") for inbound, outbound and usage rows. *Not built:* `kg/curation_rules.py` emits `claim.updated`
  without `claim_ids`, so `ClaimStore` only bumps `changeToken` for it. *Tests:*
  `fichero/Tests/Unit/general/Models/CitationStoreSpliceTests.swift`,
  `fichero/Tests/Unit/general/Models/KGStoreEventSpliceTests.swift::testAnUpdatedEventForOneClaimChangesOneRowAndMakesNoScopeFetch`,
  `::testAnUpdatedEventSplicesTheNamedReferencesFromOneByIdsFetch`,
  `::testAnUpdatedEventSplicesTheNamedInterpretationsFromOneByIdsFetch` (the last file written; its Swift tests were
  not built or run).
- `observable.change-stream-applies-granularly` — **[PARTIAL]** (#7236) no store's `apply(_:)` reloads its scope for
  an event that names its rows. The last two, `ActionStore.apply` and `ResearchStore.apply`, splice, and the
  allowlist holds no `apply` entry. *Built:* research events splice by `row_kind` (project, plan, task, step, source,
  note, checklist); `fichero-server/tests/unit/scripts/test_check_store_wholesale_reload.py::test_real_allowlist_holds_no_apply_entry`
  holds the allowlist. *Tests:* `fichero/Tests/Unit/general/Models/ActionStoreSpliceTests.swift`,
  `fichero/Tests/Unit/general/Models/ResearchStoreSpliceTests.swift` (written; the Swift tests were not built or
  run).

### A mutator splices

- `observable.kg-store-mutators-splice` — **[OK]** (#7237) the knowledge-graph stores' own mutators splice the
  one row they changed. *Built:* `ClaimStore.delete`, `.link`, `.merge`, `.setCuration` and `.patch`,
  `CitationStore.associate`, `ReferenceStore.runExtractor`, `.patchReference` and `.resolveReference`,
  `InterpretationStore.create` and `.update`. None calls `reload()`; a row absent from the list is left absent, and
  `setCuration` with an ambiguous server count fetches each requested row in the list by id. *Tests:*
  `fichero/Tests/Unit/general/Models/ClaimStoreTests.swift`,
  `fichero/Tests/Unit/general/Models/KGStoreMutatorSpliceTests.swift`,
  `fichero/Tests/Unit/general/Models/InterpretationStoreTests.swift`.
- `observable.action-and-backup-store-mutators-splice` — **[PARTIAL]** (#7238) `ActionStore.createAction`,
  `.deleteAction` and `.importAction`, `BackupStore.create` and `.delete`, `AuditStore.undo`,
  `BatchStore.runFolderBatch` and `WorkspaceStore.save` splice the one row they changed.
  **Built 2026-12-15 (#7238), tag to change at landing:** all eight. `GET /api/actions/audit` takes repeated `ids`; `AuditStore.undo` reads the step and the row the undo wrote (the
  answer's `audit_id`) in one request, replaces the step where it is and puts the new row first. *Tests:*
  `fichero-server/tests/unit/api/test_action_undo.py::TestAuditLogEndpoint::test_ids_answer_only_the_named_rows`,
  `fichero/Tests/Unit/general/Models/AuditStoreTests.swift` (written; the Swift tests were not built or run).
- `observable.people-and-library-store-mutators-splice` — **[PARTIAL]** (#7239) `UsersStore.createUser`,
  `.createInvite`, `.setActive` and `.revokeInvite`, `KnownLibraryRegistryStore.remove` and `.noteOpenedLibrary`,
  `KeptExportStore.preview` and `ModelsWindowStore.addByAddress` splice the one row they changed.
  **Built 2026-12-15 (#7239), tag to change at landing:** all eight. `GET /api/recipes/candidates` takes repeated `keys` (bookmark keys); `addByAddress` hands the key the add
  answers to `ModelFinderStore.splice(bookmarkKey:)`, which reads that one card, replaces it where it is listed or
  adds it after the others. A new card's place by the engine's order, and the other cards' ranks, are applied at
  the next read of the list. *Tests:*
  `fichero-server/tests/unit/recipes/test_add_model_by_id_or_url_6588.py::test_the_candidates_list_answers_only_the_card_of_a_named_bookmark_key`,
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowAddByAddressSpliceTests.swift` (written; the Swift
  tests were not built or run).
- `observable.store-mutator-updates-in-place` — **[PARTIAL]** (#7261) every non-private method of a store, other
  than its load, reload and refresh family, updates the item it changed in place: it never calls its own reload and
  never reassigns the whole collection. The rule is structural (every method is scanned whatever its name) and new
  debt cannot land. *Built:* the scan and its allowlist (`scripts/check_store_wholesale_reload.py`,
  `scripts/store_wholesale_reload_allowlist.json`); `ArtifactStore.delete` and `.update`, `AnnotationStore`'s five
  mutators, `NoteStore`'s seven, `DocumentStore.createFolder`.
  **Built 2026-12-15 (#7261), tag to change at landing:** the mutators of Stages 2 and 3 splice. The allowlist
  holds `by-design` entries only, and the scan fails on an entry of class `violation`. *Tests:*
  `fichero-server/tests/unit/scripts/test_check_store_wholesale_reload.py::test_a_violation_entry_fails`,
  `fichero-server/tests/unit/scripts/test_check_store_wholesale_reload.py::test_real_allowlist_holds_only_by_design_entries`,
  `fichero/Tests/Unit/general/Models/SidebarInPlaceChangeTests.swift`.

### Every operation has its store

- `data.store-wraps-app-endpoints` — **[PARTIAL]** (#8141) every operation the app's views reach has a store
  accessor, and an operation no view reaches says so. *Built:* `scripts/check_endpoint_coverage_matrix.py` holds the
  operations no Swift code names to a ledger (`scripts/check_endpoint_coverage_matrix_known_gaps.json`) in which every
  entry has a class (`app-todo`, `not-for-app`, `merge`, `remove`) and the fields that class needs
  (`TestEveryLedgerEntryHasAClassAndItsFields`); the guard exits 0. *Not built:* the 109 `app-todo` entries have no
  store accessor yet, so no view reaches them, and the 57 `merge` and 73 `remove` routes are still served; all are
  open under #8141. Entries per ledger area, as `app-todo`/`merge`/`remove` (2026-12-27): activity 1/19/0, explore
  18/0/0, export 6/5/0, integrations 0/0/4, interpretation 16/0/0, knowledge 5/7/0, library 4/0/16, models 10/12/6,
  readings 14/1/1, recipes 6/2/8, search 0/2/4, segments 3/3/0, sharing 13/0/1, sources 11/6/8, system 2/0/25
  (`scripts/check_endpoint_coverage_matrix.py --todo --area <area>` lists one area). Every `app-todo` entry names a
  surface that is only drafted in its own spec. *Built (#8141, first slice):* `PUT /api/activity/jobs/paused` is a second
  route to the pause `ActivityStore.setBackgroundMode` already gives, so the ledger classes it `merge` into
  `PUT /api/activity/jobs/mode`; no second accessor.

### Knowledge-graph panes (tier 6 work in this milestone)

- `observable.claim-store-scope-is-per-window` — **[PARTIAL]** (#8142) two windows on one library each hold their
  own claim scope and claims, so one window's entity focus never replaces the other's rows. Today `ClaimStore` is
  one instance per library (`LibraryManager`) with one `scope`. Still wanted: it is a wrong-data fault, not a
  refactor. *Built:* `ClaimStore` is still one instance per library, but it keeps the rows of every scope it loaded
  (`claims(for:)`); the entity digest reads its own entity's scope, the mutators and the `deleted` event splice every
  loaded scope, and `reload()` re-reads every loaded scope. `claims` and `scope` still name the scope loaded last,
  also when a load is served from the cache. At most `ClaimStore.maxLoadedScopes` (8) scopes are kept; the least
  recently used is dropped. *Tests:* `ClaimStoreGraphTests.testTwoScopesLoadedAtOnceEachReadTheirOwnClaims`,
  `ClaimStoreGraphTests.testACachedLoadMakesItsScopeCurrent`,
  `ClaimStoreGraphTests.testTheLeastRecentlyUsedScopeIsEvictedBeyondTheCap`,
  `ClaimStoreRoutingTests.testEntityDigestReadsItsOwnScopeNotTheLastLoadedOne`. The Swift tests were not built or run.
  *Built (#8142):* the library's claims pane, narrowed to an entity, reads `claims(for: .entity(id))` too
  (`ClaimStoreRoutingTests.testClaimsPaneReadsItsOwnEntityScopeNotTheLastLoadedOne`); no view reads `claims` for its rows.
- `observable.kg-web-pane-refreshes-on-mutation` — **[PARTIAL]** (#1857) `DocumentKGWebPane` observes the claim and
  entity stores' change token and, when a merge, split, edit or delete lands from any window, re-injects through its
  JS API with no page reload. Today the pane reacts to selection, route and theme only. Still wanted: the pane is
  the one knowledge-graph surface that goes stale after a merge. *Built:* the Reader page swaps its entities and
  claims in place on `window.fichero.refreshKnowledge` (`document_view.html`, proved by
  `tests/unit/api/test_reader_refresh_knowledge.py`); `DocumentKGWebPaneCoordinatorMacOS.followKnowledgeStores`
  observes `claimStore.changeToken` and `entityStore.rowsRevision` and, 300 ms after the last change, evaluates
  `DocumentKGPaneRoute.refreshKnowledgeScript` once, never `webView.reload()`
  (`DocumentKGPaneRouteTests.testKnowledgeMutationRefreshesThePageInPlace`, a source check; the Swift tests were not
  built or run). *Not built:* the "single click selects, double click opens" comment on #1857.

### Acceptance (end to end, on a scratch library)

1. Two windows on one library: delete an artifact in one, and the other drops that row in place, keeps its
   selection, and makes no re-fetch of the document's other rows.
2. A recipe run on a ten-page document: each page's segments event is published as that page is written.
3. `scripts/check_view_endpoint_access.py`, `scripts/check_swift_hand_rolled_urls.py` and
   `scripts/check_endpoint_coverage_matrix.py` each report nothing beyond their baselines, and
   `scripts/check_store_wholesale_reload.py` reports no `violation` entry left in its allowlist.

## Build order

Not here: what the Source pane draws from a segments event (`source/segment-editor.md`,
`source.segment.live-during-a-run`); the sidebar's own delete, import and rename faults (`ui/sidebar-crud.md`); the
transport a change event rides on (`transport/transport-http-uds.md`, `transport.event-delivery`).

No step adds a second path: each keeps one route and removes the other in the same change.

### Stage 1 — One path for one job

#### Step 1.1 — a segment edit refreshes by the change stream alone (#7232)
- Behaviours: `observable.one-refresh-route`
- Tests: fichero/Tests/Unit/general/Models/OneRefreshRouteScanTests.swift, fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift
- Size: M

#### Step 1.2 — the Inspector's KG section reads claims from ClaimStore alone (#3186)
- Behaviours: `observable.inspector-kg-section-reads-claim-store`
- Tests: fichero/Tests/Unit/general/Views/Inspector/KnowledgeGraphInspectorSectionTests.swift, fichero/Tests/Unit/general/Models/ClaimStoreGraphTests.swift
- Size: M

#### Step 1.3 — each font file comes through the generated client (#5263)
- Behaviours: `observable.fonts-fetched-through-the-generated-client`
- Tests: fichero-server/tests/unit/api/test_bundled_fonts.py, fichero/Tests/Unit/general/Models/BundledFontsTests.swift
- Size: S

#### Step 1.4 — the guardrails name this spec and the architecture document goes (#7233)
- Behaviours: `observable.one-rule-document`
- Tests: to add in fichero-server/tests/unit/scripts/test_guardrails_scan_floor.py: both scans' rule path is this spec and no file names the removed document
- Size: S

### Stage 2 — A change names its rows, and a store splices them

#### Step 2.1 — every domain's change event names its item ids (#4427)
- Behaviours: `observable.change-events-carry-item-ids`
- Tests: fichero-server/tests/unit/api/test_change_stream_segment_ids.py, fichero-server/tests/unit/api/test_routes_artifacts.py
- Size: M

#### Step 2.2 — the artifact, annotation and note stores splice a created or updated event (#7234)
- Behaviours: `observable.document-scoped-stores-splice-events`
- Tests: fichero/Tests/Unit/general/Models/ArtifactStoreTests.swift
- Depends on: 2.1
- Size: M

#### Step 2.3 — the claim, citation, reference and interpretation stores splice an event (#7235)
- Behaviours: `observable.kg-stores-splice-events`
- Tests: fichero/Tests/Unit/general/Models/KGStoreEventSpliceTests.swift, fichero/Tests/Unit/general/Models/CitationStoreSpliceTests.swift
- Depends on: 2.1
- Size: M

#### Step 2.4 — no apply reloads a scope: the action and research stores splice, the allowlist holds no apply (#7236)
- Behaviours: `observable.change-stream-applies-granularly`
- Tests: fichero-server/tests/unit/scripts/test_check_store_wholesale_reload.py
- Depends on: 2.2, 2.3
- Size: S

### Stage 3 — Every mutator splices

#### Step 3.1 — the knowledge-graph stores' mutators splice (#7237)
- Behaviours: `observable.kg-store-mutators-splice`
- Tests: to add in fichero/Tests/Unit/general/Models/ClaimStoreTests.swift: setCuration and patch change one row with no reload
- Size: M

#### Step 3.2 — the action, backup, audit, batch and workspace stores' mutators splice (#7238)
- Behaviours: `observable.action-and-backup-store-mutators-splice`
- Tests: to add in fichero/Tests/Unit/general/Models/ActionStoreTests.swift: a created action is one inserted row with no reload
- Size: M

#### Step 3.3 — the users, known-library, kept-export and models-window stores' mutators splice (#7239)
- Behaviours: `observable.people-and-library-store-mutators-splice`
- Tests: to add in fichero/Tests/Unit/general/Models/UsersStoreErrorTests.swift: setActive changes one row with no reload
- Size: M

#### Step 3.4 — the allowlist's violations are zero and the scan refuses a new one (#7261)
- Behaviours: `observable.store-mutator-updates-in-place`
- Tests: fichero-server/tests/unit/scripts/test_check_store_wholesale_reload.py
- Depends on: 2.4, 3.1, 3.2, 3.3
- Size: S

### Stage 4 — Every operation has its store

#### Step 4.1 — the store-missing operations are sorted: engine-only says why, the rest are wrapped (#8141)
- Behaviours: `data.store-wraps-app-endpoints`
- Tests: fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- Size: M

### Stage 5 — Knowledge-graph panes (tier 6 work in this milestone)

#### Step 5.1 — each window holds its own claim scope (#8142)
- Behaviours: `observable.claim-store-scope-is-per-window`
- Tests: fichero/Tests/Unit/general/Models/ClaimStoreRoutingTests.swift, fichero/Tests/Unit/general/Models/ClaimStoreGraphTests.swift
- Depends on: 1.2
- Size: M

#### Step 5.2 — the KG web pane re-injects on a claim or entity change, with no page reload (#1857)
- Behaviours: `observable.kg-web-pane-refreshes-on-mutation`
- Tests: to add in fichero/Tests/Unit/general/Models/DocumentKGPaneRouteTests.swift: one evaluateJavaScript refresh and no page reload
- Depends on: 5.1
- Size: S

## Test matrix

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Guardrail (Swift source scan) | y | no view calls the transport; no hand-built engine path | `scripts/check_view_endpoint_access.py`, `scripts/check_swift_hand_rolled_urls.py` |
| Guardrail (Swift source scan) | y | a store mutator never reloads or reassigns wholesale | `scripts/check_store_wholesale_reload.py`, `fichero-server/tests/unit/scripts/test_check_store_wholesale_reload.py` |
| Guardrail (contract scan) | y | the store-missing count only shrinks | `scripts/check_endpoint_coverage_matrix.py` |
| Pure rule (Swift) | y | splice in place, one batched catch-up, stale rows kept | `fichero/Tests/Unit/general/Models/ArtifactStoreTests.swift`, `DocumentStoreCatchUpTests.swift`, `SidebarInPlaceChangeTests.swift`, `StaleDataPolicyTests.swift` |
| Availability (Swift) | n | no surface of its own | n/a |
| Backend (pytest) | y | the event names its ids; one event per page written; the hub's key | `fichero-server/tests/unit/api/test_change_stream_segment_ids.py`, `test_segments_event_per_page_7115.py`, `test_change_hub_key_drift_is_degraded.py` |
| MCP | n | no tool | n/a |
| CLI | n | no command | n/a |
| Click-around (XCUITest, Mac) | n | two-window selection is Acceptance 1, run by hand until the two-window harness exists (`testing/ui-test-harness.md`) | n/a |
| iPhone, iPad | n | the same stores; no touch path of its own | n/a |
| Load | n | the burst is pinned by the catch-up test | n/a |

Hard-gate: `observable.views-never-call-endpoints-directly` and `observable.store-mutator-updates-in-place` (both
scans run in the `check_*.py` sweep).

## Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual | n | nothing a person is told: lists stay put and stay current |
| Contributor | developer docs | y | `docs/contributor_manual/guide/13-swiftui-standards.md` and this spec |
| AI / agent | MCP tool description | n | n/a |
| Scripter | CLI `--help` | n | n/a |
| Reference | capability reference | n | n/a |

## Answered questions

- The engine adds item ids to change events; the client does not re-fetch a scope to find one row (design lead,
  2026-10-04). Step 2.1.
- A refresh inside a loop is fixed where it is found; a standing scan is added only if it recurs (2026-10-04). It
  was fixed (`observable.no-per-item-refresh-loop`).
- The architecture document was kept as history beside this spec (2026-10-04); one spec per feature now, so it is
  removed in Step 1.4 (manager, this review).
- `SearchStore` replacing its whole `results` on a new search or a resync is by design (2026-09-18).
- Every store is held to the splice rule, small lists included: the standing rule has no size exception, and a
  second class of store would need its own scan (manager, this review).

## Decisions

- 2026-12-01 owner: q.31 Do the engine milestones join tier 1 of the build order? Answer: Approved in intent: observable-data-layer, audited-action-layer, engine-startup-lifecycle, importer and undo-trash-rollback. undo-trash-rollback folds the safety specs into one current spec. segment-representations: slice 0 is approved; it may merge into source-model. (moved from the questions list, #8514)
- undated manager (#6309): observable-data-layer is first: live updates that reach every window; every pane the source model fills reads through it. (moved from the old build order, §In order, #8514)

## Open questions for the creative director

1. Step 4.1 (#8141) holds 239 ledger entries in 15 areas and is too large for one step. A behaviour that is not
   [OK] may be in one step only (`scripts/check_spec_build_order_shape.py`), so cutting the step by area needs
   `data.store-wraps-app-endpoints` cut into one behaviour per area. Is it cut so, and is an `app-todo` operation
   wrapped in its store before its surface is built, or with it in the surface's own spec?

Answered 2026-12-06: live updates on a second device belong to the sharing specs, where sync is
built; the sharing spec checks it (it is believed to work). #4427 closes with Step 2.1.
