# View choosers review: how a person chooses which version of a page they see (2026-11-28)

Scope set by the owner on 2026-11-28: "it's not really clear where they're chosen; they're all at the top; maybe the
bottom makes more sense". This is a review and a proposal. It changes no app or engine code. The pane head is the
owner's own work (the master plan of 2026-11-28 (folded into the specs' Decisions, #8514), section 3.8 item 15 and question 22), so the build plan in
section 5 waits for the owner's answers and files no build step.

Read at `origin/integration` af8624c044. Every `path:line` below is from that tree.

The seven choices, and the name this review uses for each:

| Choice | Name here | What it is in the engine |
|---|---|---|
| Rendition | **image** | a `Rendition` row of the page, or the editor's chain |
| Layout | **layout** | a segment pass (a run's, an import's or a person's set of regions and lines) |
| Layout order | **order** | a `ReadingOrder` of kind as-written or named |
| Flow | **flow** | a `ReadingOrder` of kind flow, which may continue on other pages |
| Reading level | **level** | graphemic, as written, expanded, regularised, modernised (ruled 2026-10-10) |
| Reading | **reading** | which reading of a line at that level: a model's, a step's, a person's |
| Translation | **translation** | a reading of kind `translation` with a language tag |

The brief's words "original/diplomatic, corrected, normalised, modernised" map onto the engine's five levels like this:
diplomatic is *graphemic* or *as written*; normalised is *regularised* (the alias is in
`fichero-server/src/fichero_server/models/readings.py:112-117`); modernised is *modernised*. "Corrected" is not a
level: a correction is a new **reading** at the same level (`source.reading.corrections-are-new`).

## 1. Questions for the owner

Each has a recommendation. Sections 3 and 4 give the reasons and the sketches.

1. **Where do the choosers live: the bottom bar (option A), one chip in the head (option B), or the Inspector (option
   C)?** Recommended: **A, the bottom bar.** The bar's left side is empty in Source, Reader and Segments under the
   2026-11-13 ruling (`panes.bar.one-filter-and-options-component`), and that ruling already puts the order picker and
   Translation at the bottom.
2. **Are the choices linked across panes?** Recommended: **yes, one page view per window.** Every pane showing a page
   follows the window's choice of layout, order or flow, level and translation. A pane leaves the link with **Show
   Separately** in any chip's menu, and its chips then carry a mark. The image is the one exception: it stays per
   pane, because only Source draws it. This refines ruling 10 of 2026-11-13 ("picking an order in the Reader: the
   pane only"): the order shown would be the window's unless the Reader is shown separately. The other half of
   that ruling stands: the page order is chosen in the Inspector.
3. **Does choosing what a pane shows ever change what counts?** Recommended: **no.** A chip changes what is seen and
   nothing else. What counts (the image steps read, the working pass, the page order, the working text, the
   reading that counts) is set in the Inspector as an audited action with ⌘Z, as today for Make This Count and
   Make Working. Each chip's menu marks the default and ends with **Make This the Default…** as a second door to
   the same action.
4. **Does one shown level per window (`source.editor.levels-shown-side-by-side-and-switched`, 2026-11-08) still
   stand?** Recommended: **yes, as the linked default**, with Show Separately giving the "working text | modernised |
   translation" columns the owner asked for on 2026-11-08 in two or three Readers. Compare Levels stays the
   line-by-line way.
5. **Is the translation its own chip, or one entry in the level chip?** Recommended: **its own chip, shown only when
   the page has a translation**, labelled with the language ("English"). A translation is a different kind of
   reading and has a language; a level has none.
6. **Is the flow its own chip?** Recommended: **no; it is a section of the order chip's menu**, as the picker lists
   flows today (`Views/Components/ReadingOrderPicker.swift:44-52`). A flow is an order that crosses pages.
7. **Input reading of a step run on segments (#7112): where is it chosen?** Recommended: **in the run, not in a
   pane.** Run Step ▸ keeps its one-click entries, which read each line's current reading (the engine's default
   today, section 2.9), and gains a last entry **Run with Another Reading…** that opens a sheet with one line
   "Reads: the current reading ▾". Activity and the new reading say which reading was read.
8. **What does a fresh page show, and what carries from page to page?** Recommended: **a fresh window shows what
   counts** (for the image, the one the steps read, `media/current_image.current_page_image`, so the segments lie over
   the pixels they were measured on). **Stepping to another page carries the choices that are kinds** (the level, the
   translation's language, the image's kind) **and not the ones that are one page's own** (the layout, the order).
   Nothing carries to another window or launch except a saved workspace, so today's one global key
   (`preview.stickyRenditionRole`) is dropped.
9. **On iPhone, where there is no room for four chips?** Recommended: **one summary chip in the bottom bar that
   opens a sheet with the same rows.** iPad draws the chips as the Mac does.
10. **May this review's new lines supersede the head placement in `panes.chrome.head-keeps-only-what-moves` ("a
    page's rendition choice" on the head's left) and in `panes.head.one-menu-button` ("the order picker" on the left,
    Order ▸ under Pane options)?** Recommended: **yes, once question 1 is answered A.** Until then both lines stand
    unchanged and the new lines are tagged as proposals.

## 2. Inventory

App paths are relative to `fichero/fichero/`; engine paths to `fichero-server/src/fichero_server/`. "Lost" means the
state is a view's `@State` and is gone when the view is.

### 2.1 Where the bars are today

| Pane | Head (top) | Bottom bar |
|---|---|---|
| Source (the Preview kind) | `PaneHead`; left: the Read / Segments / Image chooser, up, ‹ › and the page count (`Views/Shell/PaneHead/PreviewHeadControls.swift:14-87`); right: zoom controls, full screen, image ▲▼, the **Renditions** menu, the **Pass** menu (`:96-113`) | `ReaderToolbar` in its quiet style: **What to show** (nine layer switches) and a Filter menu whose one entry is a disabled "No filters yet" (`Views/Reader/ReaderToolbar.swift:239-321`) |
| Reader | `PaneHead`; left: the lens menu with a **Showing ▸** submenu; right: table export, try controls, the **Pass** menu (`Views/Reader/Page/ReadingPaneView.swift:468-502`) | none |
| Segments | `PaneHead`; left: List / Strip / Grid with Show in Rows and **Other Readings**; right: Flagged and Proposed Matches (`Views/Segments/SegmentsPaneView.swift:227-294`) | `SegmentsFilterBar`: kinds, a Reading filter, Flagged, Low Confidence (`Views/Segments/SegmentsFilterBar.swift:6`) |
| Items (Library) | `PaneHead` | Metadata, Sort, Filter (`Views/Library/LibraryView+MiniToolbar.swift:89-107`) |
| Inspector | tabs | none |

The Metadata, Sort, Filter trio the owner names is the Items pane's bar. Source's bar has no Sort and an empty Filter;
the Reader has no bar. The one shared bar of `panes.bar.one-filter-and-options-component` (2026-11-13) is not built.

### 2.2 Image (rendition)

| | |
|---|---|
| Choosers | Source head, right: ▲▼ steppers (`Views/Shell/PaneHead/PreviewHeadControls.swift:138-162`) and the Renditions menu, labelled with the current image's name (`:195-220`). Also ↑ ↓ when the image cannot pan (`Views/Preview/ImageViewer/ZoomableImagePreviewMac.swift:552-577`) and a vertical swipe (`Views/Preview/ImageViewer/CursorTracking/SiblingSwipeScrollView.swift:99`). The breadcrumb names the image, on a pinned pane only (`Views/Shell/ContentView/Layout/ContentView+PreviewPaneHead.swift:182-188`). |
| State and scope | `@State var renditionIndex` per Source pane, lost, reset on every page (`ZoomableImagePreviewMac.swift:251`, `ZoomableImagePreviewMac+Renditions.swift:79-80`). The KIND last chosen is kept in one UserDefaults key for every window, pane and library: `preview.stickyRenditionRole` (`ZoomableImagePreviewMac+Renditions.swift:122`, written at `:228` and `:270`). |
| Who follows | Source's own box overlay only (`+Renditions.swift:133-184`). The Reader's and Segments' line pictures take no image (`Models/ReaderLines.swift:163`). |
| Default shown | the sticky kind; else edited, background removed, enhanced; else the engine's first, which is the primary (`+Renditions.swift:10-30`). |
| PDF | none: the head is handed an empty list (`Views/Preview/PDFViewer/PDFPageWithToolbar+HeadChrome.swift:26-28`). |
| iPhone and iPad | **no chooser and no state**: `Views/Preview/ImageViewer/ZoomableImagePreviewIOS.swift` never reads a rendition. |
| Menu bar | none. |

### 2.3 Layout (pass)

| | |
|---|---|
| Choosers | the **Pass** menu, labelled with the pass shown, only when a page has two or more passes (`Views/Components/Menus/PassPickerMenu.swift:17-43`): in the Source head (`PreviewHeadControls.swift:112`) and the Reader head (`ReadingPaneView.swift:498`). |
| State and scope | `SegmentStore.pickedPassByDocument` (`Models/SegmentStore.swift:32`, `:187-192`): one value per page for the whole library, so every window and pane; in memory, lost on quit. |
| Who follows | Segments (`Views/Segments/SegmentsPaneView.swift:47-57`), the order lists (`Views/Components/ReadingOrderList.swift:322-324`), the Reader's Lines (`Models/ReaderLines.swift:14`), Source (`Models/SegmentDisplay.swift:28`). The Reader's Content text does not: it is the engine's page text, from the working pass. |
| Default shown | nil, meaning the engine's working pass (`Models/Segments/PassChoice.swift:15-18`). |
| Setting the default | Inspector › Making › **Make Working** (`Views/Inspector/Source/Sections/InspectorMakingSection.swift:43`), the audited `pass.choose_working`. |
| Other things that change the layout drawn | selecting an artifact anywhere (an Inspector row, a Library table row) puts its pass first in Source alone (`FocusedArtifact.shared`, `Models/SegmentDisplay.swift:97-99`); the order picker's "From other passes" section shows another pass's order without changing the pass shown (`Views/Components/ReadingOrderPicker.swift:44-48`). |
| Segments pane | no Pass menu of its own (`SegmentsPaneView.swift:268-294`): it follows a choice it cannot show. |
| iPhone | the Reader page has the Pass menu; the Source page has no head, so none (`Views/Shell/ContentView/Layout/Compact/ContentView+CompactItemPages.swift:61`). |

### 2.4 Order and flow

| | |
|---|---|
| Choosers | the order menu with Previous / Next at the top of every order list (`Views/Components/ReadingOrderPicker.swift:42-68`), mounted three times: the Segments pane (`SegmentsPaneView.swift:129`), Inspector › Source › Order (`Views/Inspector/Source/SourceSectionView.swift:79`), and the segment Inspector's Order section (`Views/Inspector/Source/SegmentInspectorView.swift:181`). Flows are entries of the same menu, with New Flow… and Continue a Flow Here (`ReadingOrderPicker.swift:51`, `:179-197`). |
| State and scope | `ReadingOrderStore.orderId`, ONE STORE PER LIST (`ReadingOrderList.swift:157`, `SegmentsPaneView.swift:167`), lost, reset to the shown pass's as-written order on every page (`Models/ReadingOrderStore.swift:83-112`). |
| Who follows | Source's shading and order numbers read `SegmentStore.orderShownByDocument` (`Models/SegmentDisplay.swift:29`), which whichever list drew last writes (`ReadingOrderList.swift:170-174`, `Models/SegmentStore.swift:195-199`). The Reader follows none: its text is in the engine's order and its line moves load their own store (`Views/Reader/Knowledge/DocumentKGWebPaneCoordinatorMacOS.swift:567`). No pane follows a flow onto the next page, except Next in Order. |
| Default | the working pass's as-written order. The engine's order row has no "this is the page order" field, so a choice cannot be kept (`source.editor.orders.the-page-order-is-chosen-and-badged`, a gap). |
| Source and Reader | **no chooser at all.** Source shades by an order chosen in another pane or the Inspector; the Reader's is specified and unbuilt (`reader.order.switchable`). |
| Menu bar | Page › Segments has Move ▸ and Create Named Order (`App/Menus/FocusedCommands/ItemVerbs/FocusedCommandButtons+LineVerbs.swift:113-156`); nothing chooses the order shown. |

### 2.5 Level

| | |
|---|---|
| Choosers | **none, in any pane or window, on any platform.** |
| Where it is shown, read-only | the Reader's Lines label on each line, "<who> · <level, else as written>" (`Models/ShownReadingLabel.swift:32`); the versions list under a line's triangle (`Views/Reader/Page/Lines/ReaderLineVersions.swift:38-44`); the Inspector's reading rows, "level X" (`Views/Inspector/Source/Sections/InspectorTextSection.swift:112`). |
| State | none. A head title that names the level is written and has no caller in the app: `PaneTitleForms.init(lens:makers:level:basis:)` (`Models/PaneTitleForms.swift:31`); the Reader head uses the form with no level (`Views/Reader/Page/ReadingPaneView.swift:452`). |
| What every pane shows | the reading that counts at as written. The Reader's page view cannot ask for another: its route takes `pages`, `representation`, `artifact_id`, `compare_types` (`Views/Reader/Knowledge/DocumentKGWebPane+Route.swift:23-76`). |
| Near misses | the full-screen reader's **Diplomatic** is not a level: it is the page's stored text (`Views/Reader/Page/Immersive/ImmersiveReaderView+Controls.swift:14`). Set Up's "Into what" chooses the levels a run WRITES, four of the five, default expanded (`Views/Onboarding/RecipeSetupPlanFields.swift:41-50`, `Models/RecipeSetupAnswers.swift:237`); the engine's own default for that question is as written (`recipes/stages.py:109`). |

### 2.6 Reading

| | |
|---|---|
| Choosers of what COUNTS | Inspector › Text › **Make This Count**, per segment and kind, audited, ⌘Z (`InspectorTextSection.swift:87-92`, `Views/Inspector/Source/SegmentInspectorView.swift:298-310`); the Reader head's Accept All (`Views/Reader/Page/ReviewAcceptAllButton.swift:19-25`); Set Up's compare window, Use This per line (`Views/Onboarding/Stages/CompareReadersView.swift:123`). |
| Choosers of what is SHOWN | the Reader head's lens menu › **Showing ▸**: Content; Representations (Transcript, Translation, Summary, Conversion, Table, Annotations); the artifacts of the last eight runs; Compare With (`Views/Reader/Page/Lenses/ReaderArtifactLensContent.swift:99-193`). The Segments head's **Other Readings**: tick readers whose words show under each row (`Views/Segments/SegmentsOtherReadingsMenu.swift:12-27`). A line's versions triangle in the Reader's Lines (`ReaderLineVersions.swift:60-100`). View › Show Withdrawn Readings (`App/Menus/ViewMenuPaneSections.swift:177`). |
| State and scope | Showing: `@State readerRepresentation` and `artifactLens` per Reader pane, lost, reset when the page's choices load (`ReadingPaneView.swift:132`, `:142`; `ReaderArtifactLensContent.swift:216-219`). Other Readings: `@SceneStorage("segments.otherReaders")` per window, kept across pages and launches (`Views/Segments/SegmentsPaneView.swift:33`). Show Withdrawn Readings: `@AppStorage`, global. |
| Who follows | nobody follows Showing: the Reader's own Lines lens stays on the transcription when Content shows a translation (`Models/ReaderLines.swift:158`), and Source, Segments and the Inspector show the reading that counts. |
| Default shown | Content: the engine's page text, from the working pass's lines and the readings that count. |
| How the choice is said | the Reader head reads "Content · Transcript", and loses the second word at its narrowest (`Views/Shell/PaneHead/PaneKindSelector.swift:73`). |
| Menu bar | Page › Reader Lens chooses the lens only (`App/Menus/ReaderLensSection.swift:21-31`). |

### 2.7 Translation

| | |
|---|---|
| Choosers | the Reader's Showing ▸ **Translation**: one row for the kind, no language; the engine picks which translation (`Views/Reader/Page/Lenses/ReaderArtifactMenu.swift:114-131`). The full-screen reader's menu: Source, Diplomatic, then one row per translated LANGUAGE (`ImmersiveReaderView+Controls.swift:10-51`). |
| State and scope | the Reader's: the same per-pane `@State` as 2.6. The full-screen reader's: `@SceneStorage("reader.representation")`, per window, kept across launches, default "source" (`Views/Reader/Page/Immersive/ImmersiveReaderView.swift:44`). Two states for one choice. |
| Who follows | neither follows the other. Source cannot draw a translation inline (`layers.translation.chosen-per-pane`, a gap). |
| Language lists | three, which disagree: eight languages in the Inspector's Translate Document ▸ (`Views/Inspector/Artifacts/ArtifactsInspectorPane.swift:40-49`), seven in Set Up's "Also translate into" (`RecipeSetupPlanFields.swift:17-20`), any language in a stage's question. |
| iPhone and iPad | the Reader's Showing ▸ is there; the full-screen reader is opened by ⌃⌘R or the Mac's head button only, and the iPad's viewfinder opens the image alone (`Views/Preview/ImageViewer/ZoomableImagePreviewIOS.swift:241-252`). |

### 2.8 Input reading of a step run on segments (#7112)

| | |
|---|---|
| Where the run starts | **Run Step ▸ Run <step> on N segments** (`App/Menus/FocusedCommands/RunStepOnSegmentsMenu.swift:29-38`), in Source's context menu, the order lists and the Reader's Lines (`Views/Components/SegmentVerbMenu.swift:41`), the Segments picture grid, and Read Again under a stale line. One click starts the run; no sheet opens. |
| Chooser of the input | **none.** The start sends `steps` and `segments` only (`Models/RecipeSetupStore.swift:371-381`). |
| Default | the engine gives each segment's current reading (section 2.9). The menu, the Activity row and the new reading's row do not say which reading was read. |

### 2.9 What the engine keeps as the default, and how a person sets it

The engine stores no "current" value for most of these. It works the answer out each time, from the project's rule
(`strict` or `relaxed`, `models/readings.py:944-960`) and from rows that record a person's choice.

| Choice | The engine's default | Kept where | How a person sets it | Doors |
|---|---|---|---|---|
| Image, for steps | the edit chain, else the newest rendition whose place on the photograph is known, else the photograph (`media/current_image.py:6-12`, `:364-396`) | worked out; no setting | only by editing the image (`PUT /api/images/{id}/edits`) or deleting the chain | app (the image editor), CLI, MCP |
| Image, for display | primary first, then enhanced, background removed, rotated, deskewed, crop, original (`models/__init__.py:1113-1120`, `media/rendition_order.py:30-52`) | `Rendition.is_primary` | **cannot**: no route writes `is_primary` (`api/routes/document/renditions.py:3-7`); importers set it | none |
| Layout | the working pass: a live person's choice, then a pass a person touched, then the file's text layer, then the newest (`models/readings.py:828-931`) | `SegmentPassChoice` rows (`models/segments.py:1859-1886`) | the action `pass.choose_working` (`api/routes/document/content_representations.py:1241-1316`); no typed route, only `POST /api/actions/invoke` | app (Make Working), CLI (`fichero actions invoke`); MCP is refused (a choice needs a person, `content_representations.py:950-955`) |
| Order | none kept, by design (`api/routes/document/reading_orders.py:10-12`); the page's text and the export use the working pass's `as-written` order when it holds every line (`api/routes/document/segment_readings.py:1911-1922`) | no column | **cannot**; a caller passes `order` to the text route or `order_id` to the export | CLI and MCP by parameter; no app control |
| Flow | none; a flow is a `ReadingOrder` of kind `flow` (`models/reading_orders.py:52`); the page's text never follows a flow onto another page (`segment_readings.py:1885-1893`) | no column | make one and place segments in it | app (New Flow…, Continue a Flow Here), CLI, MCP |
| Level | `BASE_READING_LEVEL = "as_written"` (`models/readings.py:105`); nothing per project or page | constant | **cannot**; the text route has no level parameter (`segment_readings.py:2136`), and the export's `reading_level` is not on its route (`page_export.py:88` against `api/routes/document/page_export.py:122-128`) | none |
| Reading | `resolve_counting` (`models/readings.py:546-653`): a live person's choice; else a person's correction; then by the project's rule | `ReadingChoice` rows, one per segment, kind and level (`models/readings.py:352-389`) | `POST /api/segments/{id}/readings/choice` (`segment_readings.py:1008-1038`); a correction, `POST /api/segments/{id}/correct` (`:1054`) | app (Make This Count, Edit…), CLI; MCP is refused |
| Translation | none shown; target language: `""` in Set Up's "Into which language?" (`recipes/stages.py:115`), `"English"` in the `text_translate` tool (`workflows/tools/text_translate.py:65`), `"en"` in the `translate` tool (`workflows/tools/translate.py:109`) and the CLI | the project's saved answers; a reading of kind `translation`, or an artifact of type `translation` with `target_lang` (`api/routes/document/artifacts.py:1288-1294`) | Set Up's question; a workflow node's setting | app (Set Up, the node), CLI |
| Step input (#7112) | each selected segment's CURRENT reading: `counting_texts` at kind transcription (`workflows/tools/sources.py:565-566`, `segment_readings.py:434`; "with its current reading", `workflows/selection.py:51-53`) | worked out | **cannot**: `StartRequest` has no field for it (`api/routes/system/recipes.py:2617-2655`) | none |

So the default the brief asks for in #7112 (the current reading) is already what the engine does. What is missing is
the choice, and the words that say which reading a run read.

### 2.10 The brief's question, answered from the code

*If the Reader shows another reading, does Source show the same layout? Does Segments?*

- **Layout:** yes, by one shared value. The Pass menu's choice is one value per page for the whole library, so
  Source, the Reader's Lines, Segments and the order lists change together, in every window. Two exceptions: the
  Reader's Content text stays on the working pass, and Source alone also follows the artifact selected in the
  Inspector or the Library.
- **Order:** no. Each order list holds its own; Source shades by whichever list drew last; the Reader follows none.
- **Level:** nothing to follow; every pane shows as written.
- **Reading and translation:** no. Only the one Reader pane that chose it shows it, in its Content lens alone.
- **Image:** no. Only that Source pane; the line pictures elsewhere are cut from the photograph.

### 2.11 Duplicates

1. **Layout is chosen in four ways with three lifetimes:** the Pass menu (shown; until quit), Make Working (counts;
   kept), an artifact selected in the Inspector or Library (shown in Source only; until another is selected), and
   the order picker's "From other passes" (shows another pass's order without showing its pass).
2. **The Pass menu is mounted in two heads** (Source and Reader) over one value, and is absent from the third pane
   that follows it (Segments).
3. **The order picker is mounted three times** (Segments, Inspector › Order, the segment Inspector), each with its
   own store, plus a fourth private store for the Reader's line moves.
4. **The image has five doors to one index** (▲▼, the menu, ↑ ↓, swipe, and a rendition section of `ReaderToolbar`
   that no caller shows: `Views/Reader/ReaderToolbar+Controls.swift:98`).
5. **Translation has two viewers with two states** (the Reader's Showing ▸ by kind; the full-screen reader by
   language) and **three language lists**.
6. **"Renditions" names two things:** the page's images in the Source head, and model-made Markdown, HTML and SVG
   in the full-screen reader (`ImmersiveReaderView+Controls.swift:27-38`).
7. **"Transcript" and "Diplomatic"** are two names, in two menus, for text that is not chosen by level.
8. **A pass is titled two ways:** with day and time in the Pass menu (`Models/Segments/PassChoice.swift:25`), with
   the day only in the order menu (`Models/ReadingOrderChoice+Passes.swift:23`).

### 2.12 Contradictions (two panes can differ and nothing on screen says so)

1. **Source against Reader and Segments, with no pass picked.** Source draws by its own ranking, an Inspector-selected
   artifact's pass first (`Models/SegmentDisplay.swift:91-111`); the other two show the working pass
   (`PassChoice.swift:15-18`). The Pass menu's title names the working pass in both heads.
2. **Source's shading against every order list.** The last list to draw decides the shading
   (`Models/SegmentStore.swift:195-199`); the Inspector's two lists and the Segments pane can each show another
   order. This is the owner's 2026-11-11 note ("Layout Order twice … the Preview can only show one, and it is not
   clear why").
3. **An order from another pass** lights segments in the list that Source is not drawing.
4. **The Order tool** always writes the as-written order of the clicked segment's pass, whatever order is shown
   (`Models/SegmentEdit+Tools.swift:153-166`).
5. **Two split Source panes, one head state.** Each pane has its own image index; the window has one
   `PreviewPaneChrome`, so the head names the image of whichever pane published last
   (`Views/Shell/PaneHead/PreviewPaneChrome.swift:12-14`).
6. **The image shown against the image read.** A fresh page shows the sticky kind, else edited, background removed,
   enhanced; the steps read the edit chain, else the NEWEST rendition with a known place. A `prepared` rendition is
   read by the steps and is not in either display ranking.
7. **The Reader against itself.** Content can show a translation while Lines, in the same pane, shows the
   transcription.
8. **Make This Count against levels.** The engine works out which reading counts per kind AND level; the app keeps
   one answer per kind (`Models/InspectorText.swift:102`, `:140`). Read from the code, not run: a modernised reading
   chosen at its own level would still read as not counting in the Inspector.
9. **Set Up's default level** is expanded in the app and as written in the engine's question (2.5).
10. **A correcting step's input** is the newest live page reading of its kind and level
    (`workflows/tools/llm_base.py:417-431`); a step on segments reads the reading that counts (2.9). Two rules for
    "the current reading".

### 2.13 In the engine, with no way to choose it in the app

| What the engine has | The gap |
|---|---|
| five levels on every reading, and which reading counts per level | no level chooser; no route returns a page's text at a level |
| a reading's `language` | no language choice for a translation in the Reader |
| named orders and flows | no chooser in Source or the Reader; nothing kept as the page order; no pane follows a flow to the next page |
| `Rendition.is_primary` | nothing writes it but importers; `primary_rendition()` has no caller |
| the image the steps read (`reads_this` on `GET /api/pages/{id}/image-chain`) | the Renditions menu does not mark it |
| `order` on the text route, `order_id` and `reading_kind` on the export | the export only reports the choices it made (`App/Menus/PageExportRunner.swift:81`) |
| `compare_types` on the Reader's view route | decoded by the app, sent by nothing |
| the segment selection of a start | no choice of input reading (#7112) |
| on iPhone and iPad: every rendition | no image chooser at all |

### 2.14 Where the specs disagree with each other

| Choice | Line | Says |
|---|---|---|
| Image | `panes.chrome.head-keeps-only-what-moves` (2026-11-13) | the head's LEFT holds "a page's rendition choice" |
| Image, layout | `panes.head.one-menu-button` (2026-11-19), its Built note | renditions and Pass sit in an island on the head's RIGHT |
| Order | `panes.head.one-menu-button` | "the order picker" is a working tool on the head's left; Order ▸ under Pane options |
| Order | `source.editor.layout-order-is-plainly-labelled` (2026-11-10) | a heading with its picker "at the top like the renditions" |
| Order | `panes.bar.one-filter-and-options-component` and `reader.order.switchable` (2026-11-13) | the picker is in the BOTTOM bar's Options, in Source, Reader and Segments |
| Order | ruling 10 of section H (2026-11-13) | a choice in the Reader is "the pane only" |
| Level | `source.editor.levels-shown-side-by-side-and-switched` (2026-11-08) | ONE shown level per window; the switch is "a menu on the Reader bar" and View › Reading Level ▸ |
| Translation | `layers.translation.chosen-per-pane` | each Source pane chooses its own inline text in What to show |
| Translation | the Options table of section H | Translation is a Reader option in the bottom bar |
| Layout | `source.editor.pass-shown-is-picked` (2026-11-17) | the Pass menu is in the Source head and the Reader head; "per page" |

Three scopes are in force at once (per pane, per page, per window), and three places (head left, head right, bottom
bar). Section 3 proposes one of each.

## 3. The model proposed

### 3.1 Two things that are confused today

Today one control often does two jobs, or two controls that look alike do different jobs. The model separates them.

- **What counts** is a fact about the page, kept by the engine, shared by every person, pane and step: the image
  steps read, the working pass, the page order, the working text's level, the reading that counts for each line.
  Changing it is an audited action with ⌘Z. It lives in the **Inspector**.
- **What is shown** is a fact about a window, kept by the app: which image, layout, order, level, reading and
  translation the panes draw now. Changing it writes nothing to the engine. It lives in the **pane's bar**, as
  labelled chips.

A fresh page shows what counts. A chip whose value differs from what counts says so (section 3.4).

### 3.2 The page view, and the link

A **page view** is the set of shown values a window holds:

```
per window          { level, translation language }       carried from page to page
per window and page { layout, order or flow }             one page's own
per Source pane     { image kind }                        carried from page to page
```

- Source, Reader and Segments all read the window's page view for the page they show. Choosing the modernised
  level in the Reader also changes Source's inline text and the Segments rows. Choosing a layout in Source also
  changes the Reader's lines and the Segments list. This is the brief's question "if the Reader shows the corrected
  reading, does Source show the same layout?": under this model the answer is always yes, unless a pane says
  otherwise on its face.
- **Why layout, order and flow must be linked.** The selection is shared between panes by segment id. Two panes on
  different layouts hold different segments, so a line selected in one cannot be lit in the other. Linked is the
  only state in which the shared selection works.
- **Show Separately** takes one pane out of the link. It keeps the values it had and changes them alone after
  that. Its chips carry a small unlinked mark and the tooltip "Shown separately in this pane". **Follow the Window**
  puts it back. A pane that is shown separately on another layout does not light the shared selection, and says so
  in its empty selection state.
- The link is the window's. When pane link groups are built (`panes.link.colour-chip`, 2026-10-04), a group has its
  own page view and the rule is unchanged: panes in a group follow the group.
- The **image** is per Source pane. Reader and Segments draw line pictures cut from the image the layout was
  measured on, whatever a Source pane shows.
- The Inspector never chooses what is shown. It follows the focused pane and marks the shown value in its lists
  ("Shown").

### 3.3 Where each choice lives

One place per pane: the pane's bottom bar, on the left, in a fixed order. A chip is shown only when the page has
more than one value to choose from, except the level chip, which is always shown in a pane that draws text.

| Chip (in order) | Source | Reader | Segments | The default it marks | Where the default is set |
|---|---|---|---|---|---|
| Image | yes | no | no | the image the steps read | none today; the steps read the edit chain, else the newest rendition (2.9). Not proposed here |
| Layout | yes | yes | yes | the working pass | Inspector › Making: **Make Working** (`pass.choose_working`), as today |
| Order, with flows | yes, when Shade by Reading Order or Order Numbers is on | yes | yes | the page order | Inspector › Order: **Use as the Page Order** (a gap, #6421) |
| Level | yes, when Text Inline is on | yes | yes | the working text | Inspector › Levels: **Use as Working Text** (a gap, #6429) |
| Reading | no | no | no | the reading that counts | Inspector › Text: **Make This Count**, as today |
| Translation | yes, when Text Inline is on | yes | no | none shown | none: a translation is never the working text |

The **reading** has no chip. Which reading of a line is shown is always the one that counts, per line, labelled on
the line (`source.editor.the-shown-reading-is-the-counting-one-and-says-so`). A page-wide "show me this model's
reading" is a comparison and belongs to Compare and to the Segments pane's Other Readings, both of which exist.
The Reader's "Showing ▸" submenu of run results (section 2.6) becomes the Reader's content list
(`source.editor.content-listed-newest-first-in-the-pane`) and stops being a second way to choose a reading.

Second doors, each to the same state and never a second state:

- the pane menu's Pane Options ▸ lists the same chips as submenus;
- the menu bar's View › Page Shows ▸ lists them for the focused pane, with the chords proposed on 2026-11-08 for
  the levels (⌥⌘↑ and ⌥⌘↓ step the level), if the menus' uniqueness test allows them;
- the Source head's ▲▼ step through the page's images as they do today; they are movement, and stay.

### 3.4 The choice is always visible

- Every chip is **labelled with its current value in words**: "Enhanced", "Kraken · Nov 7", "As Written",
  "Modernised", "English". An icon alone was missed (owner 2026-11-17, on the Pass menu;
  `Views/Components/Menus/PassPickerMenu.swift:33`).
- A chip whose value is **not the default** is drawn in the accent colour and its menu's first row is "Show the
  Default (<name>)". A chip at the default is drawn plain.
- When the bar is too narrow, the chips fold, in this order, never to nothing: full labels; then one summary chip
  ("Enhanced · Kraken · Modernised"); then one chip "Showing ▾" with a dot when any value is not the default. The
  full sentence is always the tooltip and the accessibility value.
- Where a line lacks the shown level or translation, the line shows the working text with a faint mark, never a
  blank (`source.editor.levels-shown-side-by-side-and-switched`).
- The Reader's title keeps saying what is shown when there is room (`source.editor.pane-title-says-what-is-showing`);
  it reads the same page view, so the title and the chips cannot disagree.

### 3.5 Defaults

A window with no choice made shows what counts. Section 2.9 lists what the engine keeps for each choice and how a
person sets it. Four defaults cannot be set by a person today: the image the steps read (except by editing the
image), the page order, the working text's level, and the input reading of a run.

What carries from page to page as a person steps ‹ ›: the level, the translation's language and the image's kind,
because each is a name that means the same on every page. The layout and the order are one page's own and do not
carry. A page that lacks the carried kind shows its default and the chip says both: "As Written (no Modernised)".

## 4. Three options for where the choosers live

### Option A: chips in the bottom bar (recommended)

```
Source pane                                              Reader pane
┌──────────────────────────────────────────────────┐    ┌──────────────────────────────────────────────────┐
│ ‹ ›  9/110          [− 100% +] [⛶]         [▣ ▾] │    │ ‹ ›  Content                               [▤ ▾] │
├──────────────────────────────────────────────────┤    ├──────────────────────────────────────────────────┤
│                                                  │    │  1  En la ciudad de Santa Fe a veinte y dos      │
│        the page image, its regions and lines     │    │  2  dias del mes de enero de mil seiscientos     │
│                                                  │    │  3  y ochenta años ante mi el escribano ...      │
│                                                  │    │                                                  │
├──────────────────────────────────────────────────┤    ├──────────────────────────────────────────────────┤
│ [Enhanced ▾][Kraken · Nov 7 ▾]   (⌕ Filter)  [⚙▾]│    │ [Kraken · Nov 7 ▾][As Written ▾][Modernised ▾]   │
└──────────────────────────────────────────────────┘    │ [English ▾]                    (⌕ Filter)  [⚙▾]  │
                                                        └──────────────────────────────────────────────────┘
 narrow:  │ [Enhanced · Kraken ▾]   (⌕)  [⚙▾] │           narrow:  │ [Showing • ▾]        (⌕)  [⚙▾] │
```

- For: the bar's left is free in these three panes; "what am I seeing" sits beside Filter and Options, which are
  the pane's other view state; the head keeps only movement and the pane menu, which is the owner's 2026-11-13 and
  2026-11-19 direction; the order picker and Translation are already ruled to the bottom.
- Against: up to four chips in the Reader, so the fold rule of 3.4 carries weight; the Reader's chips wrap to the
  summary chip in a narrow split; a person looking at the top of a tall page has the choice at the far edge.
- Moves: the Renditions menu and the Pass menu leave the Source head; the Pass menu leaves the Reader head; the
  order picker leaves the head of the order list in Segments (the list keeps its title); "Showing ▸" leaves the
  Reader's lens menu.

### Option B: one "Showing" chip in the head's centre

```
Source pane                                              Reader pane
┌──────────────────────────────────────────────────┐    ┌──────────────────────────────────────────────────┐
│ ‹ › 9/110  [Enhanced · Kraken ▾]  [−100%+]  [▣ ▾]│    │ ‹ ›  [Content · Kraken · Modernised ▾]     [▤ ▾] │
├──────────────────────────────────────────────────┤    ├──────────────────────────────────────────────────┤
│        the page image, its regions and lines     │    │  1  En la ciudad de Santa Fe a veinte y dos      │
├──────────────────────────────────────────────────┤    ├──────────────────────────────────────────────────┤
│              (⌕ Filter)                     [⚙▾] │    │              (⌕ Filter)                     [⚙▾] │
└──────────────────────────────────────────────────┘    └──────────────────────────────────────────────────┘
   the chip opens:  Image ▸  Layout ▸  Order ▸  Level ▸  Translation ▸  ──  Show Separately
```

- For: one control, beside the title, and it extends a line that is partly built
  (`source.editor.pane-title-says-what-is-showing`); nothing new at the bottom.
- Against: it is the top again, which the owner found unclear; every choice is two levels deep; the head is the
  owner's own work in progress, so no builder lane can build it; a 28 pt head has little room for the label.

### Option C: a Showing section in the Inspector, read-only chips in the bar

```
Source pane                                  Inspector
┌─────────────────────────────────────┐     ┌───────────────────────────────┐
│ ‹ ›  9/110     [− 100% +]     [▣ ▾] │     │ Showing            (this page)│
├─────────────────────────────────────┤     │  Image     Enhanced        ▾  │
│   the page image and its lines      │     │  Layout    Kraken · Nov 7  ▾  │
├─────────────────────────────────────┤     │  Order     As Written      ▾  │
│ Enhanced · Kraken   (⌕ Filter) [⚙▾] │     │  Level     Modernised      ▾  │
└─────────────────────────────────────┘     │  Translation  none         ▾  │
   the bar's words are a label; a click     │  ☑ All panes follow           │
   opens the Inspector's section            └───────────────────────────────┘
```

- For: room for the words that say where each came from; the choice sits beside the action that sets the default.
- Against: the Inspector is often closed, and iPhone has none; it mixes "shown" and "counts" in one column, which
  is the confusion section 3.1 removes; two clicks and a column for a choice made many times a session.

### Recommendation

**Option A.** It matches the owner's thought, it agrees with the 2026-11-13 bars ruling, and it leaves the head
alone while the owner works on it. Option C's good part is kept: the Inspector's lists mark the shown value and
hold the default-setting actions.

## 5. Build plan

Nothing here is filed as a build step. Batches 1 and 2 touch no head file and need only question 2 answered; batches
3 to 5 move controls out of the pane head and wait for questions 1 and 10 and for the owner's head work (#6741).
Each batch is three to five spec lines, smallest first, engine before app.

| # | Batch | Lines | Work | Waits for | Size |
|---|---|---|---|---|---|
| 1 | The page view exists; nothing moves | `panes.choosers.one-page-view-per-window` (layout only), `panes.choosers.shown-is-not-what-counts`, `panes.choosers.one-place-guard` | a `PageView` value per window and page holding the shown layout; `SegmentStore.pickedPassByDocument` read through it, so a second window differs; Source's own ranking and the selected-artifact rule give way to it (contradiction 1); the places table and the check script with today's mounts as its baseline | question 2 | S |
| 2 | The order joins the page view | `panes.choosers.one-page-view-per-window` (order), `panes.choosers.inspector-marks-shown-and-sets-default` (order lists), `reader.order.switchable` (the Reader's rows follow it) | one shown order per window and page; the three order lists and the Reader's line moves read it; Source shades by it (ends last-writer-wins, contradictions 2 to 4); the Inspector's lists lose their picker and gain the Shown mark | batch 1; question 2 against ruling 10 | M |
| 3 | The chip, and the Layout chip at the bottom | `panes.choosers.chip-says-its-value`, `panes.choosers.chips-fold-never-vanish`, `panes.choosers.chips-in-the-bottom-bar` (Layout) | the one chip component (label, tint, default row, fold); the Reader gains a bottom bar; the Pass menu moves from the Source and Reader heads to the bar of Source, Reader and Segments; two baseline entries removed | questions 1 and 10; Step 1.3 of section H (the one bar component) | M |
| 4 | The Image and Order chips | `panes.choosers.chips-in-the-bottom-bar` (Image, Order), `panes.choosers.fresh-window-shows-what-counts-and-kinds-carry` (image) | the Renditions menu moves from the Source head to the bar and marks the image the steps read as the default; the head keeps ▲▼; the order chip in Reader, Segments and Source; the global sticky key goes; each Source pane publishes its own image name (contradiction 5) | batch 3; question 8 | M |
| 5 | Show Separately and the second doors | `panes.choosers.show-separately`, `panes.choosers.second-doors-read-one-state` | a pane out of the link; the mark; the selection rule; Pane Options ▸ and View › Page Shows ▸ over the same table | batch 4; question 2 | S |
| 6 | The level | `source.editor.levels-shown-side-by-side-and-switched` (the shown level), `panes.choosers.chips-in-the-bottom-bar` (Level), `panes.choosers.fresh-window-shows-what-counts-and-kinds-carry` (level) | engine first: `level` on the page text route and on the Reader's view route, `reading_level` on the export route; the app's counting answer per kind AND level (contradiction 8); the level in the page view; the Level chip; the fallback mark | batch 3; question 4 | L: split engine and app |
| 7 | The translation | `layers.translation.chosen-per-pane`, `panes.choosers.chips-in-the-bottom-bar` (Translation), `source.editor.parallel-text-view` (reads the page view) | engine first: a machine translation's reading carries its language; one target-language default; app: one language list; the Translation chip by language; the Reader's Showing ▸ becomes the content list; the full-screen reader reads the page view | batch 6; question 5 | M |
| 8 | The page order and flows | `source.editor.orders.the-page-order-is-chosen-and-badged`, `panes.choosers.inspector-marks-shown-and-sets-default` (Use as the Page Order), `source.editor.orders.say-where-they-came-from` (flows) | engine first: the page order recorded on the page as one audited field; the chip marks it; the Reader follows a flow onto the next page | batch 2; question 6; #7109 | M |
| 9 | The input reading of a run on segments | `segment-actions.input-reading-is-chosen-and-says-what-it-read` | engine first: `input_reading` on the start; app: Run Step ▸ Run with Another Reading…; Activity and the new reading say what was read | question 7; #7112 | M |
| 10 | iPhone and iPad | `panes.choosers.chips-fold-never-vanish` (the iPhone sheet), `panes.choosers.chips-in-the-bottom-bar` (Image on iOS) | the image chooser on iOS, where none exists; the summary chip and its sheet | batches 3 and 4; question 9 | M |

Moves from the top to the bottom, if question 1 is answered A:

| Control | From | To | Batch |
|---|---|---|---|
| Pass menu | Source head, right (`PreviewHeadControls.swift:112`) | Source bar, Layout chip | 3 |
| Pass menu | Reader head, right (`ReadingPaneView.swift:498`) | Reader bar, Layout chip | 3 |
| (none) | — | Segments bar, Layout chip | 3 |
| Renditions menu | Source head, right (`PreviewHeadControls.swift:195-220`) | Source bar, Image chip; ▲▼ stay in the head | 4 |
| Order menu | top of the Segments list (`SegmentsPaneView.swift:129`) | Segments bar, Order chip; the list keeps its title and Previous / Next | 4 |
| Order menu | Inspector › Order and the segment Inspector (`SourceSectionView.swift:79`, `SegmentInspectorView.swift:181`) | removed; the lists show the focused pane's order | 2 |
| Showing ▸ | Reader head, lens menu (`ReaderArtifactLensContent.swift:99-123`) | Translation becomes a chip; the run results become the content list | 7 |
| Other Readings | Segments head, lens menu | Segments bar, Options (already ruled, section H) | section H Step 1.3 |
| What to show | Source bar | stays; it is the bar's Options | section H Step 1.3 |

## 6. Issues to file

This lane has no GitHub token, so none is filed. Bugs 2 to 7 stand whatever the owner answers.

1. **View choosers: one page view per window, chips in the bottom bar** (umbrella; milestone `panes-workspaces`;
   section I; blocked on the ten questions).
2. **Bug: Source draws a different layout from Reader and Segments** when an artifact is selected in the Inspector
   or the Library and no pass is picked; no head says so (2.12, 1).
3. **Bug: Source's order shading follows whichever order list drew last** (2.12, 2 and 3; the owner's 2026-11-11 note).
4. **Bug: the Order tool writes the as-written order whatever order is shown** (2.12, 4).
5. **Bug: two split Source panes share one head state**, so the head names the other pane's image (2.12, 5).
6. **Bug: the Inspector's "counts" is per kind while the engine's is per kind and level**; a reading chosen at
   another level than as written would read as not counting. Read from the code; to be reproduced first (2.12, 8).
7. **Bug: Set Up's "Into what" defaults to expanded in the app and to as written in the engine** (2.5).
8. **Engine: a page's text at a level.** `level` on `GET /api/segments/document/{id}/text` and on the Reader's view
   route; `reading_level` on the export route (the function takes it, the route does not).
9. **Engine: translation defaults and storage.** Three target-language defaults ("", "English", "en"); a machine
   translation's reading has no language; a translation is stored as a reading or as an artifact. App: three
   language lists.
10. **The image shown is not the image read.** The Renditions menu does not mark the image the steps read
    (`reads_this`); the `prepared` role is in neither display ranking; `Rendition.is_primary` is written by importers
    only and `primary_rendition()` has no caller.
11. **iPhone and iPad have no image chooser**, and the iPhone's Source page has no Pass menu.
12. **Two rules for a step's input:** a correcting step on a page reads the newest live reading; a step on segments
    reads the one that counts (2.12, 10). Belongs with #7112.
13. **Names:** "Renditions" in the full-screen reader names model-made conversions; "Diplomatic" there names the
    page's stored text; "Transcript" in the Reader names an artifact kind.
14. **Code with no caller:** `ReaderToolbar.renditionSection`, `PaneTitleForms.init(lens:makers:level:basis:)` in the
    app, `media/rendition_order.primary_rendition`.
15. **Comment on #7112:** the default asked for (the current reading) is what the engine does today
    (`workflows/tools/sources.py:565-566`); the missing parts are the choice and the words saying what was read
    (`segment-actions.input-reading-is-chosen-and-says-what-it-read`).
16. **Comment on #7109:** the Orders sheet should set the page order (what counts) and not hold a second "order
    shown" (section 3.1); flows are a section of the Order chip.
