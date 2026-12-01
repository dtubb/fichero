# Source Model — The segment editor — Design Spec (#TBD)

> Milestone: segment-editor
> Manual: docs/contributor_manual/manual-facts/2026-10-05.md (the researcher-facing section authored in the user manual, tracked by this file: an "Editing the layout of a page" section: selecting, drawing, reshaping, merging and splitting segments on the image; setting their order, direction and type; drawing links; working with the Apple Pencil.)
>
> Design-led (Testing Constitution). The creative director owns this intent; tests enforce it;
> code makes them pass. **Status: APPROVED 2026-10-26 by the maintainer.** A slice of the source model: read `source-model.md`
> first. Evidence in "Prior art / best practices" below. Every behaviour below is tagged **[GAP]** with its issue; everything
> is design unless stated under "What exists today".
> **The tools slice is `../ui/segment-editor.md`** (DRAFT 2026-11-13): merge, the knife, reassignment by
> drag, lasso and brush selection, the marker and paintbrush, outlines regenerated from baselines, order by
> clicking, word and character cuts from the recogniser's positions, the helpers, the full key and gesture
> map, and the build order. This file stays the umbrella; that one refines its `source.editor.*` verbs.

## Intent

Everything the model can hold can be seen and edited on the page. The editor lives in the
**Source view** (the pane the app has called the Preview; the maintainer has decided on the
new name, and the rename is not this spec's to carry through the app), on the image. **Shapes
are drawn in the Preview (Source view); readings are typed in the Reader; the Inspector shows
the selection and may run the same audited verbs as the Preview, through the one code path,
never a second implementation** (reorder, Join/Combine, set language or hand, attribute; ruled
2026-09-27, "Ruling, the Inspector rethought from the archive model" below; restated 2026-10-04, #5115). That is the split, and it is what keeps three surfaces three. It is **native SwiftUI** (ruled), so one editor
serves the Mac, the iPad and the iPhone, feels like a Mac app, and takes the Apple Pencil.

The three surfaces stay three. The **Source view** shows the image and edits segments. The
**Reader** shows readings. The **Inspector** shows the facts about the selection, at its level,
and offers verbs on it.
Selecting a segment in any of them selects it in the others.

**CRUD on every surface (owner 2026-11-08, #6413, #6412; folded in 2026-11-30).** A person selects regions or lines anywhere, the Preview, the Inspector, the Segments pane or the Reader, and can create, edit, join and delete them from the same menu, context menu, shortcut and icon, each as one audited action with one undo, with no mode to enter first. Several marquees added at once are one action with one undo. Reading levels are seen, compared and chosen, and the working text is the person's. The hierarchy is selectable up to the page and down to the children; Split has a door; the Preview has a Reader bar and an Editing bar; the next step runs on the selection.

## Prior art / best practices

Surveyed 2026-09-19 against primary sources; a fact marked "not verified" or "to recheck" was not
confirmed. No existing tool edits the whole ladder; each covers a slice. All are web applications:
we take their ideas, not their code (the editor is native).

| Tool | What it does well | What it lacks | What we borrow | Source |
|---|---|---|---|---|
| **eScriptorium** (open source) | lines as a baseline plus a mask; typed regions and lines from an editable list; reading order worked out, then corrected by dragging in a list; keyboard-first editing | regions are boxes (to recheck: they may be polygons); nothing below the line; one reading order; no typed links. Its internal data model and its front-end framework: not verified | its keys and tools: double-click a baseline to add a point; scissors to cut lines across columns; join; reverse a line's direction; link a line to a region; show or hide masks and order numbers | https://escriptorium.readthedocs.io/en/latest/segment/ |
| **Transkribus** (proprietary) | large user base; tags; tables | polygon editing lives only in its old desktop client, now deprecated (to recheck: that its web app still cannot edit polygons) | the lesson: never split one editor across two clients | the survey recorded no link |
| **Aletheia**, **LAREX** | ground truth down to glyph outlines (Aletheia); fast semi-automatic region work (LAREX) | closed, or single-purpose | proof that glyph-level ground truth is normal practice | the survey recorded no link |
| **Annotorious + OpenSeadragon** | polygons over deep-zoom images, saved as W3C annotations | maintenance is uncertain (one sister project was archived in 2025) | the W3C annotation as an interchange shape | https://www.w3.org/TR/annotation-model/ |
| **EVT** | text and image highlight each other; notes as hotspots on the image | read-only | proof the Reader and the editor want the same geometry | https://evt-project.github.io/ |
| **CVAT, Label Studio, labelme** | the best polygon handling; one click proposes a shape (Segment Anything) which you then adjust | not for text | click-to-propose, run by the engine, corrected by hand | the survey recorded no link |
| **InkML**, **PencilKit** | the stroke level: points with position, time, pressure and tilt; a note can address part of a stroke run | — | the stroke is the lowest rung of the ladder (`source-model.md`, "The model in one page") | https://www.w3.org/TR/InkML/ · https://developer.apple.com/documentation/pencilkit/pkstroke-swift.struct |
| **SwiftUI Canvas**, **CATiledLayer** | Apple's drawing surface and tiled layer | — | listed among the survey's sources; it recorded no finding for them | https://developer.apple.com/documentation/swiftui/canvas · https://developer.apple.com/documentation/quartzcore/catiledlayer |

## What exists today (read on disk 2026-09-19; to be re-read before tagging)

- `Views/Preview/ImageViewer/OCRGeometryOverlay.swift` draws all boxes, display only.
- `Views/Preview/ImageViewer/Regions/RegionInteractionLayer.swift` sits above it and can
  select (click, shift-click, band), move a region, draw a new box and name it, and rate
  lines; delete is in `ZoomableImagePreviewMac+Regions.swift`. No reshape, no polygon, no merge
  or split, no order, no links.
- **Other things are drawn over a page too**: annotations, a PDF's own marks, and the
  image-editing overlay. `ui/reader-overlay-frame-identity.md` (`frame.*`) owns when any of
  them may draw.
- Boxes are addressed by their position in a list, because they have no ids.
- `RegionInteractionLayer.swift` is compiled for the Mac only (`#if os(macOS)`) and takes its
  clicks from the Mac's pointer. There is no segment editing on the iPad or iPhone today. One
  editor for all three means this gate goes and the editor has **one** input seam that
  pointer, touch and Pencil all feed. Otherwise a second editor gets built.
- Crops are rectangles only (`media/region_crops.py`).

## The design

### The Source view, with a segment focus, beside anything

The Source view shows a source. With a **segment focus** it becomes the segment editor: the
tools below appear, and the image is the working surface. Because it is a pane like any
other, it can sit **beside** a Reader (type the reading of the selected line), beside an
Inspector (the facts of the selected segment), beside the Library, or beside a second Source
view on another pass, another image of the same page, or another source altogether.

**A text-first segment editor: direction given 2026-09-20, design below, not built.** The
earlier request for a Segments pane was answered with a clearer one: **edit a page's segments
by editing its text.** The comparison offered was the kind of audio editor where you cut the
recording by cutting its transcript. You work as in a word processor, the segments change as
you type, and a Source view beside it shows the page with all its boxes. Asked where it lives,
the answer was a new kind of pane, and in the same breath that it could well live in the
Reader. So this is a direction to design. Both ways are written out, with a recommendation;
the choice is the maintainer's.

### Editing a page by its text (design; recommended home: the Reader)

**Option 1, recommended: the Reader.** For a source whose segments have readings, the Reader's
text IS those readings, in the page's named reading order, and it is editable. Not a mode to
switch on: it is what the Reader shows for such a source (nodes, not modes). The Source view
beside it is linked to it, as panes already link. When no Source view is visible, the Reader
shows each line's picture above its text, so the ink is never out of sight; when one is, it
does not, and nothing has to be toggled.
- Keeps three surfaces three: the Source view is the page, the Reader is the words, the
  Inspector is the facts. Words are already typed in the Reader.
- Keeps one navigator. Stepping through a source's lines is moving the caret; reordering is
  cut and paste; a list of segments as rows stays a Library listing
  (`source.editor.library-lists-segments`); moving a segment to another pass stays a Source
  view verb. Nothing the Segments pane was asked for is left without a home.
- No new pane plumbing: no sixth entry in the kind switcher, the workspaces, the saved pane
  lists and the per-pane state, which is where duplicate code paths have come from before.

**Option 2: a sixth kind of pane.** A pane made for this one job: line pictures and text in a
fixed two-column layout, its own toolbar. What the modes-to-panes ruling would have to give
up: that the Library is always the navigator (this pane would be a second way to move through
a source's contents); that there is no browser kind of pane; and, in practice, that the
Source view, the Reader and the Inspector are the three surfaces, because words would now be
typed in two places with two sets of editing rules to keep the same. It buys a layout tuned
for transcription. Option 1 gets the same layout from the Reader's line pictures.

**Whichever home it has, the rules below hold.** Every edit is one of the segment, reading
and reading-order actions that already exist or are already specified; the text surface adds
no action and no second path. Where an edit touches both a shape and words (a split, a
join), it is ONE action whose existing parameters carry both, never two.

**Which text it shows.** One level: the lines of the page's working pass, in its named reading
order, grouped by region; a region that reads in another direction is its own block. Words
and characters are not units of their own here: they are positions inside a line's reading.
A page with 20,000 segments is a page with a few hundred lines and many words, and the text
still shows the lines. A page with no line level shows its lowest level that has readings, in
order. Only the blocks near what is on screen are laid out, and reads stay bounded by kind
and area. It is part of the editor's speed trial (slice 12).

**Typing.** Typing in a line corrects the reading of the segment under the caret. A correction
is a new reading, never an overwrite (`source.reading.corrections-are-new`): its maker is the
person, set by the engine; it records what it was corrected from; the machine's reading
stays. Which reading then counts follows the project's rule.

**Return inside a line splits that line's segment at the caret.** The reading divides at the
caret. Where the cut falls on the page, in order of preference:
1. Between the word before and the word after the caret, when the line has word segments or
   the reading carries positions for its characters: the cut crosses the baseline at the
   middle of the gap, at right angles to the baseline there.
2. Otherwise by proportion: the caret's share of the reading's length, measured along the
   baseline in the line's own direction, and the cut is marked **estimated**. The Source view
   shows an estimated cut differently, with a handle, and dragging it is an ordinary reshape.
3. A caret inside a word is allowed: the same two rules, within the word.
Return is never refused for want of word boxes; it is honest that the cut is a guess. The
first part keeps the line's id; the second is new; both go into the reading order where the
line was.

**Backspace at the start of a line joins it to the line before it in the reading order** (the
line before in the order, not the line above on the page). The earlier line is kept and keeps
its id; the shape becomes both shapes; the readings join, with the separator the script calls
for (a space, or nothing). Refused, with the reason, when the two lines are in different
regions or passes: move the line first.

**Deleting words deletes words, never ink.** Removing text is a correction of the reading:
the person is saying the word is not there. The earlier reading keeps it. If that word has a
segment of its own, the segment stays, is shown in the Source view as having no reading in
this reading, and is not deleted. Emptying a whole line leaves the line's segment in place,
marked as having no reading. Deleting a SEGMENT is a command of its own, said out loud
(Delete Segment), and is the undoable delete the Source view already has.

**Cut and paste of whole lines edits the named reading order**, and nothing else: the lines'
shapes and places on the page do not change. Pasted text that is not lines just cut from this
source is typing; line breaks in it become spaces, so a paste can never set off a run of
estimated splits.

**One selection, both ways.** The caret's line is the selected segment in the Source view, and
the word under it when there are word segments; selecting boxes in the Source view selects
their text. One shared selection, the one the rest of the app already uses, so a command
acts on what is visibly selected.

**A run of keystrokes is one action.** Typing in one line gathers into one edit, committed
when the caret leaves the line, when a structural key is pressed (Return, a joining
Backspace, cut, paste), when the pane loses focus, on Save, or after two seconds without a
keystroke. One committed edit is one new reading, one audit record and one undo step. While
an edit is still gathering, Undo is the text field's own; once committed, Undo goes through
the record like any other action. A split, a join, a cut or a paste is always its own action,
at once. By the ruling of 2026-09-20 the audit record's chained part holds ids, version
numbers and a keyed fingerprint; the typed words go in the content part.

**Someone else got there first.** A committed edit names the version it was made against. If
the line or its reading has changed since, it is refused, and **the typed words are not
thrown away**: the line shows both and asks, keep mine, take theirs, or compare. Out of reach
of the engine the text is read-only and says why (ruled 2026-09-20); an edit still gathering
when the connection drops is kept and committed, with its version check, when it returns.

**Every direction of writing.** Each block is laid out in its own direction from the cascade:
left to right, right to left, top to bottom. The caret moves in reading order; "the start of
a line" is its start in reading order; a cut runs along the baseline in the line's own
direction, from the right for right-to-left, downward for vertical. A page with two scripts
in two directions is two blocks. Where the platform cannot lay a direction out properly, the
block is shown horizontally with a plain label saying so; it is never silently reordered.

**Before readings are on segments there is nothing to show.** This surface is the readings of
segments in a reading order. It depends on slice 8 (readings on segments), slice 10 (named
reading orders, for cut and paste), the speed trial (12) and the one store, selection and
input seam of the editor (13). It is placed as **slice 13b, after 13**; typing, splitting and
joining could come before cut and paste if 10 is late.

### The earlier Segments pane record (kept for the history; superseded by the ruling of 2026-09-27 above)

On 2026-09-19 the
maintainer asked for a surface of its own for getting to a source's segments: to see them with
their pictures and readings, step through them, reorder them, move them between regions or
passes, and edit them, with a reading beside. An earlier ruling (`ui/modes-to-panes.md`) says
the Library is always the navigator and that **there is no browser kind of pane**; and the
Library's word-level view work (#4728) covers some of the same ground. Both cannot stand as
written. The reviewers' recommendation is that this be a **view of the Library** (rows can be
segments; a strip or grid is a Library view mode) beside the Source view, not a sixth kind of
pane. That is the maintainer's to rule; it is in the morning file. **Nothing is built for it
until then.** What holds whichever way it goes: selecting a segment selects it everywhere;
every change is the same audited action the Source view makes; it draws on the one store.

### The Segments pane (approved 2026-09-27; first slice being built)

The maintainer approved a Segments pane on 2026-09-27 (`source-model.md`, "Ruled 2026-09-27"), and it
belongs with slice 13. It is a **pane kind** that lists the segments of the page or source in scope,
**beside** the Preview, never inside it. The Preview stays the page; the Reader stays the words; the
Inspector stays the facts. The Segments pane is **the list**: many segments at once, which none of the
three is for.

- **What it shows.** The segments as a **list** (a row each: its kind, its reading, where it is in the
  order), a **strip**, or a **grid** of their pictures with their readings. The first slice is the
  list; strip and grid follow with segment pictures (`### Segment pictures`).
- **Where it looks.** Like every pane it follows the window's current selection unless its scope is
  pinned: the page the Library selected, or a source's pages. At its top, the page's top level
  (its regions, in the page's reading order); a row can be opened to its children (a region's lines,
  a line's words), with a path back up, as the Inspector's path head works.
- **Selection follows the focused-pane rule.** Picking rows makes them the selection of the focused
  Source view on that page. It is the same selection the Order list and the Reader's caret write
  (`InspectorPath.select`, #5155), so the boxes light up and the Inspector follows. One selection,
  never a copy.
- **Reordering here is Q5's third place** (the Reader, the Inspector's Order list, and this pane): by
  drag-and-drop and by ⌥⌘↑ / ⌥⌘↓ / ⌥⌘⇞ / ⌥⌘⇟. It uses the SAME store and verbs as the Order list
  (`ReadingOrderStore`, `ReadingOrderMove`), with ⌘Z. One implementation, never a third.
- **Gathering.** It is where a gathered set is shown when it is not one page's: "everything in
  hand B", every instance of a declared sign (`source.sign.gather-instances`), marks of one character
  gathered to compare (`source.letterform.compare`). These come after the first slice.
- **Every change is an existing audited action.** The pane defines none of its own.

### One overlay, one editor

The display overlay and the region layer become **one** thing that draws segments and edits
them, under the same frame rule as the annotation, PDF-mark and image-editing overlays (it
joins that one gated family; it is not a fifth overlay with rules of its own). There is not a second renderer anywhere: the Reader's highlights, thumbnails with
boxes, and exports to SVG and PDF all come from the same segment records and the same drawing
rules.

### Every edit is an action

The editor owns no data. Each edit is one audited, reversible action sent to the engine,
which answers with the changed segments; the editor updates only those. Undo and redo are the
system's (⌘Z), and undo what the *action layer* did. An agent over MCP and the command line
can make every edit the editor can, through the same actions.

### What you can do

- **See**: what is shown follows from what you are doing, not from a panel of switches. The
  working pass is shown. Finer levels appear as you zoom in. Selecting a segment shows its
  links and its place in the order. There are two switches only: *show the reading order*
  and *show the links*. Comparing passes is done by opening a second pass beside the first,
  the same way two sources are compared.
- **Select**: click; shift-click; band; "select the same kind"; step through a reading order
  with the arrow keys; go up to the parent or down to the children.
- **Draw**: a box, a polygon, a point, a line, a baseline. On the iPad, with the Pencil.
- **Reshape**: drag a corner or a side; add a point (double-click an edge or a baseline);
  remove a point; move the whole shape; nudge with the arrow keys.
- **Propose**: click on something and the engine proposes its shape, which you then adjust.
- **Cut and join**: a scissors stroke across one or many lines splits them (across columns in
  one go); join merges the selected segments; group lines into a region; ungroup.
- **Set**: kind, pass, campaign, direction (and "reverse this line"), language, script,
  hand, furniture or text, table row and column.
- **Order**: see the order as numbers on the page and as a list; drag in the list, or click
  segments in turn on the page, to reorder; choose which named order you are editing.
- **Link**: drag from one segment to another and pick the link's type; see and delete links.
- **Match**: say that a segment in a new pass is the same as one in an old pass.
- **Read while you edit**: readings are typed in the **Reader**, not the Source view. With a line
  selected, the Reader shows that line's picture above its reading, and Return moves the
  selection to the next line in the order; the Source view follows. Line-by-line transcription is
  keyboard-only if you want it to be, and the three surfaces stay three.
- **Mark**: note, highlight, check and tag the selection.
- **Georeference**: drop control points and give them coordinates.

Every command is in the menu bar with a shortcut, in the context menu of a segment, and
reachable by keyboard alone.

### Apple Pencil

The Pencil draws polygons, baselines and scissors strokes, and taps to select. Separately, a
researcher can **trace** a sign or a stroke with the Pencil: the trace is kept with its
points, timing, pressure and tilt, as the **stroke** level of the ladder. That is how the
ductus of a letter (the order and direction of its strokes) can be recorded.

### It must stay smooth

A dense page can have twenty thousand word and character shapes on a very large image. The
editor must zoom and pan smoothly, find the shape under the pointer at once, and drag a point
without lag, on the oldest supported iPhone as well as a Mac. The survey's advice: tile the
image for deep zoom; keep shapes in a spatial index for hit-testing; draw only what is
visible at the current zoom (characters appear when you are close enough to see them).
SwiftUI's simple canvas has no per-shape hit-testing or accessibility of its own, so both are
built. Before the editor is built, **a small trial settles the drawing approach** by
measuring: frames during zoom and pan at 5,000 and 20,000 shapes; time to hit-test and to
drag one point; peak memory on a very large scan; and one edit going through the engine and
system undo in under a tenth of a second.

### The plan for slices 13 and 13b: the existing Preview, and wireframes first

**Ruled 2026-09-27.** The drawing editor (13) and editing a page by its text (13b) are **not a new
surface**. They build on and upgrade the **existing Preview / Source view**: its selector toolbar,
the markup row (select, wordSelect, drawRegion, line, highlight, note, star, check), the Edit
Segments mode (#5114), the What-to-show menu, and the Inspector's region verbs. The goal is
getting the Preview good, not adding a pane beside it.

**Wireframes come before any slice-13 code.** The order is:

1. **Inventory** what the Preview has today: the toolbar and selector, every markup-row tool,
   the Edit Segments mode, every switch in the What-to-show menu, and the Inspector's region verbs.
2. For each `source.editor.*` and `source.textedit.*` behaviour, say **where it would live in
   that existing Preview**, and what gets merged, moved or removed. Whether the What-to-show menu
   can come down to the ruled *two switches* (`source.editor.two-switches`) is decided here.
3. The inventory and proposed layouts go to the manager, who turns them into wireframes the
   maintainer clicks through. **The maintainer rules before anything is built.**

The first things built there are the three easy-editing behaviours (`source.editor.preview-crud`, `source.editor.join-is-easy`, `source.editor.make-new-in-the-preview`, #6181-#6183): the owner's own complaints about the Preview.

Steps 1 and 2 were written in a build note of 2026-09-27 (the Preview inventory; folded into this
spec on 2026-11-30 and removed, see Rulings): the controls of that day, each
`source.editor.*` and `source.textedit.*` behaviour placed in the existing Preview, and six
questions for the maintainer.

**Rulings on the wireframes (2026-09-27)**, the six questions of the Preview inventory:

- **Q1, Draw Region: merged** into the one Shape tool. In the mode it draws a segment; outside it,
  a marquee (a run scope), as today.
- **Q2, display switches: kept, rethought as LAYERS.** The image on or off, and the overlays on
  or off. Overlays *without* the image is a case the maintainer wants. Each layer has good
  defaults tied to the workspace. This overrides the inventory's proposal to remove Show Regions
  and Show Word Bounding Boxes, and `source.editor.two-switches` is read as layer switches with
  workspace defaults, not a hard count of two.
- **Q3, the Edit Segments switch:** in the pane HEAD beside the pencil, AND still in What to show.
- **Q4: Combine is renamed JOIN everywhere**: the page, the Inspector and the menu.
- **Q5, reordering: in all three places** (the Reader, the Inspector, the Segments pane), by
  drag-and-drop and by keyboard shortcuts, with ONE behaviour. One implementation with the same
  verbs, never three.
- **Q6, marks:** a mark applies to the SELECTION, or attaches to whatever is drawn over. Check can
  check a whole paragraph (a region), star works like check, and highlight draws over segments.
  **The target is what Apple Preview supports for PDF annotations.** So PDFKit's annotation types are
  read before marks are designed, and marks stay exportable as real PDF annotations.
  **Applied 2026-09-27** by the manager from that standing ruling, as defaults the maintainer can
  overrule (the four questions of the PDFKit reading; the whole mapping is on
  `source.editor.marks`): a note exports as Preview's Note
  (PDF `Text`, the icon); star and check are named `Stamp`s; no Square, Circle or Ink tools until
  asked for; and the PDF import stops folding other marks into highlight.

**Ruling, the built-in three-column workspace (2026-09-27).** It opens with its layers split across
its panes: **left**, a Preview showing the image with the overlays OFF; **middle**, a Preview showing
the overlays with the image OFF; **right**, the Reader, as the text editor. The other built-in
workspaces keep the image on. Built as `PaneConfig` layer values on those two Preview leaves
(`previewImage`, and the overlay layer), pinned by a `PaneListTests` test of all three panes.

**Which pass the image draws (#5146, applied 2026-09-27 from the programme's rules).** When a page
has several passes, the Source view draws the first that has boxes in this order: **the page's working
pass as the engine reports it** (`PassRead.working`: the pass a person CHOSE, #5156, or else the
ladder's own answer; taken from the engine since #5443 so the image and the text cannot pick by two
copies of the rule, and so an outside edit from a synced folder, which the app cannot tell from an
import, never jumps it) → **hand-curated**
(a person's pass, or any pass holding a box a person drew; the 2026-09-03 rule) → **every other pass,
newest first**, an import among them → **legacy artifact geometry** (boxes still read from an artifact,
ranked among themselves by the 2026-08-25 type tiers). **An import has no rank of its own (ruled
2026-10-04, #5443):** a PAGE, ALTO, TEI or folder import is just the first pass on the page, ranked by
date like a machine's, and its maker is named where the file says it (the notebook-corpus DOCX draft was
Qwen-VL's). Until 2026-10-04 an "imported" tier sat above machine passes, so a geometry-free TEI import
of a draft blanked Preview on 358 of 374 notebook-corpus pages. **A pass without shapes is passed over for
drawing** (`ui.preview.draws-a-pass-with-shapes`): a pass whose segments are all
`shape: unstated` (or have no box) goes behind every pass with shapes -- behind, not out, so a text-only
page still selects its own lines (built 2026-10-04, #5443;
`fichero/Tests/Unit/general/Models/WorkingPassRankingTests.swift`). Since #5467 the engine does this
ranking and serves its answer on each pass: `drawn` (the pass the image draws) and `rank`.
A pass with no artifact behind it is ranked, never dropped: an imported page's only pass has none,
and dropping it is why an imported page showed its text and no boxes. **The inspector's focused
artifact still goes first when it has boxes (2026-08-27).** Code: `SegmentDisplay.drawingOrder`, the one
function that orders passes for drawing (#5467): the focused artifact's pass when it has a shape, then the
engine's `drawn` pass, then the rest by the engine's `rank`. The app ranks nothing itself
(`fichero/Tests/Unit/general/Models/DrawingOrderTests.swift`).

**Ruling, the Inspector rethought from the archive model (2026-09-27)**, on the four questions of
the Inspector build note (folded into this spec on 2026-11-30 and removed, see Rulings):
1. **Verbs, not typing.** The Inspector never types a reading or draws a shape. It offers verbs on
   the selection: reorder, Join, set language or hand, attribute.
2. **A path head and the same sections at every level**, empty sections hidden, as proposed.
3. **Words can be reordered under a line**, with the same verbs as lines (drag, ⌥⌘↑/↓, start / end),
   through the same `ReadingOrderStore`.
4. **The eleven document tabs stay** as the source level's view. The Artifacts tab's region rows fold
   into the Order section.

**What "as proposed" was (the note's proposal, 2026-09-27, kept because ruling 2 points at it).**
"The Inspector inspects the SELECTION, and a page or a source is a segment like any other. Its
head is a **path**: Source › page 2 › block 3 › line 14 › word 5. Clicking a crumb inspects that
level, so the path is how you move up. Below the head sit **the same sections at every level**, in
a fixed order": Text, Order, Language & script, Hands, Certainty, Signs, Links, Rights, Making.
"A section with nothing to say at that level is hidden, never shown empty. [...] Level changes
what a section *holds*, not which sections exist, so the Inspector never re-lays itself out when
you go up or down." A **mixed selection** shows "the path of the **nearest common parent**; a
count by kind ("3 lines, 1 word"); only the facts that are **the same across all of them**. Where
they differ, the row says "mixed" and lists the values, never picking one; the verbs that apply to
every selected segment (set kind, language, hand), and no verb that only applies to some."
**The Inspector follows the focused pane's selection** (the note cites "the per-pane selection
ruling, 2026-09-27"): the focused Source view pane's selection; the Reader's caret as a selection
of one line; the Segments pane's selection the same way. "The Inspector has no selection of its
own to keep in sync; it is always showing someone else's." The note's build order: "first the path
head plus the Text and Order sections at line, word, block and page, using what exists [...]. Then
Language & script, Hands and Making, the facts with engine data behind them."
What each section shows is owned by the behaviour it shows, each with its own tag and its app
code: Text `source.reading.*` (`readings-and-apparatus.md`); Order `source.order.*` and
`source.editor.reorder`; Language & script `source.lang.*` and `source.dir.per-segment`
(`languages-scripts-signs.md`); Hands `source.hand.*`; Certainty `source.sure.*`; Signs
`source.sign.*` and `source.letterform.*`; Links `source.link.*` and `source.statement.*`
(`segments-and-geometry.md`); Rights `source.rights.*` (`rights-and-access.md`); Making
`source.making.in-inspector` (`models-chains-and-projects.md`) and
`source.segment.versioned-alone`. The path head and the layout are
`source.editor.inspector-is-a-form-at-every-level` (`../ui/segment-editor.md`) and
`source.editor.inspector-segment-pane-is-laid-out-in-groups` (below, under "CRUD on every surface"); a
multi-selection is `source.inspector.multi-selection` (`models-chains-and-projects.md`).
Built: the path head in `fichero/fichero/Models/InspectorPath.swift`, drawn by
`fichero/fichero/Views/Inspector/Source/SegmentInspectorView.swift`; a line clicked on an imported
page is the line the Inspector shows
(`fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`,
`testALineClickedOnTheImportedPageIsTheLineTheInspectorShows`).

Slice 12 (the speed trial) is a hard gate before any of this.

### Slice 12: the speed trial, and how it is measured

The trial is a **hard gate**: the editor is not built on a drawing approach that failed it.
A gate needs a number that can be failed and a method that two people follow to the same
answer, and this section is the method. It is written because the numbers were ruled and the
method was not, and a threshold without a method is two people disagreeing politely. Three
measurement mistakes in one week of this programme — a cause named from a single run, a 13%
difference that was noise, and a figure quoted from a comment as though it had been measured —
are what this is guarding against, and every rule below has one of them behind it.

**What the numbers are.** Ruled already, and not reopened here: sixty frames a second during
zoom and pan, twenty thousand shapes, the oldest supported iPhone, and one edit through the
engine and system undo in under a tenth of a second. Sixty frames a second is a budget of
**16.7 ms per frame**, and the gate is on the **worst frame in the run, not the mean** —
a mean hides exactly the dropped frame a person feels. Hit-testing and dragging one point are
each inside one frame's budget, because they happen during a gesture.

**Peak memory has no ruled ceiling and this spec does not invent one.** The trial measures and
records it on a very large scan, and the ceiling is set from that first measurement and ruled
before the gate can fail anything on memory. What the trial can already fail on is **growth**:
memory must not scale with the page's shape count once only the visible shapes are drawn, and
a run whose peak grows between 5,000 and 20,000 shapes in proportion to the count has failed
regardless of the absolute figure.

**Which page.** One committed fixture, named in the test, and **declared for what it is**. Its
shape count, its nesting (regions, lines, words, characters) and the distribution of shape
sizes are taken from a real dense import measured for the purpose; the shapes themselves are
generated, so that the fixture can live in the repository and so that the trial is repeatable.
A generated fixture described as a real page would be the same lie as a number quoted from a
comment, so the fixture's own file records which real page its distribution came from.

**Which machine.** Two, and both are named in the result: the oldest supported iPhone (the
ruled target) and the Mac the work is done on. A number with no machine beside it cannot be
compared with next month's number, so the record carries the device model, the OS version and
the build configuration. **Release, not Debug** — measuring a Debug build and calling it the
product's speed is measuring the wrong thing.

**How many runs, and which number counts.** The first run is discarded as cold, then **five
runs**, and the recorded result is the median of the five together with the worst frame seen
in any of them. One run is not a measurement: a single figure cannot be told apart from
noise, and this programme has already mistaken noise for a 13% regression. If the five runs
disagree by more than a tenth of their median, the run is **inconclusive rather than passing**,
and the answer is more runs or a quieter machine, never the best of the five.

**What counts as the machine being idle.** No build running, no background embedding,
processing or conversion, no other lane's test suite, mains power, and the thermal state
recorded with the result. A run taken while the machine was thermally throttled is **void, not
failing** — the two are different facts and recording a throttled run as a failure would send
somebody to optimise code that was never slow. The trial refuses to record a result when it
cannot read the thermal state, because a gate that cannot read its input must fail rather than
pass quietly.

**What the number is measured against.** A committed baseline file, one line per measurement,
the way the spec pipeline and the swallowed-exception seam keep theirs. A run is compared with
the baseline and a regression beyond the noise band is a failure; a clear improvement updates
the baseline in the same commit as the change that earned it, never in a commit of its own.
The baseline records the machine, the OS, the fixture and the date, because a baseline that
does not say what it was measured on is a number somebody will argue with.

**What the trial may conclude.** That a drawing approach holds, or that it does not, or **that
the target itself is wrong** — the ruled sixty frames at twenty thousand shapes on the oldest
iPhone may turn out to be the wrong gate, and the trial is allowed to come back and say so
with its measurements. What it may not do is pass by lowering the target quietly.

### Accessibility

Drawn shapes are invisible to VoiceOver unless the editor describes them. Each visible
segment is an accessibility element with its kind, its reading and its place in the order,
and every command that can be done with the pointer can be done from the keyboard.

### Segment pictures

Wherever a segment appears (the Inspector, the transcription strip, a comparison, a training
export) its picture comes from one engine call that cuts the image to the segment's shape.
There is one way to get a segment's picture, used by the app, MCP, the command line and
export.

## Behaviors (every one is **[GAP]**: designed, not built; each cites its issue on milestone `source-model`, 322)

Reading before editing (the app's first step: it draws from the seam, and edits nothing new)
- `source.app.one-segment-store` — **[OK]** (→ #4954) one store in the app holds a document's
  segments and passes, read from the engine's one segments call; it is the only caller of that
  call, and nothing else in the app keeps segments. `Models/SegmentStore.swift` keyed by
  document id, the only caller of `SegmentService`, pinned by
  `SegmentStoreTests.testLoadReplacesOnlyTheNamedDocumentsEntryLeavesOthersUntouched`
  (that one row of the claim — one document's entry replaced, every other untouched — is what
  a second store would break first).
- `source.app.index-is-the-engines` — **[OK]** (→ #4954) a box on screen is addressed by the engine's
  own index for it, never by its position in what happens to be drawn; leaving an undrawable
  box out of the drawing changes no other box's address. `Models/SegmentDisplay.swift` keeps
  array position AS the engine index, so an undrawable segment stays at its own `boxIndex` as a
  zero-size placeholder rather than being dropped, and a pass whose indices have a gap or a
  repeat is **refused whole** rather than renumbered. Pinned by
  `SegmentDisplayTests.undrawableSegmentStaysAsZeroSizePlaceholder`,
  `::duplicateBoxIndexRefusesThePass` and `::gapInBoxIndexRefusesThePass`.
  An earlier draft gave boxes their own `engineIndex` field and a review reverted it: a dozen
  existing readers send an array offset straight to `PUT …/regions`, so a second index space
  would have desynced exactly the readers it was meant to protect.
- `source.app.edits-name-the-chosen-pass` — **[OK]** (→ #4954) an edit made on the page is sent to the
  result the shown pass came from, and to no other; when what is shown changes (another pass
  wins; an artifact is chosen in the Inspector), the next edit follows it; with nothing shown,
  no edit is sent.
  **All three clauses were already implemented and none was tested** (audited 2026-09-27): every
  verb in `ZoomableImagePreviewMac+Regions` guarded on `ocrGeometryArtifactId`, the id of the
  artifact whose boxes are on screen — which since the seam wiring comes from the winning PASS —
  and clause 2 falls out of `FocusedArtifact.shared.id` being part of the preview's `.task(id:)`
  identity, so choosing another artifact reloads the geometry and reassigns the id.
  The refusal is the clause that was untestable, because it lived inside view methods. It is now
  `RegionEditTarget`, extracted with the verbs' behaviour unchanged, and pinned by
  `RegionEditTargetTests.directEditWithNothingShownIsRefused`,
  `.selectionEditWithNothingShownIsRefused` and — the one that stops the worst version —
  `.aStaleSelectionIsRefused`: a selection made against the PREVIOUS artifact is refused rather
  than retargeted, because indices are positions in one artifact's box list and replaying them
  against another deletes different boxes. 9 tests.
  The stated exception is the marquee promotion: drawing a new region on a page with no geometry
  artifact creates a bare `regions` artifact first (2026-08-29), which is a creation rather than
  an edit sent to the wrong result.
- `source.app.curated-pass-stays-on-top` — **[OK]** (→ #4954) a pass that a person made, or that
  carries any segment a person made, is shown ahead of every machine pass, as today; a newer
  machine run never covers a person's region. `SegmentDisplay.drawingOrder` (until #5467,
  `OCRGeometrySelection.rankedPasses`) ranks a pass
  human when `provenanceKind == .human` **or** any of its segments is hand-curated, with a `-1`
  override over the two type tiers and newest-first within a rank — through the same
  `rankCandidates` the artifact path uses, which is what makes it literally "as today" rather
  than a second ranking. Pinned by
  `DrawingOrderTests.drawingOrderAuthorityBeatsRecency` (moved from `OCRGeometrySelectionTests`; the
  artifact path's `rankCandidates` it shared is deleted, #5467). Was pinned by `DrawingOrderTests.drawingOrderAuthorityBeatsRecency`, which no longer exists: since #5467 the app ranks nothing and the engine ranks a person's pass ahead (`rank_passes` in `fichero-server/src/fichero_server/models/readings.py`). Tests: `fichero-server/tests/unit/api/test_one_working_pass.py::test_a_persons_work` and `fichero/Tests/Unit/general/Models/DrawingOrderTests.swift::theDrawnPassIsFirst` (the app follows the engine's order).
- `source.app.overlays-draw-from-the-seam` — **[PARTIAL]** (→ #4954; an imported page's boxes → #5146) the boxes drawn over an image and
  over a PDF page both come from that store through one shared function, with the same
  drawing code as today and no new overlay; a page looks the same before and after the switch.
  ~~**The shared function exists and is tested and no view calls it**~~ **Corrected 2026-09-27
  (#5146), read on disk:** both drawing paths call it first -- the image canvas in
  `OCRGeometryOverlay.swift` (`loadOCRGeometry` → `SegmentDisplay.selected(for:store:)`) and the PDF
  page in `PDFPageView+OCRBoxes.swift` -- with the artifact path as the fallback. What kept an
  imported page's boxes off the image was the ranking inside it: `rankedPasses` dropped any pass with
  no artifact type, which is every imported pass. Fixed by ranking such passes (the ladder above), and
  pinned end to end by `ImportedPageDrawsItsBoxesTests` over the engine answer that
  `test_imported_page_draws_its_boxes.py` records from a real PAGE import.
  **Equivalence is pinned, which is the half a unit test can make** (2026-09-27): for one page's
  boxes, the seam and today's artifact path agree field for field including `isHandDrawn`, so
  curation styling does not change the day it is wired
  (`SegmentDisplayTests.seamMatchesTheArtifactPathForTheSamePage`); the one intended divergence
  is an undrawable segment's zero-size placeholder, which keeps every later box's index and
  paints nothing (`SegmentDisplayTests.theOneDifferenceIsThePlaceholderAndItIsInvisible`).
  **Wired 2026-09-27, both paths.** Neither `SegmentService` nor `SegmentStore` was constructed
  anywhere in the app, so the seam had no instance to read: `SegmentStore` gained `shared(for:)`
  on `ArtifactEntityStore`'s keyed-singleton idiom, `LibraryManager` builds the service beside
  the others and registers the store with the change stream — **without that registration
  `apply`/`resync` were dead code** — and `LibraryServiceEnvironment` injects the service at the
  one boundary list whose own comment says "add new library services HERE and every boundary gets
  them". The image overlay (`OCRGeometryOverlay.loadOCRGeometry`) and the PDF page
  (`PDFPageView+OCRBoxes.loadOCRGeometry`) now read the seam first and keep the artifact path
  only for a host with no library environment, which is the existing optional-service idiom in
  both files rather than a second source of truth.
  **The seam had to grow one thing before it could replace the views, and stage 1 had named it**:
  the inspector's selection outranks the ladder (Daniel, 2026-08-27, "when I click on different
  regions in artifacts, should bounding boxes update?"), and `SegmentDisplay`'s own docstring
  called that "the acknowledged gap when this function is actually wired in". It is now
  `preferringArtifactId`, a REORDER and never a filter — a focused artifact with no usable boxes
  falls through to the ladder, as the artifact path does. Pinned by
  `SegmentDisplayTests.focusedArtifactOutranksTheLadder`,
  `.focusOnAnotherPagesArtifactChangesNothing` and `.focusedButUnusablePassFallsThrough`.
  **The focus override stands (ruled 2026-08-27).** Since #5467 it lives in `SegmentDisplay.drawingOrder`,
  ahead of the engine's `drawn` pass, still a reorder and never a filter: a focused artifact with no
  shape, or another page's, falls through. The artifact-path fallback is deleted, and both loaders read
  the seam alone, which serves every unconverted result as a pass. Re-pinned by
  `SegmentDisplayTests.focusedArtifactOutranksTheDrawnPass`, `.focusOnAnotherPagesArtifactChangesNothing`
  and `.focusedButUnusablePassFallsThrough`, and through the real store by
  `ImportedPageDrawsItsBoxesTests.testANewerPassDoesNotTakeThePreviewButAFocusedArtifactDoes`. With an
  artifact focused, Preview can show a different pass from the Segments list and the text (an open
  question, below).
  `SegmentDisplay.selected(for:store:)` returns the geometry **and** the winning pass's artifact
  id from one answer, because the curation verbs address the artifact whose boxes are on screen
  and a separate lookup could name a pass that did not win
  (`SegmentDisplayTests.drawnPassNamesItsArtifact`).
  Not yet (from the app slice's build notes, folded in 2026-11-30): the image overlay's reload key still reads
  two counters, the artifact store's and the segment store's (`artifactEntityRevision` and `segmentRevision` in
  `fichero/fichero/Views/Preview/ImageViewer/OCRGeometryOverlay.swift`); the slice's plan was one refresh signal,
  the segment store's. The image overlay is still built for the Mac only; the PDF page draws boxes on every
  platform.
- `source.app.segment-events-patch-in-place` — **[OK]** (#4954) when the engine says which
  segments changed, the store replaces those items and no others; when it says only that a
  document's results changed, the store re-reads that one document.
  **Built 2026-09-27 and not yet compiled by anyone** — Swift, and the manager owns the build,
  so this stays `[PARTIAL]` until it has gone through one. `SegmentStore` conforms to
  `ChangeEventConsumer` over `segment.*` and `pass.*`; the decision is a pure
  `SegmentStore.plan(for:heldSegmentIds:loadedDocumentIds:)` returning patch / reload one
  document / nothing, because "those items and no others" is a claim about what the store
  CHOOSES and a test of the choice cannot be fooled by a coincidentally-correct fetch.
  `SegmentService.segment(id:)` reads one row so a patch does not need the page.
  Pinned by `SegmentStoreTests.testAnEventNamingHeldSegmentsPatchesThoseAndDoesNotReload`,
  `::testPatchWinsOverReloadWhenAnEventCarriesBoth` (every segment event also names its
  document, so a document-first branch would turn every patchable event into a page reload and
  make the behaviour unimplementable — the ordering IS the behaviour),
  `::testPatchReplacesARowInPlaceWithoutMovingAnyOther` and
  `::testAnEventAboutADocumentThisStoreNeverLoadedDoesNothing`.
  **The stage-1 deferral said this had to wait for the engine's `segment_ids`/`pass_ids` fields
  to exist. They exist and are emitted** — `reading_orders.py` (three sites), `typed_links.py`,
  `segment_conversion.py`, `segments.py` (three sites), `content_representations.py` — so the
  reason was true when written and went stale with last week's work. Built: `fichero/fichero/Models/SegmentStore.swift` (`plan(for:heldSegmentIds:loadedDocumentIds:)`, `apply`, `reread`), registered with the change stream in `fichero/fichero/Models/LibraryManager.swift`. Tests: `fichero/Tests/Unit/general/Models/SegmentStoreTests.swift::testAnEventNamingHeldSegmentsPatchesThoseAndDoesNotReload`, `::testPatchWinsOverReloadWhenAnEventCarriesBoth`.

The editor
- `source.editor.segment-focus` — **[OK]** (#4941; ruled on #5114) the segment focus is the tool bar
  the Preview already has (its markup row and the Edit Segments switch in What to show); there is
  no new mode, window or pane. It can sit beside a Reader, an Inspector, the Library or another
  Source view. **Ruled 2026-10-04 (#5114):** no new mode; retagged from what is built (below). The
  menu-bar command for the switch is owed under the menu rule (`ui/menus-and-commands.md`), and the
  drawing verbs not yet built (polygon, baseline, scissors) have their own behaviours.
  **Ruled 2026-09-27 (#5114):** segment editing is a *mode of the Source view*. It is switched on from
  the view's what-to-show menu (**Edit Segments**) like the view's other options, and it is not a
  window or a pane of its own. Off, which is the default, the page is for reading.
  **The rule, in one sentence: with the mode off, nothing on the page changes.** Selecting stays
  available, and so do the ephemeral marquees, which are run scopes and not segments, because
  choosing what to read or what a workflow runs on is reading. Every verb that writes a segment needs
  the mode: move, delete, combine, and naming a marquee or words into a region. The mode is per
  window, like the armed markup tool, so two Source views split in one window edit together.
  **Built:** `WindowState.isEditingSegments`; the menu toggle; the decisions in `SegmentEditingMode`
  (⌫ removes a picked marquee in either mode and deletes regions only in the mode; a press on a
  selected box moves it only in the mode; the markup row's Delete and Combine act only in the mode),
  applied at the drag, the context menu, the marquee's naming badge and double-click, ⌫, and the
  markup row.
  **A defect found on the way:** before this, the markup row's Delete and Combine buttons, and
  Combine's ⌘⌥C, posted `.previewRegionVerb`, and nothing in the app observed it, so both buttons did
  nothing. The Source view now observes it through the mode.
  Pinned by `SegmentEditingModeTests.deleteAndCombineActInTheMode`,
  `SegmentEditingModeTests.outOfTheModeNoVerbEdits`,
  `SegmentEditingModeTests.deleteKeyNeverDeletesARegionWhileReading`,
  `SegmentEditingModeTests.aPressOnASelectedBoxMovesItOnlyInTheMode` and
  `SegmentEditingModeTests.aNewWindowOpensForReading`.
  **Was owed before the 2026-10-04 ruling (no new mode; kept for the record):** the mode's scoping beyond the verbs. That covers which surface's
  selection the Inspector follows in the mode, and a menu-bar command with a shortcut ("every command
  is in the menu bar"). The drawing verbs that do not exist yet (polygon, baseline, scissors) will
  live inside the mode when they are built. The tests pin decisions; nothing yet drives the view
  itself. Was pinned by `SegmentEditingModeTests.outOfTheModeNoVerbEdits` and `.deleteKeyNeverDeletesARegionWhileReading`, which no longer exist: since #6413 Delete and Combine act on the selection with no mode first, and Edit Segments is the Edit Shape tool. Tests: `fichero/Tests/Unit/general/Views/Preview/SegmentEditingModeTests.swift::noModeIsNeededForAVerbToAct`, `::deleteKeyDeletesTheSelectionWithNoModeFirst`, `::aNewWindowOpensForReading`.
- `source.textedit.reader-shows-segments` — **[PARTIAL]** (#5001) for a source whose segments have readings, the text
  surface shows the lines of the working pass in the named reading order, one block for each
  region and direction, and is editable; with no Source view in sight each line shows its
  picture. (Home recommended: the Reader; a sixth pane kind is the other option; the
  maintainer's to choose.) **Read from the code, not the tag, 2026-09-27:** the derivation is
  already whole — `document_text()` reads the working pass and follows the named order, spans
  and all (`fichero-server/tests/unit/api/test_textedit_engine_primitives.py::TestReaderShowsSegmentsUsesTheWorkingPassAndNamedOrder::test_the_derived_text_follows_the_working_pass_and_names_its_segments`).
  **Built 2026-09-27:** the packaging this line names — `document_text()` now also returns
  `blocks: list[TextBlock]`, one block per region, split on a DIRECTION CHANGE within a region
  (not grouped by direction value alone): a whole-page-rtl region is one block
  (`test_textedit_reader_blocks.py::TestOneDirectionIsOneBlock::test_a_whole_page_of_one_direction_is_one_block`);
  a boustrophedon (`alternating`) region is one block per line, proven by the explicit
  alternating-lines test plus a same-direction run still merging within it
  (`::TestADirectionChangeStartsANewBlock::test_boustrophedon_alternating_lines_are_one_block_per_line_not_one_merged_block`,
  `::test_a_run_within_an_alternating_page_still_merges`). Decision written down here per the
  spec: `alternating` and `follows-baseline` are both non-orientable and NEVER merge with a
  neighbour, even an identical one — each such segment starts its own block
  (`::TestNonOrientableValuesNeverMerge::test_follows_baseline_is_one_block_per_segment`,
  `::test_alternating_as_a_per_segment_value_is_also_one_block_per_segment`). Region grouping
  (two same-direction regions still stay two blocks; a segment with no region parent gets a null
  region) is covered by `::TestRegionGrouping`. No Source-view surface exists yet either way —
  this is the derivation and packaging only.
  **Built 2026-09-28 (bugs lane), the Reader page's half:** the served page lays each page out in
  its direction and is editable where it has a line map (see `every-direction` and
  `typing-is-a-new-reading` below); a line move patches the page in place
  (`fichero-server/tests/unit/api/test_reader_directions.py::test_after_a_move_the_caret_is_on_the_moved_line`). Still
  PARTIAL: "each line shows its picture" is not built, and the screen path is not run end to end.
- `source.textedit.typing-is-a-new-reading` — **[PARTIAL]** (#5001) typing corrects the reading of the segment under the
  caret as a new reading whose maker is the person, set by the engine; the earlier reading
  stays. **The engine primitive is whole**, tested against the request the app would actually send
  (a real actor, no run_id, no via_mcp) rather than a synthetic id:
  `representation.create` sets the maker from `ActionContext` via `provenance_kind_from_ctx` —
  the same function the machine-claims-stored-as-human defect (2026-09-18) fixed — never from
  client input (`RepresentationCreateParams` forbids a `created_by`/`provenance_kind` field
  outright), and no update action exists for a reading, so the earlier one cannot be touched.
  **Stays PARTIAL**, not OK: the SURFACE — a text edit that calls this action on
  keystroke-commit — does not exist, and #5001 (the umbrella this whole family is tracked under)
  is still open. Pinned:
  `test_textedit_engine_primitives.py::TestTypingIsANewReadingSetsTheMakerFromContext` (all four
  cases: a real actor recorded as human, a workflow run recorded as workflow even under the same
  actor name, a client-supplied maker refused outright, the earlier reading unchanged by a
  correction). **What is not built is the SURFACE** — a text edit that calls this action on
  keystroke-commit does not exist; that is #5001's UI half, tracked separately.
  **Built 2026-09-28 (bugs lane, #5154), the page's half:** the Reader is editable where it has a
  line map; a line's typing is posted once, on leaving the line, blur, or before a split, join or
  move, as `readingEdit {pageId, segmentId, text, previous, basedOn}`, `basedOn` being the line's
  counting reading; an edit that reaches another line is refused and the text put back
  (`fichero-server/tests/unit/api/test_reader_typing.py::test_typing_in_a_line_is_that_line_and_nothing_else`,
  `::test_an_edit_across_two_lines_is_refused`, `::test_the_edit_message_names_the_reading_it_corrects`,
  `::test_the_edit_message_is_enough_for_the_call_swift_makes`). The correction then COUNTS
  (#5175, `fichero-server/tests/unit/api/test_a_correction_counts.py`). **Still PARTIAL:** the Swift bridge (archive, #5154)
  and one end-to-end run from the screen.
  Built since (the Swift bridge, #5154): `fichero/fichero/Views/Reader/Knowledge/ReaderTextEdit.swift`
  turns the page's typing message into the reading action; pinned by
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`
  (`testTheReadersEditSplitAndJoinMessagesBecomeTheirActions`, `testARunOfTypingIsOneReadingOneAuditOneUndo`).
  Not yet: a run from the screen.
- `source.textedit.return-splits-the-line` — **[PARTIAL]** (#5001) Return inside a line splits that segment at the caret
  in one action: the reading divides at the caret; the cut falls between words when their
  places are known, otherwise by proportion along the baseline and marked estimated; the
  first part keeps the id. **Read from the code, 2026-09-27:** `segment.split` already takes an
  independent geometric `anchor` and text `reading_span` per part — the primitive a Return
  handler would call — pinned by
  `test_textedit_engine_primitives.py::TestReturnSplitsTheLineSegmentSplitPrimitive::test_a_split_takes_an_independent_anchor_and_reading_span_per_part`.
  **Not built, confirmed absent by search rather than assumed** (`::test_no_caret_to_geometry_mapping_exists_in_the_tree`):
  the mapping from a caret's character offset to a geometric cut point, in any direction —
  word-aligned when word children exist, proportional-along-the-baseline and marked estimated
  otherwise. This is a design decision (what the estimate looks like, how it behaves for RTL and
  boustrophedon text) and is not implemented anywhere in the tree.
  **Built 2026-09-28 (bugs lane, #5154):** the proportional estimate. `segment.split(at_offset=)`
  cuts the counting reading at the character and the box in proportion to it along the line's
  resolved direction -- rtl from the right edge, ttb from the top -- both parts marked
  `metadata.cut = "estimated"` (`fichero-server/tests/unit/api/test_return_splits_the_line.py::test_an_rtl_line_splits_from_the_right`,
  `::test_a_column_splits_from_the_top`, `::test_an_offset_outside_the_line_is_refused`); the
  absence pin became `test_textedit_engine_primitives.py::TestReturnSplitsTheLineSegmentSplitPrimitive::test_the_one_offset_to_geometry_mapping_is_the_estimated_cut`.
  The page posts `lineSplit {pageId, segmentId, offset}` on Return
  (`fichero-server/tests/unit/api/test_reader_typing.py::test_return_splits_at_the_caret_in_the_lines_own_text`). **Still
  PARTIAL:** the word-aligned cut when word children exist, boustrophedon, and the Swift call.
  Built since (the Swift call, #5154): the page's `lineSplit` message becomes the split action in
  `fichero/fichero/Views/Reader/Knowledge/ReaderTextEdit.swift`; pinned by
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`
  (`testTheReadersEditSplitAndJoinMessagesBecomeTheirActions`).
- `source.textedit.backspace-joins-in-reading-order` — **[PARTIAL]** (#5001) Backspace at a line's start joins it to the line
  before it in the reading order, in one action, keeping the earlier line's id; refused with
  the reason across regions or passes. **`segment.merge` is the primitive, and as of 2026-09-27
  both refusals are built:** it already refused across pass/document
  (`SegmentPassMismatchError`); the across-REGION refusal did not exist until this session —
  `_action_merge` never checked `parent_segment_id` at all, so two segments from different
  regions merged silently. Added `SegmentRegionMismatchError`, checked right alongside the
  pass/document check, with the ordinary same-region case proven unaffected
  (`fichero-server/tests/unit/api/test_segments_write_actions.py::TestMergeRefusesAcrossRegions`,
  3 tests: two different regions refused, one region + one no-region refused, same region still
  merges). **Still not built:** "keeping the earlier line's id" is not automatic — `keep_id` is
  caller-chosen (proven by `TestMergeKeepsTheKeptRowUntouchedForOrdering::test_merge_accepts_the_caller_chosen_keep_id_verbatim`),
  so a Backspace handler choosing "the earlier line" is the caller's job, not this primitive's; no
  Source-view surface exists to call it from either way.
  **Built 2026-09-28 (bugs lane, #5154), the page's half:** Backspace at a line's start (never the
  page's first line) posts `lineJoin {pageId, segmentId, intoSegmentId}`, `intoSegmentId` the
  line before it in the page's text order, for `segment.merge` keeping it
  (`fichero-server/tests/unit/api/test_reader_typing.py::test_backspace_joins_only_at_a_lines_start_and_never_the_first`).
  **Still PARTIAL:** the Swift call.
  Built since (the Swift call, #5154): the page's `lineJoin` message becomes `segment.merge` in
  `fichero/fichero/Views/Reader/Knowledge/ReaderTextEdit.swift`; pinned by
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`
  (`testTheReadersEditSplitAndJoinMessagesBecomeTheirActions`). Not yet: a run from the screen.
- `source.textedit.deleting-words-keeps-ink` — **[PARTIAL]** (#5001; #5190) removing text is a new reading without those words;
  no segment is deleted by it; a segment that has no reading, or an emptied line, is shown as such; deleting a segment is a separate, named command.
  **Page half built (2026-09-28):** an emptied line is a new, empty reading through
  `representation.create`, stays in the line map as a zero-width line, and is drawn in its place as
  an empty line under its segment (`.line-empty`, a drawn placeholder, so no offset moves); a caret
  there is on that line (`fichero-server/tests/unit/api/test_reader_runs_and_empty_lines.py::test_a_line_whose_words_are_all_deleted_stays_on_the_page`).
  **App half built:** a `readingEdit` that removes words, down to an empty line, only ever becomes
  `representation.create`, never a segment action, and the line stays
  (`ImportedPageDrawsItsBoxesTests.testDeletingWordsIsANewReadingAndNeverTouchesTheSegments`, over the
  recorded Syriac page). **The joint (2026-09-28):** the served page's OWN script, run in node on the imported Syriac page, posts through its own `notify` (`test_imported_page_draws_its_boxes.py::test_the_served_page_s_own_messages_are_recorded_for_the_app_s_bridge`, regenerated every run, failing on drift), and those exact bodies go through the bridge's own parse and `ReaderTextEditRunner` -- what `applyTextEdit` runs -- to the requests the engine takes (`ImportedPageDrawsItsBoxesTests.testTheServedPagesOwnMessagesBecomeTheRequestsTheEngineTakes`) (every word deleted is an empty `representation.create`, never a segment action). **A segment with no reading, shown as such (built 2026-09-28):** a line, word or
  character with no counting transcription (`SegmentsPane.lacksReading`) is drawn hollow and dashed on the
  image, never hidden, and still picked by a click; the Segments pane lists it "Line 17 · No reading"; the
  Inspector's Text says "No reading" and offers **Type a Reading…** (`representation.create`, ⌘Z), after
  which the mark goes. An emptied line is not marked: it has a reading, an empty one. Pinned on the imported
  Syriac page with a line drawn by its baseline
  (`test_imported_page_draws_its_boxes.py::test_a_segment_with_no_reading_is_listed_as_such_and_typing_one_gives_it_text`,
  `ImportedPageDrawsItsBoxesTests.testASegmentWithNoReadingIsShownPickedAndListedAsSuchAndTypingOneClearsIt`).
  **Worded as "a segment that has no reading" (ruled 2026-09-28 by the lead, default accepted):** words
  keep their OWN readings (import writes one per word) and the Reader edits lines, so deleting every word of
  a line leaves its word segments WITH their readings, stale against the line. Whether to show that
  disagreement, retire those word readings, or leave it was the maintainer's question. **Ruled 2026-09-28: retire** — see "When a Reader edit takes a word's text out of its line" below (#5190).
**When a Reader edit takes a word's text out of its line (#5190).**

**Ruled by the maintainer, 2026-09-28:** when a Reader edit takes a word's text out of its line, the engine
**retires** that word's reading. The behaviours below are the spec for that ruling; the engine half is built (2026-10-01). The
defaults marked "(default)" are the lead's reading of the ruling, and the maintainer may revisit them.

What exists today, read from the code on 2026-09-28 and not yet run to confirm:

- Import writes one reading per word, from PAGE `TextEquiv` or ALTO `String@CONTENT`. A word reading holds
  no position in its line's text.
- The page text's `read_through_children` (`segment_readings.py`) skips a line whose children have text, so that line's
  text on the page comes from its words.
- The line map (`page_text_cache.line_map`) folds those word spans into the line and gives the line
  `representation_id = None` ("read from its words").
- So a line reading typed in the Reader over such a line creates a `representation.create` that the page
  does not read: the words still win. Whatever else #5190 builds, `an-edited-line-reads-from-itself` has to
  come first. (Correction 2026-10-01: the recorded Syriac page has no line of several words with their own text,
  nor has the Clm ALTO -- one text-bearing "word" per line. The tests use the corpus's Transkribus German
  Fraktur PAGE page, 524 words with `Word/TextEquiv` over 74 lines.)

- `source.textedit.word-spans-in-the-line` — **[OK]** (→ #5190; pinned by `fichero-server/tests/unit/models/test_word_spans.py`; runs are token ranges, not yet UTF-16 offsets, as nothing reads them) **What the words held.** The line's text
  before the edit ("the base") is what the page showed:
  - its counting line reading, if it has one;
  - otherwise its words' counting readings joined with single spaces in text order. The derived text's
    `DerivedTextSpan`s already produce this.

  Each word with a counting reading holds one span `[start, end)` of the base. Offsets are UTF-16, as for
  every anchor (`core/utf16_offsets.py`). The engine works the mapping out when the edit lands and never
  stores it. It is always recomputable from the base, the new line reading and the words' readings, so
  a stored copy could only go stale (`source.derived.recomputable`).

  The line's base is the reading the edit corrects: `corrects_representation_id`, or the words when
  `basedOn` is None. A later edit to the same line maps against the previous edit's line reading, not
  against the words again.
- `source.textedit.a-word-leaves-the-line` — **[OK]** (→ #5190; pinned by `fichero-server/tests/unit/models/test_word_spans.py`, one test per case below) **What "leaves the line" means.** The base
  and the new line reading are both split into whitespace-separated tokens. The tokens are aligned in
  order, the same `difflib.SequenceMatcher(autojunk=False)` alignment as `views.diff_word_tokens`. A word
  **stays** only when:
  - the whole of its span falls in an `equal` run of that alignment; and
  - its text is unchanged, compared after Unicode NFC normalisation and nothing else.

  Every other word **leaves**, and its reading is retired:
  - **Deleted.** It is gone.
  - **Changed.** One letter, a case change or punctuation fused to it all count as its text leaving
    (default). The word's reading records ink, and "ſ" is not "s". A person who corrects a word in the
    line has corrected the line, not that word.
  - **Moved.** A word taken out and typed elsewhere in the same line is `delete` plus `insert` in the
    alignment, so it leaves (default). Its old span is gone, and matching it to a new one by text alone
    would pick the wrong one of two equal words.
  - **Split or joined.** "and the" typed as "andthe", or the reverse, leaves both words.

  Whitespace inside the line never counts: `a  b` is `a b`. A word that stays gets its **new** span in the
  new line reading. Words with no counting reading are neither mapped nor retired: nothing of theirs was
  on the line.

  The rule is the same in every direction and script. The base is in logical order, never visual, so
  right-to-left and vertical lines need no case of their own.
- `source.textedit.an-edited-line-reads-from-itself` — **[OK]** (→ #5224; pinned by `fichero-server/tests/unit/api/test_an_edited_line_reads_from_itself.py`) **The edit is what the page shows.**
  Once a person's line reading counts for a line, the page text, line map and export read that line from
  **its own reading**, not from its words. `read_through_children` stops applying to it, and `line_map`
  gives it that `representation_id`, so the next edit corrects it.

  Words that stayed keep their readings and are marked on the image and in the Segments pane as before.
  This is the only way the ruling can hold. If the words still carried the page, retiring some of them
  would drop text the person just typed, and keeping all of them would drop the edit. A machine's line
  reading changes nothing here, because a machine's reading is never the record over a reading it
  disagrees with (#5175).
- `source.textedit.retiring-is-part-of-the-edit` — **[PARTIAL]** (#5190; built 2026-10-01: worked out at read time in `counting_by_kind` / `retired_word_readings`, so the Inspector's readings route, the Segments pane's `counting_texts` and every per-segment reader agree; undo brings the word back and a word given a reading after the edit counts -- `fichero-server/tests/unit/api/test_a_word_left_out_of_its_line_is_retired.py`. the audit row names them (`after.retired_word_segment_ids`, and they ride the change's `segment_ids` so open windows redraw) -- `test_the_audit_names_the_words_the_edit_retired`. redo retires again (`test_redo_retires_the_word_again`). **Still to check:** the app's panes reading the same after edit, undo and redo) **One action, one undo.** Retiring
  happens inside the same `representation.create` that saves the line reading. It is one audit row and
  one ⌘Z, never a second action or a background job.

  A retired word reading is **not** retracted and not deleted. Its row stays, its `retracted_at` stays
  empty, and its segment stays. It stops counting for the same reason a corrected line does: a person's
  newer reading of the thing it is part of left it out. The action's `ChangeSpec` names the retired word
  ids, so the audit says which words the edit retired.

  **Undo.** ⌘Z retracts the line reading, as today. With it gone, nothing retires those words, and they
  count again. Retirement is worked out from the counting line reading at read time, in the same way that
  a withdrawn correction retires nothing (`models/readings.py`, #5175), so undo writes nothing about words
  and cannot miss one. ⌘⇧Z brings the line reading back and retires them again. After an edit, its undo
  and its redo, the page, the Segments pane and the Inspector each read exactly as they did at that point,
  on the recorded Syriac page.

  A person can also give a retired word a reading of its own later: Inspector ▸ Type a Reading…, or a word
  pass. That reading is newer than the line reading and counts. "Retired" applies only to the readings
  that existed when the line was edited.
- `source.textedit.a-retired-word-in-the-inspector` — **[GAP]** (#5190) **What the Inspector shows.** Select a retired word
  on the image or in the Segments pane. The Inspector's Text section shows its reading, labelled
  **Retired**, with the sentence "Taken out of the line by your edit of <date>". The reading is struck
  through in secondary style and still selectable, the same as the equal-alternatives listing. The word is
  not hidden.

  The section offers:
  - **Show the Line**, which selects the line and names the reading that retired the word;
  - **Type a Reading…**, as for a segment with no reading.

  The image draws the word hollow and dashed, like a segment with no reading, because it now has no
  counting text. The Segments pane lists it "Word 4 · Retired", which differs from "No reading": the word
  had a reading and the edit took it out.

  A strict project shows the same thing. Retirement is not a disagreement, so it never makes a line's
  text vanish.
- `source.textedit.retired-words-in-the-export` — **[PARTIAL]** (#5190; built 2026-10-01 in `page_export.page_from_library`: a retired reading is dropped before the segment is written, so a retired word goes out with its shape and no text, and is no alternative either -- PAGE XML pinned by `test_a_word_left_out_of_its_line_is_retired.py::test_the_export_writes_a_retired_word_with_its_shape_and_no_text`. ALTO (`String CONTENT=""`) and hOCR (an empty `ocrx_word`) pinned by `test_alto_and_hocr_write_a_retired_word_with_no_text`. **Still GAP:** TEI -- once a person's line text differs from its words joined, the TEI writer takes its no-words branch, so a retired word's `zone` is not yet written at all -- and the library-to-library round trip below) **The export.** Every exporter writes what the page
  shows:
  - the line's text is its counting reading;
  - a retired word is written with its geometry and **no text**:
    - PAGE XML: a `Word` with its `Coords` and no `TextEquiv`;
    - ALTO: `String CONTENT=""`, the same form an untranscribed word already takes (→ #5130, `alto.py`);
    - hOCR: an `ocrx_word` with empty text;
    - TEI facsimile: a `zone` with no text.

  Words that stayed keep their text. Retired readings are not written as alternatives either, because
  PAGE XML's `TextEquiv@index` cannot say which one counts, and every alternative would read as a live
  transcription.

  The round-trip check follows the rule that a round trip is tested per path, with a library in the
  middle. Import the recorded Syriac page, edit a line so that one word leaves, then export and import the
  result into a second library. That library's page must read the edited line, carry the retired word as
  a segment with no reading, and carry every word that stayed with its text.

- `source.textedit.lines-move-in-the-order` — **[PARTIAL]** (#5001) cutting and pasting whole lines changes the named
  reading order and nothing on the page; other pasted text is typing, its line breaks
  turned to spaces.
  **Partly built (2026-09-27/28):** ⌥⌘↑/↓/⇞/⇟ on the caret's line posts `lineMove`, which the app
  turns into the Inspector's `reading_order.place` (archive, 3c:
  `fichero-server/tests/unit/api/test_reader_line_map.py::test_the_move_keys_name_the_caret_line_and_a_step_the_app_knows`); the
  page is then patched in place with the caret back on the moved line, not reloaded (#5170,
  `fichero-server/tests/unit/api/test_reader_directions.py::test_after_a_move_the_caret_is_on_the_moved_line`),
  and across a move AND its ⌘Z the scroll is kept by name and the caret ends where it began
  (`::test_a_move_and_its_undo_keep_the_scroll_and_the_caret`, the page's own `refreshPage` on a
  stand-in DOM; how WebKit scrolls still needs a look in the app). **Still
  PARTIAL:** cutting and pasting whole lines is not built.
- `source.textedit.one-selection` — **[PARTIAL]** (#5001) the caret's line (and word) is the selection in the Source
  view, and a selection there selects the text; one shared selection.
  **Built 2026-09-28 (bugs lane, #5155), the page's half:** the page posts `lineFocused` once per
  change of the caret's line, and `window.fichero.showLines(ids)` draws the app's selection over
  those lines as a CSS Custom Highlight -- no element wraps a line, the caret does not move
  (`fichero-server/tests/unit/api/test_reader_selection.py::test_focus_is_posted_once_per_line_change`,
  `::test_the_apps_selection_names_exactly_those_lines_text`). **Still PARTIAL:** the app's half
  (archive, f5f580761) and a run from the screen; the word-level selection is not built.
  Built since (the app's half, #5155): a line the Reader names becomes the Source view's selection
  and the Inspector's, on an image page and on a PDF page
  (`fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`,
  `testALineNamedByTheReaderIsTheSourceViewsSelectionAndTheInspectors`,
  `testAPDFPagesSelectionIsTheOneSelectionTheInspectorAndReaderShare`).
- `source.textedit.a-run-of-keys-is-one-action` — **[PARTIAL]** (#5001) typing in one line commits as one reading, one
  audit record and one undo step, on leaving the line, a structural key, loss of focus, Save,
  or two seconds' pause; structural edits are their own action at once.
  **Page half built (2026-09-28):** the page sends one `readingEdit` per run: on leaving the line, a
  structural key, blur (#5154), two seconds without a key, and ⌘S or the app's Save
  (`window.fichero.commitPending()`); a key after a commit starts a new run based on the reading the
  commit made (`lineCommitted.representationId`); words typed while the page is re-read are kept
  on their line and sent with their run (`fichero-server/tests/unit/api/test_reader_runs_and_empty_lines.py::test_a_pause_of_two_seconds_ends_the_run_and_the_next_key_starts_another`,
  `::test_the_next_run_is_based_on_the_reading_the_last_one_made`,
  `::test_words_being_typed_survive_the_page_being_re_read`). **App half built:** one `readingEdit` is
  ONE `representation.create`, one audit row and one ⌘Z step, and the page is told the reading it made
  (`ImportedPageDrawsItsBoxesTests.testARunOfTypingIsOneReadingOneAuditOneUndo`, over the recorded Syriac
  page); the engine half is `representation.create` itself. **The joint (2026-09-28):** the served page's OWN script, run in node on the imported Syriac page, posts through its own `notify` (`test_imported_page_draws_its_boxes.py::test_the_served_page_s_own_messages_are_recorded_for_the_app_s_bridge`, regenerated every run, failing on drift), and those exact bodies go through the bridge's own parse and `ReaderTextEditRunner` -- what `applyTextEdit` runs -- to the requests the engine takes (`ImportedPageDrawsItsBoxesTests.testTheServedPagesOwnMessagesBecomeTheRequestsTheEngineTakes`).
- `source.textedit.stale-keeps-your-words` — **[PARTIAL]** (#5001) an edit against a version that has moved on is refused
  and the typed words are kept and offered: keep mine, take theirs, compare; out of reach of
  the engine the text is read-only. **The token (decided 2026-09-28 by the lead as a default; the
  maintainer may revisit):** a write carries `expected_counting_id`, the id of the reading that
  counted when the person began typing. `representation.create` compares it with what counts now
  (`counting_by_kind`); if another reading counts, it answers 409 `{"reason": "stale",
  "counting_representation_id", "counting_text", ...}` and writes nothing. Keep Mine is the same
  words sent again against the reading that counts now. A write without the field behaves as before:
  two corrections of one reading, neither aware of the other, both land as candidates. MCP, the
  command line and imports send no token. **Built: the engine** (`test_stale_keeps_your_words.py`,
  3 tests on the imported Syriac page: a stale write writes nothing and names what counts; Keep Mine
  against the new basis lands and counts; no token behaves as today; a token without a segment is
  refused), plus `test_textedit_engine_primitives.py::TestWithoutTheTokenTwoCorrectionsBothLand`.
  **Built: the page** (2026-09-28): on `lineCommitted({ok:false, stale:true, mine, theirs})` the line
  keeps the person's words, marked (`::highlight(fichero-stale-lines)`), with Keep Mine (the same
  words re-sent with `basedOn` = theirs, which lands), Take Theirs (the library's line, re-read) and
  Compare (theirs struck against mine, word by word); a stale line's commits are HELD, never re-sent
  (no loop), and its words survive any re-read of the page until the person chooses
  (`fichero-server/tests/unit/api/test_reader_stale_keeps_your_words.py::test_keep_mine_sends_the_same_words_against_what_counts_now_and_it_lands`,
  `::test_a_stale_line_is_held_never_re_sent`, `::test_a_re_read_keeps_the_stale_words_on_their_line`,
  `::test_compare_shows_theirs_struck_against_mine_and_the_bar_offers_three_choices`).
  **Built: the app** sends `basedOn` as the token (`ReaderTextEdit.newReading`); a 409 is answered to
  the page as `lineCommitted({ok:false, stale:true, mine, theirs:{representationId, text}})`, with what
  counts re-read from the engine and no page refresh over the typed words (`ReaderTextEdit.staleAnswer`;
  `ImportedPageDrawsItsBoxesTests.testATypedLineAgainstAReadingThatNoLongerCountsKeepsTheWordsAndNamesWhatCounts`,
  recorded Syriac readings: token sent, 409 answered with the words kept and `rep-0002` named, Keep Mine
  re-sent against it). A line whose text came from its words sends no `basedOn`, so no check.
  **The joint (2026-09-28):** the served page's OWN script, run in node on the imported Syriac page, posts through its own `notify` (`test_imported_page_draws_its_boxes.py::test_the_served_page_s_own_messages_are_recorded_for_the_app_s_bridge`, regenerated every run, failing on drift), and those exact bodies go through the bridge's own parse and `ReaderTextEditRunner` -- what `applyTextEdit` runs -- to the requests the engine takes (`ImportedPageDrawsItsBoxesTests.testTheServedPagesOwnMessagesBecomeTheRequestsTheEngineTakes`): Keep Mine's own message is `representation.create` against what counts now.
  **Out of reach, built 2026-09-28 (both halves):** a typed line that cannot reach the engine (the transport
  fails; an HTTP refusal is not "out of reach") is answered `lineCommitted({ok:false, unreachable:true,
  reason})` and the page is told `engineState({reachable:false, reason})`: it holds every edit and goes
  read-only. The engine's health is asked every few seconds; when it answers, the page is told
  `engineState({reachable:true})` and posts its held edits as ordinary `readingEdit`s, checked against what
  counts as always (a line changed meanwhile comes back stale). Page half: bugs2 fce4a9241
  (`test_reader_out_of_reach_is_read_only.py::test_out_of_reach_the_page_holds_every_edit_and_posts_nothing`,
  `::test_back_in_reach_every_held_edit_is_sent_again_with_its_version_check`,
  `::test_a_held_edit_whose_line_moved_on_meanwhile_comes_back_stale`,
  `::test_through_the_page_s_own_bridge_nothing_is_posted_out_of_reach_and_the_resend_is_the_same_body`, including on the joint's harness: nothing reaches the bridge
  while out of reach, and the resend is byte-identical). App half: the page's own typing message through the
  real generated client with the transport failing, and the return probe
  (`ImportedPageDrawsItsBoxesTests.testATypedLineThatCannotReachTheEngineIsHeldNotLost`).
- `source.textedit.a-line-per-line` — **[PARTIAL]** (#5208) the Reader shows one line per manuscript line,
  each in its direction; a region's lines never flow together as a paragraph (Daniel, 2026-09-28: a
  diplomatic reading keeps the manuscript's lines). In a `ttb` page each line is its own column.
  **Built 2026-09-28, the page's half:** each separator between two consecutive lines of the line map
  is wrapped as a `.line-break`, and the page's CSS draws a line break after it. The break is never a
  character, so the text nodes are the page text to the character and no caret, claim or search offset
  moves. The three highlighters (claim, span, search) looked for their text in ONE text node; they now
  find it across nodes, one mark per node it touches (`excerptPieces`, `offsetPieces`, `wrapPieces`),
  so a claim across a line boundary is still lit whole.
  Pinned by `test_reader_directions.py::test_each_manuscript_line_is_its_own_line_and_the_text_is_unchanged`
  (the recorded Syriac page) and
  `test_reader_line_map.py::test_a_claim_across_two_lines_still_has_one_text_to_paint`.
  **Still PARTIAL:** a look in the app. The caret's movement across a break in WebKit is unverified, as
  is typing with the caret at a line's end.
- `source.textedit.every-direction` — **[PARTIAL]** (#5001) each block is laid out and edited in its own direction;
  line starts, joins and cuts follow reading order and the baseline; a direction the platform
  cannot lay out is labelled, never reordered.
  **Built 2026-09-28 (bugs lane, #5147 Reader half, #5171, #5172):** each Reader page is laid out
  in its direction -- `rtl` as `dir="rtl"`, `ttb` as `writing-mode: vertical-rl`, a run in the other
  horizontal direction as a `<span dir>` isolate -- resolved at render so a setting shows at once
  (`fichero-server/tests/unit/api/test_reader_directions.py::test_an_rtl_page_is_laid_out_right_to_left`,
  `::test_a_latin_line_on_a_syriac_page_is_its_own_isolate`,
  `::test_a_page_of_columns_is_laid_out_in_columns`,
  `::test_a_direction_set_on_the_page_reaches_the_reader_at_once`); a line with no letters takes its
  block's direction, else its page's, and says so
  (`fichero-server/tests/unit/api/test_a_line_without_letters_takes_its_pages_direction.py`); the Inspector's
  resolved direction reads the same line shapes, so a column page is `ttb` in both, never "ltr from
  the script" beside a vertical Reader (#5202:
  `fichero-server/tests/unit/api/test_vertical_pages_read_top_to_bottom.py::test_the_inspector_and_the_reader_agree_on_the_real_page`); a Return cut follows the
  direction (`return-splits-the-line`). **The app re-reads the Reader's page** when a direction is set
  from the Segment menu or the Inspector, and on that set's ⌘Z and ⇧⌘Z -- once per change, only a page
  the Reader shows, never a poll: every `SegmentEditRunner` change posts `didChange`, and the Reader's
  `SegmentChangeObserver` patches that page in place
  (`ImportedPageDrawsItsBoxesTests.testADirectionSetItsUndoAndItsRedoEachReloadTheReadersPageOnce`,
  Syriac). A direction stated on a source comes from the Library's right-click or the Inspector (89bde37b4).
  Matrix on real corpus files: the acceptance run of 2026-09-27, 11 of 13 cases passed
  (`source.dir.reader-lays-out` in `languages-scripts-signs.md`). **Still PARTIAL:** columns that advance
  left to right (Mongolian) cannot be said yet (#5173; ruled 2026-10-04 to be `ttb-lr`, see
  `languages-scripts-signs.md` `source.dir.ttb-lr`); "a direction the platform cannot lay out is
  labelled" is not built; not run on the screen.
  **Was 2026-12-06 (#7232):** the Reader's re-read no longer comes from a `didChange` post and `SegmentChangeObserver`: the engine's change event reaches `SegmentStore` and the Reader patches that page when the store's revision for it moves (`DocumentKGWebPaneCoordinatorMacOS.followSegmentStore`; `ImportedPageDrawsItsBoxesTests.testADirectionSetItsUndoAndItsRedoLeaveTheReReadToTheStore`).
- Bundled fonts (a letter the system fonts lack is drawn by a bundled open font before it becomes ⍰
  or ▦): see `source.fonts.bundled` in `languages-scripts-signs.md`, which owns fonts; the choice of
  a font for a script is `source.fonts.per-script` there (#5210). This line was the behaviour
  `source.text.bundled-fonts` until 2026-11-30; it defined the same thing a second time, and its
  engine detail and its test are now on the owner's line.
- `source.textedit.no-second-path` — **[PARTIAL]** (#5001) every change made from the text is one of the existing
  segment, reading and reading-order actions; the text surface defines none of its own. Built: every Reader edit that exists is an existing action (`representation.create`, `representation.create_many`, `segment.split`, `segment.merge`; a line move is `reading_order.place`) in `fichero/fichero/Views/Reader/Knowledge/ReaderTextEditRunner.swift`. Tests: `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift::testTheServedPagesOwnMessagesBecomeTheRequestsTheEngineTakes`. Not built: the rest of the surface (pasting whole lines), and no check that fails when the text surface gains an action of its own.
- `source.segments-pane.exists` — **[PARTIAL]** (#4942; approved 2026-09-27) a Segments pane kind lists the segments
  of the page (or source) in scope beside the Preview, never inside it, as rows of kind, reading and
  place in the order; a row opens to its children, with a path back up.
  *Correction* (read on disk 2026-11-28; the tag said not built): the pane exists, `fichero/fichero/Views/Segments/SegmentsPaneView.swift`, with rows that open to their children and a path back up. *Tests:* `fichero/Tests/Unit/general/Models/SegmentsPaneTests.swift`, `fichero/Tests/Unit/general/Views/SegmentsPaneHostingTests.swift`. Not checked on screen in this review.
- `source.segments-pane.selection-shared` — **[OK]** (#4942) picking rows in the Segments pane makes them the
  focused Source view's selection on that page, the same selection the Order list and the Reader
  write, so the boxes light up and the Inspector follows.
  *Correction* (read on disk 2026-11-28): a row picked in the pane goes into the window's shared selection (`InspectorPath.select` into `sharedRegionSelection`, `fichero/fichero/Views/Segments/SegmentsPaneView.swift`). No test of this line by name was found; tagged in part for that reason. Built: a row picked in the pane is written to the window's shared selection (`fichero/fichero/Views/Segments/SegmentsPaneView.swift`, `InspectorPath.select`). Tests: `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift::testTheSegmentsPaneListsOpensReordersAndSelectsTheImportedPagesSegments` and `fichero/Tests/Unit/general/Models/ListPicksReachTheSelectionTests.swift`.
- `source.segments-pane.reorders` — **[PARTIAL]** (#4942; Q5) the Segments pane reorders by drag-and-drop and by
  ⌥⌘↑ / ⌥⌘↓ / ⌥⌘⇞ / ⌥⌘⇟ through the same reading-order store and verbs as the Inspector's Order list,
  each change undoable with ⌘Z.
  *Correction* (read on disk 2026-11-28): the pane's list is `ReadingOrderList`, which reorders by drag and by the keys. *Tests:* `fichero/Tests/Unit/general/Models/OrderDropDecisionTests.swift`. The drag is not tested against a real drop.
- `source.segments-pane.views` — **[PARTIAL]** (#4942) the Segments pane shows its segments as a list, a strip or a
  grid of their pictures with their readings.
  *Correction* (read on disk 2026-11-28): List, Strip and Grid exist (`SegmentsPane.Lens`, `fichero/fichero/Views/Segments/SegmentsPictureGrid.swift`). *Tests:* `fichero/Tests/Unit/general/Models/SegmentsPaneTests.swift`. The lens is not saved; what each row shows is `segment-metadata.md`.
- `source.segments-pane.gathers` — **[PARTIAL]** (#4942) the Segments pane shows a gathered set that is not one
  page's: every segment in one hand, every instance of a sign, marks of one character.
  *Correction* (read on disk 2026-11-28): a gathered set is drawn by `fichero/fichero/Views/Segments/SegmentsGatheredList.swift`. *Tests:* `fichero/Tests/Unit/general/Models/SegmentsGatherTests.swift`. Which gathers exist beyond the proposed matches was not traced.
- `source.segments-pane.same-actions` — **[PARTIAL]** (#4942) every change the Segments pane makes is an existing
  audited action (the same the Source view's editor and the Order list make); it defines none of its own. Built: the pane's changes are existing audited actions: a move is `reading_order.place` through the Order list's store, a corrected line is `representation.create` (`fichero/fichero/Views/Segments/CorrectThisLine.swift`), and its menu is the shared `fichero/fichero/Views/Components/SegmentVerbMenu.swift`. Tests: `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift::testTheSegmentsPaneListsOpensReordersAndSelectsTheImportedPagesSegments` pins the move and its undo only. Not built: a check over every change the pane makes.
- `source.segments-pane.follows-the-working-pass` — **[PARTIAL]** (#5465, #5467) the Segments pane lists the
  segments of the page's working pass only, the pass the engine names, and follows it. When a run's result
  becomes the working pass while the page is open, the list re-reads that page's orders, without reopening
  the page and without touching any other page. Built 2026-10-05: `SegmentStore.workingSegments` is the one
  pass-filtered read, and `ReadingOrderStore.loadFollowing` re-reads when the working pass changes. Pinned
  through the real pane in the library window's tree by `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`
  (`testPreviewTheSegmentsListAndTheReaderNameTheSamePassOnAPageWithTwoPasses`,
  `testAPassChangeEventMovesThatPagesSegmentsListToTheNewWorkingPassInPlace`). PARTIAL until seen on
  screen: a Detect Segments run finishing on an open page.
- `source.editor.library-lists-segments` — **[PARTIAL]** (#4941) the Library can list segments as rows, so
  project-wide questions about segments are ordinary Library searches.
  **Genuinely absent on BOTH sides, and the engine side blocks the app side** (read on disk
  2026-09-27).
  *The app's axis exists and was designed for exactly this*: `LibraryContentKind` is
  `documents | claims | entities`, and its own comment says "the north-star is that a claim and an
  entity are NODES that flow through the same library views and the same sidebar as a document".
  Adding `.segments` is the shape the file already anticipates — one case, plus the table's rows
  and a data source.
  *The engine has no read to back it.* Every segments route is per-document or per-segment:
  `GET /api/segments/document/{doc_id}`, `/{segment_id}`, `/{segment_id}/versions`,
  `/{segment_id}/reference`. There is **no scoped listing** (a folder's, a project's) and segments
  are not in the search index, so "project-wide questions about segments are ordinary Library
  searches" has nothing to ask. A Library that listed segments by fetching each document's
  segments in turn would be the N+1 the one-store seam was built to avoid.
  So the buildable order is: a scoped, paged segment read on the engine, then the search leg, then
  the `LibraryContentKind` case. Naming it rather than starting at the app end, because starting at
  the app end is what produces a view that fetches per document.
  **The first step is built (2026-09-27): `GET /api/segments`.** A bounded page across a scope —
  either explicit `document_ids` or a `parent_id` whose descendants are walked — with `kind`,
  `pass_id` and `include_furniture` filters, answering `{items, count, total, document_ids}`.
  Pinned by `test_scoped_segment_listing.py` (11 tests). The parts worth knowing:
  * `Database.segments_page` does the WHERE, COUNT, ORDER, LIMIT and OFFSET in DuckDB, in the
    persistence layer — the architecture rule that raw SQL lives behind a typed method — so a
    project-wide list never hydrates a folder's rows to answer one page.
  * the order is `document_id, bbox_y, bbox_x, id` — down and ACROSS each page, then the id as a
    total tie-break. Stable, so a page break cannot show one row twice while never showing
    another (`created_at` cannot do that: rows written in one transaction share a timestamp), and
    it is the same order `_segment_order_key` uses, so a scoped list reads the way the page reads.
    **Not `box_index`**, which is not a column at all: a real row's engine index lives in
    `metadata["box_index"]` and is only meaningful within one pass.
  * `limit` is capped at 1000 in the signature (`source.store.bounded-reads`), and `document_ids`
    comes back so a caller can tell "these 40 documents have no segments" from "that folder has no
    documents" — both of which otherwise arrive as no rows.
  * REAL rows only. The per-document route also serves unconverted artifacts' boxes
    (`source.seam.read-either-store`), and that resolution reads one artifact's block per
    artifact; doing it across a scope would hydrate every geometry blob in the folder, which is
    the cost this endpoint exists to avoid. The route's docstring says so rather than appearing to
    list everything.
  Still `[GAP]`: the search leg and the Library's own `.segments` case are owed.
  *Correction* (read on disk 2026-11-28): this line's own note says the engine step is built and pinned (`fichero-server/tests/unit/api/test_scoped_segment_listing.py`); the Library's rows are not. Built in part, so the tag is in part.
- `source.editor.one-overlay` — **[PARTIAL]** (#4941) one component draws and edits segments in the Source view; no
  second overlay renderer exists in the app.
  **One SOURCE of geometry as of 2026-09-27, and two RENDERERS — which the behaviour as written
  forbids and the platform requires.** Both surfaces now take their boxes from
  `SegmentDisplay` (`source.app.overlays-draw-from-the-seam`), so there is one decision about
  what to draw. But the drawing itself is `OCRGeometryOverlay`'s SwiftUI `Canvas` on an image and
  `PDFAnnotation` squares on a PDF page, and the reason is recorded where the second one lives:
  "AppKit's `PDFView` has no coordinate space a SwiftUI overlay can lay out in". A third renderer
  does not exist — the Inspector's regions panel lists rows and draws nothing.
  So the sentence as written **cannot be satisfied while the app uses `PDFView`**, and leaving it
  is leaving a behaviour that can never go `[OK]`. **Proposed wording, awaiting the maintainer**
  (with #5114 and #5115, which are the same kind of question):
  > `source.editor.one-overlay` — one component decides WHAT to draw and edit for segments, and
  > each surface kind has exactly one renderer of it: the SwiftUI `Canvas` for images, `PDFKit`
  > annotations for PDF pages. No second decider, and no second renderer per surface kind.
  That is true today and it keeps what the original sentence was protecting — a page cannot be
  drawn from two different ideas of what its segments are — while admitting the one thing the
  platform imposes. The word doing the work is DECIDER: two renderers are a fact about coordinate
  spaces; two deciders would be the defect.
  If the maintainer would rather keep the sentence as written, the honest consequence is that the
  behaviour is `[BROKEN]` rather than `[PARTIAL]`, and the work it implies is replacing `PDFView`
  with a SwiftUI page renderer — which is a much larger decision than this spec carries.
- `source.editor.shapes-in-source-view` — **[PARTIAL]** (#4941; ruled on #5115) a segment's shape
  is edited in the Source view and its readings are typed in the Reader. The Inspector may offer the
  same audited verbs as the Source view on what it lists, **never a second implementation**.
  **Ruled 2026-09-27 (#5115):** the Inspector's Combine stays, because a panel that holds other
  things keeps its verb there. The earlier sentence ("the Inspector shows and does not edit") was
  too strong. What the ruling forbids is a second implementation. As of this change both surfaces
  call the same service verb (`ArtifactService.combineRegions`) and register ⌘Z through the same
  `RegionEditResult.registerUndo`. **One duplicate remains, named so it is not mistaken for
  compliance:** the Inspector checks `selection.artifactId == artifactId` itself instead of
  sharing the Source view's check. *Readings typed in the Reader* has no surface yet
  (`source.textedit.*`, #5001), and that is why this stays PARTIAL.
  Built since (#5152, a box on an imported page): a line clicked on an imported page is selected and
  shown by the Inspector, and Join on two imported lines sends `segment.merge` with its undo
  (`fichero/fichero/Models/SegmentEdit.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`,
  `testALineClickedOnTheImportedPageIsTheLineTheInspectorShows`,
  `testJoiningTwoImportedLinesSendsSegmentMergeAndUndoInvertsIt`). Built: readings are typed in the Reader's Lines tab, each line's picture above its editable reading (`fichero/fichero/Views/Reader/Page/Lines/ReaderLinesView.swift`; `fichero/Tests/Unit/general/Views/Reader/ReaderLinesTests.swift::anEditSavesThroughTheInspectorsSaveAsAPersonsReading`), so the sentence that this has no surface yet no longer holds; the Inspector's own artifact check was not re-read.
- `source.editor.thin-by-default` — **[PARTIAL]** (#5207) **How an unselected segment looks.** On a
  dense page, filled boxes overlapped into stacked bands (Daniel, the clm13027 MUFI page).

  By default a segment draws:
  - a THIN outline, one screen point wide (two with Increase Contrast);
  - its baseline, when it has one.

  The fill appears only on hover or selection. A segment with no reading keeps its dashed hollow outline
  (`deleting-words-keeps-ink`), and an uncertain one keeps its dashed stroke. Regions stay distinct from
  lines by colour (`regions-in-colours`), not by fill.
  **Built 2026-09-28 (d046a7a73), image pages:** no fill at rest, and hover now washes
  (`DocumentOverlayView`). **Still PARTIAL:** the PDF page's boxes, and the maintainer's look on the
  clm13027 page.
- `source.editor.regions-under-lines` — **[PARTIAL]** (→ #5284, ruled 2026-10-01; the look on screen pending) **A page with regions and
  lines draws both**, the regions lighter. The preview used to draw only the finest level a page had
  (words, else lines, else everything), a rule from before regions and lines were segments of one
  page, so a page's regions vanished the moment it had lines. Now: words when the page has words (as
  before); otherwise its lines AND its regions, each region's outline at a lighter strength than its
  lines, so the structure reads without competing with the lines. A click inside a line still picks
  the line (the smallest box wins); a click in a region outside every line picks the region.
  Built in `OCRGeometry.displayIndexedBoxes` (words, else every box) and
  `DocumentOverlay.strength(ofKind:linesShown:)` (a region under lines at 0.4, read by the image
  overlay and the SwiftUI canvas alike). Pinned by `fichero/Tests/Unit/general/Models/RegionsUnderLinesTests.swift`
  and the real-window `ImportedPageDrawsItsBoxesTests.testTheRealPreviewInTheLibraryWindowsTreeDrawsTheImportedPagesRegionsAndLines`
  (the Syriac page's 4 regions and 12 lines, drawn and in the accessibility tree). Was superseded in part by the hierarchy ruling (#5426): `DocumentOverlay.strength(ofKind:linesShown:)` is gone and every level is drawn at once (`fichero/fichero/Models/OCRGeometry.swift`, `displayIndexedBoxes`), so words no longer take over and a region is no longer the lighter one: a line is drawn lighter than its region (`fichero/fichero/Models/SegmentHierarchy.swift`, `strokeOpacity`). Tests: `fichero/Tests/Unit/general/Models/RegionsUnderLinesTests.swift` now pins that a page draws its regions and lines together and that the line is the lighter; the text here still says the regions are lighter.
- `source.editor.regions-in-colours` — **[PARTIAL]** (#5200) **Regions in distinct colours.**

  **The palette:** every region is drawn in a colour from a fixed palette of SYSTEM colours (blue,
  orange, green, purple, pink, teal, indigo, brown, mint, cyan, red, yellow). The palette follows
  `SelectionStyle`'s rule that no RGB appears in the drawing code, so each colour adapts to Light Mode,
  Dark Mode and Increase Contrast by itself.

  **Which colour:** ruled 2026-10-04, in "Box colour and the segment hierarchy" at the end of
  these behaviours (`source.editor.colour.*`). The earlier rules, a hue keyed
  by a hash of the region's id and lines alternating two tints, are replaced by it. Colour by TYPE
  (main text, marginalia, running head) is not the default: the ruling makes colour mean the region.

  **A colour of its own:** the Inspector offers a Colour setting on a region, one of the palette's names.
  It is stored on the segment by `segment.update`, audited, with ⌘Z. The stored value is the palette
  NAME, never RGB, so it still adapts to the appearance and an export can map it. A set colour
  replaces the region's ordered hue for that region and its children.

  Selection and hover keep the system's selection look (`SelectionStyle`), never a region's colour
  (ruled 2026-08-31: "on the page, selection is selection").

  **Built 2026-09-28 (d046a7a73), image pages:**
  - the palette (`SelectionStyle.regionPalette`);
  - children taking their region's colour (`RegionColours.tones`).

  Pinned by `RegionColoursTests`. **Still PARTIAL:**
  - the Inspector's Colour setting, which needs a `colour` field on `segment.update` (engine);
  - the ruled colour rule below is built (2026-10-04: the hash key and the two-tint alternation are
    gone), not yet seen in the app; see `source.editor.colour.*`.

- `source.editor.selection-like-preview` — **[PARTIAL]** (#5215) **Selection as Preview.app draws it.**

  A selected segment draws an accent-coloured dashed marquee around its box. In Edit Segments it gets
  eight handles, at the corners and the edge midpoints:
  - dragging a handle RESIZES the box from that edge or corner;
  - dragging inside the marquee MOVES it.

  A polygon keeps its point and side handles (`reshape`) AND gets the eight-handle frame around them, and
  dragging the frame scales every point. Unselected segments stay thin (`thin-by-default`).

  Each gesture is ONE `segment.update` carrying the version read, with ⌘Z by its audit id. A resize or
  move sends all the anchor's shapes (the rule in `reshape`), scaled or shifted together.

  **Built 2026-09-28, image pages:**
  - in Edit Segments the selection is a dashed accent marquee with eight handles, and a shape gets the
    frame's handles too;
  - a handle's drag resizes (`BoxResize`), live, and its release is ONE move to the new box through the
    existing move path (`SegmentEdit.move`, `segment.update` with its version and ⌘Z);
  - that move now carries every point from the old box to the new (`SegmentEdit.mapped`), shifted when
    only the place changes and scaled when the size does, so a polygon scales with its frame;
  - drag-inside-to-move was already built.

  Pinned by `BoxResizeTests`. **Still PARTIAL:** the PDF page, and a run on screen.

- `source.editor.labels-in-their-direction` — **[PARTIAL]** (#5199) a label drawn for a segment -- the hover
  label on the image, the Segments pane's rows and strip and grid captions -- is laid out in the segment's
  RESOLVED direction, the engine's cascade as the page text serves it per block, never guessed from its
  characters. `ttb` is a column beside the line; `rtl` runs right to left; every label is a Unicode
  isolate, so a mixed line resolves on its own and never reorders its neighbours.
  **Built 2026-09-28:** the page's line directions load with its segments (`SegmentStore`, from
  `GET /api/segments/document/{id}/text`). A word takes its line's direction. The hover label stacks a
  column's graphemes beside it. Rows and captions isolate the words in the line's direction; they stay one
  row, so a vertical line's caption is an isolate as written. Pinned on the engine's recorded answers for
  the real Chinese-vertical and Syriac pages (`SegmentLabelTests`, recorded by
  `test_reader_directions.py::test_the_page_text_s_directions_are_recorded_for_the_app_s_labels`).
  **Still PARTIAL:**
  - the text fitted into boxes on the image: the Mac image page's `InlineWords` now follows the line's
    direction (`inline-text-in-its-direction`, #5411); the SwiftUI layer's `InlineWordText` (the PDF page
    and iOS) still does not;
  - Mongolian, whose rotated letters want the text turned, not stacked;
  - the Inspector's own direction for Han, which waits on the resolve route measuring the page's lines
    (#5202, engine).
- `source.editor.inline-text-in-its-direction` — **[PARTIAL]** (#5411) with Show Text Inline on, each
  line's reading is set INSIDE its own box in the line's resolved direction -- the same direction the hover
  label and the text preview use (`SegmentStore`'s line directions from the page text,
  `labels-in-their-direction`), never a second guess from the characters. A `ttb` line is a column of
  upright graphemes read top to bottom, centred in its box; the columns read right to left because each
  sits in its own box. An `rtl` line is set from the box's right edge. Found on the chinese-vertical page,
  where every column's reading was one horizontal string.
  **Built 2026-10-04, Mac image page** (`InlineWords.layout`, the direction carried on
  `DocumentOverlay.Box`). Pinned by `PreviewVerticalPageTests`. **Still PARTIAL:** the maintainer's look on
  the chinese-vertical page; the PDF page and iOS (`InlineWordText`).
- `source.editor.inline-text-fits-its-box` — **[PARTIAL]** (#5411) an inline reading is scaled to fit its
  box in BOTH axes -- the box's height and width -- and never runs past it, at every zoom. A region under
  lines sets no text of its own: its words are its lines', and its reading (every line joined) was being
  drawn at the region's size, a page-tall list that overflowed the page at 21% and 47% zoom (a regression
  from `regions-under-lines`). A region on a page without lines still sets its reading.
  **Built 2026-10-04, Mac image page** (`InlineWords.fittedSize` fits both axes;
  `DocumentOverlay.setsTextInline`). Pinned by `PreviewVerticalPageTests`. **Still PARTIAL:** the look on
  screen.
- `source.editor.hover-picks-the-line` — **[PARTIAL]** (#5411) resting the pointer on a line highlights
  THAT line (the hover wash and outline of `thin-by-default`), and the hover label names it: the smallest
  box under the pointer wins, as a click does. The SwiftUI hover label took the FIRST box containing the
  pointer, which on a page with regions and lines is the region around every line.
  **Built 2026-10-04:** one rule, `DocumentOverlay.smallestContaining`, used by the drawn hover
  (`DocumentOverlayView`) and the hover label (`OCRGeometryOverlay`); the drawn hover's tracking area is
  installed when the view joins its window, not only on the first geometry change. Pinned by
  `PreviewVerticalPageTests`. **Still PARTIAL:** not reproduced on screen by the builder of this slice --
  whether the overlay's tracking area was the whole of the missing hover needs the maintainer's look.
- `source.editor.selection-shared` — **[PARTIAL]** (#4941) selecting a segment in the Source view, Reader or Inspector
  selects it in the others.
  **Two of the three pairs exist, by two different mechanisms** (read on disk 2026-09-27), and
  the mechanisms are the finding rather than the coverage.
  *Source view ↔ Inspector*: one shared object, `RegionSelection.shared` — written and read by
  both, plus `FocusedRegionSelection.shared` for region NODES, whose own comment explains the
  shape: a process-wide instance rather than environment plumbing, because writer and reader live
  in different view subtrees.
  *Reader → Source view*: a notification, `.readerTextSelection`, carrying character offsets; the
  preview turns them into the word boxes whose spans intersect. Not a segment selection — a text
  range that resolves to boxes.
  *Source view → Reader*: the seam accepts a passage landing and `PageContentPane+SourceHighlight`
  names "a linked region" as one source of it, but **no region-selection code posts one**: the
  only posters are the reader's own text selections. So clicking a box does not move the reader.
  **What this means for the editor.** A segment selection shared three ways cannot be built on
  either mechanism as it stands: `RegionSelection` holds INDICES into one artifact's box list — a
  position used as an identity, the defect this slice has now met three times — and the reader's
  link is character offsets. The editor needs a selection of segment IDS, which is a fourth thing.
  **Built 2026-09-27 as `SegmentSelection`** (`Models/SegmentSelection.swift`, 11 tests,
  `SegmentSelectionTests`): ids in pick order, the document they belong to, the pass they were read
  from, and the VERSION each had when it was selected — which is what lets a verb send
  `expected_version` without re-reading and lets the engine refuse a stale edit instead of
  overwriting somebody's work.
  The rules it enforces, each because a verb depends on it: a selection **never spans documents**
  and a refused cross-document add says so by returning false (a shift-click that appears to do
  nothing is a bug report; one that silently moved the selection to another page is worse);
  emptying it **clears the document and pass**, or a verb's "is this the page on screen?" check
  would pass on an empty selection; `prune(toLive:)` drops ids a change event removed and
  **reports them**, because keeping them sends the engine ids it refuses one at a time while
  dropping them silently makes a Delete act on fewer lines than are highlighted; and
  `expectedVersions` is **all or nothing**, since `segment.delete` takes a version per id and a
  partial map would delete what it knows and refuse the rest — half a Delete, worse than none.
  Not yet wired to a view, and that is the next step rather than a claim: what remains for this
  behaviour is the three surfaces writing to it.
  Built since, by another route (#5155): the surfaces share the window's `RegionSelection`
  (`WindowState.sharedRegionSelection`, `fichero/fichero/Models/WindowState.swift`), resolved to
  segment ids by the one function `InspectorPath.selectedSegmentIds` and written by
  `InspectorPath.select` (`fichero/fichero/Models/InspectorPath.swift`): the Order list, the
  Segments pane and the Reader's caret line each select the segment in the Source view and the
  Inspector. Tests: `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`
  (`testALineNamedByTheReaderIsTheSourceViewsSelectionAndTheInspectors`,
  `testAPDFPagesSelectionIsTheOneSelectionTheInspectorAndReaderShare`,
  `testTheSegmentsPaneListsOpensReordersAndSelectsTheImportedPagesSegments`). `SegmentSelection`
  still has no view writing to it: its only caller is `SegmentEditCommand`
  (`git grep -n -w SegmentSelection -- fichero/fichero`), which no view calls.
- `source.editor.highlight-on-its-box` — **[PARTIAL]** (#5020; needs an on-screen check at two zooms) a selected segment's highlight is drawn
  on the box that was clicked, in the pane where it was clicked, at that pane's own zoom and scroll.
  **Broken:** the maintainer saw it land below and right of the clicked box, and in the other Preview
  pane too. Diagnosed 2026-09-27 (no fix yet): selection is `RegionSelection.shared`, one app-wide
  object holding box INDICES, and an index means "position in the box list this pane happens to
  hold". Two panes can hold different lists for one artifact (the artifact's order and the segment
  seam's, or a list from before an edit and one from after), so an index picked in one names a
  different box in the other, typically the next in reading order. Every pane draws the one
  selection, so it leaks into panes nobody clicked. Owed: selection per pane, followed by the
  Inspector and the Reader for the focused pane, and named by identity rather than position.
  **Ruled 2026-09-27: each Source-view pane owns its selection; the Inspector and the Reader
  follow the FOCUSED pane.** This applies two standing rulings: panes are not linked unless a
  person connects them (2026-09-19), and "visible surface, always" (2026-08-23), under which a verb
  acts on the selection of the surface you can see and focus decides which. Two Previews of one page
  therefore show only the clicked pane's highlight. Mirroring comes with CONNECTED panes, by then
  naming boxes by identity so it lands on the right box. Per-pane selection is built (the canvas
  owns a `RegionSelection`; `WindowState.focusedRegionSelection` with focus, offer and release
  rules; pinned by `fichero/Tests/Unit/general/Models/RegionSelectionPerPaneTests.swift`). **Selection
  by identity is built too** (`3af7a003c`): each selected box keeps its bbox, text and level beside its
  index, and every reader resolves it in its own list -- a box a list no longer holds is dropped, never
  replaced by the box at its old index (the same test file). Still owed before this is `[OK]`: the
  maintainer's check on screen at two zooms, and the drawing half (`overlay-moves-with-the-image`).
- `source.editor.overlay-moves-with-the-image` — **[PARTIAL]** (#5142; needs an on-screen check) segment overlays move with the image,
  frame for frame, while it is scrolled and zoomed, on a page as dense as the Cherokee Phoenix p. 2.
  **Broken:** they lag, then catch up. Diagnosed 2026-09-27 (no fix yet): the image is transformed by
  AppKit's scroll view in the gesture's own pass; the overlays are SwiftUI views laid out from a
  geometry measured on `boundsDidChange` and handed over through a `Task` hop, so they are always at
  least one hop behind. Each tick then re-maps and re-strokes every box (4,525 on that page). Owed:
  the boxes drawn inside the scroll view's document view, in image coordinates, so one transform
  moves pixels and boxes together and only the visible boxes are drawn (`source.editor.one-overlay`).
  **Built since** (`834b0bd1c0` .. `8e2380a92c`): boxes, saved marks, marquees and inline words are drawn in the
  scroll view's document view through `DocumentBoxMapping`; the coordinate mapping is pinned by
  `fichero/Tests/Unit/general/Views/Preview/DocumentBoxMappingTests.swift` (drawn rect == page rect x
  magnification - clip origin, at every zoom and page shape). Not yet seen on screen on the Cherokee Phoenix p. 2.
- `source.editor.edits-are-actions` — **[PARTIAL]** (#4941) every edit is one audited, reversible engine action; the
  editor updates only the changed segments.
  **Both halves hold for the edit path that exists today** (audited 2026-09-27); what is owed is
  the editor itself, whose own verbs will have to keep them.
  *One audited, reversible action*: a region edit reaches `segment.convert_and_edit`
  (`undoable=True`, `invert=_invert_convert`, domains segment/artifact/document), and the first
  edit CONVERTS and edits in the same step — pinned by
  `TestTheFirstEditConvertsAndEdits.test_one_action_and_one_undo_step`, which asserts exactly one
  audit row for an edit that does two things, and by
  `.test_the_block_is_byte_equal_through_edit_and_undo`, which is the stronger claim: the stored
  block is byte-equal before the edit, after it, and after the undo, so reversing leaves no
  residue in the record the boxes came from.
  *Only the changed segments*: the undo restores the moved row by a NEW VERSION rather than
  erasing one and keeps the conversion
  (`.test_the_geometry_goes_back_and_the_rows_stay`), and on the app side a change event patches
  the rows it names instead of re-reading the page
  (`SegmentStoreTests.testAnEventNamingHeldSegmentsPatchesThoseAndDoesNotReload`). The verbs
  re-render from the response's own fresh geometry rather than re-fetching, which is the same
  rule from the other end.
- `source.editor.redo-works` — **[PARTIAL]** (#4957) after undoing a segment edit, Redo (⇧⌘Z) does it again;
  redo is worked out afresh as the undo of the undo, so it succeeds although the segment's
  version has moved on; it is refused only if something else has changed the segment since.
  Doing, undoing, redoing and undoing again, any number of times, ends where the first undo
  ended, and nothing is left over under a new id. A segment or pass that comes back on redo
  comes back under its own id.
  **The version half is COMMITTED and pinned** (audited 2026-09-27; this entry said "in the
  worktree, not yet committed", which was true when written): redo is worked out afresh so it
  survives the row having bumped twice — `TestSegmentUpdateUndoRedo.test_redo_reapplies_update_without_a_stale_expected_version`
  — do/undo/redo/undo round-trips to where the first undo ended
  (`.test_undo_redo_undo_round_trips`), and a genuinely stale redo is still refused when a third
  writer touched the row in between
  (`.test_redo_still_refused_when_another_writer_bumped_the_version_since`). Before #4957 redo
  replayed the original `expected_version` and always 409'd, because versions only go up.
  (Reviewed twice, 2026-09-20. Still owed under
  #4957: merge, split and carry, and their inverses, take no version number, so a redo is not
  refused when someone else changed a member in between, and undoing a split deletes its parts
  outright even if someone else has worked on one; the parts of a split, the copies of a carry
  and a proposed match get new ids on each redo.) The rule itself, that a step is reversed
  through its own inverse when it has one, belongs to the shared undo route, not to segments;
  the safety set (branch `spec/undo-trash`, not merged) proposes it for every action, and this
  set agrees.
  (Today a redo of a segment edit is refused as stale: the shared undo route replays the
  original request. The editor cannot ship without this.)
  **Built** 2026-11-20 (checked): the "still owed" sentence above is out of date for the version check: `segment.merge` and
  `segment.split` take `expected_versions`, an undo of a split is refused (409) when a part was edited since and
  deletes nothing, an undo of a merge is refused when the kept segment changed since, and a merge naming a stale
  member is refused (`fichero-server/tests/unit/api/test_segment_undo_refuses_after_others_edit.py`). Parts of a
  redone split still get new ids. Not seen in the app.
  *Built note (2026-11-20):* redo of a delete, of a group move (`segment.translate`) and of a simplify does the edit
  again, and undo after the redo ends where the first undo ended; a redo of a group move is refused (409) and moves
  nothing when another writer changed a member since
  (`fichero-server/tests/unit/api/test_segment_redo_of_delete_translate_simplify.py`). Not seen in the app.
  Built (checked 2026-11-30, from the removed build notes' list "Owed after the redo reviews"): undoing a split
  soft-deletes its parts and leaves a forwarding note for each, so no segment row is removed outright any more
  (`_action_unsplit` in `fichero-server/src/fichero_server/api/routes/document/segments.py`). Not yet:
  `segment.uncarry` and `segment.match_withdraw` still remove the carried copies, the carry row and the match row
  outright, so those come back under new ids on a redo.
- `source.editor.system-undo` — **[PARTIAL]** (#4941) ⌘Z and ⇧⌘Z undo and redo editor actions through the action
  pass. (Rule (i) flags `test_artifact_regions_edit.py` as mentioning this id: that file pins the
  ENGINE half added for it — the route now names its audit row — and asserts nothing about ⌘Z,
  which is what keeps the tag `[GAP]`. The mention is the note above, not coverage.)
  **Genuinely absent, and the blocker is one missing value rather than the wiring** (read on disk
  2026-09-27). The engine half is complete: `POST /api/actions/audit/{audit_id}/undo` inverts any
  audited action, and redo is the undo of the undo (pinned in `test_action_undo.py`). The app
  knows how to do its half too — `registerUndo` is used by the sidebar, the library canvas and the
  workflow canvas, so there is a pattern to copy rather than a design to invent.
  What was missing between them was one value: the region-edit route answered an
  `ArtifactResponse` and never said which audit row it wrote, so the app had no `audit_id` to hand
  `⌘Z` — and reading the newest audit row instead would be a race against any other writer, which
  on a shared library is one person undoing another's edit. **Fixed 2026-09-27**:
  `PUT /api/artifacts/{id}/regions` answers `ArtifactRegionsEditResponse`, a SUPERSET of
  `ArtifactResponse` so every existing caller decodes it unchanged, carrying `audit_id`. Pinned by
  `TestTheEditNamesTheActionItWrote.test_the_response_carries_the_audit_id` — which resolves the id
  to its row and checks the action name, rather than only checking a field is present — and
  `.test_it_is_still_the_artifact_response_every_caller_decodes`.
  **The app half is written (2026-09-27), not yet compiled.** `ActionUndo` bridges an audited
  action to the system `UndoManager`, and move, delete and combine in the Source view register it
  with the audit id their own response carries. The one subtlety is `UndoManager`'s bookkeeping: a
  registration made while it is undoing is filed as a REDO, and the engine call is async, so its
  answer — the inverse row's own id, which the redo must invert — arrives after the handler has
  returned. Registering then would file a new undo and leave ⇧⌘Z doing nothing. So the redo is
  registered synchronously inside the handler, holding a box the engine's answer fills; a redo
  pressed before the answer arrives does nothing rather than inverting a guessed row. Pinned by
  `ActionUndoTests` against a REAL `UndoManager` (`ActionUndoTests.redoIsRegisteredDuringTheUndo`,
  `.redoInvertsTheUndosOwnRow`, `.theChainKeepsGoing`).
  **Stays `[PARTIAL]` until it has been compiled and seen working**, and three limits are stated:
  a marquee PROMOTION is one engine action per marquee, so it registers no ⌘Z rather than an
  "Undo Promote" that undoes one region of three. The Inspector's Combine is now wired (#5115,
  ruled) through the same `RegionEditResult.registerUndo` the Source view uses.
  **The redraw after ⌘Z was broken, and an earlier line here said it "rides the change stream".**
  Checked over HTTP against the real engine: the edit emits `segment.converted`, ⌘Z emits
  `segment.updated`, and ⇧⌘Z re-applies the move. The engine half is pinned by
  `fichero-server/tests/unit/api/test_region_edit_undo_redo_over_http.py::test_undo_restores_and_redo_reapplies_by_the_ids_each_step_answers`. The event did reach `SegmentStore`, which
  patched its row. But the image Preview, the PDF page and the Inspector's region list each
  COPY what they draw, and they re-read only on artifact events and their own ids. So the
  page kept drawing the edit that had just been undone. `SegmentStore.revisions` is now a
  per-document generation, bumped by a patch or a forced re-read but not by a first load, and
  it is in all three task keys. Pinned by
  `SegmentStoreTests.testAPatchBumpsThatDocumentsRevisionAndNoOther` and
  `SegmentStoreTests.testAForcedReloadBumpsTheRevisionAndAPatchOfAnUnheldIdDoesNot`. That a view
  actually redraws is still the click-around leg of the test matrix. Built: the app half is in the tree with its tests (`fichero/fichero/Models/ActionUndo.swift`; `fichero/Tests/Unit/general/Models/ActionUndoTests.swift::redoIsRegisteredDuringTheUndo`, `::redoInvertsTheUndosOwnRow`, `::theChainKeepsGoing`), so 'written, not yet compiled' is out of date; the redraw after an undo is still not seen in the running app.
- `source.editor.agent-parity` — **[PARTIAL]** (#4941) every edit the editor can make can be made over MCP and the
  command line through the same actions.
  **The command line: yes, and by construction rather than by design** (audited 2026-09-27).
  `fichero-cli`'s `openapi_surface_generated.py` generates a command for every endpoint in the
  contract, so all 22 segment operations are reachable — `segments_update_put`,
  `segments_split_post`, `segments_merge_post`, `segments_delete_post`,
  `segments_choose_reading_post`, `segments_carry_across_match_post` and the rest. Worth stating
  plainly because it is the same property that made `check_endpoint_usage`'s CLI axis meaningless
  (#5105): the CLI reaches everything whether or not anybody designed a command for it, so this
  half of the behaviour cannot fail and cannot be evidence of anything either.
  **MCP: reads only until 2026-09-27, six write tools now.** `fichero_segment_update`,
  `_split`, `_merge`, `_delete`, `_undelete` and `_choose_reading`, each one call to the route
  that already owns the audited action — no second write path. The refusals travel with them,
  which is the whole design constraint: `update` requires `expected_version` and `delete` a
  version per id, so a row somebody edited since is a 409 the agent must read and act on rather
  than something to paper over by re-fetching the version first. Pinned by
  `test_mcp_server.py::TestSegmentWriteToolsCarryTheRoutesRefusals`, including that the update
  sends only the fields the caller set (blanking a segment's language because somebody moved its
  box is the obvious way to get this wrong) and that a 409 **propagates rather than returning a
  dict that reads like success**.
  `choose_reading` is offered although a machine acting as itself is refused with 403: the tool
  exists so the refusal is REPORTABLE instead of invisible for want of a surface offering it.
  **Still `[PARTIAL]`**, because the behaviour is "every edit the editor can make" and the editor
  is unbuilt: reshape, cut, join-group, set-kind and the rest have no verb yet on any surface, so
  parity is currently a claim about six verbs rather than about an editor. Was: the six hand-written tools and the test class `TestSegmentWriteToolsCarryTheRoutesRefusals` are gone; MCP tools are now generated one per route from the contract (`fichero-mcp/src/fichero_mcp/openapi_tools_generated.py`: `fichero_segments_update`, `_update_many`, `_split`, `_merge`, `_delete`, `_undelete`, `_choose_reading`, `_reparent` and more). Tests: `fichero-mcp/tests/test_mcp_generated.py::test_every_operation_outside_the_exclusions_has_exactly_one_tool`, `::test_a_refused_call_is_a_typed_tool_error_never_an_empty_result`.
- `source.editor.two-switches` — **[PARTIAL]** (#4941, #6674) the editor's view switches are LAYERS (ruled 2026-09-27, Q2):
  the image on or off and the overlays on or off, overlays without the image included, each with
  defaults tied to the workspace. It is no longer a hard count of two. Show Order and Show Links are
  among the overlay layers.
  **Counted on disk 2026-09-27**, eleven stored settings exist in `ZoomableImagePreviewMac`:
  `magnifierEnabled`, `loupeEnabled`, `loupeMagnification`, `loupeSize`, `panelMagnification`,
  `panelHeight`, `magnifierLocked`, `loupeLocked`, `annotationsEnabled`, `regionsEnabled`,
  `inlineTextEnabled`. Of these, `annotationsEnabled` and `regionsEnabled` become overlay layers; the
  loupe and magnifier are viewing aids, not layers. Nothing yet turns the image itself off, and no
  setting carries workspace defaults.
  *Built 2026-11-17 (#6674; owner: "show and hide segments or bounding boxes doesn't work, they're always on or not at all"):* each segment level has its own layer switch in What to Show, the same rule on an image and a PDF page (`SegmentHierarchy.shows`): **Show Regions** draws the region segments (before it filtered only old region annotation marks, so regions were always drawn), **Show Lines** (new, `preview.linesEnabled`) the lines, **Show Word Bounding Boxes** the words and finer (before, on a PDF, it hid every box). Pinned by `fichero/Tests/Unit/general/Views/Preview/PreviewLayerSwitchesTests.swift`. Not seen in the running app. Built: the image has its own switch, Show Image, and a workspace can state what the image and word-box layers start as (`fichero/fichero/Views/Preview/ImageViewer/Layers/ImageLayer.swift`, `ImageLayer` and `PreviewLayerDefaults`; `fichero/Tests/Unit/general/Views/Preview/ImageLayerTests.swift`), so 'nothing yet turns the image off, and no setting carries workspace defaults' is out of date. Not seen in the running app.

  *Source overlay readability:* What to Show also has **Show Baselines** (`preview.baselinesEnabled`) and **Show Selection** (`preview.selectionEnabled`), per pane, on the image overlay (`DocumentOverlay.show(baselines:selection:)`); the PDF page has no overlay struct and so no such switches. A selected segment is drawn as an outline with a very light tint, so the writing under it stays readable (`SelectionStyle` wash and line factor). Strokes do not scale with zoom: an outline or baseline keeps the same width on screen at any zoom, on an image and on a PDF page (`SegmentHierarchy.onScreenWidth`; the PDF boxes are redrawn when the zoom changes). Pinned by `SourceOverlayReadabilityTests.swift`. Not seen in the running app.
- `source.preview.what-to-show-always-there` — **[OK]** (#6010) the **What to show** glyph is on the bar for every page, with or without regions, boxes or annotations: on the placeholder bar of a page still loading, or whose original did not load, it is greyed and its menu says "Nothing to display yet"; it never goes missing. Moved here on 2026-11-30 from the Preview inventory build note, which held its only line. Built in `fichero/fichero/Views/Reader/ReaderToolbar.swift` (`whatToShowHasSwitches`, `whatToShowMenu`). Tests: `fichero/Tests/Unit/general/Views/Preview/LoadingToolbarPresenceTests.swift` (`WhatToShowAlwaysThereTests`: `theGateNeverHidesTheGlyph`, `aPageWithNoRegionsStillHasTheImageSwitch`).
- `source.editor.switches-hide-their-own-layer` — **[PARTIAL]** (#6725; owner 2026-11-18) in the Preview's What to show menu each switch hides only its own layer, at once, and is kept per pane: Show Bounding Box off draws no segment rectangle, plain boxes included (a segment with shapes keeps its polygon or baseline; the switch is pane-only and starts on, and the pre-#6725 stored value is not read); Shade by Reading Order (pane-only) off draws every line at full strength in its region's hue; the other switches keep their rule (`source.editor.two-switches`). *Test:* `OverlaySwitchesTests` (written: Show Bounding Box, Shade by Reading Order; the other switches have no test of their own yet).
- `source.editor.draw-shapes` — **[PARTIAL]** (#4941) box, polygon, point, line and baseline can be drawn.
  **Built 2026-09-28 (image pages, segment passes), in the ONE Shape tool:** its kind menu, shown in Edit
  Segments, picks Box (a drag, as before), Polygon (click points; a click on the first point, a
  double-click or Return closes it; while drawing, the closing edge is shown, the first point is drawn larger in
  the accent colour and a hint reads "Click here, double-click or press Return to close"; Return with fewer than
  the minimum points is ignored, `ZoomableImagePreviewMac.finishShapeDrawingFromKey`, #6481; test for Return: not yet
  written, the function reads the view's window state) or Baseline (click points; a double-click finishes). A finished polygon is
  `segment.create` of a REGION anchored by its outline and the rect it bounds; a finished baseline is a
  LINE whose anchor is the baseline as an open path -- no outline invented -- with that baseline; both on
  the shown pass, naming its picture, ⌘Z by audit id. A drawn line with a flat baseline is drawn and
  clicked by its shapes' bounds (`SegmentShapes.displayBox`). Pinned: the engine takes the app's exact
  creates and the page stays drawable, undo removing them
  (`test_imported_page_draws_its_boxes.py::test_the_shape_tool_s_polygon_and_baseline_become_segments_the_canvas_still_draws`);
  the app closes, refuses too few points and sends those calls
  (`ImportedPageDrawsItsBoxesTests.testTheShapeToolsPolygonAndBaselineCreateSegmentsWithUndo`).
  **Escape abandons a drawing in progress** and does nothing else; the next Escape clears as it always did
  (`WindowState.abandonDrawing`, `ShapeDrawingEscapeTests`). **A drawn line lands in its region:** it is
  created as a line of the region holding MORE THAN HALF of its bounds (the most, then the smallest;
  `SegmentShapes.containingRegion`), so the Inspector's path reads Region › Line; none holds it, it stays
  at page level and the path says only Line -- no guessing. The same create places it in the as-written
  order among that region's lines by its place on the page (#4930: page order, never append): a line
  drawn between two of the region's lines goes between them, one drawn below its last line is its last.
  One ⌘Z removes the line and its entry from the order itself; ⇧⌘Z puts the entry back where it was
  (`test_imported_page_draws_its_boxes.py::test_a_line_drawn_inside_a_region_is_that_region_s_line_in_its_order_and_one_undo_takes_both`,
  Syriac; `ImportedPageDrawsItsBoxesTests.testALineDrawnInsideARegionIsCreatedAsThatRegionsLine`).
  **Not yet:** a point and an open line; pages whose boxes come from an artifact.
  *Built note (#6412):* on a page drawn from an artifact (`DrawTarget`), a polygon on a page whose boxes are not segment rows yet (a `legacy:` pass) goes to the regions route (`artifactService.addRegion`); a line there, or any draw with no pass shown, is refused with a logged reason, never dropped (`DrawTargetTests.swift`).
- `source.editor.reshape` — **[PARTIAL]** (#4941) points can be dragged, added and removed; shapes moved and nudged.
  **Built 2026-09-28 (image pages, segment passes):** the overlay draws a segment AS its shapes -- the
  outline its file drew, an open path, a point, the baseline under the ink -- not its box
  (`SegmentShapes.drawn`, `DocumentOverlayView`/`ShapeDrawing`), with the Mac selection look. In Edit Segments
  the ONE selected segment shows a square handle per point of its outline and baseline and a round one per
  side: drag a point, press a side to add one and drag it, ⌥-click to remove one (never below three for an
  outline, two for a baseline). Each is one `segment.update` -- the polygon with the rect it bounds, or the
  baseline alone -- checked against the version read, ⌘Z by its audit id; an outline rewrite on a segment
  with extra shapes is refused, since the anchor sent would drop them. Pinned: the engine gets every
  Syriac PAGE line's polygon and baseline point for point from the file (lxml) and takes the app's exact
  reshapes and two ⌘Z (`test_imported_page_draws_its_boxes.py::test_an_imported_page_s_polygons_and_baselines_reach_the_app_as_the_file_drew_them_and_reshape_lands`);
  the app draws them and sends those calls (`ImportedPageDrawsItsBoxesTests.testALinesOutlineAndBaselineAreDrawnAsThemselvesAndReshapeSendsTheCheckedUpdate`,
  `…testReshapingALinesOutlineSendsTheCheckedUpdateAndUndoes`, `…testReshapingABaselineSendsItAloneAndTheRefusalsHold`).
  Two successive edits of one segment undo twice (`test_segment_undo_twice.py`; the engine refused the second
  ⌘Z before). **Also built (2026-09-28):** the anchor's extra shapes -- an area, an open path, a point --
  are drawn, get handles and are reshaped the same way (a point moves only: it takes no new points and is
  never removed); every anchor rewrite now sends back ALL the shapes, the changed one changed, so none is
  dropped -- the outline reshape and Move no longer refuse a segment with extra shapes, and Move shifts them
  with the box. **Nudge:** the point last pressed stays selected (its handle filled); the arrow keys move it
  one image pixel, ten with ⇧, each one `segment.update` with ⌘Z, and without a selected point the arrows
  keep paging. Pinned: the engine takes the app's exact path-and-point rewrite and undoes it
  (`test_imported_page_draws_its_boxes.py::test_reshaping_an_anchors_path_and_point_shapes_is_the_app_s_exact_update`);
  the app's handles, limits, pixel nudge and request
  (`ImportedPageDrawsItsBoxesTests.testReshapingAnAnchorsPathAndPointAndNudgingByAPixel`; Move with shapes,
  `SegmentEditTests.moveShiftsExtraShapesToo`). **PDF pages draw shapes too (2026-09-28):** the PDF
  renderer's annotations follow the same shapes -- the outline and any area as closed ink, a path and the
  baseline as open ink (the baseline heavier), a point as a dot, a segment with no reading dashed -- placed
  through the page's crop box and rotation (`PDFShapeAnnotations`, `PDFRegionGeometry.pagePoint`; the
  engine test imports a PAGE file onto the corpus's real PDF page, the e2e draws its lines on that page:
  `test_a_pdf_page_given_a_page_file_s_lines_reaches_the_app_with_their_outlines_and_baselines`,
  `ImportedPageDrawsItsBoxesTests.testAPDFPageDrawsALinesOutlineAndBaselineAsThemselves`). **PDF pages
  reshape too (Mac, 2026-09-28):** Edit Segments now shows on a PDF page's head; a click selects the
  smallest segment under it, its handles are drawn (squares on points, circles on sides), and a drag
  from a handle moves or adds a point, ⌥-click removes one -- read back into the stored display space
  through the page's crop box and rotation (`PDFRegionGeometry.normalizedPoint`, the inverse of the
  drawing's `pagePoint`) and decided by the image's own rule (`ReshapeDrag.press`), so the same
  `SegmentShapes.reshape` is sent, ⌘Z by its audit id
  (`ImportedPageDrawsItsBoxesTests.testReshapingALinesBaselineOnAPDFPageSendsTheImagesUpdateAndUndoes`, the
  recorded Syriac line on the corpus's real PDF page). **A PDF page's selection is the ONE selection
  (#5155's ruling):** a click on a PDF page writes the line into the page's selection in the shown pass's
  scope, as an image does, so the Inspector inspects it; the Reader's caret line (or an Inspector crumb)
  written the other way is the box the PDF page then outlines, or gives handles to in Edit Segments
  (`PDFSegmentEditing.select`/`.selected`;
  `ImportedPageDrawsItsBoxesTests.testAPDFPagesSelectionIsTheOneSelectionTheInspectorAndReaderShare`).
  **Not yet:** on a PDF page, a click selects only in Edit Segments (outside it a click is PDFKit's text
  selection), nudging with the arrow keys, Move, Delete, Join and drawing new shapes -- and so a PDF page's head HIDES the Shape kind menu (Polygon,
  Baseline), Delete and Join while editing segments, rather than offer controls that do nothing
  (`SegmentVerbs.pdfPage`; `ImportedPageDrawsItsBoxesTests.testAPDFPagesHeadOffersOnlyTheSegmentVerbsThatAct`); iOS; a pass with an artifact behind it (its boxes carry no shapes);
  a held arrow key is one edit per press, not coalesced.
- `source.editor.propose-shape` — **[GAP]** (#4941) a click asks the engine to propose a shape, which can then be
  adjusted.
- `source.editor.cut` — **[OK]** (#4941) a scissors stroke splits one or many lines at once. Built: the Knife, one stroke that cuts every line (and region) of the shown pass it crosses, as one `segment.split` with one undo (`fichero/fichero/Models/SegmentEdit+Tools.swift`, `SegmentEdit.knife`; `fichero/fichero/Views/Shell/PaneHead/PreviewMarkupToolsRow+Shapes.swift`). Tests: `fichero/Tests/Unit/general/Views/Source/KnifeStrokeTests.swift`; `fichero-server/tests/unit/api/test_segment_split_knife.py::TestManyLinesOneUndo::test_one_stroke_over_two_lines_is_one_action_and_one_undo`.
- `source.editor.join-group` — **[PARTIAL]** (#5159, #4941) selected segments can be merged; lines grouped into a region
  and ungrouped.
  **Join is ⌥⌘J (the 2026-11-08 ruling in menus-and-commands.md replaced ⌘J, ruled 2026-09-28):** the head's Join, offered while editing with two or more selected
  (`PreviewMarkupToolsRow`, was ⌘⌥C). ⌘J was free -- the only j chord is ⌃⌘J, Show Side Preview -- and
  `MenuShortcutUniquenessTests` now reads the markup row's chords too (it scanned the row's old file only).
  **The join half has its plan (2026-09-27); grouping lines into a region does not.**
  `SegmentEditCommand.mergePlan` turns a `SegmentSelection` into one `segment.merge` request and
  refuses three ways — fewer than two selected, a selection left over from another page, a
  participant with no known version (merge takes one for EVERY id, the kept one included) —
  pinned by `SegmentMergePlanTests`. **The first segment picked survives**, stated because it is a
  decision: merged-away ids keep forwarding, so old citations resolve, but the survivor's id is
  what new citations use and the first click is the only choice the person visibly made. Pass
  membership is left to the engine's `SegmentPassMismatchError` rather than copied here. No menu
  item or key calls it yet, and "lines grouped into a region" needs a create-parent verb that does
  not exist on any surface.
  **Make Region from Lines (#6737, owner 2026-11-19):** with several lines selected, Segment ▸ Make Region
  from Lines (⌘G, also the context menu of a multi-selection) makes a new region whose box is the union of
  the lines' boxes and moves those lines into it as its children, in their current reading order. Lines
  that already sit in a region get the new region nested in it; when every line of the old region is
  selected the new region replaces it, asked once. Segment ▸ Ungroup Region (⇧⌘G) is the reverse: the
  lines go back to the parent and the region is removed. The new region is selected, takes the default
  region type, and its type can be changed at once. One new version, one undo; never a second command
  beside the code's existing New Region from Selection path
  (`SegmentEditingMode`, `ZoomableImagePreviewMac+Regions`): the work starts by finding why a person could
  not find or use it (where it shows, when it is enabled, whether it parents the lines) and extends it.
  *Not built.* Tests owed: three lines make one region with three children and the right box; order kept;
  undo restores; ungroup restores.
  Built since (#5159, #6737; the note above says not built): Make Region from Lines sends one
  `segment.group_lines` and Ungroup Region one `segment.ungroup_region`, from the Segment menu and
  the segment verb menu (`SegmentEdit.groupLines`, `fichero/fichero/Models/SegmentEdit+Tools.swift`;
  `fichero/fichero/App/Menus/FocusedCommands/SegmentMenuCommands.swift`). Ungroup Region has no
  chord (⇧⌘G shows or hides Items). Tests:
  `fichero/Tests/Unit/general/Views/Preview/SegmentGroupLinesTests.swift`. The behaviour's own line
  is `segment-editor.make-region-from-lines` in `../ui/segment-editor.md`. Not yet seen in the
  running app.
- `source.editor.set-kind` — **[PARTIAL]** (#4941) the selection's kind (and furniture or text) can be set.
  **The plan is built (2026-09-27), the verb is not.** `SegmentEditCommand.plan` turns an
  attribute and a `SegmentSelection` into the `segment.update` requests to send, and refuses
  three ways — nothing selected, a selection left over from another page, a selected segment
  with no known version — each tested in `SegmentEditCommandTests` (e.g.
  `SegmentEditCommandTests.selectionOnAnotherPageIsRefused`). Values pass through unchecked on
  purpose: the engine owns the vocabulary and refuses what it does not know, and a second copy on
  the client is the one that drifts. No menu item or key calls it yet.
  **And the engine gap the plan exposed is fixed (2026-09-27).** `segment.update` takes ONE
  segment and the only bulk route created, so a selection-wide edit was one audited action PER
  LINE — and one undo step per line. Now `PATCH /api/segments` → `segment.update_many`: one audit
  row for N rows, all or nothing (a stale line refuses the whole edit, as `segment.delete` refuses
  its list), the cascade's facts through the same writer `segment.update` uses so a bulk edit is
  no way around `assert_known_script`, and one undo restoring every line through its inverse
  `segment.restore_versions`. Pinned by `test_segment_update_many.py` (10 tests, including
  `TestOneEditIsOneAction.test_one_undo_restores_every_line` and
  `TestAllOrNothing.test_one_stale_line_refuses_the_whole_edit`). Redo goes through the inverse
  row's OWN invert, because the generic replay freshens only a top-level `expected_version` and a
  bulk edit's versions live inside `updates[]` — the redo test failed until that was set.
  *Correction* for `source.editor.set-kind` (read on disk 2026-11-28; the note above says no menu item calls the verb): `SegmentEdit.set` sends one `segment.update_many` (`fichero/fichero/Models/SegmentEdit.swift`) and is called from the segment attribute menu (`fichero/fichero/Views/Components/SegmentAttributeMenu.swift`) in the menu bar, the row menu and the canvas menu: Kind ▸, Mark as Text and Not Part of the Text. *Tests:* `fichero/Tests/Unit/general/Models/SegmentEditTests.swift`.
- `source.editor.set-direction` — **[PARTIAL]** (#4941) the selection's direction can be set, and a line reversed.
  **The plan is built (2026-09-27), the verb is not.** `SegmentEditCommand.plan` turns an
  attribute and a `SegmentSelection` into the `segment.update` requests to send, and refuses
  three ways — nothing selected, a selection left over from another page, a selected segment
  with no known version — each tested in `SegmentEditCommandTests` (e.g.
  `SegmentEditCommandTests.selectionOnAnotherPageIsRefused`). Values pass through unchecked on
  purpose: the engine owns the vocabulary and refuses what it does not know, and a second copy on
  the client is the one that drifts. No menu item or key calls it yet.
  **And the engine gap the plan exposed is fixed (2026-09-27).** `segment.update` takes ONE
  segment and the only bulk route created, so a selection-wide edit was one audited action PER
  LINE — and one undo step per line. Now `PATCH /api/segments` → `segment.update_many`: one audit
  row for N rows, all or nothing (a stale line refuses the whole edit, as `segment.delete` refuses
  its list), the cascade's facts through the same writer `segment.update` uses so a bulk edit is
  no way around `assert_known_script`, and one undo restoring every line through its inverse
  `segment.restore_versions`. Pinned by `test_segment_update_many.py` (10 tests, including
  `TestOneEditIsOneAction.test_one_undo_restores_every_line` and
  `TestAllOrNothing.test_one_stale_line_refuses_the_whole_edit`). Redo goes through the inverse
  row's OWN invert, because the generic replay freshens only a top-level `expected_version` and a
  bulk edit's versions live inside `updates[]` — the redo test failed until that was set.
  *Correction* for `source.editor.set-direction` (read on disk 2026-11-28; the note above says no menu item calls the verb): `SegmentEdit.set` sends one `segment.update_many` (`fichero/fichero/Models/SegmentEdit.swift`) and is called from the segment attribute menu (`fichero/fichero/Views/Components/SegmentAttributeMenu.swift`) in the menu bar, the row menu and the canvas menu: Direction ▸; no verb that reverses a line was found. *Tests:* `fichero/Tests/Unit/general/Models/SegmentEditTests.swift`.
- `source.editor.set-language-script` — **[PARTIAL]** (#4941) the selection's language and script can be set.
  **The plan is built (2026-09-27), the verb is not.** `SegmentEditCommand.plan` turns an
  attribute and a `SegmentSelection` into the `segment.update` requests to send, and refuses
  three ways — nothing selected, a selection left over from another page, a selected segment
  with no known version — each tested in `SegmentEditCommandTests` (e.g.
  `SegmentEditCommandTests.selectionOnAnotherPageIsRefused`). Values pass through unchecked on
  purpose: the engine owns the vocabulary and refuses what it does not know, and a second copy on
  the client is the one that drifts. No menu item or key calls it yet.
  **And the engine gap the plan exposed is fixed (2026-09-27).** `segment.update` takes ONE
  segment and the only bulk route created, so a selection-wide edit was one audited action PER
  LINE — and one undo step per line. Now `PATCH /api/segments` → `segment.update_many`: one audit
  row for N rows, all or nothing (a stale line refuses the whole edit, as `segment.delete` refuses
  its list), the cascade's facts through the same writer `segment.update` uses so a bulk edit is
  no way around `assert_known_script`, and one undo restoring every line through its inverse
  `segment.restore_versions`. Pinned by `test_segment_update_many.py` (10 tests, including
  `TestOneEditIsOneAction.test_one_undo_restores_every_line` and
  `TestAllOrNothing.test_one_stale_line_refuses_the_whole_edit`). Redo goes through the inverse
  row's OWN invert, because the generic replay freshens only a top-level `expected_version` and a
  bulk edit's versions live inside `updates[]` — the redo test failed until that was set.
  *Correction* for `source.editor.set-language-script` (read on disk 2026-11-28; the note above says no menu item calls the verb): `SegmentEdit.set` sends one `segment.update_many` (`fichero/fichero/Models/SegmentEdit.swift`) and is called from the segment attribute menu (`fichero/fichero/Views/Components/SegmentAttributeMenu.swift`) in the menu bar, the row menu and the canvas menu: the Inspector's form; the menu's Language… and Script… items are never offered, as no caller passes the code prompt. *Tests:* `fichero/Tests/Unit/general/Models/SegmentEditTests.swift`.
- `source.editor.set-hand-campaign` — **[PARTIAL]** (#4941) the selection's hand and campaign can be set.
  *Correction* (read on disk 2026-11-28): the hand half is built: Hand ▸ in the segment menus (`fichero/fichero/Views/Components/Menus/HandMenu.swift`, one audited assignment) and the Inspector's Hands section. *Tests:* `fichero/Tests/Unit/general/Models/HandAssignmentTests.swift`. No campaign verb was found in the Swift sources (`git grep -il campaign -- fichero/fichero` finds no file).
- `source.editor.reorder` — **[PARTIAL]** (#4941) a named reading order can be edited by dragging in a list or
  clicking segments in turn.
  **The list half has its translation (2026-09-27); the on-page half does not.** A drag in a
  list is ONE `reading_order.place`, which already moves an existing entry as one row and one
  action. `ReadingOrderMove.place` turns a target index into the `after_entry_id` it needs —
  measured in the list WITH THE MOVED ENTRY TAKEN OUT, which is the off-by-one that lands a
  downward move one place too far if missed — and refuses a drop onto its own place (an audited
  action that changed nothing) and a segment not in the level (a move must not quietly become an
  insert). Pinned by `ReadingOrderMoveTests` in both directions, including the conversion from
  SwiftUI's `onMove` offsets, which count the list as drawn. No list view calls it yet, and
  reordering by drawing on the page needs the editor's overlay.
  Built since (the note above says no list view calls it): `ReadingOrderStore` calls
  `ReadingOrderMove.place` for a drag and for the ⌥⌘ keys
  (`fichero/fichero/Models/ReadingOrderStore.swift`), from the Order list in the Inspector and the
  Segments pane (`fichero/fichero/Views/Components/ReadingOrderList.swift`) and from the Reader's
  caret line (`fichero/fichero/Views/Reader/Knowledge/ReaderLineMove.swift`); the order picker
  chooses and makes named orders and flows (#5160,
  `fichero/fichero/Views/Components/ReadingOrderPicker.swift`). Tests:
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`
  (`testTheSegmentsPaneListsOpensReordersAndSelectsTheImportedPagesSegments`,
  `testTheOrderPickerListsNamedOrdersAndAFlowWhoseNextOpensTheNextPage`). Not built: setting an
  order by clicking segments in turn on the page. Built: an order is also set by clicking segments in turn with the Order tool, sent as one `reading_order.sequence` (`fichero/fichero/Models/SegmentEdit+Tools.swift`; `fichero/Tests/Unit/general/Views/Source/OrderToolTests.swift`; `fichero-server/tests/unit/api/test_reading_order_renumber_by_clicks.py`), so 'not built: clicking segments in turn' is out of date. Not built: clicking into a named order other than the pass's as-written one.
- `source.editor.draw-link` — **[PARTIAL]** (#4941) dragging from one segment to another makes a typed link. Built: a typed link from the first to the second of two selected segments, from the Inspector's Link menu, one `typed_link.create` (`fichero/fichero/Views/Inspector/Source/Sections/InspectorLinksSection.swift`). Tests: `fichero/Tests/Unit/general/Models/InspectorLinksTests.swift`; `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift::testTheLinksSectionReadsALinkFromThisEndLinksTwoLinesAndCopiesTheReference`. Not built: dragging from one segment to another on the page.
- `source.editor.match-across-passes` — **[PARTIAL]** (#4941) a segment in one pass can be matched to one in
  another. Built: the engine proposes, accepts and rejects a match between segments (`fichero-server/src/fichero_server/api/routes/document/segments.py`, the `/matches` routes; `fichero-server/tests/unit/api/test_a_pages_matches_can_be_listed.py`), and the Segments pane lists a page's proposed matches with Accept and Reject (`fichero/fichero/Views/Segments/SegmentsGatheredList.swift`; no Swift test of that list was found). Not built: a verb in the editor that matches one selected segment to one in another pass.
- `source.editor.transcribe-by-line` — **[PARTIAL]** (#4941) with a line selected, the Reader shows its picture above
  its reading; Return selects the next line in the order and the Source view follows. (The
  Reader's planned in-place transcription editing, → #4375, is this same editor: one place to
  type a reading.) Built: the Reader's Lines tab shows each line's picture above its editable reading, in page order (`fichero/fichero/Views/Reader/Page/Lines/ReaderLinesView.swift`, `fichero/fichero/Models/ReaderLines.swift`). Tests: `fichero/Tests/Unit/general/Views/Reader/ReaderLinesTests.swift::rowsAreThePagesLinesInOrderEachWithItsPictureAndTheReadingThatCounts`, `::anEditSavesThroughTheInspectorsSaveAsAPersonsReading`. Not built: Return selecting the next line in the order with the Source view following (in that view Return only saves).
- `source.editor.marks` — **[PARTIAL]** (#4941) the selection can be noted, highlighted, checked and tagged.
  Was `[GAP]`. Built (Q6 of the wireframe rulings, 2026-09-27): a highlight made with lines selected is
  one strip per line, and each strip names the segments it is drawn over, so it follows them
  (`fichero/fichero/Models/MarkTargets.swift`, called from
  `fichero/fichero/Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreviewMac+Annotations.swift`).
  Tests: `fichero/Tests/Unit/general/Models/MarkTargetsTests.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`
  (`testAHighlightOnTwoSelectedLinesSendsTheirSegmentIds`). Not built: a note, a check, a star or a
  tag on the selection; the mark records themselves are `source.mark.*` in
  `readings-and-apparatus.md` and `ui/reading-markup-annotations.md`.
  Not built: the export of marks as PDF annotations (no writer exists:
  `git grep -n -i -E 'FreeText|StrikeOut' -- fichero-server/src fichero/fichero` finds only the
  import, `fichero-server/src/fichero_server/importers/pdf_annotations.py`). The mapping it is to
  follow, from the PDFKit reading of 2026-09-27 as applied that day (see "Rulings on the
  wireframes", Q6): highlight → PDF `Highlight`, one quad per selected run, so a highlight over
  several lines is one annotation; underline → `Underline`; strikethrough → `StrikeOut`; note →
  `Text` (Preview's Note, the icon); the star → `Stamp` named `Star`; a check → `Stamp` named
  `Check`, `Check2` or `Check3`; line → `Line`; rating and comment are not page marks. Each carries
  `contents` (its words), `userName` (its author) and `color`. No Square, Circle or Ink kind until a
  tool draws one. On import an underline and a strike keep their own kinds (pinned by
  `fichero-server/tests/unit/importers/test_pdf_annotations_import.py`); Square, Circle and Ink
  still arrive as highlights over their rectangle.
- `source.editor.control-points` — **[PARTIAL]** (#4941) control points can be placed and given coordinates. Built: on the engine a control point is a segment with a world-point reading, stored with its coordinates, and one point is moved, retyped or withdrawn alone with undo (`fichero-server/src/fichero_server/api/routes/document/georeference.py`; `fichero-server/tests/unit/api/test_a_control_point_has_a_place_on_the_earth.py`, `fichero-server/tests/unit/api/test_one_control_point_is_corrected_alone.py`). Not built: placing a control point or typing its coordinates in the app, which never draws a georeferencing pass.
- `source.editor.keyboard-complete` — **[GAP]** (#4941) every command has a menu item and can be done from the
  keyboard.
- `source.editor.pencil-draws` — **[GAP]** (#4941) on the iPad the Pencil draws shapes, baselines and cuts.
- `source.editor.pencil-traces-strokes` — **[GAP]** (#4941) a Pencil trace is kept as stroke segments with
  position, time, pressure and tilt.
- `source.editor.smooth-when-dense` — **[GAP]** (#4940) zoom, pan, hit-test and drag hold sixty frames a second
  with twenty thousand shapes on the oldest supported iPhone (the ruled target; the trial
  settles how to draw, and may come back and say the target is wrong).
- `source.editor.level-of-detail` — **[GAP]** (#4940) finer levels appear as you zoom in.

The trial that settles it, and what makes its numbers checkable (slice 12, #4940)

**The method is built; the measurements are not.** `scripts/perf_trial.py` is the verdict the
section above writes down. It takes one recorded run and a committed baseline
(`scripts/perf_trial_baseline.json`) and says PASS, FAIL, INCONCLUSIVE, VOID or REFUSED, with exit
codes 0, 1 or 2. It takes no measurements itself. The app's frame harness (Release build, on the
oldest supported iPhone and the Mac) and the engine latency test produce results in its format.
Two thresholds the spec had left open were **ruled by the maintainer on 2026-09-27**, as the
script had them. The edit gate, like the frame gate, is decided by the WORST run. Memory "grows with
the count", and FAILS, when the peak at 20,000 shapes is 2.5 times the peak at 5,000 or more. Until a run on each machine is recorded, these behaviours are PARTIAL.

**The trial's first finding (2026-09-27), before any editor UI.** The engine's share of the edit
gate is measured by `fichero-server/tests/perf/test_segment_edit_undo_perf.py`. It imports the
20,000-shape page through `format.import`, then moves one word and undoes it through the app's own
routes, one cold run and five measured runs, recorded as `engine-edit-undo` (build "engine", the
same 100 ms budget, a necessary condition and not the gate). **The edit took 26 ms and its undo took
about 14 s.** Traced by capturing the call stack on every call: the undo of a move is a
`segment.restore_version`, which the page-text cache (#5077) listed as a membership change
unconditionally. So one undo re-derived the whole page, with an N+1 of 20,017
`readings_of_segment` calls. The edit itself was already exempt for geometry. A restore now records
`text_relevant` (whether it puts back a different parent, furniture flag, kind or pass), and the
cache skips only an explicit false. **After: about 48 ms per edit and undo**, measured while other
lanes loaded the machine, and so recorded VOID by the trial's own rule. Pinned by
`fichero-server/tests/unit/api/test_page_content_is_a_cache.py::TestUndoingAMoveIsAsCheapAsTheMove::test_undoing_a_move_does_not_derive_the_page`
(which fails on the code before the fix) and
`::TestUndoingAMoveIsAsCheapAsTheMove::test_undoing_a_furniture_change_still_refreshes` (the
exemption stops where the text can change). **The second finding** is the derivation itself,
which the undos that do change the text still pay. Deriving the 20,000-segment page took about
14.5 s, with 20,017 single-row lookups: `readings_of_segment` re-walked forwarding for live rows
already in hand, and ran one representation query and one kinds query per row. The page's
readings are now gathered in one batch (`_readings_for_live_rows`). **About 1.8 s now**, again
measured under load. **The third finding:** 2.9 s of what remained was loading every word
and character only to skip it for having no reading, and the other 20,000-row load was the
working-pass check asking "is there a human segment?" by fetching them all. The default order now
loads only the rows that can carry text (a stored reading, or a box in the artifact a pass was
converted from, found by one SQL scan), the working-pass check counts instead of loading, and the
page's reading choices are fetched once instead of once per line. **About 80 to 100 ms warm** for the
whole 20,000-shape page, under load, and so inside the edit budget without per-action bookkeeping
(a second copy of ordering, separators and bidirectional joining that would have to stay in step
with the first). Pinned by
`fichero-server/tests/unit/api/test_page_content_is_a_cache.py::TestTheTextIsDerivedFromTheLinesThatCarryIt::test_furniture_delete_merge_and_split_all_derive_the_same_text`
(the same text and spans as deriving from the whole pass, after each kind of text-changing action),
`::TestTheTextIsDerivedFromTheLinesThatCarryIt::test_a_converted_page_with_provisional_readings_derives_the_same_text`
and `::TestTheTextIsDerivedFromTheLinesThatCarryIt::test_it_never_loads_the_whole_pass` (fails on the
code before). A named reading order still loads every row, because it must say why each id it names
is missing. Pinned by
`fichero-server/tests/unit/api/test_page_content_is_a_cache.py::TestAPagesTextIsDerivedInOnePass::test_the_batch_gives_exactly_what_each_row_would`
(the same answer as the per-row path, stored and provisional readings both) and
`::TestAPagesTextIsDerivedInOnePass::test_deriving_a_page_looks_no_row_up_one_at_a_time` (fails on
the code before).
**The gate was met on the fixture and NOT on real pages (found 2026-09-27).** The generated
20,000-shape fixture (`scripts/perf_fixture.py`) carries **no text at all**: imported through the
library it has 111 regions, 474 lines, 3,172 words and 16,260 characters and **0 readings**, so its
"about 80 to 100 ms" derivation read nothing. It measured the pass ranking and the queries of an empty
page. A real page takes the path the fixture never did: the Cherokee Phoenix p. 2 (15 regions, 600
lines, 3,910 words, a reading on every word) derived in **509 to 1171 ms warm, 1.31 s under the
profiler**, at load 20 to 42, so VOID by the trial's rule but far outside the budget. The profile:
about 83% is row hydration, every reading is loaded and hydrated TWICE (`_text_bearing_rows`, then
`_readings_for_live_rows`), and each segment's anchor is re-validated on read. Owed, and owned by the
bugs lane: the fixture gets text whose lengths follow its measured `chars_per_word`, through the
trial's baseline update; readings load once; then a quiet-machine measurement of both pages.
- `source.perf.worst-frame-not-mean` — **[PARTIAL]** (#4940; the verdict is built and pinned by `fichero-server/tests/unit/scripts/test_perf_trial.py::TestWorstFrameNotMean::test_one_dropped_frame_fails_a_run_whose_mean_is_fine`. No measurement has been recorded yet) the frame gate is on the worst frame in a
  run against a 16.7 ms budget, never the mean, because a mean hides the dropped frame a person
  feels.
- `source.perf.five-runs-median` — **[PARTIAL]** (#4940; the verdict is built and pinned by `fichero-server/tests/unit/scripts/test_perf_trial.py::TestFiveRunsMedian::test_runs_that_disagree_are_inconclusive_not_the_best_of_five`, `::TestFiveRunsMedian::test_the_cold_run_is_discarded`. No measurement has been recorded yet) a measurement is the median of five runs after a
  discarded cold one, reported with the worst frame; runs that disagree by more than a tenth of
  their median are inconclusive, and the best of the five is never the answer.
- `source.perf.names-its-machine` — **[PARTIAL]** (#4940; the verdict is built and pinned by `fichero-server/tests/unit/scripts/test_perf_trial.py::TestNamesItsMachine::test_a_debug_build_is_refused`, `::TestNamesItsMachine::test_a_result_with_no_machine_is_refused`. No measurement has been recorded yet) every recorded number carries the device model,
  the OS version, the build configuration and the fixture it was measured on; a Release build,
  never Debug.
- `source.perf.declared-fixture` — **[OK]** (→ #4940) the trial's page is one committed fixture whose
  shape count, nesting and size distribution come from a named real page, and whose own file
  says it is generated. `scripts/perf_fixture.py` generates it deterministically from
  `scripts/perf_trial_fixture.json`, which holds the SAMPLES measured on two named real pages
  (OCR-D's Aepinus page and the ALTO project's page): lines per region, words per line,
  characters per word from each word's real text, and word width over line height. It is
  generated because the densest real page here is 576 shapes and none has character-level
  shapes. What is chosen (equal character widths, columns proportioned to the page, one uniform
  scale) is declared as chosen. 20,000 requested gives 20,076 shapes on four levels of nesting, and
  it exports as valid PAGE. Pinned by
  `fichero-server/tests/unit/scripts/test_perf_fixture.py::test_the_committed_samples_are_what_the_named_real_pages_measure` (the declaration is
  re-measured, not asserted), `::test_relative_sizes_are_the_real_ones` and
  `::test_two_runs_measure_one_page`.
- `source.perf.void-when-throttled` — **[PARTIAL]** (#4940; the verdict is built and pinned by `fichero-server/tests/unit/scripts/test_perf_trial.py::TestVoidWhenThrottled::test_a_throttled_run_is_void_not_failing`, `::TestVoidWhenThrottled::test_an_unreadable_thermal_state_is_refused_not_passed`. No measurement has been recorded yet) a run taken on a thermally throttled or busy
  machine is void rather than failing, and a run that cannot read the thermal state records
  nothing at all rather than recording a pass.
- `source.perf.baseline-or-fail` — **[PARTIAL]** (#4940; the verdict is built and pinned by `fichero-server/tests/unit/scripts/test_perf_trial.py::TestBaselineOrFail::test_a_regression_past_the_noise_band_fails_even_under_the_gate`, `::TestBaselineOrFail::test_update_writes_only_a_pass_and_records_the_machine`. No measurement has been recorded yet) results are compared with a committed baseline
  that states its machine, OS, fixture and date; a regression beyond the noise band fails, and
  an improvement updates the baseline in the commit that earned it.
- `source.perf.memory-growth` — **[PARTIAL]** (#4940; the verdict is built and pinned by `fichero-server/tests/unit/scripts/test_perf_trial.py::TestMemoryGrowth::test_memory_that_grows_with_the_shape_count_fails_whatever_the_figure`. No measurement has been recorded yet) peak memory is recorded rather than gated on an
  invented ceiling, and the trial fails when peak memory scales with a page's shape count
  instead of with what is visible.
- `source.perf.may-say-the-target-is-wrong` — **[GAP]** (#4940) the trial may conclude that the ruled
  target is the wrong gate and say so with its measurements; it may not pass by lowering the
  target.
- `source.editor.voiceover` — **[PARTIAL]** (#4941) each visible segment is an accessibility element with kind,
  reading and order.
  *Correction* (read on disk 2026-11-28): each drawn box is an accessibility element on the Mac (`SegmentBoxAccessibility.element`, `fichero/fichero/Views/Preview/ImageViewer/Regions/ShapeDrawing.swift`); its label is the kind only, with no reading and no order.
- `source.editor.one-input-seam` — **[GAP]** (#4941) pointer, touch and Pencil feed one input path; the same
  editor runs on Mac, iPad and iPhone.

### Owner batch #7111 (owner 2026-11-28: split by the reader's positions, rename in place, other readings, duplicate, copy and paste, reorder by drag)

Six requests on the segment editor. Each line is designed, not built; the engine half goes through the actions door.

- `source.editor.cut-into-words-or-characters` — **[PARTIAL]** (#7111; engine + app) with regions, lines or words selected, Cut into
  Words and Cut into Characters make word segments (the reading split at its spaces) and character segments under each line
  from the reader's per-character positions, each with its stretch of the reading. One action, `segment.cut_into` (`level`:
  `word` or `character`; a region stands for its lines), one undo; the run shows as one row in Activity. A line with no reading
  refuses the whole action and names the lines; the app says so in an alert that offers to read them first. Offered in the
  context menu, Edit › Segments ▸ and on the selection. It reuses `segment.cut_words` and `segment.cut_characters`
  (`../ui/segment-editor.md`), which stay. **Built 2026-11-28:** the action, its undo by `segment.uncut_words`, the refusal
  naming the unread lines and the Activity row of kind `cut-into`
  (`fichero-server/tests/unit/api/test_segment_cut_into.py`); in the app the plan, the alert's words and the two items in
  Edit › Segments ▸, the page's context menu and the outline's row menu
  (`fichero/Tests/Unit/general/Views/Segments/SegmentCutterTests.swift`). Still PARTIAL: the Swift half is linted, not
  compiled or run; a selected word is refused at the word level ("already a word"), a choice with no ruling; no control on
  the selection itself beyond its two menus.
- `source.editor.rename-in-place` — **[PARTIAL]** (#7111; engine + app; extends `source.editor.order-list-edits-like-finder`) a
  region, line, word or character row is edited in place in the outline and in the Inspector: a second click on a selected
  row's name after a pause (Finder's slow click), or Return on the one selected row; Return commits, Escape cancels. A line
  edits its text through the one correction path; a region, word or character edits its name, kept as `name` in the
  segment's metadata by `segment.rename` (an empty name clears it), one undo. **Built 2026-11-28:** the action, its
  refusal of a line and its undo (`fichero-server/tests/unit/api/test_segment_rename.py`); in the app what begins an edit,
  the one `segment.rename` call, the slow-click rule (`fichero/Tests/Unit/general/Models/OrderRenameTests.swift`) and a
  named row's label (`fichero/Tests/Unit/general/Models/SegmentsPaneTests.swift`). Still PARTIAL: the Swift half is
  linted, not compiled or run, and the click itself (`OrderRowNameLabel`) has no test on a screen; a line's edit is a
  correction, which has no undo step yet.
- `source.editor.duplicate` — **[PARTIAL]** (#7111; engine + app) ⌘D duplicates the selection (regions, lines, words, characters,
  or with nothing selected the page's segments **[GAP]** Not built 2026-11-30: with nothing selected Duplicate does nothing) when the segment editor's canvas or outline has the focus; other panes keep
  their own ⌘D. `segment.duplicate` makes each copy just after its original in every order, offset on the page, with its
  children and their text, new ids and the name "<name> copy"; the copies are selected; one undo removes them. Also in the
  context menu and Edit › Segments ▸. A refusal is said in words.
  **Built 2026-11-28:** the engine action (`fichero-server/tests/unit/api/test_segment_copy.py`), the pure rules
  (`SegmentClipboardTests`), Edit › Segments ▸ Duplicate (⌘D while the Preview or outline has focus), and selecting the
  copies after. An unnamed root stays unnamed rather than gaining a name. Still PARTIAL: the Swift is linted, not compiled
  or run; the context menu has no Duplicate; ⌘D from the outline's own focus is not wired.
- `source.editor.copy-cut-paste-segments` — **[PARTIAL]** (#7111; engine + app) ⌘C, ⌘X and ⌘V act on segments when the segment
  editor has the focus. The pasteboard carries a Fichero type (the segments with geometry and text) and plain text (the
  transcription). `segment.paste` copies the named segments with their children and text onto a page of the same project: at
  the same place in the page's fractions (so it scales with the image), offset when it would land on the original, at a
  point when one is given, and under a parent when one is given; new ids; one undo. Cut is copy then delete. In the Edit menu
  and the context menu. A refusal is said in words.
  **Built 2026-11-28:** the engine action (`test_segment_copy.py`), the clip, its plain text and the paste call
  (`SegmentClipboardTests`), Copy, Cut and Paste in Edit › Segments ▸, and ⌘C, ⌘X and ⌘V on the Preview through the
  responder chain. Still PARTIAL: the Swift is linted, not compiled or run; Paste Here (at the pointer) and the context
  menu are not wired; the outline's own focus does not copy.
- `source.editor.outline-reorders-the-mac-way` — **[GAP]** (#7111; app + engine; extends `segment-editor.list-drag-reorder` in
  `../ui/segment-editor.md`) in the segment outline a drag shows an insertion line between rows and lights a region row when
  dropped onto it; the list scrolls near its edges; many rows keep their order; Escape cancels; the drop is one
  `reading_order.move` (one undo) and the page's order numbers follow at once; ⌘↑/⌘↓ and Tab/⇧Tab do the same from the keys.
  The drop decision (between, onto, refused) is one pure function.

### Compare readers (#5900, owner 2026-10-20: the view for choosing between readers)

One view, in the panes that exist, for looking at what several readers made of the same lines and choosing between
them. It is built from parts that are already there, in this order: the engine's answer, the CLI and MCP tool, then the
Segments pane's Compare mode, then the Reader's diff lens (`reader.compare.diff-lens`), then the two ways in (a Set Up
Try, a page's Inspector). It is a *view*: it adds no pane kind and no window kind (the panes host compare, a diff lens
shows the difference: the compare design of 2026-08-25). Nothing in it vouches for a reading: agreement is never a check
(`source.disagree.agreement-not-accuracy`), so the only way a reading becomes a person's is a person's pick.

- `source.compare.readers-answer` — **[OK]** (#5900; built, unrun until an M4 pass: `compare_readings.py` `compare_lines` / `page_compare`, `GET /api/documents/{page_id}/compare-readers`; the route is a new API route, so the CLI and MCP tools arrive with the OpenAPI regen, HELD) `GET /api/documents/{page_id}/compare-readers` answers, read-only,
  for one page: `{page_id, readers: [{id, label, kind}], image_width, image_height, lines: [{segment_id, order, bbox,
  picture, readings: [{reader_id, text}], agreement, differs, words: [{text, char_start, char_end, agreement, variants:
  [{text, readers}]}], counting_reader_id, picked_by_person}]}`. It reuses the disagreement answer
  (`source.disagree.route`, `compare_readings.page_disagreement`: the same readers, the same medoid reference, the same
  word alignment at the normalised-as-written convention) and adds what a choosing view needs that the lens did not:
  every reader's own text **as written** for every line (agreement is worked out on the normalised text; what is shown
  and what a pick keeps is as written), `differs` (the readers' texts are not all the same once normalised), the line's
  `picture` (a storage reference to the line's cut, `GET /api/segments/{id}/picture`, never a local path), which reading
  counts now (`counting_reader_id`, `source.reading.counting`) and whether a person made it (`picked_by_person`). A line
  read by fewer than two is listed with its one reading and `differs` false, so the view shows the whole page, not only
  the lines two readers read. `?readers=` narrows to the named readers (ids from the answer), `?only_differing=true`
  leaves out the lines where the readers agree. An unknown page is 404; with fewer than two readers the answer is 200
  with `lines` and no `differs`, and the view says so (`source.disagree.fewer-than-two`). *CLI:* `fichero documents
  compare-readers <page_id> [--readers a,b] [--only-differing]`; *MCP:* `fichero_documents_compare_readers`; both before
  any app work. *Tests (red first):* `fichero-server/tests/unit/api/test_compare_readers_5900.py` (unrun; the shape; as written
  vs normalised; one reader; a person's reading shown as the counting one; the picture is a reference).
- `source.compare.try-candidates-same-shape` — **[OK]** (#5900; built, unrun until an M4 pass: NOT a second route: the SAME `GET /api/documents/{page_id}/compare-readers` with `?try_stage=<stage>` (`try_compare`); a Try's per-page readings now carry the line's `bbox` (`samples._collect`) so candidates' lines are matched by the box they cover) the Try candidates path feeds the same view and is not
  rebuilt: a stage Try (`POST /api/recipes/stages/{stage}/try`, `GET /api/recipes/stages/{stage}/try`, `recipes/samples.py`
  `start_try` and `read_result`; `source.onboard.stages.compares-candidates`) already runs 2 or 3 candidate readers on
  its own copy of the sample pages and keeps each candidate's `per_page` readings and `shapes`
  (`source.onboard.stages.compare-results-per-model`). The same answer is given for a Try with `GET
  /api/documents/{page_id}/compare-readers?try_stage=<stage>` (one route, not a second Try route): its `readers` are the candidates (id the card id, label its
  model, `kind: "candidate"`), its `lines` are the candidates' lines matched one for one for the Read stage (the same lines
  read by each) and by the box they cover (overlap of at least a half) otherwise, and every line has `picked_by_person`
  false. Find Lines is not a text comparison: the existing `StageCompareWindow` (each candidate's boxes on the page) stays
  its view. The Try's pages are copies, so a Try's compare view has **no pick**: it offers the existing Use This One for a
  model and says, in a sentence, that the lines are a try's and not yet the project's. *Tests:* the shape in
  `test_compare_readers_5900.py`; the matching of a Read stage's lines and of lines found by two finders.
- `source.compare.pick` — **[PARTIAL]** (#5900) a pick is the EXISTING choice of which reading counts, not a new action: the view calls
  `reading.choose` (`POST /api/segments/{segment_id}/readings/choice` `{kind, representation_id}`, CLI `segments choose-reading`, MCP
  `fichero_segments_choose_reading`) with the `representation_id` of the reading the person clicked. The answer of
  `source.compare.readers-answer` therefore carries, for every reader's reading on a line, the `representation_id` it is stored
  under, so the app sends an id and never a text: a pick is always something a reader said, as written. There is one way to make a
  reading count and this is it: `reading.choose`, described once, at `source.reading.chosen-is-worked-out` (audited, one undo, only a
  person: 403 for a model; and its optional `expected_counting_id` (**built, unrun until an M4 pass**, #5900: `ReadingChooseParams` and `ReadingChoiceBody`; `content_representations.refuse_if_counting_moved`, the same compare-and-set `representation.create` uses; `test_compare_pick_5900.py`), which the view will send so a pick on a stale view is refused with
  409 and writes nothing). Nothing is copied here.
  A reading the person types is the existing correction (`segments correct-line`), unchanged. A pick is per line only, never per word:
  a line that needs one reader's word in another's reading is made by choosing the closest line and then correcting it in place with
  that same action, saved as the person's reading. There is **no pick-all and no accept-what-agrees**: unanimous lines are marked
  agreed and take one key each to confirm and move on, so each is a person's act. *Tests:* test, when built: `test_compare_pick_5900`:
  the pick calls `reading.choose` with the reading's id (and no second action exists); a model is refused (403); a stale view is
  refused (409) and writes nothing; one undo; a typed correction and a choice both give `picked_by_person`. Built: the answer carries each reading's `representation_id` and `reading.choose` takes `expected_counting_id` (409 on a stale view, 403 for a model, one undo; fichero-server/tests/unit/api/test_compare_pick_5900.py), and the app's compare view sends the id through that one route (fichero/fichero/Models/CompareReadersStore.swift `pick`; fichero/Tests/Unit/general/Models/CompareViewTests.swift, fichero/Tests/Unit/general/Models/CompareReadersStoreTests.swift). Not built: the pick inside the Segments pane's Compare mode, and the typed reading field in the view.
- `source.compare.pick-is-a-training-line` — **[OK]** (#5900; built, engine only, no API change; `training/kraken_set.py` `line_makers`, `training/line_key.py`, `bakeoff_lines.stage_dataset(person_keys=…)`, which drops them itself before writing anything (the key is the page picture's bytes plus the polygon, so it matches only when the bake-off stages the ORIGINAL page pictures the person's set was made from); the manifest's `lines_typed_by_a_person` / `lines_chosen_by_a_person`; the dropped count is the bake-off's `left_out["also_a_persons_line"]`) a line whose counting reading a person chose or typed is a line a person
  checked, so it is a training line with `checked_by_person` true. The Kraken set made from the person's own readings (teacher `person`,
  `training/kraken_set.py` `PERSON`) takes it with no other step, which EXTENDS that teacher: today it takes the lines whose counting
  reading a person *made*; it also takes those whose counting reading a person *chose* among machine readings (the choice record,
  `source.reading.chosen-is-worked-out`), and its manifest counts chosen and typed separately, both as the person's and never with a model's
  (`compute.tune.bootstrapped-data-is-marked`). The bake-off's staged lines (`compute.tune.bakeoff-reads-become-training-lines`)
  are the other source and stay marked as a model's reading. **Dedupe:** both carry a `line_key`, the SHA-256 of the page image's
  bytes and the line's polygon rounded to whole pixels; when a line is in both, the person's is kept and the bake-off row is dropped
  before staging, and the count says how many were dropped. *Test (the first two green on the M4; the staging test `test_staging_drops_the_lines_a_person_already_checked_and_says_so` unrun):*
  `test_compare_pick_5900.py::test_a_pick_is_in_the_persons_training_set_and_a_model_reading_is_not` and `::test_a_line_in_both_sets_is_counted_once_as_the_persons`.
- `source.compare.segments-mode` — **[PARTIAL]** (#5900; the app, after the engine and the tool) the Segments pane has a Compare
  mode beside its existing modes (a toggle in the pane's toolbar, remembered with the pane's state): a list of the page's
  lines, each row the line's picture (from the answer's `picture`), then one column per reader with that reader's text, the
  reader's label as the column head, and the line's pick. Where the readers agree the row is quiet (one tone, "agreed"); where
  they differ the differing words are marked in each column, using the answer's `variants` (the same marks as the Reader's
  disagreement lens, not a second palette), and the row is raised. Clicking a reader's text is the pick (the row then shows it as
  the person's reading, with the pick's undo); a field at the end takes a typed reading (the existing correction). ↑/↓ move
  between lines, ⌥↓ goes to the next line that differs, ⏎ confirms the highlighted reading and moves on, and a filter
  shows only the lines that differ. A line one reader read shows its one column. The view reads the engine's answer and
  holds no logic of its own (the architecture rule: logic in the engine; an observable store). Empty states say what is
  missing in one sentence ("one reader: nothing to compare", "no readings on this page yet"). *Accessibility:* each cell is an
  element reading "<reader>: <text>", a row announces "readers agree" or "readers differ", and the pick is a button
  per reading. *Tests:* the store (rows from an answer, the filter, next-differing, a pick calling the route once) and
  the identifiers, in test, when built: `CompareReadersTests`. Built: the compare view itself, rows with one text per reader, the differing words, Only lines that differ, the keys (down, Option-down to the next that differs, Return to use a reading) and the one-sentence empty states (fichero/fichero/Views/Onboarding/Stages/CompareReadersView.swift, fichero/fichero/Models/CompareViewModel.swift; fichero/Tests/Unit/general/Models/CompareViewTests.swift, fichero/Tests/Unit/general/Models/CompareKeysTests.swift), opened from Set Up's Try only. Not built: the Compare mode toggle in the Segments pane, the line's picture in each row, and the typed reading field.
- `source.compare.ways-in` — **[PARTIAL]** (#5900) the same view opens from a page's Inspector (a "Compare Readers" button in
  the page's Readings section, with the number of readers: absent with fewer than two) and from Set Up's Try (a page row of
  a Read comparison opens it for the Try's candidates, `source.compare.try-candidates-same-shape`); both open the Segments
  pane's Compare mode on that page (or the Reader's diff lens, when the person has the Reader open), never a new window kind.
  The Try's door is read-only, as above. *Tests:* the door's availability rules in the Swift store test. Built: the Set Up Try's door, offered with two or more candidates and opening the compare view on the try's page (fichero/fichero/Views/Onboarding/Stages/SetupStageSamples.swift `StageCompareDoor`; fichero/Tests/Unit/general/Views/Onboarding/StageCompareDoorTests.swift). Not built: the Compare Readers button in the page's Inspector, and opening the Segments pane's Compare mode instead of the try's own window.

### Box colour and the segment hierarchy (ruled 2026-10-04, #5426, #5463)

This section owns what a segment box's colour means and how a child shows as its parent's child,
on every surface that draws or lists segments: the Preview image and PDF page, the Segments list
and strip, and the Reader. `layers-on-the-source.md`, `preview-surface.md` and `reader-view.md` link
here rather than restating it.

**The ruling (maintainer, 2026-10-04).** Colour is defined by the REGION. Each region has its own
hue. Inside a region, its lines are shaded as a gradient along the reading order of the working
pass, so the order reads at a glance. Nothing is coloured at random. Words are children of lines,
as lines are children of regions and letters are children of words, and each must be seen to be its
parent's child. This settles the disagreement between this spec's region colours (#5200, with an
open "by type" question) and `layers.colour.pane-chooses-meaning` (#5426, the pane chooses, reading
order by default): the colour means the region and its shade means the order. No pane switch picks
another meaning. Who made a box and how sure it is keep their existing marks (dashed stroke for a
model's unconfirmed or uncertain box, `layers.state.drawn`), not the colour.

**Today (read 2026-10-04).** `RegionColours.tones` finds a segment's region by walking up to its
nearest `region` ancestor, "else its topmost ancestor, else itself". A line with no region is
therefore keyed by its OWN id, and `RegionColours.paletteIndex` hashes that id (FNV-1a) into the
twelve-colour palette, so each region-less line gets an unrelated colour. On a page where every
line is its own region (a Kraken page), every line gets an unrelated colour. Lines then alternate
two tints in as-written order (`boxIndex`), not in a reading order. The image overlay draws this
(`DocumentOverlayView.drawBoxes` via `SelectionStyle.regionColour`). The SwiftUI canvas
(`OCRGeometryOverlay`) strokes every box in the accent colour. When a page has words, only the
words are drawn (`OCRGeometry.displayIndexedBoxes`), so their lines and regions vanish.

**Built 2026-10-04 (the colour, not the hierarchy).** `RegionColours.tones` assigns each region a hue in
the order the reading order reaches it, gives region-less segments the page's one implicit region, and
shades a region's lines from full strength to 0.45 along the order; the hash (`paletteIndex`) and the
two-tint alternation are deleted. ONE colour path (#5467 part b): `SelectionStyle.regionColour(tone)` colours
the image overlay (`DocumentOverlayView.drawBoxes`), the SwiftUI canvas (`OCRGeometryOverlay`, its accent
stroke deleted), the PDF page (`applyOCRBoxes`, `PDFShapeAnnotations`, their teal deleted) and the
Inspector's region rows (`ArtifactRegionsSection`, whose `RegionPalette` keyed by box index is deleted;
each row takes the tone of the box the Preview draws, by `BoxKey`). The order is the working pass's
as-written order (`boxIndex`) on every surface: the Preview holds no `ReadingOrderStore`, so a named order
chosen in the Segments pane does not yet reshade the boxes (a `ponytail:` in `SegmentDisplay.geometry`).
Artifact geometry, which has no regions, is drawn in the plain accent. A region's own set colour is not built.

**Built 2026-10-05 (the hierarchy, A, #5426).** `SegmentHierarchy` decides how each level is drawn from the one
tone: a region at full strength with a faint wash (0.06) and a thin outline, a line at 0.8 of its shade, a word
at 0.55 and a letter at 0.4, words and letters as half-width hairlines -- so every child is lighter than its
parent. `OCRGeometry.displayIndexedBoxes` now returns every level (the words-only ladder is deleted), and each
drawn box carries its `parentSegmentId`. The image overlay (`DocumentOverlayView.drawBoxes`), the SwiftUI canvas
(`OCRGeometryOverlay`) and the PDF page (`applyOCRBoxes`, `PDFShapeAnnotations.look`) draw it; only the finest
level drawn sets its reading inline. A selection lights its children, shows its ancestors at full strength and
dims the rest (`SegmentHierarchy.emphasis`; on the image from the selected boxes, on a PDF page from its one
selected box). The Segments list nests (`SegmentsPane.outline`, `SegmentOutlineRow`): a region row open on its
lines, a line closed on its words, each row with its box's swatch; the strip and grid carry the swatch. The
Reader's text rules each region's block of lines down its leading edge (right for RTL, top for a vertical
page) in the region's hue, the app sending the palette NAME (`ReaderRegionRules`, `window.fichero.showRegions`,
WebKit's `-apple-system-<name>`). The image page's "What to show" menu lists each region's gradient swatch and
says the shade is the reading order. Pinned by `SegmentHierarchyTests` (through `SegmentStore`),
`ImportedPageDrawsItsBoxesTests` (the hosted pane lists 4 regions and their 12 lines) and
`test_reader_region_rules.py`. Not built: the Reader's Lines mode and a highlighted word in the region's hue;
the PDF page's menu legend; a selection's lighting on the SwiftUI canvas has no caller passing a selection yet.

**The design.**
- *A region's hue.* Regions take palette hues in the order the working pass reads its regions: the
  first region takes the palette's first hue, the next the second, and so on, wrapping after twelve.
  The same page always looks the same, neighbours differ, and a page of one-line regions reads as
  hues stepping down the page in order, not as a scatter. A region's own set colour (above) replaces
  its ordered hue.
- *Lines with no region.* The lines of a page that have no region ancestor are one implicit region:
  the page's own. It takes its hue like any region, at the place its first line has in the reading
  order, and its lines take the gradient along that order. A word or letter with no line is graded
  the same way inside its nearest ancestor, else inside the page's implicit region.
- *The gradient.* Inside a region, the first line in reading order is drawn at the hue's full
  strength and the last at a lighter strength (about 0.45), with the lines between them evenly
  spaced. A region with one line draws it at full strength. The reading order is the working
  pass's: the order the pane has chosen when it has one, else the page's as-written order. A line
  moved in the order changes shade, and a line out of order breaks the run and stands out. The
  shade is a strength of the same system colour, never a new RGB, so Light, Dark and Increase
  Contrast still adapt.
- *Children as children (recommended).* A child takes its parent's colour: a word takes its line's
  shade and a letter its word's. Each finer level draws INSIDE its parent and lighter than it: the
  region as a faint wash of its hue with a thin outline, its lines as thin outlines in their shades,
  and words and letters as hairlines in their line's shade. A finer level never hides its parents:
  a page with words still draws its lines and regions under them. Selecting a parent lights its
  children and dims what is outside it; selecting a child shows its parent's outline at full
  strength. The pane's "What to show" menu carries a legend: each region's swatch with its gradient,
  and one line saying the shade is the reading order.
- *The same hierarchy in lists and text.* The Segments list and strip group rows by region: a
  region row carries its swatch, its lines are indented under it with their shade, and a line
  discloses its words. Today the list shows one level at a time and opens the next by
  drilling in (`ReadingOrderList`, `SegmentsPane.asWritten`). The Reader marks each region's
  block of lines with a rule in the region's hue down its leading edge, and a highlighted word,
  line or region uses the same hue.

Prior art: Transkribus and eScriptorium draw regions and the lines inside them together, colour
regions by role, and light a region's lines when it is selected. Aletheia nests PAGE elements by
level with a colour per element type and lets the user choose which levels to show. All three keep
a parent's outline visible under its children. This design keeps the nesting and takes the colour
from the region instead of the role.

- `source.editor.colour.stroke-per-level` — **[PROPOSED]** (#6738; open choice for the owner: the stroke table below,
  as proposed, or a different weight and dash for each level) regions, lines, baselines, words and characters are
  all drawn solid today, so the hierarchy is hard to read. Proposed: a region a 2.5 pt solid stroke with a faint
  fill tint and a small corner label with its type; a line a 1.5 pt solid stroke, no fill; a baseline a thin
  solid line, not a box, with small end ticks; a word a 1 pt dashed stroke; a character a hairline dotted stroke.
  The colour per level stays, and is not the only cue: weight and dash carry the level too, for accessibility.
  Focus on selection: a selected region shows its lines and words at full strength and everything outside it
  fades; a selected line fades its sibling lines. Detail by zoom: words draw only once zoomed in enough to read
  them, characters closer still. The What to Show switches (`source.editor.two-switches`, #6674) keep deciding
  each level's visibility. *Not built.* Tests owed: each level's stroke style from the overlay model; the fade on
  selection; the zoom thresholds.
- `source.editor.colour.region-hue` — **[PARTIAL]** (#5426) every region on a page is drawn in its own
  palette hue, a fixed hash of the region's id (owner 2026-11-08), so deleting or adding another region
  never recolours it; two regions can share a hue (the palette has 12); its lines, words and letters take that
  hue; a region's set colour replaces it. The Segments list's swatches and the Reader's region rules take
  the same tone (2026-10-05). Built and pinned by `RegionColoursTests` and
  `BoxColourThroughTheStoreTests` (through `SegmentStore` and `SegmentDisplay.selected`); not yet seen in
  the app, and the set colour is not built.
- `source.editor.colour.reading-order-gradient` — **[PARTIAL]** (#5426) inside a region, lines are shaded
  from a lighter strength (the first line) to the hue's full strength (the last), light to dark (owner 2026-11-10), along the working pass's reading order (the
  pane's chosen order, else as written); moving a line in the order changes its shade. Replaces the
  two-tint alternation. Built on the as-written order and pinned by `RegionColoursTests` (a reordered
  order moves the shade); not yet seen in the app.
  *Note 2026-11-17 (#6422, "shading by reading order does not work well"):* the Preview shaded along the pass's as-written order (`boxIndex`) whatever order the lists showed, so a reorder or another order never reshaded the page or its numbers. The order list now hands the order it shows to `SegmentStore.showOrder` as one sequence (each region, then its lines, `ReadingOrderStore.fullSequence`, one read per region), and `SegmentDisplay` shades and numbers along it; pinned by `ReadingOrderStoreTests.theOrderShownAsOneSequence` and `PassShownIsPickedTests.theOrderShownReshades`. Not seen in the running app; with two lists open, the last to load or move sets it.
- `source.editor.colour.never-random` — **[PARTIAL]** (#5463) no colour is random: the same page draws in
  the same colours every time, across launches, and no line is coloured apart from its region. Only a
  REGION's hue comes from its id (a fixed hash, `colour.region-hue`); a line or word takes its region's.
  Built and pinned by `RegionColoursTests` (renaming a region re-hashes that region only) and `BoxColourThroughTheStoreTests` (the Inspector's row is the Preview box's colour); not yet
  seen in the app.
- `source.editor.colour.regionless-lines-are-one-region` — **[PARTIAL]** (#5463) lines with no region
  ancestor are one implicit region of the page: one hue, always the palette's first (hue 0), with the gradient along their reading order. Built and pinned by `RegionColoursTests` and
  `BoxColourThroughTheStoreTests`; not yet seen in the app.
- `source.editor.hierarchy.children-drawn-as-children` — **[PARTIAL]** (#5426) a child draws inside its
  parent, in its parent's colour, lighter than it; showing words or letters never hides the lines
  and regions they belong to; selecting a parent lights its children, selecting a child shows its
  parent. Built 2026-10-05 on the image, the PDF page and the SwiftUI canvas, pinned by
  `SegmentHierarchyTests`; not yet seen in the app.
- `source.editor.hierarchy.legend` — **[PARTIAL]** (#5426) the pane's "What to show" menu shows each
  region's swatch with its gradient and says that the shade is the reading order. Built 2026-10-05 on
  the image page (`RegionColours.legend`, `SelectionStyle.regionLegendSwatch`); not on the PDF page, not
  yet seen in the app.
- `source.editor.hierarchy.segments-list-nests` — **[PARTIAL]** (#5426) the Segments list and strip show
  the same hierarchy: lines indented under their region's row with its swatch, words disclosed under
  their line, each row in the colour its box is drawn in. Built 2026-10-05 for the list (pinned by
  `SegmentHierarchyTests` and the hosted pane in `ImportedPageDrawsItsBoxesTests`); the strip and grid
  carry each picture's swatch but stay one level; not yet seen in the app. The page's Order tab in the
  Inspector nests the same way (#5505), and every row on both reads "Line 6 · its words": a read line
  keeps its number, and an unread one's help says to type it with Correct This Line or read the page
  again (`SegmentsPane.rowLabel`, `rowHelp`; `SegmentsPaneTests.rowLabels`). Lists gathered across pages
  (a hand's, a sign's, matches) stay unnumbered.
- `source.editor.hierarchy.reader-shows-regions` — **[PARTIAL]** (#5426) the Reader marks each region's
  block of lines with its hue, and a highlighted word, line or region is drawn in that hue. Built
  2026-10-05: the Reader's text rules each block (`ReaderRegionRules`, `test_reader_region_rules.py`).
  Still owed: the highlight in the region's hue, and the Lines mode; not yet seen in the app.

Easy editing in the Preview (owner, 2026-10-26: the Preview has no create, delete or edit of a segment, joining is hard, and so is making a new one)
- `source.editor.preview-crud` — **[PARTIAL]** (#6181) in the Preview's Edit Segments mode (#5114) a person creates a segment, deletes the selected one and edits its shape and its text; each is one audited, undoable action through the engine's segment actions, and the page does not reload as a whole. Test (planned): `PreviewSegmentCrudTests` under fichero/Tests/Unit/general/Views/Source/. Built: in the Preview a person makes a segment (`handleBoxDraw` and the Shape tool, one `segment.create`; fichero/Tests/Unit/general/Views/Preview/DrawTargetTests.swift, fichero/Tests/Unit/general/Views/Preview/PreviewMakeNewSegmentTests.swift), deletes the selected ones as one `segment.delete` batch (fichero/Tests/Unit/general/Views/Preview/PreviewRegionDeleteTests.swift), reshapes one with `segment.update` and types its text in its popover (fichero/fichero/Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreviewMac+SegmentEdits.swift). Not built: the planned crud test file, and a test that the page does not reload as a whole; not seen in the running app.
- `source.editor.join-is-easy` — **[PARTIAL]** (#6182) with two or more neighbouring segments selected, one press (a button and a keyboard shortcut) joins them in reading order, with no need to group them first; across different regions it refuses in words and changes nothing; one undo takes it back (builds on `source.editor.join-group`). Test: fichero/Tests/Unit/general/Views/Source/SegmentJoinTests.swift (4 tests, passing 2026-11-17). *Built (2026-11-13, 6cf977639):* Segment › Join (⌥⌘J) and Join in a row's menu (`SegmentVerbMenu`), enabled for two or more selected, one `segment.merge`, one ⌘Z. *Superseded:* across regions the owner ruled the lines move into the first line's region and join (`segment-editor.merge-lines`, ui/segment-editor.md), so the refusal applies only to the Reader's Backspace join. *Not seen* in the running app; no toolbar button beyond the menus.
- `source.editor.make-new-in-the-preview` — **[PARTIAL]** (#6183) in the Preview one gesture (drag a box, or click along a baseline) makes a new segment of the kind last used, selects it and leaves it ready for text; no mode or dialog first; Escape cancels; one undo removes it (builds on `source.editor.draw-shapes`). *Built:* the box gesture (`handleBoxDraw`, ⌥-drag from empty page in Select, the owner's ruling of 2026-11-26: the lasso is ⌃-drag) makes a region (a baseline across its middle when the last kind drawn was a line), then selects it and opens its popover for text; Escape mid-drag makes nothing. A click-along-a-baseline gesture with no tool is not built. Test: fichero/Tests/Unit/general/Views/Preview/PreviewMakeNewSegmentTests.swift.
- `segment-editor.tie-page-text-to-lines` — **[GAP]** (#5558; owner 2026-11-13; app, the engine tie is built: `source.job.tie-text-to-lines`) a "Tie Page Text to Lines" command in the segment editor, in the Source pane and in the page's context menu runs the same tie for the page or pages shown, now, for when a person wants it at once or the automatic tie was skipped (a page read whole and then segmented is tied by itself, but only when a rough reader was installed and a reading was eligible). One press queues the one tie job per page (the same job subject as the automatic one, so a page already waiting is not tied twice); the whole press is one undo (every line's tied stretch is an undoable action under one run); the result shows its counts, tied, doubtful and untied (`GET /api/check/runs/{id}`), and a page with no page reading or no lines says so in words and changes nothing. Test (planned): a Swift test of the command, not written yet.
- The CRUD, select-all, mode-gate and marquee-grain behaviours for #6413 and #6412 (owner 2026-11-08) are under "CRUD on every surface, no mode gate, nothing lost" below (folded in 2026-11-30); they build on `source.editor.preview-crud`, `source.editor.make-new-in-the-preview`, `source.editor.draw-shapes` and `source.editor.selection-shared` here and change none of them.


Text orientation (owner request #7108)
- `source.segment.text-orientation` — **[PARTIAL]** (#7108; built: the model and API, the formats, the upright crops and baseline, the app's `Segment.orientation`, the Inspector row and Rotate 90° in Edit › Segments ▸; not built: a Custom… entry as its own menu item, since the row's free-text field takes any angle) a line or a region has a **text orientation**: the degrees clockwise the text is turned from upright, a float, where 0, 90, 180 and 270 are the common values and any other number is allowed. It is NOT the reading direction (`source.dir.per-segment`): `direction` says which way the text runs in its own frame (a vertical script is `ttb`), and orientation says how that frame is turned on the page, so Latin text on a spine label turned 90° is `ltr` with orientation 90, not `ttb`. A line states its own orientation or inherits its region's (the nearest ancestor that states one; none anywhere is 0). Parts, each its own commit and test:
  - *Model and API:* `Segment.orientation` (`float | None`, None = not stated), kept in every version snapshot and restored by undo; `segment.update_many` takes `orientation` (a number, taken modulo 360 into [0, 360); a non-finite number is refused with 422) on a line or a region and refuses it on any other kind; the segment read returns it, and `effective_orientation` returns the inherited one. It is written through the actions door, so one ⌘Z undoes it. *Tests:* `fichero-server/tests/unit/api/test_segment_orientation_7108.py`.
  - *Formats:* the file carries the angle that corrects the turn, its negative in (-180, 180]. PAGE XML: `TextRegion/@orientation`, and `@readingOrientation` is added to it on read (the two angles add); `TextLine` has no `orientation` in the schema, so a line's turn is written in its `custom` as `fichero-orientation {degrees:90;}` (clockwise, as the model holds it) and read from there or from an `orientation` a producer wrote. ALTO: `TextBlock/@ROTATION` (degrees the content is turned counter-clockwise, applying to the lines inside it); a line with no block of its own puts it on the block invented around it, and a line whose turn differs from its real block's is a reported loss, since ALTO's `TextLine` has no ROTATION. *Tests:* `fichero-server/tests/unit/formats/test_orientation_formats_7108.py`.
  - *Recognition:* a line whose effective orientation is not 0 has its crop turned upright (by that angle, counter-clockwise) before the model sees it, and `proposed_baseline` for it is returned in the page's frame, following the rotation. *Tests:* `fichero-server/tests/unit/llm/test_upright_crops_7108.py`.
  - *Reader and inline text:* the Reader and the inline text lay a rotated line's text out upright; the rotation is a property of the page image and never turns the reading text. Nothing in the Reader or the inline text turns text today, and the app model carries `orientation` without reading it there. *Tests:* `orientationNeverTurnsText` in `fichero/Tests/Unit/general/Views/SegmentOrientationFormTests.swift`.
  - *App:* the Inspector's line and region form has an **Orientation** control beside Direction with 0°, 90°, 180°, 270° and Custom…; a **Rotate 90°** verb on a selected line adds 90 to its orientation (modulo 360) as one undoable edit. *Tests:* `rowSendsTheNumber`, `customAngle`, `rotate` and `rotateRefusals` in `fichero/Tests/Unit/general/Views/SegmentOrientationFormTests.swift` (run on the check runner).


## Test matrix

The click-around leg matters most here, on the Mac, the iPad and the iPhone. Filled for the
"reading before editing" block as each behaviour landed (2026-09-27); the editor's own rows are
still owed.

| Behaviour | Unit | Click-around | Notes |
| --- | --- | --- | --- |
| `source.app.one-segment-store` | `SegmentStoreTests.swift` (7) | not needed | A second store is a source-level fact, not a screen one; the unit test that one document's entry is replaced and no other is what a second store breaks first. |
| `source.app.index-is-the-engines` | `SegmentDisplayTests.swift` (8) | **needed** | Only a screen shows that a placeholder box is invisible AND that clicking the box after it still edits the right line. The unit tests pin the addresses; a person has to confirm the hit-testing quirk at the page's top-left corner. |
| `source.app.edits-name-the-chosen-pass` | none yet | **needed** | Unbuilt. The test is "change the shown pass, edit, and the edit lands on the pass you were looking at". |
| `source.app.curated-pass-stays-on-top` | `DrawingOrderTests.swift` | **needed** | The unit test pins the ranking; the screen leg is "run a machine pass over a page you have corrected and your boxes stay". |
| `source.app.overlays-draw-from-the-seam` | `SegmentDisplayTests.swift` | **needed, and it is the whole acceptance** | The claim is "a page looks the same before and after", which no unit test can make. Image and PDF, on each platform. |
| `source.app.segment-events-patch-in-place` | `SegmentStoreTests.swift` (8 new) | **needed** | The unit tests pin the decision; the screen leg is "edit a line in one window and watch the other window's box change without the page flickering" — a wholesale reload is visible as a flash and nothing else catches it. |

Engine-side rows filled 2026-09-27 (`source.textedit.*`'s first three, plus `stale-keeps-your-words`;
the click-around leg is still to be filled at approval):

| Behaviour | Engine primitive | Test |
|---|---|---|
| `reader-shows-segments` | `document_text()` | `test_textedit_engine_primitives.py::TestReaderShowsSegmentsUsesTheWorkingPassAndNamedOrder` (follows the working pass and order) + `test_textedit_reader_blocks.py` (9 tests across `TestOneDirectionIsOneBlock`, `TestADirectionChangeStartsANewBlock`, `TestNonOrientableValuesNeverMerge`, `TestRegionGrouping`: region/direction packaging, boustrophedon one-block-per-line, follows-baseline/alternating never merge) |
| `typing-is-a-new-reading` | `representation.create` + `provenance_kind_from_ctx` | `test_textedit_engine_primitives.py::TestTypingIsANewReadingSetsTheMakerFromContext` (4 tests: human, workflow, refused client-supplied maker, earlier reading unchanged) |
| `return-splits-the-line` | `segment.split` | `test_textedit_engine_primitives.py::TestReturnSplitsTheLineSegmentSplitPrimitive` (2 tests: independent anchor + reading_span per part; no caret-to-geometry mapping exists) |
| `stale-keeps-your-words` | `representation.create` `expected_counting_id` → 409 (decided 2026-09-28 by the lead as a default) | `test_stale_keeps_your_words.py` (3 tests: stale write writes nothing and names what counts; Keep Mine against the new basis lands; no token = today, a token without a segment refused) + `test_textedit_engine_primitives.py::TestWithoutTheTokenTwoCorrectionsBothLand` |
| `backspace-joins-in-reading-order` | `segment.merge` | `test_segments_write_actions.py::TestMergeRefusesAcrossRegions` (3 tests: two different regions refused, one region + one no-region refused, same region still merges) |

## Open questions

**Answered** (source/source-model.md Rulings 2026-09-19 item 18 + Still open 1 (approved 2026-09-27)): Segments pane approved, built with slice 13. Most were ruled on 2026-09-19: see "Rulings of 2026-09-19" and "Still open" in
`source-model.md`. #5114 and #5115 are answered; see Rulings.

**Ruled (maintainer, 2026-10-05): the hierarchy is shown nested, inheriting, lighter (A).** Every
level shows at once, each inside its parent and lighter than it; selecting a parent lights its
children; the Segments list indents lines under their region; the Reader marks each region's block
with its hue (#5426). Region hues stay assigned in region reading order (the built default; the
maintainer may revisit fixed per-region hues). The options weighed are kept below for the record.

**Weighed (2026-10-05): how the hierarchy is shown** (#5426, "Box colour and the
segment hierarchy" above).
- **Recommended, A: nested, inheriting, lighter.** A child takes its parent's colour and is drawn
  inside it, lighter and thinner: region as a faint wash and outline, lines as thin outlines in their
  gradient shades, words and letters as hairlines. Every level shows at once; selecting a parent lights
  its children. The Segments list indents lines under their region; the Reader marks each region's
  block with its hue.
- **B: one level at rest, the parent on demand.** Only the finest level shown is drawn at rest, as
  today; a parent's outline appears when a child is hovered or selected, and a region's lines light
  when it is selected (Transkribus's habit). Calmer on a dense page, but the structure is not seen at
  a glance.
- **C: level by stroke, not by tint.** Every level keeps its region's full hue and differs by stroke
  instead: region dashed and wide, line solid, word dotted. Strong in Increase Contrast, but it
  competes with the dashed stroke that already means "a model's box, not yet confirmed".

A smaller choice inside A: region hues assigned in region reading order (recommended: the same page
always looks the same, and neighbours differ) or kept by a stable hash of the region's id (a region
keeps its hue when another region is added, but colours look arbitrary).

**Ruled (maintainer, 2026-10-05, #5467): one canonical page.** A page has one canonical model;
artifacts and outputs are brought into it and tied back to its segments (regions, lines, words,
letters). Drawing, the Segments list and the Reader all read that one page; focusing an artifact
shows that artifact's pass within the page model, and all three follow it together. How each kind
of artifact comes into the page model is not yet thought through (the maintainer: the workflows are
probably not good yet at producing page-model data); an audit and a spec section come first, before
code.

**Weighed (2026-10-05): a focused artifact and the other surfaces** (#5467). When you
click an artifact in the Inspector, should the Segments list and the text follow that pass too, or only
Preview? Today only Preview follows it (the 2026-08-27 ruling); the Segments list and the Reader keep
the page's working pass, so the page can show one pass's boxes beside another pass's list.

**Open (from the app slice's build notes, #4954; folded in 2026-11-30): should a PDF page take the image
path's frame gate?** Over an image, boxes are drawn only when the image on screen is the one they were
measured on (`geometryFrameMatchesDisplay`); the PDF page draws its boxes with no such check. Default taken
when the slice was built: no change.

**Open (from the UX-wiring audit of 2026-09-27; folded in 2026-11-30): letterforms: inside Signs, or
their own section?** Today the Inspector shows a character's letterform read-only inside the Signs
section (`fichero/fichero/Models/InspectorSigns.swift`) and nothing in the app describes one
(`source.letterform.*` in `readings-and-apparatus.md`).

**Open (from the PDFKit reading of 2026-09-27; folded in 2026-11-30): Square, Circle and Ink on PDF
import.** They arrive as highlights over their rectangle
(`fichero-server/src/fichero_server/importers/pdf_annotations.py`). The applied default is no such
mark kinds "until asked for"; whether an imported box, oval or freehand stroke should stay a
highlight until then is the owner's to say.

**From the CRUD spec folded in on 2026-11-30** (its two questions, each with the manager's ruling of 2026-11-30, which the owner may change):

1. **Ruled** (manager 2026-11-30; the owner may change it): as written: each chord stands only if `MenuShortcutUniquenessTests` and the system-chord audit accept it. The proposed chords (⌥⌘A outside the Reader, ⌥⌘N, ⌥⇧⌘N, Edit Shape's free chord, Split's ⌥⌘S, Run next step's ⌥⌘⏎) stand only if `MenuShortcutUniquenessTests` and the system-chord audit accept them; a collision picks another chord, never a second meaning for one.
2. **Ruled** (manager 2026-11-30; the owner may change it): it stays a tool-bar state; handles on any selection are later, as recommended. Whether Edit Shape stays a tool-bar state or becomes handles that appear on any single selection with no tool at all (recommended later, once a drag on a selected shape is told apart from a pan).

**Open (2026-11-30, from the fold): a verb that cannot apply, absent or grey?**
`source.editor.segment-verbs-are-the-same-everywhere` (#6476, owner 2026-11-10) says "A verb that cannot apply to
the selection is absent, not greyed (the menu shows only what can be done)". Issue #6511 asks for Split, Edit
Points and Rename on the Segments bar as visible buttons, grey when they cannot apply, and calls itself an
exception to that sentence. Both are kept as written and no behaviour line states the exception. The owner says
whether the Segments bar's buttons are the one exception (a line for #6511 is then owed, and the sentence stays
true for menus) or the sentence changes.

**Open (2026-11-30, from the fold): no mode, or three modes?** `source.editor.segment-focus` (ruled 2026-10-04,
#5114: "no new mode") and `source.editor.no-mode-gate-selection-is-the-edit-state` (#6413, owner 2026-11-08: the
verbs act on a selection with no mode first) stand beside `source.editor.preview-has-three-modes` and
`source.editor.toolbar-follows-the-mode` (#6482, owner 2026-11-10: Read, Segments and Image modes, the tool row
following the mode). The build order puts the three modes after the gate's removal (Stage 5) and reads them as
which tools the bar shows, not as a gate on the verbs; the owner says whether that reading is the intended one.

**Open (2026-11-30, from the fold): two ways to say a line is sideways.**
`source.editor.rotate-a-segment-as-one-action`, `source.editor.rotated-segment-reads-upright` and
`source.editor.preview-draws-the-rotated-box` (#6494, owner 2026-11-10) write the anchor's `rotation`;
`source.segment.text-orientation` (#7108, written later) keeps `Segment.orientation`, with its Inspector row,
Rotate 90° and the upright crop. They are in one step (Stage 6). The owner says whether the three #6494 lines are
now notes on the #7108 line (one field) or the anchor's rotation stays a second fact.

**Open (2026-11-30, from the fold): a superseded line still tagged.**
`source.editor.colour-by-id-shade-by-page-order` says of itself that it was superseded on 2026-11-08 by
`source.editor.colour-by-region-shade-within-it` and that its text is kept as written. It is still tagged, so
the build order has to hold it (Stage 3, with the note that it is superseded). The owner says whether the line is
removed.

**Open (2026-11-30, from the fold): the same behaviour in two or three lines.** Kept as they were, because each
has its own issue, tests or scope; the owner says which become notes on the other:
`source.editor.preview-crud` (#6181) and `source.editor.crud-one-action-each-every-door` (#6413);
`source.editor.join-is-easy` (#6182) and the join half of `source.editor.join-group` (#5159);
`source.editor.group-makes-a-parent-from-the-selection` (#6413) and the group half of `source.editor.join-group`;
`source.editor.colour-by-region-shade-within-it`, `source.editor.preview-shades-the-order` and the pair
`source.editor.colour.region-hue`, `source.editor.colour.reading-order-gradient`;
`source.editor.segments-follow-the-page-change-event` (#6574) and `source.editor.order-list-follows-segment-edits`
(#6423); `source.editor.split-and-edit-points-are-audited` (#6482), `source.editor.split-has-a-door` (#6413) and
`source.editor.edits-are-actions`; the by-hand half of
`source.editor.page-level-reading-of-any-level-is-tied-automatically-then-by-hand` (#6458) and
`segment-editor.tie-page-text-to-lines` (#5558); `source.editor.selection-is-shared-without-a-preview` and
`source.editor.selection-shared`. Across specs: `source.editor.paint-fits-a-shape` here and
`segment-editor.paintbrush` in `../ui/segment-editor.md` are one tool described twice; the `source.textedit.*`
lines here and the `reader.edit.*` lines in `editable-reader.md` describe the Reader's line editing twice
(`reader.edit.return-and-backspace`, `reader.edit.one-undo-per-edit`, `reader.edit.someone-elses-edit`,
`reader.edit.a-removed-word-keeps-its-ink` and `reader.edit.no-second-writer` beside
`source.textedit.return-splits-the-line` and `source.textedit.backspace-joins-in-reading-order`,
`source.textedit.a-run-of-keys-is-one-action`, `source.textedit.stale-keeps-your-words`,
`source.textedit.deleting-words-keeps-ink` and `source.textedit.no-second-path`).

**Open (2026-11-30, from the fold): draft lines under an approved header.** The lines under "CRUD on every
surface, no mode gate, nothing lost", "Layout and Reading" and "Engine facts not yet shown" were DRAFT in the
folded spec. This file's Status line is unchanged. The owner says whether the approval of 2026-10-26 extends to
them.

## Rulings

- **2026-10-04 (#5114):** the segment focus is the tool bar the Preview already has; there is no
  new mode. `source.editor.segment-focus` is retagged from what is built.
- **2026-10-04 (#5115):** the Inspector may run the same audited verbs as the Preview (Combine
  stays). The rule: shapes are drawn in the Preview, readings are typed in the Reader, and the
  Inspector shows the selection and may run the same one-path verbs, never a second
  implementation (`source.editor.shapes-in-source-view`).
- **2026-10-04 (#5426, #5463):** a box's colour is its region's hue, shaded along the working
  pass's reading order; nothing is coloured at random; a child is seen as its parent's child. This
  spec owns it ("Box colour and the segment hierarchy"); how the hierarchy is drawn is in Open
  questions.
- **2026-11-30 (history):** `source-survey.md` (survey of the field, 2026-09-19) was folded into the
  owner specs and removed. Held here, in "Prior art / best practices": the field's editing tools
  and what is borrowed from each.
- **2026-09-27 (the maintainer, after the try-out of that day; recorded in the UX-wiring audit):**
  "everything built must be hooked into the UX, systematically." "**The rule from now on**
  (2026-09-27): a slice is not done until one end-to-end test goes through the exact call the screen
  makes, on a real imported file." The tests that do this for the editor and the Inspector are in
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`, played over recorded
  engine answers in `fichero/Tests/Fixtures/segments/`.
- **2026-11-30 (history):** four build notes of 2026-09-27 were folded into the owner specs and
  removed: `build-notes-ux-wiring.md` (the audit of where the app reaches what the engine does: its
  rule is the entry above; each row that was wired since is a `Built` note on the behaviour that
  owns it, in this spec, `readings-and-apparatus.md`, `languages-scripts-signs.md`,
  `segments-and-geometry.md`, `rights-and-access.md`, `formats-and-training.md`,
  `maps-and-georeference.md` and `models-chains-and-projects.md`; its two tables are not kept),
  `build-notes-inspector.md` (its four rulings and its proposal are in "Ruling, the Inspector
  rethought from the archive model"; three of its backlog lines are in "Triaged from the backlog"
  below and the fourth is on `source.inspector.multi-selection`),
  `build-notes-preview-inventory.md` (its six rulings are in "Rulings on the wireframes"; its
  inventory of the controls of 2026-09-27 is not kept) and `build-notes-marks-pdfkit.md` (the
  mapping from a mark to a PDF annotation subtype is on `source.editor.marks`; the SDK inventory is
  not kept).

- **2026-11-30 (history):** `segment-editor-crud.md` ("CRUD on every surface, no mode gate, nothing lost", #6413,
  #6412; a DRAFT companion to this spec, written 2026-11-08 by the spec writer from the owner's dev-build findings,
  the marquee grain finding and the manager's rulings of that day; the review that produced it is
  `agent-work/status/briefs/segment-editor-review-2026-11-08.md`) was folded into this spec and removed. Its
  behaviours are in Behaviors under "CRUD on every surface, no mode gate, nothing lost", "Layout and Reading" and
  "Engine facts not yet shown", unchanged but for one: `source.editor.delete-deletes-the-segment` said what
  `source.editor.preview-delete-removes-segment` says and is now a note on that line. Its intent is the last
  paragraph of Intent; its decisions and rulings are the two sections below; its two questions are in Open
  questions; its forty steps are cut into the stages of the one Build order, where a table maps each old step to
  the steps that hold it now. Its header also recorded: the user manual's "Editing the lines" section gains the
  Edit › Segments ▸ submenu, the context menus and the shortcuts once built; and the focused-pane behaviour
  (#6476) lives in `source/panes.md` as `source.panes.focused-pane-is-plain`.

### Decisions on CRUD on every surface (owner 2026-11-08, DECIDED, after the Fable reviews of 2026-11-08, a working note since deleted)

Folded in 2026-11-30 from the CRUD spec, as written there.

1. **"Segment" is not a level.** The ladder is stroke › character › word › line › region › page; "segment" means any level of it. Every ladder in this spec and its briefs reads so; Step 1.12's parent-kind table follows the ladder.
2. **Deleting a region with lines always asks**: with its lines, lift its lines, or cancel. No door deletes a parent's children silently (Step 1.9's region header Delete included).
3. **In the Reader, ⌘A selects the LINES** of the page as the shared selection; the separate ⌥⌘A is dropped in the Reader (it stays elsewhere as proposed). A focused text field keeps ⌘A for its caret.
4. **Edit Shape takes a free chord** found by `MenuShortcutUniquenessTests`; ⌥⌘E is taken (show or hide zoom controls, `PreviewHeadControls.swift:186`) and is not it.
5. **Reading levels (#6429, 13:10).** As written is the DEFAULT working text, not always: the person compares levels and can change which level is the working text, and the next step reads the working text. The levels are seen side by side: working text | normalised or modernised | translation. The level actions get chords, proposed and checked by the uniqueness rule.
6. **Colour (#6419, #6422, 13:10).** The hue is the REGION's, a stable hash of its id and kind; the shade ramps WITHIN a region by the segment's place in that region's order; the page order shows by the order of the regions. This supersedes the page-wide ramp written earlier on 2026-11-08 and the 2026-10-04 colour sentence of `segment-editor.md`.

### Rulings on CRUD on every surface (2026-11-04 to 2026-11-08)

Folded in 2026-11-30 from the CRUD spec, as written there ("`segment-editor.md`" in them is this file).

- **Owner 2026-11-08 13:10 (#6419, #6422), DECIDED, superseding the manager's page-wide ramp of the same day and `segment-editor.md`'s 2026-10-04 colour sentence ("region hues assigned in region reading order"; `RegionColours.swift`: "no hash of an id picks a colour"):** the HUE is the REGION's, a stable hash of the region's id and kind (regions have colours), never a position or index; the SHADE ramps WITHIN a region by the segment's place in that region's order; the page order shows by the order of the regions.

- **Owner 2026-11-08:** full CRUD for regions and segments, each one audited action with one undo, reachable from context menus on every surface, a menu-bar home, a keyboard shortcut and an icon each; a table of operations × doors checked for shortcut uniqueness.
- **Owner 2026-11-08:** segment verbs act whenever segments are selected; no mode first.
- **Manager 2026-11-08:** the menu-bar home is Edit › Segments ▸, a submenu, not a top-level menu; the same items, shortcuts and icons in the context menus on every surface.
- Inherited from `segment-editor.md`: 2026-10-04 (#5114) no new mode, the tool bar; 2026-10-04 (#5115) the Inspector runs the same one-path verbs, never a second implementation.
- **2026-11-30 (history):** the UX-wiring audit of 2026-09-27 (where the app reaches what the engine does) was folded into the owner specs and removed. Held here, in "Engine facts not yet shown": the two of its rows that still had no screen and no line of their own, `source.reading.shows-its-own-language-and-script` and `source.lang.project-script-is-declared-on-a-screen`. The rows wired since are `Built` notes on the behaviours that own them; the Inspector's and the Preview's rulings of 2026-09-27 are in `segment-editor.md`.

## Triaged from the backlog (2026-10-04)
- `inspector.attributes.entities-as-lozenges` — **[PARTIAL]** (#4422) the Attributes strip shows nothing by default (shipped, c83036b5c); entities as blue lozenges instead of a count row, and user-added attributes (stars, keywords), are still to build.
  Tests: `fichero/Tests/Unit/general/Views/Inspector/DisplayAttributesStripDefaultsTests.swift` (the default). A related idea, not scheduled (#1853): Inspector attributes as a compact list with click-to-view/edit (progressive disclosure).
- `inspector.artifacts-never-404-for-a-selected-folder` — **[BROKEN]** (#5306) the Inspector asks for artifacts only with an id the open library holds, so a selected folder reads an empty list, never 'Couldn't load artifacts 404'; not yet reproduced.
- `inspector.artifacts-grouped-by-kind` — **[GAP]** (#7109; owner 2026-11-28) the Artifacts tab groups a page's artifacts by kind, in this order: **Readings and Transcriptions**, **Layout and Orders**, **Knowledge**, **Exports**, **Other**. Each group is a collapsible section whose heading carries its count; a group with nothing in it is not shown. Each artifact row names its step, its model and its date. The page's orders and its flow continuations are rows of **Layout and Orders**, and a click on one opens the Manage Orders… sheet (`source.editor.orders.managed-in-one-sheet` in `segment-editor-crud.md`), the one editor. Which group a kind falls in is one table (`ArtifactKindGroup`); a kind the table does not name falls in Other. *Test:* `ArtifactKindGroupingTests.swift` (each kind's group; the group order; counts; an empty group is left out; an unknown kind is Other).
- `inspector.reveal-does-not-change-the-subject` — **[BROKEN]** (#4981) clicking a statement in the Inspector reveals its source in the Preview without replacing the Inspector's subject: selection and evidence are two things.
  The entity-focus half of a reveal is `kg.read.sentence-opens-source-highlighted` in `../kg/kg-readable-representation.md`.
- `source.editor.multi-selection-moves-together` **[GAP]** (#5236): with several boxes selected, each shows its marquee without handles, and dragging inside any of them moves the whole set together as one ⌘Z. (Handles only on a single selection landed in 18d1c3b8b.)

- `source.editor.preview-delete-removes-segment` — **[PARTIAL]** (#6419; pinned by `fichero/Tests/Unit/general/Views/Preview/PreviewRegionDeleteTests.swift`) Delete in the Preview on boxes that are all versioned segments is the audited `segment.delete` batch through `SegmentDeleter`, one Cmd-Z, even on a page that also has a result artifact; the artifact-route delete re-reads the segments afterwards so none stays behind. Lines is the only Reader surface with segment rows. Compiled and passing 2026-11-17 (`PreviewRegionDeleteTests`, `BoxKeyIdentityTests`); a selection mixing segments with boxes that have no segment still takes the artifact route for all of it. Not yet seen in the running app. Was also `source.editor.delete-deletes-the-segment` in the CRUD spec folded in on 2026-11-30 (one behaviour, so one line since then); that line read: (#6419; owner 2026-11-08, lane-ie fixing: deleting a segment in the Preview on a page whose shown pass has an artifact removes only its box from the regions artifact (`deleteSelectedRegions` → `ArtifactService.deleteRegions`, `ArtifactService+RegionCuration.swift`), the segment row stays and comes back; only an artifact-less pass takes `deleteSelectedSegments`) Delete in the Preview deletes the SEGMENT on every page: `SegmentDeleter`'s one audited `segment.delete` batch, one audit id, one ⌘Z, the same plan every other surface runs (`source.editor.select-all-then-one-delete`), converting a result-only page first as the other verbs do; the regions-artifact delete is not a door for a segment. In the Reader likewise (manager 2026-11-08): the Lines mode already deletes through `SegmentDeleter` (`ReaderLinesView.deleteLines`); every other Reader segment surface, the strip, Immersive (`Page/Immersive/*`) and `MultiSelectionReaderView`, deletes the SEGMENT through the one item table and `SegmentDeleter`, never only a reading (a reading emptied by typing stays `leftOut`, the text mode's rule, and is not a delete). Acceptance: on a page with an artifact, select two regions in the Preview and press ⌫: the two segments are gone from the Segments pane and the Inspector and stay gone after reopening; one ⌘Z brings both back; the audit shows one row. *Test:* `test_preview_delete_deletes_the_segment_6419.py` (to be written; fails on base), `PreviewSegmentCrudTests.swift` (to be written).
- `source.editor.order-list-follows-segment-edits` — **[PARTIAL]** (#6423, #6419; pinned by `aDeletedSegmentLeavesTheList`) a segment edit made on a page (delete, undo of the delete) makes the reading order list read its level again, so a deleted segment leaves the Order and Segments lists and comes back on undo. Compiled and passing 2026-11-17 (`ReadingOrderStoreTests`); every segment delete (Inspector, Preview, Reader, Segment menu) goes through `SegmentEditRunner`, which posts the change the store re-reads on. Not yet seen in the running app.
- `source.editor.patch-keeps-box-position` — **[PARTIAL]** (#6424; pinned by `testAPatchWithoutABoxIndexKeepsTheHeldRowsPosition`) a segment re-read that carries no `box_index` keeps the held row's place in the pass, so the Preview still draws every box.
- `source.editor.add-region-on-segment-pass` — **[PARTIAL]** (#6426; pinned by `PreviewRegionDeleteTests.marqueesOnASegmentPass` and `marqueeCorners`) Add Region from marquees on a page shown from a segment pass draws one polygon segment per marquee on that pass (`segment.create`, one Cmd-Z) instead of making a regions artifact, which ranked below the working pass and lost the box on the next load. Promoting one marquee on its own keeps the artifact route. Swift not compiled by tests.
- `source.segment.live-during-a-run` — **[PARTIAL]** (#7115) while a recipe runs (find regions, find lines, read), each page's segments reach an open Source pane as soon as the engine writes them, not when the run ends. *Built:* the engine's own conversion of a page (`convert_new_results`) runs its page action with the library, so the change stream carries one `segment.converted` event per page (the page's `document_ids`, the new `pass_ids`, the run's `run_id`), and `SegmentStore.apply` re-reads that one open page. *Not built:* a "working" badge on the page being processed, and the Reader showing each line's text as it is read. *Tests:* `fichero-server/tests/unit/api/test_segments_event_per_page_7115.py` (engine, one event per page); `SegmentStoreTests.testAConvertedPageEventFillsAnOpenPageWithoutAReload` (app, written and not yet compiled, the manager owns the build).
