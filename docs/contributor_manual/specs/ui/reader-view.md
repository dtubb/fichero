# Reader View — Design Spec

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
- `reader.lens.round-trips-tab-and-representation` — **[OK]** `ReaderLens.lens(for:
  representation:)` is the exact inverse of `.tab`/`.representation` — restoring saved state
  or a menu-bar selection lands on the same row the pane head shows, and every knowledge lens
  names a DISTINCT `KGSurfaceTab` (no two lenses silently collapse onto one sub-mode). An
  unknown sub-mode falls back to `.entities` rather than crashing. Pinned (same file, suite
  `ReaderLensInventoryTests`): `ReaderLensInventoryTests.lensesDoNotCollide`,
  `ReaderLensInventoryTests.lensRoundTrips`,
  `ReaderLensInventoryTests.unknownRepresentationFallsBack`.
- `reader.head.is-the-one-lens-selector` — **[OK]** the Reader's own top-tab bar was retired
  (R3, 2026-08-23) in favor of the pane head's lens selector — the head and the menu bar read
  ONE published lens, not two independent pickers that could disagree. Pinned (same file,
  suite `PaneHeadWiringGuardTests`): `PaneHeadWiringGuardTests.tabBarRetired`,
  `PaneHeadWiringGuardTests.oneBindingRenderedTwice`.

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

## The Reader's readings menu (2027-01-01, #9543; DRAFT)

The Reader's head today has a Pass menu and, under View As, a Showing submenu; they list overlapping things under two
naming rules. They become one readings menu, grouped by run as the Showing submenu is, mounted in the Reader's head,
the Source pane's head and View As > Showing: `runs.list.one-readings-menu` and `runs.list.same-order-everywhere` in
`../source/readings-and-runs.md` (#9553). The lens label, a line's versions and the shown-reading label use the same
name and the date and time made (`runs.name.one-renderer-in-the-app`, #9546; `runs.name.dates-are-absolute`, #9545).

## The Reader's Graph lens: what it shows and why it is empty or broken (spec review, owner 2026-12-31; #9414)

Written from the code. Nothing here was run: the app was not launched and no failing response was captured, so
every "why" below is a read of the code path, marked **to confirm** until step 1 below shows the failing call.

### What the Graph lens is today

- `DocumentKGSurface.nativeTabContent` (`.graph`) mounts `KGGraphFindBar` over `ForceDirectedGraphView(entities:
  documentEntities, selectedEntityId: selectedEntityBinding)`.
- `documentEntities` is `EntityStore.entitiesByDocumentId[documentId]`, filled by `EntityStore.loadEntities(forDocument:)`
  → `EntityService.listInspectorEntitiesForDocument` → the document inspector route (`GET /api/documents/{id}/inspector`).
- `ForceDirectedGraphView.load()` picks ONE focus: the bound `selectedEntityId`, else `GraphKind.firstFocus` (the most
  corroborated person, else the most corroborated name of a shown kind; events and keywords are off by default). It then
  calls `EntityService.fetchNeighborhood(entityId:hops:limit: 30, rank: "edge_weight")` → `GET
  /api/kg/graph/neighborhood/{entity_id}` (`neighborhood_impl`, `fichero-server/src/fichero_server/api/routes/kg/graph.py`) and `GraphSimulation.rebuild`
  draws the focus plus at most 24 neighbours and 80 edges.
- It draws one focus and its neighbours, not "the document's graph", and it shows no page, claim text, quote or confidence.

### Why it is empty or broken (read from the code; each to confirm with a failing call)

1. **The data is the library's, not the document's.** `neighborhood_impl` walks `kg_mentions` over the whole library
   (`db.claim_ids_mentioning`); no route argument names a document. A document's most corroborated person may be a name
   whose neighbours all sit in other documents, so the lens shows something unrelated to the page, or one lone node.
   Nothing filters edges to `source_document_id == this document`.
2. **A lone name draws "No graph data".** Edges exist only where a statement names two entities, or its object resolves
   to a name (`neighborhood_impl` edges 1 and 2). An object that is not a name becomes a `literal:` edge, and
   `GraphSimulation.buildNodes` drops those (#6772). A document of single-subject statements therefore gives one node,
   no edges, and the empty-state text "Entities need shared claims to form edges".
3. **Nothing to focus.** `firstFocus` returns nil when the document has no person and no entity of a shown kind (the kinds
   default leaves out events and keywords); `load()` then empties the graph without saying the kinds are why. The same
   happens while `documentEntities` is still empty, and `selectedEntityBinding`'s setter ignores a nil selection, so a
   focus cannot be cleared.
4. **Which service answers.** `entityService` falls back to `LibraryManager.shared.globalLibrary` when the environment
   injects none; a Reader tab that misses the injection asks the Global library for an entity it never held and gets
   404 ("Unexpected response from the server (status 404)", the 2026-09-04 defect, same family as #4461). **To confirm:**
   that the Reader host injects `EntityService` today.
5. **Failure is shown as one line.** `loadError` is a single caption; a 403 (page the caller may not read), a 404 and a
   timeout all look alike, and `isLoading` hides the previous graph.
6. **The page is not in the picture.** The graph is not told the current page; a document's graph cannot be narrowed to
   the page being read, and an entity node cannot open its claims (an edge tap opens the claim's source page, a node tap
   only refocuses).

The first step below settles which of 1 to 4 is the failing path before anything is changed.

### What the lens should show (behaviours)

- `reader.graph.shows-this-documents-names` — **[PARTIAL]** (#9414) app. The Graph lens of a document draws names that have a
  statement resting on that document, joined by the statements on it; a name that appears only in other documents is not
  drawn. With the current page on, only the names and statements on that page. *Built 2026-12-31 (#9414, step 2, Swift uncompiled):* the lens gives `GraphSimulation.rebuild` the Reader's document id and draws only the statements resting on it and the names they reach; the page scope and the engine-side filter are steps 3 and 4. *Tests:* `ReaderGraphRenderTests` (a two-document fixture: each document's lens draws only its own names and edges); `ReaderGraphScopeTests` (to write, step 4: the page).
- `reader.graph.opens-on-a-name-that-has-edges` — **[GAP]** (#9414) app. With nothing chosen the lens opens on the name
  of the document with the most joined statements, not the most corroborated person. *Tests:* `ReaderGraphFocusTests` (to
  write: a document whose top person has no edge opens on the best-joined name).
- `reader.graph.says-why-it-is-empty` — **[GAP]** (#9414) app. An empty lens says which of these it is: no names on this
  document, names but no statement joining two of them, or the kinds control hides them (with a button to show all kinds).
  A failed load says which call failed and offers Retry. *Tests:* `ReaderGraphEmptyStateTests` (to write: each of the
  three cases and a 404 give their own text).
- `reader.graph.name-opens-its-statements` — **[GAP]** (#9414) app. Choosing a name lists its statements on this document,
  each with its quote and page; choosing one opens that page in the Reader. *Tests:* `ReaderGraphNodeStatementsTests`
  (to write; reuses `ClaimSourceNavigationState`).
- `reader.graph.scope-route` — **[GAP]** (#9414) engine. The engine answers a document-scoped neighbourhood (the
  existing route gains an optional `document_id`, and `page`), one bounded walk, readable only where the caller may read
  the document. *Tests:* `test_routes_kg_graph.py::test_neighborhood_scoped_to_one_document` (to write, through the route).
- `reader.graph.renders-for-a-fixture` — **[PARTIAL]** (#9414) app. A test builds the Reader's Graph lens for a fixture
  project through the real route and sees nodes and edges drawn. *Built 2026-12-31 (step 2):* the two-document fixture through the simulation, not yet through the route. *Tests:* `ReaderGraphRenderTests`.

The project-level graph (filters by kind, source and confidence; expand on demand; thousands of nodes) is the same
view with a wider scope, and is built on these same routes; it is a separate step list once the Reader lens works.

### Steps (each with its test, smallest first)

1. **Find the failing call.** Rebuild the test app from `main`, open a document of a fixture project with claims, open
   the Graph lens, and record which of causes 1 to 4 holds and the response (status, body). Test: a recorded engine
   test of `neighborhood_impl` on the fixture asserting the edges the lens needs exist (red if cause 2). No fix yet.
2. **Render test on a fixture (built 2026-12-31).** `ReaderGraphRenderTests`: the lens over a two-document fixture draws the expected
   nodes and edges; it fails today for the cause step 1 found.
3. **Engine: document scope.** Add `document_id` (and `page`) to the neighbourhood route; filter `hop_claims` by
   `source_document_id` and page label; regenerate the OpenAPI and client files with the official tool. Test through the route.
4. **App: pass the document.** `fetchNeighborhood` takes the document; `ForceDirectedGraphView` receives the document id
   and page from `DocumentKGSurface`. Test: `ReaderGraphScopeTests`.
5. **Focus.** Open on the best-joined name; let a nil selection clear the focus. Test: `ReaderGraphFocusTests`.
6. **Empty and failed states.** Test: `ReaderGraphEmptyStateTests`.
7. **A name opens its statements** with quote and page; a statement opens its page. Test: `ReaderGraphNodeStatementsTests`.
8. **Verify-close #4605** against this section: the same lens, now drawn from the document's own statements.

## Future (ideas, not scheduled)
- (#973) Book-native page numbers and chapter markers for book-shaped sources; backend detection feature, no current spec owner
- (#1493) Chapter jump-list atop Content tab from BookStructureNode; design-gated on thinking-layer #1488
- (#2418) Investigation of iOS/iPad text-editor parity with the Mac RTF editor; capability confirmed missing, not scheduled; Future of reader-view

- `reader.content.flowing-text-in-reading-order` — **[GAP]** (#9386, #9098; owner 2026-12-31) app. For a page of a born-digital PDF the Reader's content shows the article as flowing text in reading order, not one word or line per row: paragraphs, headings, footnotes marked and columns joined, from the words and region types of `importer.pdf.text-layer-as-words-with-boxes` and `importer.pdf.structure-from-layout`; Copy keeps the paragraphs. *Tests:* `ReaderFlowingTextTests` (to write: a two-column article shows its paragraphs in order, one column after the other, a footnote marked; Copy gives the paragraph breaks).
- `reader.content.selection-and-page-agree` — **[GAP]** (#9386; owner 2026-12-31) app. Selecting text in the Reader highlights the same words on the page image and selecting on the page selects them in the Reader; a search hit or a citation jumps to its word boxes. *Tests:* `ReaderFlowingTextTests` (to write: a selection round-trip gives the same word span both ways; a hit scrolls to and marks its boxes).

## Decisions

- 2026-12-31 owner (#9386): an article from a born-digital PDF is shown as flowing text tied to the page's words (Source model Stage 14).
- 2026-12-21 manager (#8316): Views work with proposed target: direction per line, a wrong-script flag, the ground-truth pass shown first, a warning for uncovered lines; a view harness (a walk, screenshots, engine-side checks, nightly); direction right on every line of the 8-script set, 0 engine-side check failures. (moved from the master plan of 2026-11-28, §0.5 (#8316), #8514)
- undated: Decision with no spec home or a partial one: Reader view: seven answered questions, among them the Reader's transcript is read-only, no split inside one pane, a windowed transcript for very large folders (deleted 2026-07-14 audit and design, 3dbab6748b). Phase 2. (moved from the master plan of 2026-11-28, §15.1 row 5, #8514)
