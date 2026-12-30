# Search — Design Spec (#4604)

> Milestone: search-correct-and-fast (the 2026-11-20 review's fixes, #6780-#6794 and #6867, in this spec's Build order); the older issues sit in milestone `search`
> Manual: TBD — the user manual's Library section needs "Searching your library": one field,
> top right, with Ask/Keyword scopes and a Hybrid/Semantic/Full-Text method in the results
> Options menu; results are ordinary library rows you can sort, filter, and open like any other.

> Design-led (Testing Constitution). Creative director owns intent; tests enforce it; code
> makes them pass. **Status: DRAFT — awaiting approval.** Legacy milestones "Search View" (#17),
> "Search View - Engine" (#186), and "Search View - Saved Searches" (#129) accumulated 12 open
> issues with no spec anchoring any of them, plus #4236 (a live bug) waiting on this spec from
> the `library-view-modes.md` fold. This is Pass 1: the spec these issues never got, written
> against the code as it stands today. Search here turns out to be one of the more mature,
> heavily tested surfaces in the app — this spec states that plainly rather than assuming the
> milestones' age means the work is undone.
> Tags: **[OK]** built and tested · **[PARTIAL]** built, unproven or partly wired ·
> **[GAP]** intended, never built (needs an issue) · **[BROKEN]** regression, code
> contradicts the intent (needs an issue).
>
> **Reviewed 2026-11-28** (owner: "a Fable spec and review"): every line checked against the code and its test; the
> owner's questions are first, the findings table and the sources follow the behaviours, sections K to R are new,
> and Stage 3 of the Build order holds them. In-app search only; the agent's research search is `ui/research.md`.
>
> **Path and folder**: `ui/search.md`, alongside `library-view-modes.md`, `reader-view.md`,
> `panes-workspaces.md`, `modes-to-panes.md` — search is a Library-surface feature (its own
> field, its own results, its own options), the same shape as those specs, not a separate
> subsystem needing its own top-level folder the way `kg/`, `transport/`, or `harness/` group
> genuinely distinct concerns.
>
> **Territory this spec does NOT own — read first, cited not restated:**
> - `library-view-modes.md` — how search HITS render once they exist: `library.search.spatial-
>   modes-share-one-projection`, `library.search.columns-show-hits-not-browse-root` (search
>   results become the rows in every Library view mode). This spec owns producing the hits and
>   the field/scope/method UI; that spec owns what a view mode does with them.
> - `reader-view.md` — the passage-highlight channel search first built (`reader.passage-
>   channel.has-a-second-producer`): search was the ORIGINAL writer of `ReaderPassageFocus`,
>   later reused by claim-following. This spec owns producing the search hit; that spec owns
>   the Reader's own highlight rendering.
> - `kg-tables.md` — the per-table filter that intersects with search
>   (`kg.tables.filter.combines-with-search`, tested `ClaimsFilterTests`): a KG table's own
>   filter text and the shared search query both narrow the same rows. This spec does not
>   restate that table-level mechanic.
> - `historical-text-normalization.md` — fuzzy/typo-tolerant matching is genuinely implemented
>   there (`histnorm.fuzzy-search`, OK); the normalized-content column and a real full-text
>   index remain that spec's own GAP (`histnorm.dual-field-model-not-built`). Do NOT duplicate
>   either claim here. **#3309** (document date → sortable in search views) also belongs there
>   (`histnorm.dates.jdn-core`, `.search-and-sort`) — redirected, not folded into this spec.
> - **The ratified ruling this spec assumes throughout**: there is no top-level Knowledge Graph
>   browser (`modes-to-panes.md`'s "KG graph/map = Library view modes" ruling) — search results,
>   like KG views, are Library view modes, not a separate surface with its own navigation model.

## Questions for the owner (review of 2026-11-28)

Each has a recommendation. The lines written from a recommendation are marked "(question N)"; if the answer differs, those
lines change with it. The five older questions (start of a word, a name with other words, Ask's answer, undated pages, the
system's small model) stand under "Open questions" further down.

### 1. Filter bars: one for each pane, or one for everything? (owner, 2026-11-28)

**Ruled** (manager 2026-11-30; the owner may change it): option A, the recommendation: one filter pattern, a filter for each pane, one global search. It is what `panes.chrome.one-filter-pattern` and `panes.bar.one-filter-and-options-component` (owner 2026-11-13) already ask for; section L holds what A adds.

**What exists today.** Eight filter fields, built four ways (read 2026-11-28; file and line in finding 14):

| Pane | Where | What typing narrows | Shows it is filtered | Kept |
|---|---|---|---|---|
| Sidebar | bottom bar, shared field | row names; a match keeps its subtree; the selected row stays | no | lost on relaunch |
| Items (documents) | bottom bar, shared field | name, the first 4,000 characters of each page's text, status | no ("No Matches" when empty) | lost on relaunch |
| Items (Entities, Claims) | the same field | name and type; statement text and type | no | cleared on switching kind |
| Reader | bottom bar, its own field | nothing: it is Find in document ("3 of 12", previous, next) | n/a | no |
| Segments | its own bar | label and seven facets (kind, reading, flagged, confidence, language, script, direction) | yes: tint and "N of M" | reset per document |
| Inspector, Notes | its own field, a loupe | notes, tags, claim id | no | no |
| Inspector, Names and Graph | no field | kinds, by a menu | no | kept for the app |
| Activity | bottom bar, shared field | a small word grammar (step, model, state, date, file, kind) | no | kept per pane |

So they are different from one another: two icons (filter glyph, loupe), three meanings of typing (narrow by name, narrow
by text, find and step), one of eight that says it is on, three ways of keeping state. `panes.chrome.one-filter-pattern`
and `panes.bar.one-filter-and-options-component` (`ui/panes-workspaces.md`, owner 2026-11-13) already ask for one
component; the Reader, Segments and Inspector have not adopted it.

**Option A: one pattern, a filter for each pane, one global search (recommended; the manager's recommendation holds
against the code).**

```
┌ toolbar ───────────────────────────────────────── [🔍 Search this project ▾] ┐   one search: everything, ranked
├ Sidebar ──────┬ Items ──────────────────┬ Reader ───────────────┬ Inspector ─┤
│ ▸ Box 1       │ p. 12   deed            │ …the said Juan de…    │ Names      │
│ ▸ Box 2       │ p. 13   deed            │                       │ Juan de A. │
│               │                         │                       │            │
├───────────────┼─────────────────────────┼───────────────────────┼────────────┤
│ + 🗑 [⊜▾ box ]│ + 🗑 ▤ ⇅ [⊜▾ deed  2/40]│ ▤ [⊜▾ Juan      3/12] │ [⊜▾ person]│   same field, same place;
└───────────────┴─────────────────────────┴───────────────────────┴────────────┘   each narrows its own pane
```

- A pane's Filter narrows only what that pane lists, at once, with no ranking and no engine search. The search field
  searches everything in its scope, ranks, and shows why each row was found.
- The field looks and works alike in every pane (`PaneFilterField`): the filter glyph with its menu, the text, a clear
  button. A word in a menu means one thing everywhere (Flagged, Kind, Language, Has Names).
- A filtered pane says so: the glyph is filled and tinted and the bar reads "2 of 40" (what the Segments bar does
  today). An empty result says "No Matches" with Clear Filter (what Items does today).
- Following the selection: the Items list already shows the sidebar's folder, so its filter narrows that folder. The
  filter's text stays when the folder changes (as Finder's and Xcode's do); the Reader's find text stays across pages
  of one document and clears on another document.
- From a filter to search: the filter's menu ends with "Search This Folder for 'deed'", which hands the text and the
  pane's folder to the search field. That is how a scope goes from a pane to the one search.
- The Inspector gets a field only on a tab that lists more than a screenful (Notes, Names, Statements).
- Cost: mostly adoption. Items, the sidebar and Activity use the shared field; Reader, Segments and Inspector Notes
  move to it.

**Option B: one filter for the whole window.**

```
┌ toolbar ────────────── [⊜ deed  kind:page  flagged ✕] ── [🔍 Search ▾] ┐   one filter narrows every pane
├ Sidebar ──────┬ Items ──────────────────┬ Reader ───────────────┬ Insp. ┤
│ ▸ Box 1 (2)   │ p. 12   deed            │ …the said deed of…    │ …     │   folders with no match dim or hide,
│   Box 2 (0)   │ p. 13   deed            │                       │       │   rows narrow, the text lights
└───────────────┴─────────────────────────┴───────────────────────┴───────┘   no bottom fields
```

- One place to look, and a filter visibly holds across panes.
- Against it: a word rarely means the same in a tree of folders, a list of pages and a page of text ("flagged" is a
  page's mark in Items and a segment's in the Reader); the sidebar loses rows while a person is working in the Reader;
  it sits beside the search field as a second field with a different result; and it undoes the 2026-11-13 rulings and
  the bars built from them.

**Option C: the search field is also the filter.**

```
┌ toolbar ─────────────────────────────────────── [🔍 deed            ✕ ▾] ┐
│                                   ┌──────────────────────────────────────┤
│                                   │ Filter this list by name: "deed"     │   typing offers both; Return searches,
│                                   │ Search this folder for "deed"        │   the first row filters the focused pane
│                                   │ Search this project for "deed"       │
└───────────────────────────────────┴──────────────────────────────────────┘
```

- One field in the window, as Finder does. No bottom fields at all.
- Against it: only the focused pane can be filtered, so two panes cannot each hold a filter; the field is far from the
  list it narrows; a filter and a search cannot be on together (search this project, then narrow the hits by name);
  and the bottom bars lose the place the toggles live.

**Recommendation: A.** It is what the 2026-11-13 rulings describe, and three of eight fields already do it. What A adds
to those rulings is in section L below: the filtered mark, what typing matches, where the state is kept, what a
selection change does, and the hand-off to search.

### 2. Which key is the search field's, and which is a pane filter's?

**Ruled** (owner, #8203; supersedes the manager's 2026-11-30 ruling below): ⌘F finds or filters in the focused pane (the find in the page in Source and Reader, the filter field in Items and the sidebar), and ⌥⌘F is Search the Project, which focuses the toolbar search field. Both sit in the standard Edit › Find ▸ submenu with Find Next ⌘G, Find Previous ⇧⌘G and Use Selection for Find ⌘E: `shortcuts.find-submenu` in `ui/keyboard-shortcuts.md`. `panes.chrome.one-filter-pattern` (⌘F focuses the pane's inline field) reads right under this ruling.

*History:* the manager ruled on 2026-11-30 that ⌘F is always the search field and ⌥⌘F filters or finds in the focused pane; the owner's #8203 ruling reverses the two keys so that ⌘F does what it does in every Mac app.

Today the only ⌘F focuses the Items filter, and no key reaches the search field; `search.always-visible` (owner
2026-11-19) and `ui/menus-and-commands.md` say ⌘F is search, and `panes.chrome.one-filter-pattern` says ⌘F is the Items
filter. **Recommendation:** ⌘F is always the search field. ⌥⌘F, which is Find in Page today, becomes "filter or find in
the focused pane": the Reader's find, the Items filter, the sidebar filter, by where the focus is. Escape in either
clears it, then leaves it.

### 3. Where do saved searches live in the sidebar?

**Ruled** (manager 2026-11-30; the owner may change it): (a), the recommendation: as today, a row the person files anywhere, plus Recent Searches in the field's menu.

Today a saved search is a row in its project's one list, filed wherever it was made, moved into folders like any row
(the order confirmed 2026-07-21 removed the Saved Searches header: `agent-work/status/SIDEBAR_STATUS.md@fee4cca781^`).
Options: (a) as today, a smart folder is a row the person files anywhere, with its own icon and a count; (b) a Saved
Searches group at the foot of each project; (c) not in the sidebar, only under the search field's menu.
**Recommendation: (a)**, and the search field's menu lists the last ten searches (Recent Searches) so a search worth
repeating need not be saved. The Ground Truth folders (`truth.sidebar.smart-folders-per-kind`) are a seeded group of
the same rows.

### 4. How is a date, tag or attribute filter built?

**Ruled** (manager 2026-11-30; the owner may change it): (a), the recommendation: one token grammar for the search field, a pane filter and a saved search; Ask compiles to the same tokens.

Options: (a) words typed in the one field, each becoming a removable token (`date:1935..1940`, `tag:deed`, `kind:page`,
`lang:es`, `flagged`, `notary:"Juan de A."`), with the field's menu inserting the same tokens so nobody has to remember
them; (b) rows of pop-ups under the field (Finder's "Kind is … / Date is …" rows); (c) plain language only, through
Ask, with what it understood shown. **Recommendation: (a) as the one grammar** for the search field, a pane filter and
a saved search; Ask compiles to the same tokens, so "Searched: …" is the tokens and can be edited (the older note asks
that "the compiled query is always visible and editable": `agent-work/design/search-fabel-review.md@772a64cbb2^`). Rows
of pop-ups (b) only in the sheet that edits a saved search, later.

### 5. What does a page found by meaning alone look like?

**Ruled** (manager 2026-11-30; the owner may change it): (a), the recommendation: a Related band under Matches (`search.adopt.two-bands`).

Today such a row has no reason chip, a figure that is the raw cosine, and a snippet with no word lit; three rows can
read 100%. Options: (a) a second band, Related, under Matches, each row with a "Related" chip, its closest passage as
the snippet, no figure; (b) one list with a strength mark (dots or a bar, as the older note asked: "a DEVONthink-style
graphic, not a percentage number", `agent-work/design/search-fabel-review.md@772a64cbb2^`); (c) as today.
**Recommendation: (a)**, with the raw score kept in Why this result. It is `search.adopt.two-bands`; a graphic for
strength inside a band can follow if the bands prove too coarse.

### 6. Should the Items filter read the pages' text?

**Ruled** (manager 2026-11-30; the owner may change it): the recommendation: the filter matches what a row shows, as `panes.bar.filter-field-like-xcode` says; words in the text are the search field's.

Today it does: name, the first 4,000 characters of each page, and status, so a row can match on a word the row does not
show, and a word after the first 4,000 characters is not found. `panes.bar.filter-field-like-xcode` says the typed text
"filters by name". **Recommendation:** the filter matches what a row shows (name, tags, the shown attributes); words in
the text are the search field's with This Folder, which ranks and shows the passage.

### 7. What does choosing another folder do to a search that is showing?

**Ruled** (manager 2026-11-30; the owner may change it): the recommendation.

Today nothing: the results stay and the sidebar shows another folder selected (clicking the same folder again, changing
project, Escape and emptying the field do end it). **Recommendation:** with This Folder the search runs again in the
new folder; with a wider scope the search ends and the folder shows; Back returns to the results.
**Answered 2026-12-03 by the owner (#7206):** the recommendation holds, and This Selection follows the sidebar the same
way; leaving returns to the folder as it was. Section S holds the lines.

### 8. Is Everywhere offered before a search across projects exists?

**Ruled** (manager 2026-11-30; the owner may change it): the recommendation: hidden until `search.all-libraries-fanout` is built. This replaces the manager ruling of 2026-11-20 that offered it.

Today it is offered and sends the same call as This Project (built by the manager ruling of 2026-11-20). The older note
said to "omit it rather than showing a disabled control". **Recommendation:** hide it until
`search.all-libraries-fanout` is built.

### 9. Excluding a document: one switch or two?

**Ruled** (manager 2026-11-30; the owner may change it): the recommendation: two switches, one direction; either removes the page's vectors.

Today Exclude from Search stops embedding and hides the page from the two indexes, its vectors stay on disk, four other
legs still return it, and Exclude from Processing does nothing to search (#4580 asks that it should).
**Recommendation:** two switches, one direction: Exclude from Processing implies excluded from search; Exclude from
Search alone is for a processed page a person does not want found. Either removes the page's vectors.

### 10. The routes nobody calls: wire them or delete them?

**Ruled** (manager 2026-11-30; the owner may change it): the recommendation (one path): the stream route is wired with the permission filter and the parser, the explain routes go, the two semantic graph routes fold into the statement search of Step 1.10.

`/api/search/stream`, the four `/api/search/explain` routes and the two semantic graph routes have no caller in the app.
**Recommendation:** the stream route gets the permission filter and the parser and becomes
`search.adopt.keyword-now-meaning-when-ready`; the explain routes go, and Why this result reads what the result already
carries; the two semantic graph routes are folded into the statement search of Step 1.10.

## Intent (the design)

One search field, always available, in the same place a Mac user expects one — not a bespoke
control that behaves like nothing else in the app. A query can be a person, place, or date
prefix, a phrase, or a question; the app decides whether that's a lookup or something to hand to
chat, and always shows what it actually searched, never a black box. Results are not a separate
screen — they are the Library's own rows, sortable and browsable in every view mode, with
documents, entities, claims, and artifacts as peers, not a document-only search with metadata
bolted on. Every result states honestly how it was found (literal match, semantic neighbor, or
graph inference) and never dresses up a weak guess as a confident answer. A result's job is to
get the user to the exact passage or region that matched, not just the containing document.

## Behaviors

### A. The field, its menu and its keys

- `search.native-toolbar-field` — **[OK]** the app's ONE search field is the system toolbar
  search item, not a hand-rolled control; the old lozenge (the EPIC's own diagnosis) is gone.
  Pinned: `ToolbarSearchRegistrationTests`, `ToolbarDuplicateRegistrationGuardTests`. Escape
  clears the field and exits the transient search presentation, the same gesture every other
  transient state in the app answers to, replacing a dedicated "Done" button — verified by
  direct code read (`ContentView+ToolbarSearch.swift`'s `SearchEscapeDismiss` modifier), no
  dedicated pinning test found for this specific gesture. *Correction 2026-11-28:* on the Mac the field is an `NSSearchField` the app puts in the window toolbar, with its own magnifier menu (`fichero/fichero/Views/Library/Search/ToolbarSearchField.swift:14`); the system search item is the iPad's and the iPhone's (`fichero/fichero/Views/Shell/ContentView/ContentView+ToolbarSearch.swift:77`). Tests: `fichero/Tests/Unit/general/Views/Components/ToolbarSearchRegistrationTests.swift`, `fichero/Tests/Unit/general/Views/Shell/ToolbarDuplicateRegistrationGuardTests.swift`. *Note (#8426):* the guard's allowlist also names `Views/RecipesWindow/RecipesSidebarView.swift` (one `.searchable`, placement `.sidebar`): the Recipes window is its own `Window` scene, so its sidebar search (`recipes-window.sidebar.five-sections-and-search`) never registers on the main window's toolbar, as the Models window's search does not (3ea5a6a593). The one field per main window is unchanged.
- `search.always-visible` — **[PARTIAL]** (#6729; app; owner 2026-11-19) search is always visible in the main window. The right
  inspector has a minimum width that keeps its search field whole, so a narrow inspector never squeezes the field out of
  view; when the inspector is closed or too narrow the same field and menu move to the toolbar, so closing the inspector
  keeps search. Test (UI): narrow the inspector to its minimum and close it; the search field stays visible and focusable
  with ⌥⌘F (Search the Project, #8203). *Correction 2026-11-28:* re-tagged from GAP; `shell.search.always-visible-with-scope` in `ui/panes-workspaces.md` already records the built half. The field sits in the window toolbar on the Mac, and the inspector's minimum width keeps it whole (`fichero/Tests/Unit/general/Views/Shell/InspectorPaneWidthTests.swift`, `testTheInspectorMinimumKeepsTheSearchFieldWhole`). Not built: ⌘F reaching it, and the UI test. Those two are `search.keyboard.command-f-finds` and `shell.search.field-stays-visible-ui-test`. *Note (#8203):* the key that reaches the field is ⌥⌘F since the owner's #8203 ruling; ⌘F finds in the focused pane. *Note (#8515):* the same test file's `testTheColumnBoundsAreTheLastModifierOnTheInspectorContent` now reads the inspector's modifiers in `ContentViewColumnInspector.swift` (`source.shell.inspector-column-resizable`); `testTheInspectorMinimumKeepsTheSearchFieldWhole`, the test this bullet cites, is unchanged.
- `search.toolbar-field-never-in-the-inspector-section` — **[PARTIAL]** (#6741; owner 2026-12-03; built, not yet seen in the app) the Mac's toolbar search field is always visible, whatever the Inspector does. It is registered once, on the content column's toolbar at its trailing end (just left of the Inspector toggle), never on the Inspector column's, whose toolbar section is only as wide as the Inspector and dropped the field when the Inspector was closed or narrow. The field may shrink to `toolbarSearchMinWidth` and never vanishes; iOS is unchanged. Acceptance: with the Inspector open wide, open narrow, closed, in Full Screen and in the narrowest window, the field shows beside the toggle. *Test:* `OneToolbarSearchItemTests` (`searchItemIsNotInTheInspectorColumn`), `ToolbarDuplicateRegistrationGuardTests`.
- `search.one-toolbar-button-with-the-kind-menu` **[PARTIAL]** (#5024; built 12c8096f8, OneToolbarSearchItemTests; not yet seen in the app): the toolbar has one search button; its menu holds Ask and Keyword with a checkmark and whatever the second button offered, and the Ask/Keyword bar under the toolbar is gone (this replaces `search.ask-keyword-native-scopes`).
- `search.ask-keyword-native-scopes` — **[OK]** (superseded by the #5024 ruling: `search.one-toolbar-button-with-the-kind-menu`) Ask/Keyword are native `.searchScopes`, shown
  only while the field is presented, not a separate always-visible control. Pinned:
  `ToolbarSearchRoutingTests` (`testToolbarSearchRoutesToATransientSearchWithNoSavedSearch`,
  `testRepeatedSearchesRouteIdenticallyPerQuery`, `testBlankQueryProducesNoRoute`,
  `testWhitespacePaddedQueryStillRoutesWithTrimmedQuery`). *Correction 2026-11-28:* those tests hold the routing of a submitted search, which is still true; on the Mac Ask and Keyword are now rows of the field's own menu, not `.searchScopes` (`fichero/Tests/Unit/general/Views/Shell/OneToolbarSearchItemTests.swift`). Test: `fichero/Tests/Unit/general/Views/Shell/ToolbarSearchRoutingTests.swift`.
- `search.method-lives-in-options-menu` — **[OK]** Hybrid/Semantic/Full-Text is a separate
  control from Ask/Keyword, living in the results bar's Options menu, not a third scope
  crowding the search field itself. Pinned: `SearchScopeAndOptionsMenuTests`
  (`testEveryFormerRowControlLivesInTheMenu`, `testScopeOffersExactlyTwoChoices`). *Correction 2026-11-28:* `testScopeOffersExactlyTwoChoices` no longer exists (the scope menu has five rows; `testScopeRowsComeFromTheOfferedScopes` stands in its place), and on the Mac the same sections are also the field's own magnifier menu (`fichero/fichero/Views/Library/Search/ToolbarSearchField.swift:84`). Test: `fichero/Tests/Unit/general/Views/Library/SearchScopeAndOptionsMenuTests.swift`.
- `search.keyboard.command-f-finds` — **[BROKEN]** (#6729, #8203) ⌘F finds or filters in the focused pane (owner,
  #8203) and ⌥⌘F is Search the Project, which focuses the toolbar search field; both are items of Edit › Find ▸ with
  Find Next ⌘G, Find Previous ⇧⌘G and Use Selection for Find ⌘E (`shortcuts.find-submenu` in
  `ui/keyboard-shortcuts.md`). Acceptance: with the focus in the Items pane ⌘F focuses its filter field, in the Reader
  ⌘F opens its find bar, and ⌥⌘F from any pane focuses the toolbar search field. *Correction 2026-11-28:* re-tagged from PARTIAL after reading the code again: the app's only ⌘F is the Items pane's filter field (`fichero/fichero/Views/Library/LibraryView+Body.swift:212`), and no key reaches the toolbar search field. Three specs disagree: this line and `search.always-visible` (⌘F is search, owner 2026-11-19); `ui/menus-and-commands.md` ("⌘F = Search is the native library search field"); and `panes.chrome.one-filter-pattern` in `ui/panes-workspaces.md` ("⌘F focuses the inline field", built 2026-11-13). The latest owner ruling is this line's. Which key a pane's own filter gets is question 2 at the top. Test to write: `SearchKeyboardTests.swift` in `fichero/Tests/Unit/general/Views/Shell/`. *Note (#8203):* the owner's ruling replaces "⌘F reaches search" (the line's text before #8203) with the keys above; what is still broken is that ⌥⌘F is Find in Page (`App/Menus/ViewMenuPaneSections.swift:306`), the pane ⌘F is a hidden button in the Items pane only (`Views/Library/LibraryView+Body.swift:209-214`), and there is no Edit › Find ▸.
- `search.smart-routing-question-vs-keywords` — **[OK]** a question compiles through an LLM into
  a structured query rather than running as a literal keyword match; a failed compilation
  surfaces its error, never silently falling back. Pinned: `test_routes_search.py`'s
  `TestQueryCompilation` and `ToolbarSearchRoutingTests.testCompilationFailureDetailRemainsReadable`. *Correction 2026-11-28:* "never silently falling back" is as the test's name says: on a failed compilation the words as typed are searched and the failure is reported beside the results. Tests: `fichero-server/tests/unit/api/test_routes_search.py`, `fichero/Tests/Unit/general/Views/Shell/ToolbarSearchRoutingTests.swift`.
- `search.query-syntax-prefixes` — **[PARTIAL]** (#4604) `person:`/`place:`/`organization:`/
  `entity:`/`date:` prefix parsing exists (`search/query_parser.py`, cited in the historical-
  text-normalization spec's own grounding); whether ALL five prefixes from #4604's own list are
  wired end-to-end through the toolbar field was not individually re-verified this pass. *Correction 2026-11-28:* verified by reading and by running the parser: the field sends the typed text as it is and the engine parses it (`fichero-server/src/fichero_server/search/query_parser.py:33`): `people:`, `places:`, `organizations:`, `events:`, `dates:`, `keywords:`, `entities:`, `claims:` and their singulars, pinned by `fichero-server/tests/unit/search/test_search_query_parser.py`. What the parser gets wrong is `search.syntax.prefix-is-a-whole-word`; `dates:` is `search.graph.dates-read-the-record`.
- `search.query-expansion-related-terms` — **[GAP]** (#4604) the ask that searching "gold"
  should offer/search precious-metals-and-related terms via vector neighbors was not found
  built; the semantic leg finds documents ABOUT related concepts, but no query-expansion step
  rewrites or offers alternate terms before searching.

### B. Scope: where a search looks

- `search.scope-menu` — **[PARTIAL]** (#6729; app; owner 2026-11-19) search has a scope: This Page, This Document, This Folder,
  This Project, Everywhere (all open projects). It is a third section, Search Scope, of the same menu that already holds
  Search Kind (Ask / Keyword) and Search Type (Full Text / Semantic / Semantic + Graph), with a check on the current scope.
  It defaults to the narrowest sensible scope for the current selection, and the field's placeholder shows it (for example
  "Search this document"). Ties to the search milestone; the always-visible field is its entry point. *Correction 2026-11-28:* re-tagged from GAP; `shell.search.always-visible-with-scope` in `ui/panes-workspaces.md` is tagged OK for the same menu, and the two lines disagreed. Built: the five scopes with a check, a node scope only when the window has that node, and the placeholder naming the scope (`fichero/fichero/Views/Library/Search/SearchScope.swift:7`; `fichero/Tests/Unit/general/Views/Library/SearchScopeTests.swift`). Not built: the default is This Project, or This Folder by the Settings choice, not the narrowest sensible scope for the selection; Everywhere sends the same call as This Project. The search across libraries is `search.all-libraries-fanout`.
- `search.scope.two-of-five` — **[PARTIAL]** (#6729) This Project and This Folder are built
  (`fichero/Tests/Unit/general/Views/Library/SearchScopeAndOptionsMenuTests.swift`); This Page, This
  Document, a selection and Everywhere are not, and wait on `search.scope.narrows-before-ranking` and
  `search.all-libraries-fanout`. *Correction 2026-11-28:* out of date. This Page and This Document are now offered and send the node's id as `folder_id` (`fichero/Tests/Unit/general/Views/Library/SearchScopeTests.swift`, `engineFolderIds`). Still not built: a selection as a scope, and Everywhere. No engine test gives a page's or a document's id as `folder_id`; it is owed in `search.scope.every-leg-obeys-it`.
- `search.scope-carries-the-breadcrumb` — **[OK]** a search launched from inside a browsed
  folder scopes to that folder's whole breadcrumb trail, not just the leaf, and the Library
  root itself is never part of the scope. Pinned: `SearchScopeAndOptionsMenuTests`
  (`testScopeCarriesTheWholeBreadcrumbTrailNotJustTheLeaf`,
  `testTheLibraryRootSegmentIsNotPartOfTheContextScope`). Test: `fichero/Tests/Unit/general/Views/Library/SearchScopeAndOptionsMenuTests.swift`.
- `search.scope.narrows-before-ranking` — **[PARTIAL]** (#4236, → #6781) a search in This Folder ranks
  the whole project, keeps the best 200 passages, and only then drops what is outside the folder. A
  folder of 50 pages that all hold the word returned 30 to 43 of them in a 300-page project, 3 in a
  20,000-page one, and none at 5,000 and 50,000 pages: the header says 0 results for a word the folder is
  full of. Date and type filters are applied the same way. Should: the scope (folder and its subfolders,
  one document, one page, a selection, a date range) is given to both indexes as a filter, so a scoped
  search searches only the scope and its count is the scope's count. This is also the engine half of the
  Page, Document and Selection scopes of `search.scope-menu`. Test to write:
  test_scoped_search_finds_everything_in_scope.py in `fichero-server/tests/unit/search/`.
  Built: `Database._search_scope` turns the
  folder and everything under it, the written-date range (`date_jdn_from`, `date_jdn_to`) and the doc
  and file type into a `where` that both the vector and the full-text leg apply before the candidate
  cut; pinned: `fichero-server/tests/unit/search/test_scoped_search_finds_everything_in_scope.py`. Not
  built: the Page, Document and Selection scopes; the created-date filter (`date_from`, `date_to`) is
  still applied after the cut, since passage rows carry no created date. *Correction 2026-11-28:* the scope reaches the two indexes only. Pages added after them (by a name in an extraction artifact, by the graph, by an artifact or an interpretation) are added with no folder, date or type check and no offset (`fichero-server/src/fichero_server/api/routes/search/core.py:1196`), so a This Folder search can list a page outside the folder: `search.scope.every-leg-obeys-it`. Built note (#8119): `search/core.py` loads `query_parser` and `keyword_hits` inside the functions that use them, and its scope-query helpers moved to `search/scope_queries.py`; behaviour is unchanged.
- `search.all-libraries-fanout` — **[GAP]** (#4110) an engine endpoint fans a search out across open libraries with normalised scores and library_path provenance per result, enabling the All Libraries scope.
- `search.built-in-library-has-one-name` — **[GAP, DESIGN]** (#4891) seen live 2026-09-19: the
  built-in library is called "Global" in the sidebar and "Local" in breadcrumbs — two names
  for the same thing. Placed in THIS spec rather than `panes-workspaces.md` (owned by a
  different lane on this same findings pass) because `search.scope-carries-the-breadcrumb`
  above is this spec's own behavior that displays the inconsistent name today; the sidebar-row
  naming itself may also need a matching fix in that other spec, cross-referenced, not
  restated. **Candidate names, none recommended** — the maintainer decides: "Home" (short,
  familiar from other apps, but implies a single default rather than a specific library kind);
  "This Mac" / "On My Mac" (Apple's own convention for the local, non-iCloud store — precise,
  but wordy in a breadcrumb); "Built-In" (accurate and neutral, but sounds like a settings
  category, not a place); "Default" (matches how the code already treats it internally, but
  reads as "the one nothing else overrode," not a place with things in it); "Global" (already
  used in the sidebar today — keeping it and fixing only the breadcrumb's "Local" would be the
  smallest change, at the cost of not addressing whichever name the maintainer actually
  dislikes).

### C. What search is made of: the store, matching and ranking

- `search.store.passages-in-one-table` — **[OK]** a page's text is cut into passages of up to 512
  characters with 80 of overlap, each with its page and character offsets
  (`fichero-server/src/fichero_server/db/embeddings.py`, `split_text_passages`); each passage is one row,
  text and a 1,024-number vector normalised to length 1, in one table in the project's own `vectors`
  folder. Full text is an index on that same text column (lower-cased, Latin accents folded, no stemming,
  no stop words; `fichero-server/src/fichero_server/db/__init__.py`, `_ensure_text_search_index`); meaning
  is a scan of every vector (no approximate index). Names and statements have their own two vector tables.
  Pinned: `fichero-server/tests/unit/db/test_embedding_passages.py`.
- `search.store.one-fused-list` — **[OK]** hybrid search ranks each leg alone, keeps a page's best
  passage, and fuses the lists by reciprocal rank (k = 60); the graph joins as a third list only when
  Semantic + Graph is chosen. Pinned: `fichero-server/tests/unit/search/test_search_scoring.py`. *Correction 2026-11-28:* "only when Semantic + Graph is chosen" holds for the fused list. The route has a second graph step that runs for every search type whenever names are searched too (`include` holds `entities`), and adds its pages after the fused list at 0.8 of the name's score (`fichero-server/src/fichero_server/api/routes/search/core.py:1263`); that step is `search.graph.names-lead-to-their-pages`.
- `search.reads-the-current-reading` — **[OK]** (#8475, found driving the CLI on a 22-page Latin and Italian project, 2026-12-22) a page's search text is its CURRENT reading. When the page's text changes (a new reading made current, a promoted version, a correction), the passages cut from the old text are taken out at once, so the old reading's words stop matching, and a keyword search reads the page's current text until the page is embedded again; no search model is needed for that. Keeping an old reading's words as a variant is still `search.match.reading-levels`. *Tests:* `fichero-server/tests/unit/search/test_search_reads_the_current_reading_8475.py` (a word only in the new reading is found and one only in the old is not; the same once the new reading is embedded again).
- `search.names-and-statements-are-searchable` — **[OK]** (#8475) a saved name (an entity's name or alias) and a saved statement (a claim's text) are found by keyword the moment they are saved, with `include` entities or claims, in both hybrid and full-text mode, and with no search model: the keyword match reads the record, and the vector match is added after it. A search scoped to entities returns a known name. *Tests:* `fichero-server/tests/unit/api/test_names_and_statements_by_keyword_8475.py`. *Not built:* an index on the names and statements (the match scans them, a ponytail, fine at the size of a project's list).
- `search.every-saved-record-becomes-searchable` — **[OK]** (#8473) an embed batch of names or statements that a busy model refuses, or that fails for any other reason, is never logged and dropped: the lane job that embeds the records with no vector is queued (`queue_knowledge_backfill`), a busy model defers that job until it frees, and a failure ends it with its reason on the job. *Tests:* `fichero-server/tests/unit/db/test_failed_embed_is_kept_8473.py`. *Not built:* a 'N names and statements are waiting to be added to search' line in Search and Activity.
- `search.zero-results-for-visible-text` — **[PARTIAL]** (#4236 still open pending close) a search can return 0 results
  for a term the Inspector is displaying, on screen at the same moment, for the SAME document —
  a confident, wrong, empty answer, not a stale-index absence. The issue itself named three
  candidates needing different fixes: (1) search silently scopes to an empty/no-selection
  collection and reports a correct zero for that empty scope; (2) case-sensitivity somewhere in
  the match path; (3) the text belongs to a PAGE child, and the index covers parent documents
  but not page children. **Update, 2026-09-19**: the engine lane reproduced all three named
  candidates against a real test library, and NONE of them reproduces the symptom — the cause
  is something else at that layer. **A second hypothesis (the keyword-fallback-scan gate)
  was then TESTED and KILLED**: in a partly-embedded temp library using the real embedder, the
  never-embedded page child was still found — the safety net's gate looks only at the fulltext
  leg's OWN hits for the query term, not at the semantic leg, so an unrelated embedded document
  does not starve it. Nothing at the `Database.search` layer reproduces the bug across two
  separate constructions; that hypothesis is no longer a live candidate. **Next, untested**: the
  route wrapper `enhanced_search` — ACL visibility, phrase/exclude post-filters, and scope
  filters — none of which `Database.search` itself exercises. **Update, 2026-09-19**: the
  route layer was driven end to end in a temp library; six shapes came back clean. Two
  MECHANISMS drop a page-child hit — stated as mechanisms found, not a confirmed cause of the
  maintainer's own repro: (1) a `doc_type=file` filter tests the HIT's own `doc_type` ("page"),
  not its parent document's, so a page-child hit fails a filter meant for the parent; (2) the
  ACL visibility filter, under real multiuser, would also drop a hit the requesting user lacks
  access to — but this is a no-op for a single owner on loopback, so it is a mechanism to know
  about, not a suspect for the maintainer's own single-user repro. **Whether the app ever
  actually SENDS `doc_type` on this query path is UNVERIFIED — the next check.**

  **REPRODUCED, 2026-09-19** (engine lane, temp library, the real route, the real embedder).
  Cause: the keyword fallback that scans raw page text runs only when the index returns
  NOTHING for the query (`db/__init__.py`, the `if not fulltext_results:` gate, about line
  5439). A page that is not indexed yet is found only by that fallback. The moment ANY other
  indexed passage matches the same term, the gate stays shut and the unindexed page vanishes,
  for hybrid and keyword search alike. Shape: a name that appears across many documents, most
  already embedded, one freshly imported page not yet embedded. Exactly the "Inspector shows
  the text, search finds nothing" report.

  Ruled out with evidence: folder scope (the folder walk is an unbounded BFS and is correct,
  the drop is identical with and without `folder_id`, three levels deep), an unrelated
  embedded document (does not shut the gate, which is why an earlier test of this same idea
  came back clean), the doc_type filter (the app never sends it), the visibility filter (a
  no-op for a single owner on loopback). A stale comment above the folder filter still
  describes a one-hop walk.

  Not the same defect as #4885's three recursion switches.

  **FIXED, 2026-09-19 (0ca50eb55).** The fallback now covers exactly the documents the index does
  not cover, unioned with the index hits — an embedded document is never a fallback candidate, so
  no duplicates, and the fallback's own scoring and the shared filter loop are unchanged. The
  folder filter's stale "one hop" comment is corrected in the same commit: the walk is a full
  subtree BFS, as the earlier ruled-out evidence above already found. Cost is bounded and
  measured, not assumed: which documents are embedded is cached per library for the process and
  invalidated at the three embedding write sites, so a hit is a dict lookup — cold, at 200k
  embedding rows, 0.27s once after a write; a fully embedded library scans nothing. A
  table-version-check alternative was measured and rejected (opening the table costs most of the
  scan, and a held handle doesn't see another handle's writes). Tests executed: the 14 new cases
  in `test_search_without_embeddings.py` (subfolder nesting, an unrelated embedded document, and
  rows embedded after an earlier keyword query all ruled out and kept as regression tests) plus
  the pre-existing 71 route tests, all passing. **PARTIAL, not OK, because #4236 stays open**:
  needs an engine restart to pick up the fix, and the maintainer has not yet confirmed it against
  his own library — built and tested, not yet seen working.
- `search.match.same-with-or-without-other-hits` — **[BROKEN]** (#3321, → #6783) the start of a word,
  a word inside a longer token (a line in a script written without spaces is one token), and a pointed
  Hebrew or Arabic word typed without points are found only by the slow scan, and the scan runs only
  when the index found nothing at all for the query. So the same word is found or not depending on
  whether some other page holds the query as a whole word. Should: one stored, folded copy of the text
  (case, accents, points, compatibility forms: the fold of `histnorm.accent-insensitive-search`) indexed
  by word and by short character runs, so starts of words, unspaced scripts and unpointed typing are
  index hits, always. Ruling P3 (owner 2026-11-21): the folded copy is stored for each page and the
  database's own index is built over it. Test to write: test_prefix_and_unpointed_hits_survive_other_hits.py in
  `fichero-server/tests/unit/search/`.
- `search.match.reading-levels` — **[GAP]** (#3312, #3321) the index holds one text a page (the page's
  standing text). A search cannot be told to match the letters as written, the normalised reading, or
  the expanded abbreviations, and a page is found by an expansion only if the expansion was written into
  that one text (as on the notarial page measured, whose markup carries both). Should: each standing
  level of a page's reading is indexed; a search matches all of them by default and the row says which
  level matched; a menu narrows to one. Owned with `histnorm.dual-field-model-not-built`.
- `search.match.old-spellings` — **[GAP]** (#3313) spelling habits of a period (u and v, i and j, ç and
  z, long s, doubled letters) are not folded; the fuzzy switch is the only help and it is the slow scan.
  Should: a per-language table of equal spellings applied to the folded copy and to the query, on by
  default, off with one switch, never changing the text kept.
- `search.match.scripts-measured` — **[PARTIAL]** (#3321) Arabic and Hebrew words as written, polytonic
  Greek with and without accents, and Spanish without accents are found first by Full Text and by
  Hybrid on the real pages. Not measured: pointed text typed unpointed, right-to-left snippets on
  screen, scripts written without spaces. Pinned in part:
  `fichero-server/tests/unit/search/test_search_fold_unicode.py`.
- `search.exact-match-boost` — **[PARTIAL, unverified against the original repro]** (#1782) hybrid
  RRF fusion across semantic + fulltext exists (cited in `historical-text-normalization.md`'s own
  grounding of `_fold_for_search`/BM25); whether it specifically fixes the issue's own repro
  ("andagueda" surfacing "Andagoya," a different place, as the #1 semantic-only hit) was not
  re-run this pass — the infrastructure to fix it (leg weighting, `_lexical_evidence_strength`)
  exists, but the specific regression case is unconfirmed either way.
- `search.hybrid.meaning-survives-a-weak-keyword-hit` — **[OK]** (#1782, → #6787) when any page
  matches a query word, hybrid shows only the keyword pages and drops pages found by meaning alone.
  Measured: an English question about a Spanish deed ranked the deed second by meaning (0.85) and hybrid
  returned one English page that shared two common words, and not the deed. Should: a page found by
  meaning alone stays, under the keyword pages, when its score stands clear of the project's own floor
  (below). Test to write: test_hybrid_keeps_clear_semantic_hits.py in `fichero-server/tests/unit/search/`.
  Built: a page found by meaning alone stays, under the keyword pages, when its vector-leg score is at
  least `min_score` and more than 0.02 above the project's noise level (next line); pinned: `fichero-server/tests/unit/search/test_hybrid_keeps_clear_semantic_hits.py`.
- `search.hybrid.floor-is-the-projects-own` — **[PARTIAL]** (#4119, → #6787) the default floor of 0.55
  does nothing with this model: nonsense scores 0.68 to 0.69 and right answers 0.79 to 0.85, a band
  0.15 wide. Should: the floor is measured for the project (the scores of a few random passages against
  the query, or kept from the last searches), and a hit is shown as found by meaning only when it stands
  above it. The fused score is not shown as a percentage: three rows read 100% in one result. Two words
  instead, as `search.adopt.two-bands`.
  Built: a hybrid search samples 64 random passages, scores them against the query as the vector leg
  scores a hit and takes the 90th percentile as the project's noise level, reported as
  `semantic_noise_ceiling` in the search stats; pinned: `fichero-server/tests/unit/search/test_hybrid_keeps_clear_semantic_hits.py`. Not built: the fused score is
  still shown as a percentage and can still read 100% on several rows, and the two words.
- `search.real-relevance-signal-exists` — **[PARTIAL]** (#4119) `best_semantic_similarity` (raw
  cosine) and the leg-count/weak-flag infrastructure above give a REAL signal to build an honest
  display from — this is not the fake-71%-everywhere state the issue describes. Not built: the
  issue's own "graphical, not a percentage" display requirement — no DEVONthink-style heat
  bar/dots UI was found; today's UI still likely shows a number where one exists. *Correction 2026-11-28:* confirmed: a List row and an Icons cell show a relevance figure, the raw cosine for a row found by meaning alone (`fichero/fichero/Views/Library/LibraryViewComponents.swift:259`).
- `search.passage-chunking-kg-fusion-ranking` — **[PARTIAL]** (#1833) whether page
  content is embedded as passage-level chunks (vs. one vector per whole page, averaging the
  signal) was not confirmed this pass; the per-passage `char_start`/`char_end`/`passage_id`
  fields cited elsewhere in this codebase (search result metadata, `db_embeddings.py`) suggest
  SOME passage-level structure exists, but whether it resolves this issue's specific "a
  page-mean vector competes against a one-line query" complaint needs a closer read than this
  pass gave it. *Correction 2026-11-28:* re-tagged from GAP, unverified. Read: a page is embedded as passages (`search.store.passages-in-one-table`, `fichero-server/tests/unit/db/test_embedding_passages.py`), which answers the page-mean complaint. Not built: one ranking over passages and the graph.
- `search.unify-retrieval-as-one-index` — **[PARTIAL, north-star]** (#1824) the four-leg response
  plus leg visibility is real, meaningful movement toward "one queryable index, many lenses" —
  but the issue's own full list (graph + RAG + vector + full-text + hermeneutics + ontology +
  interpretations + chat, as one COMPOSED index) is a much larger unification than four legs in
  one HTTP response; hermeneutics/ontology/interpretations/chat are not additional legs of this
  same query today. Recorded as directional progress, not completion.

### D. Searching the graph: who, what, where, when

What a person can do today (run through the real route, with names and statements added by hand):
type `people:` (or `person:`), `places:`, `organizations:`, `events:` before a name; pick Semantic +
Graph so statements and names help rank pages; and, by reading the app's code, start such a search from a name's own row. There
is no way to ask who did what, where or when; no date range anywhere in search; and the graph's own
search route is not called by the app.

- `search.graph.scopes-read-the-record` — **[OK]** `people:Name` finds the pages where a name or one of
  its aliases is written, accent-blind, through merges, never a rejected name, with the segments its
  mentions sit on; singular and plural prefixes are the same. Measured: both pages returned for a
  surname, one for a place typed without its accent. Pinned:
  `fichero-server/tests/unit/search/test_search_reads_the_record.py`,
  `fichero-server/tests/unit/search/test_search_query_parser.py`.
- `search.graph.scope-keeps-its-kind` — **[OK]** (manager ruling 2026-11-28) a scope token restricts the results to its
  kind: `entities:X` returns name hits only, so the graph leg, whose pages are content, does not run under it; its pages
  belong to content and unscoped searches. Test:
  `fichero-server/tests/unit/api/test_routes_search.py::TestEnhancedSearch::test_entities_scope_query_returns_only_entity_hits`. *Correction 2026-11-28:* the code is one condition, for `entities:` alone (`fichero-server/src/fichero_server/api/routes/search/core.py:1263`), and the named test is skipped where the search model is not installed (`fichero-server/tests/unit/api/test_routes_search.py:686`). The other scope words are `search.syntax.every-scope-keeps-its-kind`.
- `search.graph.scope-with-words-means-both` — **[OK]** (#4604, → #6788) a name prefix with other
  words (`person:"A B" contract`) is not "pages where A B is written that are about a contract": the
  prefix is taken out and the words are searched alone. Measured: a page with no mention of the person
  came back. Should: prefixes narrow (which pages), words and meaning rank (in what order). Built: with
  words typed, the text hits are kept only on pages where every scoped name (people, places,
  organizations, events) is written. Test:
  `fichero-server/tests/unit/search/test_scope_with_words_narrows.py::test_a_page_with_the_words_but_not_the_name_is_not_returned`.
- `search.graph.dates-read-the-record` — **[GAP]** (#5597, #5008) `dates:1935` matches only inside
  extraction artifacts, as letters. Measured: nothing found in a project with two statements dated in
  1935 on pages headed with 1935 dates.
- `search.graph.date-range` — **[PARTIAL]** (#3322, → #6785) the engine can keep only pages whose
  written date span overlaps a range (day numbers, so any calendar; a page dated to a year overlaps any
  range touching that year; undated pages are left out), `date_jdn_from` and `date_jdn_to`. Nothing in
  the app sends it, it is applied after the candidate cut (`search.scope.narrows-before-ranking`), no
  test names it, and a statement's own dates (`time_start`, `time_end`, `time_precision`) cannot be
  searched at all. Test to write: test_search_date_range_overlap.py in
  `fichero-server/tests/unit/search/`.
- `search.graph.who-what-where-when` — **[GAP]** (#4604, → #6788) one question in four parts, any of
  them empty: who (a name or alias, or a kind of name), did what (the verb or the words of the
  statement, folded, by meaning if nothing matches as written), where (a place, and the places inside
  it), when (a date or a range). The answer is statements, each with its page and the segment it stands
  on, grouped by page; typed as `who: what: where: when:` in the one field, or filled in from a row of
  four boxes under it; kept as a saved search like any other. It reads the statement and name tables
  through indexes, never the whole graph (`search.scale.cost-does-not-grow-with-the-graph`). Tests to
  write: test_statement_search_four_parts.py in `fichero-server/tests/unit/search/`.
- `search.graph.a-date-is-a-span` — **[GAP]** (#5008, → #6788) every date searched or matched is a
  span with a precision: "1935" is the whole year, "March 1935" the month, "about 1930" a span with a
  stated margin, "before 1940" open at one end. A match is an overlap; closer and tighter spans rank
  first; a date that is inferred or disputed says so on the row; undated statements and pages are never
  silently dropped: they are counted and offered apart ("212 undated"). The same rule as
  `explore.time.a-date-is-a-span`.
- `search.graph.with-words-and-meaning` — **[GAP]** (#1824, → #6788) how the three combine, in one
  rule: the graph parts and the scope NARROW (which pages and statements may be shown); words and
  meaning RANK inside what is left; when no graph part is given, the graph only helps rank (today's
  Semantic + Graph). A row says each way it was found (word, meaning, name, statement), as it does now.
- `search.graph.names-lead-to-their-pages` — **[PARTIAL]** (#1833, → #6786) the step that follows the
  names nearest a query to the pages of their statements, so a page is found though its text never has
  the word, never runs: it reads the name hits as objects and they are plain records, so each one fails
  and is skipped, with one warning in the log per search
  (`fichero-server/src/fichero_server/api/routes/search/core.py`, `enhanced_search`, the graph leg). Its
  test passes because it only checks the hit if the hit is there. Test to write: the existing graph-leg
  test asserts the page is found by the graph, with no condition.
  Built: the graph leg reads the entity hits as the plain records they are; pinned by
  test_graph_leg_finds_the_page_of_a_named_entity.py. Not built: the older graph-leg case in
  test_routes_search.py still has an `if via == graph` condition and needs the embedding model. *Correction 2026-11-28:* re-tagged from BROKEN: the step runs and is pinned (`fichero-server/tests/unit/search/test_graph_leg_finds_the_page_of_a_named_entity.py`), and the issue of the fix is closed. What is left is the conditional case (`fichero-server/tests/unit/api/test_routes_search.py:1504`).
- `search.graph.own-route` — **[PARTIAL]** (#2571, → #6788) `GET /api/kg/search` looks for letters in
  every name, statement, note and annotation by reading them all, lower-cased but not folded (an
  accented name is missed unless an alias is plain); it is off below the beta tier and nothing in the
  app calls it. It becomes the statement search above or goes. *Correction 2026-11-28:* the app still calls nothing (`EntityService.searchKnowledgeGraph` has no caller). The CLI (`fichero kg search`) and the MCP tool (`fichero_kg_search`) do call the route, and no engine test covers it.
- `search.name-and-statement-hits-are-their-own-rows` — **[GAP]** (#4604) see `kg/kg-rendering.md`, `kg.render.search-results-group-by-kind`: today a name or statement hit is folded into a document row, only when that document had no text hit (`ContentView.rowHits`), and opening it lights nothing (`openHitDocument`). *Correction 2026-11-28:* `openHitDocument` has no caller now (`fichero/fichero/Views/Shell/ContentView/ContentView+SearchResults.swift:341`); a row is opened by selecting it, which lights that page's passages. In no step of the Build order until this review: Step 3.7.

### E. Ask, and chat

Two different things are called Ask. In the search field, Ask is the same search with the question first
turned into a search by a model; no answer is written. Chat is where a question gets an answer with
sources; it is a dev-tier feature, off in a release build, and the search field does not lead to it.

- `search.ask.turns-a-question-into-a-search` — **[PARTIAL]** (#5029) built and shown ("Searched: …");
  measured with the on-device model: 3.1 s, and 7.0 s the first time, on the M1; the right page first
  for both questions tried. The defects are the next three lines.
- `search.ask.invents-no-filter` — **[PARTIAL]** (#5029, → #6785) a question with no date in it came
  back with the date range of the example in the model's instructions (a month in 1948), and with
  "entities" that are just the question's nouns. Should: a filter is kept only if its words are in the
  question (checked in code, not asked of the model); the instructions carry no copyable example date.
  Test to write: test_compiled_filters_come_from_the_question.py in
  `fichero-server/tests/unit/retrieval/`.
  Built: a filter is kept only if the question states it (checked in code); the instructions carry no
  digits; pinned by test_compiled_filters_come_from_the_question.py. Not built: entities that are only the
  question's nouns are checked just to be in the question.
- `search.ask.a-date-means-the-date-written` — **[PARTIAL]** (#3322, → #6785) a date range taken from a
  question is compared with the day the page was imported, and passage hits carry no such day, so the
  filter does nothing: "in January 1935" narrows nothing and says it did. Should: it becomes the
  written-date range of `search.graph.date-range`, shown as a part of the search that can be removed.
  Built: the route sends the written-date range (`date_jdn_from`, `date_jdn_to`). Not built: showing it
  as a part of the search that can be removed (app side).
- `search.ask.uses-the-chosen-text-model` — **[PARTIAL]** (#5368, → #6791) the model that turns the
  question into a search is looked up among provider rows in the project's database, where there are
  none, so it is always the on-device model whatever Settings says (chat reads the app's default
  correctly). In an engine run from source the on-device bridge is also looked for one folder too high
  and reported missing. Test to write: test_compile_uses_the_app_text_default.py in
  `fichero-server/tests/unit/retrieval/`.
  Built: the compiler reads the app's text default; a source run finds the bridge; pinned by
  test_compile_uses_the_app_text_default.py. *Correction 2026-11-28:* re-tagged from BROKEN: built in the engine, its issue closed, pinned by `fichero-server/tests/unit/retrieval/test_compile_uses_the_app_text_default.py`. Left: no Swift test shows that the model chosen in Settings is the one Ask names under "Searched:"; test to write: a case in `fichero/Tests/Unit/general/Views/Shell/ToolbarSearchRoutingTests.swift`.
- `search.ask.answers-with-cited-pages` — **[GAP]** (#1828, → #6789) Ask in the search field gives a
  short answer above the result rows: written from the passages that matched (and the statements on
  those pages), each sentence followed by the page it rests on, which opens at that passage; "not found
  in these pages" and no sources when nothing stands above the floor; the model that answered is named;
  on this Mac unless the person chose otherwise. The rows under it are the same search. The chat
  behaviours it rests on are `research.chat.*` in `research.md`.

#### Chat: asking the project a question (moved from `research.md`, 2026-11-21)

> Run through the real chat route on a scratch project of 18 real transcribed pages (never a real
> project), with the on-device text model and the shipped search model, on a 16 GB M1 laptop; three
> statements and two names were added by hand. `→ #N` names the issue filed from the search review.
> What Ask means in the search field is `search.ask.*` above.

Four questions were asked. The page that holds the answer was the first source for all three questions
that have one (score 1.0, the next page at about 0.5). One answer was right and short (a hotel's name,
with the day's heading, 2.9 s). Two were the page copied out rather than an answer (8.3 s and 9.9 s),
and one of those left out the half of the question that asked when. The question with no answer in the
pages got "no mention" five times over, with five sources listed (6.0 s).

- `research.chat.finds-the-page` — **[PARTIAL]** (#1828) a chat turn searches the project (hybrid, no
  floor, five pages), adds the statements on those pages and one step further through their names, and
  refuses to answer if the search itself fails. Measured: the right page first, three times of three.
  Not built: it is reachable only in a dev build (`/api/chat` is a dev-tier route).
- `research.chat.answers-from-the-passage` — **[BROKEN]** (#1828, → #6789) the model is given the
  first 1,000 characters of each page found, not the passage that matched, so an answer further down a
  long page is never seen; the source's excerpt is likewise the page's first 200 characters. Should: the
  matched passages, with a little either side. Test to write: test_chat_context_is_the_matched_passage.py
  in `fichero-server/tests/unit/api/`.
  Built: a page found by search goes into the prompt as its matched passages (up to three, 200 characters
  before and 400 after each, 1,500 in all) and the source's excerpt starts at the first match; a page named
  by scope, or a hit with no anchor, still gives its first 1,000 characters. Pinned:
  `fichero-server/tests/unit/api/test_chat_context_is_the_matched_passage.py`.
- `research.chat.a-citation-opens-its-passage` — **[BROKEN]** (#4723, → #6789) the model is told to
  cite "Document 1, Document 2 …" by the order of what it was given, pages and statements in one
  numbering; the reply's sources list holds pages only, so "Document 5" in an answer was a statement and
  matched nothing in the list. A source carries the page's id, name, excerpt and score, and no passage
  offsets, segment or statement id. Should: each cited thing in an answer is a link to the page at the
  passage, or to the statement, and the reply carries what the link needs.
  Built: a source carries `label` (the "Document N" number in the prompt), `kind` (`page` or `statement`),
  `char_start` and `char_end` of the passage, and `claim_id` for a statement; every page and statement in
  the prompt has one. Pinned: `fichero-server/tests/unit/api/test_chat_citations_map_to_sources.py`. Not
  built: the app does not yet open a page at `char_start`.
- `research.chat.says-not-found-once` — **[BROKEN]** (#1828, → #6789) when nothing in the project
  answers, the reply repeats "no mention" for each page it was handed and lists those pages as sources.
  Should: one sentence, and no sources, when no page stands above the project's floor
  (`search.hybrid.floor-is-the-projects-own`).
  Built: a chat turn searches with the search route's default `min_score` (0.55) instead of 0, so the
  hybrid search's own floor applies; with no page left the reply lists no sources and the system prompt
  asks for one sentence. The model is still called, so the sentence is the model's. Pinned:
  `fichero-server/tests/unit/api/test_chat_says_not_found_once.py`.
- `research.chat.names-the-model-that-answered` — **[BROKEN]** (#5368, → #6789) the reply says the
  model was "auto/auto" when none was named in the request. Should: the provider and model that ran.
  Built: `model_used` is the resolved chat config's provider and model. Pinned:
  `fichero-server/tests/unit/api/test_chat_names_the_model_that_answered.py`.
- `research.chat.answers-the-question` — **[GAP]** (#1828, → #6789) an answer is a few sentences in
  the question's language that answer each part asked, or say which part the pages do not answer; it is
  not the page copied out. Held by a small set of questions with known answers over the test pages, run
  against the on-device model when it is present. Test to write: test_chat_answers_known_questions.py
  in `fichero-server/tests/integration/`.

### F. Results: what a hit shows and where it opens

- `search.four-leg-response` — **[OK]** `SearchResponse` carries documents, entities, claims,
  and artifacts as four peer legs (`entity_hits`, `claim_hits: list[SearchClaimHit]`,
  `artifact_hits`), not a document search with metadata bolted on — the exact shape the unified-
  object-search ask (below) wants, for these three object types. Pinned:
  `test_routes_search.py::TestEnhancedSearch`,
  `TestHonestCounts` (`rendered_total` vs `total_results` do not drift from the body). *Correction 2026-11-28:* the shape is as said; which legs reach the screen is `search.images-artifacts-as-first-class-results`. Test: `fichero-server/tests/unit/api/test_routes_search.py`.
- `search.leg-visibility-not-fake-confidence` — **[OK]** `legs: dict[str, int]` reports which
  retrievers ran and how much each contributed; `weak_semantic_only` flags a result set with no
  literal or graph evidence, letting the UI say "no literal matches" instead of dressing up a
  fused rank as confidence. Pinned: `test_routes_search.py::TestGraphLeg`,
  `SearchHonestySummaryTests`, `SearchSourceHonestyTests`. Tests: `fichero-server/tests/unit/api/test_routes_search.py`, `fichero/Tests/Unit/general/Views/Library/SearchHonestySummaryTests.swift`, `fichero/Tests/Unit/general/Views/Library/SearchSourceHonestyTests.swift`.
- `search.results-render-as-library-nodes` — **[OK]** search hits render as ordinary Library
  rows across every view mode, not a separate results screen with disclosure sections — the
  EPIC's own biggest RESULTS-section ask, built. Pinned: `SearchResultsReachEveryViewModeTests`
  (`testDatasetRenderersScopeTheirQueryToTheSearchHits`); see also
  `library-view-modes.md`'s own `library.search.*` behaviors above. Test: `fichero/Tests/Unit/general/Views/Shell/SearchResultsReachEveryViewModeTests.swift`. *Correction 2026-11-28:* the rows are the same in every view, but what a hit shows is not: List has the reason chips, the figure and the snippet; Icons the figure only; Table and Columns nothing (`search.results.hit-facts-in-every-view`).
- `search.results.one-row-per-page` — **[OK]** (#4604, → #6784) Full Text returns a page once for
  each passage that matched (hybrid and semantic keep one). Measured: 9 repeats in 22 rows at 50,000
  pages; on real text one page three times in the first three rows. Should: one row a page, carrying its
  best passage and how many passages matched. Test to write: test_fulltext_one_row_per_page.py in
  `fichero-server/tests/unit/search/`. Built: a Full Text row is one per page, with its best passage and
  `metadata.passages_matched`, the matched passages among the candidates kept; pinned:
  `fichero-server/tests/unit/search/test_fulltext_one_row_per_page.py`.
- `search.results.total-is-true` — **[PARTIAL]** (#4604, → #6784) the total a search reports is the
  number of candidates kept, which is never more than four times the page size: a word on thousands of
  pages says 200. Should: the true count of matching pages when it is cheap (keyword), else "more than
  N", never a ceiling shown as a count. Test: the same file as above. Built: a Full Text search sets
  `total_is_lower_bound` in its stats when the candidate cut was reached, and `has_more` is then true;
  pinned in that file. Not built: the true count, and the client showing "more than N". *Correction 2026-11-28:* re-tagged from BROKEN, since the lower bound is built and pinned. Two more places lose the total: a quoted phrase or a `-word` is applied to the page already cut, and the total becomes that page's length (`fichero-server/src/fichero_server/api/routes/search/core.py:1185`); the permission filter under several users does the same (`fichero-server/src/fichero_server/api/routes/search/core.py:1359`).
- `search.results-load-as-you-scroll` **[GAP]** (#5028): search results have no 'Load 50 more' button; the next page loads as the end of the list comes into view, with a quiet Loading row, and the header gives the total.
- `search.adopt.two-bands` — **[GAP]** (#4119, → #6787) adopt: results come in two named bands,
  matches (the words, a name, or a statement were found) and related (found by meaning, above the
  project's floor), with no percentage on a row; the raw score stays in Why this result.
- `search.images-artifacts-as-first-class-results` — **[PARTIAL]** (#4118) artifacts are a first-
  class leg (built, see above); whether IMAGE captions/OCR specifically surface as their own
  typed result (the issue's other named object type) was not confirmed this pass — `artifact_hits`
  may already cover this if an image's OCR text is stored as an artifact, but that mapping
  wasn't traced end to end. *Correction 2026-11-28:* traced: the app no longer asks for the artifact leg (`fichero/fichero/Views/Shell/ContentView/ContentView+SearchResults.swift:176`), though the code that folds artifact hits into rows remains (`fichero/fichero/Views/Shell/ContentView/ContentView+SearchResults.swift:489`).
- `search.anchor-carries-page-id` — **[GAP]** (#5744, #4604) `SearchAnchor` (`db/__init__.py`) has no `page_id`, so a hit cannot open its page or draw the passage heat map; passage vectors already carry page_id and character offsets. Test: a new test_search_anchor_page_id.py in `fichero-server/tests/unit/search/` (to write).
- `search.click-result-to-highlighted-region` — **[GAP, the EPIC's own "big missing feature"]**
  (#4604) clicking a result lands in the Reader with the matched PASSAGE highlighted (built, see
  `reader-view.md`'s `reader.passage-channel.has-a-second-producer`) — but the PREVIEW-pane
  bounding-box highlight and the multi-passage HEAT MAP over a page (the issue's own explicit
  "big missing feature" framing) were not found built anywhere under `Views/Preview/`. The
  passage-level channel exists; the page-region/heat-map visualization does not.
- `search.find-related-documents` — **[PARTIAL]** (#4606) the engine endpoint exists
  (`GET /documents/{doc_id}/related`, two merged legs, degrade-not-500 on either leg failing)
  and a UI surface exists (`DocumentInspectorRelatedTab.swift`) — but not in the COLUMN VIEW the
  issue specifically asks for; today's surface is the Inspector, a different location with the
  same underlying data.

### G. Saved searches

- `search.smart-folders-as-sidebar-folders` — **[PARTIAL]** (#4114) saved searches ARE first-
  class, audited, sidebar-mounted objects (see `search.*` above) — the foundation this issue
  needs. Not confirmed: drag-into-any-folder behavior, alias support (reusing → #2591's existing
  alias machinery), or the one-click "all mentions of `<entity>`" creation from an entity's
  context menu. *Correction 2026-11-28:* read in the app: a saved search is a row in its library's one list; it is moved into a folder, reordered, duplicated, renamed and deleted from the row; and "Save Mentions as Smart Search" on a name makes one (`fichero/fichero/Views/Inspector/Knowledge/Entities/DocumentInspectorEntitiesTab+Menus.swift:89`). Not found: an alias of a saved search. Where saved searches sit is question 3 at the top.
- `search.saved.rename-keeps-the-query` — **[PARTIAL]** (#4114, → #6790) renaming a saved search
  replaces its query with the new name (`SavedSearchService.renameSavedSearch`): a saved search has no
  name of its own. Should: a name and a query, two fields. Test to write: a case in
  SavedSearchRenameTests.swift under `fichero/Tests/Unit/general/`. *Correction 2026-11-28:* the engine's record has no name either: the row's name is the query (`fichero-server/src/fichero_server/models/__init__.py:1833`). *Built:* (#6790; the Swift side is not yet compiled) the engine's `SavedSearch` has an optional `name`, kept apart from the query and used as the row's name, falling back to the query; `renameSavedSearch` sends `name`. Pinned by `fichero-server/tests/unit/api/test_saved_search_name.py` and `fichero/Tests/Unit/general/Views/SavedSearchRenameKeepsTheQueryTests.swift`. The `models/__init__.py` line numbers above sit before `DocumentCitationsResponse`, which #8803 edited (no line added or removed above it), so they are unchanged. *Note (#9433):* `AccountClient` gained an `agent` field (no line added or removed in the file), so the `SavedSearch` line numbers above are unchanged.
- `search.saved.keeps-scope-and-filters` — **[PARTIAL]** (#4114, → #6790) a saved search keeps its
  words, type and sort, not its scope or filters (the engine has the field; the app sends none), and it
  is always run as Ask whatever it was saved as. Should: it runs as it was saved. *Correction 2026-11-28:* evidence: a click sets the scope to This Project and runs with `compile: true` (`fichero/fichero/Views/Shell/ContentView/ContentView+SearchResults.swift:126`, `fichero/fichero/Views/Shell/ContentView/ContentView+SearchResults.swift:140`), and the app loads a saved search's filters as empty (`fichero/fichero/Services/SavedSearchService.swift:219`). *Built:* (#6790; the Swift side is not yet compiled) the app saves the scope and filters and the Ask mode (`SavedSearchRun`), and a click runs the search as it was saved.

### H. Speed at 5,000 to 50,000 pages

Measured, M4 desktop, warm, best of three, model time left out (the query vector is given):

| pages | passage rows | keyword, common word | keyword, rare word | word with no index hit | fuzzy | semantic | hybrid | the vector scan alone | the text index alone | peak memory |
|---|---|---|---|---|---|---|---|---|---|---|
| 5,000 | 29,665 | 0.77 s | 0.62 s | 3.8 s | 9.8 s | 0.78 s | 0.95 s | 18 ms | 7 ms | 1.4 GB |
| 20,000 | 118,609 | 2.6 s | 2.3 s | 17 s | 42 s | 2.6 s | 2.7 s | 54 ms | 9 ms | 3.6 GB |
| 50,000 | 296,458 | 6.0 s | 5.5 s | 43 s | 111 s | 6.9 s | 7.4 s | 214 ms | 24 ms | 7.7 GB |

The two indexes are fast; nearly all of the time is what is done around them.

- `search.scale.budget` — **[BROKEN]** (#4604, → #6782) at 50,000 pages a keyword search answers in
  under 0.3 s and a semantic or hybrid one in under 1 s once the model is loaded, and a search adds no
  more than 300 MB of memory. Measured: 5.5 to 7.4 s, and 7.7 GB. The perf test that should hold this
  (`fichero-server/tests/perf/test_search_workload_perf.py`) seeds 200 pages with no text, no vectors and
  no graph, so it cannot see any of it. Test to write: the same file seeds 5,000 pages with passages,
  given vectors, names and statements, and holds a budget scaled from this one. Ruling P4 (owner
  2026-11-21): the budget is held on the 8 GB M1.
- `search.scale.passages-end-cleanly` — **[PARTIAL]** (#1833, → #6780) a page whose text ends in a space
  or a line break is cut into its real passages and then about 70 more, each one character shorter than
  the last (80, 79, 78 … characters of the page's tail): the cutter steps one character at a time once
  the remaining text is all inside the overlap. Measured on real diary pages of about 1,000 characters:
  67 to 73 rows a page where 3 are right; 786 of the 861 rows of the 18-page project were such tails.
  It costs twenty times the embedding work (40 to 79 s a page on the M1 where the six-passage Spanish page
  took 6 s), twenty times the disk and scan, repeated rows for one page in full-text results, and tail
  scraps at the top of semantic results (a three-letter query scored 0.91 against a scrap). Should: a
  page's passages never number more than its length divided by the step, plus one; the tail is one
  passage. Test to write: test_passages_of_text_ending_in_whitespace.py in
  `fichero-server/tests/unit/db/`; and a one-time re-embed of pages whose row count is over the bound.
  Built: the cutter leaves trailing whitespace out of the length, so a page is cut into the
  same passages with or without it; pinned:
  `fichero-server/tests/unit/db/test_passages_of_text_ending_in_whitespace.py`. Rows already written:
  `Database.tail_passage_scan` counts the pages and tail rows without writing, and
  `Database.remove_tail_passages(confirm=True)` deletes only those rows, leaving the passages the cutter
  makes now, so nothing is embedded again; pinned:
  `fichero-server/tests/unit/db/test_tail_passage_rows_are_found_then_removed.py`. Not built: a route or
  menu item that runs the scan and offers the removal on an existing project.
- `search.scale.cost-does-not-grow-with-the-graph` — **[PARTIAL]** (#1833, → #6782) every search, of any
  type, reads every name in the project to widen the query with aliases, then every statement and every
  name again to mark which hits they touch (`_expand_query_with_entity_aliases`,
  `enrich_search_results_with_kg`). Measured: reading all statements alone takes 0.46 s, 1.6 s and 4.8 s
  at the three sizes, and it is done on each search. Should: aliases are looked up by folded name in an
  index, and statements are fetched for the pages on the result page only. Test to write:
  test_search_reads_only_the_rows_it_needs.py in `fichero-server/tests/unit/search/` (counts rows read).
  Built: alias expansion, result enrichment and the entity boost read into models only the entities whose
  name or alias matches a term and the claims whose source is a result page (or that name a matched
  entity); pinned: `fichero-server/tests/unit/search/test_search_reads_only_the_rows_it_needs.py`. Not
  built: the folded-name index (the database still scans the name and source columns on each search).
- `search.scale.no-whole-table-read` — **[PARTIAL]** (#3321, → #6783) when the text index finds nothing
  for a word (a typing slip, the start of a word, a word inside a longer token), and for every fuzzy
  search, the whole passage table, vectors included, is read into memory and scanned. Measured: 43 s and
  about 3.5 GB more memory at 50,000 pages for one mistyped word; fuzzy 111 s. On a 16 GB laptop that is
  the engine being killed. Should: the scan never reads vectors, and the cases it serves move into the
  index (`search.match.same-with-or-without-other-hits`). Test to write:
  test_zero_hit_query_reads_no_vectors.py in `fichero-server/tests/unit/search/`.
  Built: the scan a zero-hit word or a fuzzy search falls back to reads the passage text and metadata
  columns and no vector column; pinned: `fichero-server/tests/unit/search/test_zero_hit_query_reads_no_vectors.py`.
  Not built: the cases the scan serves are not in the index, so the scan still reads every passage's text.
- `search.scale.vector-index-when-large` — **[OK]** (#1833, → #6793) scanning every vector is right
  at these sizes (214 ms for 296,458 rows) and exact. Past about 500,000 rows the table gets an
  approximate index, rebuilt when a tenth of the rows are new, and vectors are kept at half or quarter
  size (the int8 switch exists and is off). Not needed before the fixes above. Test to write:
  test_vector_index_built_past_threshold.py in `fichero-server/tests/unit/db/`. *Built:* `Database._start_vector_index_build` (called by `search_vectors`) starts `Database._ensure_vector_index` on a background thread when a build is due and none is running, so the search that finds it due goes on with the exact scan; the build casts the `vector` column to float16 (half size) and builds an IVF_PQ index at 500,000 rows, again when more than a tenth of the rows are not in it; the index keeps each 16 dimensions as one byte. The int8 switch is unchanged: it stores the int8 codes beside the float vector and does not shrink the table. Pinned at a lowered threshold by `fichero-server/tests/unit/db/test_vector_index_built_past_threshold.py` and at 501,000 rows (32-wide vectors) by `fichero-server/tests/perf/test_vector_index_when_large.py`.
- `search.adopt.keyword-now-meaning-when-ready` — **[PARTIAL]** (#4302, → #6794) adopt: keyword results
  are shown at once and the pages found by meaning join when the model has loaded (7.5 s after an idle
  spell on the M1), instead of the whole search waiting; and a search never unloads a running reader. Built: `SearchStore.performSearch` shows a fulltext response first and replaces it with the hybrid one (`fichero/fichero/Models/SearchStore.swift`; `SearchStoreTests.swift`). A search embeds its query under the same lease as an embed, and `release_idle_embedders` skips a leased model (`fichero-server/tests/unit/db/test_embedding_model_only_while_needed.py::test_a_search_query_embed_never_unloads_a_reader_that_holds_the_model`). Pinned in the app by `fichero/Tests/Unit/general/Models/SearchStoreTests.swift` (`keywordResultsShowBeforeHybrid`, `failedKeywordLegIsNotAFailure`). Not built: the system-embedder trial (`search.adopt.system-embedder-as-small-tier`).
- `search.index-build-failure-is-a-failed-job` **[GAP]** (#5315): when building a project's full-text index fails, the build shows as a failed job in Activity, with its reason and Retry, and the project's health shows the index as failed with the same Retry; a failure is never only written to the log. (Ruled 2026-10-04.)

### I. The search model (embeddings)

- `search.embedding.chosen-at-project-creation` — **[PARTIAL]** (#6249, APPROVED 2026-10-28 by the maintainer, who found the Search step offers no embedder choice; #6122 built the engine side, tested: `fichero-server/tests/unit/db/test_embedding_chosen_per_project_6122.py`) a project's embedding model is chosen **once, at the Search step of Set Up**, and kept for the project: the Search stage's page ("Make vectors for search", `source.onboard.search-stage-says-what-is-embedded`) carries the one "Search model" menu, bge-m3 preselected and the other model beside it (multilingual-e5-large), each with one line of what it is, read from the engine (`search.embedding.choices-come-from-the-engine`), and a line saying that changing it later means embedding every page again. The choice is written to the project when the stage is saved (`PUT /api/search/embedding`, the audited `search.set_embedding_model`, which refuses a project that already holds vectors: `search.embedding.change-is-a-re-embed-run`); the engine keeps it in the package (`embedding.json`) and every embed and search of that project uses it; `GET /api/search/embedding` says which model the project uses, the models it may choose, and how many vectors it holds (documents, entities and claims: all three are stamped with the model); the Start plan's Search step and the model download use the project's model, not the engine's. **Set Up's first screen (Your project) asks nothing about search**, and a project whose recipe has no Search step is never asked; the engine's default (`FICHERO_EMBED_MODEL`, else bge-m3) applies only to a project that embeds with no choice made (one made before this, or one whose Search step was added later without choosing). `POST /api/library` no longer needs `embedding_model` for the app's path; the field stays for the CLI and for an existing project (which keeps its own choice). *Built, uncompiled (2026-10-28):* the Your project step's menu is gone and `NewProjectStore` sends no `embedding_model`; the Search stage page carries `SetupSearchModelField` (`fichero/fichero/Views/Onboarding/InspectorProjectEmbedding.swift`): while the project holds no vectors a pick is saved at once (`EmbeddingChangeStore.choose`, `PUT /api/search/embedding`), after that the model is said with Change… (the re-embed run's sheet) (`fichero/Tests/Unit/general/Models/EmbeddingChangeStoreTests.swift` theSearchStepSavesThePick; `NewProjectStore` has no `embeddingModel` left to send). *Left:* the engine test that a project with no Search step carries no choice; a real run. **Ruling 2026-10-28** (updates the owner ruling of 2026-10-25, "embedder at creation"): still chosen once and kept, but at the Search step of setup, not on the first screen. Tests to write: a Swift test that the Your project step has no Search model control and the Search stage page has one, and an engine test that a new project with a Search step saved carries the saved model while one without a Search step carries no choice.
- `search.embedding.choices-come-from-the-engine` — **[PARTIAL]** (#6144) the search models a project may be made with, and the line saying what each is good for, are the engine's: `GET /api/search/embedding/models` lists every supported model, the recommended one first, with its short name and blurb, and needs no project (it answers before one exists), so the menu on Your project and the Change embedding model sheet read the same list; the app keeps a built-in list only as a fallback for an engine it cannot reach (`db.embeddings.embedding_model_choices`, `fichero-server/tests/unit/db/test_embedding_chosen_per_project_6122.py::test_the_models_route_lists_every_supported_model_with_its_blurb_before_any_project_exists`). Owed: the app reading it (Swift, in this change).
- `search.embedding.change-is-a-re-embed-run` — **[PARTIAL]** (#6122; owner ruling 2026-10-25; engine built and tested: `fichero-server/tests/unit/db/test_changing_the_embedding_model_is_a_re_embed_run_6122.py` and `test_vector_swap_is_crash_safe_6122.py`; the app's action is built 2026-10-25 (Swift, needs compile: builder): the Inspector's project section says which search model the project uses and how many vectors it holds, and 'Change embedding model…' opens a sheet that shows the plan (pages, time estimate, cost, and that search keeps the old vectors until it finishes) before 'Embed every page again' starts the run and says where its progress shows; `EmbeddingChangeStore`, `InspectorProjectEmbedding`, `fichero/Tests/Unit/general/Models/EmbeddingChangeStoreTests.swift`) changing a project's embedding model after it holds vectors is never a silent switch and never mixes vectors. `GET /api/search/embedding/change-plan?model=` says first what it would do: the pages, passages, entities and claims to embed again, a time estimate (said as an estimate), the cost (none: it runs on this Mac) and that search keeps the old vectors until the run finishes. `POST /api/search/embedding/change` with `confirm: true` (the audited action `search.change_embedding_model`) queues the one `reindex` job (its progress, pages embedded of all, shows in Activity), which is `Database.migrate_embedding_space(to_model=...)` (the `search.reindex` action's migration, #4962; the same model is still its in-place rebuild): the new vectors are built in a shadow folder (`vectors-next`) in the new space while search reads the old ones, then swapped in whole under the vector lock as one crash-safe step (`db/vector_swap.py`: a begun-swap marker, the live folder moved to `-old`, the shadow moved in, the project's choice written atomically, the marker removed, and only then `-old` deleted; a failure puts the old vectors and the old model back at once, and a library opened after a crash finishes or undoes the swap before anything reads it), so every open connection sees the new model (the choice is keyed on `embedding.json`'s time). A page whose new vector is already written is never embedded again: a run stopped part-way is carried on from its shadow, and the pages that arrived during the run are caught up after the swap. A run that fails leaves the old vectors and the old model as they were, and says why on its row. `PUT /api/search/embedding` still refuses a project that holds vectors and points to this run.
- `search.embedding-model-only-while-needed` — **[OK]** (→ #5283, ruled 2026-10-01) the
  embedding model (bge-m3, about 1.5 GB of the engine's 1.8 GB, measured 2026-09-30) is loaded
  when something needs it — an embed or a semantic search — and **released once nothing has
  used it for a while**, so a session that never embeds or searches never holds it. It is
  **not loaded at launch**: the post-ready prewarm no longer loads it (the workflow tool-stack
  warm-up stays). An embed that is running holds it; the release waits for it. The first
  semantic search after a release pays the load again (seconds), which the ruling accepts.
  Built as `db.embeddings.leased_embedder` (every embed leases the shared model; a Database
  keeps only which model) and `release_idle_embedders`, run by a daemon thread while a model is
  loaded (`FICHERO_EMBEDDER_IDLE_SECONDS`, default 600). Pinned by
  `fichero-server/tests/unit/db/test_embedding_model_only_while_needed.py` (released means
  collected; an embed in progress holds it; a Database keeps no reference),
  `tests/unit/api/test_warm_up_after_ready.py` (launch loads no model) and
  `tests/unit/api/test_prefetch.py::test_prefetch_loads_no_embedding_model`. Not yet measured on
  a running engine (the footprint after the idle spell).
  The idle spell is `FICHERO_EMBEDDER_IDLE_SECONDS` (600 by default); the embedder's own process ends with the release and its memory goes back with it, checked against the real model where it is installed (skipped where it is not): `fichero-server/tests/unit/db/test_idle_embedder_returns_its_memory_6129.py` (#6129).
- `search.embedding.never-beside-kraken` — **[OK]** the search model and Kraken are never loaded
  together: loading either frees the other first, and a search that would need to unload a running Kraken
  says the search model is busy instead (`fichero-server/src/fichero_server/llm/kraken_runtime.py`,
  `release_for_the_embedder`). Pinned:
  `fichero-server/tests/unit/llm/test_kraken_and_embedder_never_resident_together_perf1.py`. The model
  (about 1.5 GB loaded) runs in its own process and is released after ten idle minutes
  (`search.embedding-model-only-while-needed`). Measured: the first semantic search after a release took
  7.5 s on the M1, later ones 0.1 to 0.3 s on 18 pages.
- `search.embedding.once-per-settled-version` — **[OK]** (#8112; owner rulings 2026-12-18) a document is embedded once per settled version of its text, never once per page written or per step. A run's documents are embedded after the run's last step, or when the run stops without completing (fails, is cancelled or paused), on their final text only (`runner.local.embed-once-the-run-settles` owns when). A hand edit is embedded after the quiet window (`search.embedding.hand-edit-after-the-quiet-window`). An intermediate step's output is never embedded. This narrows `activity.run.stages-before-search-do-not-embed`, where a page Search has embedded embeds again at once when a later stage changes its text: now it waits for the run to settle. *Tests:* `fichero-server/tests/unit/execution/test_embed_once_the_run_settles_8112.py`, `test_a_multi_step_reading_run_over_n_documents_queues_n_embeds_after_its_last_step_and_none_during`, `test_a_twenty_page_run_queues_one_embed_per_document_after_it_ends_not_twenty`. Built: a workflow save passes its run id to `queue_embedding`; a live run collects each page once and `release_held_embeds` queues them when the run stops.
- `search.embedding.hand-edit-after-the-quiet-window` — **[OK]** (#5360, #8112) a person's edit to a document's text (a correction, a direct text edit) is embedded once the document has gone quiet: the quiet window is 5 seconds after the last edit (`page_text_cache.QUIET_SECONDS`), and each new edit pushes the embed later, so a run of edits makes one embed. Pinned by `fichero-server/tests/unit/jobs/test_reembed_waits_for_a_quiet_period_5360.py` (`activity.derived.coalesced`).
- `search.model-fetches-itself` — **[PARTIAL]** (#8458) the first need for the search model starts its download, once (single-flight), with progress in Activity. The "being fetched" message is shown only while a fetch runs. *Built:* the download start and the words. *Not built:* the app's "semantic results are pending" state while keyword search works. *Tests:* `fichero-server/tests/unit/db/test_search_model_fetches_itself_8458.py`.
- `search.embedding-failure-honesty` — **[PARTIAL]** (#4395) `embed()` returns its `EmbedOutcome`
  (truthy only when vectors were written) and every call site reads it: "no embeddable text" and
  "excluded" are skips; "no passages produced" is logged as a malfunction; "embedding failed" (the
  model cannot load) is an error in the import log, and a re-embed after a correction fails its
  job so Activity shows it. Pinned by `tests/unit/db/test_embed_outcome_contract.py` and the
  discarded-result seam. Not built: an import does not stop at the first infrastructure failure;
  it carries on and counts each document.
- `search.embedding.estimate-is-measured` — **[PARTIAL]** (#4302, → #6792) the time estimate for
  embedding a project assumes 6 passages a second for bge-m3. Measured on the M1 at the engine's
  background priority: 0.6 to 1.6 a second (18 Greek passages in 29 s, 6 Spanish in 6 s). The figure should be the machine's own measured rate
  (kept from its last run), said as an estimate. Test to write: test_embed_estimate_uses_measured_rate.py
  in `fichero-server/tests/unit/db/`. *Built:* `embedding_change_plan` uses the rate this machine measured at its last bulk embedding call (8 or more passages, kept per model in `embed_rate.json` in the package); before any run it uses 1 passage a second (e5-large has no measurement of its own and takes the same figure). Pinned by `fichero-server/tests/unit/search/test_embed_estimate_is_measured.py`.
- `search.adopt.index-when-idle` — **[PARTIAL]** (#5820) already the design: a page is embedded after
  it is read, a changed page after a quiet spell, at background priority
  (`fichero-server/tests/unit/jobs/test_reembed_waits_for_a_quiet_period_5360.py`). Adopt the rest: bulk
  embedding goes faster when the Mac is idle and on power, and waits on battery.
- `search.adopt.system-embedder-as-small-tier` — **[GAP]** (#4302, → #6794) to try, not yet to build:
  the system's own sentence-embedding model as a second, small choice of search model for iPad, iPhone
  and 8 GB Macs. It costs no memory of the app's and no download, and it could stay loaded beside
  Kraken. Against it: it is weaker on old spelling and has one model per script family, where bge-m3
  has one space for every script. A measurement on the multilingual test pages decides.

### J. Reading tools, and what waits

- `search.corpus-linguistics-tools` — **[GAP]** (#1812) no KWIC concordance, collocation,
  frequency/n-gram, or keyness tooling exists; a large, standalone feature request, not started.
- `search.vector-space-visualization` — **[GAP]** (#878, #4604) no 2D/3D embedding-space view
  mode exists; #4604 itself calls this a "needs a feasibility spike" item, not a committed
  build — recorded as GAP, not urgent.
- `search.reader-graph-view-restored` — **[GAP, unverified]** (#4604's own "RESTORE" line) a
  reader graph view with subject-verb-object statements laid out is described as "hidden in
  some reorg" by the issue itself, filed separately — not independently checked this pass
  whether it has since resurfaced.
- `search.residue-issues-stay-open` — **[PARTIAL]** (#4604, #4236, #4118, #4119, #4114) each is cited by its own entry above; none closes until a real archive search (a regional archive) is seen in the app. Test: `fichero-server/tests/unit/api/test_routes_search.py`.

### K. Narrowing a search: tags, marks, kind, language, date, attributes (added 2026-11-28)

What the engine narrows by today: a folder and everything under it, the written-date range, and the exact document or
file type, all three before the candidate cut; the day of import, after it. It reads no tag, star, flag, language or
attribute, and the app sends only the folder. A document does carry a star and a flag
(`fichero-server/src/fichero_server/models/__init__.py:508`). The words below assume question 4's answer (a).

- `search.filter.tokens-are-one-grammar` — **[GAP]** (#4604, #4374; app and engine; question 4) a narrowing is typed, or picked from the field's menu, as a word and a value, and shows in the field as a token with a remove button: `kind:`, `tag:`, `lang:`, `date:`, `starred`, `flagged`, `has:names`, `has:statements`, and any attribute by its name. The same words mean the same thing in the search field, in a pane's Filter field and in a saved search, and Ask's "Searched: …" is written in them. Test to write: test_filter_tokens_one_grammar.py in `fichero-server/tests/unit/search/`, and FilterTokenGrammarTests.swift in `fichero/Tests/Unit/general/Views/Library/`.
- `search.filter.by-tag-star-and-flag` — **[GAP]** (#4604; engine) a search keeps only pages that carry a tag (any of several, or all of them), a star or a flag, and the three are given to both indexes before the candidate cut, as the folder is. Today no such key is read (`fichero-server/src/fichero_server/db/__init__.py:7282`), and the only tag narrowing in the app is a click on a row's tag, which types the tag's letters into the Items filter. Test to write: test_search_narrows_by_tag_star_and_flag.py in `fichero-server/tests/unit/search/`. **Not built 2026-12-24:** the source-model commits (#5395, #8185) add the `PackedWord` table to `Database._all_schema_models` and tidy `_filtered`; no search key is read there. The cited `db/__init__.py:7282` is now inside the KG evidence leg, not a tag narrowing. **Not built 2026-12-24 (#8583):** the folder-descendants read in `db/__init__.py` now runs under the library lock; this bullet is unchanged. **Not built (#8310):** the open's seed of the built-in document prototypes (`_seed_builtin_document_prototypes` in `db/__init__.py`) now reads only the seeded and shipped keys and saves the changed rows in one batch; this bullet is unchanged.
- `search.filter.by-kind-and-language` — **[GAP]** (#4604; engine) a search keeps only one kind of thing (page, document, image, note; names; statements) or one language or script of the page's reading. Today the type filter is an exact match on one stored value, and no language is read. Test to write: test_search_narrows_by_kind_and_language.py in `fichero-server/tests/unit/search/`.
- `search.filter.by-written-date` — **[GAP]** (#3309, #3322; app) a date token narrows a search to pages whose written date overlaps it (`date:1935`, `date:1935-03`, `date:1930..1940`, `date:..1940`); the header says how many pages in scope have no date and offers them apart. The engine half exists (`search.graph.date-range`); the app sends a date only through Ask. Test to write: SearchDateTokenTests.swift in `fichero/Tests/Unit/general/Views/Library/`.
- `search.filter.by-attribute` — **[GAP]** (#4604; engine) any attribute a catalogue row holds narrows a search: `notary:"Juan de A."` (equals, accents and case set aside), `folio:>100` (compares, where the attribute is a number or a date), `has:shelfmark`, `no:shelfmark`. An attribute inherited from the folder counts. Test to write: test_search_narrows_by_attribute.py in `fichero-server/tests/unit/search/`.
- `search.filter.unknown-key-is-refused` — **[BROKEN]** (#4604; engine) a filter key the engine does not know, or a date it cannot read, is a 400 that names it. Today the request's filters are an untyped map: an unknown key is dropped without a word and a bad date is swallowed (`fichero-server/src/fichero_server/api/routes/search/core.py:882`), so a caller that asks for less gets everything and is not told. Test to write: test_unknown_filter_key_is_refused.py in `fichero-server/tests/unit/search/`.
- `search.filter.combined-and-removable` — **[GAP]** (#4604; app) several narrowings hold together (different words: all must hold; the same word twice: either), each is one token removed with one click or Delete, the count in the header is the count with them on, and Clear removes them all and keeps the words. Test to write: SearchFilterTokensTests.swift in `fichero/Tests/Unit/general/Views/Library/`.

### L. A pane's own filter (added 2026-11-28; question 1, option A)

The bar and the field are `panes.chrome.one-filter-pattern`, `panes.bar.one-filter-and-options-component` and
`panes.bar.filter-field-like-xcode` in `ui/panes-workspaces.md`; the sidebar's are in `ui/sidebar-crud.md`. These lines
add what those do not say.

- `search.pane-filter.narrows-its-own-pane` — **[PARTIAL]** (#4374; app) a pane's Filter narrows only the rows of that pane, at once, with no ranking and no call to the engine's search; the search field alone searches and ranks. Built: true of the sidebar, Items, Segments, Activity and the Inspector's Notes. Left: the Reader's field finds and steps, and narrows nothing; test to write: PaneFilterNarrowsItsOwnPaneTests.swift in `fichero/Tests/Unit/general/Views/Components/`.
- `search.pane-filter.matches-what-the-row-shows` — **[GAP]** (#4374; app; question 6) typing in a list's Filter matches what its rows show: the name, the tags and the attributes on show. Today the Items filter also reads the first 4,000 characters of each page's text and its status (`fichero/fichero/Views/Library/LibraryView+FilterAndBatch.swift:144`), so a row can match on a word it does not show and a word further down the page is missed. Test to write: a case in LibraryFilterSearchKeyTests.swift in `fichero/Tests/Unit/general/Views/Library/`.
- `search.pane-filter.shows-it-is-filtered` — **[GAP]** (#7102; app) a pane whose filter holds text or a checked narrowing shows it: the field's glyph is filled and tinted and the bar reads "N of M"; with nothing left the pane says "No Matches" and offers Clear Filter. Today only the Segments bar has the tint and the count (`fichero/fichero/Views/Segments/SegmentsFilterBar.swift:16`), and only Items has the empty state. Test to write: PaneFilterFieldTests.swift in `fichero/Tests/Unit/general/Views/Components/`. *Built note (#8334):* the Segments bar's Filter is the last control, after the pin (`fichero/fichero/Views/Segments/SegmentsFilterBar.swift`).
- `search.pane-filter.kept-per-pane` — **[GAP]** (#5280; app) a pane's filter text and its checked narrowings are that pane's own, kept for the window across a relaunch, never shared by two panes of one kind. Today the sidebar's and the Items' text is lost on relaunch (`fichero/fichero/Views/Sidebar/SidebarView.swift:78`, `fichero/fichero/Views/Library/LibraryView.swift:113`); Activity's is kept per pane. Test to write: PaneFilterStateTests.swift in `fichero/Tests/Unit/general/Views/Components/`.
- `search.pane-filter.stays-when-the-selection-changes` — **[PARTIAL]** (#4374; app) the Items filter narrows the folder the sidebar has selected, and its text stays when another folder is chosen; the Reader's find text stays across the pages of one document and clears on another document. Built: the Items text stays. Left: nothing pins it, and the Reader's rule; test to write: a case in PaneFilterStateTests.swift.
- `search.pane-filter.sends-its-text-to-search` — **[GAP]** (#4374; app) a list's Filter menu ends with "Search This Folder for '…'" while there is text; choosing it puts the text in the search field with the pane's folder as the scope and runs it. Test to write: PaneFilterSendsToSearchTests.swift in `fichero/Tests/Unit/general/Views/Library/`.

### M. What is typed: prefixes, quotes, minus (added 2026-11-28)

- `search.syntax.prefix-is-a-whole-word` — **[BROKEN]** (#4604; engine) a prefix counts only as a whole word at the start of a term, in any case, and a minus before a quoted phrase excludes the phrase. Run through the parser 2026-11-28: `candidate:1848` is read as `dates:1848` with the stray word "candi", `update:x` as `dates:x`; `PEOPLE:x` is plain words; `-"c d" e` requires "c d" where it should exclude it (`fichero-server/src/fichero_server/search/query_parser.py:123`). Test to write: four cases in `fichero-server/tests/unit/search/test_search_query_parser.py`, whose unknown-prefix case today passes on an `or`.
- `search.syntax.every-scope-keeps-its-kind` — **[GAP]** (#6788; engine) what `search.graph.scope-keeps-its-kind` says of `entities:` holds for every scope word: `claims:` returns statements only, and a name scope returns only pages where that name is written. Each has a test that runs without the search model installed. Test to write: test_each_scope_word_keeps_its_kind.py in `fichero-server/tests/unit/search/`.
- `search.syntax.the-field-says-what-it-understood` — **[GAP]** (#4604; app) under the field a search with a prefix, a quoted phrase or a minus says how it was read ("Person: Juan de A. · words: contract"), and a prefix the engine does not know is said to have been searched as plain words. The field's menu has Search Help, which lists the words. Test to write: SearchUnderstoodLineTests.swift in `fichero/Tests/Unit/general/Views/Shell/`.

### N. Scope, exclusion and permission hold in every leg (added 2026-11-28)

- `search.scope.every-leg-obeys-it` — **[BROKEN]** (#6781; engine) the folder, date and type of a search, and its offset, hold for every page it returns, by whichever way the page was found. Today they reach the two indexes only: the pages added by a name in an extraction artifact, by the graph, by an artifact and by an interpretation are added unchecked (`fichero-server/src/fichero_server/api/routes/search/core.py:1196`, `fichero-server/src/fichero_server/api/routes/search/core.py:1263`). Test to write: test_scoped_search_legs_stay_in_scope.py in `fichero-server/tests/unit/search/`, which also gives a page's and a document's id as the scope.
- `search.excluded.no-leg-returns-it` — **[BROKEN]** (#4580, #1791; engine; question 9) a page excluded from search is returned by no search and holds no vectors. Today the two indexes and the text scan leave it out, pinned at the database (`fichero-server/tests/unit/api/test_routes_documents.py`, `test_search_excluded_document_never_returns_and_never_embeds`); the name, graph, artifact and interpretation legs, the recent list of an empty query and `GET /api/kg/search` do not check; setting the switch leaves the page's vectors in place (`fichero-server/src/fichero_server/api/routes/document/documents.py:3347`); and Exclude from Processing does not touch search. Test to write: test_excluded_page_is_in_no_leg.py in `fichero-server/tests/unit/search/`. **Built:** (#8609) unrelated to this bullet: `documents.py` also carries `GET /api/documents/missing-originals`, which now always answers its object. *Note (#9374):* `documents.py` now takes `attach_to` on `import.upload_file` and includes the attach-file router; no search route changed. *Note (#9433 step 2.6):* `documents.py` gives `document.update` an `expected_version` and a `current_version` hook; no search route changed. Built note (#8460): `fichero-server/src/fichero_server/api/routes/document/documents.py` gained the language and script on create; this behaviour is unchanged.
- `search.acl.every-search-route-filters` — **[BROKEN]** (#4604, to get its own issue; engine) every route that returns pages drops the ones the asker may not read. Today `POST /api/search` does (`fichero-server/tests/unit/api/test_routes_search.py`, `test_search_filters_denied_results_in_multiuser`); `POST /api/search/stream` returns its rows with no such check and without parsing the query (`fichero-server/src/fichero_server/api/routes/search/core.py:1569`), and `GET /api/documents/{id}/related` has none in its handler. The app calls neither stream route; the generated MCP and CLI tools reach it. Test to write: test_every_search_route_filters_denied_pages.py in `fichero-server/tests/unit/security/`.
- `search.scope.a-new-folder-reruns-or-ends-it` — **[GAP]** (#4604; app; question 7) choosing another sidebar row while results show runs the search again there when the scope is This Folder, and ends the search and shows the row for a wider scope; Back returns to the results. Today the results stay and the sidebar shows the other row selected. Test to write: SearchAndSidebarSelectionTests.swift in `fichero/Tests/Unit/general/Views/Shell/`.
- `search.scope.everywhere-only-when-it-is` — **[GAP]** (#4110; app; question 8) Everywhere is in the scope menu only when a search across projects exists. Today it is offered and is This Project. Test to write: a case in SearchScopeTests.swift in `fichero/Tests/Unit/general/Views/Library/`.
- `search.settings.default-scope` — **[OK]** (#4108; app) Settings, General, "When performing a search" chooses the scope a new search starts in: the project, or the folder being browsed when there is one. Test: `fichero/Tests/Unit/general/Views/Library/SearchScopeTests.swift` (`defaultScope`).
- `search.all-libraries.rows-say-their-library` — **[GAP]** (#4110; engine and app) a search across projects puts each project's scores on one scale before merging (a plain merge favours the smallest project), checks permission in each project, and each row names its project and opens there. From `docs/contributor_manual/design/carried-from-working-notes.md` and `agent-work/design/search-fabel-review.md@772a64cbb2^`. Test to write: a case in test_all_libraries_fanout.py in `fichero-server/tests/unit/search/`.

### O. Results: every view, order, keys, nothing found, a failure (added 2026-11-28)

- `search.results.hit-facts-in-every-view` — **[GAP]** (#4604; app) how a row was found and its matching passage show in every view of the results: List (built: reason chips, snippet with the words lit), Table (a Match column), Icons (the chip under the name), Columns (in the preview column). Today Icons shows a figure only and Table and Columns show nothing. Test to write: SearchHitFactsInEveryViewTests.swift in `fichero/Tests/Unit/general/Views/Library/`.
- `search.results.a-meaning-only-row-says-so` — **[GAP]** (#4119; app; question 5) a row found by meaning alone carries a "Related" chip and its closest passage as the snippet with no word lit, sits in the Related band of `search.adopt.two-bands`, and shows no figure. Today it has no chip and its figure is the raw cosine (`fichero/fichero/Views/Library/LibraryViewComponents.swift:259`). Test to write: a case in SearchRowHitsTests.swift in `fichero/Tests/Unit/general/Models/`.
- `search.results.sort-is-the-whole-result` — **[BROKEN]** (#3309; engine and app) sorting results by date, written date, name or size orders the whole result, and the next page continues that order. Today the engine sorts and then re-orders by name match and score, so the asked order holds only between equal scores (`fichero-server/src/fichero_server/api/routes/search/core.py:1322`; its one test seeds identical text), and the app sorts only the rows it has loaded (`fichero/fichero/Views/Library/LibraryView+FilterAndBatch.swift:176`). Test to write: test_search_sort_orders_the_whole_result.py in `fichero-server/tests/unit/search/`.
- `search.results.grouped-by-document` — **[GAP]** (#4604; app) results can be grouped by document (the pages of one document under it, with a count) or by folder, from the Sort menu's Group By; names and statements as their own groups are `kg.render.search-results-group-by-kind`. Test to write: SearchResultGroupingTests.swift in `fichero/Tests/Unit/general/Views/Library/`.
- `search.results.arrow-keys-from-the-field` — **[GAP]** (#3689; app) with the search field focused, ↓ moves to the first result and ↑ from the first result returns to the field; Return opens the selected row, Space shows it in Quick Look, ← and → step through the results (built). Test to write: a case in SearchKeyboardTests.swift in `fichero/Tests/Unit/general/Views/Shell/`.
- `search.results.empty-says-what-next` — **[PARTIAL]** (#4604; app) a search that finds nothing says what was searched and where ("No results for 'x' in This Folder"), offers the next wider scope as a button, and offers the engine's spelling suggestions as buttons. Built: "No Results" and "No Matching Documents". Left: the wider scope; the suggestions, which the engine returns and the app decodes and never shows (`fichero/fichero/Models/SearchResponse.swift:17`); and the text "see the groups above", which names groups the bar no longer has (`fichero/fichero/Views/Library/LibraryEmptyReason.swift:87`). Test to write: SearchEmptyStateTests.swift in `fichero/Tests/Unit/general/Views/Library/`.
- `search.failure.is-never-an-empty-list` — **[OK]** (#4109; engine) a search that fails is a 500 with its reason, and a failed recent list likewise; neither is a 200 with no rows. Test: `fichero-server/tests/unit/api/test_routes_search.py` (`test_failed_search_returns_500_not_empty_200`, `test_failed_recent_browse_returns_500_not_empty_200`).
- `search.failure.a-failed-leg-is-named` — **[BROKEN]** (#5315; engine) when one leg of a search fails and the others answer, the response names the leg and why, and the header says it ("Meaning search did not run: the search model is busy"). Today a failed meaning leg only changes the reported type (pinned: `fichero-server/tests/unit/test_search_without_embeddings.py`); a failed word leg, artifact leg, interpretation leg or enrichment is a line in the log and nothing in the response; and vectors made by another model raise an error no route catches. Test to write: test_a_failed_leg_is_named_in_the_response.py in `fichero-server/tests/unit/search/`.
- `search.failure.in-words-with-try-again` — **[PARTIAL]** (#4604; app) a failed search shows its reason in words in the results pane, with Try Again. Built: a red "Search failed" label in the results bar, the reason in its tooltip only (`fichero/fichero/Views/Shell/ContentView/ContentView+SearchResultsBar.swift:170`). Test to write: SearchFailureStateTests.swift in `fichero/Tests/Unit/general/Views/Shell/`.

### P. Names and statements: from a hit to its sources (added 2026-11-28)

The graph's own search lines are section D and `kg.search.one-field`, `kg.search.filters-are-the-lens` and
`kg.search.what-connects-two-names` in `kg/kg-confidence-and-provenance.md`; the rows are
`kg.render.search-results-group-by-kind` in `kg/kg-rendering.md`.

- `search.kg.a-hit-lists-every-source` — **[GAP]** (#6770; app and engine) a name found by a search opens its card with every page it is written on, each row opening the page at that mention's segment; a statement opens its page with its passage lit. Today opening a name from the Entities table shows its first source document only, and a hit of `GET /api/kg/search` carries a document or a name id and no page or segment (`fichero-server/src/fichero_server/api/routes/kg/search.py:51`). Test to write: test_kg_hit_carries_its_pages_and_segments.py in `fichero-server/tests/unit/api/`.
- `search.kg.a-name-narrows-the-items` — **[PARTIAL]** (#1789; app) from a name anywhere, Find in Project lists the pages where it is written. Built: it runs the search field with the name's scope word (`person:"Juan de A."`), and "Save Mentions as Smart Search" keeps it (`fichero/fichero/Views/Inspector/Knowledge/Entities/DocumentInspectorEntitiesTab+Menus.swift:89`). Left: the name as a token that narrows the Items list or a running search without replacing it; test to write: EntityAsFilterTokenTests.swift in `fichero/Tests/Unit/general/Views/Library/`.

### Q. Saved searches as live folders, and the same search through MCP and the CLI (added 2026-11-28)

- `search.saved.every-change-is-audited` — **[BROKEN]** (#4114; engine) saving, renaming, deleting, duplicating and reordering a saved search each write an audit row and can be undone. Today the five actions exist, but only the save route calls the registry; the update, delete, duplicate and reorder routes call the code directly and write no row (`fichero-server/src/fichero_server/api/routes/search/core.py:2014`). Test to write: a case for each route in `fichero-server/tests/unit/api/test_routes_savedsearch_actions.py`.
- `search.saved.sits-where-it-is-filed` — **[PARTIAL]** (#4114; app; question 3) a saved search is a row in its project's list, filed in any folder, with a smart-folder icon of its own. Built: the row, and moving it into a folder. Left: nothing pins the move, and the icon; test to write: a case in `fichero/Tests/Unit/general/Models/SidebarSearchTypesTests.swift`.
- `search.saved.is-a-live-folder` — **[GAP]** (#4114; app and engine) a saved search's row shows how many pages it finds now; opening it shows them with a header that states its words, scope and narrowings, and Edit Search puts them back in the field; the engine refuses to save a search type or a sort it does not know. Test to write: test_saved_search_count_and_validation.py in `fichero-server/tests/unit/api/`.
- `search.doors.cli-says-what-the-route-says` — **[BROKEN]** (#2571; CLI) `fichero search` narrows by what its flags say and uses the route's defaults. Today `--in-doc` sends a key the engine does not read, so it narrows nothing (`fichero-cli/src/fichero_cli/__main__.py:2112`); the floor it sends is 0.3 where the route's and the app's is 0.55 (`fichero-cli/src/fichero_cli/client.py:1921`); and it has no flag for offset, sort, date, type, fuzzy or Ask. Test to write: test_cli_search_flags_reach_the_route.py in `fichero-cli/tests/`. Built note (#8356): `fichero-cli/src/fichero_cli/__main__.py` changed only to keep its size baseline; no search flag changed. Built: (#8442) `fichero-cli/src/fichero_cli/__main__.py` also gains `docs list` and `docs update` options; `fichero search` is unchanged. Built note (#8300): `fichero-cli/src/fichero_cli/__main__.py` also gains `evaluation stress-fetch`; `fichero search` is unchanged. Built: (#8505) `fichero-cli/src/fichero_cli/client.py` also words a timed-out POST (it may have been accepted); `fichero search` and its floor are unchanged. Built note (#8472): `__main__.py` now also wraps `recipes allow-cloud` and `recipes start-project`; the search flags above are unchanged. *Built* (#8322, no change to the search flags): the CLI's client attaches to a named app's engine socket by `FICHERO_APP_BUNDLE_ID` (`fichero-cli/src/fichero_cli/client.py`, `_app_bundle_id`). Built note (#8405): `fichero-cli/src/fichero_cli/__main__.py` also moves the `annotations` verbs into `commands/annotations.py`; `fichero search` is unchanged. Built note (#8460): `fichero-cli/src/fichero_cli/__main__.py` gained `--language` and `--script` on `docs update` and `docs create`; this behaviour is unchanged.
- `search.doors.the-agents-search-is-the-same-search` — **[GAP]** (#2571; engine) the audited `search.query` action a chat or an agent calls takes the same request as `POST /api/search` and reads the same prefixes. Today it offers the folder alone as a narrowing and does not parse the query (`fichero-server/src/fichero_server/api/routes/search/core.py:2764`). Test to write: test_search_query_action_matches_the_route.py in `fichero-server/tests/unit/api/`.
- `search.doors.same-result-through-every-door` — **[PARTIAL]** (#2571; engine, MCP, CLI) one query with one scope returns the same pages in the same order through the route, the action, the MCP tool `fichero_search` and `fichero search`. Built: the generated MCP tool and the generated CLI command carry every field of the request (`fichero-mcp/tests/test_mcp_generated.py`). Left: nothing compares the four doors' answers; test to write: test_search_same_through_every_door.py in `fichero-server/tests/integration/`.
- `search.doors.routes-nobody-calls-are-wired-or-gone` — **[GAP]** (#2571; engine and app; question 10) no search route and no search code stands without a caller. Today: `/api/search/stream`; the four `/api/search/explain` routes, whose word leg reads every document itself and so can disagree with the search it explains (`fichero-server/src/fichero_server/api/routes/search/explain.py:475`); the two semantic graph routes; and in the app `EntityService.searchKnowledgeGraph`, `EntityDigestView`, `conditionalSearchable`, `setSearchFieldVisible`, `LibraryFilterToggleModel` and the reader-find query that is only ever set to empty. Test to write: test_search_routes_have_a_caller.py in `fichero-server/tests/unit/api/`. Built note (#7225): `search/explain.py` loads its imports on first use, not at app import; no route changes.

### R. Three open speed issues with no line (added 2026-11-28)

- `search.scale.pages-without-vectors-are-indexed` — **[GAP]** (#6897; engine) a word search over pages that have no vectors yet uses an index. Measured in the issue: 6.0 s at 5,000 such pages and 62.5 s at 50,000, since each is read and scanned. Test to write: a case in test_search_workload_perf.py in `fichero-server/tests/perf/`.
- `search.scale.one-read-per-result-page` — **[GAP]** (#6898; engine) a search reads the database once for its page of results, not two or three times for each candidate. Test to write: a case that counts the reads, in test_search_reads_only_the_rows_it_needs.py in `fichero-server/tests/unit/search/`.
- `search.field.typing-redraws-the-field-only` — **[GAP]** (#6914; app) a key typed in the search field redraws the field, not the window's root view; today the text is state of the root view. Test to write: ToolbarSearchTextIsNotRootStateTests.swift in `fichero/Tests/Unit/general/Views/Shell/`.

### S. Search mode: the scope, the view it keeps, smart folders in the Inspector, hits in every view (added 2026-12-03, #7206)

The owner's direction of 2026-12-03 (#7206), read against the code the same day. The kinds of search (Ask, Keyword,
segment, graph, metadata) are out of scope here; their spec is filed separately, and the lines below name a kind only as
a field a smart folder keeps. The field's placement beside the Inspector toggle, so it shows with the Inspector closed,
is `search.always-visible` (#6729, Step 2.1); closing the Inspector during a search crashing is #7202.

**What is settled, with what the spec decides where the direction leaves it open:**

- **Scope.** The menu offers four: This Project (the default), This Folder, This Selection, All Projects. This Page and
  This Document are This Selection when one page or one document is selected, and the field names it so ("Search this
  page"). All Projects is shown only when a search across projects exists (question 8, `search.all-libraries-fanout`).
  A scope chosen stays for the window until the person chooses another. This Folder and This Selection follow the
  sidebar: choosing another folder or other rows there runs the search again on them (question 7, answered). Selecting
  rows among the results never changes the scope: those rows are the results.
- **Search mode.** Submitting a search enters search mode, as clicking a folder enters that folder's view. Search mode
  keeps its own view, one per window, beside the window's one folder view (the owner's rule of 2026-08-09, one view mode
  per window, stands for folders): List the first time, and whatever the person last chose in search mode after that,
  kept with the window across relaunch. The Items list shows in search mode even when it was hidden. Leaving search mode
  (Escape, the field's ⓧ, an emptied field, clicking the folder that was showing, choosing a folder with This Project or
  All Projects) returns to the folder as it was: the same folder selected, its view, the Items list shown or hidden as
  it was, the same rows selected.
- **Smart folders.** Save as Smart Folder, in the field's menu and the results header's menu, saves the words, the
  scope, the kind and the narrowings as a smart folder at the top of the project's list, its name ready to type. A saved
  This Folder or This Selection keeps the rows it had; it does not follow the sidebar. Selecting a smart folder runs it
  in search mode and shows its search in the Inspector; an edit there shows its results at once and is kept only by
  Save.
- **Hits.** Opening a result marks the segments that matched on the Source page, in the Reader, in the Inspector and in
  the segments view; Find Next (⌘G) and Find Previous (⇧⌘G) step through them; ending the search clears every mark.
  ⌘G is Find Next by the ruling in `menus.edit.segments-submenu` (`ui/menus-and-commands.md`), which moves Make Region
  from Lines to ⌥⌘G.

- `search.scope.default-is-the-project-and-a-choice-stays` — **[PARTIAL]** (#7206; app) a search starts in This Project, and a scope the person chooses from the menu stays for the window's next searches until they choose another. Built: This Project is the default (`fichero/fichero/Views/Library/Search/SearchScopeTargets.swift:36`). Not built: the Settings key `search.defaultScopeIsFolder` makes This Folder the default instead (`fichero/fichero/Views/Shell/ContentView/ContentView+SearchResults.swift:70`), and each submission sets the scope back to that default, so a choice lasts one search (`fichero/fichero/Views/Shell/ContentView/Actions/ContentView+ActionsImport.swift:79`). The key goes; the menu is the choice. Test to write: SearchScopeChoiceStaysTests.swift in `fichero/Tests/Unit/general/Views/Library/`.
- `search.scope.four-choices` — **[PARTIAL]** (#7206; app) the scope menu offers This Project, This Folder, This Selection and All Projects. This Selection searches the rows selected in the sidebar or the Items list, and is named for what it holds: "Search this page" for one page, "Search this document" for one document, "Search 3 items" for several. All Projects follows `search.scope.everywhere-only-when-it-is`. Built: Project, Folder, Page and Document, and Everywhere sending This Project's call (`fichero/fichero/Views/Library/Search/SearchScope.swift:6`). Not built: a selection of several rows as a scope, and Page and Document folded into it. Test to write: SearchScopeSelectionTests.swift in `fichero/Tests/Unit/general/Views/Library/`.
- `search.scope.follows-the-selection` — **[GAP]** (#7206; app) This Folder and This Selection are read from the sidebar when the search runs and again each time the sidebar's selection changes in search mode, which runs the search again on the new rows; the field's placeholder follows the selection before a search too. Rows selected among the results are not the scope. Today the folder, page and document are captured once at submit (`fichero/fichero/Views/Shell/ContentView/Actions/ContentView+ActionsImport.swift:51`). The folder half is `search.scope.a-new-folder-reruns-or-ends-it`. Test to write: SearchScopeFollowsSelectionTests.swift in `fichero/Tests/Unit/general/Views/Shell/`.
- `search.scope.the-field-names-it` — **[PARTIAL]** (#7206; app) the field shows the scope it will search while it is empty and while it holds words: empty, as its placeholder; with words, as a scope label at the field's leading edge ("This Folder: Letters") that opens the scope menu. Built: the placeholder (`fichero/fichero/Views/Library/Search/ToolbarSearchField.swift:53`). Not built: the label, so the scope is hidden once a word is typed. Test to write: SearchFieldNamesItsScopeTests.swift in `fichero/Tests/Unit/general/Views/Library/`.
- `search.mode.items-list-always-shows` — **[GAP]** (#7206; app) entering search mode shows the Items list when it was hidden, and leaving puts it back as it was. Today a search does not call `setLibraryPaneVisible` (`fichero/fichero/Views/Shell/ContentView/Actions/ContentView+ActionsUI.swift:144`), so with the Items list hidden the results are not on screen. Test to write: SearchModeShowsItemsTests.swift in `fichero/Tests/Unit/general/Views/Shell/`.
- `search.mode.keeps-its-own-view` — **[GAP]** (#7206; app) search mode has one view per window, kept with the window (scene storage) and apart from the window's folder view: List the first time, with each row's matching text (`search.results.hit-facts-in-every-view`); Table, Icons, Columns, Timeline or any other view the person picks in search mode is the view the next search opens in, and the folder view is unchanged by it. Today a search shows the results in whichever view the folder had (`viewDisplayMode` is not touched by `runToolbarSearch`), and the per-folder view code in `fichero/fichero/Views/Shell/ContentView/ContentView+Persistence.swift:203` (`displayMode(for:)`, `saveDisplayMode`, `forgetDisplayMode`, the `folderViewDisplayModes` scene key) has no caller and goes in the same step. Test to write: SearchModeViewTests.swift in `fichero/Tests/Unit/general/Views/Shell/`.
- `search.mode.breadcrumb-says-search-scope-and-query` — **[PARTIAL]** (#7206; app) in search mode the toolbar's breadcrumb reads Search, then the scope, then the words ("Search › This Folder: Letters › “juan de”"), in place of the folder's path. Built: the results header names the count, the words and the scope (`fichero/fichero/Views/Shell/ContentView/ContentView+SearchResultsBar.swift:199`). Not built: the breadcrumb, which shows the library's name and the selection only (`fichero/fichero/Views/Shell/ContentView/ContentView+Toolbar.swift:367`). Test to write: SearchModeBreadcrumbTests.swift in `fichero/Tests/Unit/general/Views/Shell/`. *Built note (#8343):* the toolbar moves Activity beside the engine status button (`fichero/fichero/Views/Shell/ContentView/ContentView+Toolbar.swift`); the test is `fichero/Tests/Unit/general/Views/Shell/ToolbarGroupingTests.swift`.
- `search.mode.leaving-restores-the-folder-view` — **[GAP]** (#7206; app) leaving search mode returns to the folder as it was before the search: the same sidebar row selected, its view, the Items list shown or hidden, the same rows selected. Today a search clears the sidebar's selection and the selected rows (`fichero/fichero/Views/Shell/ContentView/Actions/ContentView+ActionsImport.swift:82`) and ending it restores neither (`fichero/fichero/Views/Shell/ContentView/ContentView+SearchResults.swift:396`). Test to write: SearchModeLeaveRestoresTests.swift in `fichero/Tests/Unit/general/Views/Shell/`.
- `search.saved.one-action-saves-a-smart-folder` — **[PARTIAL]** (#7206, #4114; app) Save as Smart Folder, in the field's menu and the results header's menu, saves the search with its words, scope, kind and narrowings (`search.saved.keeps-scope-and-filters`) as a smart folder at the top of the project's list, selected, its name in an edit field with the words as the first name. Built: Save Search in both menus saves a row (`fichero/fichero/Views/Library/Search/SearchFieldOptionsMenu.swift:94`, `fichero/fichero/Views/Library/Search/ToolbarSearchField.swift:118`). Not built: the name, the row selected for naming, and the words "Save as Smart Folder". Test to write: SaveAsSmartFolderTests.swift in `fichero/Tests/Unit/general/Views/Shell/`.
- `search.saved.edited-in-the-inspector` — **[GAP]** (#7206, #4114; app) selecting a smart folder runs its search in search mode and shows a Smart Folder section in the Inspector: its name, its words, its scope (naming the folder or the rows a saved This Folder or This Selection holds), its kind and its narrowings as tokens. An edit there runs the search again at once; Save keeps it, as an audited, undoable change (`search.saved.every-change-is-audited`), Revert puts back what was saved, and leaving the smart folder with an edit not saved asks which. Today no Inspector view reads a saved search (no `SavedSearch` under `fichero/fichero/Views/Inspector/` but the entity menu's Save Mentions), and a click runs it as This Project with Ask on (`search.saved.keeps-scope-and-filters`). Test to write: SmartFolderInspectorTests.swift in `fichero/Tests/Unit/general/Views/Inspector/`.
- `search.hits.name-their-segments` — **[PARTIAL]** (#7206, #7203; engine) every text hit names the segments it matched, as a typed `segment_ids` field on each of its excerpts in the contract: transcript, reading and claim hits alike. Built: one `segment_ids` list on each hit (`SearchResult.segment_ids`, filled by `_attach_segment_ids` in `fichero-server/src/fichero_server/api/routes/search/core.py`), holding the page's segments whose live reading holds a match term (accent- and case-blind), in reading order; an entity-scope hit keeps the segments its mentions sit on; a page with no readings gets an empty list. Not built: the field on each excerpt, and transcript and claim hits (the tests cover a reading hit and a page with no readings only). Test: test_text_hit_names_its_segments.py in `fichero-server/tests/unit/search/`.
- `search.hits.source-page-marks-the-segments` — **[PARTIAL]** (#7206, #7203; app) opening a result marks each matched segment's box on the Source page in a search-hit style, distinct from the selection and from a claim's source wash and readable on any page (#7200), the current hit stronger. Built: the matched passage lights as the entry wash through the Reader's selection seam (`fichero/fichero/Views/Shell/ContentView/ContentView+SelectionAndDetailEvents.swift:215`, `fichero/fichero/Views/Preview/ImageViewer/Regions/DocumentOverlay.swift:121`), the same wash a claim's source uses, on words, not segment boxes. Test to write: SourcePageSearchHitMarksTests.swift in `fichero/Tests/Unit/general/Views/Preview/`.
- `search.hits.inspector-marks-the-segments` — **[GAP]** (#7206, #7203; app) with a result open, the Inspector's segments for that page mark the matched ones in the same search-hit style, the current one stronger. Today only the Reader reads the search's hits (`ReaderSearchMatchState`; `fichero/fichero/Models/ReaderSearchMatchState.swift`). Test to write: InspectorSearchHitMarksTests.swift in `fichero/Tests/Unit/general/Views/Inspector/`.
- `search.hits.segments-view-shows-the-hits` — **[GAP]** (#7206, #7203; app) with a result open, the segments view is filtered to the matched segments by a Search Hits facet in its filter bar (`source.editor.segments-list-has-a-filter-bar`), on while the search is up; the person can turn it off to see every segment, and the facet says how many. Test to write: SegmentsSearchHitsFacetTests.swift in `fichero/Tests/Unit/general/Views/Source/`.
- `search.hits.next-and-previous` — **[GAP]** (#7206, #7203; app) Edit › Find › Find Next (⌘G) and Find Previous (⇧⌘G) move the current hit through the open item's hits in reading order, onto the next page at a page's last hit, and every view's mark follows. Today ⌘G is Make Region from Lines (`fichero/fichero/App/Menus/FocusedCommands/SegmentMenuCommands.swift:158`) and ⇧⌘G shows or hides the Items list (`fichero/fichero/App/Menus/ViewMenuPaneSections.swift:45`); `menus.edit.segments-submenu` keeps ⌘G for Find Next and moves the group command to ⌥⌘G, and `menus.chords-are-standard-mac` keeps the standard Find pair. The Reader's own find bar keeps its Next and Previous (`reader.highlight.search-hits-all-lit`). Built (#8203): `MenuShortcutUniquenessTests` baselines the two items holding ⌘G (segment menu) and ⇧⌘G (View menu) as standard-Find chords that may only be removed, not added (Attribute to Last Hand no longer takes ⌃⌘H in the same file). Test to write: SearchHitStepTests.swift in `fichero/Tests/Unit/general/Views/Shell/`.
- `search.hits.clear-with-the-search` — **[PARTIAL]** (#7206, #7203; app) ending the search clears every search-hit mark: the Reader's, the Source page's, the Inspector's, and the segments view's facet. Built: the Reader's hits clear when no result is open (`fichero/fichero/Views/Shell/ContentView/ContentView+SelectionAndDetailEvents.swift:214`; `reader.highlight.search-hits-all-lit`). Not built: the other three, which do not exist yet. Test to write: SearchHitMarksClearTests.swift in `fichero/Tests/Unit/general/Views/Shell/`.

### T. The kinds of search: ask, keyword, segment, graph, metadata, and how they combine (added 2026-12-03, #7207)

The owner's direction of 2026-12-03 (#7207), read against the engine the same day: the search route
(`POST /api/search`, `POST /api/search/stream`, `fichero-server/src/fichero_server/api/routes/search/core.py`), the
graph's searches (`GET /api/kg/search`, `GET /api/kg/claim-search`, `GET /api/kg/entity-curation/semantic`, the
`/api/kg/graph/*` walks), the scoped segment list (`GET /api/segments`) and the dataset query
(`POST /api/documents/dataset/query`). Search mode, the scope, smart folders in the Inspector and the hits in every
view are section S (#7206); this section names what each kind adds to them.

**What is settled, with what the spec decides where the direction leaves it open:**

- **Five kinds, one search.** Keyword, segment, graph and metadata are parts of one search, typed in the one field as
  words and tokens (`search.filter.tokens-are-one-grammar`), sent as one request, saved as one smart folder. Ask is not
  a fifth filter: it is a way of writing the search (a question a model turns into the other four parts, shown as
  tokens that can be removed) plus the answer above the rows (`search.ask.answers-with-cited-pages`).
- **How they combine.** Different parts must all hold (AND); the same token word twice means either (OR); a minus
  excludes (`search.filter.combined-and-removable`, `search.syntax.prefix-is-a-whole-word`). Words with a segment
  condition mean the words inside a segment that meets it; words with a graph scope mean both
  (`search.graph.scope-with-words-means-both`); metadata narrows the pages before ranking
  (`search.scope.narrows-before-ranking`). Keyword's own choice of matching (letters, meaning, or both) is the method
  in the Options menu (`search.method-lives-in-options-menu`), not a kind.
- **Facets.** The results header counts the whole result by kind of hit, document kind, tag, written decade and any
  attribute asked for; a count is a narrowing one click away.
- **A hit.** Every hit is a row in the Items list (`search.results-render-as-library-nodes`): a page found by its text
  or a segment condition names its segments (`search.hits.name-their-segments`), which section S marks in every view;
  a name or statement is its own row that opens its sources (`search.name-and-statement-hits-are-their-own-rows`,
  `search.kg.a-hit-lists-every-source`); a page found only by metadata marks no segment.
- **Saved.** A smart folder keeps each part in its own typed field and the Inspector edits each part with its own
  control. A smart folder made from Ask keeps the search the question was turned into and the question beside it; it
  reruns that search, and asks the model again only when the person chooses Ask Again.

| Kind | What it matches | A hit shows, and the segments it marks | Combines | Saved, and edited in the Inspector | Budget at 50,000 pages | The engine today |
|---|---|---|---|---|---|---|
| Ask | a question, turned into words, graph scopes and narrowings | the answer above the rows, each sentence citing its page; the rows are the search's | its compiled parts are tokens like any other; narrowings typed beside the question hold | the question and its compiled search; Ask Again | the compiled search's own budget, after the compile (3.1 s on the M1, `search.ask.turns-a-question-into-a-search`) | `compile=true` on `POST /api/search` (`core.py:882`); no answer in the field (`search.ask.answers-with-cited-pages`) |
| Keyword | letters (exact, fuzzy, accents set aside) and meaning, over transcripts and readings; notes, annotations and tag names | the page row with its matching text; the matched segments | AND with every other part | the words and the method | 0.3 s by letters, 1 s by meaning or both (`search.scale.budget`) | passages by letters and meaning in one fused list (`search.store.one-fused-list`); one text a page (`search.match.reading-levels`); notes and annotations only in `GET /api/kg/search` |
| Segment | a segment's kind, reading state (none, a machine's, a person's, chosen) and confidence, and its flag | the page row; the segments that meet the condition | words inside a matching segment; AND with the rest | Kind, Reading, Confidence and Flagged menus | 0.3 s | `GET /api/segments` filters kind and pass only (`fichero-server/src/fichero_server/api/routes/document/segments.py:452`); the conditions exist per page in the app's segments filter (`source.editor.segments-list-has-a-filter-bar`) |
| Graph | names (`people:`, `places:` …), statements (who, what, where, when), relationships, and the path between two names | a name or statement row opening its sources; a page held by a name scope marks the segments that name it | a scope with words means both | name tokens picked from the names list | 0.3 s; a path 1 s | the scope words in `search/query_parser.py` (`search.query-syntax-prefixes`); the path as `GET /api/kg/graph/path` with no door in the app (`kg.search.what-connects-two-names`) |
| Metadata and particulars | written date, place and person on the record, document kind, attributes, tags, star and flag, notes | the page row; no segment marked | narrows the pages before ranking | date range, tokens and attribute rows | adds 50 ms (the dataset query's measured ceiling at 1M rows, `fichero-server/src/fichero_server/api/routes/document/dataset.py:7`) | the search reads folder, written date, doc type and file type (`fichero-server/src/fichero_server/db/__init__.py:7471`); attributes, facets and bins only in `POST /api/documents/dataset/query`, over a folder, never a search |

- `search.kinds.one-request-carries-every-kind` — **[PARTIAL]** (#7207; engine) one search request carries each kind as a typed part: the words and their method, the graph scopes, the segment conditions and the narrowings; a part the engine does not know is a 400 that names it (`search.filter.unknown-key-is-refused`), and the response says how many rows each part held. The same request serves the field, the CLI, the agent and MCP (`search.doors.same-result-through-every-door`). Built: words, method and graph scopes in `POST /api/search` (`fichero-server/src/fichero_server/api/routes/search/core.py:882`), and folder, written date and type in its `filters` map. Not built: segment conditions, attributes, tags, notes; the map is untyped; names, statements, notes, segments and attributes each have their own route with its own query shape (`GET /api/kg/search`, `GET /api/kg/claim-search`, `GET /api/kg/entity-curation/semantic`, `GET /api/segments`, `POST /api/documents/dataset/query`). Test to write: test_search_request_carries_every_kind.py in `fichero-server/tests/unit/search/`.
- `search.kinds.facets-count-the-whole-result` — **[GAP]** (#7207; engine and app) the response counts the whole result, not the page of rows sent, by kind of hit (page, segment, name, statement, note), document kind, tag, written decade and each attribute the request names, and the results header shows the counts; clicking one adds it as a narrowing. The dataset query already counts facets and bins dates in SQL over a folder (`fichero-server/src/fichero_server/db/dataset_query.py:72`); the search response has the legs' counts and no facets (`SearchResponse`, `fichero-server/src/fichero_server/api/routes/search/core.py`). The facet SQL is the dataset query's, run over the result's pages, not a second copy. Test to write: test_search_facets_count_the_whole_result.py in `fichero-server/tests/unit/search/`, and SearchFacetsHeaderTests.swift in `fichero/Tests/Unit/general/Views/Shell/`.
- `search.segment.by-kind-reading-and-confidence` — **[GAP]** (#7207; engine) a search narrows by segment conditions across its scope: `segment:line` (any kind the project holds), `reading:none`, `reading:machine`, `reading:person`, `reading:chosen` (the counting basis, `CountingBasis` in `fichero-server/src/fichero_server/models/readings.py:460`), `confidence:<0.6` (the segment's shape confidence) and `flagged`. Each held page names the segments that met them (`search.hits.name-their-segments`); with words, a page is held only where the words fall inside such a segment. The token words are the segments filter's facets (`source.editor.segments-list-has-a-filter-bar`), so the pane and the search mean the same thing. Today `GET /api/segments` filters kind and pass only (`fichero-server/src/fichero_server/api/routes/document/segments.py:452`) and the search reads no segment. Test to write: test_search_by_segment_conditions.py in `fichero-server/tests/unit/search/`. **Not built 2026-12-24:** `segments.py` changed for #8185 only in the per-page route (a converted row's text is its reading); `GET /api/segments` (`segments.py:452`) still filters kind and pass only. The per-page route's provisional pass now also says why its page is unconverted (`conversion_problem`, #8185); no segment condition is read. **Not built 2026-12-24 (#8185):** the segments route lists a pass through `page_segments`, in `segment_order_key` order (`source.store.one-resolver`); this behaviour is unchanged. **Built note:** (#8318) a segment's `read_by` is `unknown` when its reading names no model and no maker (an imported line), never the person who ran the import (tested beside `source.format.round-trip-through-a-library`).
- `search.keyword.notes-annotations-and-tags` — **[GAP]** (#7207; engine) a keyword search matches the text of notes and annotations and the names of tags, in the same request, scope and exclusion as the pages (`search.scope.every-leg-obeys-it`); a note's hit is its page's row, its matching text the note's. Today only `GET /api/kg/search` reads notes and annotations, by a lower-cased substring over every row loaded into Python, with no scope (`fichero-server/src/fichero_server/api/routes/kg/search.py:57`), and the app calls it nowhere (`kg.search.one-field`). Test to write: test_search_matches_notes_annotations_and_tags.py in `fichero-server/tests/unit/search/`.
- `search.saved.each-kind-its-own-field` — **[GAP]** (#7207, #4114; engine and app) a smart folder stores the request's typed parts (`search.kinds.one-request-carries-every-kind`), and the Inspector's Smart Folder section (`search.saved.edited-in-the-inspector`) shows one row per part: the words with their method; the question and the search it became, with Ask Again; graph scopes as name tokens; segment conditions as Kind, Reading, Confidence and Flagged controls; narrowings as tokens, the date as a range. A smart folder saved from Ask reruns its saved search and never calls the model unless Ask Again is chosen, so it shows the same rows until the project changes. Today a saved search is words, a method and an untyped `filters` map (`SavedSearch`, `fichero-server/src/fichero_server/models/__init__.py:1838`), and a click runs it as This Project with Ask on (`search.saved.keeps-scope-and-filters`). Test to write: test_saved_search_keeps_each_kind.py in `fichero-server/tests/unit/search/`, and SmartFolderKindsInspectorTests.swift in `fichero/Tests/Unit/general/Views/Inspector/`.
- `search.kinds.each-holds-its-budget` — **[GAP]** (#7207; engine) at 50,000 pages on the 8 GB M1 (ruling P4), model loaded: words by letters 0.3 s, by meaning or both 1 s (`search.scale.budget`); narrowings and facets add no more than 50 ms; segment conditions 0.3 s; graph scopes 0.3 s and a path 1 s; Ask's rows within the budget of the search it compiled. One perf test seeds a project with each kind's data and holds every line of it. Today no test times any kind but words, and `GET /api/kg/search` reads every name, statement, note and annotation per call (`fichero-server/src/fichero_server/api/routes/kg/search.py:57`). Test to write: test_search_kinds_budget_perf.py in `fichero-server/tests/perf/`.

## What the person sees

The screen as intended. What is not built yet is tagged on its line above.

- **Where it opens.** The search field in the window's toolbar on the Mac (a magnifier until tapped on iPad and iPhone);
  ⌘F once `search.keyboard.command-f-finds` is built. Its magnifier menu holds Search Kind (Ask, Keyword), Search Scope,
  Search Type, and Save Search while results show. A saved search opens from its row in the sidebar. A pane's Filter
  is the field in that pane's bottom bar.
- **While it runs (loading).** The results bar says "Searching…"; the rows of the last search stay until the new ones
  arrive. With `search.adopt.keyword-now-meaning-when-ready` the word matches show first and the bar says the pages
  found by meaning are still loading.
- **Results.** The Items pane's rows are the hits, in whichever view it is in; the bar above says how many, in which
  scope, by which legs, and what was really searched. Selecting a row opens the page in the Reader at the passage with
  every hit on the page lit.
- **Nothing found (empty).** "No results for '…' in This Folder", the next wider scope as a button, and the engine's
  spelling suggestions (`search.results.empty-says-what-next`). A pane filter that leaves nothing says "No Matches" with
  Clear Filter.
- **Nothing to search yet (empty project, or no vectors).** Word search works on text that is not embedded yet; the
  bar says that meaning search waits for "Embed for search" and links to Activity.
- **Error.** A failed search says why, in words, in the results pane with Try Again
  (`search.failure.in-words-with-try-again`); a search of which one leg failed shows its rows and names the leg
  (`search.failure.a-failed-leg-is-named`).
- **Acceptance.** From any state of the window a person can type a word, see pages that hold it within the stated
  budget, tell for each row why it is there, open it at the passage, narrow the result without retyping, and end the
  search with Escape; a search that cannot be answered says so and never shows an empty list as its answer.

## Measurements (the 2026-11-20 review)

> A review of search end to end, against the code and against runs on scratch projects (never a real
> one). `→ #NEW-Sn` marks an issue the manager is asked to file; each such line also cites the open issue
> nearest to it. Where a measurement here and a behaviour line in sections A to J disagree, this one is the
> later reading of the code: `search.scope-menu` (two of its five scopes are built),
> `search.query-syntax-prefixes` (wired, see `search.graph.scopes-read-the-record`),
> `search.passage-chunking-kg-fusion-ranking` (passages are built, see `search.store.passages-in-one-table`),
> and the paragraph on embeddings in the Record section below.
>
> **How it was measured.** (1) Real text: 18 pages of real transcriptions (12 English diary and account
> pages, 1 early-modern Spanish notarial page with abbreviation markup, 2 Arabic, 2 Hebrew, 1 polytonic
> Greek), embedded with the shipped model (bge-m3) on a 16 GB M1 laptop; 24 hand-made queries; three
> statements and two names added by hand for the graph and Ask runs; the on-device text model for Ask.
> (2) Scale: synthetic pages of about 1,800 characters (about 6 passages each), one name and three
> statements per page, random unit vectors in place of the model, at 5,000, 20,000 and 50,000 pages on a
> 24 GB M4 desktop. (3) The 346 search, retrieval, saved-search and embedder unit tests: all pass.

Matching, measured on the real pages (rank of the right page; 18 pages, default settings):

| query | Full Text | Semantic | Hybrid (default floor) |
|---|---|---|---|
| exact phrase, two words, a surname | 1 | 1 to 4 | 1 |
| paraphrase in the page's language (5 queries) | 1 to 2 | 1 to 2 | 1 to 2 |
| accented name typed with or without the accent | 1 | 5 | 1 |
| start of a word (a stem) | 1 (by the slow scan) | 2 | 1 |
| Spanish word typed without accent; abbreviation as written | 1 | not found; 10 | 1 |
| Spanish paraphrase, in Spanish | 1 | 1 | 1 |
| the same idea asked in English | not found | 2 | not found |
| Arabic, Hebrew word as written; Greek with and without accents | 1 | 2 to 7 | 1 |
| a question in words | 1 | 1 | 1 |
| nonsense | none | 7 pages at 0.68 to 0.69 | none |

### Set beside the system's own semantic index

What Apple's on-device search does that is public: text given to the system index is embedded on the
device, in the background, when the machine is idle or on power; a query runs a word index and the
embedding index together and returns one ranked list; an app asks for ranked results and gets them in
bands of confidence rather than raw scores; changed items are re-indexed one at a time; the models are
the system's, shared by every app, so an app holds no model in memory.

Not adopted: the project's pages are not given to system Spotlight (#4167, closed as not planned);
research data stays in the project, and the project's own index is the only one.

### Open questions (for the owner)

1. **Ruled** (manager 2026-11-30; the owner may change it): always, as proposed. Should the start of a word always match (typing "dredg" finds "dredges"), or only with a star?
   Proposed: always.
2. **Ruled** (manager 2026-11-30; the owner may change it): both must hold, as proposed. A name prefix with other words: both must hold (proposed), or either?
3. **Ruled** (manager 2026-11-30; the owner may change it): an answer above the rows, as proposed; the rows stay a search. Ask in the search field: an answer above the rows (proposed), or stays a search and answers live
   only in chat?
4. **Ruled** (manager 2026-11-30; the owner may change it): left out and counted, as proposed. Undated pages in a date search: left out and counted (proposed), or shown last?
5. **Ruled** (manager 2026-11-30; the owner may change it): yes, as a measured trial on the search evaluation set only. It is local and free; the default model does not change until the figures are in the spec. Is the system's small embedding model worth a measured trial for iPad and 8 GB Macs?

## Review of 2026-11-28: findings

> Every line above was checked against the code (file and line) and against the test it cites. Read, not run: the
> engine's test files did not start in the reviewer's sandbox (each ran past 80 s with no output), so "pinned" below
> means the test exists and names the behaviour, and the query parser alone was run directly. No acceptance text was
> reworded; a wrong line carries a "*Correction 2026-11-28:*" note and, where the evidence moved it, a new tag.

| # | Kind | Line or place | Finding | Evidence | What was done |
|---|---|---|---|---|---|
| 1 | wrong tag | `search.always-visible`, `search.scope-menu` | Tagged GAP here while `shell.search.always-visible-with-scope` (`ui/panes-workspaces.md`) is OK for the same field and menu | `SearchScope.swift:7`; `SearchScopeTests.swift`; `InspectorPaneWidthTests.swift` | Both PARTIAL, with what is left |
| 2 | wrong tag | `search.keyboard.command-f-finds` | No key reaches the search field; the only ⌘F is the Items filter | `LibraryView+Body.swift:212` | BROKEN; question 2 |
| 3 | contradiction | ⌘F in three specs | This spec and `ui/menus-and-commands.md` say ⌘F is search; `panes.chrome.one-filter-pattern` says it is the Items filter | the three files | Question 2 |
| 4 | wrong tag | `search.graph.names-lead-to-their-pages`, `search.ask.uses-the-chosen-text-model`, `search.results.total-is-true` | BROKEN though built in whole or part, pinned, issues closed (an earlier commit restored BROKEN after an unreadable tag) | the three test files exist | PARTIAL, each with what is left |
| 5 | wrong tag | `search.passage-chunking-kg-fusion-ranking` | "GAP, unverified": passages are built | `test_embedding_passages.py` | PARTIAL |
| 6 | citation | four OK lines | Cited a test class by name only, so `check_spec_citations` failed on them | lines for breadcrumb scope, four legs, leg visibility, rows in every view | Paths added |
| 7 | citation | `search.method-lives-in-options-menu` | Cites `testScopeOffersExactlyTwoChoices`, which no longer exists | `SearchScopeAndOptionsMenuTests.swift` | Correction |
| 8 | stale text | `search.scope.two-of-five`, `search.scope.narrows-before-ranking` | Say Page and Document scopes are not built; the app offers them and sends the node id | `SearchScopeTests.swift` (`engineFolderIds`) | Corrections |
| 9 | test proves less than the line | `search.graph.scope-keeps-its-kind` | One condition, for `entities:` only; its test is skipped where the search model is not installed | `core.py:1263`; `test_routes_search.py:686` | Correction; `search.syntax.every-scope-keeps-its-kind` |
| 10 | test proves less than the line | five cases in `test_routes_search.py` | Skipped without the model (lines 660, 686, 706, 1482, 1508); one asserts only inside an `if` (1504); the parser's unknown-prefix case passes on an `or` | the file | Named on the lines they hold |
| 11 | wrong statement | `search.store.one-fused-list` | "The graph joins … only when Semantic + Graph is chosen": a second graph step runs for every type | `core.py:1263` | Correction |
| 12 | wrong statement | Record: saved searches "all route through the action registry" | Only the save route does; update, delete, duplicate and reorder write no audit row | `core.py:1929`, `core.py:2014` | Correction; `search.saved.every-change-is-audited` |
| 13 | uncovered, security | `POST /api/search/stream`, `GET /documents/{id}/related` | No per-document permission filter; the stream route also skips the parser | `core.py:1569` | `search.acl.every-search-route-filters`; needs its own issue |
| 14 | uncovered | the eight filter fields | Four implementations, three meanings of typing, one that shows it is on (table in question 1) | `PaneFilterField.swift`; `SidebarBottomToolbar.swift:58`; `LibraryView+MiniToolbar.swift:107`; `ReadingPaneView+Tabs.swift:279`; `SegmentsFilterBar.swift:6`; `DocumentInspectorAnnotationsTab.swift:72`; `ActivityPaneView+Chrome.swift:211` | Question 1; section L |
| 15 | uncovered | scope in the added legs | Name, graph, artifact and interpretation pages ignore folder, date, type and offset | `core.py:1196`, `core.py:1263` | `search.scope.every-leg-obeys-it` |
| 16 | uncovered | excluded pages | Four legs, the recent list and the graph route still return them; vectors stay | `documents.py:3347` | `search.excluded.no-leg-returns-it`; question 9 |
| 17 | uncovered | sort | The asked order is re-ordered by name match and score; the app sorts loaded rows only | `core.py:1322`; `LibraryView+FilterAndBatch.swift:176` | `search.results.sort-is-the-whole-result` |
| 18 | uncovered | the parser | No word boundary, case-sensitive prefixes, minus-phrase required | run 2026-11-28; `query_parser.py:123` | `search.syntax.prefix-is-a-whole-word` |
| 19 | uncovered | filters | No tag, star, flag, language or attribute; unknown keys dropped without a word | `db/__init__.py:7287`; `core.py:882` | Section K |
| 20 | uncovered | a failed leg | A failed word, artifact or interpretation leg is only logged; vectors of another model raise an uncaught error | `db/__init__.py:7777`, `:8200` | `search.failure.a-failed-leg-is-named` |
| 21 | uncovered | results in Table, Icons, Columns | No reason or snippet outside List; a meaning-only row has no chip | `LibraryViewComponents.swift:259`; `LibraryView+IconMode.swift:196` | Section O |
| 22 | uncovered | nothing found | Suggestions are returned and decoded, never shown; the empty text names groups that are gone | `SearchResponse.swift:17`; `LibraryEmptyReason.swift:87` | `search.results.empty-says-what-next` |
| 23 | uncovered | keys | No arrow from the field into the results | read of `ToolbarSearchField.swift` | `search.results.arrow-keys-from-the-field` |
| 24 | uncovered | leaving a search | Choosing another folder leaves the results up | `ContentView+RootLayout.swift:413` | Question 7 |
| 25 | uncovered | CLI | `--in-doc` does nothing; floor 0.3 against 0.55; six flags missing | `__main__.py:2112`; `client.py:1921` | `search.doors.cli-says-what-the-route-says` |
| 26 | uncovered | the agent's search | `search.query` offers the folder only and skips the parser | `core.py:2764` | `search.doors.the-agents-search-is-the-same-search` |
| 27 | uncovered | MCP | Generated from the API description, so `fichero_search` carries every field; the `search` and `knowledge-graph` toolsets are off by default and only the two aliases are always present | `fichero-mcp/src/fichero_mcp/server.py:54` | Noted; the invariant is `search.doors.same-result-through-every-door` |
| 28 | dead | routes and app code with no caller | Stream, four explain routes, two semantic graph routes; six app symbols | `explain.py:286`; `EntityService+KnowledgeGraph.swift:265` | `search.doors.routes-nobody-calls-are-wired-or-gone`; question 10 |
| 29 | uncovered, built | default scope in Settings; a failed search is a 500 | Built and tested, no line | `SearchScopeTests.swift`; `test_routes_search.py` | Two OK lines |
| 30 | no line | #6897, #6898, #6914 | Three open speed issues no spec cites | the issues | Section R |
| 31 | not in the plan | `search.name-and-statement-hits-are-their-own-rows` | In no step of the Build order (`check_spec_build_order_shape` warned) | the guard | Step 3.7 |
| 32 | contradiction | `read.filter-never-hides-selection` (`ui/sidebar-crud.md`) | Tagged GAP; the sidebar filter exempts selected rows and a test file is named for it | `SidebarView+Helpers.swift:289`; `SidebarFilterSelectionTests.swift` | Reported; that spec's lane re-tags |
| 33 | contradiction | `kg.search.one-field` (`kg/kg-confidence-and-provenance.md`) and `search.graph.own-route` | Both describe `GET /api/kg/search`; they agree on the facts and neither names the other | the two lines | Cross-referenced in section P |
| 34 | gap for a historian | dates | No date can be typed or picked in the app; `dates:` reads letters in artifacts | section D | `search.filter.by-written-date`, Steps 1.10 and 1.11 |
| 35 | gap for a historian | a tier line | `/api/kg/*` is beta tier, so on a release-tier engine the graph's own routes are absent while `/api/search` still returns names and statements | `fichero-server/src/fichero_server/api/feature_tiers_generated.py:174` | Already said on `search.graph.own-route`; the name and statement legs inside `/api/search` are not gated |
| 36 | stale | Record | The related-documents route moved from line 1642 to 2334 | `documents.py:2334` | Corrected in place |

## Sources read for this review

- **This spec's 84 lines**, the code they name and the tests they cite.
- **Old notes, from git history** (deleted by the clean-up of 2026-11-28; cited as path@commit, read with `git show`):
  - `agent-work/design/search-fabel-review.md@772a64cbb2^` (2026-07-25): saving is explicit; results are Library rows;
    location scope apart from kind; one Settings choice for the default scope; smart folders "like Finder smart
    folders"; "the compiled query is always visible and editable"; relevance "as a DEVONthink-style graphic, not a
    percentage number"; for a search across projects, "naive merge will systematically favour whichever library is
    smallest". Taken: questions 3, 4, 5, 8; `search.all-libraries.rows-say-their-library`.
  - `agent-work/plans/SEARCH_PLAN_2026-08-19.md@b6e91e7476^`: one switch or two for exclusion (question 9); a visible
    running state; the open conflict between a bottom bar everywhere (2026-08-11) and the field top right (#4604),
    settled since by the 2026-11-13 and 2026-11-19 lines.
  - `agent-work/plans/search-s2-implementation-plan.md@b6e91e7476^`: a failed search is "an inline banner in the
    results header — never an empty grid". Taken: `search.failure.in-words-with-try-again`.
  - `agent-work/proposals/2026-05-31-reality-check-search.md@56e03f75b2^`: the explain routes had no screen then, and
    have none now (finding 28).
  - `agent-work/status/SIDEBAR_STATUS.md@fee4cca781^`: the order of 2026-07-21, one list with no Saved Searches header
    (question 3). `agent-work/design/sidebar-netnewswire-fabel-review.md@b8ea792d24^`: a filter never hides the
    selection. `agent-work/reviews/2026-08-09-sidebar-toolbars-review.md@6328192648^`: the ⌥⌘F collision (question 2).
- **Design notes kept**: `docs/contributor_manual/design/carried-from-working-notes.md`, "Search".
- **Issues**: the manager's list of 2026-11-28 (all states) and the milestones `search`, `search-correct-and-fast`.
- **Code**: the app's search and filter views and stores, the engine's search routes and `Database.search`, the MCP
  server and the CLI, each cited where a line states a fact.

## Where the other search and filter lines live

This spec owns the search field, what a search returns and saved searches. These lines in other specs are part of the
same subject and stay where they are; a change to one is made there.

| What a person does | Lines | Spec |
|---|---|---|
| Sees the field and its scope menu | `shell.search.always-visible-with-scope`, `shell.search.field-stays-visible-ui-test` | `ui/panes-workspaces.md` |
| Uses a pane's bottom bar and Filter | `panes.chrome.one-filter-pattern`, `panes.bar.one-filter-and-options-component`, `panes.bar.filter-field-like-xcode` | `ui/panes-workspaces.md` |
| Filters the sidebar | `read.filter-never-hides-selection`, `sidebar.filter-menu.shows-toggles`, `sidebar.bar.filter-field-like-xcode`, `sidebar.bar.filter-menu-toggles-what-the-sidebar-shows`, `sidebar.bar.toggles-are-per-window` | `ui/sidebar-crud.md` |
| Filters segments | `source.editor.segments-list-has-a-filter-bar` | `source/segment-editor.md` |
| Filters the names and statements tables | `kg.tables.filter.text`, `.entity-type`, `.claim-type`, `.combines-with-search`, `.empty-state`, `.pushdown` | `kg/kg-tables.md` |
| Filters and sorts the catalogue table | `catalogue.table.sort-and-filter-on-the-server` | `ui/catalogue-table.md` |
| Filters Activity | `activity.pane.bottom-bar-like-every-pane` | `ui/activity-pane.md` |
| Sees hits in each view | `library.search.spatial-modes-share-one-projection`, `library.search.columns-show-hits-not-browse-root`, `library.input.type-select`, `explore.set.search-scopes-every-view` | `ui/library-view-modes.md`, `explore/explore.md` |
| Sees hits lit in the Reader; finds in a page | `reader.highlight.search-hits-all-lit`, `reader.passage-channel.has-a-second-producer` | `ui/reader-view.md` |
| Searches names and statements | `kg.search.one-field`, `kg.search.filters-are-the-lens`, `kg.search.what-connects-two-names`, `kg.query.filter-runs-in-the-database` | `kg/kg-confidence-and-provenance.md`, `kg/kg-store-and-query.md` |
| Sees names and statements as results; Ask | `kg.render.search-results-group-by-kind`, `kg.render.find-a-name-from-anywhere`, `kg.render.ask-names-what-it-does` | `kg/kg-rendering.md` |
| Matches old spellings, accents, dates | `histnorm.fuzzy-search`, `histnorm.accent-insensitive-search`, `histnorm.dual-field-model-not-built`, `histnorm.dates.search-and-sort` | `source/historical-text-normalization.md` |
| Searches on iPad and iPhone | `ios.search.one-field` | `ui/iphone-ipad.md` |
| Keeps saved searches: seeded folders, moving between projects, a workflow's input | `truth.sidebar.smart-folders-per-kind`, `transfer.search.scope-cut`, `nodeconfig.fields.search.saved-search` | `source/ground-truth.md`, `source/moving-between-projects.md`, `ui/workflow-node-config.md` |
| Groups and maps results by meaning | `explore.meaning.group-search-results`, `explore.meaning.search-results-first`, `explore.meaning.search-within-the-map` | `explore/meaning.md` |
| Searches the published site | `site.search-in-browser`, `iiif.serve.search` | `export/public-site.md`, `source/iiif.md` |

## Issues and milestones (proposed to the manager)

- **Milestones.** Stage 1 stays `search-correct-and-fast`; Stage 2 stays `search`. Proposed for Stage 3:
  `search-narrowing-and-doors` (Steps 3.1 to 3.11). The pane-filter step (3.6) could instead sit in `panes-workspaces`
  with `panes.bar.one-filter-and-options-component`, which it completes.
- **Closes when its step lands:** #6781 (Steps 1.2 and 3.2), #4580 and #1791's search half (3.2), #6897 and #6898 and
  #6914 (3.11), #3309's sort half (3.4), #1789 (3.9), #4114 (1.12 and 3.10), #4110 (2.9), #6729 (2.1 and 3.5),
  #5028 (2.4), #5744 (2.2).
- **Folded here, no longer needing a line of their own:** #2571's search part (Step 3.3), #1782 and #4119 (Step 1.7),
  #4118 (Steps 2.4 and 3.7), #4236 (Step 1.2; left open until seen on the owner's project).
- **Belong to other specs, named in the table above:** #4374, #4856, #6526, #7102, #5280, #3370, #1473, #5507 (pane
  bars); #4099, #5293 (sidebar filter); #4745, #4768 (graph tables); #6770 (graph search); #5035, #5036, #3091
  (explore).
- **To file:** one issue for `search.acl.every-search-route-filters` (finding 13), which cites #4604 until then.
- **Stage 4 (#7206, 2026-12-03):** one issue for each of Steps 4.1 to 4.6, in milestone `search`, each citing #7206;
  Steps 4.1, 4.5 and 4.6 close #7203 together. #7206 has no milestone; it stays open until the six issues are filed.
- **Stage 5 (#7207, 2026-12-03):** one issue for each of Steps 5.1 to 5.6, in milestone `search`, each citing #7207.
  #7207 has no milestone; it stays open until the six issues are filed. The graph path's door is not
  among them: it stays `kg.search.what-connects-two-names`, in `kg/kg-confidence-and-provenance.md`.

## Build order

Stage 1 is the search review's ranked fixes (section 5 of the 2026-11-20 review), in rank order; a fix
with more than five behaviours is two steps. Stage 2 holds the older issues of milestone `search` that a
line here still cites. Engine tests sit under `fichero-server/tests/`, Swift tests under
`fichero/Tests/Unit/general/`.

**Order to build (2026-11-28), smallest first, a dependency before what needs it.** Steps 1.1, 1.5 and 1.6 have landed
(their issues are closed). What is open, in the order proposed:

1. Step 3.1 (S): the parser and unknown filter keys. Nothing depends on anything; three small engine fixes.
2. Step 3.2 (M), with what is left of Step 1.2: scope, exclusion and permission in every leg. It holds the one
   security finding.
3. Step 1.13 (S): the measured embedding estimate.
4. Step 2.1 (S), then Step 3.5 (S): ⌘F and the keys of the field (needs question 2).
5. Step 1.12 (M), then Step 3.10 (M): saved searches (needs question 3).
6. Step 3.4 (M): the asked order, a named failed leg, an empty result that says what next.
7. Step 3.3 (M): the CLI, the agent's action, the invariant across doors (needs question 10 for the unused routes).
8. Steps 1.3, 1.4, then 3.11: speed.
9. Step 1.7 (M), then Steps 3.7 and 2.2: bands, what a row says in every view, the lit region (needs question 5).
10. Step 3.6 (M): the panes' filters alike (needs questions 1 and 6).
11. Step 3.8 (M), then Step 3.9 (M): narrowing in the engine, then tokens in the app (needs question 4).
12. Steps 1.10 and 1.11: statement search, who, what, where, when.
13. Steps 1.8 and 1.9: chat's answers, then Ask's answer above the rows.
14. The rest of Stage 2 (2.3 to 2.11), then Steps 1.14 and 1.15.
15. Stage 4 (#7206, added 2026-12-03): Step 4.1 with Step 3.2; Steps 4.2 and 4.3 after Step 3.5; Step 4.4 after
    Step 3.10; Steps 4.5 and 4.6 after Step 2.2.
16. Stage 5 (#7207, added 2026-12-03): Step 5.1 after Steps 3.1 and 3.8; Steps 5.2 to 5.5 after it, 5.2 with Step 4.1
    and 5.5 after Step 4.4; Step 5.6 last.

### Stage 1 — The review's fixes: correct, then fast, then honest

#### Step 1.1 — A page's passages end where its text ends (#6780)
- Behaviours: `search.scale.passages-end-cleanly`
- Tests: `test_passages_of_text_ending_in_whitespace.py` in fichero-server/tests/unit/db/ (to write)
- Size: S

#### Step 1.2 — The scope narrows before ranking; the 5,000-page scoped test runs in time (#6781, #6867, #4236)
- Behaviours: `search.scope.narrows-before-ranking`, `search.zero-results-for-visible-text`, `search.scope-menu`, `search.scope.two-of-five`
- Tests: `test_scoped_search_finds_everything_in_scope.py` in fichero-server/tests/unit/search/ (to write), `test_embed_many_deletes_rows_in_one_call.py` in fichero-server/tests/unit/db/ (to write)
- Size: M

#### Step 1.3 — Search stops reading the whole graph; a real 5,000-page perf test (#6782)
- Behaviours: `search.scale.budget`, `search.scale.cost-does-not-grow-with-the-graph`
- Tests: `test_search_reads_only_the_rows_it_needs.py` in fichero-server/tests/unit/search/ (to write), fichero-server/tests/perf/test_search_workload_perf.py
- Size: M

#### Step 1.4 — No whole-table read; one folded copy with the database's index (#6783, #3321)
- Behaviours: `search.scale.no-whole-table-read`, `search.match.same-with-or-without-other-hits`, `search.match.scripts-measured`
- Tests: `test_zero_hit_query_reads_no_vectors.py` in fichero-server/tests/unit/search/ (to write), `test_prefix_and_unpointed_hits_survive_other_hits.py` in fichero-server/tests/unit/search/ (to write)
- Size: M

#### Step 1.5 — Ask tells the truth: its filters come from the question, its model from Settings, its graph leg runs (#6785, #6786, #6791)
- Behaviours: `search.ask.invents-no-filter`, `search.ask.a-date-means-the-date-written`, `search.graph.date-range`, `search.ask.uses-the-chosen-text-model`, `search.graph.names-lead-to-their-pages`
- Tests: `test_compiled_filters_come_from_the_question.py` in fichero-server/tests/unit/search/ (to write), `test_compile_uses_the_app_text_default.py` in fichero-server/tests/unit/search/ (to write), `test_search_date_range_overlap.py` in fichero-server/tests/unit/search/ (to write)
- Size: M

#### Step 1.6 — One row per page and a true total (#6784)
- Behaviours: `search.results.one-row-per-page`, `search.results.total-is-true`
- Tests: `test_fulltext_one_row_per_page.py` in fichero-server/tests/unit/search/ (to write)
- Size: S

#### Step 1.7 — Hybrid keeps clear meaning hits above the project's own floor, in two bands (#6787, #1782, #4119)
- Behaviours: `search.hybrid.meaning-survives-a-weak-keyword-hit`, `search.hybrid.floor-is-the-projects-own`, `search.adopt.two-bands`, `search.exact-match-boost`, `search.real-relevance-signal-exists`
- Tests: `test_hybrid_keeps_clear_semantic_hits.py` in fichero-server/tests/unit/search/ (to write), `SearchResultBandRowTests.swift` in fichero/Tests/Unit/general/Views/ (to write)
- Size: M

#### Step 1.8 — Chat answers from the matched passages with citations that map to sources (#6789, #4723, #1828)
- Behaviours: `research.chat.answers-from-the-passage`, `research.chat.a-citation-opens-its-passage`, `research.chat.says-not-found-once`, `research.chat.names-the-model-that-answered`, `research.chat.answers-the-question`
- Tests: `test_chat_context_is_the_matched_passage.py` in fichero-server/tests/unit/api/ (to write), `test_chat_citations_map_to_sources.py` in fichero-server/tests/unit/api/ (to write), `test_chat_answers_known_questions.py` in fichero-server/tests/integration/ (to write)
- Size: M

#### Step 1.9 — Ask in the search field answers above the rows, from the chat route (#6789, #5029)
- Behaviours: `search.ask.answers-with-cited-pages`, `search.ask.turns-a-question-into-a-search`, `research.chat.finds-the-page`
- Tests: `test_chat_route_is_not_dev_only.py` in fichero-server/tests/unit/api/ (to write), `AskAnswerAboveRowsTests.swift` in fichero/Tests/Unit/general/Views/ (to write)
- Depends on: 1.8
- Size: M

#### Step 1.10 — Statement search in the engine: who, what, where, when; a date is a span (#6788)
- Behaviours: `search.graph.who-what-where-when`, `search.graph.a-date-is-a-span`, `search.graph.scope-with-words-means-both`, `search.graph.with-words-and-meaning`, `search.graph.own-route`
- Tests: `test_statement_search_four_parts.py` in fichero-server/tests/unit/search/ (to write)
- Size: M

#### Step 1.11 — Statement search in the app: the four-part row and the prefixes; `dates:` reads the record (#6788, #5597)
- Behaviours: `search.query-syntax-prefixes`, `search.graph.dates-read-the-record`
- Tests: `StatementSearchRowTests.swift` in fichero/Tests/Unit/general/Views/ (to write), `test_dates_prefix_reads_the_record.py` in fichero-server/tests/unit/search/ (to write)
- Depends on: 1.10
- Size: M

#### Step 1.12 — A saved search has a name and keeps its scope and filters (#6790, #4114)
- Behaviours: `search.saved.rename-keeps-the-query`, `search.saved.keeps-scope-and-filters`, `search.smart-folders-as-sidebar-folders`
- Tests: `SavedSearchRenameKeepsTheQueryTests.swift` in fichero/Tests/Unit/general/Views/
- Depends on: 1.2
- Size: M

#### Step 1.13 — The embedding time estimate is the measured rate (#6792, #4302)
- Behaviours: `search.embedding.estimate-is-measured`
- Tests: `test_embed_estimate_is_measured.py` in fichero-server/tests/unit/search/ (to write)
- Size: S

#### Step 1.14 — A vector index and smaller vectors past about 500,000 rows (#6793)
- Behaviours: `search.scale.vector-index-when-large`
- Tests: `test_vector_index_when_large.py` in fichero-server/tests/perf/ (to write)
- Depends on: 1.4
- Size: M

#### Step 1.15 — Keyword results first, meaning when ready; a measured trial of the system embedder (#6794)
- Behaviours: `search.adopt.keyword-now-meaning-when-ready`, `search.adopt.system-embedder-as-small-tier`
- Tests: `SearchStoreTests.swift` in fichero/Tests/Unit/general/Models/ (written); the system-embedder trial has none yet
- Depends on: 1.7
- Size: M

### Stage 2 — The older issues of milestone `search`

#### Step 2.1 — The search field is always visible and ⌘F finds (#6729)
- Behaviours: `search.always-visible`, `search.keyboard.command-f-finds`
- Tests: `SearchFieldAlwaysVisibleTests.swift` in fichero/Tests/Unit/general/Views/ (to write)
- Depends on: 1.2
- Size: S

#### Step 2.2 — A hit opens its page at the passage, with the region lit (#5744, #4604)
- Behaviours: `search.anchor-carries-page-id`, `search.click-result-to-highlighted-region`
- Tests: `test_search_anchor_page_id.py` in fichero-server/tests/unit/search/ (to write), `SearchHitLightsTheRegionTests.swift` in fichero/Tests/Unit/general/Views/ (to write)
- Size: M

#### Step 2.3 — Old spellings and reading levels in the folded copy (#3313, #3312)
- Behaviours: `search.match.old-spellings`, `search.match.reading-levels`
- Tests: `test_old_spellings_fold_alike.py` in fichero-server/tests/unit/search/ (to write)
- Depends on: 1.4
- Size: M

#### Step 2.4 — Results load as you scroll under one toolbar button; images are results (#5028, #5024, #4118)
- Behaviours: `search.results-load-as-you-scroll`, `search.one-toolbar-button-with-the-kind-menu`, `search.images-artifacts-as-first-class-results`
- Tests: `SearchResultsLoadAsYouScrollTests.swift` in fichero/Tests/Unit/general/Views/ (to write), `test_artifacts_are_search_results.py` in fichero-server/tests/unit/search/ (to write)
- Size: M

#### Step 2.5 — The search model: chosen at the Search step, changed by a re-embed run, failing out loud, built when idle (#6249, #6144, #6122, #4395, #5820)
- Behaviours: `search.embedding.chosen-at-project-creation`, `search.embedding.choices-come-from-the-engine`, `search.embedding.change-is-a-re-embed-run`, `search.embedding-failure-honesty`, `search.adopt.index-when-idle`
- Tests: fichero/Tests/Unit/general/Models/EmbeddingChangeStoreTests.swift, fichero-server/tests/unit/db/test_embedding_chosen_per_project_6122.py
- Size: M

#### Step 2.6 — A failed index build is a failed job; the built-in library has one name (#5315, #4891)
- Behaviours: `search.index-build-failure-is-a-failed-job`, `search.built-in-library-has-one-name`
- Tests: `test_index_build_failure_is_a_failed_job.py` in fichero-server/tests/unit/search/ (to write)
- Size: S

#### Step 2.7 — Related terms and related documents (#4604, #4606)
- Behaviours: `search.query-expansion-related-terms`, `search.find-related-documents`
- Tests: `test_related_terms_and_documents.py` in fichero-server/tests/unit/search/ (to write)
- Size: M

#### Step 2.8 — Passages and the graph in one ranking (#1833, #1824)
- Behaviours: `search.passage-chunking-kg-fusion-ranking`, `search.unify-retrieval-as-one-index`
- Tests: `test_one_ranking_over_passages_and_graph.py` in fichero-server/tests/unit/search/ (to write)
- Depends on: 1.10
- Size: M

#### Step 2.9 — One search across the open libraries (#4110)
- Behaviours: `search.all-libraries-fanout`, `search.all-libraries.rows-say-their-library`
- Tests: `test_all_libraries_fanout.py` in fichero-server/tests/unit/search/ (to write)
- Size: M

#### Step 2.10 — Reading tools: concordance, the vector-space view, the Reader's graph view (#1812, #878)
- Behaviours: `search.corpus-linguistics-tools`, `search.vector-space-visualization`, `search.reader-graph-view-restored`
- Tests: `test_kwic_concordance.py` in fichero-server/tests/unit/search/ (to write), `VectorSpaceViewTests.swift` in fichero/Tests/Unit/general/Views/ (to write)
- Size: M

#### Step 2.11 — A real archive search seen in the app closes the residue issues (#4604, #4236, #4118, #4119, #4114)
- Behaviours: `search.residue-issues-stay-open`
- Tests: fichero-server/tests/unit/api/test_routes_search.py
- Depends on: 2.10
- Size: S

### Stage 3 — The 2026-11-28 review: every leg honest, the doors alike, narrowing

#### Step 3.1 — The parser reads whole words and the request refuses what it does not know (#4604)
- Behaviours: `search.syntax.prefix-is-a-whole-word`, `search.filter.unknown-key-is-refused`, `search.syntax.every-scope-keeps-its-kind`
- Tests: fichero-server/tests/unit/search/test_search_query_parser.py, `test_unknown_filter_key_is_refused.py` in fichero-server/tests/unit/search/ (to write), `test_each_scope_word_keeps_its_kind.py` in fichero-server/tests/unit/search/ (to write)
- Size: S

#### Step 3.2 — Scope, exclusion and permission hold in every leg and every route (#6781, #4580)
- Behaviours: `search.scope.every-leg-obeys-it`, `search.excluded.no-leg-returns-it`, `search.acl.every-search-route-filters`
- Tests: `test_scoped_search_legs_stay_in_scope.py` in fichero-server/tests/unit/search/ (to write), `test_excluded_page_is_in_no_leg.py` in fichero-server/tests/unit/search/ (to write), `test_every_search_route_filters_denied_pages.py` in fichero-server/tests/unit/security/ (to write)
- Size: M

#### Step 3.3 — The same search through the CLI, the agent's action and MCP; routes nobody calls (#2571)
- Behaviours: `search.doors.cli-says-what-the-route-says`, `search.doors.the-agents-search-is-the-same-search`, `search.doors.same-result-through-every-door`, `search.doors.routes-nobody-calls-are-wired-or-gone`
- Tests: `test_cli_search_flags_reach_the_route.py` in fichero-cli/tests/ (to write), `test_search_query_action_matches_the_route.py` in fichero-server/tests/unit/api/ (to write), `test_search_same_through_every_door.py` in fichero-server/tests/integration/ (to write), `test_search_routes_have_a_caller.py` in fichero-server/tests/unit/api/ (to write)
- Depends on: 3.1
- Size: M

#### Step 3.4 — The asked order is the order; a failure and an empty result say what happened (#3309, #5315)
- Behaviours: `search.results.sort-is-the-whole-result`, `search.failure.a-failed-leg-is-named`, `search.failure.in-words-with-try-again`, `search.results.empty-says-what-next`
- Tests: `test_search_sort_orders_the_whole_result.py` in fichero-server/tests/unit/search/ (to write), `test_a_failed_leg_is_named_in_the_response.py` in fichero-server/tests/unit/search/ (to write), `SearchFailureStateTests.swift` in fichero/Tests/Unit/general/Views/Shell/ (to write), `SearchEmptyStateTests.swift` in fichero/Tests/Unit/general/Views/Library/ (to write)
- Size: M

#### Step 3.5 — The field: arrows into the results, what it understood, leaving a search, Everywhere (#6729, #4604)
- Behaviours: `search.results.arrow-keys-from-the-field`, `search.syntax.the-field-says-what-it-understood`, `search.scope.a-new-folder-reruns-or-ends-it`, `search.scope.everywhere-only-when-it-is`
- Tests: `SearchKeyboardTests.swift` in fichero/Tests/Unit/general/Views/Shell/ (to write), `SearchUnderstoodLineTests.swift` in fichero/Tests/Unit/general/Views/Shell/ (to write), `SearchAndSidebarSelectionTests.swift` in fichero/Tests/Unit/general/Views/Shell/ (to write), fichero/Tests/Unit/general/Views/Library/SearchScopeTests.swift
- Depends on: 2.1
- Size: S

#### Step 3.6 — Every pane's filter alike: what it matches, that it is on, where it is kept (#4374, #7102, #5280)
- Behaviours: `search.pane-filter.narrows-its-own-pane`, `search.pane-filter.matches-what-the-row-shows`, `search.pane-filter.shows-it-is-filtered`, `search.pane-filter.kept-per-pane`, `search.pane-filter.stays-when-the-selection-changes`
- Tests: `PaneFilterNarrowsItsOwnPaneTests.swift` in fichero/Tests/Unit/general/Views/Components/ (to write), `PaneFilterFieldTests.swift` in fichero/Tests/Unit/general/Views/Components/ (to write), `PaneFilterStateTests.swift` in fichero/Tests/Unit/general/Views/Components/ (to write), fichero/Tests/Unit/general/Views/Library/LibraryFilterSearchKeyTests.swift
- Size: M

#### Step 3.7 — A row says how it was found in every view; names and statements are rows that open their sources (#4604, #4119, #6770)
- Behaviours: `search.results.hit-facts-in-every-view`, `search.results.a-meaning-only-row-says-so`, `search.results.grouped-by-document`, `search.name-and-statement-hits-are-their-own-rows`, `search.kg.a-hit-lists-every-source`
- Tests: `SearchHitFactsInEveryViewTests.swift` in fichero/Tests/Unit/general/Views/Library/ (to write), fichero/Tests/Unit/general/Models/SearchRowHitsTests.swift, `SearchResultGroupingTests.swift` in fichero/Tests/Unit/general/Views/Library/ (to write), `test_kg_hit_carries_its_pages_and_segments.py` in fichero-server/tests/unit/api/ (to write)
- Depends on: 1.7
- Size: M

#### Step 3.8 — The engine narrows by tag, star, flag, kind, language and attribute, before the cut (#4604)
- Behaviours: `search.filter.by-tag-star-and-flag`, `search.filter.by-kind-and-language`, `search.filter.by-attribute`
- Tests: `test_search_narrows_by_tag_star_and_flag.py` in fichero-server/tests/unit/search/ (to write), `test_search_narrows_by_kind_and_language.py` in fichero-server/tests/unit/search/ (to write), `test_search_narrows_by_attribute.py` in fichero-server/tests/unit/search/ (to write)
- Depends on: 3.1, 3.2
- Size: M

#### Step 3.9 — Narrowing in the app: one grammar of tokens, a date, a name, from a pane's filter to search (#4604, #3309, #1789)
- Behaviours: `search.filter.tokens-are-one-grammar`, `search.filter.by-written-date`, `search.filter.combined-and-removable`, `search.pane-filter.sends-its-text-to-search`, `search.kg.a-name-narrows-the-items`
- Tests: `test_filter_tokens_one_grammar.py` in fichero-server/tests/unit/search/ (to write), `FilterTokenGrammarTests.swift` in fichero/Tests/Unit/general/Views/Library/ (to write), `SearchDateTokenTests.swift` in fichero/Tests/Unit/general/Views/Library/ (to write), `SearchFilterTokensTests.swift` in fichero/Tests/Unit/general/Views/Library/ (to write), `PaneFilterSendsToSearchTests.swift` in fichero/Tests/Unit/general/Views/Library/ (to write), `EntityAsFilterTokenTests.swift` in fichero/Tests/Unit/general/Views/Library/ (to write)
- Depends on: 3.6, 3.8
- Size: M

#### Step 3.10 — A saved search is audited, filed like a folder, and live (#4114)
- Behaviours: `search.saved.every-change-is-audited`, `search.saved.sits-where-it-is-filed`, `search.saved.is-a-live-folder`
- Tests: fichero-server/tests/unit/api/test_routes_savedsearch_actions.py, fichero/Tests/Unit/general/Models/SidebarSearchTypesTests.swift, `test_saved_search_count_and_validation.py` in fichero-server/tests/unit/api/ (to write)
- Depends on: 1.12
- Size: M

#### Step 3.11 — Three open speed issues: pages without vectors, reads per result, typing in the field (#6897, #6898, #6914)
- Behaviours: `search.scale.pages-without-vectors-are-indexed`, `search.scale.one-read-per-result-page`, `search.field.typing-redraws-the-field-only`
- Tests: fichero-server/tests/perf/test_search_workload_perf.py, fichero-server/tests/unit/search/test_search_reads_only_the_rows_it_needs.py, `ToolbarSearchTextIsNotRootStateTests.swift` in fichero/Tests/Unit/general/Views/Shell/ (to write)
- Depends on: 1.3
- Size: M

### Stage 4 — Search mode, smart folders in the Inspector, hits in every view (#7206)

Section S's lines, one landing a step. Each step's issue is to be filed in milestone `search`, citing #7206; until then
the step cites #7206.

#### Step 4.1 — Every text hit names its segments, as a typed field (#7206, #7203)
- Behaviours: `search.hits.name-their-segments`
- Tests: `test_text_hit_names_its_segments.py` in fichero-server/tests/unit/search/
- Depends on: 3.2
- Size: S

#### Step 4.2 — The scope: four choices, This Project first, a choice stays, it follows the sidebar, the field names it (#7206)
- Behaviours: `search.scope.default-is-the-project-and-a-choice-stays`, `search.scope.four-choices`, `search.scope.follows-the-selection`, `search.scope.the-field-names-it`
- Tests: `SearchScopeChoiceStaysTests.swift` in fichero/Tests/Unit/general/Views/Library/ (to write), `SearchScopeSelectionTests.swift` in fichero/Tests/Unit/general/Views/Library/ (to write), `SearchScopeFollowsSelectionTests.swift` in fichero/Tests/Unit/general/Views/Shell/ (to write), `SearchFieldNamesItsScopeTests.swift` in fichero/Tests/Unit/general/Views/Library/ (to write)
- Depends on: 3.5
- Size: M

#### Step 4.3 — Search mode: the Items list, its own view, the breadcrumb, leaving returns to the folder (#7206)
- Behaviours: `search.mode.items-list-always-shows`, `search.mode.keeps-its-own-view`, `search.mode.breadcrumb-says-search-scope-and-query`, `search.mode.leaving-restores-the-folder-view`
- Tests: `SearchModeShowsItemsTests.swift` in fichero/Tests/Unit/general/Views/Shell/ (to write), `SearchModeViewTests.swift` in fichero/Tests/Unit/general/Views/Shell/ (to write), `SearchModeBreadcrumbTests.swift` in fichero/Tests/Unit/general/Views/Shell/ (to write), `SearchModeLeaveRestoresTests.swift` in fichero/Tests/Unit/general/Views/Shell/ (to write)
- Depends on: 4.2
- Size: M

#### Step 4.4 — Save as Smart Folder, and the smart folder edited in the Inspector (#7206, #4114)
- Behaviours: `search.saved.one-action-saves-a-smart-folder`, `search.saved.edited-in-the-inspector`
- Tests: `SaveAsSmartFolderTests.swift` in fichero/Tests/Unit/general/Views/Shell/ (to write), `SmartFolderInspectorTests.swift` in fichero/Tests/Unit/general/Views/Inspector/ (to write)
- Depends on: 3.10, 4.3
- Size: M

#### Step 4.5 — The hits marked on the Source page, in the Inspector and in the segments view, and cleared with the search (#7206, #7203)
- Behaviours: `search.hits.source-page-marks-the-segments`, `search.hits.inspector-marks-the-segments`, `search.hits.segments-view-shows-the-hits`, `search.hits.clear-with-the-search`
- Tests: `SourcePageSearchHitMarksTests.swift` in fichero/Tests/Unit/general/Views/Preview/ (to write), `InspectorSearchHitMarksTests.swift` in fichero/Tests/Unit/general/Views/Inspector/ (to write), `SegmentsSearchHitsFacetTests.swift` in fichero/Tests/Unit/general/Views/Source/ (to write), `SearchHitMarksClearTests.swift` in fichero/Tests/Unit/general/Views/Shell/ (to write)
- Depends on: 2.2, 4.1
- Size: M

#### Step 4.6 — Find Next and Find Previous step through the hits (#7206, #7203)
- Behaviours: `search.hits.next-and-previous`
- Tests: `SearchHitStepTests.swift` in fichero/Tests/Unit/general/Views/Shell/ (to write)
- Depends on: 4.5
- Size: S

### Stage 5 — The kinds of search in one request, saved and timed (#7207)

Section T's lines, one landing a step. Each step's issue is to be filed in milestone `search`, citing #7207; until then
the step cites #7207.

#### Step 5.1 — One request carries every kind, typed, and says what each part held (#7207)
- Behaviours: `search.kinds.one-request-carries-every-kind`
- Tests: `test_search_request_carries_every_kind.py` in fichero-server/tests/unit/search/ (to write)
- Depends on: 3.1, 3.8
- Size: M

#### Step 5.2 — Segment conditions: kind, reading, confidence, flagged (#7207)
- Behaviours: `search.segment.by-kind-reading-and-confidence`
- Tests: `test_search_by_segment_conditions.py` in fichero-server/tests/unit/search/ (to write)
- Depends on: 4.1, 5.1
- Size: M

#### Step 5.3 — Keyword search reads notes, annotations and tag names (#7207)
- Behaviours: `search.keyword.notes-annotations-and-tags`
- Tests: `test_search_matches_notes_annotations_and_tags.py` in fichero-server/tests/unit/search/ (to write)
- Depends on: 3.2, 5.1
- Size: M

#### Step 5.4 — Facets count the whole result, and a count is a narrowing (#7207)
- Behaviours: `search.kinds.facets-count-the-whole-result`
- Tests: `test_search_facets_count_the_whole_result.py` in fichero-server/tests/unit/search/ (to write), `SearchFacetsHeaderTests.swift` in fichero/Tests/Unit/general/Views/Shell/ (to write)
- Depends on: 5.1
- Size: M

#### Step 5.5 — A smart folder keeps each kind in its own field, edited in the Inspector (#7207, #4114)
- Behaviours: `search.saved.each-kind-its-own-field`
- Tests: `test_saved_search_keeps_each_kind.py` in fichero-server/tests/unit/search/ (to write), `SmartFolderKindsInspectorTests.swift` in fichero/Tests/Unit/general/Views/Inspector/ (to write)
- Depends on: 4.4, 5.1
- Size: M

#### Step 5.6 — Every kind holds its budget at 50,000 pages (#7207)
- Behaviours: `search.kinds.each-holds-its-budget`
- Tests: `test_search_kinds_budget_perf.py` in fichero-server/tests/perf/ (to write)
- Depends on: 1.3, 5.2, 5.3, 5.4
- Size: S

## Behavior counts

150 behaviors (2026-12-03, after section T for #7207 added 1 PARTIAL and 5 GAP): **17 OK, 49 PARTIAL, 63 GAP, 21 BROKEN.** After section S for #7206 (8 PARTIAL and 8 GAP): 144 (17 OK, 48 PARTIAL, 58 GAP, 21 BROKEN). On 2026-11-28, after the review: 128 (17 OK, 40 PARTIAL, 50 GAP, 21 BROKEN). Before the review: 84 (15 OK, 28 PARTIAL, 27 GAP, 14 BROKEN).

## Redirect, not folded here

- **#3309** (document date attribute + extraction → sort library & search by date) —
  **redirected to `source/historical-text-normalization.md`**, which already owns this exact ground
  (`histnorm.dates.jdn-core`, `histnorm.dates.wired-at-import`, `histnorm.dates.search-and-
  sort`, citing #3309 itself). Not re-litigated here; this spec's own search-view sort control
  reads whatever that spec's JDN columns provide.

## Fold record for the 12 + 1 issues (Pass 2 — executed 2026-09-19)

All by NUMBER, re-pulled fresh before executing: #17 held exactly the same 9 issues, #186 the
same 2, #129 the same 1 — no drift since Pass 1. 11 issues moved onto #319, plus #4236 (which
had been waiting on this spec since the `library-view-modes` fold); #3309 stayed on #129,
redirected elsewhere per above. **#17 ("Search View") and #186 ("Search View - Engine") both
reached zero open issues and were closed.** #129 ("Search View - Saved Searches") retains 1
open issue (#3309) and was not closed. No issue was closed by this pass — every "already built"
finding was posted as GitHub-comment evidence with "Left OPEN; not closing myself."

**Moved onto #319, each now backing a named behavior above:**
- #878 → `search.vector-space-visualization`
- #1782 → `search.exact-match-boost`
- #1812 → `search.corpus-linguistics-tools`
- #1824 → `search.unify-retrieval-as-one-index`
- #1833 → `search.passage-chunking-kg-fusion-ranking`
- #4114 → `search.smart-folders-as-sidebar-folders`
- #4118 → `search.four-leg-response` (OK half) + `search.images-artifacts-as-first-class-
  results` (PARTIAL half). **Verify-close comment posted**, naming `TestEnhancedSearch`/
  `TestHonestCounts`; stays OPEN — the images-as-first-class mapping specifically was not
  independently confirmed.
- #4119 → `search.real-relevance-signal-exists`
- #4236 → `search.zero-results-for-visible-text` — the ONE new behavior this pass adds,
  tagged BROKEN, stating only what is known: a search can return 0 results for text the
  Inspector shows for the same document; the cause is undiagnosed; the issue's own three
  candidates (scope, case sensitivity, page-child text not indexed) need different fixes and
  none is picked here. Diagnosis is separate, follow-up work against a real test library.
- #4395 → `search.embedding-failure-honesty`. **Verify-close comment posted**, naming the
  `EmbedOutcome` fix and its own code comment citing this issue; stays OPEN — the
  "fail loudly on infrastructure failure" and recoverable-re-embed (#4302) asks were not
  independently re-verified.
- #4604 → `search.native-toolbar-field`, `.query-syntax-prefixes`, `.query-expansion-related-
  terms`, `.results-render-as-library-nodes`, `.click-result-to-highlighted-region`,
  `.vector-space-visualization`, `.smart-folders-as-sidebar-folders`, `.reader-graph-view-
  restored`. **Verify-close comment posted**, naming the FIELD & SCOPES and RESULTS sections as
  built (with test classes) and the NAVIGATION section's own "big missing feature" framing as
  still not built; stays OPEN.
- #4606 → `search.find-related-documents`. **Scope-narrowing comment posted** (not a
  verify-close): the engine endpoint and an Inspector-tab UI both exist, but not the
  COLUMN-VIEW surfacing this issue specifically asked for — a different surface, same data.

**Redirected, not moved:**
- #3309 → `source/historical-text-normalization.md` (see above); left on #129.

**Milestones closed**: #17 ("Search View", 61 closed / 0 open), #186 ("Search View - Engine",
6 closed / 0 open).

## Rulings

- **2026-10-04 (#5315):** a failed full-text index build is never only a log line: it shows as a
  failed job in Activity and in the project's health, each with Retry
  (`search.index-build-failure-is-a-failed-job`).
- **2026-11-28 (manager):** a scope word restricts the results to its kind; `entities:X` returns names only and the
  graph step does not run under it (`search.graph.scope-keeps-its-kind`). Whether that holds for every scope word is
  `search.syntax.every-scope-keeps-its-kind`.

## Future (ideas, not scheduled)
- (#4167, closed as not planned) Index documents, entities and notes into system Spotlight via App Intents and CoreSpotlight with deep links; depends on view URLs (#4171). What is taken from the system's index instead is in "Set beside the system's own semantic index", under Measurements.

## Record: the grounding of 2026-09-19 and the app as read on 2026-11-20

**The field and its scopes are built as the app's ONE native toolbar search** —
`ContentView+ToolbarSearch.swift`'s own comment states the history directly: "The hand-rolled
magnifier+TextField lozenge (#4604) is gone... use the default one." The SYSTEM toolbar search
item (`.searchable` + `.searchToolbarBehavior(.minimize)` on iOS) carries the field, collapsing
to a magnifier and expanding on click (Mail-style); Ask/Keyword survive as native
`.searchScopes`, shown only while the field is presented; the Hybrid/Semantic/Full-Text
retrieval METHOD lives in the results bar's own Options menu, a separate control from the
Ask/Keyword scope. This is the single `.searchable` registration in the window, guarded against
the app's own duplicate-identifier crash class by `ToolbarDuplicateRegistrationGuardTests`.

**The engine's search response is genuinely a four-leg, honesty-first contract**
(`api/routes/search/core.py`'s `enhanced_search`, `SearchResponse`): `results` (documents),
`entity_hits`, `claim_hits` (the exact `SearchClaimHit` type this spec's own brief named,
carrying `provenance_kind`), and `artifact_hits` — four peer legs, not a document search with
sidebars. `legs: dict[str, int]` reports which retrievers ran and how many hits each contributed
("semantic": n, "fulltext": n, "kg": n); `weak_semantic_only` flags when the only evidence is a
weak cosine neighbor with no literal or graph support, specifically so the UI can say "no
literal matches; showing closest pages" instead of dressing a fused rank up as confidence;
`compiled_query`/`compilation_error` return what an LLM-assisted query compilation actually
produced (or why it failed), never hidden — the AI-as-instrument north star applied to search
itself. `rendered_total` vs `total_results` are two deliberately different fields (documented in
the model itself, #4403/#4113) so a UI header can answer "how many things am I looking at?"
without conflating it with pre-pagination counts.

**Search hits become ordinary Library rows** — `LibraryView`, `LibraryToolbarState`, and
`DocumentStore` all treat a "transient search" as the active row set (`documents` under a
transient search IS the hit set, per `LibraryView+Insets.swift`'s own comment), not a separate
results screen. Pinned: `SearchResultsReachEveryViewModeTests`
(`testDatasetRenderersScopeTheirQueryToTheSearchHits`,
`testAnEmptyHitScopeMatchesNothingRatherThanEverything`,
`testTheClientSendsTheHitScopeThrough`, `testSubmittingASearchReleasesAPinnedLibraryScope`).

**Saved searches are a full audited action**, not a bolt-on: `save_search`/`update`/`delete`/
`reorder`/`duplicate` all route through the action registry with undo/redo. (*Correction 2026-11-28:* the five actions are registered, but only the save route calls the registry; the update, delete, duplicate and reorder routes call the code directly (`fichero-server/src/fichero_server/api/routes/search/core.py:2014`) and write no audit row: `search.saved.every-change-is-audited`.) Pinned:
`test_routes_savedsearch_actions.py`'s `TestSavedSearchSaveAction` (audit-emit,
undo-then-redo-recreates), `TestSavedSearchUpdateAction` (undo-then-redo-reapplies). Mounted in
the sidebar (`SidebarView.swift` references `SavedSearch`).

**A related-documents endpoint exists**: `GET /documents/{doc_id}/related`
(`api/routes/document/documents.py:1642`; at line 2334 on 2026-11-28), two merged legs (entity co-occurrence + semantic
similarity, `#4120`), each leg degrading independently on failure (logged, never a 500 —
"relatedness is best-effort context"). A `DocumentInspectorRelatedTab.swift` mounts related
documents in the Inspector — a different surface than #4606's own ask (column-view surfacing),
but the underlying capability and an app surface for it both exist.

**Embedding-failure honesty (#4395) is substantially fixed, not merely claimed**: `Database.
embed()`'s exception handler (`db/__init__.py:~4774-4788`) now returns an `EmbedOutcome` object
(`embedded`, `reason`, `document_id`, `error`) instead of a bare bool — the object's own comment
cites #4395 directly: "the bool alone cannot distinguish 'this document has no embeddable text'
... from 'the embedding model could not be loaded'... The outcome now carries its reason so a
caller can count and report causes." The import summary reads `last_embed_outcome` and reports
an `embedded` count (`ingest.py:~843,882`). **Not independently re-verified this pass**: whether
an infrastructure-level failure (the model itself unavailable) actually STOPS the import loudly,
versus continuing to embed-and-count silently document-by-document — the issue's second ask
("fail loudly on infrastructure failure, don't treat it as partial success") needs a closer
read of the calling loop before it can be called fully resolved.

Read from the Swift code, 2026-11-20; not run. One field: the toolbar's search field on the Mac
(`ToolbarSearchField`), the system search field on iPad and iPhone. Its menu holds Interpretation (Ask,
Keyword), Search Type (Full Text; Semantic, which sends hybrid and is the default; Semantic + Graph,
offered once names have been reviewed), and Search Scope (This Project, This Folder). Return runs it;
Escape clears it. Results replace the Library's rows, 50 at a time with a Load 50 more button; a row
shows how it was found (exact, entity, claim, graph), a percentage, and a snippet with the words lit;
the bar above says how many, from which legs, what was really searched, and when nothing matched as
written. Selecting a row opens the page in the Reader at the passage (by character offsets) and lights
the same words on the image; there is no region box and no page heat map. Save Search puts the search in
the sidebar; clicking it runs it again.

## Decisions

- undated: Decision with no spec home or a partial one: The staged search plan (deleted SEARCH_PLAN 2026-08-19 and search-s2-implementation-plan, b6e91e7476): ui/search.md cites a plan; per-stage decisions not verified; hand both to spec-app-search. Phase 4. (moved from the master plan of 2026-11-28, §15.1 row 13, #8514)
