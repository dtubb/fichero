# Reader and preview — Design Spec

> Milestone: reader-view (GitHub #313)
> Manual: TBD — the user manual needs a "Reading a document" section: the Page/Knowledge/Notes
> tabs, what each Knowledge sub-mode (Statements/Entities/Claims/Graph/Timeline/Map/Related)
> shows, and that clicking a statement reveals its source passage without losing your place.

> Design-led spec (Testing Constitution). The creative director owns the intent; tests
> enforce it; code makes them pass. One line per behavior, each cited by its pinning test.
> **Status: DRAFT — PASS 1 of 2** (built behaviors only, grounded in disk 2026-09-18; the
> fold-in of the legacy "Reader View - Page" milestone's issues, and the 14 issues from the
> `library-view-modes.md` ledger waiting on this spec, is PASS 2 — a fold plan follows this
> spec's own behaviors, no issues moved yet).
> Tags: **[OK]** behaves this way today · **[PARTIAL]** implemented, not fully verified/tested
> · **[BROKEN]** regression, code contradicts the line · **[GAP]** intended, never built.

## The parts

This is one spec in one file. It was built from `reader-view`, `preview-surface`, `preview-magnifier`, `reading-markup-annotations`,
`editable-reader` and `reader-overlay-frame-identity` (#8514); every line id, tag and test is unchanged, and `specs/_moved.yaml` maps each
old path to this file. The order of work is the milestone's issue order in the GitHub Project, not this file. A reference to one of the
old file names is to its section below.

| Section | Was |
|---|---|
| "Intent (the design)" to the end of the Reader's own sections | `reader-view` |
| "Preview surface" | `preview-surface` |
| "Preview magnifier" | `preview-magnifier` |
| "Reading markup and annotations" | `reading-markup-annotations` |
| "The editable reader" | `editable-reader` |
| "Reader overlay frame identity" | `reader-overlay-frame-identity` |

## Intent (the design)

The Reader is one of the three surfaces the standing rule protects from ever merging into
each other: **Preview, Reader, and Inspector never merge** — Preview is the quick look, the
Reader is the WebKit-hosted, page-by-page reading surface, and the Inspector is curation and
metadata. This spec covers the Reader's OWN internal structure only: what tabs it has, what
each tab shows, and how a click on one surface reaches another without losing your place.

The Reader collapses what used to be ~10 separate WebKit modes into three top-level tabs —
**Page** (read the source), **Knowledge** (explore what we know), **Notes** (the human
reading layer) — with the Knowledge tab further split into native sub-modes (Statements,
Entities, Claims, Graph, Timeline, Map, Related). A single **lens** enum
(`ReaderLens`) is the one user-facing inventory of every surface that actually exists; the
two-enum split beneath it (`ReaderTab` for the top-level tab, `KGSurfaceTab` for the
Knowledge sub-mode) is internal vocabulary the lens maps onto — one user-facing list, two
internal switches, no third source of truth. This spec does not cover the Library's own view
modes (`library-view-modes.md`) or the Preview pane; a lens/tab existing in the enum is a
promise that its surface renders, not a description of the Library or Preview.

**Ratified rulings honored here, not restated:** `modes-to-panes.md`'s
`m2p.reader-consults-the-plan` — the Reader pane renders whatever
`PaneContentPlan.plan(for: viewMode).reader` decides, never routing off a resolved `Document`
alone; and that same spec's "renditions per surface" matrix (§"Selection (`AppViewMode`) |
Library | Source/Preview | Reader | Inspector"), which is the authoritative answer for what
each SELECTION KIND shows in the Reader — a workflow's run log, a chat's document, an
entity/claim row's readable paragraph (still GAP there, see below), and so on. This spec is
downstream of that matrix for document selections specifically; it does not re-litigate which
selections reach the Reader at all.

**`kg-readable-representation.md`'s `kg.read.lives-in-reader` ruling** — the entity biography
paragraph is DESIGNED to live in the Reader, not the Inspector — is cited, not restated: it
remains **[GAP]** there today (the paragraph still renders in the Inspector,
`DocumentInspector.swift:207`). This spec's own Statements lens is the Reader-side surface
that ruling will eventually redirect into; see section D below for the plain statement of the
Statements/Claims overlap the maintainer asked about.

The layers drawn on a page and on each line in the lines mode (#5414) — translation, names,
statements, notes — are specified once, for every page surface, in `layers-on-the-source.md`.

Surfaces: `ReaderLens` (`Views/Reader/Surfaces/ReaderLens.swift`), `ReaderTab`
(`Views/Reader/Surfaces/ReaderTab.swift`), `KGSurfaceTab`
(`Views/Reader/Knowledge/DocumentKGSurface.swift`), `DocumentKGWebPane` (the WebKit host for
Transcript/Statements), `DocumentKGSurface` (the native-vs-WebKit dispatcher for the
Knowledge tab), `PaneContentPlan.ReaderPageRoute`/`ReaderSubject`
(`Views/Shell/PaneContentPlan.swift`), `ContentView+SourceNavigation.swift`
(`sourceRevealDocument`), `ReaderPassageFocus` (`Views/Reader/Page/ReaderPassageAnchor.swift`).

## Behaviors (each → one pinning test)

### A. The lens is the one inventory; two internal switches, no third source of truth

- `reader.lens.every-lens-maps-to-a-surface-that-exists` — **[OK]** every `ReaderLens` case
  maps to a `ReaderTab` (via `.tab`) and, for the Knowledge lenses, a `KGSurfaceTab` (via
  `.representation`) — a lens existing is a promise the surface renders, not aspirational
  naming. Verified at HEAD: `ReaderLens.swift` has exactly nine cases (page, statements,
  entities, claims, graph, timeline, map, related, notes); the deliberate absence of a
  "Translation" lens is stated in the enum's own doc comment ("a lens that goes nowhere is
  the menu lying"). Pinned (file `fichero/Tests/Unit/general/Views/Reader/
  ReaderLensInventoryTests.swift`, suite `ReaderLensInventoryTests`):
  `ReaderLensInventoryTests.lensesAreAnInventory`,
  `ReaderLensInventoryTests.noLensGoesNowhere`.
  Test file: `fichero/Tests/Unit/general/Views/Reader/ReaderLensInventoryTests.swift`.
- `reader.lens.round-trips-tab-and-representation` — **[OK]** `ReaderLens.lens(for:
  representation:)` is the exact inverse of `.tab`/`.representation` — restoring saved state
  or a menu-bar selection lands on the same row the pane head shows, and every knowledge lens
  names a DISTINCT `KGSurfaceTab` (no two lenses silently collapse onto one sub-mode). An
  unknown sub-mode falls back to `.entities` rather than crashing. Pinned (same file, suite
  `ReaderLensInventoryTests`): `ReaderLensInventoryTests.lensesDoNotCollide`,
  `ReaderLensInventoryTests.lensRoundTrips`,
  `ReaderLensInventoryTests.unknownRepresentationFallsBack`.
  Test file: `fichero/Tests/Unit/general/Views/Reader/ReaderLensInventoryTests.swift`.
- `reader.head.is-the-one-lens-selector` — **[OK]** the Reader's own top-tab bar was retired
  (R3, 2026-08-23) in favor of the pane head's lens selector — the head and the menu bar read
  ONE published lens, not two independent pickers that could disagree. Pinned (same file,
  suite `PaneHeadWiringGuardTests`): `PaneHeadWiringGuardTests.tabBarRetired`,
  `PaneHeadWiringGuardTests.oneBindingRenderedTwice`.
  Test file: `fichero/Tests/Unit/general/Views/Reader/ReaderLensInventoryTests.swift`.

### B. Every Knowledge sub-mode is mounted, not a stub

- `reader.knowledge.every-sub-mode-is-mounted` — **[PARTIAL]** (→ #4867) `DocumentKGSurface`'s dispatcher
  mounts a REAL view for all eight `KGSurfaceTab` cases, none a placeholder: Transcript and
  Statements (`.digest`) render inside the shared `DocumentKGWebPane` WKWebView (kept alive
  across tab switches via a ZStack + opacity swap, so scroll position survives); Graph mounts
  `ForceDirectedGraphView`; Timeline mounts `KGTimelineView`; Map mounts `KGMapView`; Claims
  mounts `KnowledgeGraphInspectorSection`; Entities mounts `DocumentInspectorEntitiesTab` (the
  SAME component the Inspector's own Entities tab uses); Related mounts
  `DocumentInspectorRelatedTab` (ditto, "a second implementation would be a second answer to
  what this is related to"). Verified at HEAD: `DocumentKGSurface.swift`'s `content`/
  `nativeTabContent` (`:294-462`) — every case in the `switch activeTab` has a real
  construction, not `EmptyView()` (the only `EmptyView()` cases are `.transcript`/`.digest`,
  which correctly go to the WebKit pane instead, not because they're unbuilt). No dedicated
  render test asserts every case mounts without crashing; grounded in reading the exhaustive
  switch directly (a new `KGSurfaceTab` case fails to compile here until decided, the same
  discipline `PaneContentPlan.Cell.readerPageRoute` uses).
- `reader.knowledge.map-and-timeline-scope-to-this-document` — **[OK]** the Reader's Map and
  Timeline sub-modes are scoped to the document being read (`sourceDocumentId: documentId`
  passed to both `KGTimelineView` and `KGMapView`), not the whole library's first 500 claims —
  a document-scoped reading surface showing library-wide data because the scope parameter was
  missing was the actual defect this fixes. Pinned:
  `MapLensScopeTests.testTheReaderScopesBothSurfacesToItsDocument` (file
  `fichero/Tests/Unit/general/Views/Library/MapLensScopeTests.swift`, suite
  `MapLensScopeTests`).

### C. Passage-level source reveal (landed tonight, e71bb070b, #4834/#4852)

- `reader.reveal.transient-state-preferred-over-shown-document` — **[BROKEN]** (→ #4834, retagged
  2026-09-19 from the maintainer's own test session — was **[OK]**) clicking a sentence in the
  entity's biography does NOT make Reader and Preview follow; Preview shows "No selection"
  throughout. **The lesson, stated plainly**: `ClaimSourceLandingTests` (cited below) passed
  and this behavior still failed on screen, because those tests are source scans and pure
  functions — none of them mounted a pane. A green pinning test proved the mechanism's shape;
  it never proved a real pane reads it. **Cause, VERIFIED on disk (2026-09-19)**: the reveal's
  own call to `focusClaim` omits the entity argument, so `focusClaim` assigns its default —
  `nil` — unconditionally, clearing the focused entity; a regression of e71bb070b (Slice A),
  fixed in 3f017efac, build passes, but NOT yet seen working (tests haven't executed). Tag stays
  BROKEN until the maintainer sees it work. See `kg-readable-representation.md`'s
  `kg.read.sentence-opens-source-highlighted`. What follows (verified at HEAD:
  `sourceRevealDocument`
  is set, read by Preview and the Reader...) describes the mechanism as designed and
  unit-tested — the claim under test, now known false in the running app: a
  click on a knowledge surface (a statement, a claim) reveals its source in the Reader and
  the source image WITHOUT changing the current selection or switching sidebar mode — Preview
  and the Reader prefer a transient `sourceRevealDocument` over whatever document is
  otherwise "shown," while the Inspector never reads it and keeps the entity it was already
  showing. Verified at HEAD: `sourceRevealDocument`
  (`Views/Shell/ContentView/ContentView+SourceNavigation.swift:129-190`) is set by
  `focusKGSourcePreview`/the resolved-location path, read by Preview and the Reader, and
  explicitly never read when computing `inspectorDocument`. It clears on any real selection
  change or focus change (guarded against a same-frame resolve wiping its own write) and
  never reaches the workflow-run selection. Pinned:
  `ClaimSourceLandingTests` (file `fichero/Tests/Unit/general/Views/Library/
  ClaimSourceLandingTests.swift`, suite `ClaimSourceLandingTests`; cases "a knowledge-surface
  reveal never writes sidebar mode or selection," "inspectorDocument never reads
  sourceRevealDocument," "a real sidebar or browser selection change clears the reveal," "a
  knowledge-surface reveal never reaches the workflow run selection").
- `reader.reveal.destination-is-explicit-not-a-silent-default` — **[BROKEN]** (→ #4834, retagged
  2026-09-19 from the maintainer's own test session — was **[OK]**) clicking a claim in the
  Inspector goes to the page, the highlight is not precise, and he loses his place — the
  "reveal without losing your place" property this behavior and its sibling above both claim
  does not hold on screen. **The lesson, stated plainly**: `ClaimSourceLandingTests` (cited
  below) passed and this behavior still failed live, because those tests are pure-function/
  contract tests — none mounted a pane. **Cause, VERIFIED on disk (2026-09-19), the same root
  cause as the sibling above**: `focusClaim` is called without the entity argument and clears
  the focused entity, a regression of e71bb070b (Slice A); fixed in 3f017efac, build passes, but
  NOT yet seen working (tests haven't executed). Tag stays BROKEN until the maintainer sees it
  work. What follows (about 25 construction sites audited...)
  describes the mechanism as designed and unit-tested, now known false in the running app: a
  source request now STATES its destination (`.reader`, or both panes) rather than falling
  back to a silent `.reader` default — about 25 construction sites were audited; knowledge
  surfaces that are wired ask for both panes, navigational surfaces (source outline,
  annotations, the artifacts inspector) keep opening the Reader deliberately, and surfaces not
  yet wired state `.reader` explicitly so their behavior is provably unchanged, not
  accidentally inherited. Pinned: `ClaimSourceLandingTests` (`"a .reader request still
  navigates through the selection-changing path"`, `"both highlight channels are posted from
  the one resolved request"`).
- `reader.passage-channel.has-a-second-producer` — **[PARTIAL]** (e71bb070b, → #4834 — tracked
  on its own spec, `kg-readable-representation.md`) the
  Reader's passage-highlight channel, `ReaderPassageFocus` — previously written only by
  in-page SEARCH matches — now has a second producer: following a claim's source latches the
  same passage anchor before navigating, reusing the identical match-then-clear mechanism a
  prior fix (787b624c2) built for search, rather than inventing a second highlight path.
  Verified mounted at HEAD: `ReaderPassageFocus` is read by `ReadingPaneView` and
  `PageContentPane+SourceHighlight.swift` (the actual highlight-drawing code), and written by
  both the search path and `ContentView+ClaimPassageLanding.swift` (the new claim-following
  path). Pinned: `ClaimSourceLandingTests` (`"a claim with a quote latches a passage anchor
  before navigating"`, `"the latch is consumed by the document that used it, not by another"`,
  `"following a claim source records and posts a passage anchor"`). PARTIAL rather than OK:
  the maintainer's own confirmation that both highlights (passage + source-image region)
  render live together is still open, per `kg-readable-representation.md`'s
  `kg.read.span-reuses-existing-location-resolver`, which this behavior is the Reader-side
  half of — cited there, not duplicated as a second open question here.

### D. The Statements/Claims overlap, stated plainly (#4855)

The Reader's Statements lens (`KGSurfaceTab.digest`) and Claims lens
(`KGSurfaceTab.claims`) render the SAME underlying `KnowledgeClaim` rows two different ways —
Statements as WebKit prose grouped by entity, Claims as a native, source-grouped list — and
today each lens's tooltip describes itself using language that belongs to the OTHER lens.
This is `kg-readable-representation.md`'s own finding
(`kg.read.statements-lens-becomes-the-paragraph`, **[BROKEN]**, #4855) and is cited here, not
re-diagnosed: that spec already verified the exact lines
(`DocumentKGSurface.swift:101`/`:105`) and named the direction — Statements should become the
readable paragraph the entry composer produces (`kg.read.lives-in-reader`'s eventual home),
while Claims stays the structured, editable table, so the two differ in KIND (prose versus
data) instead of overlapping in "statement" language. This spec's own `helpText` values above
(`DocumentKGSurface.swift:100-101`) are the exact evidence that finding cites; nothing further
to add here beyond confirming, from this spec's own reading of the same file, that the
overlap is real and unresolved.

## PASS 2 — the fold (25 issues read fresh: the 14 waiting + #248's 11)

Reading every body fresh surfaced a correction the titles alone didn't show: several of the
14 "waiting on reader-view" issues turn out to be about the **Preview** pane, not the
Reader's WebKit surface — `PDFPageWithToolbar` (`Views/Preview/PDFViewer/`), `DocumentCanvas`
(`Views/Preview/`), and the sibling-swipe image-viewer code (`Views/Preview/ImageViewer/`)
are all Preview components. They were mis-scoped as reader-view candidates by title
resemblance ("reading surface," "document canvas") to actual Reader vocabulary. Corrected
below rather than folded in on a title match.

### E. New Page-tab behaviors (fits, cited from HEAD, moved onto #313)

- `reader.page.scope-selector` — **[GAP]** (#1749, #1483 — the same ask filed twice) the
  WebKit/text reading view should offer a scope selector — current page / folder / parent /
  grandparent — reusing the existing at-page/at-folder scoping concept (an already-closed
  earlier feature) rather than
  inventing new scope levels. Not verified as built.
- `reader.page.catalogue-pane-and-transcript-always-shows` — **[GAP]** (#1567) a separate
  Catalogue/Content pane (left of the reading surface) showing the structured extraction
  output, distinct from the transcript stream; and the WebKit transcript should always render
  SOME transcript for the selection, including the aggregated transcripts of a parent's
  children (a chapter PDF's per-page transcripts), not "No transcript available" when
  children have them. The issue's OWN separate ask — transcript click-to-source — is now
  substantially built: `reader.reveal.transient-state-preferred-over-shown-document` and
  `reader.passage-channel.has-a-second-producer` above are exactly that mechanism, landed
  since this 2026-06 issue was filed. Not verified as built for the catalogue-pane and
  parent-aggregation halves.
- `reader.lens.translation-not-yet-built` — **[GAP]** (#2093, #3544 — the same gap, #3544
  additionally proposing Transcription+Translation as sub-tabs under Page once shared
  sub-tab support lands) a first-class translation lens — view a document/page WITH its
  translation side-by-side or toggled, at doc/page/passage granularity, persisted as a
  reusable artifact — does not exist. `ReaderLens.swift`'s own doc comment already states
  this precisely: "Translation is absent because it does not exist… a lens that goes nowhere
  is the menu lying." This behavior gives that absence its own line with the issues that ask
  for it, rather than leaving it only as a code comment. Not built.
- `reader.lens.book-view-not-yet-built` — **[GAP]** (#1194) a full-document "Book" reading
  mode — the complete transcription typeset as continuous prose (not page-by-page), with
  claim passages and entity names highlighted inline and a claim popover on click — is a
  lens this spec's inventory does not have. This is a NEW lens proposal, not an extension of
  an existing one (Page shows source page-by-page, Statements is per-entity SVO prose, Notes
  is markup) — a genuinely new reading mode. Not built.
- `reader.page.selection-scope` — **[GAP]** (#4597) with multiple items selected, the Reader
  should show the SELECTED items, not the whole folder — the same "selection scope, not
  ambient scope" principle `library.chrome.select-all-follows-the-visible-surface` and
  `library.canvas.trackpad-scroll-pans`'s neighbors already apply elsewhere in this codebase.
  Not verified as built.
- `reader.page.word-level-source-and-find` — **[GAP]** (#4405) two behaviors the issue argues
  are one feature (both are "given a position in the text, show me where that is on the
  page"): clicking a word or line reaches its source region (page-level ships first, honestly,
  before per-word bounding-box geometry exists; never approximating a location it can't
  prove); and an in-reader Find with match count and next/previous, native-Find-equivalent.
  Builds directly on `reader.reveal.transient-state-preferred-over-shown-document` and
  `reader.passage-channel.has-a-second-producer` above — the "one cursor" constraint the issue
  states (a click, a search step, and a scroll all move the SAME focus) is exactly what those
  two behaviors already guarantee for the claim-following case; this issue extends the same
  mechanism to word-level clicks and to search. Not built.
- `reader.page.inline-transcription-editing` — **[GAP]** (#4375) editing a page's transcription
  directly in the WebKit reader, in place, rather than requiring a trip to the inspector.
  The issue's own scoping is the honest one: the mechanic (`contenteditable` + the existing
  script bridge) is easy; the integrity work is real (offset remapping for dependent KG/bbox
  spans, the audited save path, concurrent-write watermarking, diplomatic-vs-normalized
  ambiguity). Not built.
- `reader.page.highlight-layer-precedence` — **[GAP]** (#4355) with several highlight kinds
  now live in the Reader (find-in-page matches, recognized-text bounding boxes, knowledge
  highlights, selection/annotations), which one is visually "in front" should be a function of
  the visible split/pane, not every layer drawing independently and turning the page to
  visual noise. Not built.
- `reader.page.transcript-wraps-not-clips` — **[OK]** (#3805, #4385) the transcript wraps at a narrow pane width and
  does not clip. `document_view.html` gives `.transcript-page` `max-width: 100%` and the body `overflow-wrap: anywhere`
  with `overflow-x: hidden` (the earlier "BROKEN at HEAD" reading predates #4385; `grid-template-columns` is not what
  bounds the track). *Tests:* `ReaderTranscriptWrapTests` (a 4000-character unbroken line at 120, 200, 400 and 900pt
  never overflows; a negative control reproduces the pre-fix overflow; needs a GUI-session shell, #6111) and
  `fichero-server/tests/unit/core/test_document_view_template.py`.
- `reader.page.sepia-paper-themes` — **[GAP]** (#3721) Sepia/Paper reading themes on top of
  the existing Match App/System choice, driving the same CSS custom properties the Reader
  already var-drives (`systemThemeCSS()`/`themeInjectionScript()` in
  `DocumentKGWebPane.swift`) — no new injection path needed, just new theme values. Not built.
- `reader.surfaces-read-annotation-store-optionally` — **[PARTIAL]** (#4898) `ReadingPaneView`/
  `PageContentPane` read `AnnotationStore` as an optional `@Environment` value rather than
  force-unwrapping it, per house rule #4513 (degrade, never trap). Built: `dbf5b983d`. It was a
  defensive hardening fix, not a confirmed-reproduced one — the commit's own message says it
  could not reproduce the crash trigger from a clean launch. PARTIAL because nothing tests
  either half: a PLAIN unit test CAN cover the nil-safety half today — `pageAnnotations`,
  `loadAnnotations()`, and the four `addNote` paths can be extracted as functions taking
  `AnnotationStore?` directly and called with `nil`, asserting a graceful no-op/`[]` rather than
  a crash, no view mounting required. What a plain test CANNOT prove is that the app ever
  actually mounts `ReadingPaneView`/`PageContentPane` with a nil store in a real ancestor chain
  — that half still needs a mounted reproduction (an XCUITest from the exact restored-scene
  path that triggers it, if one is ever found), and a test that only covers the nil-safety half
  would keep passing even if the real trigger were never real to begin with.
- `reader.one-renderer-handles-writing-direction` — **[GAP]** (#4915, recorded from the
  source-model spec work, branch `spec/page-model`, `specs/source/models-chains-and-projects.md`
  — not in this tree) one code path renders a document's text, and a document's actual
  language/script drives both its `lang` and its writing direction. Verified: TWO separate
  Reader renderers exist today — the native `Views/Reader/Page/DocumentTextReader.swift` and
  the engine's HTML template `api/templates/document_view.html`, which hard-codes
  `<html lang="en">` (line 2) regardless of the document's own language. Verified: neither file
  contains any `dir=`/RTL/writing-direction handling — zero hits by grep in either. Not built.

### F. Redirected to an existing spec

- **#2515** (reader toolbar overlaps the library/filmstrip; overflow doesn't collapse to "…"
  before it does) → `panes-workspaces.md`, which already owns toolbar/mini-toolbar overflow
  chrome (see this spec's own earlier fold of #125/#251). New behavior there:
  `panes.toolbar.reader-overflow-collapses-before-overlapping` [GAP].
- **#2419** (PDF viewer needs the magnifier/loupe control at the bottom, matching the image
  viewer) → `preview-magnifier.md`, whose entire scope is the magnifier control. New behavior
  there: `magnifier.pdf-viewer-has-the-loupe-too` [GAP].

### G. Verify-close — evidence posted, left OPEN, not closed here

- **#4605** ("Restore the reader graph view: subject-verb-object statements laid out") — the
  complaint this issue describes (a graph surface that "used to exist" and became reachable
  only through the menu bar) is verified FIXED by the R3 lens reform this spec's section A
  documents: `KGSurfaceTab.graph` → `ForceDirectedGraphView` is a live `ReaderLens` case,
  reachable from the pane head, not menu-bar-only. NOT independently verified: whether the
  graph specifically renders "subject-verb-object statements... laid out" (an SVO-statement
  layout) versus the entity-co-occurrence network `ForceDirectedGraphView`'s own doc comments
  describe — those may be the same thing described two ways, or two different asks. Left
  OPEN for the maintainer to confirm which.

### H. Waiting on a spec that doesn't exist (left on the legacy milestone, not moved)

Reclassified from "waiting on reader-view" (already resolved by Pass 1) to "waiting on a
Preview-surface spec" (still doesn't exist) after reading the bodies fresh — all six are
Preview-pane components, not Reader ones:

- **#2257** (PDFPageMapView, a 2D page grid) — `PDFPageWithToolbar` is `Views/Preview/
  PDFViewer/`.
- **#2090** (multi-page 1-up/2-up/N-up layouts) — names `DocumentCanvas.swift`/
  `PDFPageView.swift`, both `Views/Preview/`.
- **#2040** (multi-select continuous-scroll preview) — its own title says "preview"; body:
  "the image preview becomes a continuous scroll."
- **#1817** (continuous-scroll multi-image viewer) — "the image viewer," `Views/Preview/
  ImageViewer/`.
- **#1747** (unify page/image navigation, "document canvas") — same `DocumentCanvas.swift`
  as #2090.
- **#1552** (swipe changes pages on PDF, not images, in a folder) — `PDFPageController`,
  the image-viewer sibling-swipe gesture — both `Views/Preview/`.

Also waiting on the same not-yet-existing spec, from #248:
- **#4587** (Preview zoom-out has no sensible floor at 1%) — Preview's own zoom control.

### I. Maintainer triage — no home found

- **#1253** (bidirectional scroll sync, Reader's WebKit transcript ↔ Preview's native PDF
  viewer) — genuinely cross-surface: the Reader half already has the mechanism this spec
  documents (`ReaderPassageFocus`), but syncing INTO Preview needs the Preview-surface spec
  that doesn't exist yet, and "keep two different panes in scroll sync" isn't obviously
  either surface's spec to own alone.
- **#973** (book-aware page numbering + chapter markers via Apple Intelligence detection) —
  fundamentally a backend detection + citation-label feature (`Document.metadata
  ['book_structure']`, rendered in `ClaimSummaryCard`/`EntityKindRow`), not a Reader-tab
  question; no spec read this pass owns citation-label formatting.
- **#1491** (TL-3: source outline endpoint, hierarchical drill-down API) — backend-only
  ("Thinking Layer" program, `docs/contributor_manual/architecture/thinking-layer.md`), no UI surface of its own
  to fold into.

### Fold table (issue → spec → behavior id → tag)

| Issue | Spec | Behavior id | Tag |
|---|---|---|---|
| #1749, #1483 | reader-view | `reader.page.scope-selector` | GAP |
| #1567 | reader-view | `reader.page.catalogue-pane-and-transcript-always-shows` | GAP |
| #2093, #3544 | reader-view | `reader.lens.translation-not-yet-built` | GAP |
| #1194 | reader-view | `reader.lens.book-view-not-yet-built` | GAP |
| #4597 | reader-view | `reader.page.selection-scope` | GAP |
| #4405 | reader-view | `reader.page.word-level-source-and-find` | GAP |
| #4375 | reader-view | `reader.page.inline-transcription-editing` | GAP |
| #4355 | reader-view | `reader.page.highlight-layer-precedence` | GAP |
| #5466, #5473 | reader-view | `reader.highlight.search-hits-all-lit` | OK |
| #3805 | reader-view | `reader.page.transcript-wraps-not-clips` | BROKEN |
| #3721 | reader-view | `reader.page.sepia-paper-themes` | GAP |
| #2515 | panes-workspaces | `panes.toolbar.reader-overflow-collapses-before-overlapping` | GAP |
| #2419 | preview-magnifier | `magnifier.pdf-viewer-has-the-loupe-too` | GAP |

## Node-model/prototype-system EPIC family — for the maintainer, comparison only

Four open issues describe the same underlying "Tinderbox-style prototypes/classes" idea,
filed across more than a year, none marked as superseding another:

| Issue | Filed | What it adds beyond the others |
|---|---|---|
| **#1570** | oldest (lowest number) | The broadest framing: "Phase 1 workspace-items → Phase 2 general" — proposes a staged rollout starting from workspace items specifically, generalizing later. The only one of the four that proposes a PHASING plan rather than a single scope. |
| **#1741** | mid | Framed as a revisit — "Class / prototype system — revisit after code cleanup" — the only one that explicitly makes the work CONDITIONAL on a prior cleanup landing first, rather than standalone. |
| **#2081** | mid-late | The most FULLY SPECIFIED of the four: "prototypes (classes) + aliases + entities-as-nodes (Tinderbox-for-archives)" — names three concrete sub-features (prototypes, aliases, entities-as-nodes) rather than one phrase, and is the one most other issues in the fold cross-reference (#2114 names it directly as the hook it extends). |
| **#2114** | newest | The narrowest and most ACTIONABLE scope: "Prototype definitions + attribute inheritance + resolve prototype_key (extend the existing hook)" — the only one of the four that names an EXISTING hook to extend rather than proposing new architecture, suggesting partial groundwork may already exist for this one specifically. |

No disposition proposed here — this is the comparison the maintainer asked for, not a
recommendation for which one carries the work.

## Triaged from the backlog (2026-10-04)
- `reader.page.selected-page-scope` — **[PARTIAL]** (#4559, #6579) selecting one page of a PDF shows that page in breadcrumb, preview and Reader, and the Reader lists only that page, not the whole document transcript. *Owner 2026-11-13 (#6579): the build is `reader.content.page-only-by-default` below. Built: the transcript tab asks for the selected page alone (`ReaderContentScope.pageIds`, `ReaderContentScopeTests`).*
- `reader.page.selected-page-stays-on-that-page` — **[OK]** (#8108; owner 2026-12-18, build 2026.12.17.2; app) selecting page N of a PDF shows page N and keeps it there, whichever list the page was selected in: the sidebar or the item list. Changing only the page moves the open PDF view to page N. It does not load the document again, reset the view's location to the first page, or rebuild the view. The sidebar's folder-change handler used to rewrite the detail document to the clicked page, which rebuilt the reader; it now moves the page-focus cursor only when the page belongs to the PDF already open (`SidebarFolderDetail.plan` with `pageClickMovesCursorOnly`, the item list's own test). *Tests:* `fichero/Tests/Unit/general/Views/PDFPageSelectionPathTests.swift`, `sidebarSelectionShowsPageNAndDoesNotReload` and `itemListSelectionShowsPageNAndDoesNotReload` (page 5 of a multi-page PDF: both paths take the cursor-only route and the view's page index is 4, with no detail rewrite).
- `reader.content-always-present` — **[GAP]** (#1445) Every page always shows a Content area (empty placeholder, never 'No transcript') and it refreshes live after Transcribe; same root cause as #5077.
- `reader.webcontent-gpu-crash-free-switching` — **[GAP]** (#1615) Switching documents or folders never kills the WebKit GPU process; recovery exists (06a32b50a) but the cause is unproven.
- `reader.ios.page-fills-pane` — **[GAP]** (#2497) on iPhone the reader page fits the available width with minimal margin, and double-tapping an icon in the library opens the preview (single tap selects).
- `reader.keyboard.navigate-without-mouse` — **[GAP]** (#3688) in the Reader, keys move between pages, jump by paragraph, move focus between entities/claims and trigger source-reveal, wrapping the WebKit content.
- `reader.fonts-and-colors-settings` — **[GAP]** (#3411) Settings offers Fonts & Colors for sidebar/library, reader, inspector editor and list preview (only editor.fontName/fontSize exist today in GeneralSettingsView.swift:18-19). The font a reading is drawn in is not one of these settings: it is the material's, set in Set Up, the recipe or on the source (`source.fonts.chosen-at-three-levels` in `source/languages-scripts-signs.md`, owner 2026-12-13).
- `reader.page-filmstrip` — **[GAP]** (#2484) the full-screen reader shows a collapsible thumbnail strip along the bottom that scrubs to a page or image (ImmersiveReaderView+Controls.swift:74 still a TODO).
- `reader.voiceover-paragraphs` — **[GAP]** (#3692) VoiceOver reads the archive text paragraph by paragraph and a custom rotor navigates by paragraph.
- `reader.voiceover-paragraph-to-note` — **[GAP]** (#3693) an accessibility action captures the current paragraph into a Reader note.
- `reader.select-all-selects-the-readers-text` — **[GAP]** (#4376) with the Reader focused, ⌘A selects all of the Reader's text; the Library half is built (library.chrome.select-all-follows-the-visible-surface) and the Reader half has no code or test.
- `reader.scope.current-page-only-is-one-click` — **[GAP]** (#5005) the Reader has a visible switch between the whole folder and just the selected page (the scope lens: selection, peers, parent, children).
- `reader.order.reveal-line-in-preview` **[PARTIAL]** (#5424): double-clicking a line in the Order tab or the Order pane, or clicking a line in the Reader, scrolls and zooms the linked Preview to that line and selects its box. One reveal action, shared by every surface. Tested through the real selection store. Ruled 2026-10-04: a single click in the Order list lights the box and the Inspector stays put; the Reader follows the caret, so moving onto a line by keys zooms too; a PDF page's Preview zooms as an image's does, from the same reveal rect. (`WindowState.revealSegments` → `InspectorPath.reveal`; the image Preview zooms with `zoomToNormalizedRegion`, the PDF Preview with `PDFZoomController.zoom(toNormalized:)`. `LineRevealTests` proves both surfaces give the same segment, box and zoom rect, that a reveal from the Inspector's own Order tab leaves the Inspector where it was, and that the rect zooms a real `PDFView`. Not yet seen in the app: no real click is driven.) **Built 2026-11-11 (ruling changed by the owner, for the READER only):** a click on a line in the Reader also selects it in the shared selection and shows its Segment pane in the Inspector (`source.editor.selection-is-shared-without-a-preview`, #6482); a single click in the Inspector's own Order list still leaves the Inspector where it is. Built as `WindowState.pickInReader` (the Lines click and the Content caret; with no Preview the window's own selection; the Inspector's Content tab shown only when the selection changed), `LineRevealTests.aReaderPickSelectsForTheWindowAndShowsTheInspector`; not yet seen in the app.
- `reader.page.header-icon-drags-the-page` **[GAP]** (#5290): the page header's one icon is a proxy icon: dragging it carries the page out, with the same payload as dragging the page from the Library. (The file name or 'file.pdf › Page N' title and the single icon landed in f75912435.)
- `reader.lines.image-above-text` **[PARTIAL]** (#5414): the Reader has a lines mode: down the page, each line's crop of the source image sits above that line's transcription, in reading order, and it follows the selection like the other Reader modes. (The Lines lens, `ReaderLinesView`: the working pass's lines (`ReaderLines.lines` over `SegmentStore.workingSegments`) in the engine's order, each cut by `SegmentPictureService` above the reading that counts; a selected line, or a selected word's line, is lit and scrolled to, and a click on a picture reveals it in the Preview through `WindowState.revealSegments`. `fichero/Tests/Unit/general/Views/Reader/ReaderLinesTests.swift` proves the rows, their pictures and readings, and the selection's lines over the recorded page. Left: the order is the engine's index, not a named reading order; not yet seen in the app.)
- `reader.lines.edit-saves-a-persons-reading` **[OK]** (#5414): a line's text is editable in place; a correction is saved as a person's reading through the same action the Inspector's reading editor uses. Tested through the real save action. (`InspectorReadingEdit.save`, the Inspector's Edit… save, through `ReaderTextEditRunner`: `fichero/Tests/Unit/general/Views/Reader/ReaderLinesTests.swift` shows the row's request is the Inspector's own `representation.create`, correcting and checked against the counting reading, and that unchanged words write nothing.)
- `reader.lines.zoom-scales-together` **[PARTIAL]** (#5414): zoom scales image and text together, and the line image is always drawn larger than its text so the hand can be read. (The Reader's own zoom (`webZoom`, 50%-300%) drives `ReaderLines.Metrics`: the picture's extent across the line is three times the words' point size at every zoom, proven in `fichero/Tests/Unit/general/Views/Reader/ReaderLinesTests.swift`; the drawn sizes are not measured on screen.)
- `reader.lines.pinch-zooms` **[PARTIAL]** (#6428; owner 2026-11-08; built by lane-onboard): a trackpad pinch zooms the Reader's lines exactly as the zoom buttons and ⌘+ / ⌘− do, through the Reader's own zoom (`webZoom`), picture and words together (`reader.lines.zoom-scales-together`), the same 50%–300% clamp, in every Reader mode (Lines, text, Immersive); a pinch never zooms the page's web view or the window instead. *Test:* the existing `ReaderLinesTests.swift` extended (a magnification gesture maps to the same `webZoom` step and clamp as the buttons). *Built, uncompiled:* the pinch on the Lines mode (`ReaderLinesView.onPinchZoom`, `ReaderZoom.scaled(from:by:)`). *Not built:* the pinch in the text and Immersive modes. *Test:* `fichero/Tests/Unit/general/Views/ReaderZoomTests.swift::linesPinch`.
- `reader.lines.follow-direction` **[PARTIAL]** (#5414): lines follow their direction: a vertical line's image strip stands beside its text column (direction from the cascade, #5411). (`ReaderLines.arrangement` from `SegmentStore.direction(of:)`, the Inspector editor's reading of it; a ttb/btt line stands beside a vertical editor, an rtl line reads above. Proven in `fichero/Tests/Unit/general/Views/Reader/ReaderLinesTests.swift`; not yet seen in the app.)

## What the Reader can highlight (read from the code 2026-10-04)

The Reader's page is the engine's served page (`fichero-server/src/fichero_server/api/templates/document_view.html`),
driven from the app through `window.fichero`. The colour a highlighted segment takes, and how a
region's lines show as its children, are owned by `source/segment-editor.md`, "Box colour and the
segment hierarchy" (`source.editor.hierarchy.reader-shows-regions`, #5426).

| Highlight | State | Where |
|---|---|---|
| A line | built | the Source view's selection is shown on the Reader's lines: `ReaderLineSelection.showLinesScript` calls the page's `showLines`, which lights each selected line's span (`selectedLineSpans`, `applyShownLines`, a CSS highlight). Pinned by `fichero-server/tests/unit/api/test_reader_selection.py` and `fichero/Tests/Unit/general/Views/ReaderLineSelectionTests.swift`. |
| A word | missing | `selectedLineSpans` matches only line ids; a selected word's id is skipped, so a word picked in Preview lights nothing in the Reader. |
| A region | missing | a region's id is skipped the same way; its lines are not lit. |
| Search hits | built | a library search lights every hit on the page from its anchors, the current one stronger (`ReaderSearchMatchState` → `pageHitsScript` → `__ficheroLightPageHits`); find-in-page counts and steps through matches (`ReaderFindInPage`). Both draw through one rule, `__ficheroLightHits` (CSS highlights `fichero-find`/`fichero-hit`, same colours). Pinned by `ReaderAllHitsTests` and `ReaderSearchPassageLandingTests`. |
| Statements (SVO claims) | partial | `highlightClaim` → `updateTranscriptHighlight` marks the FIRST text occurrence of the claim's `source_excerpt`, not the passage the claim is anchored to; a repeated phrase lights the wrong place. |
| Entities | partial | `highlightEntity` lights the excerpt of the entity's first claim, not the places the name occurs on the page. |

- `reader.highlight.word-from-selection` — **[GAP]** (#5155) a word selected in the Source view, the
  Segments list or the Inspector is lit in the Reader's text at its span, as a selected line is.
- `reader.highlight.region-from-selection` — **[GAP]** (#5155) a region selected elsewhere lights
  every line of that region in the Reader's text, and the Reader scrolls to its first line.
- `reader.highlight.statement-on-its-anchor` — **[GAP]** (#4932) a statement focused in the Reader
  lights the passage its anchor names (segment, reading and span), not the first match of its
  excerpt's text.
- `reader.highlight.entity-mentions` — **[GAP]** (#1659) an entity focused in the Reader lights every
  place its name occurs on the page, from its anchored mentions
  (`layers.entities.shown-on-text-and-image`), not one claim's excerpt.
- `reader.highlight.search-hits-all-lit` — **[OK]** (#5466, #5473) every search hit on a Reader page is
  lit at once, with the current one stronger: a library search's anchored hits on the page and
  the find bar's matches alike, through one rule (`__ficheroLightHits` in `ReaderFindInPage.swift`,
  one colour pair). Next/Previous in the find bar move the current match and leave the others
  lit; ending the search or dismissing the find bar unlights them all; an empty find does not
  unlight the search's hits. Pinned in a real `WKWebView` by `ReaderAllHitsTests`.
  The engine's search reports every match on the page as an anchored excerpt (#5473), up to a
  ceiling of 500 for pathological pages (`PAGE_HIT_CEILING` in `db/__init__.py`); the row's snippet
  is still the first. Pinned through `POST /api/search` by `test_routes_search_page_hits.py`.
  Test file: `fichero/Tests/Unit/general/Views/Reader/ReaderAllHitsTests.swift`.

## Content: one page by default, options in the bar, line by line, the order followed (owner 2026-11-13; #6579, #6576)

> The owner, 2026-11-13: with a page selected the Reader showed the neighbouring pages too
> (#6579) and gave no way to choose the reading order it follows, so a new Kraken order could not
> be read (#6576). Ruled: one page and no segments by default; the whole document when the
> document is selected; a visible options control in the Reader's bottom bar (the one component
> of `panes-workspaces.md`'s `panes.bar.one-filter-and-options-component`, not the pane-kind
> selector) turns on neighbouring pages, segments, notes and readings, per pane; the Reader works
> line by line as the Compare view does, each row editable and in its region's colour; the order
> it follows is shown and switched with the same picker the Segments list head and the
> Inspector's Order tab use. Bars, Focus and the build order are in `panes-workspaces.md` H.

- `reader.content.page-only-by-default` — **[PARTIAL]** (#6579, #4559; owner 2026-11-13) app and engine. With one page selected the Reader shows that page's text and nothing else: no neighbouring pages and, by default, no segment rows; with the document (the PDF, the folder) selected it shows the whole document, page after page under its page headings. The scope is the selection's, never a lens of its own: `reader.scope.current-page-only-is-one-click` is answered by this and the Neighbouring Pages option. The engine's derived text is asked for the one page (`GET /api/segments/document/{id}/text`), never the document and then cut. *Built (#6579):* a selected page is the transcript's `?pages=` filter, a document or folder selection has none (`ReaderContentScope`); *not built:* segment rows off by default, the engine `/text` read per page. *Tests:* `ReaderContentScopeTests` (a page selection yields one page; a document or folder selection yields every page); one engine read per page shown still to write.
- `reader.content.options-in-the-bottom-bar` — **[GAP]** (#6579; owner 2026-11-13) app. The Reader's bottom bar carries the Options menu of `panes.bar.one-filter-and-options-component`, visibly, NOT inside the pane-kind selector: **Neighbouring Pages** (the page before and the page after, each under its own heading), **Segments** (the line's ink strip above its row, `reader.lines.image-above-text`; off, the rows stay one editable row per line as the Compare view's, never prose: ruling 9), **Notes** (`layers.notes.*`), **Readings** (each line's other readings disclosed under it, `source.editor.reader-line-discloses-its-versions`); all off by default unless a workspace says otherwise; each kept per pane (`layers.toggle.remembered-per-pane`), so two Readers can differ. The pane menu's What to Show ▸ lists the same switches: one state, two doors. *Tests:* `ReaderOptionsTests` (to write: the four switches, their defaults, their per-pane keys; the pane menu and the bar read one state).
- `reader.content.one-line-per-segment-like-compare` — **[GAP]** (#6576, #6462; owner 2026-11-13) app. The Reader's content works as the Compare view does, line by line (`CompareViewModel.Row`, `source.editor.compare-two-to-four-readings-with-the-line-picture-and-edit-in-line`): one row per line of the page's working pass, in the order followed (`reader.order.switchable`), across every page in view; a row's text is editable in place and saving updates THAT line as one audited `representation.create` with one ⌘Z (`reader.lines.edit-saves-a-persons-reading`, the Inspector's own save); the page's prose is the join of the rows (`source.point.text-is-derived`), never a second text. A page with no lines shows its page-level reading as one block, editable the same way. *Built:* the Lines lens's rows and their in-place save (`ReaderLinesView`, `ReaderLineRow`); the Content lens is still the served page. *Tests:* `ReaderContentRowsTests` (to write: the rows from a recorded page in the chosen order across two pages; an edit's request names its line; the rows' join is the page text).
- `reader.content.line-carries-its-region-colour` — **[GAP]** (#6576; owner 2026-11-13) app. Each row carries its region's colour, a swatch at its left edge and its tint when selected, the SAME tone the Preview draws that line's box in (`RegionColours.tones`, `source.editor.colour-by-region-shade-within-it`: the hue is the region's, the shade its place in the order), so a line is found on the page by its colour; plain when Shade by Reading Order is off. *Tests:* `ReaderContentRowsTests` (to write: a row's tone equals the overlay's for the same segment; off follows the switch).
- `reader.order.switchable` — **[PARTIAL]** (#6576; owner 2026-11-13) app and engine. The Reader shows which reading order it follows and lets the person switch it, with the SAME control the Segments pane's list head and the Inspector's Order tab use (`ReadingOrderPicker`, `source.editor.layout-order-is-plainly-labelled`), placed in the Reader's bottom bar Options; the default is the page order (`source.editor.orders.the-page-order-is-chosen-and-badged`: the working pass's as-written until one is chosen), and the picker lists one default and folds near-duplicates (`source.editor.orders.one-default-not-near-duplicates`). A new order that lands (a Kraken run's, `source.editor.orders.say-where-they-came-from`) is offered in the picker as soon as the page's change event arrives, and the rows re-order when it is picked. The choice is per pane and is not the page order: picking here changes what this Reader reads; choosing the page order is the Order tab's audited action (ruling 10, `panes-workspaces.md` H). *Tests:* `ReaderOrderFollowTests` (to write: the rows follow the picked order; a new order appears on the change event; the picker is the shared one; the choice is per pane). *Not built 2026-11-28 (view choosers review):* the Reader's line moves load an order store of their own, and always the first as-written order (`ReaderLineMove`), whatever the Segments pane or the Inspector shows. Section I of `panes-workspaces.md` proposes the order shown as the window's, with Show Separately for a pane's own (`panes.choosers.one-page-view-per-window`), which would refine "the choice is per pane" here; this entry and ruling 10 stand until question 2 of the review is answered. *Built 2026-12-04 (#6576, Lines lens only, Swift uncompiled):* the Lines lens shows the shared `ReadingOrderPicker` above its rows, the rows follow the order picked (`ReaderLines.ordered`), and the choice is kept per item (`ReaderLines.OrderMemory`); **Built 2026-12-14 (#6576, engine half of the Content lens):** `GET /view/document/{id}?order=<order id>` derives that page's text and line map in the named order (`document_text(order=)`), so the Content lens can follow the picked order; without `order` the stored text is served as before. Test: `fichero-server/tests/unit/api/test_reader_follows_the_picked_order_6576.py`. Not built: the app does not yet send `order` from the Content lens, the bottom-bar Options placement, folding near-duplicates, the per-pane key (`ReaderLineSelectionTests`: `linesFollowThePickedOrder`, `theChosenOrderIsRememberedPerItem`; `ReaderOrderFollowTests` still to write).

## Density: small visible icons for what is shown and what the page is (owner 2026-11-28)

> The owner, 2026-11-28 (`affordances-and-commands.md`, rules 4 and 6): Fichero favours density with
> visible affordances, and the Reader, the segment outline and the canvas share one idiom. These lines
> add visible controls to the Reader's bottom bar; they move nothing that
> `reader.content.options-in-the-bottom-bar` and `reader.order.switchable` place there, and each
> switch stays the one state the Options menu and the pane menu's What to Show ▸ already read
> (`layers.toggle.remembered-per-pane`). Where the icons sit is question Q1 of
> `affordances-and-commands.md`, with its sketch; these lines hold its recommendation until it is
> answered.

- `reader.density.show-hide-toggles-in-the-bar` — **[GAP]** (#6579, #4856; owner 2026-11-28) app. The left end of the Reader's bottom bar is a group of small toggles, one each for **Regions**, **Lines** and **Words**, and one **Kinds** pop-up listing every other segment kind the page holds (marginal note, heading, table, furniture and the rest), each a check-marked item. A toggle shows a filled glyph when its kind is shown and an outline glyph when it is hidden; its tooltip and its accessibility value name the state it is in and what a click does ("Regions are shown. Click to hide."). A hidden kind's rows are removed from the Reader's text and its boxes from any picture the row shows; the count of what is hidden is written in the bar ("12 words hidden") so a hidden kind is never mistaken for an empty page. Each toggle is the same per-pane switch as the Options menu's entry of the same name. *Built:* nothing; the Reader has a Display menu and an empty Filter menu (`Views/Reader/ReaderToolbar.swift`). *Tests:* `ReaderDensityBarTests` (to write: the group's inventory as a pure function of the page's kinds; each toggle's glyph, tooltip and accessibility value per state; a toggle and the Options entry write one state).
- `reader.density.value-buttons-show-and-change` — **[GAP]** (#7108, #6482; owner 2026-11-28) app. The right end of the Reader's bottom bar is four small value buttons: **direction** (an arrow and LTR, RTL or top-to-bottom), **orientation** (0°, 90°, 180°, 270° or the set angle; #7108), **script and hand** (the script's name and the hand's), and **language** (its code). Each ALWAYS shows the current value of what is selected (the page with nothing selected; the selected lines otherwise), "Mixed" when the selected lines differ, and is a pop-up menu button that lists every value with the current one check-marked; choosing one is the same audited edit the Edit › Segments ▸ attribute menu makes (`source.editor.segment-verbs-are-the-same-everywhere`, `source.editor.rotate-a-segment-as-one-action`), one ⌘Z. A value that is inherited says where from in its tooltip ("Right to left, from the region"). With no page shown the four are dimmed and their tooltip says why. No value is a click-to-cycle control (`affordances.states.three-or-more-is-a-pop-up`). *Built:* nothing in the bar; the Inspector's Details line shows language, script and direction as words. *Tests:* `ReaderValueButtonsTests` (to write: the shown value per selection, Mixed, the menu's inventory and its check mark, the reason when dimmed; one audited edit per choice).
- `reader.density.same-idiom-as-outline-and-canvas` — **[GAP]** (#4856; owner 2026-11-28) app. The Reader's toggle group and value buttons are the ONE component the segment outline (`segment-editor.density.show-hide-toggles`) and the canvas (`affordances.density.canvas-bar`) mount: the same glyphs, the same order, the same end of the bar, the same tooltips. A kind hidden in the Reader is not hidden in the outline of another pane (the state is per pane), and it is hidden in both when the two panes are linked. *Tests:* `DensityBarInventoryTests` (to write: the three panes mount the one component; the glyph and order table is one table).

## Readings in the segment Reader and the Inspector: a proposal (design review 2026-12-10; AWAITING OWNER)

> **AWAITING OWNER.** Asked for by the owner on 2026-12-10 (paraphrased): in the segment Reader a person cannot find
> how to show more than one reading of a line at once, editing a reading is awkward, and the Inspector's readings are
> poor to use. This section says what is built, sets out options with sketches, and ends with the decisions that are
> the owner's. It adds no behaviour line and no build step: those are written once the owner has picked. Read from
> the code at d7aa354e36 and from this spec, `source/segment-editor-crud.md`, `source/segment-editor.md`,
> `source/readings-and-apparatus.md`, `source/ground-truth.md`, `source/editable-reader.md` and `panes-workspaces.md`.

### What is built today

"The Lines lens" is the Reader's Lines view (`ReaderLinesView.swift`), one row per line: the line's picture, a
caption saying whose reading is shown, and an editable field.

| A person wants to | What works today | Where the control is | What the specs say beside it |
|---|---|---|---|
| See several readings of one line | A small chevron on the row opens the line's readings as a tree under it, the counting one with a check. ⌥-click opens every line. It appears only on a line with more than one reading, has no words, opens one line at a time, and is not remembered | The chevron in the row's caption, in the Lines lens only (`ReaderLineVersions.swift`) | `source.editor.reader-line-discloses-its-versions` is tagged GAP though the tree is mounted; `reader.content.options-in-the-bottom-bar` promises a Readings switch in the bottom bar, not built; `source.editor.reader-shows-versions-of-a-segment-on-request` promises switches per kind in the display menu, not built |
| See several readers down a page | The Segments pane can list other readers' words under each row | Segments pane › Metadata button › Other Readings ▸, one tick per reader | `source.editor.segments-list-shows-other-readings-under-rows` (PARTIAL) |
| Compare readings side by side | The Compare view (Side by Side, Overlay, Wipe) exists and is opened only from Set Up's sample pages. Nothing in the Reader, the Inspector or a menu opens it on a page | Set Up › a step's page › See the Readings (`CompareReadersView.swift`) | Six lines place a compare in the Reader or the Segments pane (`…compare-two-to-four-readings…`, `…levels-shown-side-by-side-and-switched`, `…parallel-text-view`, `source.compare.segments-mode`, `source.compare.ways-in`, `reader.compare.diff-lens`); none is mounted |
| Compare a page's results in columns | With the pane pointed at one result of a run, Compare With ▸ and then Add to Comparison set two to five results side by side in a table inside the pane, the first the baseline, with a count of the words that differ and the differing rows marked. It compares page results, not a line's readings, and is offered only once a result is picked (added by the UX review, 2026-12-10) | The pane's title menu › Showing ▸ › Compare With ▸ (`ReaderArtifactLensContent.swift`, `ReadingPaneView+ArtifactCompare.swift`, `ReaderArtifactDiff.swift`) | `affordances.reader.line-edit-is-commands` asks for Compare With ▸ in the menu bar; no line joins it to the compare lines of the row above |
| See where readers differ, word by word | The lens "Where the Readers Disagree" tints the words; a click lists the variants. It chooses nothing | The Reader's lens chooser | `source.disagree.*` (PARTIAL); choosing from the popover is GAP |
| Know which reading is shown | The caption reads "<who> · <level>" with a glyph for why it counts. The level is the stored id ("as_written") | The row's caption (`ShownReadingLabel.swift`) | `source.editor.the-shown-reading-is-the-counting-one-and-says-so` makes the caption a menu that switches; the menu is not built |
| Choose which reading counts | "Make This Count" on each reading that does not count; one undo. A failure is silent | The Inspector's Readings group only (`InspectorTextSection.swift`). The Reader's tree has no verbs and no context menu | `source.reading.chosen-is-worked-out` (OK) says every surface that picks calls the one action; the Reader's tree is specified read-only |
| Edit a reading | The row's field edits the counting reading and saves a new reading by the person that corrects it, with no Save button (owner 2026-12-10, #6476: editing a reading is the Mac way): typing autosaves two seconds after the last key, and at once on Return or when focus leaves the field; Esc cancels the edit in progress and puts back the words from before it began; ⌘Z / Edit > Undo takes back a saved edit through the engine's audited undo, and each saved edit is a version in the line's versions list. No other reading of the line can be edited, and Return does not go on to the next line. "Correct This Line…" opens a sheet that does the same with no undo. The Inspector's "Edit…" opens a second editor under the list, for the counting transcription only | The Lines row; the row's context menu; the Inspector | `reader.lines.edit-saves-a-persons-reading` (OK; autosave, Esc and Undo pinned by `ReaderLinesAutosaveTests`); `reader.edit.other-readings-are-editable` (not built); the 2026-09-27 ruling in `source/build-notes-inspector.md` that the Inspector never types a reading, against the lines that give it an editor |
| Mark a reading as ground truth | Nothing. The engine's action exists; no view reads or sets the mark. "Confirm Reading" shows only on a line the check flagged | none | `truth.mark.on-a-reading`, `source.reading.ground-truth-is-a-reading` (PARTIAL: the app control is not built) |
| Withdraw a reading | Nothing withdraws one except ⌘Z straight after making it. Withdrawn readings can be shown, struck through | View › Panes › Show Withdrawn Readings | No spec line gives a Withdraw verb for a reading |
| Mark a stretch unclear, lost or supplied | The rule is written and tested and no view uses it; the Inspector marks the whole reading | Inspector › Details › Certainty and Damage | `source/segment-editor-crud.md` Step 1.19 |

The Inspector's Readings group today: the title twice, then every reading of the line as a flat list in the engine's
order, each two lines with a circle or a check, up to two buttons always showing (View Run, and Make This Count or
Edit…), stored ids in the caption ("level as_written", the producing step, "sic"), no tree, no selection, no keys,
no context menu, and a tick that differs from the Reader's.

Why the person cannot find it: the one way to see several readings is an unlabelled chevron that is absent on most
lines, works a line at a time and lives in one lens; the specs name three different homes for a switch and none is
built; and the side-by-side view exists and has no door from a page.

### (a) Showing several readings

**Option A: stacked under each line.** One visible control in the Reader's bottom bar, "Readings", opens every line's
readings under it at once; the chevron stays for one line. It is today's tree with a door.

```
┌ Reader · Lines ──────────────────────────────────────────────┐
│ [picture of line 4                                         ] │
│ ▾ ✓ enel tiempo que el escriuio        A person · As written │
│     ○ enel tpo q el escriuio           Kraken · As written   │
│     ○ en el tiempo que él escribió     Cloud model · Modernised   │
│ [picture of line 5                                         ] │
│ ▾ ✓ y en tal caso                      Kraken · As written   │
│     ○ y ental caso                     Cloud model · As written   │
├──────────────────────────────────────────────────────────────┤
│ Order ▾            [ One | Readings ]            Options ▾   │
└──────────────────────────────────────────────────────────────┘
```

For: nearly built (the tree, its order and its tests exist); works in a narrow pane; every reading of a line is
there, whoever made it. Against: the same reader's text is not lined up down the page, so reading one reader
against another across twenty lines means moving the eye; a line with eight readings is tall.

**Option B: side by side, in columns.** The control turns the Lines lens into columns: the line's picture, then one
column per reading the person picks from each column's head (a reader, or a level), two to four of them. It is the
Compare view from Set Up, mounted in the Reader.

```
┌ Reader · Lines ──────────────────────────────────────────────────────────┐
│            │ ✓ A person ▾        │ Kraken ▾           │ Cloud · Mod. ▾   │
│ [line 4  ] │ enel tiempo que el… │ enel tpo q el…     │ en el tiempo…    │
│ [line 5  ] │ —                   │ ✓ y en tal caso    │ y ental caso     │
│ [line 6  ] │ ✓ por ende          │ por ende           │ por lo tanto     │
├──────────────────────────────────────────────────────────────────────────┤
│ Order ▾          [ One | Side by Side ]   Differences ☑     Options ▾    │
└──────────────────────────────────────────────────────────────────────────┘
```

For: the way two readers, or two levels, are read against each other; differing words can be marked across the row;
a translation column fits later (Parallel Text). Against: needs width, so in a narrow pane it must fall back; a
column is empty wherever its reader has no reading of the line; a line's fifth reading is not shown.

**Option C (recommended): one control with three positions, One · Stacked · Side by Side.** The same switch in the
bottom bar, labelled in words, with the same three items in View › Readings ▸ and the pane's Options menu, kept per
pane and remembered. Stacked is Option A and is built first, since most of it exists. Side by Side is Option B and
comes second; below a set width it shows Stacked and says so. In every position the reading that counts has the
check and the accent, and its caption says who and what level in words.

For: one place to look, three answers to "show me more than one"; the cheap part ships first. Against: two layouts to
keep alike; the control takes room in the bar.

This would replace, as the way in, the three homes the specs name today (the Options switch, the display menu's
switches per kind, the chevron as the only door) and would mount the Compare view the six compare lines each place
somewhere else.

### (b) Editing a reading in place

Proposed for whichever of A, B or C is picked, since the row is the same:

```
│ ▾ ✓ enel tiempo que el escriuio|       A person · As written   ◆ GT   ⋯ │
│     ○ enel tpo q el escriuio            Kraken · As written    Use   ⋯ │
│     ○ en el tiempo que él escribió      Cloud model · Modernised    Use   ⋯ │
```

- **Any reading is editable where it is shown.** Clicking into a reading's text edits it. Saving never overwrites: it
  makes a new reading by the person, derived from the one edited, at that reading's level, as the row's field does
  today for the counting reading. The edited one stays in the tree under it.
- **Keys.** Return saves and moves to the next line's field; ⇧Return a new line inside the field; Esc puts the text
  back and leaves the field; Tab and ⇧Tab move between lines without saving an unchanged one; ⌘Z takes back one
  save. "Correct This Line…" and its sheet go, since the row does the same with an undo.
- **Use.** On a reading that does not count, "Use" (today's Make This Count) makes it count; one undo; a refusal is
  shown, never swallowed. The same verb is in the row's ⋯ menu and its context menu.
- **Ground truth.** A mark on the row (◆ GT) shown on the reading that is ground truth, and "Mark as Ground Truth" /
  "Not Ground Truth" in the ⋯ menu and the Line menu, with a chord; the page's menu marks every counting reading of
  the page. Whether saving a correction marks it by itself is decision 5.
- **Versions.** A reading's earlier versions are the readings under it in the tree; nothing else is needed. "Withdraw
  Reading" in the ⋯ menu takes a reading out (kept, shown struck through with Show Withdrawn Readings), with undo.
- **A stretch.** With words selected in a field, the ⋯ menu offers Unclear, Lost and Supplied on the selection (the
  rule that is written and unmounted).

The choice inside (b) is how much sits on the row:

| | B1: verbs on the row (sketch above) | B2: verbs in the ⋯ and context menus only | B3: verbs on hover |
|---|---|---|---|
| Finds itself | yes | no: the same complaint as today | half: not on iPad, not by keyboard |
| Room | one short button and one mark per row | least | least |
| Recommended | yes, with only Use and the GT mark on the row and the rest under ⋯ | | |

### (c) The Inspector: what it keeps, what moves out

| | I1: the Inspector is the record (recommended) | I2: the Inspector mirrors the Reader | I3: today's list, tidied |
|---|---|---|---|
| Typing a reading | moves out: the Reader's row is the one editor; "Edit in Reader" selects the row there | both places edit | stays, with its second editor |
| The list | the same tree and the same row the Reader draws, the counting reading first and open, the others closed to one line each | the same row, with fields | flat, renamed and reordered |
| Keeps | which reading counts and why; who, the step, the model, when, the level and the confidence, in words; Use, the ground-truth switch, Withdraw, View Run, Compare…; a context menu and arrow keys | everything | everything |
| Goes | the second title, the stored ids, the in-line editor, the always-on buttons on every row, the silent failure | the stored ids | the second title, the stored ids |
| Cost | one row component shared with the Reader; one editor to keep right | two editors to keep alike | least work, least change |

```
I1  ┌ Inspector · Line 4 ───────────────┐      I3  ┌ Inspector · Line 4 ───────────────┐
    │ [picture of the line            ] │          │ Readings                          │
    │ Readings                 3  ⋯    │          │ ✓ enel tiempo que el escriuio     │
    │ ▾ ✓ enel tiempo que el escriuio   │          │   A person · As written           │
    │     A person · As written · today │          │   [Edit…]                         │
    │     Counts: a person's correction │          │ ○ enel tpo q el escriuio          │
    │     ◆ Ground truth  [ on ]        │          │   Kraken · As written             │
    │ ▸ ○ Kraken · As written      Use  │          │   [View Run] [Make This Count]    │
    │ ▸ ○ Cloud model · Modernised      Use  │          │ ○ en el tiempo que él escribió    │
    │ [Edit in Reader]  [Compare…]      │          │   [View Run] [Make This Count]    │
    └───────────────────────────────────┘          └───────────────────────────────────┘
```

I1 is recommended: it is what the 2026-09-27 ruling says (the Inspector offers verbs and never types a reading), it
removes the second editor, and the Inspector becomes the place to see why a reading counts and where it came from.

### Added by the conventions review (2026-12-10): toolbar toggles, one compare, the keys

From `reviews/2026-12-10-ux-review-first-pass.md`, section 5, which read the same screens against the macOS Human
Interface Guidelines. It was read from the code; its screenshots are still to take (its Step U0). It adds to (a), (b)
and (c) above and picks none of them: decision 1 stays the owner's, and so do the four decisions it adds.

**What the first reading did not list.** The Reader has a compare already (the table's Compare With ▸ row), so
readings are set beside each other in five places, each with its own layout and no way from one to the next: the
row's "N Versions" tree, the Segments pane's Other Readings ▸, the Disagree lens, Compare With ▸ and Set Up's
Compare view. And the Reader has no bar of its own today: the lens (View As ▸), the result shown (Showing ▸) and the
compare are all inside the pane's title menu, the Pass menu is the one visible control, and the two reading layers
that have a menu item (View › Show Withdrawn Readings, Show Word Confidence) have no chord and no visible twin.

**Against the HIG.** A layer a person turns on and off while reading is a toolbar toggle: visible, showing its
state, with a twin in the View menu whose check mark follows it, and a chord when it is used often. A compare is one
mode with one way in and the same way out. A row in an opened tree is a list row: it takes the selection, the arrow
keys, Return and a context menu.

**Proposed, for whichever of A, B or C is picked.** The bar is the bottom bar of
`reader.content.options-in-the-bottom-bar`, with the density toggles of `reader.density.show-hide-toggles-in-the-bar`
at its left end; this adds two layer toggles in the same idiom and the menu that mirrors the bar.

```
├───────────────────────────────────────────────────────────────────────────────────────────┤
│ (▦)(≡)(a) Kinds▾ │ (❝ Readings) (✎ Notes) │ [ One | Stacked | Side by Side ] │ Order▾  Options▾ │
└───────────────────────────────────────────────────────────────────────────────────────────┘
  density toggles     layer toggles            the control of (a)

View › Readings ▸   One · Stacked · Side by Side      (a chord cycles them: decision 12)
                    Show Differences
                    Show Withdrawn Readings
                    Show Word Confidence
       Show Notes
```

- **One compare.** Side by Side takes Compare With ▸'s job (a column may be a page result as well as a reader or a
  level), Set Up's "Only lines that differ" and "Use This", and the Disagree lens's tint as Show Differences. Compare
  With ▸ leaves Showing ▸ and Set Up mounts the same view.
- **The opened tree is a list.** A reading's row takes the selection and the arrow keys; Return edits it; its context
  menu carries the verbs of (b).
- **The keys of (b), made one rule with the served page.** Q27 of `affordances-and-commands.md` asks when a line's
  words are saved and recommends: on leaving the line, with Esc putting back what was saved and Return moving on.
  That is (b)'s Keys bullet plus a save on leaving; the two are answered together.
- **Esc** in Side by Side leaves a field and never the mode; the mode is left by its control.

### What the pick would settle in the specs

Each of these is two or more lines that disagree today; the owner's pick decides which is reworded. None is changed
by this section.

1. Where the switch is: the bottom bar's Options menu, the display menu, or a visible control (this proposal).
2. Whether a reading can be chosen from the Reader (`source.editor.reader-line-discloses-its-versions` says no; the
   switcher on the caption, the compare rows and the disagreement popover say yes).
3. Whether the Inspector types a reading (the 2026-09-27 ruling says no; five lines assume its editor).
4. Whether a compared reading is editable (`source/editable-reader.md` says read-only; the compare lines of
   `source/segment-editor-crud.md` say editable in line).
5. Whether a correction marks ground truth by itself (`source/ground-truth.md`) or the mark is its own act
   (`source/readings-and-apparatus.md`).
6. Where a line is corrected (added by the UX review): Q18 of `affordances-and-commands.md` picks the Correct This
   Line sheet as the one place; decision 8 below recommends removing the sheet for the row. Q28 there asks it once.
7. What Return does in a line's field (added by the UX review): `affordances.reader.line-edit-is-commands` lists
   Return as Split Line at Caret; (b) above and `source.lineeditor.on-the-image` say Return saves and moves on. Q27
   there asks it.

### Decisions for the owner

1. **Showing several readings:** A (stacked), B (side by side) or C (one control: One · Stacked · Side by Side)?
   *Recommended:* C, Stacked first.
2. **Where the control sits:** a labelled control in the Reader's bottom bar, with the same items in View › Readings ▸
   and the Options menu (recommended), or in a menu only?
3. **Does it apply to every lens that shows lines** (Lines, Content, the double-click popover on the page), or to the
   Lines lens alone? *Recommended:* every one, through the one shared row.
4. **Row verbs:** B1 (Use and the ground-truth mark on the row, the rest under ⋯), B2 or B3? *Recommended:* B1.
5. **Ground truth:** does saving a person's correction mark that reading as ground truth, or is the mark always its
   own act? *Recommended:* its own act, one click on the row, so a quick fix is not counted as checked.
6. **Editing a reading that does not count:** does the person's new reading then count for its level (recommended,
   as a correction does today), or stay beside the others until Use is pressed?
7. **The Inspector:** I1 (the record; typing moves to the Reader), I2 or I3? *Recommended:* I1.
8. **"Correct This Line…":** removed in favour of the row's field (recommended), or kept as a sheet with the larger
   picture?
9. **A "Withdraw Reading" verb:** wanted? *Recommended:* yes, under ⋯, with undo.

Added by the UX review (2026-12-10); each is the owner's, as 1 to 9 are:

10. **Reading layers as visible toggles:** Readings and Notes as toggles in the Reader's bar with View › Show … twins
    (recommended), or entries of the Options menu only, as `reader.content.options-in-the-bottom-bar` has them?
11. **One compare, or several:** does Side by Side take over Compare With ▸ and Set Up's Compare view, so that one
    view compares readers, levels and page results (recommended), or do the three stay?
12. **A chord for the readings control:** *Recommended:* one chord that cycles One, Stacked and Side by Side, taken
    from `menus-and-commands.md`'s table when the control is specified.
13. **The Disagree lens:** kept as a lens of its own (recommended: it needs no column picked), or folded into Show
    Differences?

## Future (ideas, not scheduled)
- (#973) Book-native page numbers and chapter markers for book-shaped sources; backend detection feature, no current spec owner
- (#1493) Chapter jump-list atop Content tab from BookStructureNode; design-gated on thinking-layer #1488
- (#2418) Investigation of iOS/iPad text-editor parity with the Mac RTF editor; capability confirmed missing, not scheduled; Future of reader-view

## Decisions

- 2026-12-21 manager (#8316): Views work with proposed target: direction per line, a wrong-script flag, the ground-truth pass shown first, a warning for uncovered lines; a view harness (a walk, screenshots, engine-side checks, nightly); direction right on every line of the 8-script set, 0 engine-side check failures. (moved from the master plan of 2026-11-28, §0.5 (#8316), #8514)
- undated: Decision with no spec home or a partial one: Reader view: seven answered questions, among them the Reader's transcript is read-only, no split inside one pane, a windowed transcript for very large folders (deleted 2026-07-14 audit and design, 3dbab6748b). Phase 2. (moved from the master plan of 2026-11-28, §15.1 row 5, #8514)

## Preview surface

> Design-led spec (Testing Constitution). The creative director owns the intent; tests
> enforce it; code makes them pass. One line per behavior, each cited by its pinning test.
> **Status: DRAFT — PASS 1 of 2** (built behaviors only, grounded in disk 2026-09-18; the
> fold-in of nine waiting issues and legacy milestone #168 is PASS 2 — a fold plan follows
> this spec's own behaviors, no issues moved yet).
> Tags: **[OK]** behaves this way today · **[PARTIAL]** implemented, not fully verified/tested
> · **[BROKEN]** regression, code contradicts the line · **[GAP]** intended, never built.

### Intent (the design)

Preview is one of the three surfaces the standing rule protects from ever merging —
**Preview, Reader, and Inspector never merge.** Preview is the Source/Preview pane: a quick
look at what's selected, or the canvas a workflow/schedule/trigger/chain/activity node is
edited or reviewed in. This spec covers that pane's own structure: what it mounts for a
document (image, PDF, or a model-generated rendition), what it mounts for a non-document node
(the `PaneContentPlan` surfaces), the affordance that offers to open it when it's hidden, and
how a knowledge-surface click reveals a source here without disturbing the current selection.

**Ratified rulings honored here, not restated:** `PaneContentPlan.Plan`'s own doc comment —
"Preview, Reader and Inspector remain three distinct surfaces — hard rule; this type must
never merge them" — and the modes-to-panes renditions-per-surface matrix, which is the
authoritative answer for what each SELECTION KIND shows in Preview (a workflow's canvas, a
schedule's detail view, and so on). This spec is downstream of that matrix; it does not
re-litigate which selections reach Preview.

**What is drawn ON a page** (translation, names, statements, notes and the other layers, and
how they are switched) is owned by `layers-on-the-source.md`, one layer model that Preview, the
Reader's lines mode and the canvases all draw.

**Two sibling specs own adjacent, NOT absorbed, territory:** `preview-magnifier.md` owns the
loupe/magnifier instrument entirely — this spec never restates its behaviors, only mounts the
canvas the loupe sits over. `reader-overlay-frame-identity.md` owns keeping a highlight or box
anchored to the same pixels through a crop/rotate/straighten transform, and
`segment-representations.md` owns a page's segments and their competing OCR/VLM readings —
both are cited where Preview's own highlight-drawing touches them, never re-specified.

Surfaces: `DocumentCanvas` (`Views/Preview/DocumentCanvas.swift`, "one canonical canvas for
image and PDF documents," routing to `StorageDisplayImageCanvas`/`ZoomableImagePreview`/
`PDFPageWithToolbar`/`MarkdownCanvas`/`WebContentCanvas`), `CanvasDocumentPolicy`
(PDF-vs-image dispatch), `PaneContentPlan.PaneSurface` (`documentPreview`/`nodeDetail`/
`workflowCanvas`), `ContentView+Navigation.swift`'s `openPreviewAffordanceBar`,
`ContentView+DetailLayout.swift`'s `previewDocument`/`previewView`, `PDFPageView`'s
`applyHighlightSpan` (the source-region highlight), `MultiSelectionPreviewStack`.

### Behaviors (each → one pinning test)

#### A. One canonical canvas, dispatched correctly

- `preview.canvas.pdf-vs-image-dispatch` — **[OK]** `CanvasDocumentPolicy.shouldUsePDFCanvas`
  correctly routes a PDF (and a PDF's page child) to the PDF canvas and an image (standalone
  or a page child) to the image canvas, and `.documentForCanvas` resolves the right document
  from a selection, a detail document, or a folder/group fallback. Verified at HEAD:
  `Views/Preview/DocumentCanvas.swift`'s own doc comment states this is "one canonical canvas
  for image and PDF documents," (an already-closed earlier feature) replacing three earlier
  parallel zoom wrappers.
  Pinned: `LayoutModeTests` (`fichero/Tests/Unit/general/Models/LayoutModeTests.swift`, suite
  `LayoutModeTests`), `PDFCompactReadingTests`
  (`fichero/Tests/Unit/general/Views/Shell/PDFCompactReadingTests.swift`, suite
  `PDFCompactReadingTests`), `ReaderSearchPassageLandingTests`.
- `preview.canvas.every-content-case-is-mounted` — **[PARTIAL]** (→ #4870) `DocumentCanvas`'s
  `body` switch mounts a real view for all six `Content` cases — `.imageStorageDisplay` →
  `StorageDisplayImageCanvas`, `.imageRendered` → `ZoomableImagePreview`, `.pdf` →
  `PDFPageWithToolbar`, `.markdown` → `MarkdownCanvas`, `.html`/`.svg` → `WebContentCanvas` —
  none a placeholder (`DocumentCanvas.swift:80-125`). Grounded in reading the exhaustive
  switch directly (a new `Content` case fails to compile here until decided); no dedicated
  render/dispatch test exists yet, so PARTIAL rather than OK.
- `preview.selection.stacks-like-finder` — **[OK]** a multi-document selection shows Finder's
  stacked-card preview (the fan + a count), not a silent preview of only the primary
  document — resolved in document order, not set order, and the front card follows an
  explicit `frontId` with the back cards fanning cyclically. Pinned:
  `MultiSelectionPreviewStackTests`
  (`fichero/Tests/Unit/general/Views/Preview/MultiSelectionPreviewStackTests.swift`, suite
  `MultiSelectionPreviewStackTests`).

#### B. Non-document nodes get a named Preview surface, or an honest Open affordance

- `preview.plan.node-detail-lands-in-preview` — **[OK]** a schedule/trigger/chain/batches/
  activity selection's Preview cell is `PaneSurface.nodeDetail` (`ScheduleDetailView`/
  `TriggerDetailView`/`ChainEditorView`/`BatchRunView`/`ActivityDetailView`, reused as-is,
  landed 9128ecdee, an increment of the still-open `modes-to-panes.md` migration, tracked
  there not here) — the Library pane stays the plain navigator beside
  it, never a takeover. Pinned:
  `PaneContentPlanTests.nodeDetailModesLandInThePreviewSlot` (file
  `fichero/Tests/Unit/general/Views/Shell/PaneContentPlanTests.swift`, suite
  `PaneContentPlanTests`).
- `preview.plan.generic-document-preview-fallback` — **[OK]** a mode with no dedicated
  Preview rendition of its own gets the generic `documentPreview` cell (`EditorView`) rather
  than an empty pane or a borrowed one. Pinned: `PaneContentPlanTests` (suite
  `PaneContentPlanTests`, case "modes with no dedicated rendition get the generic
  document-preview cell").
  Test file: `fichero/Tests/Unit/general/Views/Shell/PaneContentPlanTests.swift`.
- `preview.plan.open-affordance-for-missing-preview` — **[OK]** when the current selection's
  Preview cell is `.workflowCanvas` or `.nodeDetail` and no Preview pane is currently showing,
  a banner names what's hidden and offers ONE explicit action to add it back — "This opens in
  the Preview pane, which is closed. [Open in Preview]" — never an automatic pane addition.
  Deliberately scoped away from `.documentPreview`: a plain document/chat selection with
  Preview hidden is the user's own layout choice (a Reader-only workspace is legitimate), not
  a takeover to retire. Verified at HEAD: `openPreviewAffordanceBar`
  (`ContentView+Navigation.swift:176-190`) reads `PaneContentPlan.missingPreviewSurface`
  exactly this way. Pinned:
  `PaneContentPlanTests.missingPreviewSurfaceFiresOnlyForNodeKindsWithoutAPreviewLeaf`.
  Test file: `fichero/Tests/Unit/general/Views/Shell/PaneContentPlanTests.swift`.

#### C. Reveal without losing your place (landed tonight, e71bb070b, #4834/#4852)

- `preview.reveal.prefers-transient-source-over-shown-document` — **[BROKEN]** (→ #4834, retagged
  2026-09-19 from the maintainer's own test session — was **[OK]**) clicking a sentence in the
  entity's biography does NOT make Preview follow — Preview shows "No selection" throughout,
  the exact opposite of "prefers a transient source." **The lesson, stated plainly**:
  `ClaimSourceLandingTests` (cited below) passed and this behavior still failed on screen,
  because those tests are source scans and pure functions — none of them mounted a pane. A
  green pinning test proved the mechanism's shape, never that a real Preview pane reads it.
  **Cause, VERIFIED on disk for the KG-Inspector side of this same click (2026-09-19)**: the
  reveal's own call to `focusClaim` omits the entity argument, so `focusClaim` assigns its
  default — `nil` — unconditionally, clearing the focused entity and leaving the Inspector's
  arm rule nothing to show; a regression of e71bb070b (Slice A), fixed in 3f017efac, build
  passes, but NOT yet seen working (tests haven't executed). Tag stays BROKEN until the
  maintainer sees it work. See `kg-readable-representation.md`'s
  `kg.read.sentence-opens-source-highlighted`. **Preview's OWN "No selection" symptom is now
  EXPLAINED, verified at the tree — the SAME single cause as the Inspector side, not a second
  bug**: `ContentView+RootLayout.swift` has an unguarded `.onChange(of:
  kgFocusState.focusedEntityId)` that sets `sourceRevealDocument = nil` — the old reveal changed
  the focused entity to `nil` on every click, so that clear fired every time and tore down
  Preview's reveal along with the Inspector's. An earlier pane-plan hypothesis (Preview asking
  `PaneContentPlan` for an unhandled entity-selection kind) is REFUTED: that code path's
  `entitySelection` branch is never reached by the app, and Preview already reads the
  reveal-aware document. What follows describes the mechanism as designed and unit-tested, now known false
  in the running app: Preview prefers a
  knowledge-surface click (a statement, a claim) can put a source on screen in Preview
  without touching the current selection, `detailDocument`, or the sidebar mode. Verified at
  HEAD: `previewDocument` (`ContentView+DetailLayout.swift:316-318`, "the reveal-aware sibling
  of `readerDocument`") is `sourceRevealDocument ?? detailDocument`, and both the PDF branch
  (`documentTitle: previewDocument?.name`) and the plain-document branch
  (`CanvasDocumentPolicy.documentForCanvas(..., detailDocument: previewDocument, ...)`) read
  it, not `detailDocument` directly. `inspectorDocument` deliberately never reads this value —
  the same asymmetry `reader-view.md`'s
  `reader.reveal.transient-state-preferred-over-shown-document` documents for the Reader side
  of the identical mechanism. Pinned: `ClaimSourceLandingTests`
  (`fichero/Tests/Unit/general/Views/Library/ClaimSourceLandingTests.swift`, suite
  `ClaimSourceLandingTests`; cases "a knowledge-surface reveal never writes sidebar mode or
  selection," "inspectorDocument never reads sourceRevealDocument").
- `preview.reveal.region-and-passage-share-one-resolve` — **[BROKEN]** (→ #4834, retagged 2026-09-19
  from the maintainer's own test session — was **[OK]**) clicking a claim goes to the page but
  the highlight is not precise and he loses his place — consistent with
  `kg-readable-representation.md`'s `kg.read.span-reuses-existing-location-resolver` finding
  for the identical mechanism. **The lesson, stated plainly**: `ClaimSourceLandingTests` (cited
  below) passed and this behavior still failed live — the test proves one resolve is called
  once, not that its result renders correctly in a mounted pane. **Cause, VERIFIED on disk
  (2026-09-19), the same root cause as the sibling behaviors above**: `focusClaim` is called
  without the entity argument and clears the focused entity, a regression of e71bb070b (Slice
  A); fixed in 3f017efac, build passes, but NOT yet seen working (tests haven't executed). Tag
  stays BROKEN until the maintainer sees it work. What follows describes the
  mechanism as designed and unit-tested, now known imprecise in the running app: clicking a
  statement resolves its source location ONCE and posts to BOTH highlight channels from that one
  resolve — the Reader's passage anchor (`postClaimPassageAnchor`) and the source image's
  region highlight (`.ficheroNavigateToPage`'s `bbox` payload, consumed by `PDFPageView`'s
  pre-existing `applyHighlightSpan`, an already-closed earlier feature) — so a
  `.both`-destination request always lights
  both channels from one location lookup, never two independent ones that could disagree.
  Verified precisely at HEAD, not merely from the commit message: `handleOpenClaimSource`
  (`ContentView+StateEvents.swift:479-538`) calls `revealResolvedSource(request)` once, then
  unconditionally calls `postClaimPassageAnchor` and posts `.ficheroNavigateToPage` with the
  request's `bbox` when present — both statements execute regardless of which single
  destination was asked for, exactly matching the doc comment's claim. The region-highlight
  drawing code itself (`PDFPageView.applyHighlightSpan`) is PRE-EXISTING (an already-closed
  earlier feature), not new tonight; what's new is that ONE resolve now feeds it and the
  Reader's passage channel
  together, where each previously had its own path. Pinned: `ClaimSourceLandingTests` (case
  "both highlight channels are posted from the one resolved request").
- `preview.reveal.banner-offers-to-open-when-no-source-pane-visible` — **[PARTIAL]**
  (→ #4870) with no Preview or Reader pane visible, a reveal still happened — the click did
  something honest, it just has nowhere to land — so a banner says so and offers "Open in
  Preview." Verified at HEAD: `openPreviewAffordanceBar`'s second banner
  (`ContentView+Navigation.swift:198-215`) fires exactly on `sourceRevealDocument != nil,
  !paneVisibility.canvas, !paneVisibility.reading`, deliberately NOT folded into
  `missingPreviewSurface` (a reveal is the direct consequence of a click, not a workspace
  layout choice). No test found exercising this second banner specifically — PARTIAL rather
  than OK.
- `preview.reveal.panes-should-follow-not-banner` — **[GAP, DESIGN]** (#4870) seen live
  2026-09-19: the maintainer does not want the banner above — a "Open in Preview" prompt
  reads as the app asking permission to do its job. Expected, stated as intent, not a decided
  mechanism: panes should FOLLOW a reveal automatically rather than asking. **Open questions,
  not decided here:** does a hidden Preview/Reader pane open itself on a reveal (and if so, does
  it ever surprise a user who deliberately closed it), does the banner stay as a fallback for
  some narrower case, and does this interact with `panes.strip`/workspace-layout rulings the
  other lane's findings are deciding (out of this spec's own scope — cross-reference, don't
  restate).

#### D. Which pass the image draws

- `ui.preview.draws-a-pass-with-shapes` — **[PARTIAL]** (#5443; owner: the app) Preview draws the
  best-ranked pass THAT HAS SHAPES (`source/segment-editor.md`, "Which pass the image draws"): a pass
  whose segments carry no polygon and only the whole page as their box is passed over for drawing, while
  it may still be the pass whose text shows. Until 2026-10-04 the app's `rankedPasses` picked
  the top pass whether or not it had shapes, and an import ranked above machine passes, so a
  geometry-free TEI import (a draft with no coordinates) left the image with no boxes on 358 of 374
  notebook-corpus pages (test page 5, test page 52, #5425). **Built 2026-10-04:** the import rank is gone
  (engine and app) and the app moves a pass whose segments are all `shape: unstated` behind
  every pass with shapes, so the page shows the Gemini reading of Kraken's lines it already has.
  Pinned by `fichero/Tests/Unit/general/Models/WorkingPassRankingTests.swift`. **The engine serves
  the drawn pass (#5467, built 2026-10-05):** the segments route marks one `PassRead.drawn` -- the
  working pass when it has shapes, else the next in the working-pass ranking (`rank`) that has them,
  none when no pass has any (`resolve_drawn_pass`, pinned by
  `fichero-server/tests/unit/api/test_the_engine_serves_the_drawn_pass.py`). **The app reads it
  (2026-10-05):** `SegmentDisplay.drawingOrder` draws the Inspector's focused artifact first when it
  has boxes, then the engine's `drawn` pass, then the rest by the engine's `rank`; the app ranks
  nothing itself. Pinned through the real store by
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`
  (`testAShapelessWorkingPassKeepsItsListAndThePreviewDrawsTheNextPassWithShapes`). PARTIAL until seen
  on screen on test page 5 and test page 52.
- `ui.preview.draws-what-the-segments-list-lists` — **[PARTIAL]** (#5463; owner: the engine) With every
  box switch on, Preview draws every box of the page's working pass, the same pass the Segments list
  lists and the page's text reads, whatever other result the page has beside it. On a diary
  page the list showed Apple Vision's words and Preview drew none of them while a Detect Segments
  (Kraken) run was going: the segment list (`GET /api/segments/document/{id}`, which the canvas reads)
  counted a run's result not yet made a pass as a candidate for the working pass, and the Order list
  and `document_text` did not. Newest by date, the run's result took the mark, and Preview drew it.
  **Built 2026-10-04:** on a page with real passes, the segment list's working pass comes from the
  real passes, as the Order list's and the text's do; an unconverted result counts only when a person
  corrected it, or when the page has no pass yet. Once the run's result becomes a pass, all three move
  to it together. Pinned by `fichero-server/tests/unit/api/test_preview_draws_the_pass_the_strip_lists.py`
  and, through the real image preview in the library window's tree, by
  `ImportedPageDrawsItsBoxesTests.testTheWordsTheSegmentsListListsAreDrawnBesideAnUnconvertedRun`.
  **App half built 2026-10-05 (#5467, #5465):** the Segments list reads only the working pass
  (`SegmentStore.workingSegments`; before, a page with no named order listed the top level of EVERY
  pass). When a pass event makes another pass working, the list re-reads that page's orders
  (`ReadingOrderStore.loadFollowing`). Pinned by
  `ImportedPageDrawsItsBoxesTests.testPreviewTheSegmentsListAndTheReaderNameTheSamePassOnAPageWithTwoPasses`
  and `.testAPassChangeEventMovesThatPagesSegmentsListToTheNewWorkingPassInPlace`.
  PARTIAL until seen on screen on a diary page. Box colours are not part of this behaviour: they are
  owned by `source/segment-editor.md`, "Box colour and the segment hierarchy" (ruled 2026-10-04:
  the region's hue, shaded along the working pass's reading order; #5426, #5463).

#### E. Stepping to the neighbour

- `preview.swipe.shows-the-neighbour-at-once` — **[PARTIAL]** (#5462; owner: the app) A two-finger
  swipe (or ←/→, or the head's arrows) in Preview to the next or previous item shows that item at
  once when its image is in memory: the step commits in the swipe's own turn, with no engine
  round-trip before it (measured through the real stores: 0 requests, under 1 ms to commit; target:
  the image on screen within 100 ms of a swipe to a warmed neighbour). The Library selection moves
  in the same write, so the selection verbs act on is the item on screen; the Inspector's loads
  follow on their own and never hold the step. A neighbour whose image is not in memory holds the
  step for at most 140 ms, then lands and loads in place; a second swipe during that hold shows the
  held item at once and steps on from it. Every step warms the items either side with the image the
  canvas will SHOW (the preferred rendition: background removed, enhanced or edited), so the next
  swipe finds it in memory. **Measured 2026-10-05:** the swipe warmed its neighbours with the base
  display image, which the canvas does not show on a page with a preferred rendition, so every swipe
  paid three engine round-trips in a row (rendition list, edit chain, rendition bytes) before
  anything changed; and the 140 ms cap waited for the whole warm (a task group waits for every
  child), so a slow engine held every swipe (with a 0.4 s engine, a step had not landed after 2.3 s).
  A swipe during that wait stepped from the item still shown and went nowhere. Pinned through the
  real `StorageService` and `RenditionService` with a recorded engine by
  `fichero/Tests/Unit/general/Views/Preview/SiblingStepTests.swift` (work counts and order, not
  timings: timing assertions on a shared build machine are flaky). Timed on screen by the
  `preview swipe → image` signpost (`InteractionProfile`). PARTIAL until timed on screen.

- `preview.full-screen-page` — **[PARTIAL]** (#6560; owner 2026-11-12: the iPad has it, the Mac had none) Mac. The Preview head
  offers **View Full Screen** (a viewfinder button beside the zoom-controls toggle) while it shows one page or image; it opens
  that page in the full-window reader ⌃⌘R already opens (`ImmersiveReaderView`, `markup.immersive-full-screen-reading`): the
  page on black, the chrome fading, no second viewer. ← and → turn to the previous and next page whether the chrome shows or
  not (no modifier: ⌘← stays the system's), a two-finger swipe left or right does the same while the page is not zoomed
  past the window (owner 2026-11-13), and Esc or its ✕ leaves to the Preview on the page last shown. A folder, a
  multiple selection or a non-page file offers no button. The iPad keeps its own button on the image bar. *Built:*
  `PreviewFullScreen.canEnter`, `PreviewHeadLensControls.onEnterFullScreen` (macOS), `ContentView.enterImmersiveReading(showing:)`,
  `KeyboardPageStep` in `KeyboardExitCatcher`, the swipe in `ImmersiveReaderView` (`PreviewFullScreen.windowTakesTheSwipe`). *Not built:* a look on screen; the window's
  own macOS full screen (the reader fills the window, as ⌃⌘R always did). *Tests:* `Models/PreviewFullScreenTests.swift`.
  *Owner 2026-11-13 (#6575): the window's own macOS full screen is now Focus mode for EVERY pane,
  `panes.focus.any-pane-fills-the-screen` (`ui/panes-workspaces.md` H); this entry keeps the Preview's
  fading chrome and arrow paging under it (`panes.focus.preview-keeps-its-chrome-and-paging`).*

#### F. Clicking and dragging on the page

- `preview.page-click-and-drag-are-timed` — **[PARTIAL]** (#5253; owner: the app) A click on the
  Preview image logs one `⏱ preview region press took N ms` line, split into steps: dispatch (the
  AppKit mouse-down reaching the region layer), select (the layer's verb), overlay (the document
  overlay handed its new boxes and selection), draw (the overlay's draw) and render (the main
  thread's next turn, after the commit). A drag on the image (a move, a band, a reshape) logs one
  `⏱ preview region drag took N ms` line on release: how many moves, the average and slowest wait
  from a move to the frame after it, and how many times the overlay was rebuilt and how long that
  took altogether, so a slow drag says whether the time went into the overlay. *Test:*
  `PreviewPointerProfileTests`. The first reading in the real app is owed.

- `preview.ios.swipe-turns-pages` — **[PARTIAL]** (#6559; owner, on an iPad mini, 2026-11-12) on the iPad and iPhone a horizontal swipe on a page image at its fitted size turns to the previous or next image in its folder, as in Photos; a zoomed-in page pans instead, and a short or mostly vertical drag does nothing. The blue prev/next buttons over the image (#2420) are gone on touch; VoiceOver keeps Previous image and Next image as actions. The Mac keeps its own controls. Owner, on the iPad, 2026-11-13: a swipe still scrolled the image instead of turning the page. At its fitted size the image never scrolls (only a pinch acts on it) and a horizontal swipe turns the page; zoomed in, it pans. Neither the inline nor the full-screen view zooms out below the fitted size: a pinch past it springs back, and Zoom Out stops there. A pinch that ends at or near the fitted size settles back to the whole page, centred, never left off to one side; every new page opens centred too, never at the last page's scroll position. The full-screen view opens with the page already drawn, a sideways swipe turns its pages too, and a zoomed-in page pans there instead of dragging the view down to close. While the next page is still loading, however it was turned (a swipe, the pane's arrows, a key), a spinner shows over the current one (owner, 2026-11-13: large images are slow from a shared Mac). *Built:* `PageSwipe`, read by a pan recognizer on the image's own scroll view (`ImageWithCursorTrackingIOSCoordinator`), which also turns scrolling off at fit; the zoom floor is `PageSwipe.minimumZoom`; `PageTurnSpinner` while a page loads. At compact width (the iPhone) the inline picture is the Source page of the item pager (`ios.item.pages`, #6947; owner 2026-11-21), so there the sideways swipe changes page and turns no image (`ZoomableImagePreviewIOS.swift` passes the picture no `onPageStep` there); the full-screen view still turns pages by swipe, and the iPad at regular width is unchanged. *Test:* `PageSwipeTests`. *Not seen:* pages of a multi-page TIFF swiping the same way (#6559).

### PASS 2 — the fold (9 waiting issues, every body read fresh)

None redirect elsewhere and none need maintainer triage — all nine are genuinely this spec's
subject. Evidence varies by issue: #2090, #2040, #1817, #1747, #1552, and #588's bodies name a
Preview code path or class directly (`DocumentCanvas.swift`, `PDFPageView.swift`,
`PDFPageController`, "the image viewer"); #2257's body names a specific CLASS
(`PDFPageWithToolbar`) which reading the code (not the issue) places under
`Views/Preview/PDFViewer/`; #4587 and #4583 are evidenced by their own titles ("Preview
zoom-out," "before Preview loads") plus the code read below.

#### New behaviors (fits, cited from HEAD, moved onto #314)

- `preview.pdf.page-grid-mode` — **[GAP]** (#2257) a 2D page-GRID mode for a PDF — a
  `LazyVGrid` of thumbnail cells, not one image at a time — mounted via a Page/Grid toggle in
  `PDFPageWithToolbar`, with per-tile or global toggling of image vs. extracted text in the
  grid. Distinct from the spatial node-map (Canvas) and from georeferencing a page onto a
  basemap (waiting on `historical-text-normalization`, per the ledger). Not built.
- `preview.pdf.multi-page-layouts` — **[GAP]** (#2090) multiple page-layout modes for BOTH
  PDFs and image documents — 1-up, 2-up (facing spread), 3-up, 4-up, continuous scroll — split
  honestly into two tiers by what PDFKit gives for free: Tier 1 (single/single-continuous/
  two-up/two-up-continuous) is a small toolbar-control change surfacing `PDFView.displayMode`
  states already rendered; Tier 2 (3-up/4-up, and the same grid for image documents, which
  have no `PDFView` at all) needs one shared custom N-column grid renderer over page images,
  lazy-loaded. Not built.
- `preview.selection.continuous-scroll-on-multiselect` — **[GAP]** (#2040) selecting multiple
  items should turn the image preview into a continuous vertical scroll of their pages
  (Preview.app's own behavior for a multi-selection), as a property of the existing canvas —
  not a second, parallel viewer. Not built.
- `preview.image.continuous-scroll-mode` — **[GAP]** (#1817) a folder of images should offer a
  continuous vertical-scroll mode — flowing through pages the way a PDF's continuous mode
  does — reusing the existing viewer stack, lazy-loading through the storage HTTP endpoints.
  Distinct from `preview.selection.continuous-scroll-on-multiselect` above: that one is
  triggered BY a multi-selection; this one is a standing MODE for browsing any image folder
  regardless of how many items are selected.
- `preview.canvas.unified-sibling-navigation` — **[GAP]** (#1747, #1552 — the same ask: PDF
  and image-folder navigation should behave identically) `DocumentCanvas` should navigate
  siblings the SAME way for a PDF and for a folder of images — left/right swipe, arrow keys,
  on-screen arrow buttons — one navigation model, not two. Verified BROKEN-by-omission at
  HEAD, not merely unbuilt: `DocumentCanvas`'s `onNavigateToDocument` callback (the
  sibling-stepping hook) is threaded to BOTH image `Content` cases
  (`.imageStorageDisplay`/`.imageRendered`, `DocumentCanvas.swift:82,89`), but the `.pdf` case
  (`:113-117`) passes only `documentId`/`pageIndex`/`onPageIndexChange` to
  `PDFPageWithToolbar` — that view has no `onNavigateToDocument` parameter AT ALL (confirmed:
  no such parameter appears anywhere in `PDFPageWithToolbar.swift`). A PDF genuinely cannot
  step to a sibling FILE the way an image can, by construction, not by an unverified report.
  #1552's specific repro (swipe works on a PDF, not on an image in a folder) is the same gap
  from the opposite direction — the image viewer has its own internal swipe-to-next-PAGE
  gesture but no sibling-FILE step wired the same way a PDF's page-turn is, per that issue's
  own note that "the image viewer has no equivalent sibling-nav gesture."
- `preview.zoom.has-a-sensible-floor` — **[GAP]** (#4587) zooming a page image out should
  clamp at fit-to-view (or a small multiple below it), not permit a 1% speck in a grey field.
  Not verified as built.
- `preview.image.shows-cache-before-full-load` — **[GAP]** (#4583) the first click on an icon
  should show Preview's cached thumbnail instantly, swapping in the full image when ready —
  no blank beat. This is the Preview-side half of a symptom `library-view-modes.md`'s
  `library.icon.arrow-nav-latency` names the Library-side half of (synchronous selection,
  async image load) — cross-referenced there, not duplicated as a second behavior for the
  same root cause.
- `preview.image.thumbnail-is-the-live-source-view` — **[PARTIAL]** (#7101; owner 2026-11-27, build 45 on the M1 Air) app.
  While only the cached thumbnail is shown (the display image still loading, or its load failed and the capsule says
  "Showing thumbnail — original unavailable" with Retry), the whole Source view works over it: the bottom bar and its
  What to Show (metadata) menu, the overview, the segment overlays drawn over the thumbnail scaled to the page, and Edit
  Segments. The bar has no Filter button until the page has filters. A sandboxed library whose bookmark mint is refused
  at open still opens and loads its pages; the refused mint stops only the folder picked in Locate Originals.
  *Built (2026-11-27):* the storage canvas hands the thumbnail's pixels to `ZoomableImagePreview`
  (`DocumentCanvas.sourceFrame`, `StorageService.cachedThumbnailPixels`); the inert stand-in bar remains only with no
  pixels at all; the placeholder Filter menu is removed; `FolderAccessManager.refusedMintThrows`. *Not built:* a check
  in the running app on a sandboxed Mac; the unified log of the Mac that showed "original unavailable" has not been
  read, so the refused mint is the path the code shows, not a confirmed cause. *Tests:*
  `fichero/Tests/Unit/general/Views/Preview/SourceThumbnailFallbackTests.swift`,
  `fichero/Tests/Unit/general/Services/StorageThumbnailCacheTests.swift`,
  `fichero/Tests/Unit/general/Services/RefusedMintAtLibraryOpenTests.swift`.
- `preview.image.original-refused-for-folder` — **[OK]** (#7038) app. When a page's original is refused because the
  app has no grant for its folder, the pane names the folder (not the engine) and shows one Grant Access button in place
  of Retry; the button opens the Grant Folder Access panel at that folder and the open is tried again. Any other failure
  keeps its own message and Retry. *Built:* `SourceFolderAccess`, `StorageDisplayImageCanvas+Access.swift`. *Tests:*
  `fichero/Tests/Unit/general/Models/SourceFolderAccessTests.swift`.

#### Verify-close — evidence posted, left OPEN, not closed here

- **#588** ("PDFView: trackpad pinch-zoom + prevent parent gesture interception") — verified
  BUILT at HEAD: `PinchOwningPDFView` (`PDFPageView.swift:22-33`) overrides `magnify(with:)` to
  disable `autoScales` the moment a pinch begins (calling `super.magnify` so PDFKit's native
  pinch recognizer still does the zooming), and two LATER fixes' own comments (#4125, #4279)
  build on this behavior as already-working infrastructure, not as something still broken.
  Not independently tested — no dedicated test exercises the pinch gesture itself. Left OPEN
  for the maintainer to confirm live; not closed here.

**Milestones**: legacy milestone "Reader View - Page" doesn't hold these nine — they came from
the earlier `library-view-modes.md`/`reader-view.md` folds' waiting lists, which have no
single legacy milestone to close (their issues were scattered across "UX - Library & Reading
Surface" and "Reader View - Page," both already handled in prior passes). No milestone closes
from this fold.

**Legacy milestone "Preview - Image Editing" (#168, 16 open issues) — recommend it stays
BESIDE this spec, as its own `preview-image-editing` spec, not folded in.** `DocumentCanvas`
threads an `isEditing` binding down to the image viewer for the edit toggle, and
`Views/Preview/ImageEditor/` is a substantial, self-contained subsystem (11 files: chain
panel, clipboard, marquee overlay, live-edit preview, popovers) reached through it — but
editing is a whole non-destructive pipeline (crop/rotate/filters, an edit chain, undo/redo of
edits specifically) with its own EPIC-sized scope in #168's issues, analogous to how
`reading-markup-annotations.md` is its own spec beside `reader-view.md` rather than folded
into it. This spec's job is mounting and dispatching the canvas Preview shows; #168's job is
what happens once the user starts EDITING what's on that canvas. Matches the legacy-milestones
ledger's own original proposal (row for `preview-image-editing`, high in the burn-down).

No other legacy milestone was found to be substantially about Preview this pass beyond what's
already known (the nine waiting issues and #168) — this was not an exhaustive re-sweep of
every open milestone, only the ones already flagged as candidates.

### Future (ideas, not scheduled)
- (#4330) Rendition model and two-axis Preview navigation; Preview surface work, not workflows
- (#2610) Two-axis page-curl reader with filmstrip: pages x variants

### Triaged from the backlog (2026-10-04)
- `preview.click-maps-to-document` — **[GAP]** (#4612) a Preview click lands on the same geometry that is drawn; the unexplained constant (+0.185,+0.488) offset has a named cause (tripwire armed, cause unnamed).
- `preview.image-pixel-size-not-points` — **[GAP]** (#4613) absolute-size consumers (crop_child, RegionInteraction) use pixel size, never NSImage(data:).size points that honour DPI metadata.
- `preview.cursor-position-orientation` — **[GAP]** (#4614) ImageWithCursorTracking.cursorPosition names its normalized orientation (top-left) so consumers stop flipping privately.
- `preview.pdf-reader-scroll-sync` — **[GAP]** (#1253) Scrolling the Reader transcript moves Preview's PDF to the matching page and vice versa.
- `preview.fetch-once-per-document` — **[GAP]** (#4572) one document load fetches thumbnails, source bytes and annotations once, shared across surfaces (annotations 9x, PDF 3x, thumbnails 2x measured).
- `preview.canvas.page-swipe-is-instant` — **[GAP]** (#5003) swiping to the next page shows the image at once, with the text's attributed string built off the main thread and the artifacts fetched once.
- `preview.zoom.loads-the-original` **[GAP]** (#5031): zooming past what the display copy holds swaps in the original image, fetched once through storage, under the same geometry with no flash or jump, so handwriting stays sharp at high zoom. For a page too large to hold whole, a remote page, and a page over sharing, the same need is met by asking the engine for the visible tiles: `../source/iiif.md` (`iiif.client.tiles-when-zoomed`, `iiif.serve.image-api`).
- `preview.segment.double-click-popover` **[OK]** (#5414): double-clicking a line, word or region box in Preview opens a popover with that segment's image large and its text below, editable the same way; the popover is the same view as one row of the Reader's lines mode. (The image Preview: `RegionInteractionLayer` selects the box, then `SegmentPopoverTarget` opens `ReaderLinePopover`, whose content is `ReaderLineRow` at `ReaderLines.popoverZoom`; a box with no stored segment keeps the old open/zoom. The PDF Preview: `PDFPageView+SegmentPopover` picks the smallest box under the double-click by the Edit Segments click's rule, selects it, and opens the same `SegmentPopoverTarget`/`ReaderLinePopover` at an anchor mapped by the reveal's `PDFZoomController.pageRect`; elsewhere the double-click stays PDFKit's. `fichero/Tests/Unit/general/Views/Reader/ReaderLinesTests.swift` proves the target on both surfaces, that the popover's row is the Lines row for that segment, and the PDF anchor's mapping on a rotated, crop-inset page. No real double-click is driven.)

## Preview magnifier

> Design-led (Testing Constitution). The creative director owns this intent; tests enforce it;
> code makes them pass.
> Status: DRAFT.
> Tags: **[OK]** built · **[GAP]** intended, never built · **[BROKEN]** code contradicts the line.

### Intent (the design)

The magnifier is a **reading instrument on a source**, not a window feature. A palaeographer
working a hard hand needs to enlarge a patch of ink without losing their place in the page: the
loupe sits where you leave it, follows only when asked, and says what magnification it is at.

Split from `panes-workspaces` (creative-director, 2026-09-17): "magnifiers for preview image
editor… that's in preview, source. not really workspaces, other than they should sync." This spec
owns the instrument; [[panes-workspaces]] owns only how loupe state behaves across MORE THAN ONE
pane (`panes.magnifier.per-pane-open-state`, `panes.zoom.sync-across-panes`).

### Behaviors

- `magnifier.per-pane-switches` **[OK]** (#5015) — the magnifier, the loupe and their locks are each Preview pane's own
  (`@PaneOnlyStorage`), so closing the magnifier in one of two Previews leaves the other alone. The Zoom menu acts on
  the FOCUSED pane through `ImageZoomActions.magnifier` / `.loupe`, not a shared flag. Pinned by `PreviewMagnifierPerPaneShapeTests`. **Persistence**: a pane's on/off is kept under its pane id (saved with the pane list), and the last choice made in any pane is the START value of a pane that has none yet; the pane copies it on first appearance and then keeps its own, so a later change elsewhere never reaches it. Locks are not remembered. Pinned by `PreviewMagnifierPerPaneShapeTests`.
  Test file: `fichero/Tests/Unit/general/Views/PreviewMagnifierPerPaneShapeTests.swift`.
- `magnifier.parks-where-left` **[PARTIAL]** (#1461) (implemented, unpinned; #4806) — the loupe stays where you put it and does not ride the
  cursor; ⌥-click parks it at the click. (Daniel, 2026-09-01: "it should live where you leave it".)
  `TrackingImageView.swift`.
- `magnifier.option-summons-transient` **[PARTIAL]** (implemented, unpinned; #4806) — holding ⌥ alone summons a transient loupe while
  the toggled loupe is off; releasing dismisses it. ⌥ must be the SOLE modifier — a ⌘⌥ chord is a
  keyboard shortcut, not a loupe request (fixed 2026-09-16: ⌘⌥1 was popping the loupe).
  `ZoomableImagePreviewMac.installOptionLoupeMonitor`.
- `magnifier.follows-only-while-option` **[PARTIAL]** (implemented, unpinned; #4806) — a parked loupe follows the pointer only while
  ⌥ is held and it is unlocked; otherwise it holds position. `TrackingImageView.mouseMoved`.
- `magnifier.lockable` **[PARTIAL]** (implemented, unpinned; #4806) — the loupe can be locked so it ignores follow entirely, with a
  lock badge drawn on it. ⌘⌥M toggles the lock.
- `magnifier.scroll-adjusts-magnification` **[PARTIAL]** (implemented, unpinned; #4806) — scrolling OVER a parked loupe changes its
  magnification; scrolling anywhere else pans the page. Bounded by `MagnifierLimits`.
- `magnifier.edge-resize` **[PARTIAL]** (implemented, unpinned; #4806) — dragging the loupe's edge resizes it; dragging its middle
  moves what it looks at along with it.
- `magnifier.states-its-power` **[PARTIAL]** (implemented, unpinned; #4806) — the loupe shows a `N.Nx · NNNpx` badge so magnification
  is never guessed.
- `magnifier.right-click-dismiss` **[PARTIAL]** (implemented, unpinned; #4806) — right-clicking a placed loupe removes it.
- `magnifier.follow-mouse-bar` **[GAP]** (#4716) — a bottom magnifier BAR that tracks the pointer and
  magnifies the strip under it (distinct from the round loupe), for scanning a line of text.
- `magnifier.strip-follows-line-direction` **[PARTIAL]** (#5411) — the magnifier strip lies along the
  page's lines: a horizontal strip under the page for horizontal lines, a vertical strip at the page's
  trailing side for vertical (`ttb`/`btt`) lines, so a strip shows a stretch of ONE line rather than a slice
  across many. The direction is the page's lines' resolved direction (`SegmentStore`, the same one the text
  preview and the inline text use); the strip takes the direction most of the page's lines have, so it
  does not jump sides as the pointer crosses a horizontal heading. No direction known: horizontal.
  **Built 2026-10-04** (`MagnifierStrip.axis`, the strip's handle and size turned with it). Pinned by
  `PreviewVerticalPageTests`. **Still PARTIAL:** the look on the chinese-vertical page.
- `magnifier.strip-placement-is-the-persons` **[PARTIAL]** (#5411, ruled 2026-10-04) — the person decides
  where the strip goes: at the side or at the bottom. Line direction (`strip-follows-line-direction`)
  only sets the DEFAULT. An explicit choice wins over that default. Choosing Automatic hands the
  decision back to the line direction. The control is one menu in the strip's own controls:
  Automatic, Bottom, Side.
  Only an explicit choice made in a pane is remembered, only for that pane, and across relaunches
  (ruled 2026-10-04). A new pane, or a pane that never chose, starts on Automatic and follows its own
  page's lines. Unlike other per-pane options (`panes.options-per-pane`), there is no shared value, so a
  choice in one pane is never inherited by another.
  **Built 2026-10-04** (`MagnifierStrip.Placement`, `MagnifierStrip.axis(placement:lineDirections:)`, the
  per-pane map at `imagePreview.magnifierStripPlacement.byPane`). Pinned by `PreviewVerticalPageTests`.
  **Still PARTIAL:** the look on screen.
- `magnifier.per-source-memory` **[GAP]** (#4717) — a source remembers its loupe size/magnification, so
  returning to a hand you were working resumes where you were.
- `magnifier.pdf-viewer-has-the-loupe-too` **[GAP]** (#2419, redirected from the legacy
  "Reader View - Page" milestone while folding `reader-view.md`'s pass 2) the PDF viewer
  should offer the same loupe the image viewer already has, with its summoning control at the
  BOTTOM of the PDF view — this spec's behaviors above are all read against the image-viewer
  loupe; not verified whether any apply to the PDF viewer already, or whether it has none at
  all.

### Test matrix

| Behavior | Test | State |
|---|---|---|
| option-summons-transient (⌥ sole modifier) | `MenuShortcutUniquenessTests` (chord uniqueness) | ⚠ partial — needs a direct modifier test |
| parks-where-left / follows-only-while-option | — | ❌ |
| lockable / scroll-adjusts / edge-resize | — | ❌ |
| states-its-power | — | ❌ |
| follow-mouse-bar | — | ❌ [GAP] |
| per-source-memory | — | ❌ [GAP] |
| strip-follows-line-direction | `PreviewVerticalPageTests` | ⚠ partial — the look on screen pending |
| strip-placement-is-the-persons | `PreviewVerticalPageTests` | ⚠ partial — the look on screen pending |

### Open questions

1. **Ruled** (manager 2026-11-30; the owner may change it): to the source, as `magnifier.per-source-memory` has it: the loupe keeps its place on the page across renditions. Does the magnifier belong to the **source** or to the **rendition**? A deskewed rendition and
   the base page are different pixels — does the loupe follow the source across renditions?
2. **Ruled** (manager 2026-11-30; the owner may change it): not built: the parked loupe does the job, and `magnifier.follow-mouse-bar` leaves the queue until someone asks for it. Is the bottom magnifier BAR (`follow-mouse-bar`) still wanted, given the parked loupe works?
3. **Ruled** (manager 2026-11-30; the owner may change it): as built (#4806): one figure, the one the badge states. No second mode is added. Should magnification be absolute (3.0x) or relative to the page's current zoom?

### References

- `fichero/fichero/Views/Preview/ImageViewer/TrackingImageView.swift` (parking, follow, resize, badge)
- `fichero/fichero/Views/Preview/ImageViewer/ZoomableImagePreviewMac.swift` (⌥ monitor, transient loupe)
- `fichero/fichero/App/Menus/ImagePreviewMenuCommands.swift` (⌘⌥L toggle, ⌘⌥M lock, zoom in/out)
- Cross-pane behavior: [[panes-workspaces]] §B

## Reading markup and annotations

Reading is work: a reader highlights, checks/rates, notes, and tags a source, and that markup becomes
durable, queryable, and promotable into knowledge. This spec pins the annotation **data model and
behaviors** — kinds, the check cycle, the review representation, promotion to a claim, export. It is
the companion to [[reader-overlay-frame-identity]], which pins only WHERE a mark draws (the pixel
transform); this pins WHAT a mark is and how it behaves. Grounded in the maintainer's rulings of
2026-08-30 (recorded in a working note, since deleted).

Annotations are drawn on the page as the Notes layer of `layers-on-the-source.md`, which also
says how that layer is switched and shown on the canvases.

### Intent (the design)

- One annotation record per mark, anchored to a source span or region, with a **closed** set of kinds.
- A **rating is a Check, not a star** — checking a line cycles ✓ → ✓✓ → ✓✓✓ → clear (the core reading
  gesture; ratings 1–3 render as check ticks, the model allows 1–5).
- Markup is reviewable as its own surface (grouped by page) and exportable as standards JSON-LD, and a
  highlight can be **promoted to a knowledge claim** while remaining a surface mark.

### Behaviors

- `markup.kinds.closed-vocabulary` **[OK]** — an annotation's `kind` is one of `highlight, note,
  rating, bookmark, comment, line, underline, strikethrough`; an unknown kind is rejected
  (`AnnotationKind`, knowledge.py:1328). Pinned: `test_annotation_list_schema.py`, `test_annotations.py`.
  Test file: `fichero-server/tests/unit/api/test_annotation_list_schema.py`, `fichero-server/tests/unit/api/test_annotations.py`.
- `markup.rating.bounded-1-5` **[OK]** — create/patch reject a `rating` outside `[1,5]`
  (annotations.py:69,254). Pinned: `test_annotations.py`, `test_routes_annotations_actions.py`.
  Test file: `fichero-server/tests/unit/api/test_annotations.py`, `fichero-server/tests/unit/api/test_routes_annotations_actions.py`.
- `markup.check.cycle` **[OK]** — checking a line with no rating creates `rating=1`; re-checking
  advances 1→2→3; a fourth check clears (deletes) the mark: ✓ → ✓✓ → ✓✓✓ → clear
  (ZoomableImagePreviewMac+Annotations.swift; RegionInteractionLayer.swift). Pinned:
  `AnnotationCheckCycleTests` (the pure progression `AnnotationCheckCycle.next`).
  Test file: `fichero/Tests/Unit/general/Models/AnnotationCheckCycleTests.swift`.
- `markup.rating.renders-as-check` **[OK]** — in the annotations representation a `rating` labels as
  "Check" and displays `"✓" * rating`, never a star (views.py:352,403). Pinned: `test_routes_views.py`.
  Test file: `fichero-server/tests/unit/api/test_routes_views.py`.
- `markup.review.grouped-by-page` **[OK]** — `?representation=annotations` returns entries grouped per
  page, in page order with a document-level group last, each cited "p. N" (views.py:361). Pinned:
  `TestAnnotationsRepresentation.test_entries_group_by_page_and_cite_it`.
  Test file: `fichero-server/tests/unit/api/test_routes_views.py`.
- `markup.list.min-rating-filter` **[OK]** — `GET …/annotations?min_rating=k` returns only annotations
  with `rating >= k` (annotations.py:212,232). Pinned: `test_annotations.py`.
  Test file: `fichero-server/tests/unit/api/test_annotations.py`.
- `markup.delete.soft-reversible` **[OK]** — deleting an annotation is soft and undoable via restore,
  round-tripping the same record (annotations.py:327,344). Pinned: `test_routes_annotations_actions.py`.
  Test file: `fichero-server/tests/unit/api/test_routes_annotations_actions.py`.
- `markup.promote-to-claim` **[OK]** — `POST …/annotations/{id}/promote-to-claim` yields a
  `KnowledgeClaim` while the annotation persists as a distinct surface mark (annotations.py:569).
  Pinned: `test_routes_annotations_actions.py`.
  Test file: `fichero-server/tests/unit/api/test_routes_annotations_actions.py`.
- `markup.promote-to-artifact` **[GAP]** (#579) an annotation (highlight, underline, margin
  note, pin-point) should also be promotable to a first-class, queryable, workflow-addressable
  `Artifact` — distinct from `markup.promote-to-claim` above, which promotes to a
  `KnowledgeClaim`, a different model entirely. Verified NOT built: `Artifact`
  (`models/__init__.py:672-687`) is scoped to AI/ML PROCESSING outputs (transcription, entity
  extraction, summaries, segmentation suggestions) — no annotation→`Artifact` conversion path
  exists anywhere in `annotations.py`. A highlight surviving a PDF re-ingest, becoming
  full-text-searchable, or being addressable by a workflow ("all highlights from this paper")
  are real capabilities `markup.promote-to-claim` doesn't provide (a claim is a KG proposition,
  not a workflow input). Not built.
- `markup.export.w3c-annotationpage` **[OK]** — `GET …/{doc}/annotations.jsonld` emits a valid W3C
  AnnotationPage; a span-within-region uses `refinedBy`/`refines` (documents.py:1295). Pinned:
  `tests/unit/api/test_routes_iiif.py` (`test_manifest_is_presentation3_and_points_at_annotation_page`
  and the anchor-export tests below it) — the test existed already, just uncited here.
- `markup.tags.coding` **[OK]** — `Annotation.tags: list[str]` exists (knowledge.py:1428) and marks
  carry tags; the design ruling's "code and query by tag" is built:
  `api/routes/document/annotations.py:~211` (`tag: str | None = Query(...)` param) and `:~230`
  (`if tag is not None: rows = [r for r in rows if tag in (r.tags or [])]`). Pinned:
  `TestAnnotationList.test_list_filter_by_tag`.
  Test file: `fichero-server/tests/unit/api/test_annotations.py`.
- `markup.review.library-wide` **[GAP]** (#4718) — the per-document `annotations` representation exists, but a
  LIBRARY-WIDE review surface (all checked/rated lines across sources) is still queued (a
  ruling from the design doc's numbered list, not a GitHub issue number).
- `markup.images-support-full-kind-set` **[OK]** — images get the SAME annotation tools PDF
  pages do: highlight (with underline/strikethrough sub-modes), note (inline text entry), line,
  bookmark, and the check-cycle rating — not a narrower subset.
  `ZoomableImagePreviewMac+Annotations.swift`'s `createAnnotation`/`requestAnnotation` handle all
  of `.highlight, .note, .line, .bookmark`; word-snap box-gating (`AnnotationWordSnap.gatedRects`)
  anchors highlight/underline/strikethrough/bookmark to recognized text the same way on images as
  on PDF pages, and refuses (with a stated reason) a drag over box-less canvas rather than saving
  an unanchored mark. The image-annotation request describing a narrower subset predates this
  build-out and reads as satisfied by it, not a remaining gap — flagged for verify-close in the
  triage rather than closed here.
  Pinned: `AnnotationBoxGateTests` (4 cases: word-snap anchoring, line-only geometry anchoring,
  box-less-canvas refusal, empty-geometry refusal), `AnnotationCheckCycleTests` (the rating half,
  already cited above).
  Test file: `fichero/Tests/Unit/general/Models/AnnotationCheckCycleTests.swift`.
- `markup.inspector-bottom-tool-placement` **[GAP]** (#2038) — annotation/markup/rotate/image-edit
  tools should live as CONTEXTUAL TOOLS at the inspector's bottom, scoped to the shown object,
  rather than scattered across surfaces. Verified: the annotation tools that exist today
  (`requestAnnotation`'s highlight/note/line/bookmark) are armed from the reader toolbar per that
  code's own doc comment (`ZoomableImagePreviewMac+Annotations.swift:9`), not an inspector-bottom
  contextual strip — #2038 asks for a placement this spec's existing behaviors don't cover (a
  UI-chrome question, not a data-model one).

- `markup.comment-tied-to-citation` — **[GAP]** (#2102) a comment/annotation should be tied to a
  CITATION specifically (a comment about a cited passage), not only to a bare source region.
  Most of #2102's own ask ("annotation mode: highlights/notes/comments on a page, region-
  anchored, stored hermeneutically") reads as already covered by behaviors above, not a
  remaining gap: the closed kind vocabulary already includes `comment`
  (`markup.kinds.closed-vocabulary`), region-anchoring is built
  (`markup.images-support-full-kind-set` above, plus the PDF-side equivalent), and
  `markup.promote-to-claim` is the "stored hermeneutically, alongside claims with provenance"
  mechanism #2102 asks for — those parts are verify-close candidates, not decided here. **This
  ONE sub-claim is confirmed NOT built, not just unverified:** `Annotation`
  (`models/knowledge.py:1352-1391`) anchors to a document/page/region/rendition — there is no
  `citation_id`-shaped field anywhere on it, so a comment cannot be linked to a specific
  citation today, only to the source region it happens to sit on. Not built.
- `markup.annotations-list-fills-its-column` — **[GAP]** (#1970, redirected from the legacy
  "UX - Library & Reading Surface" milestone while folding `library-view-modes.md`'s pass 2)
  the Source Annotations list should fill its column's full width/height (matching how the
  entities list renders in the same inspector), and single-click select should reliably work
  — reported broken. Not verified as built.
- `markup.paragraph-anchored-checkmark` — **[GAP]** (#2255, legacy milestone fold, 2026-09-19)
  a robust, cross-platform checkmark anchored to a whole PARAGRAPH (`anchor_kind=paragraph`,
  `paragraph_index`) rather than a character span, so the check gesture works on iOS/iPadOS,
  which cannot reliably produce a sub-range text selection the way macOS can. Verified at HEAD:
  `Annotation`'s anchoring fields have no `paragraph_index`/paragraph-shaped `anchor_kind` —
  every anchor today is a document/page/region/rendition span. Not built. The same issue's
  third ask — an LLM driving a highlight the OTHER direction, via a generic `FocusedRegion`
  driver — has a reusable component to build on now that didn't exist when this issue was
  filed: this session's own claim-source-reveal work (`kg.read.sentence-opens-source-highlighted`
  in `kg-readable-representation.md`) built exactly a user-driven region/passage highlighter;
  whether it generalizes to an LLM-initiated highlight (the opposite direction) is not
  investigated here.
- `markup.pencilkit-handwriting-to-ocr` — **[GAP]** (#2255) iPad Pencil ink converted to text via
  Apple Vision (local) or a remote VLM, with provenance recording which method produced it.
  Verified at HEAD: no `PencilKit`/`PKCanvasView` reference exists anywhere in
  `fichero/fichero/`. Not built, not started.
- `markup.face-to-entity-linking` — **[GAP]** (#2103) detecting faces in an image and tying each
  one to a KG entity (caption-derived, recognition-derived, or manually assigned), stored the
  same source-anchored way a text claim is (bbox/region + provenance: who/why/when/method).
  Verified at HEAD: no face-detection code (`VNDetectFace` or equivalent) exists anywhere in the
  server or the app. Not built, not started — this is a new capability, not an extension of an
  existing one.
- `markup.immersive-full-screen-reading` — **[PARTIAL]** (#3548) a distraction-free full-screen
  reading mode with chrome that auto-reveals/fades, plus the ability to mark a paragraph while
  reading. Verified at HEAD: `ImmersiveReaderView` (`Views/Reader/Page/Immersive/`) IS built —
  black-background full-screen presentation, auto-hiding controls, page-turn animation, prev/
  next navigation, translations and renditions all fold onto the existing `DocumentCanvas`
  rather than a parallel viewer, exactly as the issue asked ("do NOT rebuild the reader"). But
  the mark it adds is PAGE-scoped, not paragraph-scoped:
  `markCurrentPage(kind:label:)` (`ImmersiveReaderView+Interactions.swift`) calls
  `AnnotationStore.addNote(scope: .page(document.id), text: "", kind:)` — always an empty
  `text`, so there is no actual note-TAKING while immersive, only a page-level star/bookmark
  stamp. No test file exists for `ImmersiveReaderView` or its interactions. PARTIAL, not OK: the
  full-screen half is built; the paragraph-anchored mark and real note-taking the issue's own
  title asks for are not.

### Test matrix

| Behavior | Test | State |
|---|---|---|
| kinds.closed-vocabulary | test_annotation_list_schema.py, test_annotations.py | ✅ |
| rating.bounded-1-5 | test_annotations.py, test_routes_annotations_actions.py | ✅ |
| check.cycle | AnnotationCheckCycleTests (new, Swift) | ✅ |
| rating.renders-as-check | test_routes_views.py | ✅ |
| review.grouped-by-page | test_routes_views.py::TestAnnotationsRepresentation::test_entries_group_by_page_and_cite_it | ✅ |
| list.min-rating-filter | test_annotations.py | ✅ |
| delete.soft-reversible | test_routes_annotations_actions.py | ✅ |
| promote-to-claim | test_routes_annotations_actions.py | ✅ |
| export.w3c-annotationpage | test_routes_iiif.py (`test_manifest_is_presentation3_and_points_at_annotation_page`) | ✅ |
| tags.coding | test_annotations.py::TestAnnotationList::test_list_filter_by_tag | ✅ |
| review.library-wide | — | ❌ [GAP] |
| images-support-full-kind-set | AnnotationBoxGateTests, AnnotationCheckCycleTests | ✅ |
| inspector-bottom-tool-placement | — | ❌ [GAP] |
| promote-to-artifact | — | ❌ [GAP] |
| comment-tied-to-citation | — | ❌ [GAP] |
| annotations-list-fills-its-column | — | ❌ [GAP] |

### Open questions

1. **Answered** (design lead 2026-10-04, applying the spec's lean): Several tags combined with AND or OR, with no fixed vocabulary. Tag/coding query: the endpoint shape (`?tag=`, multiple tags AND/OR, a tag vocabulary?).
2. Library-wide review: is it a workspace (a `PaneList` of the annotations representation across the
   library) or a dedicated view? (Ties to panes-workspaces.)
3. Ratings 4–5: the model allows them but the check gesture only reaches 3 — are 4–5 reachable, and how?

### References

- `docs/contributor_manual/design/carried-from-working-notes.md` (the margin-note ruling of 2026-08-30, which no behaviour above holds)
- Engine: `fichero-server/src/fichero_server/models/knowledge.py` (AnnotationKind/Annotation), `api/routes/document/annotations.py`,
  `api/routes/system/views.py` (annotations representation), `api/routes/document/documents.py` (jsonld export)
- Client: `fichero/fichero/Models/AnnotationStore.swift`, `Services/AnnotationService+*.swift`,
  `Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreviewMac+Annotations.swift` (check cycle)

### Triaged from the backlog (2026-10-04)
- `markup.image-annotations-like-pdf` — **[GAP]** (#1745) highlight, underline and note work on image pages through the same annotation model and UI as PDF pages, anchored with the W3C selector.
- `markup.copy-crop-refuses-honestly` — **[GAP]** (#4616) Copy Crop on an empty or non-text crop shows a brief reason instead of silently returning (AnnotationsInspectorPane.swift:155).

## The editable reader

### Intent (the design)

To a person reading, the Reader's text is a document. If a word is wrong they expect to click
and fix it, the way Descript lets you edit a recording by editing its transcript: you edit the
text, and the edit flows back to what the text was made from. Here the text is made from
**segments** (regions, lines, words, each a shape on the image with readings), so a fix in the
Reader is a new reading on a segment, by the person, undoable, with the earlier reading kept.
When the edit changes words (splits one, joins two, adds one, removes one), the word boxes on the
image must still be right afterwards.

The same holds for any text in the Reader that is someone's or some model's reading of the
source: the transcription, a translation, a transliteration, a normalised text. Text that is not
a reading (a comparison, a run log, a table) is not editable, and the Reader says why.

Lives in: the WebKit Reader (`fichero-server/src/fichero_server/api/templates/document_view.html`, served by
`api/routes/system/views.py`), its bridge (`DocumentKGWebPaneCoordinatorMacOS.swift`,
`ReaderTextEditRunner.swift`, `ReaderTextEdit.swift`), and the engine's audited actions
(`representation.create`, `segment.split`, `segment.merge`, `reading_order.place`).

### Prior art / best practices (don't invent from scratch)

- **Descript** (the maintainer's model): the transcript is the editing surface; an edit to the
  text is an edit to the media; word timing is kept by alignment, and a corrected word keeps its
  place in the recording. The analogue here: a corrected word keeps its place on the page.
- **Transkribus and eScriptorium** edit a line's text beside or over the line image; word boxes,
  where they exist, come from the recogniser or from a proportional cut of the line. Neither
  re-measures a word when its text changes. eScriptorium stores one transcription per line per
  "transcription layer", which is this model's set of readings.
- **PAGE XML and ALTO** carry `TextLine` and `Word` with their own coordinates and text. PAGE
  allows a `custom` attribute, which `line-editor.md` already uses to mark estimated geometry.
- **Forced alignment** (aligning known text to ink or audio) is the established way to recover
  word positions from a corrected line. It needs a recognition model per script. We do not build
  one here; a proportional estimate that is always labelled as an estimate is the honest floor,
  and a later alignment pass can replace estimates with measurements.
- **`difflib.SequenceMatcher`** token alignment is already the engine's word-diff
  (`views.diff_word_tokens`) and already chosen for `source.textedit.a-word-leaves-the-line`.
  We reuse it.
- What we do differently from a word processor: nothing is overwritten. A correction is a new
  reading that outranks the one it corrects (`source.reading.corrections-are-new`, #5175).

### What is built today (2026-09-30)

- **The Reader's Content view is already editable by line, on the Mac, with no mode.** A page's
  text is `contenteditable` when the page has a line map and the engine is reachable
  (`document_view.html`, `makeEditable`). Typing on a line saves one new line reading through
  `representation.create`; Return splits the line (`segment.split`); Backspace at a line's start
  joins it to the one before (`segment.merge`); moving a line is `reading_order.place`. Each is
  one audited action and one ⌘Z. A stale edit (409) keeps the person's words.
- **It is silent when it is not editable.** A page has no line map when it has no working pass,
  when a person edited its page text directly, or when the cached text is stale
  (`views.page_line_map`). Then the text does not accept typing and nothing says so.
- **Only the Content view gets a line map.** Translation, summary, conversion, a named artifact
  and the compare view are served without one (`views.py`), so none can be edited in the Reader.
- **iPhone and iPad cannot edit.** The iOS bridge handles none of the edit messages.
- **Words are untouched by an edit.** A Reader edit writes one line-level reading. Word segments
  and their readings are not changed. Once a person has a reading on a line, the page reads the
  line from that reading and skips its words (#5224, commit `61d332e63`; the matching behavior
  `source.textedit.an-edited-line-reads-from-itself` is still tagged GAP in `segment-editor.md`).
- **Retiring a word whose text left the line is ruled (2026-09-28, #5190); the engine half is built** (`models/word_spans.py`, `segment_readings.py`; pinned by `tests/unit/models/test_word_spans.py` and `tests/unit/api/test_a_word_left_out_of_its_line_is_retired.py`). The Reader's own use of it is not seen in the app.
- **The only geometry ever worked out from text is the split's cut:** one rectangle cut in two at
  `offset / length`, both halves marked `metadata.cut = "estimated"` (`segments.py`,
  `estimated_cut`). The app does not read that mark.
- **A second writer exists.** The native page pane in the PDF reading view
  (`PageContentPane+Editing.swift`) has an Edit button that saves the whole page's text straight
  to the document, outside segments, readings, audit and undo.
- **A translation is an artifact, whole-page.** `artifact.translate` translates the page text in
  one call and stores one artifact. It can be edited only in the Inspector's artifact pane
  (`artifact.update`), which overwrites it. `translation` is also a reading kind the engine
  accepts, but nothing creates one.
- **The Inspector's Text section can edit a reading** (#5201) through the Reader's own runner.

### Behaviors

Tags: [OK] built · [PARTIAL] partly built · [MISSING] not built.

#### The text is editable wherever it is a reading

- `reader.edit.content-is-editable-by-line` [PARTIAL] (#5289; the rules are `source.textedit.*`,
  #5001) — in the Content view a person types on a line and the line has a new reading by them.
  Built on the Mac; the open parts are the ones `segment-editor.md` lists.
- `reader.edit.a-page-without-lines-is-editable` [MISSING] (#5289) — a page that has text and no
  line map is still editable. The edit is one page-level reading by the person that corrects the
  text shown, through `representation.create` with no segment. The page has no boxes before and
  none after.
- `reader.content.a-page-shows-its-own-reading` [OK] (#6470) — a page with no text from its lines
  but a reading stored on the page itself (no segment) shows that reading in the Content view, not
  "No transcription yet". Of the page's own readings the one as written comes first, then the
  shipped levels in order; a person's over a machine's; the newest. The page says which level it
  shows (`reading_level`), and a page shown this way has no line map, since no line carries it.
  A page with text from its lines is never replaced. Test: `fichero-server/tests/unit/api/test_routes_views.py`.
- `reader.content.a-page-reads-its-own-lines` [OK] (#6579; owner 2026-11-13) — the Content view of
  a page shows that page's text in its reading order, built from its working lines' counting
  readings: the text the segment list and the Inspector's Order tab show. A page whose stored text
  is empty while its lines have readings has its text derived from those lines when it is shown,
  and shows it with its line map. A page's crops and its regions are not its pages: a hand-drawn
  crop is never a section of the Reader, and a page's regions are its sections only when one of
  them has text of its own; otherwise the page reads as itself, never as a list of empty "Page N
  … crop — No transcription yet" sections. A request for one region still lists that region's
  cohort. Test: `fichero-server/tests/unit/api/test_reader_content_reads_the_lines.py`.
- `reader.edit.no-second-writer` [MISSING] (#5289) — the native page pane's Edit saves through
  the same runner as the Reader. Nothing writes a page's text to the document directly.
  (`source.lineeditor.one-path`, #5209, says the same of every home.)
- `reader.edit.translation-is-editable` [MISSING] (#5289) — in the Translation view a person
  edits the translation in place. The edit is a new reading of kind `translation` by the person
  that names the machine's translation as what it corrects. The machine's text is kept and can be
  shown again. The Reader shows the reading that counts.
- `reader.edit.other-readings-are-editable` [MISSING] (#5289) — the same for any view whose text
  is a reading kind of the source: transliteration, normalised text, description.
- `reader.edit.ios-and-ipad` [MISSING] (#5289) — the iPad and iPhone Readers send the same edit
  messages through the same runner. No second implementation.

#### What is not editable, and saying so

- `reader.edit.not-a-reading-is-read-only` [MISSING] (#5289) — the compare view, a workflow run
  log, a table and the knowledge lenses are not editable in the Reader.
- `reader.edit.read-only-says-why` [PARTIAL] (#5289) — typing into text that cannot be edited
  shows one line naming the reason: the engine is out of reach (built), this view compares
  readings, this text is a table, the page's text is being refreshed. Never a beep and never
  nothing.
- `reader.edit.a-summary-is-the-models` [MISSING] (#5289) — a summary or a conversion is a
  model's product about the text, not a reading of the source. Whether a person may edit one is
  open question 4; until ruled, it is read-only and says so.

#### Words and their boxes

The line rules stand as written: `source.textedit.word-spans-in-the-line`,
`source.textedit.a-word-leaves-the-line`, `source.textedit.retiring-is-part-of-the-edit` (#5190)
and `source.lineeditor.estimated-words` (#5212). These add what each kind of word edit does to
geometry. All of it happens inside the one `representation.create` the edit already is: one
audit row, one ⌘Z, worked out by the engine.

- `reader.edit.an-unchanged-word-keeps-its-box` [MISSING] (#5289, #5190) — a word whose token is
  untouched by the edit keeps its segment, its measured shape and its reading, and takes its new
  span in the new line text.
- `reader.edit.a-removed-word-keeps-its-ink` [MISSING] (#5289, #5190) — a word whose text is
  deleted has its reading retired. Its segment and shape stay: the ink is still on the page.
- `reader.edit.an-added-word-is-estimated` [MISSING] (#5289, #5212) — a word typed where there
  was none has no box of its own. It is shown laid along the line between its neighbours, by
  its share of the characters, dashed and labelled estimated. It is never stored as a measurement.
- `reader.edit.a-corrected-word-keeps-its-box` [MISSING] (#5289) — a word replaced by exactly one
  word (one token for one token) keeps its segment and measured shape and gets a new word reading
  by the person that corrects the old one. **This differs from the default in
  `source.textedit.a-word-leaves-the-line`, where a changed word leaves.** Open question 1.
- `reader.edit.a-split-word-is-cut` [MISSING] (#5289) — one word typed as two becomes two word
  segments, the original shape cut at the character offset, both marked estimated, as Return
  already cuts a line.
- `reader.edit.joined-words-are-joined` [MISSING] (#5289) — two words typed as one become one word
  segment whose shape is the two shapes joined, by the same rule `segment.merge` uses for lines.
  The shape stays measured.
- `reader.edit.an-estimate-can-be-made-real` [MISSING] (#5212) — dragging or reshaping an
  estimated word gives it a measured shape (`source.lineeditor.estimated-words`).
- `reader.edit.the-image-follows` [MISSING] (#5289) — after an edit the Source view draws the
  line's words as they now are, without a reload of the page: measured solid, estimated dashed,
  retired hollow.
- `reader.edit.a-line-without-words-has-none-made` [MISSING] (#5289) — an edit to a line that has
  no word segments creates none. Word boxes are kept right; they are not invented.

#### Structure, undo, other people

- `reader.edit.return-and-backspace` [PARTIAL] (#5001) — Return splits a line and Backspace joins
  two, as built (`source.textedit.return-splits-the-line`, `…backspace-joins-in-reading-order`).
  When the line has word segments the cut falls between words.
- `reader.edit.one-undo-per-edit` [PARTIAL] (#5001) — a run of typing on one line is one reading,
  one audit record and one ⌘Z; the word changes it caused come back with it.
- `reader.edit.someone-elses-edit` [PARTIAL] (#5001) — an edit to a line someone else has changed
  since is refused and the person keeps their words (`source.textedit.stale-keeps-your-words`).
- `reader.edit.typing-never-waits` [MISSING] (#5289) — what is typed shows at once. Saving a line
  redraws that page only, never the whole Reader, on a document of any length. A budget for the
  save is open question 6.

#### Comparing readers: the diff lens (#5900)

- `reader.compare.diff-lens` [MISSING] (#5900; the Reader half of `source.compare.*` in `segment-editor.md`, built after the
  engine answer `source.compare.readers-answer` and the Segments pane's Compare mode) the Reader has a **diff lens**: the
  lens menu's "Compare Passes" shows the page's passes (and runs) as readings of the same text: the person ticks two or
  more, the first ticked is the baseline, and each other pass is shown as a word-level diff against it (insertions and
  deletions marked in the annotation palette, never a new colour set). It is the existing "Where the Readers Disagree" lens
  (`source.disagree.lens`) given a chosen baseline instead of the medoid, and it reads the same engine answer
  (`GET /api/documents/{page_id}/compare-readers`), so the Reader and the Segments pane can never disagree about which
  words differ. Clicking a differing word lists its variants (`source.disagree.popover`) and offers the pick of that line from
  the reader that said it (`source.compare.pick`: `reading.choose`, the same audit and undo, a person only); the lens makes no
  edit of its own and a pass is never edited in it (`reader.edit.not-a-reading-is-read-only`). The lens is per pane (two
  Reader panes may hold different baselines: the pane-slot state remembers it) and is a lens, not a pane or window kind. With
  fewer than two passes it says so in one line. *Tests:* the baseline choice, the diff marks and the pick call in test, when built: `CompareLensTests`; the
  engine's answer is test, when built: `test_compare_readers_5900`.

### Where the code and the specs disagree

1. `source.textedit.an-edited-line-reads-from-itself` is tagged GAP (#5190) and is built and
   tested under #5224 (`61d332e63`). It should be retagged by whoever owns `segment-editor.md`.
2. `source.textedit.no-second-path` and `source.lineeditor.one-path` say no home has a writer of
   its own. The native page pane has one.
3. The source model calls a translation a reading. The engine stores it as an artifact and
   nothing creates a translation reading.
4. `line-editor.md` has the engine mark estimated words `geometry: estimated`. The one estimate
   the engine makes today is marked `cut: estimated`, and the app reads neither.
5. `ReaderLens.swift` says translation "does not exist" as a lens; it exists as a choice in the
   Page tab's representation menu.

### Test matrix

Tests follow the rulings. This is what would pin the design.

| Leg | This surface? | Pins | File |
|-----|---------------|------|------|
| Backend (pytest) | y | each word-edit kind (unchanged, removed, added, corrected, split, joined) gives the stated segments, shapes, marks and readings, from one action and undone by one undo | `fichero-server/tests/unit/api/test_reader_edit_keeps_word_boxes.py` |
| Backend (pytest) | y | a page with no line map takes a page-level reading; a translation edit is a `translation` reading that corrects the machine's and the view serves it | `fichero-server/tests/unit/api/test_reader_edits_any_reading.py` |
| Backend (pytest) | y | real files: a PAGE XML page with words, edited, exports words with the right marks | the formats harness |
| Pure rule (Swift) | y | the read-only reasons; which views are editable | `fichero/Tests/Unit/general/Views/Reader/…` |
| Availability (Swift) | y | the iOS bridge routes every edit message; the native page pane has no writer of its own | same, through the real coordinator |
| MCP | y | an agent's edit goes through the same actions (`source.lineeditor.agent-parity`) | `fichero-mcp/tests/test_mcp_generated.py` |
| CLI | n | | |
| Click-around (XCUITest, Mac) | y | type a word, see the box; ⌘Z, see it back | `fichero/Tests/UI/…` |
| iPhone (iOS) | y | the edit path on iPhone | `fichero-ui-ios` plan |
| iPad | y | the edit path on iPad | `fichero-ui-ipad` plan |
| Load (#4634) | y | one line saved on a long document redraws one page, within the budget | `fichero-server/tests/perf/…` |

### Documentation matrix

| Audience | Doc leg | This feature? | Lives in |
|----------|---------|---------------|----------|
| User | user manual + screenshot | y | the maintainer's manual: editing in the Reader |
| Contributor | developer docs | y | this spec; `segment-editor.md`; `line-editor.md` |
| AI / agent | MCP tool description | y | the descriptions of `representation.create`, `segment.split`, `segment.merge` |
| Scripter | CLI `--help` | n | |
| Reference | capability/endpoint reference | y | generated |

### Preview harness

`ReaderEditWordBoxesPreview`: one line drawn over a sample image with its words in each state
(measured, estimated, retired), before and after each of the six word edits, from fixture data.
It is the picture the manual uses.

### Accessibility identifiers

- `reader.page.<id>.text` — a page's editable text
- `reader.readOnlyReason` — the line that says why text cannot be edited
- `source.word.<id>` — a word on the image, with its state (measured, estimated, retired) in its
  accessibility value

### UX completeness

The Reader opens in a pane when a document is selected in the sidebar, and its lens is chosen in the pane head. A comparison column is empty where its reader has no reading of the line. While the display image is still loading, or its load failed, the pane shows the cached thumbnail and the capsule says "Showing thumbnail — original unavailable" with Retry (the error state). The acceptance is each behaviour's pinned test, named in its bullet.

| Control (a11y id) | Label | Tooltip/help text | Localized key | Verified by |
|---|---|---|---|---|
| `reader.readOnlyReason` | the reason itself | none | [MISSING] | [MISSING] |
| `source.word.<id>` | the word's text | Estimated position / Retired, when so | [MISSING] | [MISSING] |

### Open questions for the creative director

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation, which is what #5289 asks: a one-for-one replacement keeps the segment and its measured shape. **A corrected word: keep its box, or retire it?** The written default (2026-09-28) retires a
   word whose text changed at all. #5289 asks that correcting a word updates that word and keeps
   the box right. Recommended: a one-for-one replacement keeps the segment and its measured shape
   and gives the word a corrected reading; anything else (split, join, move, delete) follows the
   rules above.
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: the written default is kept. **A moved word.** The written default treats a word moved within its line as removed and
   added: the old box is retired and the new place is an estimate. Recommended: keep that.
3. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: a new reading that corrects the machine's. **A translation edit: a new reading, or overwrite the artifact?** Recommended: a new reading
   that corrects the machine's, so the machine's text and its provenance are kept. That means the
   Translation view reads readings as well as artifacts.
4. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: not in this spec. **Summaries and conversions.** A person's edit of a model's summary is a new text by the
   person. Should the Reader allow it, as a person's version beside the model's? Recommended: not
   in this spec.
5. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: a later spec. **Translation line by line.** A translation is one text for the page. Aligning it to lines, so
   a click in the translation shows the line on the image, is a larger piece of work
   (`representation.pair` exists for pairs). Recommended: a later spec.
6. **Answered** (design lead 2026-10-04, applying the spec's lean): Typing never waits, and a line saves and redraws within 300 ms on a 60-line page, measured before it is pinned. **The save budget.** Recommended: the typed text never waits, and a line's save returns and
   redraws its page within 300 ms on a page of 60 lines with word boxes. To be measured before
   it is pinned.
7. **Ruled** (manager 2026-11-30; the owner may change it): confirmed by the strict-project rule the question cites: the person's reading counts over the model's lines. **A page that gains lines later.** A page edited as one page-level reading and then segmented
   by a model: does the person's reading still count over the model's lines? By the strict-project
   rule it does. Confirm.
8. **iPhone.** Editing on a phone by line is possible; is it wanted, or is the phone read-only by
   design?
9. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: no lock. **Always editable, and accidents.** With no mode, a stray key edits a line. Recommended: no
   lock; ⌘Z, the kept earlier reading and the audit trail are the protection.

## Reader overlay frame identity

Highlights, region/word boxes, and OCR "readings" must draw over the **same pixels they were
measured on**. When they don't, they "end up in the wrong spot" (CD, 2026-09-16). This spec fixes
the identity rule that decides whether an overlay is still valid on a given rendition, and locks the
invariant with tests.

### Why the transform is NOT the problem

All three overlays already convert their normalized `[x,y,w,h]` through ONE shared mapping,
`BoundingBoxGeometry.viewRect(normalized:in:visible:)`, framed to the same
`PreviewImageGeometry` (`visible` window + `drawnFrame`). The pointer/click path maps in through the
same two rects, so "the click hits the box it covers" holds by construction. The 2026-09-03
unification (reviewed in a working note, since deleted) settled the transform;
the coordinate conventions were never the defect. **Do not add a second transform.**

### The rule: an overlay is valid only on a frame it was measured on

A normalized box is valid on a rendition **iff that rendition has not re-framed the pixels** since the
box was measured. The overlay frame-gate (`overlayFrameMatches`, one predicate for all three layers)
draws when the frames match and **skips** (blank) when they don't — it never re-projects. The gate is
only as correct as the answer to "did this rendition re-frame?" — carried by `hasOwnFrame`.

### Behaviors

- `frame.reframing-ops-gated` **[OK 2026-09-17]** — `DocumentRendition.frameChangingOps` lists EVERY
  engine op that moves pixels: `crop`, `auto_crop_border`, `rotate`, `straighten`, `flip_horizontal`,
  `flip_vertical`, `auto_deskew`. An edited page built from any of them computes `hasOwnFrame: true`,
  so node-frame overlays SKIP it rather than draw over re-framed pixels. (Flips + auto-crop were
  missing → the reported bug; a flip mirrors `x→1−x−w`, so edge words were maximally wrong while
  centred ones looked fine. `auto_deskew` was ALSO missing until 2026-09-17 — same class of bug, one
  op over: it rotates by a detected angle through the same dispatch branch as `rotate`/`straighten`,
  `media/image_ops.py:253-254`, produced by `workflows/tools/deskew_images.py`.) Pinned by
  `RenditionEditStatesTests.frameHonesty` + `.frameChangingOpsCoversEngineReframingSet`. Built: (#4714) the list is now inverted to `DocumentRendition.frameKeepingOps` (every op NOT in it re-frames), and `square` skips too; the coverage test is `.frameKeepingOpsExcludesEveryReframingOp`.
- `frame.same-frame-ops-draw` **[OK]** — enhance-family ops (`enhance`, `grayscale`, `denoise`,
  `remove_background`, `adaptive_binarize`, `sharpen`) keep the frame, so overlays keep drawing.
  Pinned: `RenditionEditStatesTests.frameHonesty`.
  Test file: `fichero/Tests/Unit/general/Services/RenditionEditStatesTests.swift`.
- `frame.engine-authoritative` **[GAP]** (#4681) — the client list is a hand-maintained MIRROR of the
  engine's op vocabulary (`api/routes/ingest/image_editing.py` for the op registry/validation,
  `media/image_ops.py` for the actual pixel dispatch — not `ingest/image_editing.py`, which doesn't
  exist at that path). It can fall behind again (that is exactly how `auto_deskew` went missing: it
  isn't even in `image_editing.py`'s `_OPERATION_MODELS`/`_PARAMETERLESS_OPERATIONS` validation set,
  only in `image_ops.py`'s dispatch and the workflow that appends it to a saved chain). Target: the
  engine stamps `frame_status` (`same`/`reframed`/`unknown`) on each rendition it produces (the
  interactive editor path does not today — only the importer manifest does), and the client reads
  that one field, deleting `frameChangingOps`.
- `frame.fail-closed` **[GAP]** (#4714) — an op the client does not recognize should count as
  `hasOwnFrame: true` (skip = blank) rather than `false` (draw), so a future engine op can never
  silently misplace overlays. Today the default is draw (false). Built: (#4714) the client lists the ops known to keep the frame (`DocumentRendition.frameKeepingOps`) and every other op counts as re-framing (tests `fichero/Tests/Unit/general/Services/RenditionEditStatesTests.swift::unknownOpFailsClosed`).
- `frame.pdf-marks-gated` **[GAP]** (#4715) — saved annotation MARKS on the PDF surface
  (`PDFPageWithToolbar.swift`) are not frame-gated (a numbered follow-up in the 2026-09-03
  review's own findings list, not a GitHub issue number). PDF OCR boxes themselves are
  handled (rotation + cropBox offset). Built: (#4715) `PDFPageWithToolbar.marksForDisplayedPage` runs the same `overlayFrameMatches` gate, so a mark measured on a rendition frame is skipped (tests `fichero/Tests/Unit/general/Views/Preview/AnnotationFrameIdentityTests.swift::testPDFSurfaceSkipsAMarkMeasuredOnAReframedRendition`).

### Test matrix

| Behavior | Test | State |
|---|---|---|
| reframing-ops-gated | `RenditionEditStatesTests.frameHonesty`, `.frameKeepingOpsExcludesEveryReframingOp` | ✅ |
| same-frame-ops-draw | `RenditionEditStatesTests.frameHonesty` | ✅ |
| transform is single & correct | `BoundingBoxGeometryTests`, `PreviewImageGeometryTests`, `PreviewPointerRoundTripTests`, `AnnotationFrameIdentityTests` | ✅ (pre-existing) |
| engine-authoritative | — | ❌ needs engine `frame_status` stamping |
| fail-closed | `RenditionEditStatesTests.unknownOpFailsClosed` | ✅ |
| pdf-marks-gated | `AnnotationFrameIdentityTests.testPDFSurfaceSkipsAMarkMeasuredOnAReframedRendition` | ✅ |

### Open questions

1. **Answered** (design lead 2026-10-04, applying the spec's lean): Yes, audit each one. Should `segment`, `remove_background`, `split` be audited as reframing? (Assumed same-frame today.)
2. **Answered** (design lead 2026-10-04, applying the spec's lean): It is stamped on the produced rendition rows and backfilled once at open. Where does the engine stamp `frame_status` — in `image_editing.py`'s produced rendition rows, and
   is it backfilled for existing edited libraries?
3. **Answered** (design lead 2026-10-04, applying the spec's lean): Check it on real edited libraries before inverting. Fail-closed default: does inverting to "unknown ⇒ skip" ever blank a legitimately-valid overlay?

### References

- The 2026-09-03 unification review (a working note, since deleted; its one finding no spec held, the check cycle
  deleting and recreating its mark, is in `docs/contributor_manual/design/carried-from-working-notes.md`)
- Fix: `fichero/fichero/Services/RenditionService+EditStates.swift` (`frameKeepingOps`)
- Gate: `fichero/fichero/Views/Preview/ImageViewer/ZoomableImagePreviewMac+Renditions.swift`
  (`overlayFrameMatches`)
- Transform: `fichero/fichero/Models/BoundingBoxGeometry.swift`, `Models/PreviewImageGeometry.swift`
