# Panes & Workspaces — Design Spec

> Milestone: panes-workspaces
> Manual: TBD — a "Workspaces" section for Part I (Getting Started): what a workspace is, the
> five built-ins and their ⌘⌥1–5 shortcuts, how to split/close/resize a pane, and how the
> pane head's left icon changes what a pane shows.

> Design-led (Testing Constitution). The Fichero creative director owns this intent;
> tests enforce it; code makes them pass. One line per behavior, each to be cited by its
> pinning test. **Status: DRAFT (most behaviors are [GAP]) — but the DESIGN DIRECTION is
> RATIFIED 2026-09-13 (see Design decisions). Grounded in a read-only code map + Findings
> F1–F7. Fix sequence: F5 reset [done] → F3 pin [done] → F6 plan==render [next] → then pane-list
> generalization (F7), legacy renderer retired, entities/claims unified.**
> Tags: **[OK]** today · **[BROKEN]** regression, code contradicts the line · **[GAP]**
> intended, never built.
>
> **The finding in one line:** the workspace is a half-finished migration to a pane-list
> model — the reliability fix is to *finish it* (one renderer, one vocabulary, a real pane
> list, per-instance pane state), not to patch symptoms. See F1–F7.
>
> **Changelog 2026-09-16 (dfa937946, CD live-testing pass).** The always-a-`PaneList` step landed:
> `activePaneList` now **SEEDS to Read**, so the F7 `PaneList` path is *always* the render path and the
> legacy visibility-Bool fallback no longer renders. This closes the two-libraries / close-both /
> split-both cluster at the root (they were the legacy path showing through a nil-defaulted `@State`).
> Also shipped: the built-in set is now **five** (Read · Browse · Transcribe · Transcribe·Tall ·
> Compare; ⌘⌥1–5 — Catalogue + Claims dropped, no separate Default Layout); the layout-recursion
> crash is fixed (`WorkspaceSplitStack` GeometryReader + clamp + single per-child frame); the
> Transcribe/Compare library strip is pinned to 72pt (`PaneConfig.paneExtent`); split-then-close-both
> is fixed (PaneHead close-ladder reorder); the kind-switcher is wired on the applied path
> (`PaneList.changingLeafKind` + `\.paneKindSwitcher`); `\.isSolePane` collapses a lone pane's head
> close; pane heads are consistent liquid-glass (`PaneFilterBar.showsSeparator` default off, ChatView
> Divider removed); and the loupe now requires Option to be the *sole* modifier (so ⌘⌥1 no longer
> summons it). Pinned by `BuiltInWorkspaceLayoutTests`, `MenuShortcutUniquenessTests`,
> `PaneInstanceIndependenceTests`. The spec Status stays DRAFT.
>
> **Changelog 2026-09-18 (#4685/#4686/#4687 completion + adversarial-review fixes).** The
> "one renderer, not yet one model" gap the 2026-09-17 residue note tracked is CLOSED: there is now
> exactly one pane-visibility model, one persistence funnel, and the dead widescreen-era code around
> both is deleted, not left dormant.
> - **`activePaneList` is the ONLY source of pane visibility.** The three legacy `@SceneStorage`
>   Bools (`showDocumentGrid`/`showDocumentCanvas`/`showReadingPane`) are DELETED from
>   `ContentView.swift`; `paneVisibility` (`PaneVisibility.swift`) is now a pure derivation of
>   `activePaneList.kinds` — there is no separate storage that could disagree with what's on
>   screen. Every site that used to read a Bool directly (toolbar lit-state, `cyclePaneFocus`,
>   `paneAwareDetailMinWidth`, `currentPaneVisibilityPlan`) now asks `paneVisibility`/
>   `activePaneList`. See `panes.visibility.derived-from-list` below.
> - **One funnel, `paneListDidChange()`, both syncs and persists.** Every writer of
>   `activePaneList` (`setPaneVisible`, `applyWorkspaceLayout`, a saved-workspace apply,
>   `splitFocusedLeaf`, pane-head close/kind-switch) ends by calling this ONE function
>   (`PaneVisibility.swift`), which remembers the applied composition in
>   `WorkspaceLayoutDefaults` (`rememberPaneList`) for the next launch. The seed
>   (`ContentView.activePaneList`'s default) restores it —
>   `WorkspaceLayoutDefaults.rememberedPaneList() ?? BuiltInWorkspaceLayout.read.panes` — falling
>   back to Read when nothing was ever remembered. See `workspaces.persist-applied-list` below.
> - **Saved workspaces carry the real composition.** `WindowLayoutSnapshot.paneList: PaneList?`
>   is the field that was missing (§"Existing machinery"'s "model split" debt, closed): capture =
>   `activePaneList`, apply = assign it. An old snapshot without the field decodes with
>   `paneList == nil` and applies as the Read default (logged, not crashed); a PRESENT but
>   malformed value ALSO degrades to `nil` rather than throwing out of decode and voiding the
>   whole saved-workspace catalog (the SF10 adversarial-review finding). See
>   `panes.workspace.save`/`panes.workspace.reopen` below.
> - **Built-in layouts have STABLE leaf ids.** `BuiltInWorkspaceLayout.panes` used to call the
>   plain `.leaf`/`.split` factories (`PaneList.swift`), which mint a fresh random `UUID()` on
>   EVERY access — so re-deriving the same built-in (navigating Read → Browse → Read, or a
>   relaunch re-seeding against it) silently lost a dragged divider's stored width and orphaned
>   `@SceneStorage` keys, because `WorkspaceSplitStack`/`PaneSpec` key that per-instance state off
>   a leaf's id (the SF6 finding). Fixed at the source with `PaneNode.stableLeaf`/`.stableSplit` +
>   `UUID(stableName:)` (deterministic, MD5-based) — every built-in composition now uses these,
>   named `"\(rawValue).<role>"`. Runtime mutations (`toggling`, `splittingLeaf`'s duplicate,
>   `settingVisible`'s appended leaf) are UNCHANGED — they still mint fresh random ids, or two
>   toggled-on panes of the same kind would collide instead of coexisting. See
>   `panes.builtin.stable-ids` below.
> - **A proportional split stays proportional until a real drag.** `WorkspaceSplitStack`'s
>   `.fraction` sizing used to convert to absolute points on first appear and write that into
>   `@SceneStorage` (SF3 finding) — so a 0.4-fraction column seeded once at a 1000pt window stayed
>   pinned to 400pt forever, even after the window (or the whole Mac) moved to a very different
>   size. The eager seed is deleted; the divider's binding is now a computed one whose getter is
>   the freshly-resolved display value and whose setter (the only thing that writes stored state)
>   fires exclusively from an actual drag. See `panes.split.fraction-not-seeded` below.
> - **Menu Split routes through the model.** `SplitCommandRouting` (the dead `"<slot>-<kind>"`
>   key space the applied renderer never matched, #4685) is DELETED. The toolbar Workspaces menu's
>   Split Right/Below and the menu-bar Workspaces submenu's twin now resolve the focused KIND
>   (`focusedPane ?? paneFocusHint`) to `activePaneList.leafIDs(of: kind).first` and mutate via
>   `activePaneList.splittingLeaf(id, axis:)` — symmetric with how close already worked via
>   `removingLeaf`. **Known limitation, not yet fixed:** with two same-kind panes (Compare) this
>   always resolves to the FIRST leaf of that kind, not necessarily the instance under the
>   pointer — full per-instance precision is still the deferred "increment 4" this spec's
>   Migration order names. Every built-in today has at most one leaf per kind, so it's exact for
>   all of them. See `panes.split.focused-only` below (updated).
> - **Deleted, confirmed callerless before removal:** `widescreenPaneSpecs` (PaneSpec.swift),
>   `PaneList.fromVisibility` (its only caller was `widescreenPaneSpecs`), the `paneKindOverrides`
>   WRITE side (`captureLayoutSnapshot`/`applyLayoutSnapshot` — the live `ContentView.
>   paneKindOverrides` dict has had zero readers since `SplitCommandRouting` went; the
>   `WindowLayoutSnapshot` field itself stays, decode-only, so an old snapshot with the key still
>   decodes), `SplitCommandRouting`, `WindowLayoutPreset` and `WindowLayoutCommands.applyPreset`
>   (a second built-in-arrangement system parallel to `BuiltInWorkspaceLayout`, the exact
>   `workspaces.one-system` violation below). Pinned by `WorkspaceSystemBoundaryTests.
>   testAppliedWorkspaceSplitIsWiredThroughThePaneListModel` (un-skipped — it now finds a real
>   caller of `splittingLeaf(`), `WorkspaceLayoutDefaultsTests.
>   testEveryActivePaneListWriterCallsTheOneFunnel` (a source guardrail: every known
>   `activePaneList` mutation site is followed by `paneListDidChange()`), `WindowWorkspaceTests`
>   (paneList round-trip, malformed-decode leniency, dead-field cleanup),
>   `BuiltInWorkspaceLayoutTests` (stable-id stability/uniqueness, `splittingLeaf`/`removingLeaf`
>   still mint/preserve ids correctly), `WorkspaceSplitStackSeedingTests` (fraction re-resolves
>   proportionally, not seeded).
>
> This is an AREA spec for how a window is *composed* — the pane system that hosts every
> view mode (source/preview, transcription/words, entities, claims, graph/canvas,
> inspector). It sits above the per-mode specs (`kg-tables`, `kg-entity-inspector`,
> `segment-representations`) and owns the cross-pane concerns: split, per-pane
> configuration, synchronized magnification, and saving a composition as a workspace.

## Intent (the design)

A window is a composition of **panes**, not a fixed source/detail pair. Each pane holds one
view of the library — the page image, its transcribed words, the entities, the claims, a
graph/canvas of related things, or an inspector — and each pane is **independently
configurable**: its own view mode, its own zoom, its own magnifier state. Panes compose
freely: three panes side by side, with the image shown in one and hidden in another; a
source pane beside an entity pane beside a claims pane; or two source/preview panes for
comparison. A composition can be **saved as a workspace** and reopened.

The reading surface is built for close looking. A page's original image sits in one pane;
its transcribed **words** sit in another and, on request, **expand to fill their bounding
box** so the text occupies the same geometry as the ink. A **magnifier** (a zoom bar along
the bottom of a pane) can **follow the mouse**, and magnification can be **synchronized
across panes** so moving the loupe over the original moves it over the words too — or
decoupled, one pane's magnifier open while another's is closed.

Entities and claims are not two bespoke screens; they are **two views in the one pane
system**, sharing its selection grammar, split behavior, and workspace persistence. From an
entity you can reach every source page it appears on; from a claim you can reach its
sources. Selecting related things across panes composes a working set — related entities in
a graph pane, their source pages in a preview pane, an inspector on the right — that is
itself saveable.

## Current architecture (grounded, 2026-09-13) — a half-finished migration

The workspace unreliability is not a pile of small bugs; it is **one migration left
half-done**. A code map (every claim cited in Findings below) shows:

- **Two renderers for the centre.** A newer **pane-list** model (`PaneSpec` list →
  `widescreenPaneRow`, each slot wrapped in its own `SplittablePane`) runs only in
  `LayoutMode.widescreen` (the default). `.standard`/`.none` fall to an **older
  hand-branched** renderer (`centerContentRouting` with `PlatformVSplitView`). Any
  behavior can diverge by layout mode. (F1)
- **Three vocabularies for the same panes.** `PaneVisibility`/`WorkspaceLayoutDefaults`
  say `grid/canvas/reading`; `PaneSpec.Kind` says `library/preview/reading/chat`;
  `WindowLayoutSnapshot` says `showLibraryPane/…`. An invariant can't be stated once. (F2)
- **Pin state lives at two different scopes.** The Reader keeps pin *inside*
  `ReadingPaneView` (per split instance — correct); Preview and Library keep pin *on
  `ContentView`*, above the split, so both split halves share one pin. Same-looking
  control, opposite behavior. Entities/Claims have no pin at all. (F3)
- **Zoom is already per-instance** (`webZoom` per `ReadingPaneView`, `PDFZoomController`
  per `PDFPageWithToolbar`) — no shared/global store exists. The "split shares one zoom"
  report is **not explained by the code**; it needs a live repro before any fix. (F4)
- **Claims don't reset on library change.** Entities read a per-library `EntityStore` from
  the environment; Claims cache a `LibraryClaimsModel` that captures the service once and
  reload on `.task(id: folderId)` — keyed to folder, never library — so the library-wide
  Claims row (`folderId == nil` on both sides of a switch) never refires. (F5)
- **Preview "isn't always there."** `PaneContentPlan` claims preview content for
  `.chat/.comparison/.workflow/…`, but `previewView` renders only for `.library` ("the
  remaining #4525 step"); plan and implementation disagree. Plus `.none` mode and the
  width-collapse order shed the preview. (F6)
- **The pane model is fixed-slots, not a list.** `WidescreenPanePlan` is four `Bool`s and
  `PaneSpec.Kind` a fixed 4-case enum, so it **cannot represent two of a kind** — three
  previews side-by-side (original · words · reader) is impossible today; the only "second
  preview" trades the Reader slot away via `paneKindOverrides`. (F7)

### The design: converge on one pane model

The north star is a single model, reached by finishing the migration — not a rewrite:

1. **One renderer.** The pane-list path is canonical; retire `centerContentRouting`. Every
   layout mode composes the same `PaneSpec` list (a `.none`/`.standard` mode is just a
   different *list*, not a different renderer).
2. **One vocabulary.** Collapse `grid/canvas/reading` and `showLibraryPane/…` onto
   `PaneSpec.Kind`; the visibility/persistence layers speak that one language.
3. **A pane LIST, not four Bools.** Replace `WidescreenPanePlan`'s booleans with an ordered
   list of pane entries (kind + content binding), so a window can hold **N panes including
   several of the same kind with different content** — the enabler for "three previews:
   original · words · reader," and for arbitrary compositions the reader saves as a
   workspace. Split (2×2 per slot) stays, but is no longer the *only* way to get a second
   pane of a kind.
4. **Per-instance pane state for every kind.** Pin (and any future per-pane setting) lives
   *inside* the pane instance like the Reader already does, so split halves are independent
   for Preview and Library too, and Entities/Claims gain a consistent pin.
5. **Entities and Claims are one view system.** Same data-lifecycle (per-library store, or
   both keyed on library id), same selection grammar, same reset-on-library-change, same
   pin — differing only in row content and open-target.
6. **Plan == render.** A pane the plan says has content must actually render it, or the plan
   must not claim it (close the #4525 gap).

## North star (CD, 2026-09-13): RELIABILITY over any specific layout

The overriding goal is a pane system that is **reliable and works**, so the CD can
**experiment with various layouts** — not one hard-coded arrangement. Every finding below
is a reliability defect (a pane vanishes, a toggle disappears, a split produces a state you
didn't ask for, a view "takes over"). Fixing these — one composition path, consistent
toggles, predictable split, panes that never silently drop — matters MORE than delivering
the Mail default. The Mail layout is just one composition the reliable system can express.

## CD runtime review 2026-09-13 (design-lead testing) — findings from a live build

Findings from the creative director running the chat-in-sidebar build. Chat-in-sidebar
itself works (committed c4a22c2b5). The rest are the workspace/pane defects to pin+fix.

- `panes.chat.toggle-in-sidebar-top` — **[OK]** (#4970) (→ #4705 increment 6; the side is superseded by
  #5292, `panes.sidebar.title-bar-holds-sidebar-chat-and-add`: Chat sits to the RIGHT) the chat show/hide toggle
  should sit at the TOP of the sidebar, beside the sidebar (panel) button — not the
  sparkles button in the main toolbar.
  *Built under `shell.toolbar.ipad-matches-the-mac` and `panes.toolbar.sidebar-pair-once`:* the Chat button is one of
  the Sidebar/Chat pair, drawn in the sidebar column's own bar while the column is up (`SidebarPairHome`,
  `ContentView+SidebarButtons.swift`); the window toolbar has no Chat button except on an iPhone. *Test:*
  `fichero/fichero-core/Tests/FicheroCoreTests/SidebarColumnStateTests.swift::pairInSidebarWhileShown`,
  `::macDeclaresPairOnlyInItsHome`.
- `panes.sidebar-button.in-sidebar-section` — **[OK]** (#4735) the sidebar toggle button belongs IN
  the sidebar's own top-left section (Xcode-style), not floating in the main window toolbar's
  left group.
  *Built under `panes.toolbar.sidebar-pair-once`:* the sidebar button is declared in the sidebar column's own toolbar
  section while the column is up (`SidebarPairHome.declaredInColumn`, `ContentView.sidebarToolbarContent`). *Test:*
  `fichero/fichero-core/Tests/FicheroCoreTests/SidebarColumnStateTests.swift::macDeclaresPairOnlyInItsHome`,
  `::pairInSidebarWhileShown`.
- `panes.split.asymmetric` — **[OK]** (#4669, #4737) splitting a preview vertically then horizontally
  makes a **2×2 grid of 4**; the CD wants asymmetric nesting ("2 over 1" — two panes on top,
  one below). The current split caps at a symmetric 2×2 (`SplittablePane.swift:156-166`) and
  every sub-pane renders the same content. Needs nested/asymmetric split (part of F7).
  *Built since:* a split made from the menus is stored in the pane list (`PaneList.splittingLeaf`), which nests a
  split inside one half of a split in either direction and leaves the other half as it was, so two panes over one is a
  list the model holds. *Test:*
  `fichero/Tests/Unit/general/Models/PaneListIdentityTests.swift::splittingAnAlreadySplitPairLeavesTheOtherHalfUntouched`.
- `panes.minimap-secondary-pane` — **[GAP]** (#1932) a secondary split pane can act as a MINIMAP
  of the primary — a zoomed-out overview, especially for the WebKit/KG view. The split/side-by-
  side half of this request is substantially covered already (`panes.split.asymmetric`,
  `panes.split.independent-mode-per-pane`, `panes.compose-three-plus`) — the minimap-specific
  rendering mode is the part none of those name.
- `panes.library.horizontal-and-entities-parity` — **[OK]** (fixed a7d349724) the Entities view
  no longer "takes over" — entity/claim/folder library selections all keep the same panes. Was:
  `showsPreviewPane` special-cased only entities→false (full-width takeover) while Claims kept
  the two-pane layout, violating the stable-panes policy. Fix: pure `showsPreviewPane(viewMode:
  layoutMode:)` with no selection input → parity structural. Pinned: `ShowsPreviewPanePolicyTests`.
  (Any remaining left-alignment detail is a follow-up once the takeover is gone.)
- `panes.toolbar.toggles-consistent` — **[OK]** (fixed d4ab628fb) the pane toggles + Workspaces
  menu no longer vanish for KG collections. Was: both gated on `supportsReadingWorkspace`
  (`.library && !isKGLibrarySelection`), so Entities/Claims hid every toggle AND the recovery
  menu. Fix: pure `showsPaneToggles(sidebarMode:compactFlow:)` (drops isKG) + `showsWorkspacesMenu`
  (compact-only); Workspaces menu moved to its own un-gated conditional. Pinned:
  `ToolbarTogglePolicyTests`. **Rewritten for #6730 (owner 2026-11-19):** the toolbar has no Hide
  Items, Hide Source or Hide Reader buttons. The Workspaces menu's first section and View ▸ Panes list
  Items, Source, Reader and the Inspector as checked toggles (`PaneMenuEntry`); a check follows the
  pane's visibility both ways and toggling changes the current workspace; the shortcuts stay. The
  Workspaces menu has no Toolbar Buttons submenu, and `ToolbarVisibilityPlan` is deleted (a saved
  snapshot's old `toolbar` key is ignored on decode). Only an iPhone keeps a Chat button in the bar.
  *Test:* `fichero/Tests/Unit/general/Views/Shell/ToolbarGroupingTests.swift::toolbarHasNoPaneToggles`, `::workspacesMenuChecksFollowVisibility`,
  `::viewMenuChecksPanes`, `WorkspacesMenuNoSecondDefinitionGuardrailTests.noToolbarButtonsSubmenu`,
  `WindowWorkspaceTests`. View ▸ Customize Toolbar: every Mac window `.toolbar` site is
  `.toolbar(id: ContentToolbarID.customizableToolbar)` and every builder it calls returns
  `CustomizableToolbarContent` on macOS. *Test:*
  `fichero/Tests/Unit/general/Views/Shell/CustomizableToolbarTests.swift::aliasIsCustomizableOnMac`.
  No test proves that the sites use `toolbar(id:)`.
- `shell.search.always-visible-with-scope` — **[OK]** (#6729; owner 2026-11-19) search is one field
  in the toolbar; its magnifier menu has a **Search Scope** section with a check on the current scope,
  and the placeholder names it ("Search this page", "Search this document", "Search this folder", "Search this
  project", "Search everywhere"). **Built (manager ruling 2026-11-20):** the menu offers This Page, This Document,
  This Folder, This Project and Everywhere; a node scope appears only when the window has that node (the page read,
  its document, the browsed folder), and the engine call carries that node's id as `folder_id` (the engine expands
  it to the node and everything under it). This Project sends no filter. Everywhere currently sends the same call as
  This Project: the window searches one library, and a search across libraries does not exist yet. *Test:*
  `fichero/Tests/Unit/general/Views/Library/SearchScopeTests.swift`,
  `fichero/Tests/Unit/general/Views/Shell/OneToolbarSearchItemTests.swift::menuHoldsWhatTheSecondButtonOffered`.
  The right inspector's minimum width keeps the field whole (f0d4698eb8). *Test:*
  `InspectorPaneWidthTests.swift::testTheInspectorMinimumKeepsTheSearchFieldWhole`.
  *Left, now `shell.search.field-stays-visible-ui-test`:* a UI test that the field stays visible and focusable (⌘F) with the inspector narrow or closed.
- `shell.search.field-stays-visible-ui-test` — **[GAP]** (#6729; app) split from
  `shell.search.always-visible-with-scope` (manager 2026-11-27 retag); what that line left: a UI test that the field
  stays visible and focusable (⌘F) with the inspector narrow or closed; Everywhere searching across libraries (it
  sends the same call as This Project today). Not built.
- `panes.claim.source-is-document` — **[OK]** (fixed b7be99143) the Claims Source column shows
  the document NAME (resolved over ALL loaded docs, not just the folder scope — the id-fallback
  bug), is **draggable** (shared `LibraryItemDrag` payload), and **clicks through** to the source
  (the existing `ClaimSourceRequest.request(for:)` cursor entity statements use). Pinned:
  `ClaimSourceLabelTests`. Was: the drag payload is carried by the ROW since #6538, so a click on the Source cell still selects the claim (`fichero/Tests/Unit/general/Views/Library/LibraryOutlineRowDragTests.swift`).

### Legacy milestone fold — toolbar and shared chrome (#125 UX - Toolbars & Mini Toolbars,
### #251 Surface Chrome - Shared Components; both milestones had no spec of their own)

The window toolbar (pane toggles, the breadcrumb/principal lozenge, the status island, the
Workspaces menu icon) and the shared pane-head/footer chrome (`MiniToolbar`, `PaneFilterBar`)
are already this spec's surface — folding the two legacy toolbar milestones in here rather than
starting a new one.

- `panes.filter-bar.shares-minitoolbar-height` — **[PARTIAL]** (implemented and tested;
  #3370 still open pending close) every mini-toolbar-like pane
  strip — the sidebar bottom toolbar, the document-inspector annotation filter strip, the
  reader/library/preview mini-toolbars — shares ONE height and Liquid-Glass-compatible chrome
  across macOS/iPad/iOS, instead of `PaneFilterBar` hard-coding its own 24pt. Verified at HEAD:
  `PaneFilterBar.height` (`Views/Components/PaneFilterBar.swift:32`) reads
  `MiniToolbar<EmptyView, EmptyView>.standardHeight` directly — there is no separate constant
  left to drift — and both surfaces the issue named, `SidebarBottomToolbar.swift` and
  `DocumentInspectorAnnotationsTab.swift`, both build on `PaneFilterBar`. Pinned:
  `MiniToolbarMetricPolicyTests.testPaneFilterBarUsesMiniToolbarHeight`.
- `panes.status-island.separates-connection-and-activity` — **[PARTIAL]** (#4536, #2450 —
  redirected from the legacy "Settings - Models & Providers" milestone while folding
  `ai-settings.md`'s pass 2, the same "Xcode-style activity status widget" ask) the status
  island should present backend connection, remote connections, WHO else is connected as a
  user, and activity as four SEPARATE indications, not one folded glyph+spinner. Verified at
  HEAD: two of the four already split out as their own toolbar items —
  `EngineStatusToolbarItem` and `ActivityStatusToolbarItem` — each with its own Liquid Glass
  section and popover, leaving `StatusIslandToolbarItem` for the message/selection line only
  (`StatusIslandToolbarItem.swift:1-13`, its own doc comment records the 2026-08-23 split).
  Placement (#7090): the engine item stays in the centre; the Activity item is its own toolbar
  item beside the engine status button, in the same group with no spacer between, and Search stands alone
  (#8343, owner 2026-12-21; it was at the far right beside the Inspector toggle). One click opens its popover; a second click or Esc closes it, and never two copies are up. It has no saved layout entry, so a saved toolbar layout takes its
  declared place. Pinned: `ToolbarGroupingTests`, `StatusIslandToolbarTests.engineAndActivityAreSeparateItems`.
  Still missing: a distinct "remote connections" indicator and a "who else is connected"
  indicator — multi-user/agent-session presence has no toolbar surface yet.
- `panes.status-island.message-budget` — **[PARTIAL]** (implemented and tested; #4366 still
  open pending close) every island message reads
  completely at the island's real width; no message the app authors truncates mid-word. The one
  exception is a name: the selected item's and the open folder's names are cut in the middle,
  keeping their start and their end (the page number, `_001`), because the end is what tells
  pages apart (#6743). Verified
  at HEAD: `StatusIslandMessage.budget`/`.declaredMaxWidth`, `.authoredMessages` (the
  app-authored strings held to budget by test), and `.shortForm(_:)` (a named, tested seam
  that cuts every island line in the middle, never a silent SwiftUI clip) all
  exist (`StatusIslandToolbarItem.swift:159-219`). Pinned:
  `StatusIslandMessageBudgetTests`, the middle cut by
  `StatusIslandMessageBudgetTests::aLongItemNameKeepsItsEnd`.
- `panes.status-island.errors-are-short-and-typed` — **[PARTIAL]** (#4269) the content area
  never shows raw error text (NSError descriptions, domains, codes, URLs); the island shows a
  short human sentence, and clicking it reveals the full technical text plus a one-click
  "Report to GitHub." Verified at HEAD: `StatusIslandMessage.resolve` already routes every
  engine/import failure through `shortForm(_:)` before it reaches the island
  (`StatusIslandToolbarItem.swift:244-266`), so the SHORT-message half is built. Not verified
  on disk: a details-on-click popover showing the full text, and the "Report to GitHub" filing
  pipeline — no such view or endpoint call was found under `Views/Shell/Toolbar/`.
- `panes.status-island.selection-noun-matches-type` — **[PARTIAL]** (#4586) the selection
  noun ("N images/pages/folders selected") should pick off the SELECTION's own file/doc
  types, matching PDFs-have-pages / folders-have-documents-or-images / images-are-images.
  Verified at HEAD: the noun-derivation closure (`ContentView+Toolbar.swift:349-357`) already
  checks `fileType == .image` before `docType == .page`, so an all-image selection should
  already read "images." No test pins this derivation (`StatusIslandToolbarTests` only
  exercises `resolve` given an already-decided noun string), so whether the live repro the maintainer
  filed is actually fixed cannot be confirmed from source alone — flagged for a live re-check
  before this is retagged OK or closed.
- `panes.toolbar.owns-identity-namespace` — **[GAP]** (#3203) every item contributing to a
  window toolbar should carry an explicit `ToolbarItem(id:)` from one shared namespace, so a
  prior duplicate-identifier class of launch crash (two earlier, already-closed P0 incidents)
  cannot recur, with a guardrail failing CI on a new id-less toolbar item. Verified at HEAD:
  only 2 of the 46
  `.toolbar {` contribution sites in the tree declare any `ToolbarItem(id:)`
  (`ContentView+Toolbar.swift`, `ContentView+InspectorContainer.swift`) — the other 44 still
  rely on SwiftUI's auto-derived identifiers. No guardrail script exists yet for this class.
- `panes.toolbar.ia-groups-by-what-it-acts-on` — **[GAP]** (#4374) a toolbar control's
  position should say what it acts on: the pane-visibility toggles (sidebar/reader/reading/
  inspector) form one cluster at the window's edge, and controls that act on the library
  (sort, filter, view-mode) sit over the library's own mini-toolbar, not at the window's far
  edge. Not verified as built; the View-menu-duplicating toolbar button this issue also flags
  is a `menus-and-commands.md` question, not repeated here.
- `panes.toolbar.breadcrumb-is-a-real-path` — **[GAP]** (#4591, #4378) the breadcrumb should read as
  a drillable PATH (`Library > Folder > PDF > 1`) with a page SELECTION at the end, not a
  count prefix, and every element should be a real, draggable macOS proxy icon (file
  promises, so it still works when the server is remote). The existing breadcrumb/principal-
  lozenge behavior above this spec already owns is the format's home; this issue is the
  richer interaction on top of it, not built.
- `panes.toolbar.declutters-per-item-actions` — **[GAP]** (#2433) a main-toolbar button that
  only acts on the current selection (e.g. "open this attribute in a text window") belongs in
  a contextual menu and/or a mini-toolbar icon on the thing itself, not the main window
  toolbar; "open in a new window" should be one general capability reachable for any node
  (doc/page/artifact/attribute), consistent with the reader/inspector mini-toolbars. Not
  verified as built.
- `panes.chrome.shared-surfacechrome-component` — **[OK]** (#3530) the Reader/Inspector tab
  bar + bottom mini-toolbar + sub-tab pattern should be extracted into one reusable
  `SurfaceChrome` component set so Workflow/Chat/Agent/Research/Search can adopt the same
  chrome without re-deriving it. Verified at HEAD: no `SurfaceChrome`-named type exists
  anywhere under `fichero/fichero/` — `MiniToolbar`/`PaneFilterBar` are shared, but the tab-bar
  half of the pattern is not yet extracted.
  *Built since that check:* the tab-bar half is `SurfaceTab` and `SurfaceTabBar` (`Views/Shell/SurfaceTabBar.swift`),
  mounted by the Reader, the Inspector, the Workflow inspector, the batch run view and the research chat. *Test:*
  `fichero/Tests/Unit/general/Views/Inspector/InspectorLayoutTests.swift` (`SurfaceChromeTests`:
  `defaultAccessibilityID`, `readerTabConformsToSurfaceTab`).
- `panes.toolbar.sidebar-pair-once` — **[PARTIAL]** (owner 2026-11-13, a screenshot of two pairs) the Sidebar/Chat
  pair (☰ ✦) is in the window toolbar ONCE: while the sidebar is up, in the sidebar column's own toolbar section
  beside the window controls; while it is hidden, as its own island beside Back/Forward. Seen 2026-11-13: with the
  sidebar hidden there were two pairs, because macOS moves the sidebar column's toolbar item into the window toolbar
  when the column collapses, next to the island. *Built:* `ContentView.sidebarToolbarContent` offers its item only
  while the sidebar is shown (`SidebarPairHome.declaredInColumn`, #6558). *Not built:* a look on screen. *Tests:*
  `fichero-core/Tests/FicheroCoreTests/SidebarColumnStateTests.swift`.
- `panes.chrome.bars-do-not-name-the-selection` — **[OK]** (#4880) (owner 2026-11-13, a screenshot) a pane's bottom bar never
  repeats what is selected: the Inspector's Content, Info, Outline and Order bars carried the selected item's name
  (a test page) as their status line, which the pane head and the toolbar already say. The bar stays
  (every inspector sub-pane has one, the 2026-08-23 rule), with its controls and no name; a pane whose bar counts
  something (notes, citations, entities) keeps its count. *Built:* `DocumentInspector.withInspectorBar` passes no
  status, `InspectorBottomMiniToolbar` draws none when it is empty. *Not checked:* a look on screen. *Tests:*
  `Views/Inspector/InspectorBottomBarStatusTests.swift`.
  *Test:* `fichero/Tests/Unit/general/Views/Inspector/InspectorBottomBarStatusTests.swift::emptyStatusIsNotDrawn`.
- `panes.chrome.command-scroll-zooms` — **[OK]** (owner 2026-11-13; #6672) ⌘ + the scroll wheel, or a Magic Mouse's swipe,
  zooms the view under the pointer wherever the view zooms by pinch: the Canvas already did (`CanvasScrollPan`, into the
  cursor), and now the Items' Icon grid (one 0.1 step per scroll, in the pinch's range) and, owner 2026-11-17 ("not just
  in canvas, but also in source reader/image/preview, icons"), the Source's page image, a PDF page and the Reader, by
  5% per scroll event in each one's own zoom range (`CommandScrollZoom.scaled`; small, because a Magic Mouse sends many
  events for one swipe). *Correction 2026-11-17:* this bullet said the page image already zoomed (`ScrollWheelZoom`);
  that view was never mounted, and the image did not zoom. Without ⌘ a scroll is a scroll. One modifier,
  `View.commandScrollZoom` (`CommandScrollZoom`), for any view that joins. *Left, now `panes.chrome.command-scroll-zooms-rows-and-folder-views`:* List and Table row size, the Source pane's folder views' zoom button (#26), the pinch lag
  the owner saw on the Canvas. *Tests:* `fichero/Tests/Unit/general/Views/Components/CommandScrollZoomTests.swift`.
- `panes.chrome.command-scroll-zooms-rows-and-folder-views` — **[GAP]** (#6672; app) split from
  `panes.chrome.command-scroll-zooms` (manager 2026-11-27 retag); what that line left: List and Table row size on a ⌘
  scroll, the Source pane's folder views' zoom button (#26), the pinch lag the owner saw on the Canvas. Not built.
- `panes.chrome.one-filter-pattern` — **[PARTIAL]** (#4374) (owner 2026-11-13, screenshots of every bar; supersedes the toolbar
  prompt's items 13 and 14) every list of items has ONE bottom bar, the same five controls in the same order:
  **+ · 🗑 · Metadata · Sort · Filter**. That is the sidebar, the Items pane in every view (List, Table, Icons,
  Columns, Canvas, Space, Sheet, Cards, Timeline, Calendar, Map) and the Source pane's folder views.
  - **+** adds: New Folder, New Item, Import (the old separate import button goes; it was already in +).
  - **🗑** moves the selection to the Trash (the old **−**; the trash icon, as it says what happens).
  - **Metadata** chooses what each row or card shows about an item (its attributes, `LibraryRowAttributesMenu`);
    present in every bar, its menu empty where a view has nothing to show yet.
  - **Sort** chooses the order (`librarySortMenu`); distinct from Metadata. On the Canvas and the 3D Space, where
    position is the person's, Sort ARRANGES the cards in that order, once, as an action that can be undone (owner
    2026-11-13), and the board then keeps whatever is moved by hand. Left out where order means nothing: the Map
    (position is the place) shows four controls; and the sidebar, which keeps its own order (drag to arrange), has
    no Sort.
  - **Filter** is one rounded field, the filter icon (`line.3.horizontal.decrease.circle`) with a menu chevron inside
    it, then the text: never a second row under the bar, never the search loupe, never a separate "Filter" button.
    Its menu holds the toggles for what the list shows (for the Items list: Documents, which was its own 🗎 button,
    and any Claims or Entities narrowing that makes sense; the sidebar's are `sidebar.filter-menu.shows-toggles`).
    A toggle means the same thing in every pane.
  Gone from the bars: Export (it is a menu command, File › Export), the ⚡ Run Workflow button with the header and
  window it opened (neither worked: the header's search did not), and any second filter row ("☰ Filter … ⚙").
  Reader, Segments and the Inspector take the same Filter field and Metadata button where they list things. One
  component for the field and its menu (`PaneFilterField`), one for the Metadata button, so a bar cannot drift.
  Both are the Items bar's small size in every bar, whatever the host sets (owner 2026-11-27: the sidebar's field read
  larger than the Items'), and Metadata · Filter always end the bar on the right, Metadata first.
  *Built (Items and the sidebar, 2026-11-13):* `PaneFilterField` / `PaneMetadataButton` (Views/Components); the Items
  bar's + is a menu (New Folder, Import Files…), − is 🗑, the Show kinds and List's entity filter are the Filter's menu,
  Claims/Entities filter through the same field, ⌘F focuses the inline field (the second row is gone), Sort is left
  out on the Map; Export BibTeX (File › Export), the ⚡ bar button and the KG popover are gone from the bar. Sort on the
  Canvas and the Space (2026-11-14, #6575) applies the order, then saves every top-level card at its As Filed slot in
  that order (`CanvasArrangement.rowsBySort`) as ONE `canvas.layout.save` through the actions door (`AuditedAction`, one
  ⌘Z step, "Arrange by Sort"), whatever Arrange by holds. *Built (Reader, Segments, Inspector, 2026-11-27):* the
  Reader's find bar, the Segments bar (its facets in the Filter's menu, the old `slider.horizontal.3` button gone) and
  the Inspector's Notes bar are `PaneMetadataButton` · `PaneFilterField` on the right (Metadata's menu "Nothing to
  choose yet" there); the Items bar's Metadata button wears the sidebar's style; the Inspector's what-to-show choosers
  (Info's Choose Attributes, the display-attributes strip, the knowledge graph's Row Detail) wear the Metadata icon,
  and the knowledge graph's bar puts Row Detail before its Filter. *Built (Source view and the Inspector's Source
  section, 2026-11-28):* the Source view's bar is `PaneMetadataButton` (What to show) · `PaneFilterField`, the old
  bigger glyph menus gone; its Filter is the find on the page: the lines whose recognised text holds the typed text,
  case and accents folded (its words on a page with no lines, never a region), are washed over the image whatever
  the box toggles show (`PageFind`, `PageFindHighlight`). The Inspector's Source section (Content · Info · Outline ·
  Order) draws one bar under each mode: Metadata (but in Content, whose chooser is its Attributes row) · Filter, which
  narrows the Order list by the Segments pane's own `SegmentsFilter` and is inert ("Nothing to filter yet") in
  Content, Info and Outline. *Built (Segments, #6741, 2026-11-28):* what a Segments row shows (Show in Rows, Other
  Readings) is the bottom bar's Metadata, gone from the head's view menu (`SegmentsPaneView.headSelector`,
  `SegmentsFilterBar.metadata`). *Not built:*
  the Run Workflow picker sheet itself (still opened by the toolbar and menu; its search is the owner's complaint),
  a text field in the Inspector's entity-kind filters (they stay icon menus), the Filter in the Inspector's Content,
  Info and Outline modes, a look on screen. `LibraryFilterToggleModel`
  is unused by the app now (its tests remain). *Tests:* `Views/Library/ItemsBottomBarPatternTests.swift`,
  `Views/Sidebar/SidebarBottomBarPatternTests.swift`, `Views/Preview/PageFindTests.swift`, `Views/Segments/SegmentsRowChoicesTests.swift`, and the updated `LibraryMiniToolbarTests`,
  `LibraryPaneSurfaceGuardTests`, `ToolbarGroupingTests`, `IconGridNarrowPaneTests`; Sort arranging:
  `Views/Library/CanvasSortArrangeTests.swift`.
  *Correction* (read on disk 2026-11-28; owner 2026-11-28): built for Items and the sidebar, as the note above says, so the tag is in part. *Superseded (#6741, 2026-11-29):* the Segments bar (`fichero/fichero/Views/Segments/SegmentsFilterBar.swift`) and the Source bar (`fichero/fichero/Views/Reader/ReaderToolbar.swift`) now use the shared `PaneMetadataButton` and `PaneFilterField`; the Source bar's Metadata holds what the page shows (`SourceShowMenuContent`), the Segments bar's holds its row choices or says "Nothing to choose yet". The move is specified in `../source/segment-metadata.md`.
  *Built (#8334):* the Reader's quiet bar has ONE Metadata (the page's what-to-show button) and the Filter last: with segments,
  the segments bar carries both and `quietBody` adds no second Metadata; without, the trailing slot holds Metadata then Filter.
  Pinned: `ReaderQuietBarMetadataTests`.
- `panes.chrome.items-head-has-no-kind-menu` — **[PARTIAL]** (#4880) (owner 2026-11-13, a screenshot) the Items pane head has no
  Documents / Claims / Entities menu: what the Items list shows is not a top-level choice of its head. Claims and
  Entities are reached through their own rows in the sidebar (the project's Entities and Claims,
  `SidebarDestination.knowledgeCollection`); a narrowing that makes sense in a list becomes a Filter option
  (`panes.chrome.one-filter-pattern`). *Built:* the control (`LibraryContentKindControl`) is removed from
  `LibraryView.libraryPaneHead`, and its file deleted. *Not built:* a look on screen.
- `panes.chrome.bar-buttons-accessory-style` — **[OK]** (#4880) (owner 2026-11-13, Xcode 26 as the reference) on macOS
  every button and menu in a pane head or a bottom bar wears the accessory-bar style, a bezel on hover and a fill
  while pressed, as Xcode's navigator filter bar and jump bar do; iPad and iPhone keep today's borderless look. One
  choice for all of them, `View.paneBarButtonStyle()` / `paneBarMenuStyle()` (`PaneBarStyle.swift`), used by the
  sidebar bottom bar, the Library bottom bar, `PaneHead`, `PaneChromeMenu` and the Preview head's controls.
  *Built:* the two modifiers and their call sites. *Not checked:* a look on screen (hover the sidebar + and −, the
  Library + and import, a pane head ✕ and +). *Tests:* `Views/Shell/PaneHead/PaneBarStyleTests.swift`.
  *Test:* `fichero/Tests/Unit/general/Views/Shell/PaneHead/PaneBarStyleTests.swift::onePlatformChoice`.
- `panes.chrome.bars-flush-on-mac` — **[OK]** (#4880) (owner 2026-11-13) on macOS the bottom bars and the inspector strip
  are flat and opaque, in the pane's own background: no Liquid Glass island, no corner radius and nothing
  translucent, so rows scrolling beneath never show through the controls (owner 2026-11-13, a screenshot of the
  Items bar with its rows showing through) and the sidebar, Library and inspector bars read as one flat strip
  each, as Xcode's do; iPad and iPhone keep the floating glass. One rule,
  `PaneBarStyle.barIsFlush`, read by `PaneFilterBar`, `MiniToolbar`, the Library bottom bar and `SurfaceTabBar`.
  *Built:* the rule and its four readers. *Not checked:* a look on screen. *Tests:* `PaneBarStyleTests.swift`.
  *Test:* `fichero/Tests/Unit/general/Views/Shell/PaneHead/PaneBarStyleTests.swift::barsFlushOnlyOnMac`.
- `panes.chrome.bar-hairline-rule` — **[PARTIAL]** (#4880) (owner 2026-11-13) on macOS every bottom bar draws exactly one
  hairline above it and every top strip one below it, always: `PaneFilterBar` draws its own by default on the Mac
  (`PaneBarStyle.barsDrawHairline`), the sidebar's bottom bar one above it, the Library's bottom bar keeps its one
  `Divider` (the line it had; removing it would leave that bar with none), the inspector strip's line is unchanged.
  On touch the glass island needs no line. *Built:* the default and the sidebar's line. *Not built:* a look on
  screen (one line above each bottom bar, one below the inspector strip). *Tests:* `PaneBarStyleTests.swift`.

Needs maintainer triage, not folded as a behavior here: **#3540** ("DECISIONS NEEDED —
surface-consistency, fourteen open questions for the maintainer") asks which surfaces adopt `SurfaceChrome` and
how (Workflow tabs, Chat/Agent tabs, Research's 3-pane layout, Search's tab strategy, the KG
view-mode switcher's location) — filed 2026-07-12, before the modes-to-panes and panes-
workspaces rulings that have since answered several of its 14 questions on their own terms
(the KG switcher question in particular looks pre-empted by `panes.kg.select-shows-item-
inspector` and the modes-to-panes "KG graph/map = Library view modes" ruling). Re-reading it
question-by-question against what has shipped since, rather than assuming it is still live in
full, is a maintainer call, not one to make while folding a milestone.

Left in its legacy milestone, not folded here: **#2501** (swipe-to-delete / row swipe actions
on library and inspector list rows) is a Library/Inspector ROW-gesture ask, not window or
pane chrome — no existing spec's surface is the row itself (the library-view-modes spec
proposed in the milestone ledger would be the right home once it exists). Left in #125 for
now rather than forced into this spec.

### Legacy milestone fold — window/pane redirects from "Library View" (#117)

Two more issues, redirected from the legacy "Library View" milestone while folding
`library-view-modes.md`'s pass 2 (neither is a view-MODE question; both are window/pane
behavior this spec already owns):

- `ui.window.resizes-smoothly` — **[GAP]** (#6548; owner 2026-11-11) a live window resize keeps up with the pointer: every frame under 16 ms. Measured 2026-11-11 (`⏱ window live resize`): 62 frames averaging 87.6 ms, slowest 1554.9 ms; another drag averaging 371.2 ms, slowest 1893.0 ms.
- `panes.double-click-focuses-current-window` — **[OK]** (#3364) double-clicking a
  sidebar/library item should focus/navigate in the CURRENT window by default; opening in a
  new window or tab stays reachable only from an explicit contextual command. Not verified
  as built.
  *Built (checked 2026-11-27):* a double-click in the Items list opens the document in the current window
  (`LibraryView.handleDoubleClick` calls `openDocument`, never `openDocumentInNewWindow`). *Test:*
  `fichero/Tests/Unit/general/Views/Shell/SidebarSelectionTests.swift::libraryDoubleClickOpensInCurrentWindow`.
- `panes.split.each-pane-its-own-document` — **[GAP]** (#4565, #2422) a split reader pane should be
  independently targetable to a different document (drag a doc into a pane, or a per-pane
  picker), with a clear control choosing "different doc per split" versus the existing
  same-doc/compare mode. Not verified as built; ties this spec's existing split-independence
  behaviors (`panes.split.independent-mode-per-pane`) to CONTENT independence, which those
  behaviors do not yet cover.

One more, redirected from the legacy "UX - Library & Reading Surface" milestone while folding
`library-view-modes.md`'s pass 2 (a toolbar-chrome question, this spec's territory, not a
Library view-mode question):

- `panes.toolbar.reader-filter-button-is-explained-or-removed` — **[GAP]** (#1473) the
  reading-surface top toolbar has a "filter" button whose purpose is unexplained — either
  give it a clear function and label, or remove it. Not verified either way.

One more, redirected from the legacy "Reader View - Page" milestone while folding
`reader-view.md`'s pass 2 (the same toolbar-overflow territory `panes.toolbar.*` above
already owns):

- `panes.toolbar.reader-overflow-collapses-before-overlapping` — **[GAP]** (#2515) the
  Reader's own toolbar (top and/or bottom strip) must stay within the reading column — never
  overlap the library sidebar/filmstrip or the inspector — and secondary tools should
  collapse into the trailing "…" overflow menu BEFORE anything overlaps, not after. Not
  verified as built; the issue's own diagnosis (a `ViewThatFits` likely measuring the whole
  window rather than the content column) was not re-checked this pass.

### Post-F7 design refinements (CD, 2026-09-14) — capture, revisit after F7

- `panes.kg.select-shows-item-inspector` — **[GAP, post-F7]** (→ #4705 increment 7) clicking a claim or entity row
  auto-opens the full **document inspector** (with its source) today (works, but heavy). The
  CD wants selection to instead show a **focused inspector for THAT claim/entity** — the
  item's own inspector, not the whole document+source surface. (Ties `kg-entity-inspector`;
  a claim inspector is the claim-side equivalent.)
- `panes.kg.clickable-lists-and-sidebar` — **[GAP, post-F7]** (#4742) richer click-through
  interactions in the claims/entities lists AND the sidebar (click things to act/navigate).
  Deferred by the CD until F7 lands.
- `panes.content-column-under-sidebar` — **[BROKEN, F7]** (#4743) (re-diagnosed 2026-09-18: CANNOT
  CONFIRM from source, not retagged) (screenshots confirm as of 2026-09-14) the content
  column starts at the window's LEFT EDGE (x=0) and runs UNDER the sidebar: with the sidebar
  shown, the leftmost columns are covered; hide the sidebar and the full content appears. CD
  2026-09-14: this is NOT KG-specific — **Claims, Entities, workflows, and images all do it**,
  so it's the general content-column placement in the renderer, not a per-view bug. Re-checked:
  the shell is a native `NavigationSplitView` (`ContentView+RootLayout.swift`) whose detail
  column (`detailColumn`) is a proper split-view slot with safe-area insets, not an
  absolutely-positioned overlay — structurally unlikely to bleed under the sidebar, and the F7
  one-renderer migration this was filed against has since landed (`activePaneList` now always
  seeds to Read). But this is a rendered-pixel claim ("screenshots confirm"); source reading
  cannot prove a layout bug is gone. **Manual check (ten seconds): open the app, select a
  Library/Claims/Entities/workflow item with the sidebar visible, and look at whether the
  content area's left edge sits flush against the sidebar's trailing edge or extends under
  it.**
- `panes.vertical-no-breadcrumb` — **[BROKEN, F7]** (#4744) (re-diagnosed 2026-09-18: looks
  FIXED, by a different mechanism than the issue assumed — not retagged pending verify-close)
  the vertical split/pane has no breadcrumb bar (the horizontal one does). Re-checked: the
  per-pane clickable breadcrumb strip this issue describes was RETIRED entirely, not extended
  to the vertical case — `ContentView+SidebarLayout.swift:194-199`'s own comment: the pane-level
  strip was one of FOUR in-window copies of the same path and is retired (a dedupe);
  the location breadcrumb now lives ONLY in the window toolbar's principal lozenge, which does
  not depend on split orientation at all. There is no longer a per-pane copy that could be
  present on one orientation and missing on another. Recommend verify-close.
- `panes.kg.filter-targets-active-view` — **[GAP]** (#4745) (re-diagnosed a SECOND time
  2026-09-18: the mechanism named above was wrong; corrected below, awaiting a product
  decision, not a mechanical fix) TEXT search is NOT the divergence — traced symbol by
  symbol: the ONE per-window search request (`activeSearchQuery`) is passed to BOTH tables
  identically (`LibraryView+ContentBranches.swift`'s `claimsContent`/`entitiesContent`,
  `searchQuery: activeSearchQuery` on each); each table's own local `filterText` is a
  deliberate in-table REFINE that intersects it, already pinned by `EntitiesFilterTests`/
  `ClaimsFilterTests`. The REAL divergence is entity-KIND VISIBILITY, two mechanisms that
  never read each other: (A) the "Filter Entities" menu
  (`LibraryView+EntityFiltering.swift`) — a multi-select hide/show per kind, persisted
  app-wide and cross-window in `@AppStorage("inspector.kg.hiddenKinds")` — obeyed by the
  list view AND the inspector (`KnowledgeGraphInspectorSection.swift` reads the same key).
  (B) the Entities/Claims TABLES each keep their own private single-select
  `@State filterType: String?` (verified: `EntitiesLibraryContent.swift:33`,
  `ClaimsLibraryContent.swift:43`) and never read the hidden-kinds preference at all — so
  hiding a kind everywhere else still shows it in the table, and the table's own type filter
  means nothing elsewhere. **This is a product decision, not a bug to fix mechanically** —
  three options: (a) additive, the tables also obey the hidden-kinds preference alongside
  their own refine; (b) one control, replacing the tables' dropdown with the same
  multi-select; (c) declare the boundary intentional (a persisted "never show Dates" and a
  momentary "only People right now" are different intents). A separate, related question:
  the hidden-kinds preference is app-global `@AppStorage` today — with independent
  per-window/per-pane view modes coming (`panes.split.independent-mode-per-pane`, #4720),
  should it become per-window or per-pane instead? (Ties `panes.kg.one-view-system` above,
  → #4705 increment 3 — the underlying entities/claims unification is a separate, larger
  question this filter-visibility decision doesn't have to wait for.)

### Reliability sweep (same-class latent bugs, 2026-09-13 overnight) — F7/NEEDS-CD

A sweep for the same bug class as the fixed findings surfaced deeper, design-entangled
defects (the toggle half of the CD's "can't turn preview/library/reader on or off"):

- `panes.toggles.inert-outside-widescreen` — **[OK, 2026-09-18]** (fixed 73478d926, 9d428aee9,
  fe5b282c4) the Preview/Reader/Chat toolbar toggles are no longer no-ops outside widescreen —
  `centerContentRouting` (the layoutMode-gated legacy renderer this bug depended on) is DELETED
  (confirmed: only a doc comment referencing it remains, `PaneSpec.swift:21`), and the toggle
  buttons (`ContentView+Toolbar.swift:186,195,207,256`) read/write `paneVisibility`/
  `activePaneList` directly — derived from the pane list, not gated by `LayoutMode`. A repo-wide
  search for `currentLayoutMode = .widescreen` (the force-reflow this line complained about)
  found zero remaining call sites. Pinned: `ToolbarSurfaceLitStateTests`
  (`paneTogglesLight` — the toolbar reads `paneVisibility`, not a layoutMode-gated Bool) —
  same fix cluster as `panes.visibility.derived-from-list` above.
- `panes.dead-toggle-policy` — **[OK]** (bca344581, #4747 closed) `ReadingWorkspacePaneTogglePolicy`
  documented the exact intended behavior for the above ("a toggle from None/Standard enters
  the widescreen workspace and shows that pane") but had zero call sites — the real toggle
  path reimplemented only its ON-half inline. Resolved by DELETION, not wiring — the type and
  its two self-only tests are removed entirely, matching the F7 plan's own stated direction
  (the pane-list model's `toggling(kind:)` is the one toggle path now, not a second documented
  policy nothing calls). Verified: `git log`'s own commit message confirms the removal;
  `ReadingWorkspacePaneTogglePolicy` no longer exists anywhere in `fichero/fichero`. The
  OFF-half the dead policy only documented is now covered by the SAME `toggling(kind:)` model
  every other toggle already runs through. Pinned:
  `PaneListTests.toggleAbsentAppends`, `.togglePresentRemoves`, `.toggleTwiceRoundTrips`,
  `.toggleAlwaysChangesKinds`.

**These confirm the reliability root is F1/F7:** the toolbar controls promise pane management
the legacy renderer doesn't deliver. The reliable fix is one composition path (F7), which is
why "make it reliable so I can experiment" and "generalize to a pane list" are the same task.

**The 2-column target (CD, restated):** LEFT column = the browser (library / entities / claims)
on top with a reader beneath it; RIGHT column = the preview (source image). Chat in the sidebar.
This is the Mail default below, expressed in the eventual pane-list model.

## F7 implementation plan (the reliability generalization) — for CD review

F7 is the one change that makes the pane system reliable AND lets you experiment with
layouts. It subsumes the toggle-inertness (#1), the undocumented-vs-documented policy
divergence (#2, resolved — bca344581 deleted the unwired policy), the
widescreen-only pin/split (#3), the asymmetric split, and the 2-column target — because
all of those are symptoms of *two renderers + a fixed-slot plan*. Incremental, not a
rewrite; each step is independently shippable and testable.

1. **Model — a pane LIST, not four Bools.** Introduce `PaneList = [PaneEntry]`, where
   `PaneEntry = { kind: PaneKind, scope: PaneScope, split: SplitSpec? }`. `PaneKind` =
   library/preview/reading/chat (the existing `PaneSpec.Kind`). `PaneScope` = which
   library/document/folder the entry shows (this is what enables *different libraries /
   different previews side by side*). Replaces `WidescreenPanePlan`'s four `showsXPane`
   Bools. Pure + `Codable` → unit-testable and directly serializable as a workspace.
2. **One renderer.** A single `paneRow(from: PaneList)` (generalise the existing
   `widescreenPaneRow`) renders EVERY layout mode. Retire `centerContentRouting`: `.none`
   and `.standard` become just *shorter PaneLists* (e.g. `.none` = `[library]`, `.standard`
   = `[library, preview]`), not a different code path. **Fixes #1** (all modes honor the
   list, so toggles work everywhere) and **#3** (pin/split chrome is per-entry, so it's
   available in every mode).
3. **Toggles mutate the list.** A pane toggle adds/removes a `PaneEntry` of that kind
   (works in every mode; no more `showDocumentGrid`/`showDocumentCanvas`/… Bools — the list
   is the single source of truth). Deletes the `showsPaneToggles`/`visiblePanes` divergence
   and the dead `ReadingWorkspacePaneTogglePolicy` (#2). Pure seam: `PaneList.toggling(kind:)`.
4. **Asymmetric split is a nested list.** `SplitSpec` lets a `PaneEntry` hold sub-entries
   (a pane's content is itself a small `PaneList` in a `.horizontal`/`.vertical` split),
   recursively — so "2 over 1" is `split(.vertical, [split(.horizontal, [a, b]), c])`.
   Replaces the symmetric 2×2 `SplittablePane` cap. Pure seam: the split tree + its
   flatten-to-views. **Fixes the asymmetric-split finding.**
5. **Per-instance state stays per-entry.** Pin/zoom already live per sub-pane instance
   (F3/F4 done); each `PaneEntry`'s rendered view keeps that. The list just says *which*
   entries exist and how they nest.
6. **Persistence + workspaces.** A saved workspace IS a `PaneList` (kinds + scopes + splits).
   `WindowWorkspace` snapshots become PaneLists. **Delivers "save/reopen arbitrary
   compositions."**
7. **The Mail default is a starting list.** sidebar+chat (left column, already done) ·
   centre `[library, reader]` stacked · right `[preview]` — expressed as the default PaneList.
   No special layout code; just the initial value.

**Sequence:** (1) model + (3) toggling as pure Codable types with tests → (2) route the
widescreen path through `paneRow(from:)` (it's already list-shaped via `PaneSpec`) → fold
`.standard`/`.none` in and retire `centerContentRouting` → (4) nested split → (6) workspace
serialization → (7) default. Each step keeps the suite green; the risky view-composition
steps (2, 4) need CD runtime verification, the model/logic steps (1, 3, 6) are unit-gated.

## Default composition (Mail-style) — RATIFIED 2026-09-12

The default window is a three-region Mail-style layout. It prioritises the primary source
image (full height, right) while grouping navigation and the AI workspace on the left and
the browse→read flow down the centre.

```
┌────────────────┬─────────────────────────────┬──────────────────┐
│ Sidebar        │ Library browser             │                  │
│ (folder tree)  │ (icon/list — a HORIZONTAL   │                  │
│                │  thumbnail strip, Mail       │                  │
│                │  message-list style)         │   Source image   │
│                ├─────────────────────────────┤   (the archival  │
│ ─── divider ── │ Reader(s)                    │    scan, FULL    │
│ Chat history   │ (transcription / summary /   │    HEIGHT, far   │
│                │  metadata — one or two       │    right)        │
│                │  readers)                    │                  │
│ [ ask prompt ] │                              │                  │
└────────────────┴─────────────────────────────┴──────────────────┘
   left sidebar      centre: horizontal split       right column
```

- **Left** — folder tree on top; **chat history + its input stacked directly beneath it**,
  in a collapsible split region (an `NSSplitView` divider the user can drag to give chat
  more room or collapse when just navigating). The chat input is attached to the chat
  history — it does **not** float at the bottom of the image/reader.
- **Centre** — a **horizontal split**: the library browser (a horizontal thumbnail strip)
  on top, one or two readers (transcription / summary / metadata) below. Selecting a
  thumbnail above drives the reader below.
- **Right** — the source image, anchored full height (historical documents are vertically
  oriented, so uninterrupted top-to-bottom space maximises zoom and minimises scrolling).

> Companion (2026-11-08, #6441): `activity-pane.md` adds `PaneKind.activity` (an Activity pane scoped by library, in the kind switcher, saved in workspaces) and makes the generic Activity window a one-leaf pane list plus the Inspector.

## Behaviors (each → one pinning test)

### A. Pane composition & split

- `panes.split.focused-only` — **[PARTIAL]** splitting a pane (vertical or horizontal) splits
  the **focused** pane, not every column at once. Model + routing fixed (2026-09-15,
  33cbcdf92): `PaneList.splittingLeaf(id:axis:)` splits only the targeted leaf, and
  `PaneSpec.slot` makes each pane's split key per-instance (was per-kind), so same-kind panes
  no longer share one split cell. **2026-09-18:** the toolbar Workspaces menu's Split Right/Below
  and its menu-bar twin now ACTUALLY route through the stored `PaneList` (fixed, closed) —
  resolving `focusedPane ?? paneFocusHint` to a kind, then `activePaneList.leafIDs(of: kind).first`, then
  `activePaneList.splittingLeaf(id, axis:)`. REMAINING (#4795): instance-precise focus — with
  two same-kind panes (Compare) this still targets the FIRST leaf of the focused kind, not
  necessarily the instance under the pointer; every built-in today has at most one leaf per
  kind, so it's exact for all of them, but full per-instance precision (the "increment 4" this
  spec's Migration order names) is still open. Pinned: `PaneListTests` ("splitting a pane splits
  ONLY that pane…") + `WorkspaceSystemBoundaryTests.
  testAppliedWorkspaceSplitIsWiredThroughThePaneListModel` (un-skipped 2026-09-18 — it now finds
  a real caller of `splittingLeaf(` outside the model's own file).
- `panes.split.opens-the-complement` — **[GAP]** (#4977) a split opens the pane that complements
  the one split, not a copy of it, following the Library → Preview → Reader chain (a Library opens
  a Preview, and so on), except Preview itself, which splits to a second Preview (for comparing
  two pages). A new split pane joins its parent's link group
  (`panes.link.colour-chip`). (Ruled 2026-10-04.) Today `splittingLeaf` duplicates the leaf's kind.
- `panes.close.this-pane-only` — **[OK]** (applied path always live 2026-09-16, dfa937946) closing a
  pane removes only that pane; its siblings survive and a split that loses a child collapses to the
  survivor, not the whole row. The VIEW now always renders the stored `PaneList` (seed = Read), so the
  close routes through `\.paneCloseAction` → `removingLeaf(id:)` rather than the legacy `setPaneVisible`
  Bool. Split-then-close-both is fixed by reordering the PaneHead close ladder so an active in-slot
  split collapses by one before the leaf is removed. Pinned:
  `fichero/Tests/Unit/general/Models/PaneListTests.swift` ("closing a pane removes ONLY that pane…",
  "…collapses to the survivor — the row does not disappear") + `PaneInstanceIndependenceTests`.
- `panes.head.one-menu-button` — **[PARTIAL]** (#6741, #7103; app; owner 2026-11-19, refined the same day, and 2026-11-27; spec-change: owner) every pane's
  head has, at its far left, one button showing the pane's kind icon (a photograph for Source, a list for Items, a book for
  Reader, a numbered list for Layout Order, and so on), its name and a chevron, and its menu is the same in every pane and in this order: Pane ▸ (the
  kinds with their icons, a check on the current one); View As ▸ (the kind's own views: Items has Icon, List, Table, Columns,
  Sheet, Cards, Timeline, Calendar, Map, Canvas and Space; Source has Read, List, Table, Icons and Canvas), which replaces the
  separate Read menu and the view lists inside the kind menu; Split Right ▸ and Split Below ▸, each a submenu of kinds, so
  splitting adds that pane beside or below in one step; Focus on Pane; Pin Pane, with a pin icon that is filled while on; Close
  Pane, with its icon. There is no Pane Options ▸ (owner 2026-11-27): the Reader's and Source's Font ▸ stays reachable from
  their bottom bars' options menus until its home is ruled. The left side
  has no close X, no kind menu and no separate view switcher: the menu button, then only the pane's working tools (back and
  forward, the order picker and the like), each in its own island. The head's right holds the pane's own controls and its
  Focus (full-screen) button (`panes.focus.any-pane-fills-the-screen`): the full-screen button lives in the pane, never in the
  main window's toolbar. The rule behind it: a pane's tools (zoom, navigation, order picker) live in islands of their own, and the
  kind-icon menu holds only pane management. The Source pane's zoom keeps its own small island at the head's right, and
  Pin moves into the menu. Keyboard shortcuts stay; the kind still shows quietly in the menu's Pane ▸ check, the window title
  and the tooltip. Tests: one menu per pane, same order everywhere; each item acts on its own pane; Split ▸ a kind adds that
  pane; closing, splitting and pinning from the menu match today's buttons; the head has no X and no kind menu; the Pane ▸
  check follows the kind. Related: `menus.toolbar.panes-shown-from-the-menus`.
  *Built (#6741):* Pin Pane is a plain entry with an icon in the menu and the head's pin button is gone; Split Right ▸ and Split Below ▸
  are submenus of kinds that add the chosen kind in one step; View As ▸ lists the pane's views after Pane ▸; Pane Options ▸
  holds Font ▸ and Order ▸ only; a pane's own controls (the Source pane's zoom, full screen, renditions, Pass) sit in an island of
  their own beside the menu's island. *Built 2026-11-27:* (#7103) the button at the far left with icon, name and chevron; the
  left view chooser removed (what is shown, #6458, is the button's tooltip and VoiceOver value); Pin Pane and Close Pane with
  icons; a Focus button on every head (`PaneFocusButton`). #7103 also took Pane Options ▸ out and put Font ▸ in the bars;
  the owner's later ruling (2026-11-28) keeps Pane Options ▸, holding Font ▸ and Order ▸ only (Font left it, #7041):
  what a page shows is Metadata, so Source's overlays are the bottom bar's Metadata (`SourceShowMenuContent` there, with its
  own tooltip). *Superseded for Font (owner 2026-12-13):* a pane chooses no font; the font is set in Set Up, in the
  recipe or on the source, and Pane Options ▸ keeps Order ▸ only (`source.fonts.pane-keeps-size-only` in
  `source/languages-scripts-signs.md`, which is where the font's rule lives). *Built (#6741, 2026-11-28):* Pane Options ▸ Order ▸ holds the
  Layout Order (Segments) pane's order picker: its orders, New Order…, New Flow…, Continue a Flow Here ▸, Delete This
  Order… (`ReadingOrderMenuContent`), sharing one state with the list's picker (`ReadingOrderPickerModel`), which keeps the
  dialogs and Previous / Next; the Inspector's Order list keeps its own menu. *Owner ruling 2026-11-28, later:* the layout order is chosen at the list's own head as well, its name the menu as before; both menus are the one list, one state.
  Not seen in the running app. [GAP] (#6741, 2026-11-27 audit) choosing an order in `ReadingOrderMenuContent` calls
  `store.choose` with `try?`, so a refused choice shows nothing; a test that a failed choose shows its error is owed.
  *Not built:* a visible name of what is shown on the head
  (#6458). *Tests:*
  `fichero/Tests/Unit/general/Views/Shell/PaneMenuAtTheLeftTests.swift`,
  `fichero/Tests/Unit/general/Views/Shell/PaneFocusButtonTests.swift`,
  `fichero/Tests/Unit/general/Views/Shell/PaneMenuTests.swift::viewAsInTheMenu`,
  `fichero/Tests/Unit/general/Models/PaneSplitAddsKindTests.swift::splitAddsTheChosenKind`,
  `fichero/Tests/Unit/general/Views/Shell/PaneMenuEntriesShapeTests.swift::testNoPinButtonNoSecondPinTitleNoOneStepSplit`,
  `fichero/Tests/Unit/general/Views/PaneHeadCollapsesTests.swift::testAWideHeadPutsItsToolsInAnIslandBesideTheMenusIsland`,
  `fichero/Tests/Unit/general/Views/Shell/PaneOptionsTests.swift`,
  `fichero/Tests/Unit/general/Views/Shell/PaneMenuOrderTests.swift` (the menu's order the same in every pane, Pin Pane a
  plain entry with an icon, Font under Pane Options, Focus acting on its own pane).
  *Owner ruling 2026-11-28:* every pane with a parent in its path has ↑ to it, not only Source, except that the
  always-there project's root is never a ↑ target, because selecting it routes back to Sources (`PaneHeadUp`, beside the
  pane menu in the head's far left; the Source head's own ↑ stays beside its page arrows). *Test:*
  `PaneMenuTests::upToTheParentInEveryPane`. The ruling's other parts (a word for the view on the menu button, Focus
  in the menu only) give way to #7103's far-left button with the pane's name and the per-head Focus button (manager
  ruling 2026-11-29).
  *Owner ruling 2026-11-28, later:* the menu has Focus on Pane (the pane alone in the window), Full Screen (a Source page
  full screen as ⌃⌘R does; another pane focused and the window full screen), Pin Pane and Close Pane; Link… is Follow
  Focus ▸, a submenu saying what it will do, not built yet. *Built:* all of it (`PaneMenuItem`). *Tests:*
  `PaneMenuOrderTests`.
  *Owner ruling 2026-11-28, later:* under Pane ▸, each kind is a submenu of its views, so a pane becomes Items as a List,
  or Source in Segments, in one choice. *Built:* Items (its selectable views, saved on the pane) and Source (Read,
  Segments, Image) (`PaneSpec.Kind.viewChoices`, `PaneKindSwitcher.switchView`); then (the owner's screenshot, the same
  day) every kind with views: the Reader's lenses, Segments' List/Strip/Grid, Activity's tabs, Chat's, each asked of
  the pane and taken once by it through its own chooser (`WindowState.paneViewRequests`, `PaneViewRequest`).
  Split Right ▸ and Split Below ▸ list the same kinds with their views, so a split adds that pane already in that view
  (the view goes to the leaf the split added, `PaneViewRequest.newLeaf`). *Tests:* `PaneKindViewsTests`.
  *Not built 2026-11-28 (view choosers review):* no pane head holds an order picker: it is at the top of the order list in the Segments pane and in two Inspector sections (`ReadingOrderPicker`, mounted by `ReadingOrderList`), each with its own shown order. Section I proposes the bottom bar for it (`panes.choosers.chips-in-the-bottom-bar`), and this entry stands as written until question 10 of the review is answered.
  `PaneMenuOrderTests` prove the menu's order.
- `panes.head.kind-switcher-everywhere` — **[PARTIAL]** (#4706; Reader fixed d8621ecc3, pinned by
  `PaneHeadKindSwitcherParityTests`; Chat follows → #4705 increment 6) every pane head
  that renders a leaf kind mounts the kind selector, so ANY pane can become a Library, Source or
  Reader. Cause (verified): the Reader head mounts `PaneKindSelector` with `collapsesKindIntoLens: true`
  (the one-icon ruling), whose merged-lens path never consulted `\.paneKindSwitcher`; Library /
  Preview / Chat take the adaptive path, which does. Every leaf already receives the switcher
  (`PaneSpec.swift:318-321`). Placeholder kinds
  (`.inspector`, `.chat`) stay out of the list until they are real leaves (#4705, increments 6–7);
  the chat head gains the selector when chat becomes a pane. *Test:* a source guardrail that every
  pane head mounts `PaneKindSelector`, plus a pure test of `selectableKinds`.
- `panes.split.independent-mode-per-pane` — **[OK]** (#4720) each pane holds its own view mode;
  changing one pane to Entities or Claims does not clear or convert the others. Today
  switching a pane's node-type to entity/claim in the entities view removes them from the
  other panes.
  *Built under `kg.tables.pane-kind-mismatch` (`../kg/kg-tables.md`):* a pane's own kind, kept in its `PaneConfig`,
  wins over the window's sidebar collection (`LibraryView.effectiveKind`), so one pane set to Entities or Claims
  leaves the others as they are. *Test:*
  `fichero/Tests/Unit/general/Views/Library/LibraryEffectiveContentKindTests.swift::explicitPaneKindWinsOverWindow`,
  `::paneKindTakesPrecedenceOverLocalOverride`.
- `panes.open-view-arbitrarily` — **[GAP]** (#4722) any pane can be set to any view mode (source /
  words / entities / claims / graph / inspector) directly, without routing through a
  document selection. Today there is no way to open an entity or claim view arbitrarily in
  a window.
- `panes.compose-three-plus` — **[GAP]** (#4724) a window supports three or more panes, and any
  pane may hide its image while another shows it.
- `panes.visibility.derived-from-list` — **[OK, 2026-09-18]** (#4525) which content panes show
  (library/preview/reading) is a PURE derivation of `activePaneList.kinds`
  (`PaneVisibility.paneVisibility`, `PaneVisibility.swift`) — not a separate stored Bool per
  pane. The three legacy `@SceneStorage` Bools this used to read are DELETED from
  `ContentView.swift`, so there is nothing left for toolbar labels, View-menu checkmarks, or
  `cyclePaneFocus`'s pane-cycle order to drift out of sync with what the window actually
  renders. Pinned: `WorkspaceLayoutDefaultsTests`
  (`testOnlyTheDeliberatelyChosenSurfacesAreRemembered` — the remembered-Bool inventory is
  chat + layoutMode only, not the three panes) + `ToolbarSurfaceLitStateTests`
  (`paneTogglesLight` — the toolbar reads `paneVisibility`, not a Bool).
- `panes.builtin.stable-ids` — **[OK, 2026-09-18]** a built-in workspace's leaf ids are STABLE
  across every access (same `PaneList` value every time `BuiltInWorkspaceLayout.read.panes` is
  read), not freshly random each time. `PaneNode.stableLeaf`/`.stableSplit` (`PaneList.swift`,
  `UUID(stableName:)`, MD5-based) replace the plain `.leaf`/`.split` factories in every built-in
  composition (`BuiltInWorkspaceLayout.swift`); a leaf's name is `"\(rawValue).<role>"`, unique
  within a case and across cases. Without this, navigating away from and back to a built-in (or
  a relaunch reseeding against it) silently lost a dragged divider's stored width and orphaned
  `@SceneStorage` keys, because `WorkspaceSplitStack`/`PaneSpec` key that per-instance state off
  a leaf's id. Runtime mutation (`toggling`, `splittingLeaf`'s duplicate, `settingVisible`'s
  appended leaf) still mints fresh random ids — a stable id there would make two toggled-on
  panes of the same kind collide instead of coexisting. Pinned: `BuiltInWorkspaceLayoutTests`
  (stability across two accesses, no id shared between built-ins, `splittingLeaf` still mints a
  fresh id for the new duplicate, `removingLeaf` leaves survivors' ids untouched).
- `panes.split.fraction-not-seeded` — **[OK, 2026-09-18]** a `.fraction`-sized split column
  (`WorkspaceSplitStack`) stays proportional to the CURRENT window size until the user actually
  drags its divider — it is never converted to an absolute-points value just because the window
  happened to render once. Before this, `seedIfNeeded` wrote `fraction × total` into
  `@SceneStorage` on the first `.onAppear`, so a 0.4-fraction column seeded at a 1000pt window
  stayed pinned to 400pt forever, even after the window (or the whole Mac) moved to a very
  different size. Fixed by deleting the eager seed and making the divider's binding computed:
  its getter is the freshly-resolved display value (`WorkspaceSplitStack.resolvedExtents`,
  already unset-aware); its setter — the only thing that ever writes stored state — fires
  exclusively from `ResizableDivider`'s own drag handler. Pinned:
  `WorkspaceSplitStackSeedingTests` (an unseeded fraction re-resolves proportionally across two
  different totals; a real stored override still wins regardless of total).
- `panes.split.peers-open-even` — **[BROKEN]** (#4849) (retagged 2026-09-19 from the maintainer's own
  test session — was **[PARTIAL]**; #4849) confirmed live, not merely unconfirmed: in
  Transcribe the three columns above the film strip are NOT balanced — the first preview's
  image overflows into the second column. **The lesson, stated plainly**: the pinning tests
  below passed and this behavior still failed on screen, because they are pure sizing-math
  functions — none of them mounted a pane or rendered a real Transcribe workspace. A green test
  proved the math is right for the inputs it was given; it never proved those are the inputs a
  real pane produces. The rule stated precisely: when a horizontal split has 2,
  3, or 4 SIBLING peer panes and the user has not yet dragged a divider, the columns open
  EQUAL — each is 1/n of the row. A user's drag still wins afterwards, same as
  `panes.split.fraction-not-seeded` above. A deliberately UNEQUAL built-in layout (for example
  a narrow Library navigator beside wider content) is not a peer split and keeps its own
  specified weights — the even rule is the default for PEERS, not a blanket override of every
  split. Fixed: siblings with no explicit fraction or extent are now identified as PEERS and
  share what the explicit ones leave, evenly, for 2/3/4 peers alike, in a pure function tested
  at each count; a deliberately weighted pane keeps its weight, and a stored drag still wins.
  `WorkspaceSplitStack` gained a third stored divider slot so four peers have the three
  resizable columns they need — additive, existing stored layouts read exactly as before. **Two
  things recorded, not treated as follow-on bugs:** the Read workspace's top-level split had no
  weight on either side and came out 40/60 under the old fallback; under the peer rule it is
  now an even 50/50 (Read's own inner 0.4 split, and every other built-in, resolve unchanged).
  And **a pin with MORE THAN ONE peer in the same split does NOT divide evenly** — a known,
  tested limitation, not an oversight: the pin's own points aren't known at this position-only
  sizing step, so its non-flexing peers divide the WHOLE total, not total-minus-pin. No
  built-in layout hits this shape today. PARTIAL rather than OK for the same reason as the
  strip-extent behavior above: verified against the sizing math, not a rendered pane. Pinned:
  `WorkspaceSplitStackSizingTests.peersOfEveryCountOpenEqual`,
  `.mixedSplitKeepsExplicitWeightAndSharesTheRest`,
  `.pinnedSplitKeepsItsPointsAndItsOnePeerFlexesExactly`,
  `.pinnedSplitWithMultiplePeersIsAKnownLimitation`, `.storedDragWinsOverPeerDefault`,
  `.noPeersKeepsEveryExplicitPreference` (same file/suite as above).
- `panes.strip.fixed-extent-is-content-not-whole-pane` — **[BROKEN]** (#4848) (retagged 2026-09-19 from
  the maintainer's own test session — was **[PARTIAL]**; #4848) confirmed live, not merely
  unconfirmed: the Transcribe film strip is still too short — no drag bar exists between it and
  the panes above either (a related, separate finding, C1). **The lesson, stated plainly**: the
  pinning test below passed and this behavior still failed on screen; the commit's own note
  already said "not yet seen on screen: no preview render was possible" — that caveat was
  correct, and the maintainer's test is exactly the render it was waiting on. A HARD-pinned pane
  extent
  (`PaneConfig(paneExtent:)`) describes the visible CONTENT the user is meant to see — a strip
  of page icons, say — not the whole pane including its own head and footer chrome. Fixed:
  `72` still means the visible icon strip, unchanged in the built-in layouts; the sizing layer
  now adds the pane's own chrome on top, summed from the SAME metrics the pane head and mini
  toolbar render at (no second magic number), scoped to Library leaves only. Stored drag state
  is still ignored by this addition, as before. PARTIAL rather than OK: the commit's own note
  says "not yet seen on screen: no preview render was possible" — the fix is verified against
  the sizing math, not against a rendered pane. Pinned:
  `WorkspaceSplitStackSizingTests.libraryStripExtentAddsChrome` (file
  `fichero/Tests/Unit/general/Models/WorkspaceSplitStackSizingTests.swift`, suite
  `WorkspaceSplitStackSizingTests`).
- `panes.split.minimap` — **[GAP]** (#1932) a split pane can act as a minimap of another pane's
  content — especially the WebKit/KG graph view, where a small secondary pane shows an overview
  of the whole document/graph while the main pane is zoomed in. Splitting and side-by-side
  comparison themselves are already covered above (`panes.split.focused-only`,
  `.independent-mode-per-pane`, `.fraction-not-seeded`) — this behavior is specifically the
  MINIMAP relationship between two panes, not plain splitting. Distinct from
  `NavigatorMiniMap.swift` (`Views/Preview/ImageViewer/`), which is an image-viewer zoom
  navigator inside a single pane (`preview-magnifier.md`'s territory) — not a second PANE
  showing an overview of a first one. Not built.
- `panes.options-per-pane` — **[OK]** (#5233, #4689) (→ #5280, ruled 2026-10-01) each pane remembers its
  own filter and metadata settings: two panes of one kind set different values and neither
  overwrites the other, and both survive a relaunch. A new pane starts from the last choice made
  anywhere, as a new Finder window does (`PaneStorage`: a pane-id → value map beside the shared
  value; pane leaf ids are saved with the pane list). Built so far: the Library's Metadata
  attributes, content lines and Show kind (05c3641ad); the Preview's layer toggles (ef8bc076d);
  the Library's column visibility, sort by folder, dates lozenge and entity-kind filter (pinned by
  `fichero/Tests/Unit/general/Views/Library/LibraryOptionsPerPaneTests.swift`, which drives the real
  wrapper in two hosted panes and reads it back as a relaunch; the kind filter answers the hidden-kinds question above: per pane, and the Inspector
  follows the last change made). *Test:* `fichero/Tests/Unit/general/Views/Library/LibraryOptionsPerPaneTests.swift::testTwoPanesKeepTheirOwnValueAndBothSurviveARelaunch`, `::testANewPaneStartsFromTheLastChoiceMadeAnywhere`. *Left, now `panes.options-per-pane-still-shared`:* still per window: the table's column order and widths
  (`TableColumnCustomization`); still app-wide: icon scale, canvas colour-by and arrangement, the
  magnifier and loupe, and the Reader and Inspector toggles.
- `panes.options-per-pane-still-shared` — **[GAP]** (#5233, #4689; app) split from `panes.options-per-pane` (manager
  2026-11-27 retag); what that line left: per pane, the table's column order and widths (`TableColumnCustomization`,
  per window today), and icon scale, canvas colour-by and arrangement and the Reader and Inspector toggles (app-wide
  today). Not built.

### B. Cross-pane zoom & magnifier state

> SCOPE (creative-director, 2026-09-17): the magnifier/loupe ITSELF is a **Preview / source**
> feature — how it tracks the pointer, magnifies, parks and resizes belongs to
> [[preview-magnifier]], not here. What is a PANE concern is only how that state behaves across
> MORE THAN ONE pane: whether each pane holds its own, and whether they sync. This spec owns the
> plumbing; the preview spec owns the instrument.

- `panes.magnifier.per-pane-open-state` — **[OK]** (#5015, #4725) each pane's magnifier opens and closes
  independently — one pane magnified while another is not. (Pane-scoped state; the magnifier's
  own behavior is `preview-magnifier`.)
  *Built under `magnifier.per-pane-switches` (`preview-magnifier.md`):* the magnifier's and the loupe's switches are
  kept per pane (`@PaneOnlyStorage`), and the menu acts on the focused pane. *Test:*
  `fichero/Tests/Unit/general/Views/PreviewMagnifierPerPaneShapeTests.swift::testThePreviewKeepsItsSwitchesPerPane`,
  `::testTheMenuActsOnTheFocusedPaneNotASharedFlag`.
- `panes.zoom.sync-across-panes` — **[GAP]** (#4726) when synchronization is on, zoom/magnification
  in one pane drives the corresponding region in the others (original ↔ words), so the loupe
  is shared; sync is toggleable, off by default. This is the ONE genuinely cross-pane magnifier
  behavior — it cannot live in the preview spec because it is about panes relating to each other.
- `panes.words.fill-bounding-box` — **[GAP]** (#4728) on request, transcribed words expand to fill
  their segment's bounding box, occupying the same geometry as the underlying ink. Owned by
  `segment-representations` (the `text` representation rendered into the segment anchor); listed
  here only because it is observed in a pane.

### C. Unified entity ↔ claims view system

- `panes.kg.one-view-system` — **[BROKEN]** (→ #4705 increment 3) the entities view and the claims view are the
  same pane-system view, sharing selection grammar, split, magnifier, and workspace
  persistence. Today they are separate implementations that behave differently.
- `panes.kg.library-change-resets` — **[OK]** (fixed 5b709aca0) switching the active library
  resets the claims AND entities tables to the new library's data — Claims key `.task` on a
  composite `library|folder` key and rebuild the cached model on a library switch; Entities
  key on `ObjectIdentifier(store)`. Pinned: `ClaimsLibraryReloadKeyTests`
  (`fichero/Tests/Unit/general/Views/Library/ClaimsLibraryReloadKeyTests.swift`).
- `panes.entity.sources-pane` — **[GAP]** (#4729) an entity pane can show **all source pages** the
  entity appears on — scroll through them, see the same name across four documents, judge
  whether it is one person. (An entity is a name; its statements/sources are where it
  lives — see `kg-entity-inspector`.)
- `panes.claim.sources-pane` — **[GAP]** (#4730) a claim (or a page's set of claims) can show its
  source pages in a preview pane, each anchored to the passage.
- `panes.inspector-always-visible` — **[GAP]** (#1199) the inspector is a stable, always-present
  rightmost pane across every view (library, reading, KG graph, workflow) — never hidden, never
  replaced by a takeover. Not built: `.inspector` is a PLACEHOLDER kind today, not a real leaf
  (`panes.head.kind-switcher-everywhere`'s own text: "placeholder kinds (`.inspector`, `.chat`)
  stay out of the list until they are real leaves"); the spec's own Migration order already names
  "Inspector as a `PaneKind`" as a planned step (§Migration item 3) — this behavior is that
  step's acceptance criterion, not new scope.
- `panes.inspector-chrome-icon-tabs` — **[GAP]** (#1854) every right-hand inspector surface
  (document inspector, WebKit/KG view, image/preview) renders its tabs as a compact SF-Symbols
  icon tab-bar (Xcode-style) with a centered "No Selection" placeholder when nothing is selected,
  rather than each surface inventing its own chrome. Pure presentation, not a content change —
  distinct from `panes.inspector-always-visible` above (whether the inspector exists at all vs.
  how its own tabs look once it does).

### D. Workspaces

> **One word, one meaning (owner 2026-11-21; `research.md` section I).** In this spec, and in everything a person
> reads, a **workspace** is a window's saved pane layout: the Workspaces menu, the five built-ins, Save Current as
> Workspace…. The folder marked `is_workspace` that holds a line of research, and the chat saved as one, are a
> **research folder** and belong to `research.md`. `panes.workspace.crud-contract` below is about that folder's
> curated items, not a layout; it keeps its id and its tests here and is the same routes
> `research.workspace-curated-items-crud` names (that line said not built until 2026-11-21; it is built).
> `panes.workspace.save`, `panes.workspace.reopen` and `workspaces.persist-applied-list` are the layout.

- `panes.workspace.crud-contract` — **[OK]** (verify-close candidate; TL-2's original ask, filed
  before this backend existed) a workspace's `curated_items` support atomic add/remove/reorder
  and resolve their aliases to full objects, library-canonical (never copied). Built:
  `PATCH /{doc_id}/workspace` (`documents.py:997`) and `GET /{doc_id}/workspace/items`
  (`documents.py:1015`, resolving `curated_items` via `_normalize_curated_items`) both exist.
  Pinned: `test_routes_documents_workspace.py::test_workspace_patch_add_remove_reorder_items`,
  `::test_workspace_items_resolve_document_alias_targets`,
  `::test_list_workspaces_returns_only_workspace_docs`,
  `::test_document_and_agent_workspaces_have_distinct_endpoints`.
- `panes.workspace.save` — **[PARTIAL]** "Save Current as
  Workspace…" captures the REAL pane composition, not a lie: `WindowLayoutSnapshot.paneList:
  PaneList?` (`WindowWorkspace.swift`) is set to `activePaneList` (`captureLayoutSnapshot`,
  `ContentView+LayoutChooser.swift`) — this was the field that was missing (§"Existing
  machinery"'s "model split" debt); pinned by
  `WindowWorkspaceTests.testSnapshotCarriesTheAppliedPaneListThroughJSON` (round-trip incl.
  leaf ids). REMAINING (#4731): sync-toggle state and a live selection-scope snapshot beyond
  `PaneScope.documentId` are not captured — deliberately out of scope for this increment
  (spec §"Resolved 2026-09-15": save = layout only, by design), tracked as a real backlog
  item rather than closed as won't-fix.
- `panes.workspace.reopen` — **[OK]** applying a saved workspace assigns its `paneList` to
  `activePaneList` (`applyLayoutSnapshot`) — before this fix it never touched `activePaneList`
  at all, so applying a saved workspace changed nothing visible. An OLD snapshot (saved before
  this field existed — a brand-new coding key, so old JSON simply lacks it) decodes with
  `paneList == nil` and applies as the Read default, logged rather than crashed. A PRESENT but
  MALFORMED value (the SF10 adversarial-review finding) also degrades to `nil` — via a local
  `try?` around the one field's decode inside `WindowLayoutSnapshot.init(from:)` — rather than
  throwing out of decode and voiding the ENTIRE saved-workspace catalog
  (`WindowWorkspaceCatalog.decoded(from:)` swallows any throw from a member's decode to `nil`
  for the whole catalog). Pinned: `WindowWorkspaceTests`
  (`testAnOldShapeSnapshotDecodesWithPaneListNil`,
  `testASnapshotWithMalformedPaneListDataStillDecodesWithPaneListNil`,
  `testOneWorkspaceWithMalformedPaneListDoesNotDeleteTheRestOfTheCatalog`).
- `workspaces.persist-applied-list` — **[OK, 2026-09-18]** the applied `PaneList` survives a
  relaunch: EVERY writer of `activePaneList` (`setPaneVisible`, `applyWorkspaceLayout`, a
  saved-workspace apply, `splitFocusedLeaf`, pane-head close/kind-switch) ends by calling
  `PaneVisibility.paneListDidChange()`, the ONE funnel, which remembers the composition via
  `WorkspaceLayoutDefaults.rememberPaneList` (a JSON-encoded `UserDefaults` key, kept OUTSIDE the
  Bool-only `WorkspaceLayoutDefaults.Key` enum since it's a different shape). `ContentView.
  activePaneList`'s seed reads it back — `WorkspaceLayoutDefaults.rememberedPaneList() ??
  BuiltInWorkspaceLayout.read.panes` — falling back to Read when nothing was ever remembered.
  Pinned: `WorkspaceLayoutDefaultsTests`
  (`testRememberedPaneListRoundTripsThroughUserDefaults`,
  `testNoRememberedPaneListReturnsNilSoTheCallerCanFallBackToRead`,
  `testThePaneListSeedIsWired`, and the structural guardrail
  `testEveryActivePaneListWriterCallsTheOneFunnel` — every known mutation site is followed by
  `paneListDidChange()` within a few lines — a new writer that skips it fails this test by name).

### E. Default layout & chat placement

- `panes.layout.mail-default` — **[OK]** (seed built 2026-09-16, dfa937946; pinned `BuiltInWorkspaceLayoutTests`) a fresh window now
  seeds a real built-in `PaneList` — `activePaneList` defaults to **Read** — so the window always
  opens in a composed workspace via the F7 path (no more nil-defaulted legacy fallback). The specific
  *Mail-style* composition below is **superseded as the seed by Read** (library+reader beside a
  full-height preview); the sidebar+chat left column and full-height right source hold, but the exact
  centre split described here is the Browse/Read arrangement, not a distinct "Mail" default. Pinned:
  `BuiltInWorkspaceLayoutTests` (Read is the default; one library leaf over reader, beside preview).
- `panes.chat.below-sidebar` — **[PARTIAL]** (→ #4705 increment 6) the chat history and its input live in the left
  sidebar beneath the folder tree, in a collapsible split region; the input is attached to
  the chat history. *Built (checked 2026-11-21; this line said the prompt sat under the image, which is no longer so):*
  the one chat mount is below the tree with its composer under its messages
  (`ContentView.sidebarContent`, `Views/Shell/ContentView/Layout/ContentView+SidebarLayout.swift:53-78`; `chatSurface`,
  `Views/Shell/ContentView/Layout/ContentView+PaneSpecs.swift:478-488`), and stands alone when the tree is hidden.
  *Not built:* chat as a kind a pane can be switched to (`PaneSpec.Kind.selectableKinds` leaves `.chat` out,
  `m2p.chat-single-mount`); no test of the placement beyond `fichero/Tests/Unit/general/Views/ChatMountTests.swift`.
  Research stays here (owner 2026-11-21): it gets no window of its own; the chat's chrome is `research.ux.chat-head-and-bar`.
- `panes.chat.collapsible-split` — **[PARTIAL]** (→ #4705 increment 6) the sidebar↔chat divider drags to resize and
  collapses the chat region when only navigating. *Built (checked 2026-11-21):* the divider resizes and its height is kept
  per window (`ResizableDivider`, `ContentView+SidebarLayout.swift:57-63`); the region is shown and hidden by the
  Sidebar/Chat pair. *Not built:* collapsing by dragging the divider to the bottom.
- `panes.library.horizontal-icon-strip` — **[BROKEN/GAP]** (#4732, #1856 — now folded onto this
  milestone, same duplicate request) the library browser renders as a
  horizontal thumbnail strip (icon/list, Mail message-list style) at the top of the centre
  column ("I want the icon view back — horizontal, like in Mail"). #1856 additionally frames
  this as a display-mode alongside grid/list/table/map (`LibraryView+DisplayModes.swift`,
  `LibraryView+TableMapViews.swift`) with its own toolbar/View-menu toggle and per-window
  `@SceneStorage` — the same capability #4732 already tracks here, not a second one.
- `panes.reader.one-or-two-below-browser` — **[GAP]** (#4733) below the browser strip sit one or two
  readers (transcription / summary / metadata), driven by the browser selection.
- `panes.source.full-height-right` — **[OK]** (#4734) the source image occupies the full-height
  right column by default.
  *Built under `panes.layout.mail-default`:* the default workspace, Read, is the Items list over the Reader beside the
  Source at the row's full height. *Test:*
  `fichero/Tests/Unit/general/Views/Shell/BuiltInWorkspaceLayoutTests.swift::readIsLibraryOverReaderBesidePreview`.

### F. Maintainer test, 2026-09-19 morning

Live-build findings from the maintainer's own test session (ten screenshots), paraphrased —
paired with the `panes.strip.fixed-extent-is-content-not-whole-pane` /
`panes.split.peers-open-even` retags below, since both are the same "tested against sizing
math, not a mounted pane" lesson.

- `panes.visibility.hide-show-round-trip` — **[OK]** (#5027) hiding a kind keeps the
  hidden leaves in `PaneList.hiddenPanes` (outside `nodes`, so counts and the renderer ignore
  them); showing the kind puts the SAME pane back (id, size, kind, style) at its old top-level
  index. A pane that sat inside a split returns at the end of the row, same id and config.
  Pinned by `PaneHideShowRoundTripTests`. Left: restoring into the original split; any other
  edit of the list (close, split) drops the stash.
  *Test:* `fichero/Tests/Unit/general/Models/PaneHideShowRoundTripTests.swift::testHideThenShowReturnsTheSameList`,
  `::testAMiddlePaneComesBackInTheMiddle`, `::testAPaneHiddenFromASplitReturnsWithItsIdAtTheEnd`. What is left is now
  `panes.visibility.hidden-pane-returns-into-its-split`.
- `panes.visibility.hidden-pane-returns-into-its-split` — **[GAP]** (#5027; app) split from
  `panes.visibility.hide-show-round-trip` (manager 2026-11-27 retag); what that line left: a pane hidden from inside a
  split returning into that split; the hidden panes surviving another edit of the list (a close or a split drops them
  today). Not built.

- `panes.model.per-pane-scope-and-kind-unread` — **[BROKEN]** (#4887) the pane MODEL already
  carries per-pane fields — `PaneScope` (`libraryId`, `documentId`, `folderId`) and
  `PaneConfig.libraryContentKind` (both `fichero/fichero-core/Sources/FicheroCore/Panes/PaneConfig.swift`) — but nothing
  in the LIVE rendering reads them. Verified on disk: `PaneConfig.libraryContentKind`
  (`PaneList.swift:79`) is written at `init` and read in exactly one place outside its own
  struct — `WorkspaceLayoutPreview.swift:95`, a layout-preview thumbnail label, never the live
  `LibraryView`. `LibraryView` keeps its OWN, separate `@State var libraryContentKind`
  (`LibraryView.swift:337`), which only takes effect when `effectiveContentKind`
  (`LibraryView+ContentBranches.swift:176-181`) falls through to it for `.documents`; whenever
  a KG collection is selected, `effectiveContentKind` switches on `contentCollection` instead.
  `contentCollection` (`LibraryView.swift:22`) is passed from the ONE production
  `LibraryView(...)` construction site (`ContentView+Navigation.swift:39-47`), fed by
  `sidebarContentCollection` (`ContentView+StateLayout.swift:133-138`) — a WINDOW-scoped
  property driven by `selectedKnowledgeKind`, also window-scoped. `PaneScope.libraryId`
  (`PaneList.swift:53`) has zero reads anywhere outside its own init — every actual
  library-scoping read in the app goes through `windowState.libraryId`
  (`Models/WindowState.swift`), one window-scoped value, grepped across the whole `Views/`
  tree. **Net effect: every Library pane in a window follows ONE window-wide sidebar
  selection** (content kind and library alike) — the per-pane fields the model already
  declares are decorative. This is the DESIGN ROOT behind, at least in part,
  `panes.split.changing-one-leaf-kind-changes-whole-column` and
  `library.modes.persists-until-changed` (`library-view-modes.md`) below, and is the
  prerequisite `panes.library.not-linked-to-each-other` /
  `panes.library.explicit-link-to-one-preview` / `panes.library.drag-to-connect` depend on —
  panes cannot be linked or unlinked while their live state is one window-wide value with no
  per-instance seam wired to the model field that already exists for it. Not built.
- `panes.transcribe.strip-has-no-drag-bar` — **[OK]** (#4876) the Transcribe workspace has no
  draggable divider between the bottom film strip and the panes stacked above it — every other
  split in the pane system is a real `ResizableDivider`; this boundary is not. *Built since (2026-09-20):* a strip's extent is a default, not a pin: a `.fixed` child takes a stored drag (`WorkspaceSplitStack`).
  *Test:*
  `fichero/Tests/Unit/general/Models/WorkspaceSplitStackIdentityTests.swift::everyPaneExtentLeafResolvesToFixedSizing`,
  `::resolvedExtentsHonoursAStoredOverrideForAFixedChild`. The tests read the sizing, not a drawn divider.
- `panes.transcribe.horizontal-two-rows-vertical-strip-left` — **[GAP, RULED]** (#4877) the
  workspace currently named "Transcribe · Tall" is wrong; the maintainer's ruling renames and
  reshapes it to **"Transcribe Horizontal"**: TWO ROWS, with a VERTICAL film strip on the
  LEFT — the layout for working on a scroll (a long, narrow document). Supersedes the
  "Transcribe · Tall" row in §"The built-in workspaces" table above. Not built as ruled.
- `panes.browse.library-narrow-left` — **[GAP, RULED]** (#4877) the Browse workspace's Library
  pane should be narrow, docked to the left edge — not the wider icon-strip composition the
  table above currently states. Not built as ruled.
**Compare, by the one name (2027-01-01, #9543).** The `panes.compare.*` lines below head each column with the
reading's short name from `../source/readings-and-runs.md` (`runs.name.one-rule`). Which readings can be set side by
side (any two to four, on one pass or not), how their lines are paired, and the agreed, differing and unpaired marks
are `runs.compare.any-two-across-readings` and `runs.compare.agreed-and-differing` (#9556); the way in from any list is
`runs.compare.compare-with-from-any-list` (#9557).

- `panes.compare.two-images-plus-inspector` — **[GAP, RULED]** (#4877) the Compare workspace
  should be two columns of images side by side, plus the Inspector as the third element —
  replacing the current composition's reading pane. Not built as ruled.
Compare shows which reading is best (owner 2026-12-21, #8387; related #8348 three readers, #8342 model cards; DRAFT). Owner: "it's hard to know which is the best hand." Today Compare on a page shows two identical Source Read panes of the same image and one Reader pane with one reading: no reader name, no second reading, no agreement or score.

- `panes.compare.one-column-per-pass` **[GAP]** (#8387) — one column per reading pass on the page, each headed with the reader (model, where it ran, device, date, cost) and line-aligned to the page's lines. Test (to write): test_compare_columns_name_their_readers_8387: two passes on a page give two columns with reader names.
- `panes.compare.disagreement-and-score` **[GAP]** (#8387) — disagreements are marked per line, with the agreement between passes as a percentage, and CER and WER against a checked pass when one exists. Test (to write): test_checked_pass_gives_cer_per_column_8387.
- `panes.compare.ranking-and-use-reader` **[GAP]** (#8387, #8373, #8383, #8342) — a ranking for the page and for the folder ("best so far: X, CER n%, on k checked pages") and one click to use that reader for the folder's recipe step. Test (to write): test_folder_ranking_matches_page_scores_and_use_reader_sets_the_step_8387.
- `panes.compare.pass-picker-one-image` **[GAP]** (#8387) — a pass picker chooses which readings sit side by side, and the image appears once. Test (to write): test_pass_picker_and_single_image_8387.
- `panes.compare.line-finding-faults-visible` **[GAP]** (#8387) — a line-finding fault seen on the same page (a round stamp taken as lines 37 to 38, small margin pieces as lines 10, 12 and 29, a reading order that jumps diagonally 33 to 37) is visible in the aligned columns, not hidden by them. Test (to write): test_aligned_columns_show_line_finding_faults_8387.

- `panes.builtin.read-unchanged` — **[OK]** the Read workspace (`[ library(docs,table) ·
  reading ] beside preview(image)`, §"The built-in workspaces" table above) is right as built;
  the maintainer confirmed it on screen and ruled it should not be touched. Pinned:
  `BuiltInWorkspaceLayoutTests` (Read composes exactly ONE library leaf, per the table above).
- `panes.split.changing-one-leaf-kind-changes-whole-column` — **[OK]** (#4878) splitting a
  Preview pane into two and changing the BOTTOM pane's kind to Library changes the ENTIRE
  column, not only the bottom pane, and the pane footers stack (screenshot 8.30.25). Seen on
  screen this morning; expected is that changing one split half's kind changes only that pane.
  Prerequisite: `panes.model.per-pane-scope-and-kind-unread` above — a pane's kind/content
  cannot be independent of its siblings while the live state one window-wide value drives is
  the thing changing.
  *Built since (2026-09-20):* `PaneList.changingLeafKind` changes the one leaf it is given, in a split of a split too.
  *Test:*
  `fichero/Tests/Unit/general/Models/PaneListIdentityTests.swift::changingTheDuplicatesKindAfterASecondSplitIsIsolated`,
  `fichero/Tests/Unit/general/Views/Shell/BuiltInWorkspaceLayoutTests.swift::changingLeafKindIsPerPane`. The tests
  read the pane list, not a rendered column; the stacked footers are not tested.
- `panes.library.narrow-pushes-content-off-edge` — **[OK]** (#4966, #4879) narrowing the left
  Library pane pushes its content off the left edge of the window instead of reflowing/
  shrinking it to the new width (screenshot 9.11.46). Seen on screen this morning.
  *Built since:* the Icon grid's slot is clamped to the pane's width
  (`LibraryView.iconGridItemBounds(scale:paneWidth:)`, `iconColumnCount`). *Test:*
  `fichero/Tests/Unit/general/Views/Library/IconGridNarrowPaneTests.swift::testANarrowPaneShrinksTheSlotRatherThanOverflowing`,
  `::testClampedBoundsNeverExceedThePaneWidth`.
- `panes.chrome.head-and-footer-not-shared` — **[BROKEN]** (#4880) pane head bars and pane
  footer bars do not share one component: the Library's head/footer are slightly taller than
  Preview's and Reader's, and the Library's kind chooser has no down arrow while Preview's and
  Reader's do (screenshot 9.12.08). Seen on screen this morning; expected is one shared
  component so height and affordances are tuned in one place.
- `panes.preview.pdf-click-reloads` — **[BROKEN]** (#4558) in a PDF, clicking something reloads
  the Preview rather than moving within the already-loaded document. Reproduced again this
  morning (see #4558's existing symptoms 2/3 and root-cause hypothesis).
- `panes.library.not-linked-to-each-other` — **[GAP, RULED]** (#4881) opening something in one
  Library pane does not change another Library pane — true today because no cross-library-pane
  linking mechanism exists at all (every Library pane resolves its own selection
  independently). The maintainer's ruling (2026-09-19) confirms this is the CORRECT behavior
  going forward, not a gap to close by adding cross-linking — but no test pins the independence
  as a deliberate invariant today (untested-true, not untested-broken), so this stays GAP until
  a pinning test exists; the gap that needs BUILDING is the explicit linking D2/D3 below
  describe, not removing this independence. Prerequisite:
  `panes.model.per-pane-scope-and-kind-unread` above.
- `panes.library.explicit-link-to-one-preview` — **[GAP, RULED]** (#4881) the maintainer needs
  one Library pane linked to one Preview pane, and a second Library pane linked to a second
  Preview pane, such that changing the source shown in one linked pair never changes the
  other. No such linking mechanism exists today — see `panes.model.per-pane-scope-and-kind-
  unread` above for the verified reason: `PaneScope.libraryId` exists on the model but nothing
  reads it to establish or display a link between two panes. Related:
  `panes.split.each-pane-its-own-document` (#2422, content independence within one split) and
  #4666 (color-coding a linked group, the visual half).
- `panes.library.drag-to-connect` — **[GAP, DESIGN]** (#4881, #4666) proposed by the
  maintainer, not decided: drag an item from a Library pane onto a Source pane to open it
  there AND connect the two panes; the same gesture for an Inspector entity or claim. A light
  color shows an active connection. Prerequisite: `panes.model.per-pane-scope-and-kind-unread`
  above. Open questions, listed not decided: how a connection is broken or re-targeted; whether
  a Library can be linked to more than one Preview at once; whether the connection persists in
  a saved workspace; how the color assignment avoids clashing across more than a few
  simultaneous links.

- `panes.environment-boundary-covers-every-hosted-pane` — **[PARTIAL]** (#4682, #4897) every applied
  pane's hosting boundary injects the FULL set of window/app `@Environment`/`@State` objects a
  pane subtree might read, not a hand-picked subset per boundary. Built:
  `WindowEnvironmentModifier` (`f88a031e8`) is now the ONE shared list applied at all three
  hosting boundaries (`PaneSpec`, `ContentView+Navigation`, `ContentView+RootLayout`) —
  previously each boundary hand-picked its own list, and `WorkflowStore` was missed by all
  three. It was broken TWICE before this: first, a pane leaf's re-injection was missing
  entirely (`07e712157`, launch crash); then even after boundary-by-boundary re-injection
  landed, the three boundaries' hand-picked lists still disagreed (`f88a031e8` unified them).
  PARTIAL because nothing tests either fix: no automated test mounts a pane subtree at any of
  the three boundaries and asserts every environment object it might read resolves without a
  trap — a `Mirror`-based reflection test comparing `WindowEnvironmentModifier`'s property list
  against `ContentView`'s own list would catch "forgot to add a new one" but NOT "the object
  doesn't actually resolve when a real pane is hosted," since that failure is in SwiftUI's real
  AttributeGraph resolution, not in a property list's contents. The test must build (or mount)
  a real pane view at each of the three boundaries with the shared modifier applied and assert
  no trap when reading each environment object — a reflection-only test would keep passing if a
  boundary silently stopped applying the modifier at all.
- `panes.scene-roots-carry-a-fallback-environment` — **[PARTIAL]** (#4897) every top-level
  `Window`/`WindowGroup` scene root that can reach workflow-execution UI carries a fallback
  `WorkflowExecutionObserver`, not only the scenes someone remembered to wire. Built:
  `54e01872f` added the fallback to the five scene roots that lacked it (About, Feature Tier
  Legend, Install Tools, Document, Language Coverage). PARTIAL because nothing tests it: no
  test instantiates each scene root view and asserts it resolves the observer with or without
  the app's own injection. The test shape that WOULD catch a regression: an
  `NSHostingController`-based test per scene root, built once WITHOUT the app's own
  `.environment(appExecutionObserver)` (asserting the fallback alone is enough) and once WITH
  it (asserting no duplicate/conflicting instance) — narrower than a full app launch, no scene
  restoration needed. A pure structural/reflection test over `FicheroApp.swift`'s scene bodies
  (every `Window`/`WindowGroup` applies the modifier) would catch "forgot to wire a new scene"
  but not "the fallback itself fails to resolve when actually hosted."
- `panes.toolbar-inspector-survive-restored-scene-state` — **[PARTIAL]** (#4774, #4897) the toolbar and
  inspector, which do NOT inherit their hosting window's environment the way an ordinary pane
  subtree does, must read `WorkflowExecutionObserver` optionally rather than trapping when a
  RESTORED scene (a relaunch with saved window state) mounts them before the window's own
  injection completes. Built: `48498334c` made five sites
  (`StatusIslandToolbarItem`, `ActivityStatusToolbarItem`, `ArtifactsInspectorPane`,
  `ArtifactEntityViews` ×2, `WorkflowInspector`) read the observer as optional. It was broken
  once: the crash reproduced only with an actual restored document-selection scene state, ~25s
  after a relaunch — not on a cold launch with no saved state, which is why the fix's own commit
  says it was never build-verified by the automated gate, only reproduced by hand in Xcode.
  PARTIAL because nothing tests it, and this is the hardest of the three panes fixes to test:
  a `Mirror`/reflection test cannot see this failure at all (it is a `.toolbar`/`.inspector`
  environment-non-inheritance property of AppKit/SwiftUI, not a missing property), and even a
  narrow `NSHostingController` test would need to reproduce actual scene RESTORATION (saved
  window state from a prior launch), not just a fresh mount — the test shape that would catch a
  regression is a genuine relaunch-with-restored-state test (an XCUITest or a state-restoration
  test harness), not a lighter substitute.

### G. Pane chrome: one pane menu, linked panes (ruled 2026-10-04)

> **Ruled by the maintainer, 2026-10-04.** There is too much window chrome. As iTerm does, most
> per-pane controls move into **one pane menu**, opened from the pane head's **+** or by
> right-clicking the pane head. It holds split, close, the pane-kind picker, the view mode, "What
> to show", pin, and **Link**. Linking two panes (Link… in one, then the other) gives both the
> same light tint, and they follow each other's zoom, position, page and magnifier, in page
> coordinates; unlinking is in the same menu. This settles the design of the maintainer's
> earlier "drag to connect" proposal (`panes.library.drag-to-connect`, rulings of 2026-09-19).
> The breadcrumb shows only on a pinned pane, where it says something the window toolbar does
> not. This section also answers this spec's open question "Sync granularity" (a link group).
>
> **Before and after, a Preview head (the maintainer's example).** Before, an unpinned Preview
> head reads `[more] [close] [kind ▾] [↑ ‹ 1/2 ›] [paderov-mm10 › 00000013.jpg] [edit] [zoom] [pin]`
> while the window toolbar already shows `00000013.jpg`. After, it reads
> `[kind icon] [↑ ‹ 1/2 ›] [pin] [+]`:
>
> | Control today | Where it is today | After |
> |---|---|---|
> | more (overflow) | `PaneHead.swift` controls capsule, folds when narrow | **retired**: the pane menu is the one overflow |
> | close ✕ | identity capsule, `PaneHead.swift:156-185` | **pane menu** (Close Pane; ⌘W-style shortcut kept) |
> | kind ▾ | `PaneKindSelector.swift:15` | **pane menu** (Show In This Pane ▸); the head keeps only the kind's icon as a label |
> | ↑ up to parent, ‹ 1/2 › page stepper | `PreviewHeadSelectorGroup`, `PreviewHeadControls.swift:14-84` | **stays** on the head: it is navigation used constantly |
> | breadcrumb | breadcrumb capsule, `PaneHead.swift:194-224` | **hidden unless the pane is pinned** |
> | edit (Edit Segments) | `PreviewHeadLensControls.swift:113-123` | **pane menu**, inside What to show (where it already also sits, `ReaderToolbar.swift:236-241`) |
> | zoom (zoom-controls toggle ⌘⌥E) | `PreviewHeadControls.swift:170-188` | **pane menu** (View ▸ Zoom Controls; shortcut kept) |
> | renditions ▲▼ and menu | `PreviewHeadControls.swift:139-217` | **pane menu** (Rendition ▸); swipe up and down kept |
> | pin | `PaneHead.swift:411-430` | **stays** on the head, and is also in the pane menu |
> | + (split only today) | `PaneChromeMenu.swift:14` | **becomes the pane menu's button** |
> | What to show (`previewWhatToShow`) | the bottom quiet bar, `ReaderToolbar.swift:217-256` | **pane menu** (What to Show ▸) |

Inventory of today's per-pane chrome (2026-10-04, read from the code):
`PaneHead` (`Views/Shell/PaneHead/PaneHead.swift:28`, bar height 40, `PaneHeadMetrics` :495-512) is
the one head, used by Library (`LibraryView+PaneHead.swift:54`), Preview
(`ContentView+PreviewPaneHead.swift:86-153`), Reader (`ReadingPaneView.swift:465-523`), Chat
(`ChatView+PaneChrome.swift:25`), Segments (`SegmentsPaneView.swift:134,160`) and the workflow
editor (`WorkflowEditor.swift:141`). Footers are not shared: Preview's quiet bar (`ReaderToolbar`
on `MiniToolbar`, image `ZoomableImagePreviewMac+Overlays.swift:128`, PDF
`PDFPageWithToolbar.swift:557-576`, which repeats close, title and pin), the Library's action bar
(`LibraryView+BottomActionBar.swift:43`, its + adds an item), Chat's (`ChatView+PaneChrome.swift:57`,
its + is New Chat); the Reader has none. A right-click on the breadcrumb lists other libraries and
the path (`PaneHead.swift:213-243`); only the Reader head has a whole-head context menu
(`ReadingPaneView.swift:507-521`). Note: `panes.vertical-no-breadcrumb` above says the per-pane
breadcrumb was retired; the code has one again in every head, and the window title and subtitle
also show the path (`ContentView+RootLayout.swift:311-317`).

- `panes.chrome.one-pane-menu` — **[PARTIAL]** (#5435, #7103; ruled by the owner 2026-11-13, placement and button ruled 2026-11-27) every pane head has ONE pane menu,
  at its far left (owner 2026-11-27; it sat at the right end), and right-clicking anywhere on the
  head opens the same menu. Its button is the pane's icon, its name and a menu
  chevron, never a + (owner 2026-11-13), so the head says what the pane is. Its entries, in order: **Show as ▸** (the kind's views, each with its icon,
  the current one ticked: Icon, List, Table, Columns; Sheet, Cards, Timeline, Calendar, Map; Canvas, Space; for
  Source its lenses Read, Segments, Image and "Show folder as"); **Pane ▸** (the kinds: Items, Source, Reader, …,
  each with its icon, the current one ticked); What to Show ▸ (the layers, `layers-on-the-source.md`); **Split Pane ▸**
  (Right, Below); **Focus on Pane** (⌃⌘R: this pane alone, full screen, `panes.focus-mode`; a page also keeps its
  one-click viewfinder in the head's centre, being where it is used most); **Pin Pane** (with a pin icon, filled while pinned); Link… /
  Unlink; **Close Pane** (with its icon). A kind that lacks an entry
  shows it disabled, never a different menu. It replaces, in every head, the ✕ at the left, the kind picker, the
  view picker, the pin button and the bare +. Today the + offers split only (`PaneChromeMenu.swift`), the ✕, kind
  and view pickers sit at the head's left (`PaneHead`, `PaneKindSelector`) and What to show sits in Preview's footer.
  *Built (2026-11-14):* the button is the pane's kind icon with a chevron (no +); the menu, and the head's
  right-click, list Pane ▸ (the kinds, the current one ticked), Split, Focus on Pane (Leave Focus while that pane is in
  Focus), Pin, Close (`PaneMenuEntries`). *Built (#6741):* the head's ✕ and kind picker are gone (`PaneHead.identityCapsule` holds the view
  chooser only); Pane ▸ and Close Pane in the menu replace them, and the two UI tests that clicked the ✕ open the
  menu. *Built (#6741):* Show as ▸ (as View As ▸), Split Right ▸ / Below ▸ as submenus of kinds, and Pin in the menu
  with the head's pin button removed (`panes.head.one-menu-button`). *Built 2026-11-27:* (#7103) the menu button is the head's far left, with the pane's
  icon, name and chevron (`PaneKindSelector` draws `PaneChromeMenu`; `PaneMenuContext`); the view chooser at the left is
  removed, its views being View As ▸; Pin Pane and Close Pane are plain labelled entries with icons. *Built (#6741, 2026-11-28):*
  What a page shows is the bottom bar's Metadata (owner ruling 2026-11-28). *Built (#6741, 2026-11-28):* every pane's menu lists every entry in
  one order, Pane ▸, View As ▸, Pane Options ▸, Split Right ▸, Split Below ▸, Focus on Pane, Full Screen, Pin Pane,
  Follow Focus ▸, Close Pane (`PaneMenuItem`, `PaneMenuEntries.rows`, `PaneMenuOrderTests.oneOrder`); one a kind lacks is
  shown disabled; Follow Focus ▸ stands where Link… was and is disabled until `panes.link.from-the-pane-menu` is built.
  Full Screen is built: a Source page full screen as ⌃⌘R does, another pane focused with the window full screen. Not seen in
  the running app. *Not built:* Follow Focus ▸ and Unlink acting, and a Preview showing a page focused from the menu opening
  the page reader as ⌃⌘R does (it shows the pane alone). *Spec-change:* manager (the menu as built). *Tests:*
  `fichero/Tests/Unit/general/Views/Shell/PaneMenuTests.swift`, `fichero/Tests/Unit/general/Views/Shell/PaneMenuOrderTests.swift`,
  `fichero/Tests/Unit/general/Views/Shell/PaneMenuAtTheLeftTests.swift`.
  *Spec-change (#7041, owner):* the head's LEFT is the pane's icon and name, read "Kind > View" with its down arrow
  (the same control as before); clicking it opens the one menu: Pane ▸ (each kind a submenu of its views, from one list per
  kind, `PaneSpec.Kind.viewChoices`; the current kind and the current view are checked) and the pane actions (Close Pane,
  Split Right, Split Below and the rest). Choosing a view switches kind and view at once. The head's RIGHT holds only this
  pane's own tools, laid out from the right edge inward, and is empty when the pane has none. No kind or view picker sits
  on the left beside the button. Font is not in the menu: the display font belongs to the material and cascades through
  project, folder, page, region and line (by script and language); a personal default moves to Settings at the top of the
  cascade. Until the cascade lookup exists the library's current font stays the default, with no pane control.
- `panes.chrome.head-keeps-only-what-moves` — **[GAP]** (#5435; ruled by the owner 2026-11-13) with the pane menu on
  the right, the head's LEFT is for moving through what the pane shows and nothing else: ‹ › previous and next,
  ↑ up to the parent, the path, and the content's own controls where it has them (a page's rendition choice and page
  count "9/110", the segment level). The head's CENTRE holds the current view's own tools (owner 2026-11-13): the
  Canvas's (select, pan, zoom and fit, arrange, add) and the 3D Space's (orbit, reset the camera, zoom) live at the
  very top of the pane, in its head, not floating over the view or in its bottom bar; a page's zoom and markup
  toggle sit there too; a list may have none. So a head reads: left, moving through it; centre, this view's tools;
  right, the pane menu. Everything else in the table above moves into the pane menu, and the
  more/overflow capsule is retired. A footer that only repeats a head or menu entry (the PDF footer's close,
  title and pin) is removed. Prerequisite for `panes.chrome.head-and-footer-not-shared` (#4880),
  since less chrome leaves one component to tune. The path itself stays as `panes.chrome.breadcrumb-only-when-pinned`
  says (owner 2026-11-13): on the Mac only a pinned pane shows it, the window toolbar shows the rest; every pane keeps
  ‹ › ↑.
  *Owner ruling 2026-11-28:* no ▲▼ rendition steppers in the head; the renditions menu is always there, naming the
  rendition shown ("Original" when the page has no other), with a tooltip saying what a rendition is
  (`PreviewHeadLensControls.renditionTitle`; test `PreviewSelectionDefaultsTests::renditionAlwaysNamed`).
  *Owner ruling 2026-11-28:* every head capsule is one height, a little shorter (22pt, `PaneHeadMetrics.capsuleHeight`),
  with 6pt clear above the row (`rowTopInset`), small controls inside it. *Owner ruling 2026-11-28, later:* the view's tools
  sit at the head's far right, not inset from it; the pane menu at the left (`PaneHeadCollapsesTests::testAWideHeadPutsItsToolsInAnIslandBesideTheMenusIsland`; the trailing edge, `PaneHeadCollapsesTests::testTheLastToolSitsAtTheHeadsRightEdgeWithOnlyTheStandardInset`;
  the one-height rule: `PaneHeadCollapsesTests::testEveryCapsuleIsTheOneShortHeight`). A head whose controls show nothing draws no island
  for them (`PaneHead.showsControls`; the Segments head with no counts).
  *Not built:* the Canvas's and the 3D Space's tools in the head's centre (still in the bottom bar and over the view);
  the segment level at the left; retiring the "…" overflow, which today is how a narrow head fits its pane
  (`PaneHeadCollapsesTests`, #5213), so retiring it waits on where a narrow head's tools go; the PDF footer's
  repeated close, title and pin. *Tests:*
  `fichero/Tests/Unit/general/Views/PaneHeadCollapsesTests.swift::testAWideHeadPutsItsToolsInAnIslandBesideTheMenusIsland`.
  *Not built 2026-11-28 (view choosers review):* the Renditions menu and the Pass menu sit on the head's RIGHT, in the controls island beside the pane menu (`PreviewHeadLensControls`), not on its left, and the Reader's head carries the Pass menu too. Whether a page's rendition choice stays in the head or moves to the bottom bar is question 1 of `docs/contributor_manual/reviews/2026-11-28-view-choosers.md` (`panes.choosers.chips-in-the-bottom-bar`); this entry stands as written until its question 10 is answered.
- `panes.chrome.breadcrumb-only-when-pinned` — **[OK]** (#5437, macOS; iOS keeps the crumb, it has no toolbar path; pinned by `BreadcrumbOnlyWhenPinnedShapeTests`) the breadcrumb shows only on a
  pinned pane; on an unpinned pane it repeats the window toolbar and is hidden.
- `panes.chrome.breadcrumb-opens-like-the-sidebar` — **[PARTIAL]** (#5633; implemented with unit
  tests, not yet built or seen in the app) clicking a folder (or library) crumb in any pane head
  does exactly what clicking that node's sidebar row does: it becomes the selection and the
  Preview shows its canvas, with the Library listing its contents. That holds even when the node
  is already the sidebar's selection and the Preview is showing a file picked inside it: the crumb
  opens the folder again rather than doing nothing. One path: every crumb, and Preview's
  up-to-parent step, goes through `PaneCrumb.reveal` → the sidebar's reveal seam
  (`SidebarView.openAsClicked`), which writes the selection a click writes, or, when the node is
  already selected, re-runs the click's own handlers (`SidebarSelectionState.reopenGeneration`).
  A relaunch restore's reveal does not reopen, so it keeps the restored Library pick. Pinned by
  `BreadcrumbOpensFolderTests`.
- `panes.pin.in-the-pane-list` — **[GAP]** (#5437) a pane's pin is stored once, in the pane list
  (`PaneScope.isPinned`, `fichero-core/Sources/FicheroCore/Panes/PaneScope.swift:22`, today never read), and read by every kind.
  Today pin is per-view `@State` in five places (`LibraryPanePin`, `ContentView+Navigation.swift:402`;
  `PreviewPanePin`, `ContentView+DetailLayout.swift:666-690`; a second, separate PDF pin,
  `PDFPageWithToolbar.swift:69-74`; the Reader, `ReadingPaneView.swift:179-183`; Chat).
- `panes.link.from-the-pane-menu` — **[GAP]** (#5436, #4881) choosing Link… in one pane's menu and
  then clicking another pane adds it to that pane's link group; every pane in a group takes the
  group's light tint (#4666), distinct from any other group's; Unlink in a pane's menu takes that
  pane out of its group. A group is stored in the pane list with its pane ids, so a saved
  workspace keeps it. Prerequisite:
  `panes.model.per-pane-scope-and-kind-unread` (#4887): `PaneScope` (`PaneList.swift:54`) is stored
  and every live read discards it (`ContentView+PaneSpecs.swift:198,351`).
- `panes.link.follow-in-page-coordinates` — **[GAP]** (#5436, #4726) linked panes follow each
  other's zoom, position and page, expressed in page coordinates (one kind of link: a group
  shares whatever its panes can, and a Library in the group shares its selection), so an image, a crop of it (one
  page of a spread, `layers-on-the-source.md` `layers.spread.show-one-page`), a translation of it
  and a canvas card of it stay on the same spot. Today no zoom, position or page sync exists;
  the image keeps position image-normalised (`Models/PreviewImageGeometry.swift:18-20`), PDF and
  Reader keep only a page number (`PDFPageWithToolbar.swift:38`, `ReadingPaneView.swift:184,216`),
  and the canvas camera is in world coordinates per scope (`CanvasArrangement.swift:203-217`).
- `panes.link.magnifier-follows` — **[GAP]** (#5436, #4726) in linked panes the magnifier follows
  too: its point and its zoom in one pane show the same page spot in the other pane's magnifier
  strip. Each pane keeps its own strip placement (at the side or the bottom, following the line's
  direction, #5411). The instrument itself stays owned by `preview-magnifier.md`.
- `panes.link.colour-chip` — **[GAP]** (#4881) linking is explicit, by colour: each pane head
  carries a small link chip showing its group's colour (or none), and choosing a colour from it
  puts the pane in that group; panes with the same colour follow each other. A new split joins
  its parent's group. The chip is the head's one link control; Link… / Unlink in the pane menu
  set the same group. (Ruled 2026-10-04.)

**Plan (each slice one reviewable commit with its tests):**

| # | Slice | Spec ids | Work | Pinned by | Depends on |
|---|---|---|---|---|---|
| 1 | Pin in the pane list | `panes.pin.in-the-pane-list` | every kind reads `PaneScope.isPinned`; the PDF's second pin removed | Swift: pin round-trips through the list; one pin per pane | #4887 (`PaneScope` read) |
| 2 | Breadcrumb only when pinned | `panes.chrome.breadcrumb-only-when-pinned` | `PaneHead` hides the breadcrumb capsule unless pinned | Swift: unpinned head has no crumb, pinned has | 1 |
| 3 | The pane menu | `panes.chrome.one-pane-menu` | `PaneChromeMenu` becomes the full menu; the head's right-click opens it; entries per kind | Swift: every head mounts it, same order per kind; click-around: split and close from it | — |
| 4 | Heads slimmed | `panes.chrome.head-keeps-only-what-moves`, `panes.chrome.head-floats-or-is-a-row`, `panes.chrome.footer-only-for-list-actions` | the moved controls leave the heads and the PDF footer; the overflow retires; What to show leaves the footer | Swift guardrail: a head mounts only its listed controls; the a11y ids still reach the menu entries | 3 |
| 5 | Link and unlink | `panes.link.from-the-pane-menu` | a link group in the pane list; Link… pick mode; tint per group; selection shared within a group | Swift: link stored and saved with a workspace; click-around: link, see tint, unlink | 3, #4887 |
| 6 | Follow in page coordinates | `panes.link.follow-in-page-coordinates` | one page-coordinate mapping per kind (image, crop, PDF, Reader page, canvas card); linked panes publish and apply zoom, position, page | Swift pure: page point round-trips image ↔ crop ↔ canvas; click-around: zoom one, the other follows | 5 |
| 7 | Magnifier follows | `panes.link.magnifier-follows` | the magnifier's point and zoom published in page coordinates; each pane draws its own strip placement | Swift: the other strip shows the same page spot | 6, #4725 (per-pane magnifier), #5411 (strip direction) |

**Ruled 2026-10-04 (the four pane-chrome questions; the maintainer took each recommendation):**

1. **Where head controls live:** over image-like panes (Preview, canvas) they float over the
   content and fade when the pointer is idle; on list and text panes (Library, Reader) they are a
   thin row (`panes.chrome.head-floats-or-is-a-row`).
2. **Links are groups:** Link… adds a pane to the other pane's group, and the whole group shares
   one tint (`panes.link.from-the-pane-menu`).
3. **One kind of link:** a group shares whatever its panes can share: zoom, position, page,
   magnifier and selection (`panes.link.follow-in-page-coordinates`).
4. **Footers:** a pane has a footer only where a list has its own actions (the Library's add,
   Chat's new chat), built on the one shared component; every other footer is removed
   (`panes.chrome.footer-only-for-list-actions`).

- `panes.focus-mode` — **[PARTIAL]** (#6575; owner 2026-11-13: real macOS full screen) any pane (Source, Reader, Segments,
  the Preview) can go full screen as a FOCUS MODE: that one pane fills the screen in the window's real macOS full
  screen (its own Space, the menu bar and toolbar hidden); the other panes, the sidebar and the Inspector are hidden;
  a page sits on a plain dark ground. Esc, or Close in the pane's head, leaves and restores the window and panes
  exactly as they were: a window already full screen stays full screen, only the other panes come back. One shared
  mechanism, not one per pane: Focus on Pane in every pane menu (`panes.chrome.one-pane-menu`), View › Focus on Pane,
  ⌃⌘R. Inside the Preview's focus the reader's page behaviour stays (fading chrome, ← → and a two-finger swipe turn
  pages). *Built (the Preview page, 2026-11-13):* the reader's focus (⌃⌘R, the head's viewfinder) takes the window into
  its real full screen when it is not there and leaves it only if focus took it there (`FocusMode`,
  `ContentView.focusModeChanged`). *Built (2026-11-14):* ⌃⌘R on any other pane, or on a Source showing a folder,
  focuses that pane (`FocusMode.step`, `WindowState.focusedPaneLeaf`): the window shows that one pane
  (`PaneList.focusing`, a view of the stored list, which is never changed), hides the sidebar and the Inspector and goes
  full screen by the same rule; Esc or ⌃⌘R again puts the sidebar's column visibility back as it was, the Inspector
  back, and leaves full screen only if Focus entered it. View › Focus on Pane carries ⌃⌘R (Leave Focus while a pane is in
  Focus, `FocusOnPaneButton`) and the pane menu has Focus on Pane (`panes.chrome.one-pane-menu`). *Not built:* the
  fading overlay head with ✕ and a dark ground for a focused page view. *Tests:* `Models/FocusModeTests.swift`;
  `fichero/Tests/Unit/general/Models/PaneFocusTests.swift`.
- `panes.chrome.every-view-has-head-and-footer` — **[GAP]** (#4880) (owner 2026-11-13: "consistency") every view of every pane
  has a head and a footer, the same two components, with each control in its zone: the head's left moves through what
  the pane shows, its centre holds the view's tools, its right the pane menu (`panes.chrome.head-keeps-only-what-moves`,
  `panes.chrome.one-pane-menu`); the footer is the shared bar (`panes.chrome.one-filter-pattern` for a list of items,
  the same field and Metadata button where a view lists anything). No head floats or fades over its content: the
  Canvas's and the 3D Space's are a row at the very top, as every other view's. Ruled (owner 2026-11-13):
  the window-wide markup bar under the toolbar goes, and a page's markup tools appear in the head's centre of the pane
  showing that page (Source or Reader) when its pencil is on, the common tools inline and the rest under a ⋯, so with
  two pages in two panes each set of tools sits above the page it marks. Supersedes the floating half of
  `panes.chrome.head-floats-or-is-a-row` and `panes.chrome.footer-only-for-list-actions`. *Not built.*
- `panes.chrome.head-floats-or-is-a-row` — **[GAP]** **[SUPERSEDED in part]** by `panes.chrome.every-view-has-head-and-footer` (owner
  2026-11-13: no head floats; every head is a row). (#4974, #5435) on Preview and canvas panes the head's
  remaining controls float over the content as a light overlay that fades when the pointer is
  idle and returns when it moves; on Library and Reader panes they are a thin row above the
  content. Today every head is a floating glass capsule bar 40 points high over a reserved row
  (`PaneHead.swift`, `PaneHeadMetrics` :495-512).
- `panes.chrome.footer-only-for-list-actions` — **[GAP]** **[SUPERSEDED]** by `panes.chrome.every-view-has-head-and-footer` (owner
  2026-11-13: every view has a footer). (#5435, #4880) a footer appears only on a
  pane whose list has its own actions (Library: add; Chat: new chat), built on the one shared
  component; Preview's quiet bar (image and PDF) and every other footer are removed, their
  entries living in the pane menu.

### H. Bars like Xcode, one filter component, Focus mode (owner 2026-11-13, Mac first; APPROVED by the owner 2026-11-13 with its rulings below)

> The owner, after a day in the window (2026-11-13): the Mac's pane heads and bottom bars should
> sit like Xcode's (its heights and insets; a flat bar in the pane's own material with one
> hairline; small controls that show a bezel only on hover; a thin head row over the Library and
> the Reader); the sidebar's bottom bar becomes + − and a Filter field like Xcode's navigator,
> with ⋯ for overflow (`sidebar-crud.md`, "The bottom bar"); every view's bottom bar is the same
> shape with the same filter/options component; and any pane can take the whole screen on its own
> (#6575). The iPad and iPhone keep their floating glass. These entries extend section G: nothing
> here moves a control the pane menu (`panes.chrome.one-pane-menu`) already owns, and the pane
> menu's What to Show ▸ stays a second door to the same switches the bar shows.

- `panes.chrome.mac-bars-like-xcode` — **[GAP]** (#5435, #4880; owner 2026-11-13) app, macOS. A pane head and a bottom bar are flat bars in the pane's own material (no glass capsule, no second material) with ONE hairline between the bar and the content; their heights and insets are Xcode's: a bottom bar's controls are centred in its height and inset from the window's edge so nothing crowds the corner, and a pane head's buttons are inset from the top edge so they are not jammed against it. The numbers live in one metrics table (`PaneHeadMetrics`, `MiniToolbarMetrics`) that every bar reads; no bar pads itself. *Built:* nothing of this: every head is a 40 pt floating glass capsule over a reserved row (`PaneHead.swift`, `PaneHeadMetrics`); the Library's action bar and the sidebar's bar each carry their own padding. *Tests:* `PaneBarMetricsTests` (to write: one table, every bar reads it; a Mac bar is flat with one hairline, an iPad bar is glass).
- `panes.chrome.bar-buttons-hover-bezel` — **[GAP]** (#5435; owner 2026-11-13) app, macOS. A button on a pane head or a bottom bar is an accessory-bar button: a small plain glyph (the `.small` control size) with no border at rest, a light bezel on hover and a pressed look on click, as Xcode's jump-bar and filter-bar buttons; a menu button adds its chevron the same way. ONE button style for every bar (`PaneBarButtonStyle`), so no bar draws its own. *Tests:* `PaneBarButtonStyleTests` (to write: the one style on every bar button; rest, hover and pressed as a pure table).
- `panes.chrome.library-and-reader-head-is-28pt` — **[GAP]** (#4974; owner 2026-11-13; narrows `panes.chrome.head-floats-or-is-a-row`) app, macOS. The thin row above the Items (Library) pane and the Reader is 28 pt tall, the height of Xcode's jump bar, with small controls; the Preview and canvas heads keep floating and fading. *Tests:* `PaneBarMetricsTests` (to write: 28 for Items and Reader on the Mac).
- `panes.chrome.ipad-keeps-floating-glass` — **[GAP]** (#5435; owner 2026-11-13) app, iPadOS and iOS. On the iPad and the iPhone the heads and bars stay floating glass, as iPadOS's own toolbars are; the Xcode bars are the Mac's alone, chosen by the one metrics table, never by a platform check inside a view. *Tests:* `PaneBarMetricsTests` (to write: the same table answers glass for the iPad).
- `panes.bar.one-filter-and-options-component` — **[PARTIAL]** (#4856, #4966, #7102; owner 2026-11-13) app. Items, Source, Reader and Segments share ONE bottom-bar shape and ONE filter/metadata/options component (`PaneFilterBar`, extended): on the left the view's own verbs (Items: +; the others none), in the centre the Filter field (`panes.bar.filter-field-like-xcode`) whose menu lists that view's filters as check-marked toggles, on the right the Options menu listing what the view's rows show, and ⋯ only when the bar overflows. A word means one thing: a **Filter** narrows the rows, an **Option** changes what a row shows, and a toggle with one name does the same thing in every view that has it. So Items' "Filter Entities" (today a KG popover plus an entity menu, `LibraryView+BottomActionBar.swift`) becomes the filter **Has Entities**, and the Reader's Display menu becomes the Reader's filters and options of the table below; the Segments pane's own bar (`source.editor.segments-list-has-a-filter-bar`) is this component, not a second one; the Source pane gains the bar. The table is the inventory; each view's own spec owns what an entry means. *Built 2026-11-27:* the Filter field only (`panes.bar.filter-field-like-xcode`): the Reader's placeholder Filter menu is removed (#7101); the Source bar on a Mac image page mounts the Segments bar, and under its filter the page draws only the boxes of the segments the filter leaves, a match and its ancestors (`SegmentsFilter.draws`). *Not built:* the one bar shape (verbs left, field centre, Options right) and the Options menus; Items' Has Entities; the Reader's filters beyond find in page; the Source filter on a PDF page and on the iPad. *Not built 2026-11-28 (view choosers review):* only Items has the Metadata, Sort, Filter trio. Section I proposes the bar's left side, which this entry leaves empty for Source, Reader and Segments, for the view choosers (`panes.choosers.chips-in-the-bottom-bar`). *Tests:* `fichero/Tests/Unit/general/Views/OneFilterFieldEverywhereTests.swift`; `PaneFilterBarInventoryTests` (to write: the four views mount the one component; a name is in at most one of Filter and Options per view; the Mac and the iPad render the same inventory).
- `panes.bar.filter-field-like-xcode` — **[PARTIAL]** (#4061, #7102; owner 2026-11-13, 2026-11-27; the sidebar's is `sidebar.bar.filter-field-like-xcode`) app. The Filter field is Xcode's: a rounded field; inside it on the left a line-in-circle filter glyph (`line.3.horizontal.decrease.circle`) with a small menu chevron that opens the view's filter toggles (a view with no filter toggles shows the glyph alone, with no chevron and no empty menu); the typed text filters by name as it does today; a clear button on the right only while there is text. One component serves the sidebar, Items, Reader, Segments and Source, with the same glyph and the same font size in every bar: the field sets its font itself, and no pane keeps a field of its own. *Built 2026-11-27:* `PaneFilterField` sets its font (`PaneFilterField.font`) and shows the glyph alone without menu content (`PaneFilterField.hasMenu`); the Reader's find field, the Segments bar (`SegmentsFilterBar`, its facets now the field's menu) and the Source bar mount it, beside the sidebar, Items, Activity and Models that already did. *Not built:* the field in the centre of every bar (each bar keeps the place it had); not seen in the running app. *Tests:* `fichero/Tests/Unit/general/Views/OneFilterFieldEverywhereTests.swift`; `PaneFilterFieldTests` (to write: the clear button's presence as a pure function of the text).

| View | Filter (narrows the rows; the field's menu) | Options (what a row shows; the Options menu) |
|---|---|---|
| Items | typed name; Kind (document type); Has Entities, Has Claims (today's KG filter); Date; Tagged; Flagged; Not Read Yet | the view mode (Icons, List, Columns, Canvas); Sort (`library.sort.names-in-finder-order`, #6571, on its own branch); Group By; Thumbnails; Counts |
| Source | typed segment label; Kind (Region, Line, Word); Has a Reading, No Reading; Flagged; Low Confidence (the Segments pane's facets) | the Display switches (`source.editor.display-menu-has-order-switches`): Image, Regions, Word Boxes, Text Inline, Shade by Reading Order, Order Numbers; Names, Statements, Notes (`layers-on-the-source.md`); Reading Order (`reader.order.switchable`'s picker) |
| Reader | typed text (find in page); Kind; Has a Reading; Flagged; Low Confidence | Neighbouring Pages, Segments, Notes, Readings (`reader.content.options-in-the-bottom-bar`); Names, Statements, Translation (`layers.toggle.one-menu-per-surface`); Reading Order (`reader.order.switchable`) |
| Segments | the facets of `source.editor.segments-list-has-a-filter-bar` | List, Strip, Grid; Pictures; Other Readings; Reading Order (the same picker) |

- `panes.focus.any-pane-fills-the-screen` — **[PARTIAL]** (#6575; owner 2026-11-13) app, macOS. Every pane (Source, Reader, Segments, Preview, and the canvas and Chat kinds) can go to the window's REAL macOS full screen on its own: a **Focus** button on the pane head (the viewfinder glyph the Preview head's View Full Screen uses today, `preview.full-screen-page`) and **View › Focus on Pane** (⌃⌘R, the chord that today opens the full-window reader; Focus on the Preview IS that reader, so the chord keeps its meaning and gains every other pane). In Focus the window enters full screen (its own Space, the menu bar hidden), the sidebar, the Inspector and every other pane are hidden, the focused pane fills the screen, and a page view (Preview, Source, the Reader's lines) draws on black. The pane keeps its own state: zoom, page, selection, filter. *Built (2026-11-14):* ⌃⌘R and View › Focus on Pane focus any pane kind (`FocusMode.step`): the window shows that pane alone (`PaneList.focusing`), the sidebar and the Inspector hidden, in its real full screen; on a Preview showing a page the chord stays the page reader (`ImmersiveReaderView`, which fills the window and now its full screen); the pane menu's Focus on Pane. *Built 2026-11-27:* (#7103) a Focus button on every pane head (`PaneFocusButton`; a Source head on a page keeps its one viewfinder, the page reader's). *Not built:* the black ground for a page view. *Tests:* `fichero/Tests/Unit/general/Models/PaneFocusTests.swift`, `fichero/Tests/Unit/general/Views/Shell/PaneMenuTests.swift`, `fichero/Tests/Unit/general/Views/Shell/PaneFocusButtonTests.swift`.
- `panes.focus.esc-restores-exactly` — **[PARTIAL]** (#6575; owner 2026-11-13) app, macOS. Esc, the head's ✕, or View › Focus on Pane again leaves Focus and restores the window exactly: the pane list, the sidebar and the Inspector, every pane's scroll and zoom, and the window's full-screen state as it was: a window that was already in full screen stays in full screen and only the hidden panes return; one that was not leaves full screen. Entering and leaving save nothing to the workspace. *Built (2026-11-14):* Esc, ⌃⌘R again or the menu's Leave Focus put the sidebar's column visibility back as it was (`WindowState.columnsBeforeFocus`), the Inspector back (Focus only masks `effectiveShowInspectorSidebar`), the stored pane list untouched (Focus is a view of it), and leave full screen only if Focus entered it. *Not built:* the head's ✕ in Focus; a check that every pane's scroll and zoom survive (they are the panes' own state, which Focus does not touch). *Tests:* `fichero/Tests/Unit/general/Models/PaneFocusTests.swift`, `fichero/Tests/Unit/general/Models/FocusModeTests.swift`.
- `panes.sizes-settle` — **[PARTIAL]** (#7065, 2026-11-23, build 2026.11.23) app, macOS. Pane sizes settle: after any layout change (the window resized, a pane or the Inspector shown or hidden, entering or leaving full screen or Focus) every pane, the sidebar and the Inspector reach their widths in one pass and then hold still until the person changes something; no pane grows and shrinks by itself. Whether the Inspector or the sidebar is shown at a width is decided from the window's whole width, never from a width that showing or hiding that column changes. Entering full screen or Focus and leaving again gives each pane the width it had, restored once (`panes.focus.esc-restores-exactly`). Where the open panes cannot all fit (a screen narrower than their minimums, `m2p.window-minimum-ignores-measured-width`), a column is hidden once and stays hidden until the width or the person's choice changes. *Broken:* after View Full Screen in a Preview head with Source, Reader and Inspector open, the three panes kept changing width against each other without stopping: the Inspector's collapse threshold reads a measured width that excludes the Inspector (`ContentView.shellCollapsePolicy`, `handleWindowWidthChange`), so hiding it lifts the width back over the threshold. *Built:* the collapse rule is fed the whole window width (`ContentView.shellCollapseWidth`: the measured width plus the Inspector column's recorded frame width while it is shown), so its answer is the same whether the Inspector is shown or hidden; View Full Screen is not yet shown on the owner's Mac to stop it. *Not built:* `adaptiveWidescreenAvailableWidth` still subtracts the Inspector's minimum from a measured width that already leaves it out; the Focus-mode window and in-flight toggle checks. *Tests:* `ShellCollapseSettleTests.testInspectorCollapseSettlesAtEveryWidth`: for every window width, Inspector width, sidebar state and detail minimum, the Inspector's collapse answer is the same for the reading with the Inspector shown and the one with it hidden.
- `panes.focus.preview-keeps-its-chrome-and-paging` — **[GAP]** (#6575, #6560; owner 2026-11-13) app, macOS. Focus on a Preview showing a page keeps `ImmersiveReaderView`'s fading chrome and its ← → paging (`preview.full-screen-page`); Focus on any other pane shows that pane's own head as a fading overlay holding only its navigation and Focus's ✕. *Tests:* `PreviewFullScreenTests` (extended, to write: the immersive route under Focus; the overlay head's contents per kind).

**Rulings (owner 2026-11-13; section H and its entries in `sidebar-crud.md`, `reader-view.md` and
`segment-editor-crud.md` APPROVED with the recommended answer to each of the seventeen questions; the
questions are closed and folded into the entries):**

1. Mac Preview and canvas heads: **float** and fade (the 2026-10-04 ruling stands); only the Items and Reader heads are the 28 pt row.
2. The "?" glyph: **both**: no help glyph on the sidebar's bar, and the "?" fallback badge on rows (`SidebarRowLabelCore`) gives way to the kind's own icon.
3. Sources, folders only: a PDF split into pages is **shown** (it lists its pages as a folder does, `read.selecting-a-pdf-shows-its-pages`); its pages are hidden.
4. The Metadata section: **keep** the proposed rows (Document Types, Tags, Languages, Dates).
5. Hosts: **both**, the shared Macs and the compute hosts.
6. The two words: **yes**: Filter narrows the rows, Options changes what a row shows.
7. Focus on Pane: the **same** chord, ⌃⌘R, with the wider meaning.
8. Focus on **all** pane kinds.
9. Reader with a page selected and Segments off: **yes**: one editable row per line, as the Compare view; the Segments option adds the ink strips.
10. Picking an order in the Reader: the **pane** only; the page order is chosen in the Order tab.
11. Combining orders of different passes: **refuse**, naming both passes and offering to compose a pass first (#5232).
12. Combine's default rule: **interleave** by position on the page; take-then is the other choice.
13. Near-duplicates: identical sequences and **subsets** too.
14. Drawing a region: the name **field** opens after the draw; Esc keeps the region.
15. A pass that lands empty: **keep the older** lines drawn and listed, and say the new pass found none.
16. Order titles keep the word **Layout Order**, with source and date.
17. After a Combine the sources **fold** under the new order, hidden; one undo restores them beside it.

### I. View choosers: what a pane shows of a page, chosen in one place (owner 2026-11-28; PROPOSED, the ten questions are open)

> The owner (2026-11-28): "it's not really clear where they're chosen; they're all at the top; maybe the bottom makes more
> sense". The choices are the page's **image** (rendition), **layout** (pass), **order** (with flows), **level**, **reading**
> and **translation**. The review, with the inventory at `path:line`, three options with sketches, the ten questions and the
> build plan, is `docs/contributor_manual/reviews/2026-11-28-view-choosers.md`. These entries are its recommended answers
> (option A: chips in the bottom bar; one page view per window). **None is ruled.** The pane head is the owner's own work
> (the retired master plan of 2026-11-28, section 3.8 item 15), so no step is filed from this section until the questions are
> answered. Where an entry would move a control that `panes.chrome.head-keeps-only-what-moves` or
> `panes.head.one-menu-button` places in the head, those two entries stand as written until question 10 is answered.

- `panes.choosers.shown-is-not-what-counts` — **[GAP]** (#6741, #6458; proposed 2026-11-28, question 3) app. A pane's choosers change what is SHOWN and write nothing to the engine: no audit row, no ⌘Z entry, no change to what a step reads or an export writes. What COUNTS for a page (the image steps read, the working pass, the page order, the working text's level, the reading that counts for a line) is changed only by its audited action, from the Inspector, and each chooser's menu ends with **Make This the Default…** as a second door to that same action, absent where the action does not exist yet. Acceptance: choosing another layout, order, level or image in a pane and then exporting the page writes the same file as before; the audit log has no new row; Edit › Undo does not name the choice. *Not built (2026-11-28):* the Pass menu is this already (`PassPickerMenu`, `SegmentStore.pickPass`); the image choice also writes the global `preview.stickyRenditionRole`; the order lists' picker holds New Order…, New Flow… and Delete This Order…, which are audited edits inside a chooser. *Tests:* `PageViewWritesNothingTests` (to write: each chooser's choice calls no service method).
- `panes.choosers.one-page-view-per-window` — **[GAP]** (#5436, #6429, #6576; proposed 2026-11-28, question 2) app. A window holds ONE page view: the shown level and translation for the window, and the shown layout and order or flow for each page it shows. Source, Reader and Segments all read it, so a choice made in one pane is drawn by every pane on that page in that window: the modernised level chosen in the Reader is also Source's inline text and the Segments rows; a layout chosen in Source is also the Reader's lines and the Segments list. The shown IMAGE is the exception and is held by each Source pane. The page view lasts while the window is open and is saved with a workspace; another window on the same page has its own. Which of its values carry from page to page is `panes.choosers.fresh-window-shows-what-counts-and-kinds-carry`. With pane link groups (`panes.link.colour-chip`) a group holds the page view in the window's place. Acceptance: with Source, Reader and Segments on one page, choosing a second layout in any of the three redraws all three from it, and the three chips read the same words; a second window on that page is unchanged. *Not built (2026-11-28):* the shown layout is one value per page for the whole library and is lost on quit (`SegmentStore.pickedPassByDocument`); each order list holds its own order and the last list to publish decides Source's shading (`SegmentStore.orderShownByDocument`); no level or translation state exists. *Tests:* `PageViewTests` (to write: one value per window and page; three panes read it; a second window differs).
- `panes.choosers.show-separately` — **[GAP]** (#5436, #2093; proposed 2026-11-28, questions 2 and 4) app. **Show Separately**, the last entry of every chip's menu, takes that one pane out of the window's page view: it keeps the values it had and from then on changes them alone; **Follow the Window** puts it back and it takes the window's values. A pane shown separately carries a small unlinked mark on each chip and the tooltip "Shown separately in this pane". Two or three Readers shown separately give the levels side by side (working text, modernised, translation). A pane shown separately on ANOTHER LAYOUT than the window's does not light the window's segment selection, and says "Selection is on another layout" where its selection would show. Acceptance: two Readers on one page, the second shown separately at Modernised: the first reads as written and the second modernised; choosing Expanded in the first leaves the second unchanged; Follow the Window makes the second read Expanded. *Tests:* `PageViewTests` (to write: a pane out of the link keeps and changes its own values; the mark; the selection rule).
- `panes.choosers.chips-in-the-bottom-bar` — **[GAP]** (#6741, #4880; proposed 2026-11-28, questions 1, 5, 6 and 10) app. Each choice is made in exactly ONE place per pane: a labelled chip with a menu, on the LEFT of the pane's bottom bar (the side `panes.bar.one-filter-and-options-component` leaves empty for Source, Reader and Segments), in this fixed order: **Image** (Source only), **Layout** (Source, Reader, Segments), **Order** (Reader and Segments; Source while Shade by Reading Order or Show Order Numbers is on; its menu lists the page's orders and then its flows), **Level** (Reader and Segments; Source while Show Text Inline is on), **Translation** (Reader; Source while Show Text Inline is on; labelled with its language). A chip is shown only when the page has more than one value to choose, except Level, which every pane that draws text always shows. There is no Reading chip: the reading shown for a line is the one that counts, labelled on the line (`source.editor.the-shown-reading-is-the-counting-one-and-says-so`). The head keeps movement only (‹ ›, the page count, zoom, full screen) and the pane menu. Acceptance: on a page with two renditions, two passes and a translation, Source's bar reads Image, Layout from the left and the Reader's reads Layout, Order, Level, Translation; neither head holds a Renditions, Pass or order menu; the Reader's lens menu has no Showing ▸ submenu. *Not built (2026-11-28):* the Renditions and Pass menus are in the Source head (`PreviewHeadLensControls`), the Pass menu is in the Reader head, the order picker is at the top of three order lists, and the Reader has no bottom bar. *Tests:* `ViewChooserPlacesTests` (to write: the table of chip by pane kind; each bar mounts the chips the table names, in order).
- `panes.choosers.chip-says-its-value` — **[GAP]** (#6458, #6670; proposed 2026-11-28) app. A chip is never an icon alone and never a fixed word: its label is the current value in words ("Enhanced", "Kraken · Nov 7", "As Written", "Modernised", "English"), the same words its menu ticks. A chip whose value is the page's default is drawn plain; one whose value is NOT the default is drawn in the accent colour, and its menu's first entry is "Show the Default (<name>)". The menu marks the default row with the word "default". The chip's tooltip and accessibility value are the sentence "<Choice>: <value>", with ", not the default" when it is not. Where a line lacks the shown level or translation it shows the working text with a faint mark, never a blank. Acceptance: with a second layout shown, the Layout chip reads that layout's maker and date in the accent colour, VoiceOver reads "Layout: Kraken, Nov 7, not the default", and the first menu entry returns to the default. *Tests:* `ViewChooserChipTests` (to write: label, tint, first entry and accessibility value as a pure function of value and default).
- `panes.choosers.chips-fold-never-vanish` — **[GAP]** (#4880, #6563; proposed 2026-11-28, question 9) app. When the bar is too narrow for every chip, they fold in three steps, the widest that fits, chosen as the crumbs are (`ViewThatFits`): (1) every chip with its label; (2) ONE summary chip joining the values with " · " ("Enhanced · Kraken · Modernised") whose menu holds each choice as a submenu; (3) one chip "Showing ▾" carrying a dot when any value is not the default. The iPad draws step 1 or 2 as the Mac does, in its floating bar; the iPhone always draws step 3 and its chip opens a sheet with one row per choice. No width hides the current values: the full sentence is the tooltip and the accessibility value at every step. Acceptance: narrowing a Reader from 600 pt to 200 pt goes from four chips to the summary chip to Showing ▾, and the tooltip is the same sentence at each width. *Tests:* `ViewChooserChipTests` (to write: the three forms; the dot; the iPhone's form).
- `panes.choosers.fresh-window-shows-what-counts-and-kinds-carry` — **[GAP]** (#6420, #6421, #6429; proposed 2026-11-28, question 8) app. A page opened in a window where no choice has been made shows what counts, so the first thing seen is what a step would read: the image the steps read (`media/current_image.current_page_image`), the working pass, the page order (`source.editor.orders.the-page-order-is-chosen-and-badged`), no flow, the working text's level (as written until `source.editor.levels-section-and-working-text` lets a person change it), and no translation. Stepping ‹ › to another page CARRIES the choices that are kinds, valid on any page: the level, the translation's language and the image's kind (Original, Enhanced, …); it does NOT carry the layout or the order, which are one page's own, so each page opens on its working pass and page order. A page that lacks the carried kind shows its default, and the chip says both: "As Written (no Modernised)". Nothing carries to another window or to the next launch, except through a saved workspace. Acceptance: with Modernised chosen, stepping through three pages of which the second has no modernised reading shows modernised, then as written with the chip reading "As Written (no Modernised)", then modernised; a second layout chosen on page 1 is not shown on page 2; a new window on page 1 shows the working pass at the working text's level. *Not built (2026-11-28):* the image's kind carries through ONE key for every window and launch (`preview.stickyRenditionRole`), and a fresh page with no such kind opens on edited, background removed, enhanced, then the engine's first, which need not be the image the steps read; with no pass picked Source draws by its own ranking (`SegmentDisplay.drawingOrder`: a focused artifact's pass first) while Reader and Segments show the working pass. *Tests:* `PageViewDefaultsTests` (to write: the default of each choice from a page's lists; which choices carry; the fallback's label).
- `panes.choosers.inspector-marks-shown-and-sets-default` — **[GAP]** (#6429, #6421, #7109; proposed 2026-11-28, question 3) app. The Inspector never chooses what a pane shows. In its lists of a page's images, passes, orders, levels and readings it marks TWO things on a row: **Shown** on the value the focused pane shows, and **Default** on the value that counts; and it holds the actions that change the default: Make Working (the pass), Use as the Page Order, Use as Working Text, Make This Count. Its order lists keep moving, naming and making orders and flows, and lose the menu that picks which order is shown: they list the order the focused pane shows. Acceptance: with the Reader showing a second order, the Inspector's Order tab lists that order with Shown on it and Default on the page order; no control in the Inspector changes what the Reader shows. *Not built (2026-11-28):* the Inspector's Order tab and its segment Order section each hold their own picker and their own shown order (`ReadingOrderList`, `ReadingOrderPicker`). *Tests:* `InspectorShownAndDefaultTests` (to write: the two marks from a page view and the page's defaults).
- `panes.choosers.second-doors-read-one-state` — **[GAP]** (#6741, #5435; proposed 2026-11-28) app. The same choices are reachable from two more doors, each reading and writing the one page view and never a state of its own: the pane menu's Pane Options ▸ (one submenu per chip the pane has) and the menu bar's View › Page Shows ▸ for the focused pane (Image ▸, Layout ▸, Order ▸, Level ▸, Translation ▸, Show Separately), where ⌥⌘↑ and ⌥⌘↓ step the level if the menus' uniqueness test allows them. An entry the focused pane lacks is disabled, never hidden. Acceptance: choosing Modernised from View › Page Shows ▸ Level changes the Reader's Level chip, and the pane menu's Level ▸ ticks Modernised. *Not built (2026-11-28):* no menu-bar command chooses an image, layout, order, level or translation. *Tests:* `ViewChooserPlacesTests` (to write: the three doors bind one value).
- `panes.choosers.one-place-guard` — **[GAP]** (#6741, #4880; proposed 2026-11-28) guard. Each choice is made in exactly one place per pane, held by construction and by a check. By construction: one table (`ViewChooser.places`: choice by pane kind) is the only thing the bottom bar, the pane menu and the View menu read to build their entries, so a chooser cannot be added to one door alone. By a check: a script to write beside the other guards, `check_view_choosers_one_place.py`, fails when a chooser's view type (the image, layout, order, level and translation menus) is constructed in a Swift file other than the one chip component; it is an absence scan with a shrink-only baseline listing today's mounts, so each move in the review's plan removes a baseline entry. Acceptance: adding a second Pass menu to a head fails the check with the file and line; removing the head's Renditions menu and leaving its baseline entry fails it too. *Tests:* `test_check_view_choosers_one_place.py` (to write: a planted second mount fails; a stale baseline entry fails).

### J. The main window's toolbar: where Activity sits, one toolbar per window, the sidebar toggle (owner 2026-12-21; DRAFT for review)

The owner's rulings of 2026-12-21, paraphrased; each line is DRAFT until reviewed. No line above is edited. The
first line supersedes one sentence of `panes.status-island.separates-connection-and-activity`, its "Placement
(#7090)", which put the Activity item at the far right beside the Inspector toggle; the rest of that line stands.

- `panes.toolbar.activity-sits-with-the-engine-item` — **[GAP]** (#8343; app; owner 2026-12-21; DRAFT; supersedes the
  "Placement (#7090)" sentence of `panes.status-island.separates-connection-and-activity`) in the main window's
  toolbar the Activity item sits beside the engine item, the two side by side as one group; it is not in the group
  that holds Search, and no other item stands between the engine item and the Activity item. The two stay separate
  items, each with its own popover. A saved toolbar layout from before this rule takes the declared place. *Test (to
  write):* ToolbarGroupingTests, activitySitsBesideTheEngineItem and activityIsNotInSearchsGroup.
- `panes.toolbar.one-customizable-toolbar-per-window` — **[GAP]** (#8345; app; owner 2026-12-21; DRAFT; extends
  `panes.toolbar.owns-identity-namespace`, #3203) a window has one customizable toolbar, and each item identifier is
  declared in it exactly once, so opening a new window never throws: a second main window, and every other window
  the app opens, comes up with its toolbar and no exception for a duplicate item identifier. *Test (to write):*
  CustomizableToolbarTests, everyWindowDeclaresOneCustomizableToolbar and noToolbarItemIdentifierIsDeclaredTwice;
  NewWindowToolbarUITests, openingASecondWindowDoesNotThrow.
- `panes.toolbar.sidebar-toggle-always-reopens` — **[GAP]** (#8344; app; owner 2026-12-21; DRAFT) the sidebar toggle
  always reopens a hidden sidebar, by every route: the toolbar's sidebar button, View › Show Sidebar and its key
  (`menus-and-commands.md`), and whichever way the sidebar was hidden (the button, the menu, its key, a drag of its
  edge, a workspace or a restored window). After any of them the sidebar is shown at a usable width and the button
  is back in its place (`panes.toolbar.sidebar-pair-once`); no state leaves the sidebar hidden with no control that
  brings it back. *Test (to write):*
  SidebarColumnStateTests, everyRouteReopensAHiddenSidebar; SidebarToggleUITests,
  theSidebarComesBackAfterEachWayOfHidingIt.

## Build order (owner 2026-11-13, Mac first; each slice one reviewable commit with its tests)

### Stage 1 — the bars

#### Step 1.1 — Xcode's bars on the Mac: one metrics table, flat bars, hover bezels, the 28 pt head (#5435)
- Behaviours: `panes.chrome.mac-bars-like-xcode`, `panes.chrome.bar-buttons-hover-bezel`, `panes.chrome.library-and-reader-head-is-28pt`, `panes.chrome.ipad-keeps-floating-glass`
- Tests: PaneBarMetricsTests.swift (not yet written), PaneBarButtonStyleTests.swift (not yet written)
- Size: M

The worker items already drafted for these are the build; this step names them. Swift only. The iPad is proven by the same table answering glass.

#### Step 1.2 — the sidebar's bar: + − Filter ⋯, the filter menu's toggles, per window (#5413)
- Behaviours: `sidebar.bar.plus-minus-filter-overflow`, `sidebar.bar.filter-field-like-xcode`, `sidebar.bar.filter-menu-toggles-what-the-sidebar-shows`, `sidebar.bar.toggles-are-per-window`
- Tests: SidebarBottomToolbarTests.swift (not yet written), SidebarFilterMenuTests.swift (not yet written)
- Depends on: 1.1
- Size: M

The entries live in `sidebar-crud.md`, "The bottom bar". Rulings 2, 3 and 5 settle the "?", the paged PDF and Hosts.

#### Step 1.3 — one filter/options component on Items, Source, Reader and Segments (#4856, #4966)
- Behaviours: `panes.bar.one-filter-and-options-component`, `panes.bar.filter-field-like-xcode`
- Tests: PaneFilterBarInventoryTests.swift (not yet written), PaneFilterFieldTests.swift (not yet written)
- Depends on: 1.2
- Size: M

The inventory table above is the acceptance; ruling 6 fixes the two words.

#### Step 1.4 — the Metadata section (after question 4)
- Behaviours: `sidebar.bar.metadata-section`
- Tests: test_stats_facets.py (not yet written), SidebarMetadataRowsTests.swift (not yet written)
- Depends on: 1.2
- Size: S

### Stage 2 — Focus

#### Step 2.1 — Focus on Pane: real full screen for any pane, Esc restores exactly, the Preview keeps its chrome (#6575)
- Behaviours: `panes.focus.any-pane-fills-the-screen`, `panes.focus.esc-restores-exactly`, `panes.sizes-settle` (#7065), `panes.focus.preview-keeps-its-chrome-and-paging`, `panes.focus-mode`
- Tests: PaneFocusTests.swift (not yet written), fichero/Tests/Unit/general/Models/PreviewFullScreenTests.swift
- Depends on: 1.1
- Size: M

Rulings 7 and 8: ⌃⌘R, every pane kind; the Preview's route is the existing one.

### Stage 3 — the Reader's content and the orders it follows (`reader-view.md`, `segment-editor-crud.md`)

#### Step 3.1 — one page by default, the whole document for a document, the options in the bar (#6579)
- Behaviours: `reader.content.page-only-by-default`, `reader.content.options-in-the-bottom-bar`
- Tests: ReaderContentScopeTests.swift (not yet written), ReaderOptionsTests.swift (not yet written)
- Depends on: 1.3
- Size: M

#### Step 3.2 — the Reader line by line as the Compare view is, each row in its region's colour (#6576)
- Behaviours: `reader.content.one-line-per-segment-like-compare`, `reader.content.line-carries-its-region-colour`
- Tests: ReaderContentRowsTests.swift (not yet written), fichero/Tests/Unit/general/Views/Reader/ReaderLinesTests.swift
- Depends on: 3.1
- Size: M

#### Step 3.3 — the order the Reader follows, switched with the one picker; one default, near-duplicates folded (#6576, #6421)
- Behaviours: `reader.order.switchable`, `source.editor.orders.one-default-not-near-duplicates`
- Tests: ReaderOrderFollowTests.swift (not yet written), test_orders_same_as.py (not yet written), ReadingOrderPickerDefaultTests.swift (not yet written)
- Depends on: 3.2
- Size: M

Engine first (`same_as` in the list answer), then the picker in the Reader's bar. Rulings 10 (the pane's choice) and 13 (subsets fold too).

#### Step 3.4 — Combine two or more orders into one, named and chosen, one undo (#6421)
- Behaviours: `source.editor.orders.combined-and-edited-on-the-page`
- Tests: test_combine_orders_6421.py (not yet written), OrderOverlayEditTests.swift (not yet written)
- Depends on: 3.3
- Size: M

This is `segment-editor-crud.md` Step 1.14's combine half, re-scoped by the owner 2026-11-13 (two or more, named, chosen, one undo); the overlay editing half stays there. Rulings 11 (cross-pass refused, compose offered), 12 (interleave by default) and 17 (the sources fold under the result).

### Stage 4 — the segments stay true (`segment-editor-crud.md` Steps 1.31 and 1.32; bug fixes, so they may run first)

The list, the Order tab and the drawing refresh on the page's change event (#6574), a drawn region is always made (#6580), and the drag of a line into a region is restored (#6577) are specified and ordered in `segment-editor-crud.md`.

### Stage 5 — split and compose: the pane list holds any view, in any number

The behaviours of sections A and F that no stage above places (audit of 2026-12-03). The model first: what the pane
list holds and what a split adds, with the render checks that the maintainer's test of 2026-09-19 showed pure sizing
tests miss.

#### Step 5.1 — a split splits the focused pane, opens its complement, and its peers open even (#4977, #4849, #4848)
- Behaviours: `panes.split.focused-only`, `panes.split.opens-the-complement`, `panes.split.peers-open-even`, `panes.strip.fixed-extent-is-content-not-whole-pane`
- Tests: fichero/Tests/Unit/general/Models/PaneSplitAddsKindTests.swift, PaneSplitComplementTests.swift (not yet written), WorkspaceEvenPeersRenderTests.swift (not yet written)
- Depends on: 1.1
- Size: M

#### Step 5.2 — any pane shows any view; three or more panes; a hidden pane comes back where it was (#4722, #4724, #4887, #5233, #4689, #5027)
- Behaviours: `panes.open-view-arbitrarily`, `panes.compose-three-plus`, `panes.model.per-pane-scope-and-kind-unread`, `panes.options-per-pane-still-shared`, `panes.visibility.hidden-pane-returns-into-its-split`
- Tests: fichero/Tests/Unit/general/Models/PaneListTests.swift, fichero/Tests/Unit/general/Models/PaneHideShowRoundTripTests.swift, PaneScopeAndKindReadTests.swift (not yet written)
- Depends on: 5.1
- Size: M
- Files: fichero/Tests/Unit/general/Models/PaneListTests.swift, fichero/fichero/Models/PaneListModel.swift
- Done when: PaneListTests, PaneHideShowRoundTripTests

#### Step 5.3 — a split pane as a minimap of another (#1932)
- Behaviours: `panes.split.minimap`
- Tests: PaneMinimapTests.swift (not yet written)
- Depends on: 5.2
- Size: S

### Stage 6 — the pane's head and footer

#### Step 6.1 — one pane menu, one menu button, the kind switcher in every head, the head keeps only what moves (#6741, #7103, #5435, #4706, #5633)
- Behaviours: `panes.head.one-menu-button`, `panes.chrome.one-pane-menu`, `panes.head.kind-switcher-everywhere`, `panes.chrome.head-keeps-only-what-moves`, `panes.chrome.breadcrumb-opens-like-the-sidebar`
- Tests: PaneHeadKindSwitcherParityTests.swift, PaneMenuTests.swift (not yet written), PaneBreadcrumbOpensLikeSidebarTests.swift (not yet written)
- Depends on: 1.1
- Size: M

#### Step 6.2 — every view has a head and a footer, one component each, never shared between panes (#4880, #4974)
- Behaviours: `panes.chrome.every-view-has-head-and-footer`, `panes.chrome.head-and-footer-not-shared`, `panes.chrome.head-floats-or-is-a-row`, `panes.chrome.footer-only-for-list-actions`
- Tests: PaneChromeInventoryTests.swift (not yet written), PaneHeadFooterPerPaneTests.swift (not yet written)
- Depends on: 6.1
- Size: M

`panes.chrome.head-floats-or-is-a-row` and `panes.chrome.footer-only-for-list-actions` are superseded by
`panes.chrome.every-view-has-head-and-footer` (owner 2026-11-13); this step builds the superseding line and closes
the two with it.

#### Step 6.3 — a pane's pin is stored once, in the pane list (#5437)
- Behaviours: `panes.pin.in-the-pane-list`
- Tests: PanePinStoredOnceTests.swift (not yet written)
- Depends on: 5.2
- Size: S

### Stage 7 — linked panes

#### Step 7.1 — panes are not linked unless the person links them, from the pane menu, by colour (#4881, #5436)
- Behaviours: `panes.library.not-linked-to-each-other`, `panes.library.explicit-link-to-one-preview`, `panes.link.from-the-pane-menu`, `panes.link.colour-chip`
- Tests: PaneLinkTests.swift (not yet written), PaneLinkColourChipTests.swift (not yet written)
- Depends on: 6.1
- Size: M

#### Step 7.2 — linked panes follow each other in page coordinates: scroll, zoom, the magnifier, words filling their box (#5436, #4726, #4728)
- Behaviours: `panes.link.follow-in-page-coordinates`, `panes.link.magnifier-follows`, `panes.zoom.sync-across-panes`, `panes.words.fill-bounding-box`
- Tests: PaneLinkFollowTests.swift (not yet written), WordsFillBoxTests.swift (not yet written)
- Depends on: 7.1
- Size: M

#### Step 7.3 — drag from one pane to another to connect them (#4666, #4881)
- Behaviours: `panes.library.drag-to-connect`
- Tests: PaneDragToConnectTests.swift (not yet written)
- Depends on: 7.1
- Size: S

The line is marked DESIGN: the owner rules on the gesture before this step is briefed.

### Stage 8 — the built-in workspaces and the default layout

#### Step 8.1 — Transcribe, Browse and Compare as ruled; Save Current as a workspace (#4877)
- Behaviours: `panes.transcribe.horizontal-two-rows-vertical-strip-left`, `panes.browse.library-narrow-left`, `panes.compare.two-images-plus-inspector`, `panes.workspace.save`
- Tests: fichero/Tests/Unit/general/Views/Shell/BuiltInWorkspaceLayoutTests.swift, fichero/Tests/UI/general/Shell/WorkspaceReadCompositionUITests.swift, WorkspaceSaveCurrentTests.swift (not yet written)
- Depends on: 5.2
- Size: M

#### Step 8.2 — the chat below the sidebar in a split; the Library strip; one or two Readers below it (#4705, #4732, #1856, #4733)
- Behaviours: `panes.chat.below-sidebar`, `panes.chat.collapsible-split`, `panes.library.horizontal-icon-strip`, `panes.reader.one-or-two-below-browser`
- Tests: fichero/Tests/Unit/general/Views/ChatMountTests.swift, fichero/Tests/Unit/general/Views/Shell/BuiltInWorkspaceLayoutTests.swift, ReaderBelowStripTests.swift (not yet written)
- Depends on: 8.1
- Size: M

### Stage 9 — entities and claims in one view system; the Inspector

#### Step 9.1 — entities and claims are one view system, each with its sources pane (#4705, #4729, #4730)
- Behaviours: `panes.kg.one-view-system`, `panes.entity.sources-pane`, `panes.claim.sources-pane`
- Tests: fichero/Tests/Unit/general/Models/DocumentKGPaneRouteTests.swift, EntitySourcesPaneTests.swift (not yet written), ClaimSourcesPaneTests.swift (not yet written)
- Depends on: 5.2
- Size: M

#### Step 9.2 — the Inspector always present, with icon tabs on every surface (#1199, #1854)
- Behaviours: `panes.inspector-always-visible`, `panes.inspector-chrome-icon-tabs`
- Tests: InspectorAlwaysPresentTests.swift (not yet written), InspectorIconTabsTests.swift (not yet written)
- Depends on: 6.1
- Size: M

### Stage 10 — the environment reaches every pane; restored state holds (bug fixes, so they may run first)

#### Step 10.1 — one environment boundary over every hosted pane; scene roots carry a fallback; the toolbar and Inspector survive restored scene state; a PDF click does not reload (#4682, #4897, #4774, #4558)
- Behaviours: `panes.environment-boundary-covers-every-hosted-pane`, `panes.scene-roots-carry-a-fallback-environment`, `panes.toolbar-inspector-survive-restored-scene-state`, `panes.preview.pdf-click-reloads`
- Tests: PaneEnvironmentBoundaryTests.swift (not yet written), SceneRestoreChromeTests.swift (not yet written), PreviewPDFClickTests.swift (not yet written)
- Size: M

### Stage 11 — view choosers (section I; PROPOSED, briefed only once the owner answers its ten questions)

#### Step 11.1 — what a pane shows is not what counts; one page view per window; Show Separately; the one-place guard (#6741, #6458, #5436, #6429, #6576, #2093, #4880)
- Behaviours: `panes.choosers.shown-is-not-what-counts`, `panes.choosers.one-page-view-per-window`, `panes.choosers.show-separately`, `panes.choosers.one-place-guard`
- Tests: test_check_view_choosers_one_place (scripts), ViewChooserStateTests.swift (not yet written)
- Depends on: 6.2
- Size: M

#### Step 11.2 — the choosers are chips in the bottom bar that say their value and fold, never vanish (#6741, #4880, #6458, #6670, #6563)
- Behaviours: `panes.choosers.chips-in-the-bottom-bar`, `panes.choosers.chip-says-its-value`, `panes.choosers.chips-fold-never-vanish`
- Tests: ViewChooserChipTests.swift (not yet written), ViewChooserFoldTests.swift (not yet written)
- Depends on: 11.1
- Size: M

#### Step 11.3 — a fresh window shows what counts; the Inspector marks what is shown; the second doors read the one state (#6420, #6421, #6429, #7109, #5435, #6741)
- Behaviours: `panes.choosers.fresh-window-shows-what-counts-and-kinds-carry`, `panes.choosers.inspector-marks-shown-and-sets-default`, `panes.choosers.second-doors-read-one-state`
- Tests: ViewChooserFreshWindowTests.swift (not yet written), ViewChooserSecondDoorsTests.swift (not yet written)
- Depends on: 11.2
- Size: M

### Stage 12 — the main window's toolbar (section J; owner 2026-12-21; DRAFT for review)

Bug fixes, so they may run first.

#### Step 12.1 — one customizable toolbar per window, each item identifier once; a new window never throws (#8345)
- Behaviours: `panes.toolbar.one-customizable-toolbar-per-window`
- Tests: CustomizableToolbarTests.swift, NewWindowToolbarUITests (not yet written)
- Size: M

#### Step 12.2 — the sidebar toggle reopens the sidebar by every route (#8344)
- Behaviours: `panes.toolbar.sidebar-toggle-always-reopens`
- Tests: SidebarColumnStateTests.swift, SidebarToggleUITests (not yet written)
- Size: S

#### Step 12.3 — Activity sits beside the engine item, not with Search (#8343)
- Behaviours: `panes.toolbar.activity-sits-with-the-engine-item`
- Tests: ToolbarGroupingTests.swift
- Depends on: 12.1
- Size: S

#### Step 12.4 — the Compare workspace shows one column per reading pass, with agreement and a ranking (#8387)
- Behaviours: `panes.compare.one-column-per-pass`, `panes.compare.disagreement-and-score`, `panes.compare.ranking-and-use-reader`, `panes.compare.pass-picker-one-image`, `panes.compare.line-finding-faults-visible`
- Tests: test_compare_columns_name_their_readers_8387.py (to write), CompareWorkspaceColumnsTests.swift (to write)
- Depends on: 8.1
- Size: M

## Known bugs to fix (already observed by the creative director)

1. ~~**Claims don't reset on library change**~~ — **FIXED 5b709aca0** (F5): Claims + Entities
   now key their reload on the library and reset on a switch; pinned by
   `ClaimsLibraryReloadKeyTests`. Built + tested green.
2. ~~**Pin shares across split halves**~~ — **FIXED** (F3, all pane kinds): pin is now
   per-split-half for Reader (was already), Preview (474802124), and Library (070cd1115).
   Preview/Library pin moved into per-sub-pane hosts (`PreviewSplitPaneHost` /
   `LibrarySplitPaneHost`) mirroring the Reader; a monotonic `libraryPinClearToken` carries
   the cross-cutting search-clear to the per-instance library pins. Pure seams
   (`PreviewPanePin`, `LibraryPanePin`); pinned by `PreviewPanePinTests` (6) +
   `LibraryPanePinTests` (7). Built + green.
3. **Preview isn't always there** (F6) — plan==render parity; close the #4525 gap.
4. **Chat prompt is under the image, not under the chat** (`panes.chat.below-sidebar`) — move
   the chat history + input into the left sidebar beneath the folder tree.
5. **No two-of-a-kind panes** (F7) — the enabler for 3 previews side-by-side; the pane-list
   generalization. (Larger, sequenced after the convergence decisions.)

Split-affects-both-columns and shared-zoom are in **Verify-on-build** above, not here — the
code splits per focused slot and holds zoom per-instance, so those need a live repro first.

These are the first wave to pin — each needs a pinning test that asserts the *behavior* (not
the code, per the capability-scrape ruling) and a fix that makes it pass. Delivering the
Mail-style default (§Default composition) is the companion layout work, and falls out almost
free once the pane list (F7) exists — a default is just a starting list.

## Findings (code evidence, 2026-09-13)

Paths relative to `fichero/fichero/`. From a read-only code map; every line verified **at the
time of the audit**. HISTORICAL: F1's second renderer and the symbols it names
(`widescreenPaneRow`, `centerContentRouting`'s raw switch) were deleted 2026-09-17 (#4683). The
findings stand as the record of why the migration was needed, not as a description of the code now.

- **F1 — Two centre renderers.** `Views/Shell/ContentView/Layout/PaneSpec.swift:15-46,78-225`
  (`PaneSpec`, `widescreenPaneSpecs`, `widescreenPaneRow`) runs only in
  `LayoutMode.widescreen`; `Views/Shell/ContentView/Layout/ContentView+SidebarLayout.swift:143-213`
  (`centerContentRouting`, a `switch LayoutMode`) is the legacy `.standard`/`.none` path.
  The `.none` branch there (170-180) is **dead** — an earlier `!showsPreviewPane` guard
  (line 154) diverts first.
- **F2 — Three pane vocabularies.** `Views/Shell/PaneVisibility.swift:5-7` (`grid/canvas/reading`)
  vs `PaneSpec.swift:16-20` (`library/preview/reading/chat`) vs
  `Views/Shell/WindowLayout/WindowWorkspace.swift:41-52` (`showLibraryPane/…`).
- **F3 — Pin scope split.** *(FIXED — Preview 474802124, Library 070cd1115: pin moved into
  per-sub-pane hosts `PreviewSplitPaneHost`/`LibrarySplitPaneHost` with pure seams
  `PreviewPanePin`/`LibraryPanePin`; library reset via a monotonic `libraryPinClearToken`.)*
  Reader: per-instance `@State` inside the pane —
  `Views/Reader/Page/ReadingPaneView.swift:131-135` (`isPinned`, `pinnedDocument`, …),
  read at `:167-170`, toggled at `:544-555`; the type doc (`:6-9`) states independence-per-split
  as the goal. Preview: `@State var pinnedPreviewDocument` on `ContentView` —
  `Views/Shell/ContentView/ContentView.swift:60-62`, toggle at
  `ContentView+PreviewPaneHead.swift:116-119`; each split half's head reads the one shared
  property. Library: `@State var pinnedLibrary` on `ContentView` — `ContentView.swift:63-64`.
  Entities/Claims: no pin affordance.
- **F4 — Zoom is per-instance (no shared store).** `ReadingPaneView.swift:136`
  (`@State var webZoom`), `Views/Preview/PDFViewer/PDFPageWithToolbar.swift:38`
  (`@State var zoom = PDFZoomController()`); `SplittablePane.swift:516-521` invokes the
  content closure per slot → distinct `@State`. No `AppStorage`/`SceneStorage`/doc-id-keyed
  zoom store exists. **The CD's "split shares one zoom" is unexplained by the code — LIVE
  REPRO NEEDED** before spec'ing a fix.
- **F5 — Claims not keyed to library.** Entities: `EntitiesLibraryContent.swift:64`
  (`.task { store.loadEntities(…) }`, no `id:`), store is per-library
  (`Models/EntityStore.swift:46-47`, injected `LibraryWorkspaceRoot.swift:96`). Claims:
  `ClaimsLibraryContent.swift:65` (`.task(id: folderId)`), model cached
  `@State … model ?? LibraryClaimsModel(service:)` (`:66`), service captured permanently
  (`LibraryClaimsModel.swift:29-33`); library-wide row has `folderId == nil` both sides of a
  switch (`LibraryView+ContentBranches.swift:215`) so `.task(id:)` never refires.
  `ContentView.handleLibraryChange()` (`ContentView+StateEvents.swift:316-331`) clears
  detail/selection/search/KG-focus but neither KG table.
- **F6 — Plan claims preview content the view won't render.** `PaneContentPlan.swift:82-162`
  vs `ContentView+DetailLayout.swift:226-306` (`previewView` renders only `.library`; comment
  "the remaining #4525 step" at `:298-300`). Also `.none` gate
  (`ContentView+ActionsClaim.swift:68-69`) and collapse order (`Models/LayoutMode.swift:186-207`).
- **F7 — Fixed slots, not a pane list.** `WidescreenPanePlan` = four `Bool`s
  (`Models/LayoutMode.swift:128-135`); `widescreenPaneSpecs` appends one spec per flag
  (`PaneSpec.swift:78-102`); `PaneSpec.Kind` a fixed 4-case enum with an exhaustive
  `kindContent` switch (`:173-225`). A boolean can't count past one → no two-of-a-kind.
  Split caps 2×2 (`SplittablePane.swift:156-166`) but every sub-pane renders the *same*
  content closure → identical-kind panes only. `paneKindOverrides` (`ContentView.swift:65-67`)
  can only trade the reading slot to a 2nd preview, not add a 3rd.

## Test matrix (from the coverage audit)

The pane system's **pure-model** layer is well-tested (`PaneVisibilityTests`,
`PaneContentPlanTests`, `WindowWorkspaceTests` split-routing + snapshots,
`WorkspaceLayoutDefaultsTests`, `ContentViewPersistenceTests`). The gaps are the exact
reliability concerns — each is the first-wave pinning test:

| Concern | Today | Required pinning test (behavior, not source-scrape) |
|---|---|---|
| Split focused-only isolation | routing keys tested, isolation not | splitting pane A does not change pane B's split count |
| Pin under split (F3) | 0 behavior tests (2 source-scrapes) | pin left preview split-half; right half stays live; unpin releases — for Preview/Library like Reader |
| Zoom independence (F4) | 0 tests | zoom one split half; the other's zoom is unchanged (after a live repro confirms the report) |
| Claims reset on library change (F5) | MISSING (both tables) | switch library → Claims (and Entities) show the new library's rows, not stale |
| Plan==render (F6) | plan tested, render-parity not | for every mode the plan marks preview `.content`, the view renders content |
| N-pane / two-of-a-kind (F7) | capped, untested | the pane list can hold two `.preview` entries with different content |
| Convert the seed-write scrape | `WorkspaceLayoutDefaultsTests::testTheSeedAndTheWriteBackAreBothWired` is a baselined scrape | drive the view/store, toggle a pane, assert `WorkspaceLayoutDefaults` was written |

## Verify-on-build (before spec'ing a fix)

Two CD reports are NOT explained by the code as written; confirm empirically on a running
build before treating them as bugs:
- **Shared zoom across a split** (F4) — split a reader/preview, zoom one half, watch the other.
- **Split affects both columns** — the code splits per focused slot in `.widescreen`; if the
  report reproduces, capture which `LayoutMode` and pane it happens in (likely the legacy path).

## Design decisions — RATIFIED 2026-09-13 (creative director)

1. **Generalize to a pane list — YES, after the safe fixes.** (F7) The plan becomes an
   **ordered pane list** instead of four Bools. **A pane entry carries a *kind* AND a
   *scope*** (which library / document / folder it shows), not just a kind — so the list
   can hold **different previews, different readers, or even different LIBRARIES side by
   side** (CD, 2026-09-13: "we want to be able to have different libraries, or different
   previews, or readers"), not merely N-of-one-kind. Enables 3-previews (original · words ·
   reader), heterogeneous compositions, and saved workspaces; the Mail default becomes just
   a starting list. Sequenced *after* F3 (pin) + F6 (plan==render). Open sub-questions: the
   cap (max panes per row); whether 2×2 split stays once a list can add more of a kind; and
   how a pane's scope is chosen/persisted (a per-pane library/document picker). Chat is NOT
   a row pane in this model — it lives inside the sidebar (`panes.chat.below-sidebar`).
2. **Zoom — independent + opt-in sync.** (F4) Each split half zooms alone (matches the
   code); a "sync zoom" toggle links them on request. Still confirm the live repro of the
   "shared zoom" report first, in case there's an actual bug to fix underneath.
3. **Retire the legacy renderer — YES, one renderer.** (F1) Every layout mode routes through
   the pane-list path (`.none`/`.standard` = a shorter list); behavior can't diverge by mode.
4. **Entities & Claims — YES, one view system.** (F5) Shared data-lifecycle, selection,
   reset, pin — differing only in row content + open-target. F5 already aligned their reset.

## Design decisions — RATIFIED 2026-09-14 (creative director)

**Every layout is one workspace.** There is no "bottom preview mode" vs "side preview mode" —
those are the *same* nestable pane list drawn two ways, and the fact that one has pane heads
(breadcrumb, close) and the other doesn't is the F1 two-renderer bug, not a feature. The
reliability north star lands as: **one pane-list model, one renderer, and layouts are just
saved instances of it.** Worked examples the creative director wants expressible (all the same
model, different nesting):

- a table above a reader, beside a tall full-height preview;
- three previews side by side;
- a list at the top with a related-files list to its right, then three previews below it;
- three previews across the top with one long-thin library beneath;
- three previews and a reader, with a long-thin library.

5. **Workspace Manager — a dialog.** A simple manager to **add, delete, and rename** workspaces
   and **assign each a keyboard shortcut, ⌘⌥1 through ⌘⌥9**. Built-in starting workspaces (the
   Mail default, three-up preview, reader+preview) ship as ordinary entries the user can keep,
   edit, or delete — nothing is privileged. Pressing a bound shortcut switches the window's pane
   list to that workspace. This is the surface on top of the F7 pane-list model (a workspace IS
   a `PaneList`, already `Codable`).
6. **Workspaces double as the test fixtures (design-led testing).** Each ratified workspace is a
   named `PaneList` fixture; the tests assert the *spec's* workspace composes and renders as
   specified (kinds, order, split axis, pane heads present), never the code's internals. Adding
   a workspace to the manager adds a fixture; a test that breaks means the renderer diverged
   from the spec, which is exactly the F1 divergence we're closing.
7. **Accessibility is first-class, not a follow-up.** ⌘⌥1–9 workspace switching; full keyboard
   navigation *between* panes (focus ring moves pane→pane) and *within* the focused pane; every
   pane head (breadcrumb, close, kind switch) reachable and labelled for VoiceOver. A workspace
   the keyboard can't drive is not done.

## Existing machinery — inventory 2026-09-14 (what to keep, what to retire)

A read-only code map found the workspace feature is **already LIVE**, not a stub — so F7 is a
*consolidation*, not a build-from-zero:

- **Catalog + persistence exist.** `WindowWorkspace.swift` defines `SavedWindowWorkspace`
  (id·name·savedAt·`WindowLayoutSnapshot`) and `WindowWorkspaceCatalog`; `WindowWorkspaceStore`
  (`.shared`, `@Observable`) persists them to `UserDefaults` (`window.workspaces`). Save / apply
  / remove all work (`ContentView+LayoutChooser.swift` `captureLayoutSnapshot` /
  `applyLayoutSnapshot`).
- **The Workspaces toolbar icon is live.** `ContentView+Toolbar.swift:229` → `workspacesMenu`
  (`ContentView+LayoutChooser.swift:90`), SF Symbol **`rectangle.grid.1x2`**, a populated
  dropdown (Layouts · Split · Built-ins · Saved · Save Current… · Delete · Toolbar Buttons). A
  menu-bar twin exists (`WindowLayoutCommands` → `WorkspaceCommandsSection`).
- **TWO redundant built-in sets — RETIRED 2026-09-15/2026-09-18.** `BuiltInWorkspace`
  (`.reading/.cataloguing/.everything`, with bars+toolbar) was deleted first; `WindowLayoutPreset`
  (`.libraryOnly/.reading/.everything`, visibility-only) and its `WindowLayoutCommands.applyPreset`
  verb were deleted 2026-09-18, confirmed callerless first — there is now ONE built-in catalog,
  `BuiltInWorkspaceLayout` (the five below). Enforced by `WorkspaceSystemBoundaryTests.
  testNoParallelLayoutPresetSystemBesideWorkspaces`.
- **The model split was the core debt — CLOSED 2026-09-18.** Saved workspaces used to persist only
  a `WindowLayoutSnapshot` (six `showXPane` Bools + `splits:[String:PaneSplitCounts]` +
  `paneKindOverrides`) while the F7 model was `PaneList` (fichero-core/Sources/FicheroCore/Panes/PaneNode.swift:204), NOT connected.
  `WindowLayoutSnapshot.paneList: PaneList?` connects them: capture = `activePaneList`, apply =
  assign it, so workspaces, claims, entities, reader and preview all render through the single
  path via the one field a saved arrangement was missing. See `panes.workspace.save`/`.reopen` and
  `workspaces.persist-applied-list` in §Behaviors D. The legacy `paneKindOverrides` WRITE side is
  now dead too (its live consumer, `SplitCommandRouting`, is deleted) — the `Codable` field stays,
  decode-only, for an old snapshot that has it.
- **Dead flags:** `LayoutMode.keyboardShortcut` (unbound metadata) — delete on the way through.
  `ToolbarVisibilityPlan` is deleted; a saved snapshot's old `toolbar` key is ignored on decode.

## The built-in workspaces — v2 SHIPPED 2026-09-16 (FIVE, ⌘⌥1–5)

The v1 built-ins (shipped 41880cde9) only show/hide panes. The CD's brief (2026-09-15): make them
**real compositions** — Mail-style and other genuinely useful arrangements grounded in who uses the
app (an archivist browsing; a reader; a transcriber who wants the page image, its word boxes, and an
editor at once; someone on a width-sensitive script who needs those stacked vertically; a collator).
Each workspace is a `PaneList`. The sidebar (with chat beneath) is always present and is NOT a centre
pane. `H[…]` is a horizontal row, `V[…]` a vertical stack.

**SHIPPED (dfa937946, CD live 2026-09-16): the built-in set is FIVE, ⌘⌥1–5.** `BuiltInWorkspaceLayout`
enumerates exactly `read · browse · transcribe · transcribeTall · compare`. **Catalogue and Claims were
dropped** (the cataloguer / KG-research personas), and there is **no separate "Default Layout"** — a
fresh window seeds to **Read** (see the seed changelog below). Inspector is kept as an available
add-on pane, not one of the five defaults. Pinned:
`Tests/Unit/general/Views/Shell/BuiltInWorkspaceLayoutTests.swift`
(`allCases.count == 5`; `compare.defaultSlot == 5`; Read composes exactly ONE library leaf;
Transcribe·Tall is three-long).

| # | ⌘⌥ | Name | Composition | Persona | Built |
|---|---|---|---|---|---|
| 1 | 1 | **Read** | `[ library(docs,table) · reading ]` beside `preview(image)` | reader (default seed) | **[OK]** |
| 2 | 2 | **Browse** | `H[ library(docs,icons) · preview(image) · reading ]` | archivist browsing | **[OK]** |
| 3 | 3 | **Transcribe** | `V[ H[ preview(image) · reading ] · library(icons strip) ]` | transcriber | **[OK]** |
| 4 | 4 | **Transcribe · Tall** | `V[ H[ preview(image) · preview(words) · reading/editor ] · library(icons strip) ]` (three-long over strip) | width-sensitive scripts | **[OK]** |
| 5 | 5 | **Compare** | `V[ H[ preview(image)@A · preview(image)@B · reading ] · library(icons strip) ]` | collation | **[OK]** |
| 6 | 6 | **Library** | `[ library ]` alone | browsing a project | **[GAP]** (#4969) |
| 7 | 7 | **Preview** | `[ preview(image) ]` alone | looking at one page | **[GAP]** (#4969) |
| 8 | 8 | **Two Previews** | `H[ preview(image) · preview(image) ]` side by side | comparing two pages | **[GAP]** (#4969) |
| 9 | 9 | **Library + Reader** | `H[ library · reading ]` | reading through a project | **[GAP]** (#4969) |

- `panes.builtin.nine-defaults` — **[GAP]** (#4969) four more built-in workspaces follow the five
  above, in this order: Library only, Preview only, Two Previews side by side, and Library +
  Reader, on ⌘⌥6–9. The pane icons stay as they are (#5027). (Ruled 2026-10-04.)

The removed Catalog / Knowledge / Everything workspaces (former #7–9) are **not built**. ⌘⌥6–9,
formerly free for user-saved workspaces (the slot→workspace map), go to the four defaults above
(ruled 2026-10-04, #4969). Their compositions above are retained only as
design history for when the cataloguer / KG-research personas return.

Grounded in the surface inventory (2026-09-15): `preview(words)` = the preview pane with the OCR
word-box overlay on (`OCRGeometryOverlay`, today a global `imagePreview.inlineTextEnabled`);
`library(claims|entities)` = the library pane on the `LibraryContentKind` axis (sidebar-driven today);
`inspector(...)` = the `.inspector()` sibling's `InspectorSection` (source/notes/knowledge/artifacts);
`@A/@B` = `PaneScope.documentId` pins (already in the model); `V[…]` = `SplitAxis.vertical` (already
rendered).

### Model changes the v2 workspaces need (the PaneList migration)

A pane leaf must carry **per-pane configuration**, not just kind + scope — this is the heart of the
migration (CD-approved 2026-09-15):

1. **`PaneKind.inspector`** (new) + a `kindContent` branch that hosts the existing inspector content
   as a centre pane (today it is a `NavigationSplitView` sibling).
2. **Library-pane config on the leaf:** `contentKind` (documents / entities / claims — the existing
   `LibraryContentKind` axis) and `displayMode` (the existing `LibraryLayout`). So one leaf renders
   "library, claims, as a table."
3. **Preview-pane config on the leaf:** `lens` (preview / edit) and a `wordBoxes` overlay flag —
   making today's global `imagePreview.inlineTextEnabled` per-pane, so Transcribe can show a plain
   image beside a word-box image.
4. **Saved workspaces become `PaneList`** (replacing `WindowLayoutSnapshot`'s six Bools), applied by
   setting the window's pane list. Collapse `BuiltInWorkspace` + `WindowLayoutPreset` into these nine.

Shortcuts: a **slot→workspace map** (CD-approved 2026-09-15) — the nine ⌘⌥ slots are one app-wide
mapping the Manager edits; each slot points at exactly one workspace (built-in or saved); no
conflicts by construction; the nine above are the default mapping. The Workspace Manager dialog
(add / delete / rename / rebind slot) is built now, CD to verify visually.

## F7 implementation plan — one renderer (2026-09-14)

Behavior-preserving increments, each build+unit-gated; the CD verifies each visually:

1. **Pure seam [done, then deleted 2026-09-17].** `PaneList.forLayout(mode:showsPreview:showsDocumentGrid:widescreen:)`
   was the bridge from the Bool-driven modes to a `PaneList`; once a workspace was always applied
   it had no production caller and went with the second renderer (#4683). Historical:
   reproduces `centerContentRouting`'s branch structure AS DATA; `.standard` bottom-preview becomes
   a `split(.vertical,[library,preview])`. Unit-tested in `PaneListTests` (mode→composition, the
   "same system" contract that preview is a pane in both side and bottom modes).
2. **One node renderer [done as `paneListRow`; `widescreenPaneRow` deleted 2026-09-17].**
   Original plan: generalize `widescreenPaneRow` into `paneRow(_ list: PaneList)` that
   renders a node recursively — leaf → `kindContent` (its head chrome + `.clipped()`); split →
   H/VStack of children along the axis with the existing `ResizableDivider`. Route `centerContent`
   through `paneRow(PaneList.forLayout(...))` for the non-compact path; the compact reader flow is
   unchanged. Retire the `centerContentRouting` switch and its raw `PlatformVSplitView`. Result:
   bottom preview gains the breadcrumb/close head and the clip, and toggles act in every mode.
3. **Inspector as a `PaneKind`.** Add `.inspector` so #6/#9 compose in the list rather than as a
   `NavigationSplitView` sibling.
4. **Workspaces on `PaneList`.** `SavedWindowWorkspace.layout` gains/derives a `PaneList`; apply
   sets the window's pane list; collapse `BuiltInWorkspace`+`WindowLayoutPreset` into the nine.
5. **Workspace Manager dialog + ⌘⌥1–9** (2026-09-14 ratified): add/delete/rename/bind, keyboard
   + VoiceOver reachable.

## Decisions needed to continue (2026-09-14) — for the CD

The one-renderer and the first six built-in workspaces (⌘⌥1–6) shipped; these block the rest:

1. **The ⌘⌥1–9 shortcut model** (blocks saved-workspace rebinding + the Manager). Two shapes:
   - **(A) per-workspace `shortcutNumber`** — each workspace optionally owns a number; the app
     resolves conflicts. Simple to store, but two workspaces can claim the same key.
   - **(B, recommended) a slot→workspace MAP** — the nine ⌘⌥ slots are a single app-wide
     mapping the Manager edits; each slot points at exactly one workspace (built-in OR saved),
     so there are no conflicts by construction and the built-ins are just the default mapping.
   Today built-ins own ⌘⌥1–6 by list position (a special case of B). Recommend B.
2. **Workspaces #7–9** (Compare, Claims, Entities). Compare needs two preview panes with
   different scopes (only `PaneList` expresses that, not the six-Bool plan); Claims/Entities
   need the library pane's *view mode* to be part of the workspace. Both imply moving saved
   workspaces onto `PaneList` + adding a per-pane view-mode/scope. Ruling needed on that model.
3. **The Manager dialog** — data ops exist (save/remove/rename); the dialog UI is built once
   the CD can verify it visually (RenderPreview is toolchain-blocked in the agent environment).

## Resolved 2026-09-15 (creative director)

- **Save = layout only.** A saved workspace (and each built-in) captures the pane composition +
  per-pane config, NOT the live selection; panes re-fill from context. Pinning a specific
  document (Compare's A/B) is an explicit per-pane opt-in (`PaneScope.documentId`).
- **Magnifier zoom = independent + a sync toggle.** Each pane zooms alone; a "sync zoom" toggle
  links panes in a workspace on request (matches the code). Confirms the 2026-09-13 ruling.
- **Word-boxes default = recognised text inside each box** (proof the transcription in place); a
  pane-head switch drops to outlines-only.
- **Claim/Knowledge subjects = the full set** — people, places, organizations, events, concepts,
  citations, works, dates-as-subjects (supersedes the "richer subject types" open question).

## RATIFIED 2026-09-15 — ONE system, enforced by tests (creative director)

> "Don't have two workspace systems, two rendering systems, etc. We want one system, well done."

The pane/workspace feature shipped as a **half-finished migration** (spec §"Current architecture"):
a legacy Bool-visibility system (`BuiltInWorkspace` presets, `WindowLayoutPreset` "Layouts",
`WindowLayoutSnapshot`, the `showXPane` toggles) running *alongside* the F7 `PaneList` model. Two
systems for one job is the reliability root. This ruling closes it: there is exactly ONE of each,
and a **guardrail test** keeps the second from growing back.

- `workspaces.one-system` — **[RATIFIED → enforced]** A workspace **is a `PaneList`** — built-in or
  saved, there is one model. The built-in defaults are `BuiltInWorkspaceLayout` (**FIVE v2
  compositions as of 2026-09-16, ⌘⌥1–5** — Read · Browse · Transcribe · Transcribe·Tall · Compare;
  Catalogue + Claims dropped); user workspaces are saved `PaneList`s (⌘⌥6–9). The legacy
  `BuiltInWorkspace` enum and the `WindowLayoutPreset` "Layouts" presets are **deleted**, not
  hidden. *Enforced:* `BuiltInWorkspaceSystemTests.noLegacyWorkspaceSystem` — a source guardrail
  that greps the app target and fails if `BuiltInWorkspace`/`WindowLayoutPreset`/`applyBuiltIn`/
  `applyLayoutPreset` reappear (their deletion is also compile-time). One list of defaults in the
  menus, never three competing lists.
- `panes.one-renderer` — **[RATIFIED → enforced, tightened 2026-09-17]** The window centre is
  drawn by ONE path: `paneListRow(activePaneList)`. `activePaneList` is **non-optional** — a
  workspace is always applied — so there is no fallback branch and nothing to fall back to. The
  earlier two-path shape (`paneComposition` for a derived default, `paneListRow` for an applied
  workspace) was deleted (#4683): the derived default had been unreachable since the workspace seed
  landed, and an unreachable second renderer is where drift hides. Deleted with it:
  `PaneList.forLayout`, `WidescreenVisibility`, `widescreenPaneRow`, `paneDivider`,
  `paneContent(for:)`. *Enforced:* `WorkspaceSystemBoundaryTests` asserts the routing file
  contains `paneListRow(activePaneList)` and contains neither `paneComposition(` nor
  `PaneList.forLayout(`, and asserts `activePaneList` is declared non-optional — so reintroducing
  either the second renderer or the Optional that kept it alive fails a test by name.
  *Residue RESOLVED 2026-09-18:* menu Split now routes through `activePaneList.splittingLeaf`
  (#4685; `widescreenPaneSpecs`/`SplitCommandRouting` deleted, confirmed callerless first) and the
  three legacy visibility Bools are DELETED, not merely bypassed (#4687; `paneVisibility` derives
  from `activePaneList.kinds`, so there is nothing left for toolbar/menu state to drift from).
  One renderer, one model — see the 2026-09-18 changelog entry above for the full list.
- `panes.instance-safe` stays enforced by `everyBuiltInIsInstanceSafe` (below) — one system does not
  mean one pane; two same-kind panes are fine, and the structural guard keeps them loop-free.

**Migration order (each increment built + committed before the next):** (1) instance-safety fix;
(2) delete the legacy built-in/preset lists + wire ⌘⌥1–6 to `BuiltInWorkspaceLayout`; (3) saved
workspaces store a `PaneList`, the window is *always* a `PaneList`, the Bool-visibility path retired;
(4) split/close act on the focused leaf instance (`panes.split.focused-only` /
`panes.close.this-pane-only`). Tests grow with each step and cite the behavior id they pin.

### Increment 3 — RATIFIED 2026-09-15 (evening, CD): PaneList is the ONE split model

> "We might want 3 columns, one long below — or even four columns and 2 below. And remember: one
> system, not multiple systems."

- `workspaces.pane-list-is-the-split-model` — **[GAP]** (#4705) **[RATIFIED]** the window is ALWAYS a `PaneList`, and
  ALL splits — including the rich compositions the CD wants (3 columns over one wide pane; 4 columns
  over 2) — are expressed by `PaneList`'s NESTED splits, e.g. `3-cols-over-1-wide` =
  `split(.vertical, [ split(.horizontal, [a, b, c]), d ])`; `4-over-2` =
  `split(.vertical, [ split(.horizontal, [a,b,c,d]), split(.horizontal, [e,f]) ])`. Nesting already
  expresses everything `SplittablePane`'s in-slot 3-per-axis / 2×2 grid did, and more, so the head
  "+" and the window Split commands must build these into the `activePaneList` (`splittingLeaf` +
  friends), NOT the leaf's own `SplittablePane`. The `SplittablePane` split mechanism is then RETIRED
  — its 3-per-axis/grid model is the "second system" this consolidation removes. One model, one place
  splits live, and a workspace saves exactly what you see.
- Consequence: `PaneNode` may need equal-flex weights (or explicit ratios) so "one long below" reads
  as a greedy row under three short columns — the height policy `verticallyFramedPane` fakes today
  becomes per-node data on the `PaneList`. Split/close then act on the focused leaf uniformly
  (close already does, via `\.paneCloseAction` → `removingLeaf`; **2026-09-18: the window Split
  commands now do too**, via `activePaneList.leafIDs(of: kind).first` → `splittingLeaf` — a
  plain function call resolving `focusedPane ?? paneFocusHint`, not a per-leaf environment seam
  like `\.paneCloseAction`'s, since the menu commands aren't inside a specific leaf's own view
  subtree the way the pane head's close button is. See `panes.split.focused-only` for the
  Compare instance-precision caveat this leaves open).

### Pane-linkage color coding — IDEA 2026-09-15 (CD), for design

- `panes.linkage-color` — **[GAP/IDEA]** (#4666) In a multi-column workspace (Compare especially) it isn't
  obvious which library/list drives which preview/reader. Idea: tint each linked pane GROUP with a
  soft background color — the Xcode-theme-picker model (colored row bands) — so "this list → this
  preview → this reader" reads at a glance. Each `PaneScope` group (a column's library + the panes
  that follow its selection) shares one tint; unlinked/independent panes stay neutral. Needs a design
  pass: how tints are assigned (per column? per scope link?), how quiet they stay (Golden-Gate
  restraint — a wash, not a highlight), and dark-mode behavior. Captured from the CD's Xcode
  theme-picker reference. (Designed by the 2026-10-04 ruling on #4881: `panes.link.colour-chip`.)

## Rulings

- **2026-10-04 (#4977):** a split opens the complementary pane (a Library opens a Preview, and on
  along the Library → Preview → Reader chain), except a Preview, which splits to another Preview
  (`panes.split.opens-the-complement`).
- **2026-10-04 (#4969):** four default workspaces are added after the existing five (Read, Browse,
  Transcribe, Transcribe Horizontal, Compare): Library only, Preview only, Two Previews side by
  side, and Library + Reader, on ⌘⌥6–9; the pane icons stay (#5027) (`panes.builtin.nine-defaults`).
- **2026-10-04 (#4881):** pane linking is explicit, by colour chips on the pane heads; panes with
  the same colour follow each other, and a new split joins its parent's group
  (`panes.link.colour-chip`).
- **2026-10-04 (#4886):** any Entities pane drives the Claims pane directly below it; with no entity
  selected, the Claims pane shows every claim in its scope. Owned by `kg/kg-tables.md`
  (`kg.tables.entities-master-claims-detail`).

## Decisions

- 2026-11-28 owner: q.22 Is the pane head wholly the owner's, with no builder lane on those files until the owner says? Answer: evening: the owner quit the Xcode polish session and handed the owner-polish branch and the pane head to the builder (lane owner-polish). (moved from the questions list, #8514)
- undated: Decision with no spec home or a partial one: Navigation: one serialisable Location (document, page, box, statement, entity, surface), one resolve route, the MCP reveal tool (deleted 2026-07-12 design, 836cfbfcbc); the code exists (LocationService.swift, the MCP tool) with no spec for its contract. Phase 2. (moved from the master plan of 2026-11-28, §15.1 row 6, #8514)
- undated: Decision with no spec home or a partial one: Rule: a window's views read the window's library, never the reserved global one (a bug met four times; deleted ontology-owning-library-plan and global-library-scope-sweep, b6e91e7476). No such rule found in the specs. Phase 2. (moved from the master plan of 2026-11-28, §15.1 row 8, #8514)
- 2026-12-10 manager: The UX review of the 27 capabilities the server has and whose home in the app is unclear: the homes that decide windows are placed first. (moved from the old build order, §In order, #8514)
- 2026-06-11 owner (#2031): Persistent shell: route every mode's detail through ONE shared inspector; modes become views (Search, KG and Mind Palace collapse into views, not modes). Design approved. (moved from the June 2026 agents roadmap, Refined order 2026-06-11, #8514)

## Open questions (for the design lead)

- **Ruled** (manager 2026-11-30; the owner may change it): no name is needed: the Reader is always editable and has no edit mode (`source/editable-reader.md`, question 9), so nothing on screen names one. **Naming.** What do we call editing directly inline within a pane, where each pane may
  carry different settings? ("inline edit mode" / "live edit" / something else?)
- **Ruled** (manager 2026-11-30; the owner may change it): the tables and pickers offer the model's whole enum (person, place, organization, event, concept, citation, other). No type is added to the enum until someone asks for one. (Changed by the owner on 2026-12-13: concept, citation and other are folded together and not offered; the list is `../kg/ontological-layer.md`'s, "The entity taxonomy, in one place".) **Richer subject types.** Claims today anchor people / places / organizations (and the
  model already has event / concept / citation / other). Should the claims tables and
  subject pickers surface the full set — and are there types beyond the current enum the
  creative director wants (objects, works, dates-as-subjects)? (Ties `kg-interactions`
  claim-richness.)
- **Answered** (this spec section G `panes.link.*`; maintainer 2026-10-04: pane linking by colour chips): A link group shown by colour chips. **Sync granularity.** (ANSWERED 2026-10-04 in section G: a link group, `panes.link.*`.) Is magnifier sync a per-window toggle, a per-pair binding, or a
  per-pane opt-in?
- **Ruled** (manager 2026-11-30; the owner may change it): a saved workspace keeps the pane layout and what each pinned pane shows; an unpinned pane follows the selection when the workspace is opened. A live selection is not saved. **Workspace scope.** Does a saved workspace capture a live selection (these four people)
  or only the pane layout, rehydrating selection from context?

## CD runtime review 2026-09-15 (live build) — split/close not pane-scoped

Creative director, running the app (the one-renderer + old split/close wiring still in place):

- `panes.split.focused-only` — **[FIXED, model + isolation]** Splitting one pane splits ONLY that
  pane (pinned by PaneListTests "splitting a pane splits ONLY that pane"; the live per-slot
  `@SceneStorage` isolation landed 2026-08-24). **RESOLVED 2026-09-18** (was "Open — increment 3
  design question" below): the toolbar/menu-bar Split commands now route through
  `activePaneList.splittingLeaf(id, axis:)`, not the leaf's own `SplittablePane` mechanism — a split
  made this way IS stored in the `PaneList` and DOES save with the workspace. See the canonical
  entry in §Behaviors A (above) for the exact routing and the Compare instance-precision caveat
  that remains open.
- `panes.close.this-pane-only` — **[FIXED 2026-09-15, applied path]** Closing a pane in an applied
  workspace now removes THAT leaf from the stored `PaneList` (`removingLeaf(id)`, which collapses a
  singleton split to its survivor and removes a top-level pane in one operation) — never the whole
  row. Wired through a `\.paneCloseAction` environment seam that `PaneHead`'s X prefers over the
  legacy scope-shared close (commit ba575a64e; model pinned by PaneListTests). **UPDATE 2026-09-16
  (dfa937946): the always-a-`PaneList` step landed — `activePaneList` seeds to Read, so the window is
  always the stored `PaneList` and the legacy visibility-Bool path no longer renders.** Split-then-
  close-both is also fixed (the PaneHead close-ladder now collapses an active in-slot split by one
  before removing the whole leaf). **UPDATE 2026-09-18: the split side is now symmetric with close**
  (see `panes.split.focused-only` above) — both act on the stored `PaneList` by leaf id.
- `panes.head.consistent-minimal` — **[PARTIAL]** (implemented, unpinned; #4796) (fixed
  2026-09-16, dfa937946) every pane head is now the same consistent liquid-glass style with
  no per-kind chrome: `PaneFilterBar.showsSeparator` defaults OFF (no Library/Reader
  hairline), and the ChatView standalone `Divider` was removed. `\.isSolePane` additionally
  collapses the head's close control when a pane is the only one. (The preview's minimal,
  line-less, tight style is now the shared one — Golden-Gate restraint.) No test found
  pinning `showsSeparator`'s default or `isSolePane`'s effect — tracked in #4796.
- `panes.inspector.icon-tabs-and-empty-state` — **[GAP]** (#1854) the right-inspector's own tab
  bar should be compact SF-Symbol icon tabs (Xcode-style), and an inspector with nothing
  selected should show a centered "No Selection" placeholder rather than blank or stale
  content. Verified NOT built: `DocumentInspector+TabBar.swift:70` renders
  `Text(facet.rawValue)` — text tabs, not icon tabs — and no "No Selection"/empty-state view
  was found anywhere under `Views/Inspector/`. Distinct from `panes.head.consistent-minimal`
  above, which covers chrome CONSISTENCY (no per-kind hairlines/dividers) — this behavior is
  about the tab bar's own presentation and the empty state specifically, neither touched by
  that fix.
- `panes.head.drag-to-rearrange` — **[GAP, requested]** (#4748) Dragging a pane by the icon at the LEFT of
  its head (the kind/preview icon) should let the user move that pane elsewhere in the composition
  (reorder / re-nest). A direct-manipulation complement to the pane list. New.
- `panes.head.inspector-always-visible` — **[GAP]** (#1199) an inspector column should be a
  stable, always-present rightmost pane across every view (library, reading, KG graph,
  workflow), never disappearing so a user loses their place. Verified NOT true today:
  `ShellLayoutPolicy.swift` takes an `inspectorVisible: Bool` and a `collapseInspector` policy
  that together hide the inspector below a width threshold (`:80-127`) — the inspector is
  conditionally hidden by design, not a bug that slipped through. **Open design tension, not
  decided here:** under the current "one system, every pane is a `PaneList` leaf" architecture
  (`workspaces.one-system` above), the inspector is itself just one pane kind among many — a
  user can already close or rearrange it like any other pane. Whether "always visible, never
  hidden" survives that architecture, or whether the issue's 2026-06-08 framing predates it and
  needs re-scoping to "never auto-collapsed below a size threshold" specifically, is a real
  open question — reshaped, needs maintainer triage, not decided by this pass.
  Built: on the Mac the window can no longer be narrowed below its open panes (see the Built
  note on `m2p.window-minimum-ignores-measured-width`), so resizing there no longer reaches the
  collapse width; it still applies where the platform sets the width (iOS).
- `panes.head.names-its-own-window` — **[PARTIAL]** (fixed 82ae96b9b; #4860 stays open for the
  maintainer to confirm on screen) a pane head names the library ITS OWN window (or, once
  panes carry their own scope, its own pane) is showing — never an app-wide pointer that any
  window could have last written. Was BROKEN: the root crumb and drag payload were built from
  `LibraryManager.shared.currentLibraryId`, the app-wide manager's own property, so with two
  window tabs on different libraries the crumb showed whichever window wrote last — the same
  singleton-pointer mistake `kg.entity.focus-is-per-window` (`kg-entity-inspector.md`) fixed
  for entity focus. Fixed: `LibraryView+PaneHead.swift`'s root crumb and drag payload now read
  the WINDOW's own library. **Found in the same audit, since resolved (2026-09-26)**: the same
  app-wide-pointer mistake in the workflow editor's crumbs, the Reader's crumb drag payload and
  new-window paths, the artifact-lens sites, the claim-card and PDF-toolbar sites and the unused
  helper. No view under `Views/` reads the app-wide pointer now. A deliberate app-level use of `currentLibraryId` (which
  library File > New targets) stays explicit and out of scope, as before. Pinned tree-wide, a STRONGER pin than the per-site tests it replaced
  (the earlier per-site suites checked ten named
  sites and were deleted): `LibraryPointerGuardrailTests.noViewReadsTheAppWideLibraryPointer`
  (file `fichero/Tests/Unit/general/Views/Shell/LibraryPointerGuardrailTests.swift`) scans every
  file under `Views/` for `LibraryManager.shared.currentLibraryId`, so a NEW view reading it
  fails too. Not pinned: the positive half, that each site reads its own `windowState.libraryId`.

- `panes.instance-safe` — **[FIXED 2026-09-15]** a workspace may mount more than one pane of the
  same kind in one window (Compare: two previews, two readers, two libraries). Applying it used to
  beachball: repeated `makeNSView`, "Fetched 8 artifacts / Loaded 0 annotations" repeating, a
  32-second sidebar→content update.
  **Root cause (confirmed, not the earlier selection/shared-state hypothesis):** a window-scoped
  `focusedSceneValue` admits exactly ONE publisher per key. Each pane-list leaf mounts its own
  unsplit `SplittablePane`, so two same-kind leaves both have `isSecondarySplitPane == false` and
  both publish the SAME scene keys (`\.librarySelectAll`, `\.readerLens`, `\.imageZoomActions`, …)
  every frame → SwiftUI's *"FocusedValue update tried to update multiple times per frame"* fault →
  recursive scene-graph invalidation → the remount storm. It's the exact fault the intra-`SplittablePane`
  library split already fixed via `\.isSecondarySplitPane` (LibraryView+KeyboardShortcuts,
  `applyFocusedActions`); the applied-workspace path defeated that guard because each leaf is its own
  pane, never marked secondary.
  **Fix:** `PaneList.secondaryLeafIDs()` flags every leaf whose kind already appeared earlier in
  traversal order; `PaneSpec.paneNodeView` injects `.environment(\.isSecondarySplitPane, true)` on
  those, and the reader / image-preview / image-editor publishers now gate their `focusedSceneValue`
  on the flag (library already did). Only the PRIMARY of each kind publishes; the duplicates render
  content only. Compare ships in its full designed form again.
  **Completion (88ad63eea):** a duplicate leaf mounts its own unsplit `SplittablePane`, whose primary
  re-published `isSecondarySplitPane = false` and defeated the flag — so `SplittablePane` now ORs an
  inherited-secondary flag into every `splitPane` (`isSecondary || inheritedSecondary`), keeping a
  duplicate leaf's whole subtree secondary. Without this the flag never reached the publishers and the
  loop returned. Runtime-confirm with a ⌘R on Compare (env propagation isn't unit-testable).
  **Layout-recursion crash also fixed (2026-09-16, dfa937946):** `WorkspaceSplitStack` stacked a
  `frame(width: fixed)` + `frame(maxHeight: .infinity)`, feeding an unbounded proposal into nested
  AppKit panes → infinite `_layoutSubtree` recursion. Rewritten with `GeometryReader` + clamp + a
  single per-child frame. The Transcribe/Compare library strip is pinned to 72pt via
  `PaneConfig.paneExtent` while content flexes. Pinned by `PaneInstanceIndependenceTests` +
  `BuiltInWorkspaceLayoutTests` (film-strip pin).

**Testing this class (design-led answer, "why can a test do these"):** the fault is a **Scene-level
focused-value collision**, and where it lives dictates the test:
1. **Structural DATA guard (the guardrail — have it now):** the loop is deterministic from the
   `PaneList` shape, so a pure unit test asserts instance-safety at the model level —
   `BuiltInWorkspaceLayoutTests.everyBuiltInIsInstanceSafe`: among the leaves NOT flagged secondary
   (the publishers), each kind appears at most once. A default that would loop fails here before it
   can ever render. `compareFlagsDuplicatesSecondary` pins that Compare marks one of each kind
   secondary. Fast, deterministic, and immune to the arm64e canvas bug.
2. **XCUITest apply-workspace-and-stay-responsive (the only runtime reproduction):** apply each
   workspace against a real `WindowGroup` Scene, then assert a follow-up interaction completes within
   N seconds (a beachball fails it). Belongs in the click-around leg.
   **NOT `ImageRenderer`/`#Preview` (corrected):** a snapshot render has no Scene and no
   `@FocusedValue` environment, so it CANNOT reproduce a "multiple updates per frame" fault — a
   render-with-timeout would pass green while the app hangs. Snapshots are the wrong tool for this
   class; the structural guard is the right one.

These are per-instance-state defects (spec §"Per-instance pane state for every kind", F3): split
count and close must key on the pane's own slot, resolved from `focusedPane`, not a window- or
row-shared coordinator. Fix design-led: add the failing pinning test (splitting pane A leaves pane
B's split count unchanged; closing pane A leaves the row intact) BEFORE the fix. The wiring of the
six workspaces (apply + ⌘⌥1–6 + Manager) rides on the same per-instance renderer, so this is fixed
first.

## MCP-controllable layout — RATIFIED 2026-09-15 (CD)

The pane layout must be **adjustable from MCP**, not just the SwiftUI UI — because a workspace IS a
`PaneList` (Codable), the same data an agent would send (spec [[agent-chat-model-is-a-user]],
[[one-audited-action-layer]]). So the window's current pane list lives in an **observable, settable
store** (one endpoint the UI mutates), and MCP exposes typed tools over it:
- apply a named built-in workspace (`BuiltInWorkspaceLayout`) or a raw `PaneList` to a window;
- split / close / reorder a specific pane (by slot) — the same per-instance operations the UI does;
- read the current pane list back (so an agent can see the composition it's arranging).
This makes the layout scriptable and testable end-to-end (the cross-surface invariant: UI == MCP),
and is why the per-instance split/close fix matters for BOTH surfaces at once.

## Preview harness

`WorkspaceLayoutPreview` (`fichero/fichero/Views/Shell/WindowLayout/WorkspaceLayoutPreview.swift`,
`#if DEBUG`) renders every `BuiltInWorkspaceLayout` as a labelled mini window from the real
`PaneList` data — the fast, no-boot canvas surface for verifying and screenshotting the built-in
compositions (spec template §"Preview harness"). Its `#Preview` "Workspaces — the defaults"
is the source for the manuals' workspace screenshots. (As of 2026-09-16 the built-in set is FIVE,
⌘⌥1–5.)

## Cross-references

- `kg-entity-inspector.md` — the entity pane's statements → source model.
- `kg-tables.md` / `kg-interactions.md` — the entities/claims tables this view system hosts;
  claim richness and the shared interaction verb set.
- `segment-representations.md` — the words/transcription representation that
  `panes.words.fill-bounding-box` renders into segment geometry.

## Triaged from the backlog (2026-10-04)
- `inspector.tabs-fit-default-width` — **[GAP]** (#4540) the document inspector has fewer top-level tabs (fold citations+related, or kg into entities) so it sits at its default width; Preview/Reader/Inspector stay three surfaces.
- `shell.no-nstableview-reentrancy` — **[GAP]** (#4684) launch logs no "reentrant operation in its NSTableView delegate" warning (SwiftUI List; becomes an assert on a future macOS).
- `panes.location-bar-canonical` — **[GAP]** (#3405) The top location bar is the one clickable breadcrumb, shows human page names (never import filenames), and is Liquid Glass styled.
- `panes.focus.active-pane-ring` — **[GAP]** (#3406) focusing a split pane briefly shows a focus ring and the top location bar and the sidebar-selection target follow the active pane, with no backend churn.
- `panes.builtin.every-workspace-renders-in-ci` — **[GAP]** (#4670) a test renders each built-in workspace at a small fixed size and fails on a cyclic or unsatisfiable layout, proven by a deliberately cyclic fixture.
- `shell.no-appkit-progressview-layout-fault` — **[GAP]** (#3354, #3382) launch and library use log no 'AppKitProgressView maximum length ... min <= max' fault; no indeterminate ProgressView sits in a fixed-size frame (SidebarRowLabelCore.swift:105-151 still does), guarded by ProgressViewUsageTests.
- `panes.selection.one-vocabulary-across-surfaces` — **[GAP]** (#4563) the toolbar island, sidebar and bottom bar agree on the selection (no singular 'Page 1' for a multi-selection) and the Library shows a sidebar multi-selection as selected; the sidebar platter half is built.
- `shell.accessibility-labels` — **[GAP]** (#3691) every control and custom view has a meaningful accessibilityLabel, correct traits and grouping; icon-only buttons are labelled.
- `shell.dynamic-type` — **[GAP]** (#3694) text scales with the system Larger Text setting using semantic styles, composing with the reader font-size override, without breaking layouts.
- `shell.system-accessibility-settings` — **[GAP]** (#3695) Reduce Motion and Increase Contrast are honoured (only ImmersiveReaderView and SkeletonPlaceholder read reduce-motion today). *Not built:* (2026-12-20) that count is stale, five files read Reduce Motion now and none reads Increase Contrast; `ui/accessibility.md` holds the sites (`accessibility.reduce-motion`, `accessibility.increase-contrast`).
- `panes.empty-state.blank` — **[OK]** (#5273) *Built 2026-10-17 (app), not yet seen:* an empty pane draws nothing a person reads (ruled 2026-10-11: empty panes blank, no text, no icon). `PaneEmptyStateView` and `PaneEmptyState.view` are clear views whose accessibility label says which pane it is and what would fill it, so VoiceOver still knows. *Test:* `PaneEmptyStateTests` (neither view draws a `Text`, `Label` or `ContentUnavailableView`). Supersedes `panes.empty-state.names-itself-first`. *Test:* `fichero/Tests/Unit/general/Views/Shell/PaneEmptyStateTests.swift::emptyPanesAreBlank`.
- `panes.island.path-of-icons-last-is-the-proxy` — **[GAP]** (#5274) the document island is a path of icon-plus-name segments with chevrons that collapses to an ellipsis and expands like Xcode's jump bar, and its last icon is the selection's draggable proxy (a count badge for several).
- `panes.split-stack-scene-key-changes-only-with-the-pane-list` — **[OK]** (#4994) WorkspaceSplitStack's SceneStorage key changes only when the pane list changes, so SwiftUI's 'may not change its key' warning does not flood the console. *Built:* the key is the stack's position in the tree alone and the stored value is keyed by pane id (`WorkspaceSplitStack.storageKey`). *Test:* `fichero/Tests/Unit/general/Models/WorkspaceSplitStackSizingTests.swift::storageKeyIsThePositionAlone`, `::storageKeyStableForOneList`, `::storedSizeDoesNotLeakAcrossWorkspaces`.
- `panes.no-multi-second-main-thread-stalls` — **[GAP]** (#4997) pane and workspace changes never stall the main thread for seconds in SwiftUI graph updates (ContentView.mainContent, ObservationCenter.invalidate), measured by the stall sampler.
- `panes.library-strip-scrolls-along-its-shape-only` — **[GAP]** (#5000) a bottom Library film strip scrolls horizontally only and a narrow side Library strip vertically only, following the pane's shape.
- `panes.split.halves-open-equal-inside-their-slot` **[BROKEN]** (#5011): splitting a pane opens two equal halves, at any depth of nesting, and no pane's head, body or footer ever draws outside the slot its parent gives it. (The gap half was fixed in fa4f49ef7.)
- `panes.new-tab.sidebar-keeps-its-width` **[BROKEN]** (#5013): a new tab opens with the sidebar at the width the window already uses, not about twice as wide.
- `panes.visibility.show-brings-back-the-same-pane` **[BROKEN]** (#5027): hiding a pane and showing it again brings back the same pane, in its old place, at its old size, with its own kind and view, not a new pane at the end of the row.
- `panes.head.kind-name-comes-from-the-kind` **[GAP]** (#5062): a pane head's kind chooser always shows the name of the kind the pane really is, because the name comes from the kind and is never passed separately.
- `panes.inspector.sidebar-material` **[GAP]** (#5226): the Inspector column (and its tab strip) sits on the same translucent system material as the sidebar, as Xcode's inspector and NetNewsWire do, so both side columns look like one family in light and dark mode with text contrast intact.
- `shell.inspector.toggle-reachable-on-ipad` **[OK]** (#6561; owner, on an iPad mini, 2026-11-12): on the iPad the Show/Hide Inspector button is in the content's navigation bar, beside the pane toggles, so the docked Inspector can be closed and brought back, as the Mac's toolbar button does. It used to be an item of the Inspector column's own toolbar, the Mac's place for it, and the iPad's docked column has no bar to draw it in. The Mac is unchanged. *Built:* `InspectorToggleHome` (the Mac's docked column, else the content bar), read by both toolbars. *Test:* `InspectorToggleHomeTests`. *Test:* `fichero/Tests/Unit/general/Views/Inspector/InspectorToggleHomeTests.swift::anIPadDockedInspectorIsToggledFromTheContentBar`, `::theMacDockedInspectorCarriesItsOwnToggle`.
- `shell.toolbar.ipad-matches-the-mac` **[OK]** (#6563; owner, on an iPad mini, 2026-11-12): the iPad's bars carry what the Mac's toolbar does. The top of the sidebar has the Mac's Sidebar/Chat pair in place of the system toggle, and the pair moves to the content bar while the sidebar is hidden (`SidebarPairHome`; an iPhone keeps the system's own). The content bar has Back/Forward at its leading edge and search at its far right, with the search options as a submenu of the bar's overflow menu rather than a second loupe. The pane group has no Chat toggle wherever the pair is drawn. On the iPad the pair sits at the leading edge of the sidebar's bar and, with the sidebar hidden, at the content bar's leading edge ahead of Back/Forward, in the bar's own capsule; each glyph fits inside its pill (`.body` in 32 × 28 on iOS, `.title3` in 28 × 24 on the Mac). On iOS Show/Hide Items, Source and Reader are the Workspaces menu's first section, not a group in the bar (`PaneToggleHome`), so the bar reads Workspaces, the Inspector toggle, then search at the far right, and search stays whether the Inspector is open or not (owner, 2026-11-13). With that room the centre island is drawn on an iPad mini with both side columns open. *Not met:* the owner wants search in a capsule apart from the Inspector toggle; iPadOS keeps the "…" overflow button with search and draws the item before them in the same capsule, and no spacer, placement or pin parted them. When the bar is tight the Inspector toggle, search and the centre island stay, and the model chip, the bars capsule and the Workspaces menu overflow first; on the iPad the island is the bar's only centre item and its neighbours are secondary actions (`ContentView.islandNeighbourPlacement`). *Seen on the iPad 2026-11-12:* the pair, Back/Forward, search far right and the options in the overflow. *Test:* `fichero/fichero-core/Tests/FicheroCoreTests/SidebarColumnStateTests.swift` (the pair's home), `fichero/Tests/Unit/general/Views/Shell/ToolbarGroupingTests.swift::exactlyFourPrincipalItems`. The item under Not met is now `shell.toolbar.ipad-search-in-its-own-capsule`.
- `shell.toolbar.ipad-search-in-its-own-capsule` — **[GAP]** (#6563; app, iPadOS) split from
  `shell.toolbar.ipad-matches-the-mac` (manager 2026-11-27 retag); what that line left: on the iPad, search in a
  capsule apart from the Inspector toggle (iPadOS draws the item before the overflow button in the same capsule, and
  no spacer, placement or pin parted them). Not built.
- `shell.panes.ipad-row-fits-its-column` **[PARTIAL]** (#6564; owner, on an iPad mini, 2026-11-12): on the iPad a workspace's panes fit the content column between the sidebar and the Inspector: no pane is drawn narrower than its own head and bottom bar need, the flexing pane keeps a usable width, and every pane keeps its content inside its own frame, never over the sidebar or a neighbour. The Mac is unchanged (its window minimum keeps panes usable). *Built:* `WorkspaceSplitStack.minPerPane(onIOS:)` (160 on iOS, 48 on the Mac) and `flexMinimum(onIOS:)` (220, 48), and each child clipped to its frame. *Seen on the iPad 2026-11-12:* Browse's icon strip went from about 80 to about 160 points. *Not met:* the strip's head row is still wider than 160 points and is clipped at both ends. *Test:* `WorkspaceSplitStackFlexMinimumTests`.
- `shell.panes.ipad-bars-at-the-bottom-edge` **[OK]** (#6570; owner, on an iPad mini, 2026-11-13): on the iPad each column's bottom bar (the sidebar's, each pane's, the Inspector's) sits at the screen's bottom edge, as the Mac's do, not about 20 points above it for the home indicator; the iPhone keeps that margin. *Built:* `BottomSafeAreaPolicy`, applied at the root of each split-view column and the Inspector (the split view keeps a safe area per column, so a modifier outside them changed nothing). *Seen on the iPad 2026-11-13.* *Test:* `BottomSafeAreaPolicyTests`. *Test:* `fichero/Tests/Unit/general/Views/Shell/BottomSafeAreaPolicyTests.swift::theIPadRunsIntoTheBottomEdge`, `::theIPhoneKeepsItsBottomMargin`, `::theMacIsUnchanged`.
- `panes.click-answers-in-its-own-frame` **[GAP]** (#5253): a click in the Reader, the Inspector, the Segments pane, a Preview page turn or a pane-kind switch changes the clicked thing in the same frame; whatever follows (another pane, an image, an engine call) comes after, with a visible loading state if it takes more than a moment. Each seam is timed in InteractionProfile. (The Library half landed in 12c9c23ef, 261485d4c.)
- `panes.sidebar.title-bar-holds-sidebar-chat-and-add` **[GAP]** (#5292): the sidebar's title-bar area holds, left to right, Show/Hide Sidebar fixed at the far left, Show/Hide Chat beside it, and a large + pull-down carrying New Folder and Import ▸ Link, Copy, Move Files…; when the sidebar hides, Chat and + go with it and the sidebar button stays put. (Orders the chat button right of the sidebar button, unlike `panes.chat.toggle-in-sidebar-top`.)
- `panes.head.kind-picker-matches-the-view-menu` **[GAP]** (#5297): the pane head's view picker lists Icons, List, Table and Columns as the View menu now does (ruled 2026-09-30 and built there in 1762871ce): each with its icon and a native checkmark, in shortcut order.

## Future (ideas, not scheduled)
- (#1640) Library and reading-surface toolbars compress when narrow like the inspector mini-toolbar (Reader uses ViewThatFits; Library does not)
- (#1693) See several selected items at once (tabbed or side-by-side detail)
- (#1839) AppKit fidelity pass on document inspector and reading-surface list
- (#1841) Right-clicked row rings as menu target without changing selection (Mac polish)
- (#1842) Drag-session visibility: dim dragged row and recover on out-of-window drop (Mac polish)
- (#1929) Liquid Glass design-idiom audit across chrome
- (#4045) Detach chat into its own window and save/restore a workspace window's zone layout.
- (#4168) Extend drag-out/drop-in (real file + RTF + text) to every object type: entities, claims, artifacts, notes, workflows, results.
- (#4170) Draggable proxy icons in every window title bar and breadcrumb, with Finder-style path menu.
- (#2320) visionOS port epic; no visionOS destination exists (SUPPORTED_PLATFORMS is iphoneos/macosx only); product vision.
- (#2321) Add visionOS destination to the target; part of the visionOS vision, not scheduled.
- (#2322) visionOS compile-clean pass; depends on the unscheduled visionOS target.
- (#2323) visionOS remote-only engine + pairing reuse of iOS path; future.
- (#2324) visionOS spatial reading surface (windows, ornaments); future.
- (#2325) Volumetric KG in a RealityKit volume on visionOS; future.
- (#2398) ARKit/immersive Spaces view placing documents on walls and floor; vision.
- (#2426) Pin a document preview to a wall in ARKit (Vision Pro, iPhone); vision.

## One owner (#8407)

Pane-local state (#8333, #8388): per-pane state (`SegmentStore.swift:190-206`), this spec. Thumbnails (#8334) are separate.
