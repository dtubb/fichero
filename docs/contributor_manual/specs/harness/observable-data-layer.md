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

- `observable.views-never-call-endpoints-directly` — **[PARTIAL]** a view never calls the generated client, opens a raw
  `URLSession`, or constructs a transport service; only a store or a service may. *Pinned:*
  `scripts/check_view_endpoint_access.py` (0 violations, 0 known) and `scripts/check_swift_hand_rolled_urls.py` (no
  literal engine path outside its three baselined WebKit and bookmark sites), both in the `check_*.py` sweep.
  *Tests:* `fichero-server/tests/unit/scripts/test_check_swift_hand_rolled_urls.py`,
  `fichero-server/tests/unit/scripts/test_guardrails_scan_floor.py`. Built note (#8071): the matrix and undo guards also scan `fichero/fichero-core/Sources`. Built note (#8787): the scan-floor rows for `check_dead_files.py` and `check_folder_organization.py` create `fichero/fichero-core/Sources`, which those guards now walk.
  Built note (#8801): the scan pattern is `\b\w*[cC]lient\.api\.`, pinned by `test_the_view_scan_flags_ficheroClient_api_and_apiClient_api_calls` in `test_guardrails_scan_floor.py`; the Inspector's counts, the batch-prepare preview and the sharing card's engine pid read through `FicheroClient+ViewReads.swift`, so the scan reports 0.
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): the scan's pattern is `\bclient\.api\.`, so a call through `ficheroClient.api.` or `apiClient.api.` passes it. `ShareSettingsView+StateManagement.swift` (health pid, pairing code) and `ImageBatchPrepareSheet.swift` call the generated client from a view and the scan reports 0. `test_guardrails_scan_floor.py` pins the scanner's blindness elsewhere, not these. Step 6.1 (#8801); Test (to write) in `fichero-server/tests/unit/scripts/test_guardrails_scan_floor`: `test_the_view_scan_flags_ficheroClient_api_and_apiClient_api_calls`.
- `observable.wholesale-replacement-only-on-identity-change` — **[PARTIAL]** a store replaces its whole published
  collection only when the collection's identity changed: its scope, its query, its sort order, or an explicit
  resync. The allowlist holds these as `by-design` entries (21 at this review), each with a reason naming the axis
  that changed, and refuses one on a single-item verb without that reason. *Pinned:*
  `fichero-server/tests/unit/scripts/test_check_store_wholesale_reload.py::test_by_design_entry_passes_and_is_not_counted_as_debt`,
  `::test_by_design_on_single_item_verb_without_justification_fails`, `::test_stale_by_design_entry_fails`.
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): the allowlist holds 21 `by-design` entries and the three tests pin the allowlist rules, but `EntityStore.apply` (`EntityStore+ChangeEvents.swift`) schedules a scope reload for an `updated`, `merged` or `created` event that names its entities, which is no identity change, and the scan does not read store extension files, so it never saw it. Steps 8.1 (#8824), 8.2, 8.3 (#8826); Test (to write) in `fichero-server/tests/unit/scripts/test_check_store_wholesale_reload`: `test_the_scan_reads_a_stores_extension_files`.
- `observable.no-per-item-refresh-loop` — **[PARTIAL]** a caller never refreshes a store once per changed item. The
  sidebar's catch-up after a burst is one batched fetch and one splice (`DocumentStore.flushPendingPatches`), and a
  batch delete takes its rows out together before the engine is asked and refreshes once, only when the engine kept
  some (`SidebarActions.performDeleteBatch`). *Pinned:*
  `fichero/Tests/Unit/general/Models/DocumentStoreCatchUpTests.swift::testABurstOfChangedDocumentsIsFetchedInOneRequestNamingEveryId`,
  `fichero/Tests/Unit/general/Views/Sidebar/SidebarDeleteTests.swift::aMultiSelectionLeavesTheStoreTogetherBeforeTheEngineIsAsked`,
  `fichero/Tests/Unit/general/Models/SidebarInPlaceChangeTests.swift`. No standing scan for a refresh inside a loop:
  one is added only if the fault comes back.
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): the sidebar part is built and tested (the three tests above). Two loops remain: `SegmentStore.apply` runs one `reread` per named segment and a missing one re-reads the page, and `ArtifactEntityStore.invalidate` fetches once per document (`for id in ids { await fetch(id, forceRefresh: true) }`). Steps 7.9, 7.10, 7.11 (#8822); Test (to write) in `fichero/Tests/Unit/general/Models/ArtifactEntityStoreTests`: `testInvalidatingThreeDocumentsMakesOneRequest`.
- `observable.failed-refresh-keeps-stale-rows` — **[PARTIAL]** a re-fetch that fails never clears rows the store already
  loaded for the same scope; they stay under an error banner. `StaleDataPolicy.onFailure` is the one decision
  (`ignore`, `keepStale`, `clear`) and `ArtifactStore`, `InterpretationStore` and `ObservableDomainStore` route
  through it. *Pinned:* `fichero/Tests/Unit/general/Models/StaleDataPolicyTests.swift`.
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): `ArtifactStore`, `InterpretationStore` and `ObservableDomainStore` route a failure through `StaleDataPolicy` (tested). `ClaimStore.load` writes `claimsByScope[newScope] = []` on a failed read, also for a scope it held, and `ClaimStoreGraphTests` asserts the clearing; `CitationStore` empties all three lists when one read fails; `ResearchStore` clears on a failed read. Steps 7.4, 7.5, 7.7 (#8818); Test (to write) in `fichero/Tests/Unit/general/Models/ClaimStoreGraphTests`: `testAFailedReloadOfALoadedScopeKeepsItsRowsUnderTheErrorBanner`.
- `observable.live-updates-reach-the-window` — **[OK]** the hub emits under the key a window subscribes with; a
  drift is reported, never silent. Owned by `engine.silent.change-hub-key-drift` in
  `source/engine-silent-failures.md`. *Pinned:*
  `fichero-server/tests/unit/api/test_change_hub_key_drift_is_degraded.py`.
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): both reviews agree. `api/change_stream.py` canonicalises the key on emit and subscribe and warns once per pair on drift; `test_change_hub_key_drift_is_degraded.py` (4 tests) asserts it. What a window does with a `stream.gap` frame is the next behaviour.
- `observable.stream-gap-resyncs` **[PARTIAL]** (#8811; found by the 2026-12-27 review) when a slow subscriber's queue overflows, the engine drops events and emits `stream.gap` (`change_stream.py` `type="stream.gap"`); the app routes it to no consumer (`LibraryChangeStream.route`, no `stream.gap` in `fichero/fichero`), so every window stays stale until a reconnect. Wanted: a gap frame makes every consumer re-read what it holds, once. Step 6.11; Test: `fichero/Tests/Unit/general/Transport/LibraryChangeStreamGapTests.swift::testAStreamGapFrameCallsEveryConsumersResync`. Built note (#8811): `LibraryChangeStream.subscribeOnce` resyncs every consumer on a `stream.gap` frame (not yet run green in the builder's Swift suite).
- `observable.segments-appear-as-written` — **[OK]** a producer of a page's segments during a run publishes its
  change event as it writes that page, with the library path set, never once at the end of the run. *Pinned:*
  `fichero-server/tests/unit/api/test_segments_event_per_page_7115.py::test_each_page_a_run_writes_publishes_its_own_segments_event`.
  What the Source pane does with the event is `source.segment.live-during-a-run` in `source/segment-editor.md`, which
  owns the rest of that issue.
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): both reviews agree; `test_segments_event_per_page_7115.py` asserts the first page's event before the second is converted.

### One path for one job

Each of these is two live paths doing one job. The first stage keeps one and deletes the other.

- `observable.one-refresh-route` — **[PARTIAL]** (#7232) a change reaches a store by the change stream and by no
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
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): the two names and `SegmentChangeObserver` are gone (`OneRefreshRouteScanTests` scans for those three names). Two forced reloads remain beside the stream: `CorrectThisLine.save` calls `SegmentStore.load(documentId:force: true)` after `correctLine`, and `ReadingOrderList+Unordered` reloads after an audited edit. Step 7.12 (#8823); Test (a case to add to the existing `fichero/Tests/Unit/general/Models/OneRefreshRouteScanTests.swift`): a scan that no view calls `load(force: true)` after an audited edit.
  Built 2026-12-26: fixtures re-recorded from the engine's answer (#7410); this suite reads them unchanged apart from the statements row, which carries no confidence.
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
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): both reviews agree; `KnowledgeGraphInspectorSectionTests`, `ClaimStoreGraphTests` and `ClaimStoreRoutingTests` exist and assert it (Swift not run in the review).
- `observable.fonts-fetched-through-the-generated-client` — **[PARTIAL]** (#5263) `BundledFonts` lists and fetches
  the bundled faces through the generated operations alone. Today the list goes through `listFontsApiFontsGet` and
  each file through `requestData(path:)` on the url the list names; the engine already declares the font-file reply
  as binary so the generated client can decode it. Kept: the generated operation. Deleted: the `requestData` call.
  *Built:* `BundledFonts` calls `listFontsApiFontsGet` and `fontFileApiFontsNameGet` (body `fontOtf`); no
  `requestData(path:)` remains in `fichero/fichero`.
  *Tests:*
  `fichero-server/tests/unit/api/test_bundled_fonts.py::test_the_font_file_route_declares_a_binary_reply_so_the_generated_client_can_decode_it`.
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): `BundledFonts` calls both generated operations and no `requestData(path` is left, but no test asserts that: `test_bundled_fonts.py` pins the binary schema and `BundledFontsTests` the list parse, and a failed face fetch is skipped silently (`try?`). Steps 6.2 (#8802), 6.10; Test (a case to add to the existing `fichero/Tests/Unit/general/Models/BundledFontsTests.swift`): a source check that `BundledFonts` names no `requestData(path:`. *Built (#8802):* a face that does not answer is logged and listed in `BundledFonts.failedFaces`, nothing is remembered, so the next launch fetches it again. *Tests:* `BundledFontsTests.testBundledFontsNamesNoHandBuiltRequestPath`, `testAFailedFaceFetchIsRecordedAndTheNextLaunchRetriesIt`.
- `observable.one-rule-document` — **[OK]** (#7233) the rule is written in one place, this spec. Today
  `scripts/check_view_endpoint_access.py` and `scripts/check_observer_pattern.py` name
  the removed architecture document as the rule. Kept: this spec. Deleted:
  the architecture document, once both scans name the spec.
  *Built:* both scans' `RULE_DOC` is this spec and the document is deleted.
  *Tests:* `fichero-server/tests/unit/scripts/test_guardrails_scan_floor.py::test_the_view_scans_name_the_spec_as_the_rule`,
  `fichero-server/tests/unit/scripts/test_guardrails_scan_floor.py::test_no_file_names_the_removed_architecture_document`.
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): both reviews agree; `test_guardrails_scan_floor.py` asserts both `RULE_DOC` values and that no file names the removed document.

### A change names its rows

- `observable.change-events-carry-item-ids` — **[PARTIAL]** (#4427) a change event names the items it touched, not
  only their documents, so a store can update those rows alone. *Built:* `ChangeEvent` carries one typed list per
  kind from the one tuple `CHANGE_ID_LISTS` (entity, claim, document, artifact, citation, reference, interpretation,
  segment, pass, note, annotation, action, research), mirrored in `ChangeEvent` on the app side; the artifact, note,
  annotation, action and research routes fill their list, and a scan test fails when an emitter of a domain names no
  row. One exemption: `kg/curation_rules.py` emits `claim.updated` for suppression rules, which are not claim rows,
  so those events carry no `claim_ids`. *Tests:* `fichero-server/tests/unit/api/test_change_stream_segment_ids.py`,
  `fichero-server/tests/unit/api/test_routes_artifacts.py`,
  `fichero/Tests/Unit/general/Transport/ChangeEventIdListsContractTests.swift`.
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): `CHANGE_ID_LISTS` and the typed lists are built and tested for the artifact, note, annotation, action and research routes. The workflow citation emitters (`citations_extract.py` through `_workflow_change_emit.py`) and a page conversion (`segment_conversion.py`) name no ids for what they write (the second review's reading on a stale checkout; step 6.4 confirms it first), a split's new segment ids are not named to the app, and the scan test excludes the documents domain. Steps 6.4 (#8804), 6.5 (#8805); Test (to write) in `fichero-server/tests/unit/api/test_change_stream_segment_ids`: `test_a_split_event_names_the_new_segment_id_and_a_conversion_event_names_each_segment_it_made`.
- `observable.document-scoped-stores-splice-events` — **[PARTIAL]** (#7234) `ArtifactStore`, `AnnotationStore` and
  `NoteStore` apply a `created` or `updated` event by fetching the named rows in one request and splicing them, with
  no scope reload. *Built:* `GET /api/artifacts/`, `/api/notes` and `/api/annotations` take repeated `ids`; each
  store's `apply` drops the rows a `deleted` event names, and fetches and splices (replace in place, or insert a
  row of the current scope) the rows a `created` or `updated` event names; an event that names no row changes
  nothing. *Tests:* `fichero/Tests/Unit/general/Models/ArtifactStoreTests.swift::testAnUpdatedEventSplicesTheNamedRowFromOneByIdsFetch`,
  `fichero/Tests/Unit/general/Models/NoteStoreTests.swift::testACreatedEventFetchesTheNamedNoteByIdAndSplicesIt`,
  `fichero/Tests/Unit/general/Models/AnnotationStoreTests.swift::testACreatedEventFetchesTheNamedAnnotationByIdAndSplicesIt`.
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): the happy paths are tested. `ArtifactStore.apply` takes every named artifact when the event's documents include this one, so a recipe over documents A and B adds B's artifacts to A's list; a filtered note list rejects a new matching note; an annotation merge is ignored and the readers force a scope reload on the annotation token (`DocumentTextReader.swift`, `PDFPageWithToolbar.swift`). Steps 7.1, 7.2, 7.3 (#8814); Test (to write) in `fichero/Tests/Unit/general/Models/ArtifactStoreTests`: `testAMixedDocumentEventAddsOnlyTheRowsOfTheCurrentDocument`.
- `observable.kg-stores-splice-events` — **[PARTIAL]** (#7235) `ClaimStore`, `CitationStore`, `ReferenceStore` and
  `InterpretationStore` apply a `created`, `updated`, `merged` or `linked` event to the named rows alone. *Built:*
  an event carries `row_kind`; the claim, citation, reference, interpretation and action lists take repeated `ids`;
  each store's `apply` fetches the named ids in one request and splices them, and removes the ids a `deleted` event
  names (a `merged` event also drops the named ids the server no longer returns). `CitationStore` has one `row_kind`
  ("citation") for inbound, outbound and usage rows. `kg/curation_rules.py` emits `claim.updated`
  without `claim_ids` on purpose, so `ClaimStore` only bumps `changeToken` for it. *Tests:*
  `fichero/Tests/Unit/general/Models/CitationStoreSpliceTests.swift`,
  `fichero/Tests/Unit/general/Models/KGStoreEventSpliceTests.swift::testAnUpdatedEventForOneClaimChangesOneRowAndMakesNoScopeFetch`,
  `::testAnUpdatedEventSplicesTheNamedReferencesFromOneByIdsFetch`,
  `::testAnUpdatedEventSplicesTheNamedInterpretationsFromOneByIdsFetch` (the last file written; its Swift tests were
  not built or run).
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): built and tested for the claim, reference and interpretation lists. Open: (1) `GET /api/documents/{id}/citations?ids=` answers a server error for a linked reference (`self=None` into a required field), so a reference event leaves the bibliography stale (step 6.3, #8803); (2) `CitationStore` keeps a reassigned row in its old list (step 7.4); (3) `ClaimSplice` replaces a claim in the list of the entity it left (step 7.6, #8817). The curation-rule `claim.updated` event with no `claim_ids` is not a fault: it is a deliberate token-only change (Decisions, 2026-12-27), pinned by step 6.6; Test (to write) in `fichero/Tests/Unit/general/Models/KGStoreEventSpliceTests`: `testACurationRuleEventBumpsTheTokenAndFetchesNothing`. *Built (#8806):* `KGStoreEventSpliceTests.testACurationRuleEventBumpsTheTokenAndFetchesNothing` pins it.
- `observable.change-stream-applies-granularly` — **[PARTIAL]** (#7236) no store's `apply(_:)` reloads its scope for
  an event that names its rows. The last two, `ActionStore.apply` and `ResearchStore.apply`, splice, and the
  allowlist holds no `apply` entry. *Built:* research events splice by `row_kind` (project, plan, task, step, source,
  note, checklist); `fichero-server/tests/unit/scripts/test_check_store_wholesale_reload.py::test_real_allowlist_holds_no_apply_entry`
  holds the allowlist. *Tests:* `fichero/Tests/Unit/general/Models/ActionStoreSpliceTests.swift`,
  `fichero/Tests/Unit/general/Models/ResearchStoreSpliceTests.swift` (written; the Swift tests were not built or
  run).
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): `ActionStore` and `ResearchStore` splice and the allowlist holds no `apply` entry (`test_real_allowlist_holds_no_apply_entry`), but `EntityStore.apply` still schedules a scope reload, `ResearchStore` ignores a step or project update beyond its token, and `ActionStore.apply` re-reads its derived lists after every splice, with a stale comment naming `scheduleReload`. Steps 6.7, 8.1 (#8824); Test (to write): `a new `EntityStoreSpliceTests` file beside `EntityStoreTests`, `testAnUpdatedEventMakesOneByIdsRequestAndNoScopeReload`. *Built (#8807):* `ActionStore.apply` re-reads categories only when a spliced row names a category not held (or a delete removed the last row of one) and recent actions only when a held recent row changed or a spliced row was used; `testASplicedActionEventMakesNoCategoriesOrRecentActionsRequestWhenTheyCannotChange`.

### A mutator splices

- `observable.kg-store-mutators-splice` — **[PARTIAL]** (#7237) the knowledge-graph stores' own mutators splice the
  one row they changed. *Built:* `ClaimStore.delete`, `.link`, `.merge`, `.setCuration` and `.patch`,
  `CitationStore.associate`, `ReferenceStore.runExtractor`, `.patchReference` and `.resolveReference`,
  `InterpretationStore.create` and `.update`. None calls `reload()`; a row absent from the list is left absent, and
  `setCuration` with an ambiguous server count fetches each requested row in the list by id. *Tests:*
  `fichero/Tests/Unit/general/Models/ClaimStoreTests.swift`,
  `fichero/Tests/Unit/general/Models/KGStoreMutatorSpliceTests.swift`,
  `fichero/Tests/Unit/general/Models/InterpretationStoreTests.swift`. Updated #8898: `ReferenceStore.patchReference` takes the generated `ReferencePatchRequest`.
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): the claim, citation and interpretation mutators are built and tested (`ClaimStoreTests`, `KGStoreMutatorSpliceTests`, `InterpretationStoreTests`). `ReferenceStore.runExtractor` and `.resolveReference` drop the engine's returned metadata and the PATCH test seeds no row. Step 7.8 (#8819); Test (to write) in `fichero/Tests/Unit/general/Models/KGStoreMutatorSpliceTests`: `testRunExtractorSplicesTheReturnedReferencesFromSeededRows`.
- `observable.action-and-backup-store-mutators-splice` — **[PARTIAL]** (#7238) `ActionStore.createAction`,
  `.deleteAction` and `.importAction`, `BackupStore.create` and `.delete`, `AuditStore.undo`,
  `BatchStore.runFolderBatch` and `WorkspaceStore.save` splice the one row they changed.
  **Built 2026-12-15 (#7238):** all eight. `GET /api/actions/audit` takes repeated `ids`; `AuditStore.undo` reads the step and the row the undo wrote (the
  answer's `audit_id`) in one request, replaces the step where it is and puts the new row first. *Tests:*
  `fichero-server/tests/unit/api/test_action_undo.py::TestAuditLogEndpoint::test_ids_answer_only_the_named_rows`,
  `fichero/Tests/Unit/general/Models/AuditStoreTests.swift` (written; the Swift tests were not built or run).
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): all eight are built; six are tested (`StoreMutatorSpliceTests`, `AuditStoreTests`, `BatchStoreTests`, `test_action_undo.py::TestAuditLogEndpoint::test_ids_answer_only_the_named_rows`). No test asserts `importAction` or `WorkspaceStore.save` splices one row. Step 6.8 (#8808); Test (to write) in `fichero/Tests/Unit/general/Models/StoreMutatorSpliceTests`: `testImportActionSplicesOneRowWithNoListRequest`.
- `observable.people-and-library-store-mutators-splice` — **[PARTIAL]** (#7239) `UsersStore.createUser`,
  `.createInvite`, `.setActive` and `.revokeInvite`, `KnownLibraryRegistryStore.remove` and `.noteOpenedLibrary`,
  `KeptExportStore.preview` and `ModelsWindowStore.addByAddress` splice the one row they changed.
  **Built 2026-12-15 (#7239):** all eight. `GET /api/recipes/candidates` takes repeated `keys` (bookmark keys); `addByAddress` hands the key the add
  answers to `ModelFinderStore.splice(bookmarkKey:)`, which reads that one card, replaces it where it is listed or
  adds it after the others. A new card's place by the engine's order, and the other cards' ranks, are applied at
  the next read of the list. *Tests:*
  `fichero-server/tests/unit/recipes/test_add_model_by_id_or_url_6588.py::test_the_candidates_list_answers_only_the_card_of_a_named_bookmark_key`,
  `fichero/Tests/Unit/general/Views/ModelsWindow/ModelsWindowAddByAddressSpliceTests.swift` (written; the Swift
  tests were not built or run).
  Also pinned (#9401): a model added by address is placed on Hugging Face Jobs and shows the card's licence name, in the same file.
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): all eight are built; five are tested (`UsersStoreSpliceTests` for the four users mutators, `ModelsWindowAddByAddressSpliceTests`, `test_add_model_by_id_or_url_6588.py`). No test asserts `KnownLibraryRegistryStore.remove`, `.noteOpenedLibrary` or `KeptExportStore.preview` change one row. Step 6.9 (#8809); Test (to write): `a new `KnownLibraryRegistryStoreSpliceTests` file under `fichero/Tests/Unit/general/Models/`, `testRemoveDropsOneEntryWithNoRefresh`.
- `observable.store-mutator-updates-in-place` — **[PARTIAL]** (#7261) every non-private method of a store, other
  than its load, reload and refresh family, updates the item it changed in place: it never calls its own reload and
  never reassigns the whole collection. The rule is structural (every method is scanned whatever its name) and new
  debt cannot land. *Built:* the scan and its allowlist (`scripts/check_store_wholesale_reload.py`,
  `scripts/store_wholesale_reload_allowlist.json`); `ArtifactStore.delete` and `.update`, `AnnotationStore`'s five
  mutators, `NoteStore`'s seven, `DocumentStore.createFolder`.
  **Built 2026-12-15 (#7261):** the mutators of Stages 2 and 3 splice. The allowlist
  holds `by-design` entries only, and the scan fails on an entry of class `violation`. *Tests:*
  `fichero-server/tests/unit/scripts/test_check_store_wholesale_reload.py::test_a_violation_entry_fails`,
  `fichero-server/tests/unit/scripts/test_check_store_wholesale_reload.py::test_real_allowlist_holds_only_by_design_entries`,
  `fichero/Tests/Unit/general/Models/SidebarInPlaceChangeTests.swift`.
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): the scan reports 0 `violation` entries and `test_a_violation_entry_fails` and `test_real_allowlist_holds_only_by_design_entries` assert the allowlist, but the scan reads a store's main file only, so `EntityStore+Mutations.swift` and `EntityStore+Loading.swift` (which reload held scopes, and `EntityStoreTests` requires another inspector GET) are unseen. Steps 8.3 (#8826); Test (to write) in `fichero-server/tests/unit/scripts/test_check_store_wholesale_reload`: `test_the_scan_reads_a_stores_extension_files`.
- `observable.entity-store-mutators-splice` **[PARTIAL]** (#8825; found by the 2026-12-27 review) `EntityStore`'s mutators splice the one entity they changed and reload no held scope, as every other store's do. Built: the local delete prunes in place through `removeEntitiesEverywhere`. Not built: the other mutators in `EntityStore+Mutations.swift` re-read the inspector scope. Step 8.2; Test (to write) in `fichero/Tests/Unit/general/Models/EntityStoreTests`: `testAMutatorChangesOneRowAndMakesNoInspectorReload` (the test that requires another inspector GET is changed with the code).

### Every operation has its store

- `data.store-wraps-app-endpoints` — **[PARTIAL]** (#8141) every operation the app's views reach has a store
  accessor, and an operation no view reaches says so. *Built:* `scripts/check_endpoint_coverage_matrix.py` holds the
  operations no Swift code names to a ledger (`scripts/check_endpoint_coverage_matrix_known_gaps.json`) in which every
  entry has a class (`app-todo`, `not-for-app`, `merge`, `remove`) and the fields that class needs
  (`TestEveryLedgerEntryHasAClassAndItsFields`); the guard exits 0. *Not built:* the 107 `app-todo` entries have no
  store accessor yet, so no view reaches them, and the 57 `merge` and 73 `remove` routes are still served; all are
  open under #8141. Entries per ledger area, as `app-todo`/`merge`/`remove` (2026-12-27): activity 1/19/0, explore
  18/0/0, export 6/5/0, integrations 0/0/4, interpretation 16/0/0, knowledge 5/7/0, library 4/0/16, models 8/12/6,
  readings 14/1/1, recipes 6/2/8, search 0/2/4, segments 3/3/0, sharing 13/0/1, sources 11/6/8, system 2/0/25
  (`scripts/check_endpoint_coverage_matrix.py --todo --area <area>` lists one area). Every `app-todo` entry names a
  surface that is only drafted in its own spec. *Built (#8141, first slice):* `PUT /api/activity/jobs/paused` is a second
  route to the pause `ActivityStore.setBackgroundMode` already gives, so the ledger classes it `merge` into
  `PUT /api/activity/jobs/mode`; no second accessor.
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): the ledger and its class test are built (`TestEveryLedgerEntryHasAClassAndItsFields`); the guard exits 0. The ledger today: 107 `app-todo`, 57 `merge`, 73 `remove`, 56 `not-for-app` (the 109 above was a stale count). Cut by area (Decisions, 2026-12-27): the `merge` and `remove` routes go in Steps 9.1 to 9.13, one behaviour per area below; an `app-todo` operation is wrapped by the spec its ledger entry names, with its surface. This behaviour is met when the ledger holds no `merge` or `remove` entry and every `app-todo` entry names an existing spec. Step 9.14 (#8856); Test (to write) in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix`: `test_every_app_todo_entry_names_an_existing_spec_and_no_merge_or_remove_entry_is_left`.
- `data.store-wraps.activity` **[PARTIAL]** (#8829) the `activity` area's second routes are merged or removed: merge 19 ledger entries in `scripts/check_endpoint_coverage_matrix_known_gaps.json`, with the OpenAPI, CLI and MCP surfaces they feed. Step 9.1; Test (to write) in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix`: `test_no_ledger_entry_of_area_activity_is_merge_or_remove`.
- `data.store-wraps.export` **[PARTIAL]** (#8830) the `export` area's second routes are merged or removed: merge 5 ledger entries in `scripts/check_endpoint_coverage_matrix_known_gaps.json`, with the OpenAPI, CLI and MCP surfaces they feed. Step 9.2; Test (to write) in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix`: `test_no_ledger_entry_of_area_export_is_merge_or_remove`.
- `data.store-wraps.integrations` **[PARTIAL]** (#8831) the `integrations` area's second routes are merged or removed: remove 4 ledger entries in `scripts/check_endpoint_coverage_matrix_known_gaps.json`, with the OpenAPI, CLI and MCP surfaces they feed. Step 9.3; Test (to write) in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix`: `test_no_ledger_entry_of_area_integrations_is_merge_or_remove`.
- `data.store-wraps.knowledge` **[PARTIAL]** (#8833) the `knowledge` area's second routes are merged or removed: merge 7 ledger entries in `scripts/check_endpoint_coverage_matrix_known_gaps.json`, with the OpenAPI, CLI and MCP surfaces they feed. Step 9.4; Test (to write) in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix`: `test_no_ledger_entry_of_area_knowledge_is_merge_or_remove`.
- `data.store-wraps.library` **[PARTIAL]** (#8834) the `library` area's second routes are merged or removed: remove 16 ledger entries in `scripts/check_endpoint_coverage_matrix_known_gaps.json`, with the OpenAPI, CLI and MCP surfaces they feed. Step 9.5; Test (to write) in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix`: `test_no_ledger_entry_of_area_library_is_merge_or_remove`.
- `data.store-wraps.models` **[PARTIAL]** (#8835) the `models` area's second routes are merged or removed: merge 12, remove 6 ledger entries in `scripts/check_endpoint_coverage_matrix_known_gaps.json`, with the OpenAPI, CLI and MCP surfaces they feed. Step 9.6; Test (to write) in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix`: `test_no_ledger_entry_of_area_models_is_merge_or_remove`.
- `data.store-wraps.readings` **[PARTIAL]** (#8837) the `readings` area's second routes are merged or removed: merge 1, remove 1 ledger entries in `scripts/check_endpoint_coverage_matrix_known_gaps.json`, with the OpenAPI, CLI and MCP surfaces they feed. Step 9.7; Test (to write) in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix`: `test_no_ledger_entry_of_area_readings_is_merge_or_remove`.
- `data.store-wraps.recipes` **[PARTIAL]** (#8841) the `recipes` area's second routes are merged or removed: merge 2, remove 8 ledger entries in `scripts/check_endpoint_coverage_matrix_known_gaps.json`, with the OpenAPI, CLI and MCP surfaces they feed. Step 9.8; Test (to write) in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix`: `test_no_ledger_entry_of_area_recipes_is_merge_or_remove`.
- `data.store-wraps.search` **[PARTIAL]** (#8844) the `search` area's second routes are merged or removed: merge 2, remove 4 ledger entries in `scripts/check_endpoint_coverage_matrix_known_gaps.json`, with the OpenAPI, CLI and MCP surfaces they feed. Step 9.9; Test (to write) in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix`: `test_no_ledger_entry_of_area_search_is_merge_or_remove`.
- `data.store-wraps.segments` **[PARTIAL]** (#8849) the `segments` area's second routes are merged or removed: merge 3 ledger entries in `scripts/check_endpoint_coverage_matrix_known_gaps.json`, with the OpenAPI, CLI and MCP surfaces they feed. Step 9.10; Test (to write) in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix`: `test_no_ledger_entry_of_area_segments_is_merge_or_remove`.
- `data.store-wraps.sharing` **[PARTIAL]** (#8852) the `sharing` area's second routes are merged or removed: remove 1 ledger entries in `scripts/check_endpoint_coverage_matrix_known_gaps.json`, with the OpenAPI, CLI and MCP surfaces they feed. Step 9.11; Test (to write) in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix`: `test_no_ledger_entry_of_area_sharing_is_merge_or_remove`.
- `data.store-wraps.sources` **[PARTIAL]** (#8854) the `sources` area's second routes are merged or removed: merge 6, remove 8 ledger entries in `scripts/check_endpoint_coverage_matrix_known_gaps.json`, with the OpenAPI, CLI and MCP surfaces they feed. Step 9.12; Test (to write) in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix`: `test_no_ledger_entry_of_area_sources_is_merge_or_remove`.
- `data.store-wraps.system` **[PARTIAL]** (#8855) the `system` area's second routes are merged or removed: remove 25 ledger entries in `scripts/check_endpoint_coverage_matrix_known_gaps.json`, with the OpenAPI, CLI and MCP surfaces they feed. Step 9.13; Test (to write) in `fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix`: `test_no_ledger_entry_of_area_system_is_merge_or_remove`.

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
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): built as written: a per-scope cache (`claims(for:)`, 8 scopes, least recently used dropped) and the digest and claims pane read their own scope. Not enforced: a window's scope can be evicted by another window's loads (`ClaimStoreGraphTests` asserts the eviction), and nothing stops a new view reading `claims`. Step 8.5 (#8828); Test (to write) in `fichero/Tests/Unit/general/Models/ClaimStoreGraphTests`: `testAPinnedScopeSurvivesNineLoads`.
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
  Done-check 2026-12-27 (read at `371103e10b`, rechecked in the code at `1d6d2067a6`): the page side is built and tested (`test_reader_refresh_knowledge.py`, 4 tests). The Swift side (`followKnowledgeStores`, 300 ms debounce, one `refreshKnowledgeScript`) is built, but `DocumentKGPaneRouteTests.testKnowledgeMutationRefreshesThePageInPlace` is a source-string check that proves no call count or debounce, and an entity split event is not acted on (`EntityStore.apply`). The "single click selects" comment on #1857 is not part of this behaviour. Step 8.4 (#8827); Test (to write) in `fichero/Tests/Unit/general/Models/DocumentKGPaneRouteTests`: `testAClaimTokenBumpMakesOneRefreshScriptAfter300msAndNoReload`.

### Acceptance (end to end, on a scratch library)

1. Two windows on one library: delete an artifact in one, and the other drops that row in place, keeps its
   selection, and makes no re-fetch of the document's other rows.
2. A recipe run on a ten-page document: each page's segments event is published as that page is written.
3. `scripts/check_view_endpoint_access.py`, `scripts/check_swift_hand_rolled_urls.py` and
   `scripts/check_endpoint_coverage_matrix.py` each report nothing beyond their baselines, and
   `scripts/check_store_wholesale_reload.py` reports no `violation` entry left in its allowlist.


## Family

The milestone `observable-data-layer` holds this one spec; its index is this file.

- `harness/observable-data-layer.md`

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

- 2026-12-27 manager (done-check, answered here as engineering): the curation-rule `claim.updated` events (`kg/curation_rules.py`) are a **deliberate token-only change**. A suppression rule is not a claim row, so the event carries rule ids in `target_ids` and no `claim_ids`, and `ClaimStore` bumps `changeToken` and fetches nothing. The two sections that disagreed (2.1 "exemption", 2.3 "not built") are settled by this line; step 6.6 pins it (`observable.kg-stores-splice-events`).
- 2026-12-27 manager: Step 4.1 is cut by ledger area, with one behaviour per area (`data.store-wraps.<area>`), so each area is one small step in `Plan steps` (`data.store-wraps-app-endpoints`). An `app-todo` operation is wrapped by its owning spec, in the same step as its surface: every ledger entry already names that spec (its `spec` field), and wrapping a store with no surface is the dead code this layer exists to avoid. This spec owns the `merge` and `remove` routes and the ledger's honesty (Step 9.14).
- 2026-12-27 manager: a failed re-fetch of a scope the store already holds keeps its rows under the error banner, in every store, not only the three on `StaleDataPolicy`; a scope never loaded may show empty with the error (`observable.failed-refresh-keeps-stale-rows`).
- 2026-12-27 manager: a `stream.gap` frame makes every consumer re-read what it holds once, silently apart from one log line; a store with nothing held does nothing (`observable.stream-gap-resyncs`).
- 2026-12-27 manager: `ClaimStore` stays one cache per library; a scope a window shows is pinned against eviction, rather than a store per window, which would double the change-stream consumers (`observable.claim-store-scope-is-per-window`).
- 2026-12-27 manager: the two engine tests that import `lxml` declare it as a test dependency (step 6.10); a collection error is a red, never a skip.
- 2026-12-27 manager: tags rest on a test that exists and asserts the behaviour; the Swift suites run in the builder's checks, not in a review, and a red run reopens the behaviour. Two reviews disagreed (the first Codex run read a checkout 3,258 commits behind); where they differ this spec follows the code, read at `1d6d2067a6`.

## Open questions for the creative director

1. Decided (owner 2026-12-27): remove the 57 `merge` and 73 `remove` served routes before 1.0 (Steps 9.1 to 9.13); the CLI and MCP follow the schema and their drift guards run on each area step.
2. Decided (manager 2026-12-27, engineering): after a `stream.gap` resync (Step 6.11) the window shows no notice; the lists become current and one log line is written.

Answered 2026-12-06: live updates on a second device belong to the sharing specs, where sync is
built; the sharing spec checks it (it is believed to work). #4427 closes with Step 2.1.

## Plan steps

Not here: what the Source pane draws from a segments event (`source/segment-editor.md`, `source.segment.live-during-a-run`); the sidebar's own delete, import and rename faults (`ui/sidebar-crud.md`); the transport a change event rides on (`transport/transport-http-uds.md`, `transport.event-delivery`). No step adds a second path: each keeps one route and removes the other in the same change.

The first plan's Steps 1.1 to 1.4, 2.1 to 2.4, 3.1 to 3.4, 5.1 and 5.2 are built and their issues closed (1.1 #8129, 1.2 #8130, 1.3 #8131, 1.4 #8132, 2.1 #8133, 2.2 #8134, 2.3 #8135, 2.4 #8136, 3.1 #8137, 3.2 #8138, 3.3 #8139, 3.4 #8140, 5.1 #8142, 5.2 #8143); their Step 4.1 (#8141) is closed as split into Steps 9.1 to 9.14. Those steps' tests are named on their behaviours above; the 2026-12-27 done-check found each behaviour not fully met, so the steps below are the open work. The spec parent is #8800. Wave N is the Step N.x entries (numbers continue the first plan's, so no label repeats); wave N+1 starts when wave N has landed, and no step names a later wave. Two steps in a wave that name one file say `After:`, and Steps 9.1 to 9.14 all edit the one ledger file, so each follows the one before.

#### Step 6.1 — the views scan catches a call through ficheroClient.api and apiClient.api, and the two live sites go through a store (#8801)
- Behaviours: `observable.views-never-call-endpoints-directly`
- Files: scripts/check_view_endpoint_access.py, fichero-server/tests/unit/scripts/test_guardrails_scan_floor.py, fichero/fichero/Views/Settings/Sharing/Share/ShareSettingsView+StateManagement.swift (health pid and pairing code), fichero/fichero/Views/ (ImageBatchPrepareSheet.swift: the batch-prepare preview), the store that owns each call (an existing store or its extension)
- Done when: test_the_view_scan_flags_ficheroClient_api_and_apiClient_api_calls (to write, red on a planted view in a temp tree); `scripts/check_view_endpoint_access.py` reports 0 violations and 0 known with the scan widened

#### Step 6.2 — the bundled fonts' fetch is pinned and a failed fetch is logged, not swallowed (#8802)
- Behaviours: `observable.fonts-fetched-through-the-generated-client`
- Files: fichero/fichero/Models/BundledFonts.swift, fichero/Tests/Unit/general/Models/BundledFontsTests.swift
- Done when: BundledFontsTests: a source check that BundledFonts names no `requestData(path:` (to write), and a test that a failed face fetch is logged and the next launch retries it (to write)

#### Step 6.3 — the document citations route answers a by-ids read of reference ids without a self reference (#8803)
- Behaviours: `observable.kg-stores-splice-events` (serves)
- Files: fichero-server/src/fichero_server/api/routes/citation/references.py, fichero-server/src/fichero_server/models/__init__.py (DocumentCitationsResponse.self_ optional), fichero-server/tests/unit/api/ (the citations route test)
- Done when: test_a_by_ids_read_of_a_linked_reference_answers_200_without_self (to write): GET /api/documents/{doc}/citations?ids=<linked reference> answers 200 with that reference and `self` null; the OpenAPI and generated client are current
- Built (#8803): `DocumentCitationsResponse.self_` is `Reference | None` (OpenAPI `nullable`); `ReferenceStore` reads `resp._self` as optional. Test: `fichero-server/tests/unit/api/test_routes_references.py::test_a_by_ids_read_of_a_linked_reference_answers_200_without_self`.

#### Step 6.4 — the workflow citation emitters name the reference and citation ids they wrote (#8804)
- Behaviours: `observable.change-events-carry-item-ids` (serves)
- Files: fichero-server/src/fichero_server/workflows/tools/citations_extract.py, fichero-server/src/fichero_server/workflows/tools/_workflow_change_emit.py, fichero-server/tests/unit/api/test_change_stream_segment_ids.py
- Done when: test_a_workflow_citation_event_names_the_references_it_wrote (to write); confirm first that `emit_workflow_citation_changes` sends empty ids (the second review read it so on a stale checkout)

#### Step 6.5 — a split and a page conversion name the segment ids they create (#8805)
- Behaviours: `observable.change-events-carry-item-ids`
- Files: fichero-server/src/fichero_server/api/routes/document/segment_conversion.py, fichero-server/src/fichero_server/api/routes/document/segments.py (split answer), fichero-server/tests/unit/api/test_change_stream_segment_ids.py (the scan stops excluding the documents domain where its emitters name no row)
- After: Step 6.4
- Done when: test_a_split_event_names_the_new_segment_id_and_a_conversion_event_names_each_segment_it_made (to write); test_change_stream_segment_ids passes with no exempt domain but the curation-rule file

#### Step 6.6 — a curation-rule claim.updated event is pinned as a token-only change (#8806)
- Behaviours: `observable.kg-stores-splice-events` (serves)
- Files: fichero/Tests/Unit/general/Models/KGStoreEventSpliceTests.swift
- Done when: testACurationRuleEventBumpsTheTokenAndFetchesNothing (to write): a `claim.updated` event with rule ids and no claim_ids changes no row and makes no request

#### Step 6.7 — ActionStore.apply re-reads its derived lists only when the event can change them (#8807)
- Behaviours: `observable.change-stream-applies-granularly` (serves)
- Files: fichero/fichero/Models/ActionStore.swift (apply, refreshDerivedLists, the stale scheduleReload comment), fichero/Tests/Unit/general/Models/ActionStoreSpliceTests.swift
- Done when: testASplicedActionEventMakesNoCategoriesOrRecentActionsRequestWhenTheyCannotChange (to write); the comment naming scheduleReload is gone

#### Step 6.8 — importAction and WorkspaceStore.save are pinned as one-row splices (#8808)
- Behaviours: `observable.action-and-backup-store-mutators-splice`
- Files: fichero/Tests/Unit/general/Models/StoreMutatorSpliceTests.swift
- Done when: testImportActionSplicesOneRowWithNoListRequest, testWorkspaceSaveReplacesOrInsertsOneRowWithNoReload (both to write)
- Built (#8808): `StoreMutatorSpliceTests.testImportActionSplicesOneRowWithNoListRequest` and `testWorkspaceSaveReplacesOrInsertsOneRowWithNoReload`.

#### Step 6.9 — KnownLibraryRegistryStore.remove and .noteOpenedLibrary and KeptExportStore.preview are pinned as one-row splices (#8809)
- Behaviours: `observable.people-and-library-store-mutators-splice`
- Files: new KnownLibraryRegistryStoreSpliceTests and KeptExportStoreSpliceTests files under fichero/Tests/Unit/general/Models/
- Done when: testRemoveDropsOneEntryWithNoRefresh, testNoteOpenedLibraryChangesOneEntryWithNoRefresh, testPreviewSplicesOneRowWithNoListRequest (all to write)
- Built (#8809): `KnownLibraryRegistryStoreSpliceTests.testRemoveDropsOneEntryWithNoRefresh` and `testNoteOpenedLibraryChangesOneEntryWithNoRefresh`; `KeptExportStoreSpliceTests.testPreviewSplicesOneRowWithNoListRequest`.

#### Step 6.10 — the two lxml-needing engine tests collect in the plain test environment (#8810)
- Behaviours: `observable.fonts-fetched-through-the-generated-client` (serves)
- Files: fichero-server/pyproject.toml (the test dependency group)
- Done when: test_bundled_fonts.py and test_reader_refresh_knowledge.py collect and pass under the repo's plain `uv run pytest`, with no `--with lxml`
- Built: `fichero-server/pyproject.toml` declares `[dependency-groups] dev = ["lxml==6.2.1"]`, which `uv run` syncs by default (lock regenerated).

#### Step 6.11 — a stream.gap frame resyncs every consumer (#8811)
- Behaviours: `observable.stream-gap-resyncs`
- Files: fichero/fichero/Services/LibraryChangeStream.swift (route), the ChangeEventConsumer protocol, a new LibraryChangeStreamGapTests file under fichero/Tests/Unit/general/Transport/
- Done when: testAStreamGapFrameCallsEveryConsumersResync (to write); the engine side, `fichero-server/tests/unit/api/test_change_hub_key_drift_is_degraded.py`, is unchanged

#### Step 7.1 — an artifact event for another document adds no row to this document's list (#8812)
- Behaviours: `observable.document-scoped-stores-splice-events` (serves)
- Files: fichero/fichero/Models/ArtifactStore.swift (apply), fichero/Tests/Unit/general/Models/ArtifactStoreTests.swift
- Done when: testAMixedDocumentEventAddsOnlyTheRowsOfTheCurrentDocument (to write)

#### Step 7.2 — a filtered note list admits a new note that matches its filter (#8813)
- Behaviours: `observable.document-scoped-stores-splice-events` (serves)
- Files: fichero/fichero/Models/NoteStore.swift, fichero/Tests/Unit/general/Models/NoteStoreTests.swift
- Done when: testACreatedNoteThatMatchesTheFilterIsSpliced (to write)

#### Step 7.3 — an annotation event splices the named rows, and the readers no longer force a reload on its token (#8814)
- Behaviours: `observable.document-scoped-stores-splice-events`
- Files: fichero/fichero/Models/AnnotationStore.swift, fichero/fichero/Views/ (DocumentTextReader.swift, PDFPageWithToolbar.swift: the forced scope reloads), fichero/Tests/Unit/general/Models/AnnotationStoreTests.swift
- After: Step 7.1, Step 7.2
- Done when: testAMergedAnnotationEventSplicesTheSurvivor (to write); a Reader source check that no `load(force: true)` follows an annotation token change (to write)

#### Step 7.4 — a failed citations read keeps the three lists, and a changed link moves a row out of its old list (#8815)
- Behaviours: `observable.failed-refresh-keeps-stale-rows` (serves)
- Files: fichero/fichero/Models/CitationStore.swift, fichero/Tests/Unit/general/Models/CitationStoreSpliceTests.swift
- Done when: testAFailedUsageReadKeepsAllThreeLists, testAReassignedCitationLeavesItsOldMembership (both to write)

#### Step 7.5 — a failed claims read keeps the rows of a scope already loaded (#8816)
- Behaviours: `observable.failed-refresh-keeps-stale-rows` (serves)
- Files: fichero/fichero/Models/ClaimStore.swift (load failure branch), fichero/Tests/Unit/general/Models/ClaimStoreGraphTests.swift (the test that asserts the clearing is changed with the code)
- Done when: testAFailedReloadOfALoadedScopeKeepsItsRowsUnderTheErrorBanner (to write)

#### Step 7.6 — a claim whose subject changes leaves the old entity's list (#8817)
- Behaviours: `observable.kg-stores-splice-events`
- Files: fichero/fichero/Models/ClaimSplice.swift, fichero/Tests/Unit/general/Models/ClaimStoreGraphTests.swift
- After: Step 6.3, Step 6.6, Step 7.4, Step 7.5
- Done when: testAClaimMovedToAnotherEntityIsRemovedFromTheFirstScopeAndAddedToTheSecond (to write)

#### Step 7.7 — a failed research read keeps its rows, and a step or project update splices (#8818)
- Behaviours: `observable.failed-refresh-keeps-stale-rows`
- Files: fichero/fichero/Models/ResearchStore.swift, fichero/Tests/Unit/general/Models/ResearchStoreSpliceTests.swift
- After: Step 7.4, Step 7.5
- Done when: testAFailedReadKeepsThePlansAndTasks, testAStepUpdateEventSplicesTheStep (both to write)

#### Step 7.8 — reference extraction and resolution splice the references the engine returned (#8819)
- Behaviours: `observable.kg-store-mutators-splice`
- Files: fichero/fichero/Models/ReferenceStore.swift, fichero/Tests/Unit/general/Models/KGStoreMutatorSpliceTests.swift
- After: Step 6.3
- Done when: testRunExtractorSplicesTheReturnedReferencesFromSeededRows, testPatchSendsOneRequestAndReplacesTheSeededRow (both to write; the PATCH test today seeds no row)

#### Step 7.9 — a split's new line is spliced and a batch delete is one read, not one per id (#8820)
- Behaviours: `observable.no-per-item-refresh-loop` (serves)
- Files: fichero/fichero/Models/SegmentStore.swift (apply, repatch), fichero/Tests/Unit/general/Models/SegmentStoreTests.swift
- After: Step 6.5
- Done when: testASplitEventSplicesTheNewLine, testAnEventNamingThreeSegmentsMakesOneRequest (both to write)

#### Step 7.10 — the artifacts route answers several documents' rows in one request (#8821)
- Behaviours: `observable.no-per-item-refresh-loop` (serves)
- Files: fichero-server/src/fichero_server/api/routes/ (the artifacts list route, repeated document_ids), fichero-server/tests/unit/api/test_routes_artifacts.py
- Done when: test_the_list_route_answers_the_rows_of_every_named_document_in_one_request (to write); the OpenAPI and generated client are current

#### Step 7.11 — ArtifactEntityStore.invalidate refreshes the named documents in one request (#8822)
- Behaviours: `observable.no-per-item-refresh-loop`
- Files: fichero/fichero/Models/ArtifactEntityStore.swift, fichero/Tests/Unit/general/Models/ArtifactEntityStoreTests.swift
- After: Step 7.9, Step 7.10
- Done when: testInvalidatingThreeDocumentsMakesOneRequest (to write); the sidebar tests `DocumentStoreCatchUpTests` and `SidebarDeleteTests` stay green

#### Step 7.12 — a line correction and the reading-order list take their refresh from the store, with no forced reload (#8823)
- Behaviours: `observable.one-refresh-route`
- Files: fichero/fichero/Views/Segments/CorrectThisLine.swift, fichero/fichero/Views/Components/ReadingOrderList+Unordered.swift, fichero/Tests/Unit/general/Models/OneRefreshRouteScanTests.swift
- Done when: OneRefreshRouteScanTests: a scan that no view calls `SegmentStore.load(force: true)` after an audited edit (to write, red on today's two sites)

#### Step 8.1 — EntityStore.apply splices the entities an event names (#8824)
- Behaviours: `observable.change-stream-applies-granularly`
- Files: fichero/fichero/Models/EntityStore+ChangeEvents.swift, fichero/Tests/Unit/general/Models/EntityStoreTests.swift (the splice tests go in a new EntityStoreSpliceTests file beside it)
- After: Step 6.7, Step 7.7
- Done when: testAnUpdatedEventMakesOneByIdsRequestAndNoScopeReload (to write), and the changed branches no longer call scheduleReload

#### Step 8.2 — EntityStore's mutators splice the one row they changed (#8825)
- Behaviours: `observable.entity-store-mutators-splice`
- Files: fichero/fichero/Models/EntityStore+Mutations.swift, fichero/fichero/Models/EntityStore+Loading.swift, fichero/Tests/Unit/general/Models/EntityStoreTests.swift (the test at :279 that requires another inspector GET is changed with the code)
- After: Step 8.1
- Done when: testAMutatorChangesOneRowAndMakesNoInspectorReload (to write)

#### Step 8.3 — the wholesale-reload scan reads a store's extension files and the allowlist stays free of violations (#8826)
- Behaviours: `observable.wholesale-replacement-only-on-identity-change`, `observable.store-mutator-updates-in-place`
- Files: scripts/check_store_wholesale_reload.py, scripts/store_wholesale_reload_allowlist.json (entries removed only), fichero-server/tests/unit/scripts/test_check_store_wholesale_reload.py
- After: Step 8.2
- Done when: test_the_scan_reads_a_stores_extension_files (to write, red on a planted `Store+X.swift`); the real scan reports no violation and no new by-design entry

#### Step 8.4 — the KG web pane's refresh on a mutation is pinned by behaviour, and a split names the entities (#8827)
- Behaviours: `observable.kg-web-pane-refreshes-on-mutation`
- Files: fichero/fichero/Views/ (DocumentKGWebPaneCoordinatorMacOS.swift), fichero/Tests/Unit/general/Models/DocumentKGPaneRouteTests.swift, fichero-server/src/fichero_server/api/routes/ (entity_curation.py: the split event's entity ids)
- After: Step 8.1
- Done when: testAClaimTokenBumpMakesOneRefreshScriptAfter300msAndNoReload (to write, replaces the source-string check); test_a_split_event_names_both_entities (to write)

#### Step 8.5 — a visible window's claim scope is never evicted, and no view reads ClaimStore.claims (#8828)
- Behaviours: `observable.claim-store-scope-is-per-window`
- Files: fichero/fichero/Models/ClaimStore.swift (pin the scopes a window shows), fichero/Tests/Unit/general/Models/ClaimStoreGraphTests.swift, scripts/check_view_endpoint_access.py or a new scan beside it
- After: Step 7.5, Step 7.6
- Done when: testAPinnedScopeSurvivesNineLoads (to write); a scan test that no view names `claimStore.claims` (to write)

#### Step 9.1 — the activity area's merge 19 ledger routes are merged or removed (#8829)
- Behaviours: `data.store-wraps.activity`
- Files: scripts/check_endpoint_coverage_matrix_known_gaps.json (the activity entries), the activity routes under fichero-server/src/fichero_server/api/routes/, the generated OpenAPI, client, CLI and MCP surfaces they feed, fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- Done when: test_no_ledger_entry_of_area_activity_is_merge_or_remove (to write); `scripts/check_endpoint_coverage_matrix.py` exits 0 with the area's entries gone; the OpenAPI, CLI and MCP drift guards are green

#### Step 9.2 — the export area's merge 5 ledger routes are merged or removed (#8830)
- Behaviours: `data.store-wraps.export`
- Files: scripts/check_endpoint_coverage_matrix_known_gaps.json (the export entries), the export routes under fichero-server/src/fichero_server/api/routes/, the generated OpenAPI, client, CLI and MCP surfaces they feed, fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- After: Step 9.1
- Done when: test_no_ledger_entry_of_area_export_is_merge_or_remove (to write); `scripts/check_endpoint_coverage_matrix.py` exits 0 with the area's entries gone; the OpenAPI, CLI and MCP drift guards are green

#### Step 9.3 — the integrations area's remove 4 ledger routes are merged or removed (#8831)
- Behaviours: `data.store-wraps.integrations`
- Files: scripts/check_endpoint_coverage_matrix_known_gaps.json (the integrations entries), the integrations routes under fichero-server/src/fichero_server/api/routes/, the generated OpenAPI, client, CLI and MCP surfaces they feed, fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- After: Step 9.2
- Done when: test_no_ledger_entry_of_area_integrations_is_merge_or_remove (to write); `scripts/check_endpoint_coverage_matrix.py` exits 0 with the area's entries gone; the OpenAPI, CLI and MCP drift guards are green

#### Step 9.4 — the knowledge area's merge 7 ledger routes are merged or removed (#8833)
- Behaviours: `data.store-wraps.knowledge`
- Files: scripts/check_endpoint_coverage_matrix_known_gaps.json (the knowledge entries), the knowledge routes under fichero-server/src/fichero_server/api/routes/, the generated OpenAPI, client, CLI and MCP surfaces they feed, fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- After: Step 9.3
- Done when: test_no_ledger_entry_of_area_knowledge_is_merge_or_remove (to write); `scripts/check_endpoint_coverage_matrix.py` exits 0 with the area's entries gone; the OpenAPI, CLI and MCP drift guards are green

#### Step 9.5 — the library area's remove 16 ledger routes are merged or removed (#8834)
- Behaviours: `data.store-wraps.library`
- Files: scripts/check_endpoint_coverage_matrix_known_gaps.json (the library entries), the library routes under fichero-server/src/fichero_server/api/routes/, the generated OpenAPI, client, CLI and MCP surfaces they feed, fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- After: Step 9.4
- Done when: test_no_ledger_entry_of_area_library_is_merge_or_remove (to write); `scripts/check_endpoint_coverage_matrix.py` exits 0 with the area's entries gone; the OpenAPI, CLI and MCP drift guards are green

#### Step 9.6 — the models area's merge 12, remove 6 ledger routes are merged or removed (#8835)
- Behaviours: `data.store-wraps.models`
- Files: scripts/check_endpoint_coverage_matrix_known_gaps.json (the models entries), the models routes under fichero-server/src/fichero_server/api/routes/, the generated OpenAPI, client, CLI and MCP surfaces they feed, fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- After: Step 9.5
- Done when: test_no_ledger_entry_of_area_models_is_merge_or_remove (to write); `scripts/check_endpoint_coverage_matrix.py` exits 0 with the area's entries gone; the OpenAPI, CLI and MCP drift guards are green

#### Step 9.7 — the readings area's merge 1, remove 1 ledger routes are merged or removed (#8837)
- Behaviours: `data.store-wraps.readings`
- Files: scripts/check_endpoint_coverage_matrix_known_gaps.json (the readings entries), the readings routes under fichero-server/src/fichero_server/api/routes/, the generated OpenAPI, client, CLI and MCP surfaces they feed, fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- After: Step 9.6
- Done when: test_no_ledger_entry_of_area_readings_is_merge_or_remove (to write); `scripts/check_endpoint_coverage_matrix.py` exits 0 with the area's entries gone; the OpenAPI, CLI and MCP drift guards are green

#### Step 9.8 — the recipes area's merge 2, remove 8 ledger routes are merged or removed (#8841)
- Behaviours: `data.store-wraps.recipes`
- Files: scripts/check_endpoint_coverage_matrix_known_gaps.json (the recipes entries), the recipes routes under fichero-server/src/fichero_server/api/routes/, the generated OpenAPI, client, CLI and MCP surfaces they feed, fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- After: Step 9.7
- Done when: test_no_ledger_entry_of_area_recipes_is_merge_or_remove (to write); `scripts/check_endpoint_coverage_matrix.py` exits 0 with the area's entries gone; the OpenAPI, CLI and MCP drift guards are green

#### Step 9.9 — the search area's merge 2, remove 4 ledger routes are merged or removed (#8844)
- Behaviours: `data.store-wraps.search`
- Files: scripts/check_endpoint_coverage_matrix_known_gaps.json (the search entries), the search routes under fichero-server/src/fichero_server/api/routes/, the generated OpenAPI, client, CLI and MCP surfaces they feed, fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- After: Step 9.8
- Done when: test_no_ledger_entry_of_area_search_is_merge_or_remove (to write); `scripts/check_endpoint_coverage_matrix.py` exits 0 with the area's entries gone; the OpenAPI, CLI and MCP drift guards are green

#### Step 9.10 — the segments area's merge 3 ledger routes are merged or removed (#8849)
- Behaviours: `data.store-wraps.segments`
- Files: scripts/check_endpoint_coverage_matrix_known_gaps.json (the segments entries), the segments routes under fichero-server/src/fichero_server/api/routes/, the generated OpenAPI, client, CLI and MCP surfaces they feed, fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- After: Step 9.9
- Done when: test_no_ledger_entry_of_area_segments_is_merge_or_remove (to write); `scripts/check_endpoint_coverage_matrix.py` exits 0 with the area's entries gone; the OpenAPI, CLI and MCP drift guards are green

#### Step 9.11 — the sharing area's remove 1 ledger routes are merged or removed (#8852)
- Behaviours: `data.store-wraps.sharing`
- Files: scripts/check_endpoint_coverage_matrix_known_gaps.json (the sharing entries), the sharing routes under fichero-server/src/fichero_server/api/routes/, the generated OpenAPI, client, CLI and MCP surfaces they feed, fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- After: Step 9.10
- Done when: test_no_ledger_entry_of_area_sharing_is_merge_or_remove (to write); `scripts/check_endpoint_coverage_matrix.py` exits 0 with the area's entries gone; the OpenAPI, CLI and MCP drift guards are green

#### Step 9.12 — the sources area's merge 6, remove 8 ledger routes are merged or removed (#8854)
- Behaviours: `data.store-wraps.sources`
- Files: scripts/check_endpoint_coverage_matrix_known_gaps.json (the sources entries), the sources routes under fichero-server/src/fichero_server/api/routes/, the generated OpenAPI, client, CLI and MCP surfaces they feed, fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- After: Step 9.11
- Done when: test_no_ledger_entry_of_area_sources_is_merge_or_remove (to write); `scripts/check_endpoint_coverage_matrix.py` exits 0 with the area's entries gone; the OpenAPI, CLI and MCP drift guards are green

#### Step 9.13 — the system area's remove 25 ledger routes are merged or removed (#8855)
- Behaviours: `data.store-wraps.system`
- Files: scripts/check_endpoint_coverage_matrix_known_gaps.json (the system entries), the system routes under fichero-server/src/fichero_server/api/routes/, the generated OpenAPI, client, CLI and MCP surfaces they feed, fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py
- After: Step 9.12
- Done when: test_no_ledger_entry_of_area_system_is_merge_or_remove (to write); `scripts/check_endpoint_coverage_matrix.py` exits 0 with the area's entries gone; the OpenAPI, CLI and MCP drift guards are green

#### Step 9.14 — the matrix test pins that every app-todo entry names an existing spec, and the ledger holds no merge or remove entry (#8856)
- Behaviours: `data.store-wraps-app-endpoints`
- Files: fichero-server/tests/unit/scripts/test_check_endpoint_coverage_matrix.py, scripts/check_endpoint_coverage_matrix.py (the --todo listing by owning spec)
- After: Step 9.1, Step 9.2, Step 9.3, Step 9.4, Step 9.5, Step 9.6, Step 9.7, Step 9.8, Step 9.9, Step 9.10, Step 9.11, Step 9.12, Step 9.13
- Done when: test_every_app_todo_entry_names_an_existing_spec_and_no_merge_or_remove_entry_is_left (to write)
