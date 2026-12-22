# KG Entity Inspector — Design Spec

> Milestone: kg-entity-inspector

> Design-led spec (Testing Constitution, #4623, milestone Knowledge Graph). The
> creative director owns this intent; tests enforce it; code makes the tests pass.
> One line per behavior; each maps to a pinning test cited by name in the test's
> docstring.
> Status: APPROVED (option a). F2+F3+F5 landed (eb5b868c6, 7ee417fbc, 1eb9b9557).
> Spec-audit 2026-09-13 retagged stale [BROKEN] lines to [OK] + added test citations.
> TEST GAPS now pinned (2026-09-16) in
> `Tests/Unit/general/Views/Inspector/EntityInspectorPinningTests.swift`:
> F3 `statements.loads-via-store` (`entityLoadRoutesThroughStoreScope` +
> `digestLoadsViaClaimStore`) + `statements.resyncs-on-change`
> (`digestObservesChangeToken` + `storeExposesChangeToken`);
> `select.routes-to-entities-tab` (`focusRoutesToEntitiesTab`);
> `select.never-another-entity` + `rekey.on-focus-change`
> (`entityArmRekeysAndClearsOnFocusChange` + `digestStatementsRekeyOnEntity`);
> `xsurface.same-line` (`sameLineAcrossSurfaces` + `surfacesRouteThroughOneComposer`).
> Field-based builder migration is a follow-up.
>
> Tags: **[OK]** behaves this way today · **[BROKEN]** regression, code contradicts
> the line · **[GAP]** intended behavior never built. Untagged = design intent whose
> current state is not yet pinned either way.
>
> **Umbrella (2026-12-15, #7819):** this spec is a child of `kg/entities-things-and-places.md`, which gives the one picture of entities,
> things and places, the Alpha build order across the child specs and the data model as RDF. This file keeps its
> lines, ids, tests and steps; the umbrella points here and restates none of them.

## Intent (the design)

An entity is a *name*; its statements are what the library knows about it. Selecting
an entity — in the Entities collection table, the ontology list, the force graph, or
a document's Entities tab — shows THAT entity in the inspector: its statements (the
subject–verb–object claims where it is subject or object), each with where it was
said, and each statement is a door back to its source with the passage lit. The
inspector never shows "No selection" while an entity is focused, and it never shows
a different entity's statements than the one focused. A statement reads and behaves
the same wherever it renders — the inspector, the ontology card, the digest — one
line composer, one anchor builder, one source cursor.

Surfaces: `DocumentInspector` (+`Sections`), `DocumentInspectorEntitiesTab`
(`entityDetailPane` → `EntityDigestContent`), `KnowledgeGraphInspectorSection`,
`KGFocusState`, `ClaimStore`, `ClaimSourceRequest` → `ClaimSourceNavigationState` →
`ContentView.handleOpenClaimSource`.

## Behaviors (each → one pinning test)

### A. Selection → focus → inspector

- `kg.entity.select.focuses` — [OK] selecting an entity anywhere (entities table,
  ontology list, force graph, Entities tab row) sets `KGFocusState.focusedEntityId`
  to that entity and clears any focused claim. Pinned: `KGFocusStateTests`
  (`Tests/Unit/general/Models/KGFocusStateTests.swift`).
- `kg.entity.select.inspector-shows-entity` — **[OK]** (F2 landed, eb5b868c6) while an
  entity is focused the inspector shows that entity, even when no document is selected
  (the Entities collection and the Knowledge Graph mode select an entity, not a file).
  Was: fell to `emptyState` ("No selection") because its `document` was nil. Pinned:
  `DocumentInspectorArmTests`
  (`Tests/Unit/general/Views/Inspector/DocumentInspectorArmTests.swift` — the extracted
  pure `DocumentInspector.inspectorArm(...)` decision).
- `kg.entity.select.routes-to-entities-tab` — [OK] when a document IS shown, focusing
  an entity switches the inspector to the Entities tab and selects that entity's row
  in the list. (`DocumentInspector.swift:98-102`, `syncSelectionToFocusedEntity`)
  Pinned: `EntityInspectorPinningTests` (`focusRoutesToEntitiesTab`).
- `kg.entity.select.never-another-entity` — **[PARTIAL]** (#4802) (pinned by `EntityInspectorPinningTests`; test not run on this worker, M4 run pending) the entity pane shows the focused entity,
  or the empty state — never the previous entity's statements under a new header
  (the #965 class). Pinned by re-keying (section D): `EntityInspectorPinningTests`
  (`entityArmRekeysAndClearsOnFocusChange`).

### B. Statements list

- `kg.entity.statements.loads-via-store` — **[OK]** (F3 code landed,
  7ee417fbc; pinned 2026-09-16) the entity's claims are fetched through
  `ClaimStore.loadClaims(forEntity:)` (the observable data layer), not a direct
  `entityService.listClaims` call from the view. Pinned: `EntityInspectorPinningTests`
  (`entityLoadRoutesThroughStoreScope` — the store owns the entity scope;
  `digestLoadsViaClaimStore` — the digest prefers the store, keeping the direct fetch
  only as the no-store fallback).
- `kg.entity.statements.subject-or-object` — [PARTIAL] (implemented, unpinned;
  #4802, → #1775) the list contains every claim where the entity is subject OR object
  (`GET /api/claims?entity_id=…`), not only claims where it is the subject. → #1775: a PLACE
  entity should present "mentioned on [date]" for claims where it's the object of another
  subject's action, not a fabricated subject-statement (e.g. "Andagoya left at 7 AM" reads as
  the place doing the leaving) — this is a presentation/framing gap on top of the
  subject-or-object inclusion this behavior already tracks, not solved by inclusion alone.
- `kg.entity.statements.row-shows-svo` — [OK] each row renders the typed triple via
  `ClaimLine.text(...)` with the focused entity as `groupSubject`, so its own name is
  omitted when redundant and kept when the claim is about someone else; a claim with
  no triple falls back to its text. Pinned: `ClaimLineTests`. Cross-ref: this is the ONE
  live renderer that already gets the subject right — `kg-readable-representation.md`'s
  `kg.read.render-uses-claim-subject` names it as the proof that the biography renderer's
  literal "they" (a different renderer, same screen) is fixable with the same pattern.
- `kg.entity.statements.row-shows-source-label` — **[GAP]** (#4802) each row names where it was said:
  the source document's display name and page label when known; "Source <id>…" only
  when the document cannot be resolved; never an empty badge.
- `kg.entity.statements.sorted-newest-first` — [PARTIAL] (implemented, unpinned;
  #4802) rows are ordered newest-first (`createdAt` descending), matching the
  ontology detail panel.
- `kg.entity.statements.resyncs-on-change` — **[OK]** (F3 code landed,
  7ee417fbc; pinned 2026-09-16) the list refreshes when any claim mutates anywhere
  (`ClaimStore.changeToken`), so an edit, merge, delete or curation change on another
  surface is visible here without reselecting. Pinned: `EntityInspectorPinningTests`
  (`digestObservesChangeToken` — the digest re-loads on a token bump;
  `storeExposesChangeToken`); the token movement itself is pinned by
  `ClaimChangeDeliveryTests`.
- `kg.entity.statements.loading-state` — **[GAP]** (#4802) while claims load, a progress indicator
  shows and no stale list from a previous entity is visible.
- `kg.entity.statements.list-uses-full-height` — **[BROKEN]** (#4888) seen live 2026-09-19: an entity with 51 claims shows a list far too short for that
  count, in a hand-built layout distinct from the Entities/Claims tables (screenshots 9.25.12
  "Source Annotations," 9.26.38). Expected: the statements list takes the full available
  height and is built from the SAME table-list component `kg-tables.md` already specs, not a
  custom, independently-sized view.
- `kg.entity.rows-wrap-a-syllable-per-line` — **[BROKEN]** (#4889) seen live 2026-09-19 (screenshot 9.28.45): grouped rows in the document Inspector's
  Knowledge tab wrap text a single syllable per line — a layout bug, not a font-size question
  (distinct from #4388's serif-headline finding, same general area).

### C. Statement → source (click-through)

- `kg.entity.source.row-click-navigates` — [OK] selecting a statement row posts a
  `ClaimSourceNavigationRequest` on the window's `ClaimSourceNavigationState`; the
  shell resolves the page child to its parent, selects it, and scrolls the reader to
  the page (`handleOpenClaimSource`). Pinned: `ClaimSourceRequestTests`.
- `kg.entity.source.highlights-span` — [OK] a claim with a recorded non-empty
  character span (`sourceCharStart < sourceCharEnd`) highlights that passage. Pinned:
  `ClaimSourceRequestTests`.
- `kg.entity.source.highlights-region` — [OK] a claim with a recorded region
  (`sourceAnchor.rect`, four values) and no span highlights that bbox on the page
  image. Pinned: `ClaimSourceRequestTests`.
- `kg.entity.source.page-only-no-highlight` — [OK] a claim with a document but no
  span and no region opens the page and draws NO highlight (never approximate a
  location — `ClaimSourceRequest.Precision.pageOnly`). Pinned: `ClaimSourceRequestTests`.
- `kg.entity.source.no-document-no-navigation` — [OK] a claim with no source
  document produces no request; the row is inert rather than navigating to nothing.
  Pinned: `ClaimSourceRequestTests`.
- `kg.entity.source.one-anchor-builder` — **[OK]** (F5 landed, 1eb9b9557; field-based
  builder migration is a follow-up) every entity-statement surface builds its request
  through the precision-aware builder, so no two surfaces disagree about whether a
  highlight is drawn for the same claim. Pinned: `ClaimSourceRequestTests`
  (`sameAnchorAcrossBuilders` — calls both builders on fixture claims and diffs
  outputs — the cross-surface invariant).
- `kg.entity.source.open-entity-is-search` — [PARTIAL] (implemented, unpinned;
  #4802) OPENING the entity itself (double-click / "Open") is the scoped mention
  search, not a jump to one arbitrary claim's page (ruled 2026-09-05, option A). An
  entity has no page; its statements do. This is why no `EntitySourceRequest` type
  is proposed — see Findings F6.
- `kg.entity.source.crop-shown-for-any-bbox-item` — **[GAP]** (#2105, fold from legacy
  milestone "Inspector View"; #1643, redirected from the legacy "UX - Library & Reading
  Surface" milestone while folding `library-view-modes.md`'s pass 2 — the same ask, "reveal
  entity/claim region on the source image," spanning canvas, WebKit reader, and inspector)
  the same "show me the source" affordance the entity-statement
  rows already have (`kg.entity.source.highlights-span`/`.highlights-region`) should extend to
  ANY bbox-anchored item — a face, an annotation, a transcribed line — not only a claim, and
  should show the actual CROPPED source image inline, not only highlight the region on the
  full page. Verified at HEAD: the component this needs already exists —
  `Views/Inspector/SourceSnippet.swift` renders a cropped `SourceCropRequest`, consumed by
  `Views/Inspector/SourceProvenancePopover.swift` — but that popover has ZERO call sites
  anywhere in `fichero/fichero/`. Built, never mounted: the same defect class as the dead
  `EntitySourceGroupsView` this spec already tracks in section F below. Re-mounting it against
  the entity-statement rows (and, per #2105, faces/annotations once they have their own
  inspector presence) is the gap, not writing the component again.

### D. Empty state and re-keying

- `kg.entity.empty.no-claims` — **[OK]** an entity with zero claims shows "No statements
  about <name> yet" (not a blank pane, not a spinner, not the previous entity's
  rows). Pinned: `EntityDigestStatementsStateTests`
  (`Tests/Unit/general/Views/Inspector/EntityDigestStatementsStateTests.swift` — pure
  `EntityDigestContent.statementsState(...)`).
- `kg.entity.empty.load-error` — **[GAP]** (#4802) a failed load shows the error inline with a way to
  retry; it does not fall back to a stale list.
- `kg.entity.load-failure-names-its-reason` — **[PARTIAL]** (implemented and tested,
  f47f4b60d; #4850 still open pending close) when the ENTITY itself fails to load (distinct from `kg.entity.empty.load-error` above, which is about the
  statements list failing once an entity is already showing), the inspector names WHY — not
  found, could not decode, engine unreachable — with a Retry, and a cancelled load (the user's
  selection changed mid-fetch) is never shown as a failure. `DocumentInspector
  .EntityInspectorArm`'s `.task(id:)` now checks `Task.isCancelled` first, logs the typed
  error with the entity id and library path, and shows that reason instead of the old generic
  "Entity Unavailable." Pinned: `DocumentInspectorArmTests.testARealFailureNamesTheLibraryAndTheCause` (the reason names the
  library and the cause) and `.testACancelledFetchIsSupersededNotFailed` (a cancelled fetch is never
  a failure), driving `EntityArmLoad.run`; `.testASuccessfulFetchIsLoaded`. Not pinned: the typed
  error log line.
  Still open, not decided here: what Preview and Reader should show for a selected entity —
  today both say "No selection" regardless.
- `kg.entity.focus-uses-the-bare-id` — **[PARTIAL]** (implemented and tested, f47f4b60d;
  #4850 still open pending close) the id that reaches
  `KGFocusState.focusEntity(entityId:)` and the id the inspector requests is the entity's own
  bare id — never the composite outline-row id a table's `Item.id` is minted as. Was BROKEN:
  `EntitiesTableView`'s row identity is `<documentId>:entity:<entityId>`
  (`LibraryOutlineNode.swift:100`), and two handlers fired on one selection change — the
  table's own `.onChange` opened the entity with the real, bare id, while `ContentView
  .handleBrowserSelectionChange` separately called `kgFocusState.focusEntity(entityId:)` with
  the COMPOSITE id, racing to decide which one won. Fixed:
  `LibraryOutlineNode.parse(nodeId:)` splits the composite id from the RIGHT (a document id
  may itself contain colons) and `handleBrowserSelectionChange` classifies the row FIRST — an
  entity row extracts and focuses the bare item id, a claim row returns early and never
  reaches the document-promotion path at all. Pinned:
  `EntityClaimSelectionClassifyTests` (`"an entity row focuses the BARE item id, never the
  composite outline id (#4850)"`, `"a claim row never reaches the document-promotion path
  (#4850)"`).
- `kg.entity.focus-is-per-window` — **[PARTIAL]** (implemented and tested, f47f4b60d;
  #4850 still open pending close) each window owns its own
  entity focus — a click in one window's Entities table never drives a DIFFERENT window's
  Inspector. Was BROKEN: `ContentView.kgFocusState` was `@Environment(KGFocusState.self)`,
  resolving to one process-wide `KGFocusState.shared` every window injected. Fixed:
  `ContentView` now holds `@State var kgFocusState = KGFocusState()`, one instance per window.
  The one deliberate exception: "Open in New Window" (a separate, already-closed feature)
  still needs a ONE-SHOT handoff of the initial focus, since the new window's own
  `KGFocusState` doesn't exist until the window finishes opening — `KGFocusState.shared` is
  repurposed as exactly that, a single-value mailbox written once by the opener and consumed
  once by the new window's first appearance, cleared on consumption so a third window opened
  later never inherits a stale handoff. Pinned: `KGFocusStateTests.testContentViewOwnsItsOwnPerWindowKGFocusState`,
  `KGFocusStateTests.testHandOffToNewWindowIsConsumedByTheReceivingWindowOnly`,
  `KGFocusStateTests.testHandOffIsClearedAfterConsumingSoAThirdWindowGetsNothing`,
  `KGFocusStateTests.testConsumePendingHandoffIsANoOpWhenNothingIsPending`.
- `kg.entity.rekey.on-focus-change` — **[PARTIAL]** (#4802) (pinned by `EntityInspectorPinningTests`; test not run on this worker, M4 run pending) the statements view is keyed on
  `focusedEntityId` (`.task(id:)`), so changing focus re-fetches and the list
  belongs to the new entity; the old list is dropped, not appended. Pinned:
  `EntityInspectorPinningTests.entityArmRekeysAndClearsOnFocusChange` +
  `.digestStatementsRekeyOnEntity`.
- `kg.entity.rekey.clear-focus-clears-pane` — **[GAP]** (#4802) when focus clears (`KGFocusState.clear`,
  selection emptied) the entity pane goes away and the inspector returns to its
  document (or the ordinary empty state).

### E. Cross-surface invariant

- `kg.entity.xsurface.same-line` — **[GAP]** (#1936) the same claim renders the same statement line in
  the inspector entity pane, the ontology `ClaimSummaryCard`, and the entity digest:
  one composer (`ClaimSummaryCard.svoTriple` + `ClaimLine.text`), tested once as an
  invariant over a fixture claim set, not per surface. Pinned:
  `EntityInspectorPinningTests.sameLineAcrossSurfaces` (composer invariant) +
  `.surfacesRouteThroughOneComposer` (no surface hand-rolls its own). → #1936 is the origin
  report (ontology view vs. interpretation view render the same claims/entities differently,
  citations shown on some surfaces but not others) that this composer invariant answers on the
  claim-LINE side; whether citation VISIBILITY itself is now consistent across every surface
  named in #1936 was not re-audited in this pass — kept open rather than assumed closed.
- `kg.entity.statements.list-container-native` — **[GAP]** (#1906) the KG-claims inspector
  section uses a per-kind `DisclosureGroup` container, not a native `List(selection:)` — a
  faithful swap needs the two paradigms (disclosure grouping vs. flat selectable list)
  reconciled, build-verified, not just visually similar.
- `kg.entity.xsurface.same-anchor` — **[OK]** the same claim yields an identical
  `ClaimSourceNavigationRequest` (document, page, span/bbox, precision) from every
  surface — the one-builder line above, asserted as an invariant. Pinned:
  `ClaimSourceRequestTests` (`sameAnchorAcrossBuilders`).

### F. Unreachable since the KG browser retired (#4828) — awaiting a re-mount-or-retire decision

`EntityDetailView` lost its only entry point when the KG sidebar mode retired; a section-by-
section audit found most of it superseded by this inspector already (history, the claims
block, kind hide/show, mentions/biography), but five capabilities exist NOWHERE else in the
app and are KEPT (not dead code), pending a decision on where each re-mounts. All stay [GAP]
until re-mounted and tested against the new location.

The Inspector's "Suggested" section (what Fichero suggests for the selected entity, with reasons, Accept, Reject…
and Not Now) is `kg.predict.inspector-suggested-section` in `kg/kg-predictions.md`; the head lines for an entity's
kinds are `ontology.shown.kinds-on-the-entity` in `kg/ontological-layer.md`. Neither is restated here.

- `kg.entity.notes` — **[GAP]** (→ #4828, → #1682) notes attached to an entity — add / list /
  delete (`EntityDetailView+Notes.swift`'s `EntityNotesSection`). → #1682: `EntityDetailView+
  Notes` constructs `NoteService` directly instead of taking the current `APIClient`'s
  `libraryPath`, the same class of stale-library-path bug fixed elsewhere for other panels —
  a concrete pre-existing BUG in the code this behavior's re-mount will inherit if not fixed
  first.
- `kg.entity.alias-editing` — **[GAP]** (→ #4828) list/edit an entity's aliases
  (`EntityDetailView+Sections.swift`'s `aliasesSection`).
- `kg.entity.raw-metadata-editing` — **[GAP]** (→ #4828) view AND edit an entity's raw metadata
  as JSON (`EntityDetailView+Sections.swift`'s `metadataSection`,
  `EntityDetailView+Metadata.swift`'s `saveMetadataJSON`).
- `kg.entity.authority-link-create` — **[GAP]** (→ #4828) link an entity to an external
  authority record. This inspector can DISPLAY a past authority-link audit event already, but
  nothing anywhere can CREATE one any more — `EntityDetailView+Metadata.swift`'s
  `authorityLinkButton`/`EntityAuthorityLinkSheet` is the only place that ever could. Coupled
  to Wikidata enrichment (`kg/kg-enrichment.md`, → #4759) — the enrichment sheet's own
  comment says it builds on the authority link, so the two should re-mount together, not
  independently. Where it re-mounts: the entity card, as `kg.render.authority-link-is-confirmed-or-rejected`
  and `kg.render.enrichment-is-reachable-from-the-card`, built in `kg-rendering.md` Step 1.3.
- `kg.entity.claims-grouped-by-source` — **[GAP]** (→ #4828) group an entity's claims by their
  source document (`EntitySourceGroupsView.swift`, the `sourceGroupsMode` toggle in
  `EntityDetailView+Claims.swift`).

### G. Entity ↔ library cross-navigation and the Map tab
- `kg.entity.click-filters-library` — **[GAP]** (#1789) clicking an entity in the inspector
  should drive the LIBRARY view to the documents that mention it (entity-as-filter) — the
  reverse direction of `kg.entity.select.focuses` above (which goes library-selection →
  entity-focus); this is entity-focus → library-filter, not yet built.
- `kg.entity.map-tab.plots-locations` — **[PARTIAL]** (#1780, #1754, → #5037; retagged 2026-11-20
  from [GAP] after reading the code) a Map tab plotting placed statements geographically, and
  its sibling Timeline. Built: `KGMapView` and `KGTimelineView`
  (`Views/Library/ViewModes/Graph/`) read `claimGeo` and `timeStart` from claims and draw stated
  values solid and inferred ones hollow. Their one host is the Reader's view of ONE document
  (`DocumentKGSurface.swift`); nothing mounts them for an entity or in this inspector, and a
  place entity's own coordinates are not plotted. Depends on `kg-enrichment.md`'s
  `kg.enrich.geocode-place-entities` for coordinates. How the entity card should carry When
  and Where: `kg-rendering.md` section D.
- `kg.entity.map-tab.temporal-geo-filter` — **[GAP]** (#1203) extends the Map tab above with
  sort-by-date and filter-by-time-range controls once the tab itself exists.
- `kg.entity.detail-uses-semantic-fonts` — **[GAP]** (#4388) the entity detail view renders a
  headline in `.system(size: 32, weight: ...)` (a hard-coded serif size), violating the
  semantic-system-fonts rule (`.title`/`.body`, never `.system(size:)`) — a straightforward
  fix once someone is in this file, not a design question.

### Legacy milestone fold — redirects (#151 Inspector View - Knowledge, #166 Inspector View)

Of the seven open issues in these two legacy milestones, only `kg.entity.source.crop-shown-
for-any-bbox-item` above (#2105) is actually this spec's subject — the entity focus/statements/
source pane. The rest were re-read against this spec's real intent and moved elsewhere rather
than forced in:

- **#3254** (bibliography/citations hand-rolled URLSession transport) → `docs-citations-
  bibliography.md`; this spec has no bibliography surface.
- **#3094** (merge mojibake libraries — union notes/annotations/entities after a document+files
  merge) → `kg-tables.md`; entity/library merge mechanics live there (see
  `kg.merge.repoints-subject`), not in the inspector's display of an already-focused entity.
- **#972** (Core ML on-device personalization for merge/curation decisions) → `kg-enrichment.md`;
  it is a learned-ranking proposal for the curation/review-queue loop, not an inspector
  display behavior, and its own text defers it pending a corpus.
- **#379** (0.1.0-era "advanced graph exploration and interpretation views") → `hermeneutic-
  layer.md`; "argument clusters, interpretation pivots, evidence trails" is that spec's model
  (`Interpretation`/`PatternInstance`), not the entity pane's. This is an old, broad EPIC
  issue — not called superseded, but its acceptance criteria substantially overlap behaviors
  already tracked elsewhere (this spec's own `kg.entity.source.*` already covers "evidence
  drill-down always reaches source").
- **#1474** (Workflow-Run History inspector tab) → `workflows.md`; a per-document run-history
  tab is a workflow-run-history behavior wearing an inspector-tab costume, not an entity/claim
  concern.
- **#4422** (Attributes strip: show none by default, entities as lozenges, prototype-driven
  visibility) — **left in its legacy milestone (#166), flagged for maintainer triage.** This is
  the Document Inspector's general Attributes tab, not the entity-focus pane this spec covers,
  and no existing spec owns "what attributes does a document show and who decides" (the
  Tinderbox-style prototype-inheritance model it asks for is the same territory as the
  `cascading-attribute-resolution` idea noted as FUTURE work, not yet a spec). Needs a home
  decided before it can be tagged from any spec's real subject.

### H. Biography (#8375)

- `kg.entity.bio.model-is-the-projects` — **[PARTIAL]** (#8375) the biography is written with the
  text model the project chose (the app's default text provider and model), never a vision or OCR
  model. Engine: `POST /api/kg/entities/{id}/bio` builds its `LLMConfig` from those defaults. Pinned:
  `TestBioModelAndSources.test_uses_the_projects_text_model` (`fichero-server/tests/unit/api/test_routes_kg_render_bio.py`).
  Inspector half: not started.
- `kg.entity.bio.missing-model-is-actionable` — **[PARTIAL]** (#8375) a model that is not installed,
  or cannot run on this Mac, is a 409 whose detail names the model and the fix (Settings › AI › Local
  models), never a 500. Pinned: `TestBioModelAndSources.test_missing_local_model_is_409_with_the_fix`.
  Inspector half: the message is not yet drawn in the pane.
- `kg.entity.bio.mentions-are-input` — **[PARTIAL]** (#8375) the biography prompt is built from the
  entity's anchored mentions (their excerpt and page label) as well as its accepted claims, so an
  entity with mentions and no claims still gets a biography. Pinned:
  `TestBioModelAndSources.test_mentions_without_claims_are_in_the_prompt`.
- `kg.entity.bio.cites-page-and-line` — **[WAITING]** every sentence of the biography cites its page
  and line. The record holds a page label on each mention and no line number, so the line is not yet
  citable. Needed: whether a line is the line on the page the mention's character span falls in (computed
  from the document's text), or the line is left out and only the page is cited.
- `kg.entity.bio.proposal-until-accepted` — **[GAP]** the biography is a model proposal until a person
  accepts it, and is drawn again when the entity's mentions or claims change.
- `kg.entity.bio.readable-paragraph-at-one-fact` — **[GAP]** the deterministic readable paragraph is shown
  as soon as the entity has one accepted fact.

## First wave to pin (proposed — awaiting the creative director)

1. `kg.entity.select.inspector-shows-entity` (F2) — the live complaint: click an
   entity, inspector says "No selection".
2. `kg.entity.statements.loads-via-store` + `resyncs-on-change` (F3).
3. `kg.entity.source.one-anchor-builder` + `kg.entity.xsurface.same-anchor` (F5).
4. `kg.entity.rekey.on-focus-change` + `kg.entity.empty.no-claims` (D).

Everything else is the larger design, pinned in later waves.

## Design decision needed (creative director)

Where does the entity pane live when no document is selected? Two honest options:

- **(a) Entity arm on `DocumentInspector`.** When `document == nil` and
  `kgFocusState.focusedEntityId != nil`, render the existing `EntityDigestContent`
  (header · biography · appears-in · statements) for that entity — the inspector's
  own entity surface, already anchoring to source. Smallest change; one entity view.
- **(b) Filter the KG tab.** Key `KnowledgeGraphInspectorSection` on
  `focusedEntityId` and show only that entity's claims. Rejected as primary: that
  section is the *document's* graph (`documentKnowledgeGraph(documentId:)`), it has
  no document to load when a collection is selected, and it would mean a second
  entity-statements renderer beside `EntityDigestContent`.

Recommendation: **(a)**, with `EntityDigestContent`'s claim load moved onto
`ClaimStore.loadClaims(forEntity:)` so the pane and the ontology panel read the same
scope, and its rows kept on `ClaimSourceRequest.request(for:)`. The issue's proposed
`EntitySourceRequest` is not needed (F6).

## Findings (code evidence)

Paths relative to `fichero/fichero/`.

- **F1 — Entity → statements → source is already wired INSIDE a document.**
  `Views/Inspector/Knowledge/Entities/DocumentInspectorEntitiesTab+Rows.swift:56-59`
  (`entityDetailPane`) renders `EntityDigestContent` for the selected entity;
  `Views/Inspector/Knowledge/EntityDigestView.swift:679` loads
  `listClaims(entityId:)`; provenance rows post `ClaimSourceRequest.request(for:)`
  to `claimSourceNavigationState` at `:513-518`, biography sentences at `:345-351`.
  `Views/Inspector/Document/DocumentInspector.swift:98-102` switches to the Entities
  tab on `focusedEntityId`; `DocumentInspectorEntitiesTab+Actions.swift:22-28`
  selects the focused row.
- **F2 — No entity arm when no document is selected (the defect).**
  `Views/Shell/ContentView/ContentView+StateEvents.swift:140-149`: for the Entities
  collection (`isEntityLibrarySelection`) a selection focuses the entity and sets
  `detailDocument = nil`. `ContentView+StateSelection.swift:25-75` (`inspectorDocument`)
  then has no grid doc, no page focus, no sidebar folder (a KG collection is not a
  folder) → nil. `DocumentInspector.swift:85-89` renders `emptyState` ("No selection",
  `:147-152`). Same path from the force graph
  (`Views/Library/ViewModes/Graph/Ontology/ForceDirectedGraphView+Render.swift:107`) and
  the ontology list (`OntologyBrowser+List.swift:99`). `LibraryView+Selection.swift:319-326`
  tries to root `detailDocument` on a source document but only when that document is
  in the current listing — never true for a KG collection.
- **F3 — Digest bypasses the store and never resyncs.** `EntityDigestView.swift:670-690`
  calls `entityService.listClaims` directly and has no `claimStore.changeToken`
  observer (grep: 0 hits in that file). Contrast `OntologyBrowser+Detail.swift:38-47,
  73-90`, which loads via `claimStore.loadClaims(forEntity:force:)` and resyncs on
  `changeToken`. `ClaimStore.loadClaims(forEntity:)` is at `Models/ClaimStore.swift:104-115`;
  `changeToken` at `:65`.
- **F4 — The KG inspector section is document-keyed, not entity-keyed.**
  `Views/Inspector/Knowledge/KnowledgeGraph/KnowledgeGraphInspectorSection.swift:170`
  (`.task(id: documentId)`), `+Actions.swift:52-61` (`documentKnowledgeGraph(documentId:)`).
  It reads `kgFocusState` only to WRITE focus (`+Actions.swift:32-48`), never to filter.
  Keying it on `focusedEntityId` would require a document it does not have in the
  collection case — the reason option (b) is rejected.
- **F5 — Two anchor builders.** `Models/ClaimSourceRequest.swift:54-98` applies the
  precision rule (span > region > page-only; zero-length span = absent; fields carried
  only at the earned precision). `Views/Library/ViewModes/Graph/Ontology/Claim/ClaimSummaryCard+Details.swift:530-563`
  (`openClaimSourceRequest`) forwards `charStart/charEnd` and `bbox` unconditionally,
  with no `destination` and no precision. Callers of the second: `ClaimSummaryCard+Details.swift:301,371,438,579`,
  `OntologyBrowser+Detail.swift:28`, `KnowledgeGraphInspectorSection+Views.swift:122,142`,
  `EntityKindRow+ClaimBlock.swift:422-424`, `DocumentKGWebPaneCoordinator{MacOS,iOS}.swift:516/501`.
  The consumer (`ContentView+StateEvents.swift:397-448`) forwards whatever it is given
  as `charStart/charEnd/bbox`, so the two builders can differ on whether a highlight is
  drawn for the same claim.
- **F6 — `EntitySourceRequest` is not needed.** An entity has no location; each
  statement does, and the statement rows already anchor via `ClaimSourceRequest`.
  Opening the entity itself was ruled to be the scoped mention search
  (`DocumentInspectorEntitiesTab+Menus.swift:248-262`, `openEntity`). Deriving one
  anchor for an entity from "its claims" would pick an arbitrary page — the
  approximate-location class `ClaimSourceRequest` exists to forbid.
- **F7 — Backend is sufficient.** `Services/EntityService+Entities.swift:109`
  (`listClaims(entityId:limit:)`) → `GET /api/claims?entity_id=…`; no server change.

Existing coverage (kept, all pass today): `fichero/Tests/Unit/general/Models/KGFocusStateTests.swift`
(focus transitions), `Models/ClaimSourceRequestTests.swift` (precision rule),
`Views/Inspector/SourceNavigationContractTests.swift` (request shape),
`Views/Inspector/InspectorNavigationScopingTests.swift` (per-window cursor),
`Views/Inspector/KnowledgeGraphInspectorSectionTests.swift` (routing sweep),
`Views/Library/ClaimSummaryCardTests.swift`. Nothing pins the inspector showing an
entity without a document, the store routing of the digest's claims, the empty
state, or the same-anchor invariant.

## Triaged from the backlog (2026-10-04)
- `kg.entity.claimstore-scope-is-per-window` — **[GAP]** (#4913) two windows on one library each focused on a different entity show their own entity's claims; ClaimStore holds one scope per library today, so the last loader wins.
- `kg.entity.appears-in.single-click-opens-the-page` **[BROKEN]** (#5007): a single click on a page in an entity card's Appears In list goes to that page, and the region highlighted for a diary entry covers exactly that entry, from its heading to its last line.
