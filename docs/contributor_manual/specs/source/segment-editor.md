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
- `source.textedit.page-text-has-each-character-once` — **[OK]** (#5148, closed) the Reader shows a page's text once,
  line by line: never the lines one per row and then the same text again joined into one paragraph. Built: where a
  file carries text at region level and at line level, the page's derived text takes the lines and keeps the
  region's own text as a reading of the region (`document_text` in
  `fichero-server/src/fichero_server/api/routes/document/segment_readings.py`). Tests:
  `fichero-server/tests/unit/api/test_page_text_counts_each_character_once.py::test_the_page_text_is_the_lines_once_in_order`,
  `::test_the_served_reader_page_carries_it_once`, `::test_the_regions_own_reading_is_kept_as_its_reading`.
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
  Route: `POST /api/segments/split`.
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
  Route: `POST /api/segments/merge`.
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
  Built (note moved 2026-11-30 from `editable-reader.md`, whose line for this behaviour is now a pointer here): the word
  changes a run caused come back with its one ⌘Z, because the retiring is read from the counting line reading
  (`fichero/fichero/Views/Reader/Knowledge/ReaderTextEditRunner.swift`). Tests:
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift::testARunOfTypingIsOneReadingOneAuditOneUndo`,
  `fichero-server/tests/unit/api/test_a_word_left_out_of_its_line_is_retired.py::test_the_word_the_edit_took_out_stops_counting_and_undo_brings_it_back`.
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
- `source.editor.redo-works` — **[PARTIAL]** (#4957, #4991) after undoing a segment edit, Redo (⇧⌘Z) does it again;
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
  Built (#4991, closed; "Redo of a box move, delete or combine replays by position and can edit a different box"): a
  redo of a first edit on a page's boxes names its box by id, so it edits the box that was edited whatever sits at
  that position now, and is refused when that box is gone. Tests:
  `fichero-server/tests/unit/api/test_segment_corrections_survive_a_rerun.py::TestRedoOfAFirstEdit`
  (`test_redo_moves_the_box_that_was_moved_not_whatever_sits_there_now`,
  `test_redo_of_a_delete_deletes_the_same_box_after_another_delete_above_it`,
  `test_redo_refuses_when_its_box_is_gone_instead_of_editing_another`). Not built: a record that carries no ids
  still replays by position (`::TestCallersThatSendNoIds::test_redo_of_a_record_without_ids_still_replays_by_position`).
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
- `source.preview.what-to-show-always-there` — **[PARTIAL]** (#6010) the **What to show** glyph is on the bar for every page, with or without regions, boxes or annotations: on the placeholder bar of a page still loading, or whose original did not load, it is greyed and its menu says "Nothing to display yet"; it never goes missing. Moved here on 2026-11-30 from the Preview inventory build note, which held its only line. Built: the control is the Metadata button at the end of the Source's bottom bar (Show ▸ moved out of the pane menu, #6741), `whatToShowMenu` in `fichero/fichero/Views/Reader/ReaderToolbar.swift`, greyed with `ToolbarFollowsContent.whatToShowReason` when `SourceShowSwitches.hasSwitches` (`fichero/fichero/Views/Shell/PaneHead/Source/SourceShowSwitches.swift`) is false; the "Nothing to display yet" text is in `fichero/fichero/Views/Shell/PaneHead/Source/SourceShowMenu.swift`. Tests: `fichero/Tests/Unit/general/Views/Preview/LoadingToolbarPresenceTests.swift` (`WhatToShowAlwaysThereTests`: `thePlaceholderFilterMenuIsGone`, `aPageWithNoRegionsStillHasTheImageSwitch`), `fichero/Tests/Unit/general/Views/Shell/PaneOptionsTests.swift::nothingToDisplayYet`, `fichero/Tests/Unit/general/Models/DisabledReasonTests.swift`. Not pinned: that the button is mounted on every bar (the "never goes missing" half); no test checks it, so the line is PARTIAL (was tagged OK citing a test and a symbol that do not exist).
- `source.editor.switches-hide-their-own-layer` — **[PARTIAL]** (#6725, #6520; owner 2026-11-18) in the Preview's What to show menu each switch hides only its own layer, at once, and is kept per pane: Show Bounding Box off draws no segment rectangle, plain boxes included (a segment with shapes keeps its polygon or baseline; the switch is pane-only and starts on, and the pre-#6725 stored value is not read); Shade by Reading Order (pane-only) off draws every line at full strength in its region's hue; the other switches keep their rule (`source.editor.two-switches`). *Test:* `OverlaySwitchesTests` (written: Show Bounding Box, Shade by Reading Order; the other switches have no test of their own yet). Not built (#6520, "Show Bounding Box only on the image Preview, not the PDF page ... Add it to the PDF page Preview"): the switch is read only by the image overlay (`showsBoundingBoxes` in `fichero/fichero/Views/Preview/ImageViewer/Regions/DocumentOverlay.swift`, set from `fichero/fichero/Views/Preview/ImageViewer/Regions/Zoomable/ZoomableImagePreviewMac+Regions.swift`); the PDF page Preview (`fichero/fichero/Views/Preview/PDFViewer/PDFPageWithToolbar.swift`) has Show Regions and Show Lines and no Show Bounding Box.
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
- `source.editor.reshape` — **[PARTIAL]** (#4941, #4992) points can be dragged, added and removed; shapes moved and nudged.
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
  Built (#4992, closed; "A moved box keeps its old polygon and baseline"): a box moved or resized by its rectangle
  carries its outline and baseline with it, undo puts them back, and a box with no outline stays without one
  (`anchor_for(rect, like=...)` in `fichero-server/src/fichero_server/api/routes/document/segment_conversion.py`).
  Tests: `fichero-server/tests/unit/api/test_segment_corrections_survive_a_rerun.py::TestAMovedBoxKeepsItsShape`
  (`test_the_polygon_and_baseline_follow_the_move`, `test_a_resize_scales_the_shape_and_undo_puts_it_back`,
  `test_a_box_with_no_polygon_stays_without_one`).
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
- `source.editor.set-kind` — **[PARTIAL]** (#4941, #6522) the selection's kind (and furniture or text) can be set.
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
  *Correction* for `source.editor.set-kind` (read on disk 2026-11-28; the note above says no menu item calls the verb): `SegmentEdit.set` sends one `segment.update_many` (`fichero/fichero/Models/SegmentEdit.swift`) and is called from the segment attribute menu (`fichero/fichero/Views/Components/SegmentAttributeMenu.swift`) in the menu bar, the row menu and the canvas menu: Kind ▸, Mark as Text and Not Part of the Text. *Tests:* `fichero/Tests/Unit/general/Models/SegmentEditTests.swift`. Not built (#6522, "Mark as Text sits beside Not Part of the Text: make the pair read alike ... Wording and menu placement of the pair"): the menu still has the two buttons under those two names; the flag, its toggle and its one wording are `source.metadata.part-of-the-text-is-shown-and-toggled` in `segment-metadata.md`, which does not cite #6522 yet.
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
  Route: `GET /api/reading-orders/{order_id}/entries`.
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


### CRUD on every surface, no mode gate, nothing lost (#6413, #6412; owner 2026-11-08)

Folded in on 2026-11-30 from the DRAFT companion spec of 2026-11-08 (see Rulings, the history line of 2026-11-30). These lines were DRAFT there, and this file's approval of 2026-10-26 was given before they were written. Where a line or a note below says "Step 1.N", it means a step of that spec's build order; the table at the head of "Build order" says which step holds it now.

- `source.editor.n-marquees-one-audit-one-undo` — **[GAP]** (#6412, #6413; owner 2026-11-08 and lane-ie's run 2026-11-08: boxes drawn as regions ARE kept. The app's flow is one `PUT /api/artifacts/{id}/regions` with `op=add` per marquee, and that route already converts the page and writes SEGMENT rows through `segment.convert_and_edit` (`artifacts.py` `edit_artifact_regions`, "one audited, undoable action per edit"), so three marquees gave three segment rows, three audit rows and three undos. Not a loss; the gap is the grain) adding N marquees at once (▶ on a set of marquees, or New Region over several) is ONE create batch on the page's segment pass through the existing segment path, `segment.create_many` after the page's one conversion when it is result-only, ONE audit row and ONE ⌘Z for the N regions, never N calls and N audit rows; the other way, the regions route (`PUT /api/artifacts/{id}/regions`, whose `_edit_regions_impl` takes ONE edit) taking a list of edits, is named and not taken: that route converts and then writes segments, so the batch through the segment path keeps artifact and segments in step by the same conversion; and the Fable review's note that `segment.create_many` does not place new rows in the as-written order (unlike `segment.create`, `_place_in_as_written`) is part of this step: the batch places each new segment in the page order as a single create does; a single marquee stays one action as today. The Segments store is re-read once after the batch and the N regions are drawn, listed and selected together. Unverified, to reproduce on a scratch library before any claim of loss: a page whose shown pass has a RESULT artifact (not a bare regions artifact), where `RegionEditTarget`'s third clause may refuse or route differently; if regions vanish there it is a separate finding, recorded on #6412 with the steps that show it. Acceptance: draw three marquees and press ▶ once: three segments appear in the Segments pane and the Inspector, the audit shows ONE row naming three, one ⌘Z removes all three; the red test on base shows N adds give N audit rows. *Test:* `test_n_marquees_one_audit_row_6412.py` (not yet written; fails on base: N adds, N audit rows), `PreviewSegmentCrudTests.swift` (not yet written).

- `source.editor.no-mode-gate-selection-is-the-edit-state` — **[PARTIAL]** (#6413; owner 2026-11-08: segment editing and Join show only after the metadata icon and Edit Segments; ruled: available whenever segments are SELECTED. Code: `WindowState.isEditingSegments` gates the menu (`SegmentMenuCommands.swift`, Delete, Join and the attributes `.disabled(!editing)`, "Turn on Edit Segments to change segments"), the Preview handlers (`ZoomableImagePreviewMac+Regions.swift:92, 102, 163, 195`, `+SegmentEdits.swift:85` nudge, `RegionInteractionLayer+Reshape.swift:11`), the PDF page (`PDFPageWithToolbar+SegmentEdits.swift:18`), toggled at `ZoomableImagePreviewMac+Overlays.swift:144`) a selection IS the edit state: select, delete, join, the attributes and nudge act on the selected segments with no mode first, on every surface, and the menu's reason reads "Select segments on the page" and nothing about a mode; the gate is removed at every site above. What remains of Edit Segments is the SHAPE tool, renamed Edit Shape: drawing a new shape by hand and the reshape handles on the selection, a tool-bar state like the markup tools (the 2026-10-04 ruling on #5114: the tool bar, no new mode), never a precondition for a verb; New Region and New Line need no tool. Acceptance: click a region on a fresh page, press ⌫: it is deleted with one ⌘Z and no mode was entered; select two lines, ⌘J joins them; with nothing selected the items are disabled with "Select segments on the page". *Test:* `SegmentVerbsNeedNoModeTests.swift` (to be written; the menu's enabled state and reason as a pure function of selection count with no editing flag; each handler's guard gone), the existing `RegionSelectionTests.swift`. Built: delete, join, the attributes and the nudge act on the selection with no mode, the menu's reason reads "Select segments on the page", and Edit Segments is Edit Shape (fichero/fichero/App/Menus/FocusedCommands/SegmentMenuCommands.swift; fichero/Tests/Unit/general/Views/Preview/SegmentVerbsNeedNoModeTests.swift, fichero/Tests/Unit/general/Views/Preview/SegmentEditingModeTests.swift). Not built: the PDF page still carries the mode flag for its reshape handles, and New Region and New Line with no tool.
- `source.inspector.action-failure-is-shown` — **[GAP]** (#4530; audit 2026-11-27, Views/Inspector read for crashes, swallowed errors and unsafe unwraps; no force unwrap or `try!` found there) a change made from an inspector section that the engine refuses says so on the screen. Today `InspectorHandsSection`, `InspectorEditorialSection` and `InspectorLinksSection` each run `_ = try? await AuditedAction.run(...)` in a private `run(_:_:_:)`, and the same discard is in `InspectorHandsSection` (New Hand), `InspectorNoReadingSection` (Type a Reading), `SegmentInspectorView` (Set Segment) and `ArtifactListView` (Set as Document Content), so a refusal shows nothing. `InspectorRightsSection` (`do/catch` setting `failure` to "Not changed: …", shown in the section) already does this and is the form to extract into the shared runner and adopt in the others. Acceptance: when the engine refuses a Hands attribution, the section shows "Not changed: …". Test owed: the shared runner, with a test that a throwing action leaves that message.
- `source.inspector.failed-load-is-not-empty` — **[GAP]** (#4530; audit 2026-11-27) a section whose engine read fails does not look like a section with nothing in it. Today Signs, Hands, Links, Statements and others load with `(try? await …) ?? []`. Needs a design ruling on how a failed read shows; test owed with it.
- `source.editor.right-click-selects-first-double-click-edits` — **[GAP]** (#6413; owner 2026-11-08. Code: a double-click on a box opens the segment POPOVER, picture large and text (`RegionInteractionLayer.swift:424`, `+SegmentPopover.swift`, `preview.segment.double-click-popover`, OK, #5414), or `onOpenRegion` when none; reshape handles begin only in Edit Segments (`RegionInteractionLayer+Reshape.swift:28`); a right-click shows ONE canvas menu (`ZoomableImagePreviewMac+Regions.swift:180/188` `regionContextMenu`: Add Region…, Clear Selections, New Region from Selection… gated) that neither selects the box under the pointer nor offers a segment verb) with no tool and no mode: a RIGHT-CLICK on a segment selects it first, unless it is already in the selection, which stays, and shows the one item table (`source.editor.crud-one-action-each-every-door`); the canvas menu's items fold into that table (Add Region… is New Region, New Region from Selection… is Group, Clear Selections stays), nothing gated; a DOUBLE-CLICK on a segment opens its EDIT: the shape handles on its box (the reshape guard goes with the gate) and, where the segment has text, its text field in place, the #5414 popover BECOMING that edit state's text field (its Reader row, editable, over the handled box) so one component serves view and edit; `onOpenRegion` stays for a region node with no segment; Escape leaves the edit. Note on `preview.segment.double-click-popover` (OK): its view becomes its edit; not rewritten here. Acceptance: right-clicking an unselected line selects it and the menu offers Join, Split…, Delete and the rest; right-clicking one of three selected lines keeps the three and the menu acts on them; double-clicking a line shows its handles and its text ready to type, no mode entered. *Test:* `SegmentVerbsNeedNoModeTests.swift` (the Step 1.2 test: a right-click's selection rule; the double-click's handles with no editing flag), the existing `RegionSelectionTests.swift`.
- `source.editor.crud-one-action-each-every-door` — **[PARTIAL]** (#6413; owner addition 2026-11-08) the segment editor has full CRUD for regions and segments, each operation ONE audited engine action with ONE undo (Select All: app state; New Region and New Line: `segment.create_many`; Edit Shape and Nudge: `segment.update`; Kind, Direction, Furniture: `segment.update_many`; Join: `segment.merge`; Delete: `segment.delete`, `SegmentDeleter`'s one batch), each ONE Swift component rendered by every door: the Edit › Segments ▸ submenu, the context menus of the Preview's image page AND its PDF page (`Views/Preview/PDFViewer/PDFPageWithToolbar*`, `PDFPageView+OCRBoxes`: the same table, New Region, New Line, Split, Join, Delete and the attributes on a PDF page's boxes, its gate at `PDFPageWithToolbar+SegmentEdits.swift:18` removed with the others), the Inspector, the Segments pane and the Reader's lines, one keyboard shortcut and one icon each, as the table in `agent-work/status/briefs/segment-editor-review-2026-11-08.md` lists them (shortcuts proposed: ⌥⌘A Select All Segments outside the Reader, where ⌘A is it (decision 3); ⌥⌘N New Region; ⌥⇧⌘N New Line; Edit Shape a free chord found by the uniqueness test, not ⌥⌘E (decision 4); ⌘J Join as today; Delete has ONE keyed home, Edit › Delete ⌘⌫ (`ui/menus-and-commands.md`, the item verbs' Delete), the Segments submenu's Delete carries no second chord and ⌫ on a surface stays the existing routing rule, text first; the uniqueness test decides every chord); a disabled item says why under it, as Page › Segments already does. Acceptance: ONE item table (not a count: Split, Run the next step, Correct This Line… and Create Named Order join it), in the same order with the same icons, appears in Edit › Segments ▸ and in every context menu; each acts on the focused surface's selection through the one component; one ⌘Z after any of them. *Test:* `SegmentDoorsAgreeTests.swift` (not yet written; the item list is one table rendered by every door; the shortcut set is unique by `MenuShortcutUniquenessTests`' rule), the existing `MenuShortcutUniquenessTests.swift`.
  Was: "⌘J Join as today"; ruled 2026-11-08 by the owner's standard-chord rule (the manager, `ui/menus-and-commands.md` review section 4): Join is ⌥⌘J, and ⌘J, a standard Finder and editor chord, leaves; the table and `MenuShortcutUniquenessTests` carry it. Built: Edit › Segments ▸ with Select All Segments, Delete (no chord of its own), Join ⌥⌘J, Split Line at Point, Add Line, Edit Shape and the attributes, and one verb menu for the Order list's rows and the Reader's lines (fichero/fichero/App/Menus/FocusedCommands/SegmentMenuCommands.swift, fichero/fichero/Views/Components/SegmentVerbMenu.swift; fichero/Tests/Unit/general/App/SegmentEditMenuTests.swift, fichero/Tests/Unit/general/Views/Preview/SegmentVerbMenuTests.swift, fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift). Not built: one item table rendered by every door (the Preview's context menu is written by hand, the PDF page and the Inspector have none), New Region and New Line as menu items, and the doors-agree test.
- `source.editor.edit-segments-submenu-and-doors` — **[PARTIAL]** (#6413; ruled by the manager 2026-11-08) the segment operations live in the Edit menu as a SUBMENU, Edit › Segments ▸, not a new top-level menu and no longer under Page (Page › Segments' `SegmentMenuContent` moves, one component); the submenu is the same `SegmentMenuContent` the context menus render; `menus.context-matches-bar` and `menus.no-hand-rolled-duplicates` hold. Acceptance: Edit › Segments ▸ lists the operations; Page has no Segments item; a context menu on a segment in the Reader shows the same list. *Test:* `SegmentDoorsAgreeTests.swift` (to be written), the existing `PageMenuTests.swift`. Built: the segment operations are Edit › Segments ▸ and Page has no Segments item (fichero/fichero/App/Menus/FocusedCommands/SegmentMenuCommands.swift `SegmentMenuContent`; fichero/Tests/Unit/general/App/SegmentEditMenuTests.swift, fichero/Tests/Unit/general/App/PageMenuTests.swift). Not built: the context menus rendering that same component (the Reader's line menu and the Order list mount a second one, the Preview's is written by hand), and the doors-agree test.
- `source.editor.arrows-move-the-segment-selection` — **[PARTIAL]** (#6457; owner 2026-11-08; pinned by `fichero/Tests/Unit/general/Models/SegmentSelectionStepTests.swift`) with segments selected, Up and Down in the Preview move the selection to the previous or next segment in the shown pass's reading order, as Finder's do, Shift adds the next one beyond the far end, and nothing wraps: at the edge the key keeps its other job (panning, paging). The move goes through `InspectorPath.select`, the one seam, so the Preview box, the Reader line and the Inspector follow at once. Plain arrows are no menu chord, so the #6435 chord audit has nothing to resolve; an armed shape point's nudge still takes the arrow first. The Inspector's Order list is a SwiftUI List, which moves its own selection with the arrows; not yet seen in the app, and no UI test yet (the failing-first test is the pure stepping rule).
- `source.editor.arrows-step-from-the-inspector` — **[PARTIAL]** (#6457, owner 2026-11-09: with a segment selected in the Inspector, Up/Down did nothing; a note on `source.editor.arrows-move-the-segment-selection`, acceptance untouched; pinned by `SelectionStepsAcrossSurfacesTests.swift`) the Segment Inspector steps the shared selection with Up/Down through `InspectorPath.stepSelection`, the one function the Preview also calls; Shift extends; a reading being edited keeps its arrows. Not yet done: the Segments and Order lists' Shift-extend (single-selection `List`) and the Reader Lines/Content. Seen only through the unit test; no worker can press the key in a window. *Spec change:* 2026-11-09, new bullet only. *Built 2026-11-09:* the Reader's Lines list steps the same selection with Up/Down and Shift (`ReaderLinesView`, the same `InspectorPath.stepSelection`); seen only in a window. *Note 2026-11-17:* the step goes through the order the lists show (`SegmentStore.orderShownByDocument`, #6422), the page's other boxes after it as written, so after a reorder Up and Down go where the list on screen says (`InspectorPath.stepOrder`, pinned by `SelectionStepsAcrossSurfacesTests.stepsFollowTheOrderShown`); before, they stepped by the boxes as written.
- `source.editor.shift-arrows-extend-in-the-lists` — **[PARTIAL]** (#6457; a note on `source.editor.arrows-step-from-the-inspector`, acceptance untouched; pinned by `SelectionStepsAcrossSurfacesTests.swift`) Shift+Up/Down in the Segments and Order lists add the next segment to the shared selection through `InspectorPath.stepSelection`, the one function every surface calls; plain arrows stay the list's own; the list's own highlight stays one row. Not built: Left/Right in nested outline rows. Seen only through the unit test; no worker can press the key in a window. *Spec change:* 2026-11-09, new bullet only.
- `source.editor.arrows-start-the-selection-from-nothing` — **[PARTIAL]** (#6474, owner 2026-11-09: arrow keys did nothing in the real window on the M4; a new bullet beside `source.editor.arrows-step-from-the-inspector`, acceptance untouched; pinned by `fichero/Tests/Unit/general/Models/SegmentSelectionStepTests.swift` and, in a window, `fichero/Tests/UI/general/Reader/ReaderArrowKeysUITests.swift`) with no segment selected, Down in the Segment Inspector and the Reader's Lines list selects the first segment in reading order and Up the last, as Finder does, instead of doing nothing; the Preview keeps Up/Down for panning and paging (`startsFromNothing` is off there). Built: the pure `InspectorPath.stepped`. Not built or not seen: the window test is written and has not been run, so the cause of the owner's report is not confirmed there; Edit › Mark Unclear has no menu item at all since `180e3fd4c8` removed it (nothing published a reader selection).
- `source.about.names-the-build-commit` — **[PARTIAL]** (#6474; pinned by `fichero/Tests/Unit/general/Views/About/AboutInfoTests.swift`) the About box shows `Build <short commit>` and the Save Logs support header has a `Build:` line, both read from the `FicheroBuildSHA` Info.plist key that `scripts/stamp_engine_version_into_app.sh` writes at embed time (`unknown`, and no About line, outside a git checkout), so a screenshot or a log names the build that ran. Not built: the macOS crash report's own header, which the system writes. Was: said the key is written by scripts/stamp_engine_version_into_app.sh; `FicheroBuildSHA` is now stamped by scripts/stamp_build_info_into_app.sh (#7107), and the engine-version script only points at it.
- `source.editor.seeded-order-nests-lines-under-regions` — **[PARTIAL]** (#6425; the build of `source.editor.inspector-lists-each-segment-once`, owner 2026-11-08: the document Inspector lists each segment twice; pinned by `fichero-server/tests/unit/api/test_reading_orders.py::TestSeededOrdersNest`, `fichero-server/tests/unit/workflows/test_a_converted_pass_nests_lines_under_regions_6425.py` and `SegmentHierarchyTests.testALineListedBesideItsRegionIsShownOnce`) an as-written order seeded for a page (by `reading_order.create` or by a result becoming a pass) puts a line's entry under its region's entry, so the sidebar's layout order lists region > line, each once. An order stored flat before this (a line beside its region) is left as stored, not migrated: the Segments outline shows a line whose region is also listed once, under the region, so no on-open migration is made and the uuid5 ids are untouched. Seen only through the unit tests. *Built 2026-11-09:* a region's lines follow the stored order's own sequence where it lists them (`SegmentsPane.outline`; `SegmentHierarchyTests.testARegionsLinesFollowTheStoredOrdersSequence`), so a person's reorder is not lost under the region.
- `source.editor.reading-edit-autosaves` — **[PARTIAL]** (#6476; owner 2026-12-10: editing a reading is the Mac way; pinned by `fichero/Tests/Unit/general/Views/Reader/ReaderLinesAutosaveTests.swift` for the Reader's row and the segment popover) the Inspector's Edit… field and the Reader's line row have no Save or Cancel button: typing autosaves two seconds after the last key (`ReadingAutosave`), and at once on Return (the row) or when focus leaves the field, one audited `representation.create` per saved edit, which is a version in the versions list; Esc cancels the edit in progress and puts back the words from before it began, writing nothing; ⌘Z / Edit > Undo takes back a saved edit through the engine's audited undo. Not yet seen in the app; the Inspector's field has no test of its own.
- `source.editor.reading-field-fills-the-pane` — **[PARTIAL]** (#6449; pinned by `fichero/Tests/Unit/general/Views/Inspector/InspectorReadingFieldHeightTests.swift`) the Inspector's reading field (Edit… on a reading) is as tall as the pane gives it, less the section above it, and never under 120 points; it follows the container's height, not a line count (the old field was a TextField of one to six lines). Not yet seen in the app.
- `source.editor.segments-submenu-in-edit` — **[PARTIAL]** (#6413; part a of Step 1.2, pinned by `fichero/Tests/Unit/general/App/SegmentEditMenuTests.swift`) the Page menu's Segments section is now Edit › Segments ▸ (Select All Segments, Delete, Join ⌥⌘J, the attribute items, then the line verbs); Page has no Segments item. Not yet built: New Region, New Line, Edit Shape, Split…, Group and Ungroup in the submenu (their actions are Step 1.4), the context menus rendering the same list (Step 1.2 part b), and the gate removal for Join and the attribute items. Built: the submenu now also has Edit Shape, Split Line at Point, Add Line, Make Region from Lines and Ungroup Region, and Join and the attribute items follow the selection count with no mode (fichero/fichero/App/Menus/FocusedCommands/SegmentMenuCommands.swift; fichero/Tests/Unit/general/Views/Preview/SegmentVerbsNeedNoModeTests.swift). Not built: New Region and New Line as items, and the context menus rendering the same list.
- `source.editor.verbs-need-no-mode-built` — **[PARTIAL]** (#6413; part b of Step 1.2, the build of `source.editor.no-mode-gate-selection-is-the-edit-state`, whose text stays as written; pinned by `fichero/Tests/Unit/general/Views/Preview/SegmentVerbsNeedNoModeTests.swift`, `SegmentEditingModeTests.swift` and `fichero/Tests/Unit/general/App/PageMenuTests.swift`) delete (⌫ and Edit › Delete), join, the attributes, promoting a marquee or words, the nudge of a shape point and the context menu's segment items act on the selected segments with no mode first: the Edit › Segments ▸ items and the markup row's Delete and Combine follow the selection count alone, and the menu's reason reads "Select segments on the page" with nothing about a mode. Edit Segments is renamed Edit Shape in the menu and stays a tool for drawing a new shape by hand and dragging a box (`shapeDrawsSegment`, `pressStartsMove`) and for the reshape handles. Not yet built: right-click selecting the segment under the pointer, a double-click opening its edit, the one item table in the four context menus, and the PDF page's mode flag (it still gates only the reshape handles). Seen only through the unit tests; the app builds.
- `source.editor.delete-segment-on-the-standard-chord` — **[PARTIAL]** (#6413; owner 2026-11-08: no shortcut to delete a segment) Edit › Delete (⌘⌫) deletes the selected segments when the Preview holds the focus and has segments selected, else the selected items as before; the segments' Delete needs a selection and no Edit Segments mode, and the submenu's Delete carries no chord of its own. The title names the count. Seen only through the unit tests (`SegmentEditMenuTests`); undo is the audited `segment.delete` batch's, as before.
- `source.editor.select-all-then-one-delete` — **[PARTIAL]** (#6413; owner 2026-11-08: the document Inspector has no way to select ALL its segments and delete them in one action) Select All Segments selects every segment of the page (regions and lines, the working pass) from the Inspector, the Segments pane, the Reader's lines and the Preview (`RegionSelection.selectAll`, the one shared selection, `source.editor.selection-shared`), and Delete on that selection is `SegmentDeleter`'s ONE audited `segment.delete` batch, one audit id, one ⌘Z, with the Inspector's count ("Delete 112 Segments") and the engine's refusal in words when a line cannot go. Acceptance: in the Inspector of a page with 112 segments, Select All Segments then Delete removes all 112 in one step, the Preview and Segments pane empty together, one ⌘Z brings all 112 back. *Test:* `SelectAllThenDeleteTests.swift` (to be written; through the real `RegionSelection` and `SegmentDeleter.ids`), the existing `RegionSelectionSelectAllTests.swift`. Built: Edit › Segments ▸ Select All Segments selects the Preview's segments through the shared selection, and Delete on it is `SegmentDeleter`'s one batch titled with the count (fichero/fichero/App/Menus/FocusedCommands/SegmentMenuCommands.swift; fichero/Tests/Unit/general/App/SegmentEditMenuTests.swift, fichero/Tests/Unit/general/Models/RegionSelectionSelectAllTests.swift, fichero/Tests/Unit/general/Models/SegmentDeleterTests.swift). Not built: Select All Segments from the Inspector and the Segments pane, and the select-all-then-delete test through the real selection and deleter.
- `source.editor.add-region-and-line-from-anywhere` — **[PARTIAL]** (#6413; owner 2026-11-08: editing and making segments in the Preview is hard; wanted clear ways to ADD a region and a segment, edit, and see them saved) New Region and New Line are offered everywhere the doors are (`source.editor.crud-one-action-each-every-door`): from the Preview a drag with the Shape tool draws the shape (`source.editor.draw-shapes`, `source.editor.make-new-in-the-preview`), from a menu or the Inspector New Region makes a region at the page's centre or around the selected lines and New Line a line inside the selected or pointed region, each selected at once with its handles shown for Edit Shape, each saved through the existing segment path (`segment.create_many`, one batch for several) and SEEN saved: the new row appears in the Segments pane and the Inspector with "saved" state from the store, never from the view's memory. Acceptance: Inspector › New Region adds a region that is listed, selected, reshapeable, and still there after reopening; New Line inside it adds a line in reading order. *Test:* `PreviewMakeNewSegmentTests.swift` (to be written, the planned one), `PreviewSegmentCrudTests.swift` (to be written). *Built note (#6412, engine half):* a region and a line made with `segment.create` on a pass are still rows after the library is closed and opened again, listed for the document, one audited create each, one undo (`test_preview_added_segments_persist_6412.py`, passes on base). The Inspector/menu doors are not built; the status stays GAP. The Preview draw side is built (`DrawTarget`, `DrawTargetTests.swift`; see `source.editor.draw-shapes`), seen only through the unit test until the app run. Built: the Preview's draw side and its persistence (a drawn region or line is one `segment.create`, selected, still a row after reopening: fichero/fichero/Views/Preview/ImageViewer/Regions/Zoomable/DrawTarget.swift; fichero/Tests/Unit/general/Views/Preview/DrawTargetTests.swift, fichero/Tests/Unit/general/Views/Preview/PreviewMakeNewSegmentTests.swift, fichero-server/tests/unit/api/test_preview_added_segments_persist_6412.py), a New Line tool in the markup row and Add Line in Edit › Segments ▸. Not built: New Region and New Line from the Inspector and the menus at the page's centre or around the selection, `segment.create_many` for several, and the crud test.

- `source.editor.hierarchy-selectable-with-verbs` — **[PARTIAL]** (#6413, #6415; owner 2026-11-08: the Inspector must let you select segments with the hierarchy shown, up to the page and down to the children, and act on the selection. Code: `InspectorPath` walks a selection's parents; the Inspector's Order section lists the inspected segment's children (`SegmentInspectorView.swift:169`); the Segments pane drills down only (`SegmentsPaneView.parentId`, Open); nothing selects a level or the page) the Inspector shows the selection's place in the hierarchy stroke › character › word › line › region › page ("segment" is any level, decision 1) as one section, "Where it sits": the path UP to the page, one row per level, and the children DOWN, one row per child; every row is selectable (click, ⇧ for a range, ⌘ to add) and selecting a row makes it the shared selection (`source.editor.selection-shared`: the Preview lights it, the Segments pane shows it), a parent row selecting its children with it as the drawn hierarchy already lights them (ruled A, #5426); every row carries the same item table as every other door (`source.editor.crud-one-action-each-every-door`), so Join, Split, Delete, New Line and the attributes act on the level chosen, and the page row offers the page's verbs (Ignore this page, `source.read.page-with-no-regions-is-skipped-and-says-so` in `models-chains-and-projects.md`). The Segments pane gains Up beside its drill-down and the same selectable path. No new route: the rows are the Segments store's parents and children. Acceptance: with a word selected in the Preview the Inspector shows page › region › line › word with the word lit; clicking the region row selects the region and its lines light; right-clicking it offers Join, Split…, Delete and New Line; the page row offers Ignore this Page. *Test:* `InspectorHierarchyTests.swift` (to be written; the rows from a segment tree through the real `InspectorPath` and store, the selection after a click, the item table on a row), the existing `InspectorPathTests.swift`. Built: the Segments pane has a page row that selects the page, so the Inspector shows the page (#6415; fichero/fichero/Views/Segments/SegmentsPageRow.swift, `SegmentsPane.pageRow`; fichero/Tests/Unit/general/Models/SegmentsFilterTests.swift::pageRowComesFirst), and the Inspector works out the selection's path with `InspectorPath` (fichero/Tests/Unit/general/Models/InspectorPathTests.swift). Not built: the Inspector's Where it sits section with selectable rows up and down, the item table on each row, Up in the Segments pane, and the hierarchy test.
- `source.editor.inspector-lists-each-segment-once` — **[PARTIAL]** (#6413; owner 2026-11-08: the Inspector lists the same segments twice. Two sources in code, which one the owner sees to be confirmed in the app: (A) `SegmentInspectorView.swift` draws the path and hierarchy from `InspectorPath` (`to`, `common`, `kindCounts` over the page's segments, around lines 54–57 and 342) and BELOW it a second `ReadingOrderList(parentSegmentId: inspected, hidesWhenEmpty)` lists the inspected segment's children again from `ReadingOrderStore` (around line 171); (B) `SourceSectionView.swift:79`, the Order mode's `ReadingOrderList(nests: true)` lists lines nested under regions while the flat segment list lists them too) the Inspector has ONE list of the page's segments, the hierarchy of `source.editor.hierarchy-selectable-with-verbs` (the `InspectorPath` tree, children nested under their parent), and every segment appears in it ONCE; the Order section is no longer a second list: its reorder verbs (drag, ⌥⌘↑↓, renumber; `ReadingOrderList`'s moves through `ReadingOrderStore`) act ON that tree's rows, in the page order (`source.editor.orders.the-page-order-is-chosen-and-badged`), so the one tree is both the hierarchy and the order; the Source section's Order mode nests the same way and does not list a line twice. Acceptance: a page of two regions and nine lines shows nine line rows under two region rows and no line elsewhere in the Inspector; dragging a line row re-places it in the page order with one ⌘Z; switching the Source section to Order changes the sort, not the count. *Test:* `InspectorHierarchyTests.swift` (to be written, the Step 1.5 test: each segment id once across the Inspector's rows; the reorder verbs on a tree row), the existing `ReadingOrderStoreTests.swift`. Built: cause B, a seeded order nests a line under its region and the outline shows a line listed beside its region once (fichero/fichero/Models/SegmentsPane.swift `outline`; fichero/Tests/Unit/general/Models/SegmentHierarchyTests.swift::testALineListedBesideItsRegionIsShownOnce, fichero-server/tests/unit/api/test_reading_orders.py::TestSeededOrdersNest). Not built: the one Inspector tree with the reorder verbs on its rows (the Segment Inspector still shows the path and, below it, a second list of the children), and the hierarchy test.
- `source.editor.colour-by-id-shade-by-page-order` — **[PARTIAL]** (#6419, #6422; manager 2026-11-08. Code: `RegionColours.tones` assigns the hue by first-appearance order and the strength by the sibling's position, and no caller passes it the page order, so the ramp restarts in every region and a delete or a reorder recolours the neighbours) a segment's colour has two parts, each from one rule: the HUE is its region's, chosen by a stable hash of the region's id and kind over the palette (`SelectionStyle.regionPalette`), never by position or index, so a page draws the same every time, a deleted or moved region changes no other region's hue, and two regions on a page rarely share one (the hash's spread over the palette, stated as the test's bound); the SHADE is the segment's place in the PAGE order (`source.editor.orders.the-page-order-is-chosen-and-badged`: the working pass's as-written or the chosen order) as ONE smooth ramp from the first segment to the last across the whole page, not per region, so where one region's last line sits before the next region's first is seen; the legend says what it shades by ("shaded by the page order, as written by <step or model>"), the Preview's order numbers agree with the ramp, choosing another page order re-shades, and every surface reads the one `Tone` as today (`RegionColours`, `SelectionStyle.regionColour`). Acceptance: deleting the second of four regions leaves the other three's hues as they were; the shade runs light to dark from the page's first line to its last across all regions; two orders give two ramps. *Test:* the existing `RegionColoursTests.swift` extended (hue stable under delete and reorder; the hash's spread; one ramp over a two-region page in the page order), `BoxColourThroughTheStoreTests.swift`.
  Was: the page-wide ramp above is superseded on 2026-11-08 13:10 by the owner's decision (Decisions, item 6) and by `source.editor.colour-by-region-shade-within-it` below; its text is kept as written. Built: a region's hue is a fixed hash of its id, so deleting a region recolours no other (fichero/fichero/Models/RegionColours.swift). Tests: fichero/Tests/Unit/general/Models/RegionColoursTests.swift::deletingARegionKeepsTheOthersColours. Not built: the page-wide ramp, which the per-region ramp of the next line replaced.
- `source.editor.colour-by-region-shade-within-it` — **[PARTIAL]** (#6419, #6422, #6518; owner 2026-11-08 13:10, DECIDED (the Decisions section, item 6), replacing `source.editor.colour-by-id-shade-by-page-order`'s page-wide ramp, which stays above as written and superseded. Code: `RegionColours.tones` assigns the hue by first-appearance order and the strength by the sibling's position, and no caller passes it an order, so a delete or a reorder recolours the neighbours and the ramp does not follow the page order) a segment's colour has two parts, each from one rule: the HUE is its REGION's, chosen by a stable hash of the region's id and kind over the palette (`SelectionStyle.regionPalette`), never by position or index, so regions have colours of their own, a page draws the same every time, a deleted or moved region changes no other region's hue, and two regions on a page rarely share one (the hash's spread over the palette, stated as the test's bound); the SHADE ramps WITHIN the region, from the region's first segment to its last in that region's place in the PAGE order (`source.editor.orders.the-page-order-is-chosen-and-badged`: the working pass's as-written or the chosen order), so a region's own reading order is seen in its shades and the page order is seen by the order of the regions (the Preview's order numbers, `source.editor.orders.seen-on-the-page-three-ways`, carry the page-wide sequence); the legend says what it colours and shades by ("one hue per region; shaded by the page order within each region"); choosing another page order re-shades, deleting or reordering never changes a hue; every surface reads the one `Tone` as today (`RegionColours`, `SelectionStyle.regionColour`). Acceptance: deleting the second of four regions leaves the other three's hues as they were; within a region the shade runs light to dark from its first line to its last; the next region starts its own ramp in its own hue; two page orders give two shadings. *Test:* the existing `RegionColoursTests.swift` extended (hue stable under delete and reorder; the hash's spread; a ramp per region over a two-region page, following the page order inside each), `BoxColourThroughTheStoreTests.swift`. Built: the hue is a fixed hash of the region's id and the shade ramps inside each region in the order shown, so a delete changes no hue and another order re-shades (fichero/fichero/Models/RegionColours.swift). Tests: fichero/Tests/Unit/general/Models/RegionColoursTests.swift::gradientFollowsTheOrder and ::deletingARegionKeepsTheOthersColours. Not built: the legend's sentence, the test's bound on two regions sharing a hue, and the page order the ramp is meant to follow. Was: "`RegionColours.tones` assigns the hue by first-appearance order ... a delete or a reorder recolours the neighbours" no longer true since `RegionColours.hue(ofRegion:)` hashes the region's id into `paletteCount` = 12 slots (`fichero/fichero/Models/RegionColours.swift`). Not yet (#6518, "two regions can share a hue ... Widen the palette or handle collisions"): nothing handles two regions of one page landing on the same slot; which of the two the owner wants is an open question.
- `source.editor.hover-and-selection-keep-the-region-colour` — **[PARTIAL]** (built 2026-11-11 on the image Preview, not yet seen in the running app: a hovered and a selected box are drawn in their region's hue at full strength (`SelectionStyle.stroke(_:emphasized:)`, `wash`, `hover`), desaturated toward the dimmed grey in a window that is not key, the accent only where a box has no region; the region box of a hovered or selected line is outlined in its hue (`DocumentOverlay.litRegions`); **Show Text on Hover** (off by default, after a 0.6 s rest) and **Show Text of the Selection** (up to three selected boxes) are Display-menu switches (`HoverReadout`). *Test:* `RegionHueSelectionTests.swift`, `HoverReadoutTests.swift`. Not built: the PDF Preview's boxes; #6419, #6422; owner 2026-11-11: "when you hover or click on one, the colour of the box doesn't match the colour of the region", "I mean region box", and the hover "is not very Mac-like; certainly should be an option in the metadata icon". Code: `SelectionStyle` draws a hovered box with `hoverBase` (the accent) and a selected one with `stroke(emphasized:)`/`washBase` (the accent, or grey in a window that is not key), never the box's region hue (`RegionColours`); a line's region box is not lit when one of its lines is; the hover readout (`OCRGeometryOverlay`, the box's text in a floating label) shows at once on any box under the pointer and cannot be turned off) a hovered or selected segment is drawn in its REGION's hue (`source.editor.colour-by-region-shade-within-it`), stronger than at rest: hover a firmer outline and a faint wash, selection a heavier outline and a wash, both in that hue; a window that is not key still dims the selection as Finder does (the hue desaturated, never replaced by the accent); and the segment's REGION box is lit with it (its outline in the same hue, at hover strength), so which region a line belongs to is seen on the page whatever the region shading shows at rest. The text readout is a Display menu (the metadata icon) switch, **Show Text on Hover**, off by default, and when on it waits for the pointer to rest as a help tag does; the selected segment's text is a second switch, **Show Text of the Selection**. *Ruling changed 2026-11-11 (owner):* this replaces, for hover and selection only, the 2026-09-27 rule in `SelectionStyle` that a selection uses the system accent and no custom colour; the region hues already broke it at rest (`SelectionStyle.regionPalette`). Acceptance: hovering line 3 of a purple region draws line 3 and the region's box in purple, not blue; clicking it keeps both purple and stronger; with Show Text on Hover off no label appears; on, it appears after a short rest. *Test:* `RegionHueSelectionTests.swift` (the colours and the lit region), `HoverReadoutTests.swift` (the switches and the rest).
- `source.editor.split-has-a-door` — **[PARTIAL]** (#6413; owner 2026-11-08: easy tools to SPLIT segments. Code: `segment.split` and `segment.unsplit` exist in the engine (`segments.py`), the only door is ⏎ in the Reader's text (`source.textedit.return-splits-the-line`)) Split is one more operation in the item table: Split… on a selected line or region opens the Split tool, the Editing bar's tool that cuts where the person clicks on the shape (a line is cut at the x of the click into two lines in reading order, a region at the y into two regions; the cut is drawn before the click lands), ONE `segment.split` with one ⌘Z (`segment.unsplit`); Split at Cursor in the Reader's text keeps ⏎'s meaning and is the same action; the engine computes the cut (`SegmentSplitParams`: `at_offset` for a text cursor, `parts` as reading spans for a point on the shape, the app sending the cut point in the segment's own coordinates and the engine snapping it to the nearest word boundary of the counting reading), the FIRST part keeps the segment's id, reading and provenance and the second is new with the words after the cut; a cut with no word boundary near it is refused in words; the chord is ⌥⌘S proposed, `MenuShortcutUniquenessTests` and the system-chord audit deciding (⌘S stays Save, ⇧⌘S Save As); the icon is `scissors`. Acceptance: select a line, ⌥⌘S, click a point on it: two lines in reading order with the text divided at the nearest word, one ⌘Z joins them back; Split… is in Edit › Segments ▸ and in the four context menus. *Test:* `SplitDoorTests.swift` (to be written; the cut point to the engine's split call for a line and a region, the item in every door, the chord declared once), the existing `RegionSelectionTests.swift`. Built: Split Line at Point (⇧⌘K) in Edit › Segments cuts the one selected line where it was last clicked, as one `segment.split`, and the Knife on the tools row (the scissors) cuts lines and regions by a stroke (fichero/fichero/Models/SegmentEdit+Tools.swift). Tests: fichero/Tests/Unit/general/Views/Source/KnifeStrokeTests.swift::splitAtAPoint. Not built: Split… in the four context menus, the click-to-cut tool with the cut drawn first, the ⌥⌘S chord, and Split at Cursor as the same action.
- `source.editor.two-bars-reader-and-editing` — **[PARTIAL]** (#6413; owner 2026-11-08: it is unclear what is the Reader bar and what is the Editing bar; there should be two. Code: three rows of chrome, the head controls (`PreviewHeadControls.swift`, with Edit Segments at line 125), the Reader toolbar with its Display menu (`ReaderToolbar.swift`, Edit Segments again at line 268, Edit image at `+Controls.swift:276`), and the markup tools row (`PreviewMarkupToolsRow.swift`, the Shape kind at line 370)) the Preview has TWO named bars and no third: the **Reader bar** (navigation: pages, renditions, up to the parent; zoom; the Display menu of what is shown) and the **Editing bar** (the image tools, the Shape tool with its kind, the Split tool, the markup tools and tags), the Editing bar shown when an editing tool is chosen or a segment is selected and hidden when reading, each bar labelled by its accessibility name; "Edit Segments" leaves both bars and both menus: the Shape tool on the Editing bar is Edit Shape (`source.editor.no-mode-gate-selection-is-the-edit-state`), and no toggle gates a verb. The existing controls move; none is rebuilt. Acceptance: a fresh page shows one bar, the Reader bar; selecting a segment shows the Editing bar under it with Edit Shape, Split and the markup tools; no control called Edit Segments exists; VoiceOver names "Reader bar" and "Editing bar". *Test:* `TwoBarsTests.swift` (to be written; which bar each control belongs to as a pure table; the Editing bar's show rule from selection and tool state), the existing `MenuShortcutUniquenessTests.swift` for the chords the bars carry. Built: no control titled Edit Segments remains; the Preview's mode (Read, Segments, Image) decides which tools the row shows, and the shape tool is Edit Shape in Edit › Segments (fichero/fichero/Models/PreviewWorkMode.swift). Tests: fichero/Tests/Unit/general/Models/PreviewWorkModeToolsTests.swift::segments. Not built: two bars named Reader bar and Editing bar for VoiceOver, and the Editing bar shown by a selection.
- `source.editor.run-the-next-step-on-this-selection` — **[PARTIAL]** (#6413; owner 2026-11-08: it is not always clear how to run a recipe on the next step from a selection or stage. Code: the run is folder-scoped only, Project › Read › Reading ▸ Run the Recipe on This Folder… and Run a Step Again on This Folder (`FocusedRunRecipeOnFolderButton`, `RecipeSetupStore.redoSteps`), the folder context menus, and Set Up's stage page Run this step) one item, named from the recipe, "Run <next step> on This Page" or "… on These N Lines", in Edit › Segments ▸, Project › Read › Reading ▸ and the context menu of every surface, where <next step> is the recipe's first step not yet done for the selection's page (the steps-done the folder row already reads, `compute.recipe.folder-shows-steps-done`), running through the selection-scoped start of `menus.project.run-recipe-on-this-item` (`ui/menus-and-commands.md`, the #4552 scope rule: exactly the selection, never the sidebar) with the step named as the one to run and the rest skipped as done; a Run Again ▸ submenu lists the steps already done for the page (the existing `redo_steps`); the chord is ⌥⌘⏎ proposed, the uniqueness test deciding; disabled with its reason when the selection has no page, the recipe has no undone step ("every step has run on this page") or no project is open. Acceptance: with two lines selected after Find Lines, the item reads "Run Read on These 2 Lines" and starts a run whose Activity row names the page and the step; after Read it reads "Run Review on This Page"; with everything run it is disabled with its reason. *Test:* `RunNextStepItemTests.swift` (to be written; the step name from steps-done, the label from kind and count, the disabled reason per state, the scope passed on), the existing `PageMenuTests.swift`. Built: Run Step ▸ on the selected segments, one item for each step of the recipe named with the count ("Run Read on 2 segments"), in the context menus of the Preview, the Reader's lines, the Order list and the picture grid (fichero/fichero/App/Menus/FocusedCommands/RunStepOnSegmentsMenu.swift). Tests: fichero/Tests/Unit/general/App/RunStepOnSegmentsTests.swift::itemTitle. Not built: the one item named for the next step not yet done, "on This Page", the Run Again submenu, the chord and the disabled reasons.

- `source.editor.reader-uses-the-one-item-table` — **[PARTIAL]** (#6413; owner 2026-11-08: the Reader, its strip of line rows and its text, has no segment CRUD either. Code: `ReaderLineRow`'s context menu offers Correct This Line… and Delete only; the menu bar's `LineVerbsTarget` (`FocusedCommandButtons+LineVerbs.swift`) offers Correct, Open, Delete Lines, Create Named Order; the text mode's typing is readings with ⏎ split and ⌫ join (`ReaderTextEdit`); no Select All, New Line, Join, Split, attributes, Edit Shape, nudge or chord anywhere in `Views/Reader/*`) the Reader renders the SAME item table as every other door (`source.editor.crud-one-action-each-every-door`: `SegmentMenuContent`) on every line row's context menu, on a region header row (the hierarchy of `source.editor.hierarchy-selectable-with-verbs`, a region's lines grouped under it in Lines mode, the header selectable), on a selected run of text in text mode (the lines the run touches are the selection), and under Edit › Segments ▸ for the focused Reader selection; the Reader's own verbs, Correct This Line… and Create Named Order, join that table as its last rows and keep their titles; `LineVerbsTarget` becomes the Reader's adapter onto the one table and no second verb set remains. Select All Segments in the Reader is ⌘A, which selects every row (decision 3; the rule and its route are `ui.select-all.focused-pane-and-its-meaning`, specified once there); New Line adds a line after the selected row (in its region, in reading order) and opens it for text; Join on two rows is the one `segment.merge`; Split on a row opens the Split tool over the row's picture (the cut at the click) and Split at Cursor in the text is the same action; Edit Shape on a row shows the handles over the row's picture, or Reveal in Preview when the row is too small; Delete on any Reader surface, the row strip, Immersive, the multi-selection view, deletes the SEGMENT through `SegmentDeleter` (`source.editor.preview-delete-removes-segment`), never only a reading, and the attributes as everywhere; Run <next step> on These Lines as `source.editor.run-the-next-step-on-this-selection`; the chords are the table's, with ⌫ deleting the selected ROWS when no text field has focus and the text's character otherwise (the existing routing rule). Acceptance: right-clicking a line row in the Reader shows the same items, icons and chords as the Preview's context menu plus Correct This Line… and Create Named Order; ⌘A selects every row; selecting two rows and ⌘J joins them with one ⌘Z; Split… on a row cuts it at the click into two rows; the region header row's Delete asks as `source.editor.deleting-a-parent-asks` rules (decision 2) and then removes the region and its lines, or lifts them, in one batch. *Test:* `ReaderUsesTheOneItemTableTests.swift` (to be written; the Reader's context menu is `SegmentMenuContent`'s table plus the two Reader rows; the selection the text run maps to; ⌫ routing with and without a focused field), the existing `RegionSelectionTests.swift`. Built: a Reader line row's context menu mounts the one shared segment menu the Order list uses (Move Into, Lift, Join, Run Step, Make Region from Lines, Ungroup Region, the kinds and attributes) with Correct This Line… and Delete (fichero/fichero/Views/Components/SegmentVerbMenu.swift, fichero/fichero/Views/Reader/Page/Lines/ReaderLinesView.swift). Tests: fichero/Tests/Unit/general/Views/Preview/SegmentVerbMenuTests.swift::offered. Not built: the Edit › Segments table itself in the Reader, a region header row, a text run as the selection, ⌘A, New Line, Split and Edit Shape on a row.
- `ui.select-all.focused-pane-and-its-meaning` — **[GAP]** (#6413; owner 2026-11-08: ⌘A selects all in the FOCUSED pane, the Reader, the document Inspector, the item list or the Preview; the sidebar never. Code: `FocusedCommandButtons+SelectAll.swift` (#4376) routes ⌘A by `SelectAllRoutingPolicy` over `focusedPaneKind` with `librarySelectAll`, `inspectorSelectAll`, `previewSelectAll`; the sidebar takes the chord and ignores it (`ui.select-all.never-the-sidebar`, #6364); text editing wins; the Reader has no route, so ⌘A falls through to the system's text selection; no per-pane meaning of "all" is written) the window knows its last-focused pane and ⌘A means "all of THAT pane's things", pane by pane: the item list, every row in scope (`library.chrome.select-all-follows-the-visible-surface`); the document Inspector, every row of its list (the segments of the page in "Where it sits"); the Preview, every segment of the page (`RegionSelection.selectAll`); the Reader, every LINE of the page as the shared selection, not the text (decision 3: ⌘A itself, a new `readerSelectAll` route on the same policy; the Reader's Lines and text modes are SwiftUI, `ReaderLinesView` and `AnnotatableTextView`, not a web view, so the route is ordinary focus; a focused text field in the Reader still gives ⌘A to the caret, the existing rule; the separate ⌥⌘A of the item table is dropped in the Reader); the sidebar, nothing, the chord taken and ignored, with a rename field's caret the exception. Note on `reader.select-all-selects-the-readers-text` (`ui/reader-view.md`, #4376, GAP): the owner's 2026-11-08 rule makes the Reader's ⌘A select its lines; that bullet's text meaning stays for a focused text field only and is not rewritten here. Acceptance: with the Reader focused ⌘A selects every line, lit in the Preview and listed in the Inspector; with the sidebar focused nothing is selected and the chord is not passed on; with the Inspector focused every row of its list. *Test:* `SelectAllRoutingPolicyTests.swift` (the existing test, extended with the Reader route and the per-pane meaning table; the sidebar case stays), the existing `MenuShortcutBoundaryTests.swift`.
- `sidebar.selection-never-spans-libraries` — **[GAP]** (#6413; owner 2026-11-08: no multiple selection across projects or libraries in the sidebar; a ⇧- or ⌘-click into another project REPLACES the selection. Code: `Views/Sidebar/State/CrossLibraryRoute.swift` (#4995, #4996) routes ONE selection into another library, switch then route when it lands; `SidebarView+SelectionRouting.libraryId(of:)` resolves a destination's library; no rule limits the multi-selection SET to one library) a sidebar selection belongs to ONE library: extending a selection (⇧ for a range, ⌘ to add, the #4377 conventions) with a row of another library REPLACES the selection with that row and routes it through `CrossLibraryRoute` as a single selection does; a range never spans libraries (the range stops at the library's last row); a drag-select likewise. Acceptance: with two rows of project A selected, ⌘-clicking a row of project B leaves B's row as the only selection and the window switches to B; ⇧-clicking from A's row to B's row selects A's rows to the end of A only. *Test:* `SidebarSelectionOneLibraryTests.swift` (not yet written; the pure rule over `CrossLibraryRoute` and the selection set; the sidebar-refuses-Select-All case extended from `SelectAllRoutingPolicyTests`), the existing `SelectAllRoutingPolicyTests.swift`.
- `source.editor.labelled-shape-tools` — **[PARTIAL]** (#6413; owner 2026-11-08: adding a line, polygon or region in the Preview editor is unclear. Code: one Shape tool whose kind menu, shown only in Edit Segments, picks Box, Polygon or Baseline (`PreviewMarkupToolsRow.swift`, `SegmentShapes.DrawKind`, `RegionInteractionLayer+DrawShape.swift`), the gestures of `source.editor.draw-shapes`) the Editing bar (`source.editor.two-bars-reader-and-editing`) shows the shape tools as LABELLED buttons, each with its icon and a one-letter key while the bar has focus (never in a text field): Region (`rectangle.dashed`, R, drag a box: a REGION), Polygon (`pentagon`, P, click points, the first point or a double-click closes: a REGION by its outline), Line (`underline`, L, click points along the writing, double-click finishes: a LINE by its baseline), beside Paint (`source.editor.paint-fits-a-shape`), Split (`source.editor.split-has-a-door`) and Edit Shape; the kind menu goes; the tool chosen is remembered for the next gesture (`source.editor.make-new-in-the-preview`, #6183); the cursor is a crosshair and Escape cancels a drawing in progress (`ShapeDrawingEscapeTests`). Each finished drawing is the existing `segment.create` on the shown pass with one ⌘Z, exactly as `source.editor.draw-shapes` sends it today. Acceptance: the Editing bar reads Region · Polygon · Line · Paint · Split · Edit Shape with icons; pressing L and clicking four points along a line of writing makes a LINE with that baseline, selected, with handles; the next click-drag with Region chosen makes a region without choosing again. *Test:* `LabelledShapeToolsTests.swift` (to be written; the tool table, the key map outside text fields, the remembered kind, the create call per tool), the existing `ShapeDrawingEscapeTests.swift`. Built: the kind menu is gone and the tools row shows Region, Polygon and Line as labelled buttons with icons, each armed by itself, beside New Line, Knife, Marker, Order, the brushes and Simplify; Escape cancels a drawing (fichero/fichero/Views/Shell/PaneHead/PreviewMarkupToolsRow+Shapes.swift). Tests: fichero/Tests/Unit/general/Views/Preview/SegmentToolChoiceTests.swift::keys and fichero/Tests/Unit/general/Models/ShapeDrawingEscapeTests.swift::testEscapeAbandonsADrawingInProgressAndNothingElse. Not built: the one-letter keys R, P and L (Region is ⌥⌘R, the others have none), Edit Shape and a click-to-cut Split on the bar, and a test of the tool table.
- `source.editor.paint-fits-a-shape` — **[PARTIAL]** (#6413, #6513; owner 2026-11-08: selecting text means clicking every point; wanted a PAINT tool, brush over the text and the app fits a polygon, region or line to the painted ink, with handles after) Paint is a brush: a stroke with a width, the width changed with [ and ] and shown as the cursor's circle; on release the app sends ONE `segment.create` whose anchor is the STROKE (an anchor kind `stroke` with the points and the width, beside the existing box, polygon, baseline, point and path kinds; no new field and no new route), and the engine fits the stored shape at create time with the pure function that is the runner of the existing `refine-shapes` job kind (`recipes/jobs.py:105`, a job with no runner today; the same function later refines a model's shapes), a function of the stroke and the page's current image (the ink binarisation and connected components the engine already has in `media/blank_page.py` and `media/flatten_curve.py`): the ink components whose centre lies under the stroke are kept; a LINE gets the baseline as the ink's smoothed lower envelope per column and an outline as the ink's hull padded by half the brush width; a REGION gets the concave hull of the components (a box when Region is the kind); a stroke whose ink falls into two rows fits two LINES in one create batch, one audit row; no ink under the stroke refuses in words and makes nothing. The fitted segment is created on the shown pass, selected, with Edit Shape's handles shown at once; one ⌘Z removes it; its making says "painted, fitted by Fichero" through the fields a segment already carries (`provenance_kind` = model-made, `created_by` = the fit's name, `models/__init__.py`), until a person edits it. Acceptance: brushing once along a line of handwriting makes one LINE whose baseline follows the ink's bottom and whose outline encloses it; brushing across a paragraph with Region chosen makes one region around its ink; brushing blank paper makes nothing and says "no writing under the brush"; dragging a handle afterwards is one `segment.update`. *Test:* `test_paint_fits_a_shape.py` (to be written; synthetic ink: a straight line, a sloped line, two rows, a block, blank; the fit's baseline, outline and refusal), `PaintToolTests.swift` (to be written; the stroke to the create call, the width keys, the handles after). Built: the Line Brush paints a stroke with a width changed by [ and ], sent as one `segment.create` with `brush_stroke`; the engine makes one line whose outline is the painted area and whose baseline is the stroke's path, one undo (fichero-server/src/fichero_server/media/paint_stroke.py). Tests: fichero-server/tests/unit/api/test_segment_create_from_brush.py::test_a_brush_stroke_makes_one_line_with_its_outline_and_baseline_and_one_undo and fichero/Tests/Unit/general/Views/Source/PaintbrushToolTests.swift. Not built: the fit to the ink under the stroke, a region from a stroke, two rows as two lines, the refusal on blank paper and the `stroke` anchor kind. Not yet (#6513, "Paint tool: colour in a segment with a pen (engine fit, stroke anchor, then the brush)"): this line and `segment-editor.paintbrush` in `../ui/segment-editor.md` describe one tool with two wire shapes (an anchor kind `stroke` fitted to the ink here; `brush_stroke` with the painted area as the outline there, which is what is built); they are not merged, the owner chooses which stands.
- `source.editor.regions-nest` — **[PARTIAL]** (#6413; manager's code facts 2026-11-08: `segment.create` takes `parent_segment_id` and `segment.update` re-parents; the engine's only checks (`segments.py` around 1049–1080) are parent in the same pass and document and live; no rule on the parent's KIND, no cycle check on a re-parent (merge alone has one), and a child of a deleted or merged parent is hidden, not deleted or lifted (`segment_liveness_reason`); the app's `SegmentShapes+Draw.swift` sets a parent only for a baseline, so a drawn region never nests, and no re-parent gesture exists) regions NEST: a region may be the parent of a region (a column holding its paragraphs, a table its cells) and a line the child of a region that has no lines of its own, words under lines, as the ladder stroke › character › word › line › region › page says ("segment" is any level, decision 1); the engine states the allowed parent kinds in one table (a kind may parent its own kind or the next finer; a word never parents a line) and refuses the rest in words; a re-parent that would make a cycle is refused in words as merge's already is; a drawn or painted segment inside an existing region of the page gets the SMALLEST containing region as its parent (the person overrides in the Inspector); re-parenting is a drag in the Inspector's hierarchy and the Segments pane (one audited `segment.update`, one ⌘Z, the cycle and kind refusals said on the row). Acceptance: drawing a box inside a column region makes a region whose parent is the column and which the Segments pane lists under it; dragging a line from one region to another in the Inspector re-parents it with one ⌘Z; dragging a region onto its own child is refused with "a segment cannot be inside its own child". *Test:* `test_regions_nest_6413.py` (to be written; the kind table, the cycle refusal, the smallest-containing-region rule), `HierarchyDragTests.swift` (to be written). Built: `segment.reparent` moves segments under another as one audit row and one undo and refuses a parent that is one of them or sits inside one; a region made from some lines of a region nests in it; a drag in the Order list or on the page re-parents a line; a drawn line goes into the region that holds most of it (fichero-server/src/fichero_server/api/routes/document/segments.py, fichero/fichero/Models/SegmentMover.swift). Tests: fichero-server/tests/unit/api/test_segment_reparent.py::test_a_region_cannot_move_into_a_line_it_holds, fichero-server/tests/unit/api/test_segment_group_lines.py::test_lines_inside_a_region_that_keeps_other_lines_make_a_region_nested_in_it, fichero/Tests/Unit/general/Models/OrderListReparentDropTests.swift. Not built: the engine's table of allowed parent kinds, a drawn region taking the smallest containing region as its parent, and a region dragged into a region (the app's drop refuses it).
- `source.editor.deleting-a-parent-asks` — **[GAP]** (#6413; today deleting a parent only HIDES its children, which stay stored and cannot be restored alone) deleting a segment that has children asks once, in the words of the item: Delete with Its N Children (one `segment.delete` batch over parent and children, one ⌘Z), Delete and Lift Its Children (the children re-parented to the parent's own parent or the page in one `segment.update_many`, then the parent deleted, all one audit id and one ⌘Z), or Cancel; the hide-only behaviour is no longer a silent outcome; a parent with no children deletes without asking; a bulk delete over a mixed selection asks once for all. Acceptance: deleting a region of six lines offers the two ways; Lift leaves six lines under the page; one ⌘Z restores the region and re-parents them back. *Test:* `test_deleting_a_parent_asks_6413.py` (not yet written; both ways as one undo each), `DeleteParentChoiceTests.swift` (not yet written).
- `source.editor.orders.say-where-they-came-from` — **[PARTIAL]** (first slice built 2026-11-11, not yet seen in the running app: the picker lists the working pass's orders first and the other passes' under **From other passes**, each titled with its pass ("Order: As in the File · from 0065.xml, Nov 7"; maker = its file, else its model, else its name), and with two passes the working pass's Layout Order says "· shown on the page" (`ReadingOrderChoice.sections`, `passLabel`; from the passes the app already holds, so the engine's list needs no `pass_label`). *Test:* `ReadingOrderPassSectionsTests.swift`. A Layout Order's menu offers **Delete This Order…** (owner 2026-11-14: he looked for it there): a confirmation, then the pass it comes from goes through Info › Making's own `segment.pass_delete`, undoable (`ReadingOrderChoice.deletablePass`, `ReadingOrderPassSectionsTests.deleteThisOrder`). Not built: the run and the step, the list head's sentence, flows saying where they continue from; #6421; owner 2026-11-08: two layouts or reading orders after a run. Code: several orders per page is by design (`source.order.named-multiple`, `reading_orders.py`: named, authored, plural); each PASS gets its own `as-written` order and the working pass's is listed first (#5450); the app's picker (`ReadingOrderPicker`, #5160) shows names only; `ReadingOrderRead` already carries `pass_id`, `kind`, `provenance_kind`, `created_by`) every order says in words where it came from, on the picker and the list head: "as written by <step or model> in <run>, <when>" for a pass's own order (from its pass's step, model and run), "made by <person>, <when>" for a named one, "flow" for a flow; the one list route (`GET /api/reading-orders/document/{id}`) carries the words as it carries the fields today, no second source. Acceptance: a page read by two finders shows two as-written orders, each naming its finder and run. *Test:* `test_orders_say_where_from_6421.py` (not yet written), the existing `test_reading_orders.py` and `ReadingOrderStoreTests.swift`. *Note 2026-11-11 (owner: "Layout Order twice, often, in the Document Inspector, but the Preview can only show one, and it is not clear why"):* the second is NOT a user-edited copy (a reorder edits the order in place, `reading_order.place`); it is another PASS's own as-written order, listed because `GET /api/reading-orders/document/{id}` returns every pass's, and titled identically because `ReadingOrderChoice.title` maps every as-written order that is not an import to the constant "Layout Order". The Preview draws only the working pass's box order (`SegmentDisplay.geometry`). So, besides the words above: the working pass's orders come first and the one the Preview draws says so ("· shown on the page"); other passes' orders sit under a "From other passes" heading in the picker; two orders never share a title. *Owner evidence 2026-11-13 (screenshot): the Inspector's Order tab menu listed "Layout Order" TWICE, beside "Document (flow)", New Order…, New Flow… and Continue a Flow Here, with nothing to tell the two apart; so the title of every order carries its source and date ("Layout Order · Kraken, 13 Nov", "Layout Order · Gemini, 12 Nov", "Layout Order · Daniel's, 11 Nov") on every picker, and the default shown is one order (`source.editor.orders.one-default-not-near-duplicates`).*
- `source.editor.orders.seen-on-the-page-three-ways` — **[PARTIAL]** (#6421; manager 2026-11-08: side by side, flip or overlay, the person chooses; reuse the Compare view modes, no second implementation) the Preview shows an order as NUMBERED overlays on the page (the entry's position at each segment's box, in the region's hue, mapped onto the selected rendition as `prep.preview-draws-segments-on-the-selected-rendition` maps every box), and two orders are compared in the Compare view's modes (`CompareViewModel.Mode`: Side by Side, Overlay, Wipe, and the one-at-a-time flip of `source.try.compare-result-is-seen-large`), the same component with orders as its two sides, one picker per side; the Reader's Order list follows the order picked. Acceptance: choosing two orders in the Preview's Show menu lays the page out twice side by side with the numbers; Overlay draws both sets of numbers in two hues; Flip alternates with →. *Test:* `OrdersSeenOnThePageTests.swift` (to be written; the numbered overlay from an order and the mapped boxes; the two sides through `CompareViewModel`), the existing `CompareViewTests.swift`. Built: Show Order Numbers in the Display menu draws each line's reading number on its box, in the order shown (fichero/fichero/Models/RegionColours.swift, fichero/fichero/Views/Preview/ImageViewer/Regions/DocumentOverlay.swift). Tests: fichero/Tests/Unit/general/Models/RegionColoursTests.swift::orderNumbers. Not built: two orders compared side by side, overlaid or flipped through the Compare view, with a picker for each side.
- `source.editor.orders.the-page-order-is-chosen-and-badged` — **[GAP]** (#6421; today the working pass's as-written is merely listed first; no badge, no statement of what it feeds; choosing the working pass is the existing audited `pass.choose_working` in `content_representations.py`, `source.pass.working`) ONE order is THE PAGE ORDER: the working pass's as-written by default, or the order the person chooses, chosen as one audited action (setting the working pass for a pass's as-written; a named order chosen as the page order is recorded on the page the same way, one field, one ⌘Z), badged "the page order" on the picker, the list head and the Preview's overlay, every other order badged "from <step or model or person>"; the page order is what the Reader reads, the export writes (`page_export.py`), neighbours answer (`source.order.next-previous`) and the next steps read, stated here as the rule and checked by the existing readers of the order. Acceptance: choosing the second finder's order as the page order flips the badge, the Reader's text re-orders, the export follows, one ⌘Z puts the first back. *Test:* `test_page_order_feeds_reader_export_next_steps_6421.py` (not yet written), the existing `test_reading_orders.py`. *Not built 2026-11-28 (view choosers review):* each order list holds its own shown order (one `ReadingOrderStore` for each list: the Segments pane, the Inspector's Order tab, the segment Inspector), and the Preview shades by whichever list drew last (`SegmentStore.orderShownByDocument`), so a page shows no one order; the engine's order row has no field for the page order. Section I of `ui/panes-workspaces.md` separates the order SHOWN, which is the window's, from the page order that counts (`panes.choosers.shown-is-not-what-counts`).
- `source.editor.orders.a-secondary-order-can-be-deleted` — **[GAP]** (#6421; manager 2026-11-08. Code: `reading_order.delete` exists, audited and undoable, a soft delete of one order whose entries stay and whose segments are untouched, with `reading_order.restore`; nothing guards the page order or the page's only live order, and the app has no caller) Delete Order is a verb on the order picker (#5160), on an order's row in the orders list and in its context menu, with the sentence before the press ("the segments stay; this order's entries go with it; one ⌘Z brings it back"), ONE `reading_order.delete`, one ⌘Z; the engine refuses in words an order that is THE PAGE ORDER (`source.editor.orders.the-page-order-is-chosen-and-badged`: "this is the page order: choose another page order first") or the page's only live order ("the page needs one order"); the badge of the page order is what the guard reads. Acceptance: Delete Order on a second finder's as-written order removes it from the picker, the Reader and the export unchanged; the same on the badged page order is refused with the sentence; one ⌘Z restores a deleted order with its entries. *Test:* the existing `test_reading_orders.py` extended (the two refusals; delete then restore), `ReadingOrderStoreTests.swift`.
- `source.editor.orders.combined-and-edited-on-the-page` — **[PARTIAL]** (#6421; no combine action exists; `reading_order.create`, `.place`, `.remove`, `.restore_place`, `.renumber`, `.delete`, `.restore` do) Combine Orders makes a NEW named order from two or more (the sources untouched): the rule, stated and shown before the press, is interleave by position on the page (each segment once, in the order of its first appearance walking both sequences by top-to-bottom, right-to-left or left-to-right as the page's direction says) with "take A then B" as the other choice; one audited `reading_order.create` with its entries, one ⌘Z; and an order is edited on the Preview's numbered overlays: drag a number to another place (`reading_order.place`), renumber from a clicked segment (`reading_order.renumber`), and the segment verbs of the one item table (join, split, delete) on a numbered box act on the segments as everywhere, the order following. Acceptance: Combine on two as-written orders of 40 and 42 entries makes "Combined of A and B" with every segment once in page order, A and B unchanged; dragging number 7 before 3 on the overlay re-places it with one ⌘Z. *Test:* `test_combine_orders_6421.py` (to be written; the interleave and the take-then rules; sources untouched; one undo), `OrderOverlayEditTests.swift` (to be written). *Owner 2026-11-13 (#6421, section H of the UX requests): a page ends up with several layout orders (Kraken's, a model's, a person's Layout Order); the person combines two OR MORE into one, the result NAMED by the person (default "Combined of A, B and C") and CHOSEN as the page order in the same act, one audit set (`reading_order.create` with its entries, then the page-order choice of `source.editor.orders.the-page-order-is-chosen-and-badged`) undone by one ⌘Z, as Group is (`source.editor.group-makes-a-parent-from-the-selection`); the sources stay and fold under the new order, hidden from the picker's first section, and the one undo restores them beside it (ruling 17; `source.editor.orders.one-default-not-near-duplicates`). Storage today: one row per order (`readingorders`: `pass_id`, `name`, `kind`, `provenance_kind`, `certainty`, `deleted_at`) and one entry per segment with a fractional position; an order holds one pass's segments and only a `flow` crosses that line, so Combine over orders of DIFFERENT passes (Kraken's lines on Kraken's pass, a model's on its own) is refused with both passes named, the refusal offering to compose a pass first (`source.pass.compose-from-layers`, #5232; ruling 11, `ui/panes-workspaces.md` H), and the default rule is interleave with take-then as the other choice (ruling 12). Combine is offered from the one order control (`source.editor.orders.one-control-on-every-surface`) whenever the page has two or more orders that are not the same.* Built: an order is edited on the page with the Order tool: click segments in turn to number them, sent once as one `reading_order.sequence` with one undo (fichero/fichero/Models/SegmentEdit+Tools.swift). Tests: fichero/Tests/Unit/general/Views/Source/OrderToolTests.swift::oneCall and fichero-server/tests/unit/api/test_reading_order_renumber_by_clicks.py. Not built: Combine Orders in any form, and dragging a number on the overlay to another place.
- `source.editor.orders.one-default-not-near-duplicates` — **[GAP]** (#6421, #6576; owner 2026-11-13) engine and app. A page shows ONE order by default, the page order (`source.editor.orders.the-page-order-is-chosen-and-badged`; a combined order once made), and the picker's first section lists it alone; every other order sits under **Other orders**, titled by its source and date (`source.editor.orders.say-where-they-came-from`). Two orders over the same segments whose sequences are the same, or differ only by segments one of them lacks, are near-duplicates: the engine marks the later one `same_as: <order_id>` in the list answer (`GET /api/reading-orders/document/{id}`, worked out when asked, never stored) and the picker folds it under the first as "same as <title>", so a page read by Kraken, then a model, then ordered by hand reads as one order and its variants, never a list of look-alikes. *Built:* nothing; today the working pass's as-written is first and the rest are grouped by pass (`ReadingOrderChoice.sections`). *Tests:* `test_orders_same_as.py` (to write: equal sequences; a subset; a different sequence is not the same), `ReadingOrderPickerDefaultTests` (to write: one order in the first section; near-duplicates folded under it).
- `source.editor.orders.one-control-on-every-surface` — **[GAP]** (#6576, #6482; owner evidence 2026-11-13: only the Inspector's Order tab and the Segments list head had "Layout Order ▾"; the Source pane, the segment list's other lenses and the Reader's Content gave no way to choose) app. ONE order control (`ReadingOrderPicker`, `source.editor.layout-order-is-plainly-labelled`) is on every surface that reads an order: the Source pane's bar (its Options, `panes.bar.one-filter-and-options-component`), the Segments pane's head in every lens, the Reader's bar (`reader.order.switchable`) and the Inspector's Order tab; each shows the order it follows by title, and the picker on any of them lists the same orders in the same sections with the same titles. The choice is the pane's (`source.panes.choice-is-remembered-per-pane`); choosing the page order is the Order tab's audited action and badges on all of them. *Tests:* `OrderControlEverywhereTests` (to write: the four surfaces mount the one picker; the same sections from one store; a pane's pick is its own).
- `source.editor.segments-follow-the-page-change-event` — **[PARTIAL]** (#6574, #6423; owner 2026-11-13, and the screenshot of a list head saying "No Reading Order" beside nine numbered Kraken lines drawn on the page) app and engine. The Segments list, the Inspector's Order tab and the boxes drawn on the page read the SAME working lines in the SAME order (one `SegmentStore` read of the working pass, one `ReadingOrderStore` of the page order) and all three refresh when the page's change event arrives (`segment.*`, `pass.*`, `reading_order.*` on that page, the stream `SegmentChangeObserver` already watches), never only on clicking away and back: a Kraken run from a workflow landing its pass re-draws the lines, re-lists them and re-reads the Order tab within the event; a pass that lands EMPTY keeps the older pass's lines drawn and listed and the list head says the new pass found none (ruling 15, `ui/panes-workspaces.md` H); and "No Reading Order" is never shown beside drawn numbered lines, because the list reads the order the overlay numbers, and a page with lines and no named order lists them as written (`ReadingOrderList`'s unordered branch, #5204). Today the list goes stale after a run (#6574): `ReadingOrderStore.loadFollowing` re-reads only when the working pass id changes, and the overlay reads its own cached pass. *Tests:* `SegmentsFollowThePageTests` (to write: one event, three surfaces re-read; an empty pass keeps the older lines and names itself; the empty state and the overlay never disagree), `test_a_runs_pass_raises_the_page_event.py` (to write: the engine sends the page's event when a run's pass is made). Built: the Order list re-reads its shown level when a segment edit is made on its page in the app, and re-reads the page's orders when the working pass changes (fichero/fichero/Models/ReadingOrderStore.swift). Tests: fichero/Tests/Unit/general/Models/ReadingOrderStoreTests.swift::aDeletedSegmentLeavesTheList. Not built: all three surfaces re-reading on the engine's page event after a run, the rule for a pass that lands empty, and the list never saying No Reading Order beside numbered lines. **Was 2026-12-06 (#7232):** `SegmentChangeObserver` is deleted; the stream is the one `SegmentStore` applies.
- `source.editor.drawing-a-region-always-makes-it` — **[GAP]** (#6580; owner 2026-11-13) app and engine. Drawing a region on the page makes the region as soon as the shape closes, as one audited `segment.create` with one ⌘Z; the name is optional: the name field opens after the region exists, and Esc or clicking away leaves it unnamed (its kind icon and number stand for it, `source.editor.kind-has-its-own-icon`); a name typed later is one `segment.update`. A region is never lost for want of a name (ruling 14, `ui/panes-workspaces.md` H). *Tests:* `RegionDrawTests` (to write: the create is sent on close with no name; naming after is an update; Esc keeps the region).
- `source.editor.pass-shown-is-picked` — **[PARTIAL]** (#6670; owner 2026-11-17: after a Kraken run the Inspector listed three Layout Orders and the Source showed none of the run's segments; the only way to switch was to promote one in Artifacts) the Source's head and the Reader's head each carry a **Pass** menu, labelled with the pass shown (owner 2026-11-17: an icon alone was missed), when the page has two or more passes: every pass, titled as the order picker titles it (`ReadingOrderChoice.passLabel`: maker, date), the working pass first and marked "promoted" (or "default" while nobody chose), a checkmark on the one shown. Picking one shows its segments at once on the Preview, the Segments and Order lists and the Reader's Lines, without promoting it; the choice is per page and lasts while the app runs; promoting (`pass.choose_working`) stays the way to set the default, and the menu's "Show the Promoted Pass" returns to it. Why the run's segments were not shown: the app showed only the engine's ranked head (`rank_passes`): a chosen pass, then any pass a person touched, then a file's text layer, then the newest machine pass, and an unconverted result beside a real pass is passed over; so a Kraken pass on a page someone had edited (or a PDF) is listed and never drawn. *Built:* `SegmentStore.pickPass` / `shownPass`, `workingSegments` reads the shown pass, `SegmentDisplay.drawingOrder` puts it first, `PassPickerMenu` in both heads. *Not built:* the Reader's transcript text is the engine's page text, which is the working pass's; it follows the picked pass only in Lines. *Test:* `fichero/Tests/Unit/general/Models/PassShownIsPickedTests.swift`. *Not built 2026-11-28 (view choosers review):* the Segments pane follows the picked pass and has no Pass menu to say so; the iPhone's Source page has no head and so no menu; the pick is one value per page for the whole library, so a second window follows it; with no pass picked the Preview draws a selected artifact's pass first (`SegmentDisplay.drawingOrder`) while the Reader and Segments show the working pass, and both menus name the working pass. Section I of `ui/panes-workspaces.md` proposes the Layout chip in the bottom bar of all three panes (`panes.choosers.chips-in-the-bottom-bar`). *Not built 2026-11-28 (the owner):* picking in the Pass menu changes the segments drawn and not the text the Source view, the Segments list and the Reader show, which stays the promoted content, and no surface says which reading, rendition, layout or flow is shown or what is promoted. The Pass menu is to be replaced in the Source head by Layout ▾ and Reading ▾: the `source.editor.shown.*` lines below, Steps 1.33 to 1.40, and the section "Layout and Reading" under these behaviours.
  *Owner ruling 2026-11-28 (amends "shown only when there is a choice"):* the readings menu is always in the head so a
  person learns what a reading is: the page's one reading named too, a greyed "No Reading Yet" with none, a tooltip
  saying what a reading is (`PassChoice.showsMenu`). Ordering the readings and marking the best are a manager item
  (they need the engine). Test: `fichero/Tests/Unit/general/Models/PassShownIsPickedTests.swift`.
- `source.editor.shown.layouts-and-readings-are-listed` — **[GAP]** (#6670; owner 2026-11-28: the Pass menu mixes two things, names its entries by model, runner and date instead of by artifact, and cannot pair a layout with another reading; the owner wants to see the order things were done in. Code: the page's passes come with its segments, `GET /api/segments/document/{doc_id}`, each with `working`, a rank and the maker's facts (`SegmentPass`: `name`, `provider`, `model`, `run_id`, `source_artifact_id`, `import_file`, `created_at`); a line's readings are rows on its segment with their own producer and `derived_from_artifact_id`, and no row stands for "one reading of the page"; a page-level text is a `transcription` or `translation` artifact or the page's `page_content` (what `resolve_transcript` reads); no route lists the three together) engine. A page has LAYOUTS and READINGS. A layout is geometry: regions, lines, baselines and their order, made by a segmentation run, an import or a person (a `SegmentPass` that is not a georeferencing pass). A reading is text: a LINE reading sits on one layout's lines (the readings on that pass's segments that came from one artifact, else from one run, else from one person), a PAGE reading has no geometry (a model's page transcription, a translation). One route, `GET /api/segments/document/{document_id}/layouts-and-readings`, lists both, each list newest first, every entry with: `id`, `kind` (`layout` or `reading`), `anchoring` (`lines` or `page`; a layout has none), `layout_id` (a line reading's layout; null otherwise), `artifact_name` (the artifact's own name, never built from model and date), `step`, `run_id`, `model`, `runner`, `import_file` for an import, `created_at`, `is_latest` and `is_best`. A line reading's `id` is the same on every call while its lines stand. Acceptance: a page with a Kraken layout of 09:00, a Read run on its lines at 09:05, a page transcription of 09:10 and an imported PAGE XML layout of 09:20 lists two layouts (the import first) and two readings (the page transcription first, `anchoring: page`, `layout_id: null`; the Read run second, `anchoring: lines`, `layout_id` the Kraken layout's), each named by its artifact. *Test:* `test_page_layouts_and_readings.py` (not yet written).
- `source.editor.shown.latest-and-best-are-marked` — **[GAP]** (#6670; owner 2026-11-28: which is the most current, and which is the best, are two questions and both are shown. Code: the engine ranks passes (`rank_passes`) and marks one `working` with a basis; nothing says which entry the last run made, and no reading of a whole page is marked) engine. In the listing, `is_latest` is true on every entry the page's LAST step run made and on no other; a new step run moves it. `is_best` is true on exactly one layout and at most one reading: the page's chosen default, which is what is promoted (the working pass for the layout; for the reading, question 1 below). The two can sit on different entries and the answer carries both. Acceptance: after a second Read run on a page whose first run's reading is the best, the new entry has `is_latest` and not `is_best`, the old one `is_best` and not `is_latest`. *Test:* `test_page_layouts_and_readings.py` (not yet written).
- `source.editor.shown.reads-take-the-shown-reading` — **[GAP]** (#6670; owner 2026-11-28: picking a reading looks like it does nothing, because the text every surface shows stays the promoted content. Code: `GET /api/segments/document/{document_id}/text` takes `pass_id`, `order` and `kind` and no reading; the segments answer fills each row's `text` with its counting reading (`_with_texts`); the Reader's page view route takes `pages`, `representation` and `artifact_id`) engine. The read routes take the shown layout and the shown reading and answer with THAT reading's text, so the app never stitches text itself: the segments answer (`layout`, `reading`) gives each line the shown reading's text for it and says which reading it is; the page's text route (`pass_id` as today, and `reading`) gives the shown reading's text, a page reading's whole text when the reading is page-level; the Reader's page view route takes the same two. With neither given, each resolves the page's promoted layout and reading, as today. A reading or layout the page does not have is refused in words (404, "This page has no reading …"), and a line reading asked for with another layout than its own is refused (409, naming both); nothing falls back to the promoted text. Choosing what is shown writes nothing: no choice row, no audit row, no change event. Acceptance: with a Kraken read promoted and a Claude line reading on the same layout, the segments answer with `reading=<Claude's id>` carries Claude's words on every line it read and the text route the same words joined; an unknown id answers 404 and no text. *Test:* `test_reads_take_the_shown_reading.py` (not yet written).
- `source.editor.shown.best-is-set-as-one-action` — **[GAP]** (#6670; owner 2026-11-28: promoted is the default for everyone and what exports use; promoting stays an explicit verb that can be undone. Code: a layout is promoted by `pass.choose_working`, undoable, its first choice undone by `pass.clear_working`; a line's reading is chosen by `reading.choose` and many by `reading.choose_many`; no action promotes one reading for a whole page) engine. Setting the best is ONE audited action with one undo: for a layout it is `pass.choose_working`, unchanged; for a reading it is a new action, `reading.set_best` (`document_id`, `reading`), that makes the reading the page's promoted one, so the read routes with no reading given, the exports and the next steps read it; its undo restores what was promoted before, line for line. It needs a person, as `pass.choose_working` does, and it refuses in words a reading the page does not have and a line reading whose layout is not the promoted layout ("Promote its layout first"). Acceptance: `reading.set_best` on Claude's reading moves `is_best` to it and the text route with no reading answers Claude's words; one undo moves both back; the audit shows one row. *Test:* `test_set_best_and_align.py` (not yet written).
- `source.editor.shown.page-reading-aligns-onto-a-layout` — **[GAP]** (#6670; owner 2026-11-28: a layout cannot be paired with another reading. Code: `POST /api/artifacts/{artifact_id}/align-transcript` hangs the page's own transcript, which it picks itself (`resolve_transcript`: the page content, else the newest transcription), on a `regions` artifact's live baselines through `align_and_build_artifact`; an exact line-count match saves an `aligned_transcript` artifact that becomes a pass, a mismatch saves nothing and answers both counts; it is not a registered action, has no undo, and no app screen calls it) engine and app. A page reading is paired with a layout by one audited, undoable action, `reading.align_to_layout` (`document_id`, `reading`, `layout`), which reuses that alignment with the reading and the layout the person named and makes a LINE reading on that layout's lines; the page reading stays, the new reading is listed as made from it, and nothing is promoted. It refuses in words when it cannot fit and writes nothing: "28 lines of text, 31 lines on the page: not aligned", a reading with no text, a layout with no lines, a reading that is already on lines. Its undo removes the line reading it made. In the app it is **Align to Layout…** in the Reading menu, enabled on a page reading, naming the shown layout; the refusal is shown as the engine worded it. Acceptance: aligning a 31-line page transcription onto a 31-line Kraken layout adds one reading under "On these lines" with 31 lines of text; ⌘Z removes it; a 28-line text is refused with both counts and the menu is unchanged. *Test:* `test_set_best_and_align.py` (not yet written), `ShownReadingMenuTests.swift` (not yet written).
- `source.editor.shown.layout-and-reading-menus` — **[GAP]** (#6670, #6741; owner 2026-11-28, replacing the Pass menu of `source.editor.pass-shown-is-picked` in the Source head. Code: `PassPickerMenu` lists passes titled by `ReadingOrderChoice.passLabel`, maker and date, the working pass first and marked "promoted" or "default" (`PassChoice.items`), and is hidden with fewer than two passes (`PassChoice.offersChoice`); on the owner's polish branch the head's content controls mount it beside the renditions menu and always show it; neither tree has a reading entry, a section, a Latest tag or a bold entry) app. The Source head carries **Layout ▾** and **Reading ▾**, always shown, in place of the Pass menu; both are the one picker (`PassPickerMenu` and `PassChoice` extended, never a second picker) fed by the engine's listing. Each entry's title is its artifact's name; under it, and in its tooltip, the step, the model, the runner and the date and time. Entries are newest first. The entry the last step run made carries the tag **Latest**; the page's best is **bold**; one entry can be both, two entries can each be one, and both always show. The shown entry has the checkmark. Reading ▾ has two sections, **On these lines** (the line readings of the layout shown) and **Page text** (the page readings), then **Align to Layout…** and **Promote…**; Layout ▾ ends with **Promote…**. Each menu's own title is the shown entry's name. A page with no layout shows Layout ▾ greyed as "No Layout Yet", one with no reading shows "No Reading Yet", each with a tooltip saying what the thing is. Acceptance: on the page of the listing's acceptance, Layout ▾ lists the import, then the Kraken layout in bold; Reading ▾ lists the Read run under "On these lines" when the Kraken layout is shown and nothing there when the import is, and the page transcription under "Page text" tagged Latest. *Test:* `ShownReadingMenuTests.swift` (not yet written); the Pass menu's own test, cited on `source.editor.pass-shown-is-picked`, is rewritten with it.
- `source.editor.shown.one-shown-layout-and-reading-per-page-per-window` — **[GAP]** (#6670; owner 2026-11-28: the menu changes only the segments drawn. Code: `SegmentStore.pickedPassByDocument` is one pass id per page for the whole library, so every window follows it, and it is lost on quit; `workingSegments` and `SegmentDisplay.drawingOrder` read it, so the overlays, the Segments and Order lists and the Reader's Lines change; each row's text is still the counting reading the engine sent, and the Reader's page text is the engine's text for the working pass) app. Each window holds, for each page, ONE shown layout and ONE shown reading, apart from what is promoted. With nothing picked a page shows what is promoted. Picking in either menu changes what EVERY surface of that page in that window shows, at once: the page's overlays, the Source's text and its inline text, the Segments list's row text, the Reader's lines and the Reader's page text; each asks the engine for the shown pair (`source.editor.shown.reads-take-the-shown-reading`) and none joins text itself. Picking promotes nothing and a second window on the same page is unchanged. Picking another layout shows that layout's best reading, else its newest, and the Reading menu's title changes with it. A shown entry the page no longer has falls back to the promoted one, and the head says so. `pickedPassByDocument` becomes this one value (a rename, every reader repointed in one commit). Acceptance: with a Kraken read promoted, picking Claude's reading in the Source head changes the words in the Segments rows, the Reader's lines and the Reader's page text to Claude's; a second window still shows Kraken's; Reading ▾ › the promoted entry puts the first window back. *Test:* `ShownReadingSurfacesTests.swift` (not yet written); the Pass menu's own test, cited on `source.editor.pass-shown-is-picked`, is repointed in the renaming commit.
- `source.editor.shown.every-surface-says-what-is-shown-and-promoted` — **[GAP]** (#6670; owner 2026-11-28: no surface says which reading, rendition, layout or flow is on screen, or what is promoted. Code: the Pass menu's title names the pass shown; the Reader's Lines label each line "<who> · <level>" (`ShownReadingLabel`); the Segments view's Metadata and list heading name none of them, and no surface names what is promoted beside what is shown) app. Three places name the shown reading and layout and what is promoted, in words, from the one shown value: the Source head's Layout ▾ and Reading ▾ titles; the Segments view's list heading and its Metadata ("Reading: Claude transcription · not promoted", "Layout: Kraken lines"); the Reader's head. Where the shown entry is not the promoted one, the label says so and names the promoted one ("Promoted: Kraken lines") with **Promote…** beside it; where it is, the label reads "promoted" and there is no button. Promote… asks once, naming both ("Make "Claude transcription" this page's promoted reading? Exports and the next steps will read it."), runs the one set-best action and is undone by ⌘Z. A page on a flow names the flow, and a page showing another rendition than the original names the rendition, in the same label. Acceptance: with Claude's reading shown and Kraken's promoted, the three places each read Claude's name, "not promoted" and "Promoted: Kraken …"; Promote… then ⌘Z leaves the labels as they were, and after Promote… alone they read "promoted" in every window. *Test:* `ShownReadingLabelTests.swift` (not yet written).
- `source.editor.shown.renditions-stay-their-own-menu-shown-where-there-is-a-choice` — **[GAP]** (#6670, #6741; owner 2026-11-28: renditions are empty on most pages. Code: on this tree the renditions menu is drawn in `PreviewHeadControls.swift` only for a page with more than one rendition, with ▲▼ beside it; on the owner's polish branch the interim change "renditions and readings always in the head" shows it on every page, "Original" alone where there is no other, and drops ▲▼) app. Renditions stay a third choice and do not fold into Layout: a rendition is an image, a layout is geometry measured on one, and one image carries many layouts (question 4 below). The renditions menu is shown only on a page that has more than the original; a page with the original alone shows no renditions menu, and the interim always-shown menu goes when this is built. Where it shows, it is named by the rendition shown, sits before Layout ▾, and the entry the shown layout was measured on is marked. Acceptance: a page with only its original shows Layout ▾ and Reading ▾ and no renditions menu; after Enhance the menu appears, naming "Enhanced". *Test:* `RenditionsMenuShownTests.swift` (not yet written).
- `source.editor.shown.page-text-has-a-panel` — **[GAP]** (#6670; owner 2026-11-28. Code: a page reading has no lines, so the Source view draws nothing for it; the Reader's Content shows a transcription or translation artifact through its own Showing ▸ choice, which no other pane follows) app. When the shown reading is a page reading, the Source view shows its text in a panel beside the page, headed by the reading's name, selectable and scrolling on its own, with the page's overlays still drawn from the shown layout and carrying no text; the Reader's page view shows the same text from the same shown value. The panel closes when a line reading is shown. An empty page reading says "This reading has no text". Acceptance: picking a page transcription under "Page text" opens the panel beside the page with its words and the Reader's page view shows the same words; picking a line reading closes the panel and the words are on the lines. *Test:* `ShownReadingSurfacesTests.swift` (not yet written).
- `source.editor.shown.seen-in-the-running-app` — **[GAP]** (#6670; owner 2026-11-28) app. One window test, on the engine harness with a seeded page, does the three things a person does: runs a step and sees its entry at the top of its menu tagged Latest; picks a reading that is not promoted and sees the Segments list's rows and the Reader's lines change to it; aligns a page reading with Align to Layout… and sees its words on the lines. A harness that cannot start fails the test, never skips it. *Test:* `LayoutAndReadingUITests.swift` (not yet written).
- `source.editor.shown.manual-says-layouts-readings-renditions` — **[GAP]** (#6670; owner 2026-11-28. The user manual has no section on renditions, layouts or readings: `git grep -i rendition` over the user guide finds none) the user manual gains a section "Renditions, layouts and readings" that covers: what each of the three is, with one page as the example (an enhanced image; Kraken's lines and an imported PAGE XML; a line reading and a page transcription); that what is shown is the window's and what is promoted is everyone's and is what exports and the next steps read; how to read the two menus (newest first, Latest, bold for the best, the two Reading sections); how to promote and undo it; how to align a page reading onto a layout and what a refusal means; where the labels are in Source, Segments and the Reader; and when the renditions menu appears. *Test:* `scripts/check_spec_manual_refs.py` once the section's path is declared in this spec's `Manual:` line.
- `source.editor.orders.a-flow-is-made-and-followed-across-pages` — **[PARTIAL]** (#6421; owner 2026-11-11: "Flow I've not tested, make sure we can do it." Code: the engine's `flow` kind is the one order that may cross pages (`reading_order.place` skips the pass check for a flow), with `flows_continuing_onto` and `GET /api/reading-orders/flows/onto/{document_id}` and the neighbours route; the picker offers New Flow… (`ReadingOrderPicker`, an audited `reading_order.create`); never yet tried in the running app) a person makes a flow from the picker on one page, adds a region or line from the next page to it, and steps Next and Previous along it from either page; the second page's picker lists the flow as continuing onto it; the Order list shows its entries from both pages, each labelled with its page; ⌘Z undoes the make and each add. Acceptance: on page 1 New Flow… "Letter", add region 2 of page 1 and region 1 of page 2, Next from page 1's region lands on page 2's, page 2's picker shows "Letter (flow)", ⌘Z three times leaves no flow. *Test:* the existing `test_flows_that_could_continue_onto_a_page.py` and `ImportedPageDrawsItsBoxesTests` flow cases; `ReadingOrderFlowTests.swift` (to be written) after the run in the app names what breaks. Built: the picker makes a flow (New Flow…), lists a flow continuing onto the page with Continue a Flow Here, and Next along a flow opens the next page; the engine offers the flows that could continue onto a page (fichero/fichero/Views/Components/ReadingOrderPicker.swift, fichero-server/src/fichero_server/api/routes/document/reading_orders.py). Tests: fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift::testTheOrderPickerListsNamedOrdersAndAFlowWhoseNextOpensTheNextPage and fichero-server/tests/unit/api/test_flows_that_could_continue_onto_a_page.py. Not built: the run in the running app that the owner asked for, and the Order list labelling each entry of a flow with its page.
- `source.editor.orders.managed-in-one-sheet` — **[GAP]** (#7109; owner 2026-11-28: there is no place to rename, duplicate, delete or reorder a page's layout orders, or to pick the default among them. Decision, written here: ONE place, a **Manage Orders…** sheet; no second editor anywhere. Prior art, from the macOS apps as the author of this line recalls them, to be checked against the running apps before the sheet is called done: Xcode's Manage Schemes sheet is the closest, a list whose rows rename in place and drag to reorder, + and − under it, Duplicate in the menu beside them, and a per-row column for what is shared, which is the place of the Default badge here; Finder's tags (Settings › Tags) rename in place, drag to reorder and have + and −, with no duplicate; Mail's Smart Mailboxes are renamed and duplicated from the mailbox's own menu and edited one at a time in a sheet, which is the pattern NOT taken: one sheet for the whole list) the sheet opens from the order menu of the Order mode (**Manage Orders…**, the last item of `ReadingOrderPicker`'s menu, so in the Inspector and in the Order pane, `source.editor.orders.one-control-on-every-surface`) and from **Page › Orders › Manage Orders…**. It lists the page's orders in their own order (`source.editor.orders.rename-duplicate-default-reorder-are-audited`), one row each: the name, edited in place (Return commits one `reading_order.rename`; Escape puts the old name back); the origin in words, one of "as written", "imported", "made by hand", "by a step" (from `kind` and `provenance_kind`, `source.editor.orders.say-where-they-came-from`); the count of its entries; and a **Default** badge on the one default order. Under the list: **+** with two items, New Empty Order (the existing `reading_order.create`) and New From “<the selected order>” (`reading_order.duplicate`); **Duplicate**; **Delete** (`reading_order.delete`), disabled on an as-written order with the reason beside it ("The as-written order is the page's own order and cannot be deleted"); **Set as Default** (`reading_order.set_default`); and a drag of a row to reorder (`reading_order.reorder`), with **Move Up** and **Move Down** buttons for the keyboard, sending the same action; the **+** menu is labelled "New Order" for VoiceOver. The as-written order's name is not edited (the engine finds a pass's own order by that name), and its row says so. Every verb is ONE audited action and one ⌘Z; a refusal from the engine is shown in the sheet in the engine's words, and the list is re-read after every change. The sheet's rules live in one model (`ManageOrdersModel`), which the views read. Acceptance: open Manage Orders… from the Order mode's menu, rename a hand-made order, and the menu lists the new name; Delete is disabled on the as-written row with its reason; Set as Default moves the badge to that row and no other row has it. *Test:* `ManageOrdersModelTests.swift` (rename commits; delete disabled with a reason; Set as Default badges the row), `ManageOrdersUITests.swift` (the acceptance's first sentence, in the running app).
- `source.editor.orders.rename-duplicate-default-reorder-are-audited` — **[GAP]** (#7109; engine. Code today: `reading_order.create`, `.delete` and `.restore` only; `reading_order.delete` refuses nothing; no order is stored as the default and the orders have no order of their own, the list route sorts them by kind, pass and name) four actions through the actions door, each undoable, journalled as `reading_order.create` is, each write-checked on the order's page (its `order_id` or `document_id` is a target of the registry's check). **`reading_order.rename`** (`order_id`, `name`) sets the name, trimmed; it refuses in words an empty name, a name another live order of the page already has (compared without case), the name `as-written` (kept for a pass's own order), and a rename OF an as-written order; its undo writes the old name back. **`reading_order.duplicate`** (`order_id`, optional `name`) makes a new order over the same pass with a copy of every entry, nesting and positions kept; the name is the one given, else "<name> copy", numbered until no live order of the page has it; a given name that is taken is refused; a copy of an as-written order is of kind `imposed` (it is a person's order, not the pass's own); provenance and maker come from the caller; its undo is `reading_order.delete` of the copy. **`reading_order.set_default`** (`order_id`) marks that order the page's default and unmarks every other order of the page in the same action (its named undo is `reading_order.restore_default`), so a page never holds two; its undo puts the mark back where it was (or on none). **`reading_order.reorder`** (`document_id`, `order_ids`) stores the orders' own order; `order_ids` must be the page's live orders, each once, else it is refused in words; its undo stores the sequence that was listed before. **`reading_order.delete`** now refuses an order named `as-written` ("the as-written order is the page's own order and cannot be deleted"). A person's delete is that action; the undo of a `reading_order.create` is its own action, **`reading_order.discard`** (`order_id`), which soft-deletes the order the create made whatever its name, so a default-named create (an as-written order) is still one ⌘Z; `discard` is not offered by any menu. The list route (`GET /api/reading-orders/document/{id}`) answers the orders in the stored order (an order never placed sorts after the placed ones, by the rule the route had) and carries `is_default` on each: true on the marked order, else on the working pass's as-written order, so exactly one live order is the default whenever the page has an as-written one. What the default feeds (the Reader, the export, next steps) is `source.editor.orders.the-page-order-is-chosen-and-badged` and is not built by this line. PAGE XML, read for this: `ReadingOrder` holds one root group (`OrderedGroup` or `UnorderedGroup`, with nested indexed groups and `RegionRefIndexed`), so a PAGE file carries ONE order per page and no default among several; the names, the default and the orders' own order are this model's, and an export writes the one order it is asked for. *Test:* `test_reading_order_manage_7109.py` (each action, its undo, its refusals; the list answer's order and `is_default`).
- `source.editor.orders.flows-listed-changed-and-removed` — **[GAP]** (#7109; engine and app. Code today: a flow is a `reading_order` of kind `flow` whose entries may sit on several pages; `GET /api/reading-orders/flows/onto/{document_id}` lists flows that COULD continue onto a page; nothing lists the continuations a page already has, and a continuation is changed only by removing and placing entries by hand. PAGE XML, read for this: `continuation` on a region (and on a reading-order group) is a boolean, "this continues another, in the previous column or page"; it names no target, so a reader of the file cannot follow it; a flow here records both ends) a **continuation** is two neighbouring top-level entries of one flow whose segments are on different pages. `GET /api/reading-orders/flows/document/{document_id}` lists a page's continuations, outgoing (the first segment is on this page) and incoming (the second is), each with the flow, both segments, both pages and their names, a label for each end (the segment's kind and its number among its page's segments of that kind in page order, "Region 3") and the id of the second entry; continuations whose other page the caller may not read are left out and counted in `withheld`. **`reading_order.flow_update`** (`order_id`, `entry_id`, `segment_id`) points a continuation's second entry at another segment, the entry keeping its place; it refuses in words an order that is not a flow, an entry that does not continue from another page, a segment the flow already holds, and a segment on the same page as the one it continues from ("a flow continues onto another page; that segment is on the page it comes from"); its undo points the entry back. **`reading_order.flow_remove`** (`order_id`, `entry_id`) ends the flow before that entry: the entry and every entry after it leave the flow, the segments untouched; its undo writes those entries back as they were. Both are undoable, journalled, and write-checked on the flow's page. The sheet (`source.editor.orders.managed-in-one-sheet`) has a **Flows** section under the orders: one row per continuation, "Region 3 → continues on <page>, Region 1" for an outgoing one and "Region 1 ← continues from <page>, Region 3" for an incoming one, with **Follow** (opens the other page and selects the segment), **Change Target…** (for a continuation arriving on this page, a menu of this page's segments the flow does not hold; for one leaving it, the item is disabled with "Open <page> to change where it arrives"), and **Remove**. Under the rows, **Continue a Flow Here** lists the candidates of `flows/onto` as the picker does. Acceptance: a flow from page 1's region onto page 2's region 1 is listed on both pages; Change Target… on page 2 to region 2 moves the arrow's end, one ⌘Z moves it back; Remove ends the flow on page 1, one ⌘Z brings page 2's entries back. *Test:* `test_flow_continuations_7109.py` (the list from both pages; update, remove, their undo and refusals), `ManageOrdersModelTests.swift` (the row sentences; Change Target disabled with its reason on an outgoing row).
- `source.editor.orders.outline-lists-orders-and-flows-read-only` — **[GAP]** (#7109) the Inspector's Outline view lists the page's orders (name, origin, the Default badge) and its continuations (the sheet's sentences) as read-only rows under an **Orders and Flows** heading, with **Manage…** beside the heading opening the sheet of `source.editor.orders.managed-in-one-sheet`. No verb is on these rows: the sheet is the one editor. The rows come from the same model as the sheet's. *Test:* `ManageOrdersModelTests.swift` (the outline rows are the sheet's rows).
- `source.editor.select-takes-you-there-and-back` — **[GAP]** (#6413; owner 2026-11-08. Code: ONE reveal exists, `InspectorPath.reveal(segmentIds:into:documentId:store:)` behind `WindowState.revealSegments`, selecting in the shared `RegionSelection` and writing `revealRect` and `revealCount` so the owning Preview scrolls and zooms (#5424); its callers are the Reader's line click, the Order list's DOUBLE-click, the knowledge graph's source click and the Shortcuts intent; a single click in the Segments pane or an Inspector row does not reveal, the other panes do not scroll their own row, and no Back exists) selecting a segment anywhere, a single click in the Segments pane, the Inspector's hierarchy rows or the Reader, calls the ONE reveal, so the Preview scrolls and zooms to it and EVERY pane scrolls its own row into view on `revealCount` (the Segments pane, the Inspector, the Reader's Lines mode); and the jump can be undone: Back returns the Preview's zoom and every pane's scroll to where they were before the reveal, Forward redoes it, as entries on the WINDOW'S EXISTING navigation history (`AppNavigationHistory`, `NavigationHistoryManager`, the Library's Back and Forward items and chords), never a second stack; a reveal pushes one entry with the previous view state and the previous selection; ⌘[ and ⌘] are those items' (focus-scoped beside the Set Up pager's, the uniqueness test deciding). Acceptance: clicking a line in the Segments pane zooms the Preview to it, scrolls the Inspector to it and lights it in the Reader; Back restores the earlier zoom and selection; Forward returns. *Test:* `RevealAndBackTests.swift` (not yet written; every surface's click reaches the one reveal; each pane's scroll on `revealCount`; the history entry's state and its Back through the real navigation history), the existing `ContentViewRestoredSelectionTests.swift`.
- `source.editor.group-makes-a-parent-from-the-selection` — **[PARTIAL]** (#6413; owner 2026-11-08: Group Into Region and Make Line from Words, the inverse of Split. Code: `segment.merge` joins INTO a survivor and makes no parent; `segment.update_many` is attribute-only by design (kind, furniture, cascade facts; not shape, not parent); `segment.update` re-parents ONE segment; `segment.create_many` creates N; so a group today is N+1 actions and N+1 undos. Manager 2026-11-08: no new action) **Group / Make New From Selection** takes two or more selected segments of one level (words, lines or regions, same pass) and makes a NEW parent of the next coarser kind (words → a line, lines → a region, regions → a region; `source.editor.regions-nest`'s kind table decides and refuses the rest in words) whose shape is the union of the children's boxes and outlines (the hull), re-parenting the originals as its children in their page order, as ONE audit SET undone whole: `segment.create` for the parent and `segment.update_many` gaining `parent_segment_id` (a parent is not an anchor, so the attribute-only rule stands; the same cycle and same-pass checks as a single re-parent), the app sending the two and holding their audit ids as one ⌘Z step through the engine's set undo (`POST /api/actions/audit/undo` with `audit_ids`, `safety.undo.a-set-is-undone-whole`); **Ungroup** is the reverse, `source.editor.deleting-a-parent-asks`' lift: `segment.update_many` lifting the children to the parent's parent, then `segment.delete` of the parent, the same set undo. Both are items of the one table on every door (Edit › Segments ▸, every context menu, the Inspector's hierarchy) with one icon each (`rectangle.3.group` Group, `rectangle.3.group.bubble` Ungroup) and chords proposed for the uniqueness test (⌥⌘G Group, ⌥⇧⌘G Ungroup; ⌘G is Find Next); Group is disabled with its reason for a mixed-level or cross-pass selection or fewer than two. Acceptance: select four words of a line that has none and Group: one new line holding them, listed once under its region, one ⌘Z removes the line and frees the words; select three lines and Group: a region around them with the three as its children; Ungroup on it lifts the three and removes it with one ⌘Z. *Test:* `test_group_is_one_audit_set_6413.py` (to be written; the two actions' rows undone whole; the kind table's refusals; the hull), `GroupUngroupTests.swift` (to be written; the item's enabled rule, the two calls, the set held as one undo step). Built: Make Region from Lines (⌘G) makes a region around two or more lines of one parent and moves them into it, and Ungroup Region lifts them and removes it, each as ONE engine action (`segment.group_lines`, `segment.ungroup_region`) with one undo, in Edit › Segments and the shared context menu (fichero-server/src/fichero_server/api/routes/document/segments.py, fichero/fichero/Views/Components/SegmentVerbMenu.swift). Tests: fichero-server/tests/unit/api/test_segment_group_lines.py::test_three_lines_become_one_region_with_three_children_and_the_union_box and ::test_one_undo_takes_the_region_away_and_puts_the_lines_back, fichero/Tests/Unit/general/Views/Preview/SegmentGroupLinesTests.swift. Not built: words into a line and regions into a region, the two icons and the ⌥⌘G chords; it was built as its own actions, not as the audit set of create and update_many this line rules.
- `source.editor.levels-section-and-working-text` — **[GAP]** (#6429; owner 2026-11-08, decision 5; the look of 2026-11-08 is folded into this line and `source.editor.levels-shown-side-by-side-and-switched`. Code: five fixed levels plus translation with the choice and the counting worked out per kind AND level (`source.reading.counts-per-level`, `segment_readings.counting_by_kind_and_level`), readings carrying `level`, `created_by`, `read_from` and their run; the Normalise step runs once per level asked (`source.recipe.into-what-is-a-multi-select`, `start.LEVEL_PROMPTS`, `run_titles`); the Inspector's Text section lists a segment's readings flat with Make This Count and Edit… (`InspectorReadingEditor`, `representation.create`); no level grouping, no level switch in the Reader or Preview, no statement of what a step reads or writes) the segment Inspector (and the page level of its path) has a **Levels** section: one row per level in the fixed order (As written, Expanded, Regularised, Modernised, Graphemic, Translation <tag>) built from the readings the segment has, each row showing the COUNTING reading's text at that level in the segment's direction and, under it, who made it ("by <model> in <run>, <when>", "by <person>", "corrected by <person>"); two badges, **Shown** on the level the window shows and **Working text** on the level the next steps read; the verbs on a row: Show This Level, Make This Count (the existing choice when the level has several readings), Edit… (the existing editor, the correction a new reading at THIS level), Compare Levels…, and **Use as Working Text**; a level the segment lacks is a quiet row with **Make <level>…**, which runs the existing Normalise step for that level on this page or these N lines through the selection-scoped start (`ui/menus-and-commands.md` Step 1.1), priced first when the model is in the cloud, or Type a Reading… at that level; at the page level the same rows count the page's segments per level ("Modernised: 112 of 118 lines") and Make <level>… runs on the page. **The working text** is `as_written` by DEFAULT and the person can change it, per page or for the project (the page's choice winning), as one audited setting with one ⌘Z, read by every later step (Names, Dates, Statements, normalisation of a further level, export and the page's constructed text, `source.model.page-text-is-constructed-from-the-segments`) in place of as_written; the Working text badge and the step lines say which. Acceptance: a line with as_written, modernised and a translation shows three rows with their makers; Use as Working Text on Modernised moves the badge, and the next Names run on the page reads the modernised text (its row says so); Make Expanded… on a page without it runs the Normalise step for that level on that page alone. *Test:* `InspectorLevelsTests.swift` (not yet written; the rows from a readings list, the badges, the verbs' calls), `test_working_text_is_read_by_later_steps_6429.py` (not yet written; the default, the page's choice winning, the step reading it), the existing `test_reading_levels.py`.
- `source.editor.levels-shown-side-by-side-and-switched` — **[GAP]** (#6429; owner decision 5) the levels are SEEN SIDE BY SIDE, working text | normalised or modernised | translation, in the Compare component (`CompareViewModel`: Side by Side, Overlay, Wipe and Flip) with LEVELS as its sides for the page or the selection, line by line, differing words marked as readers' disagreement is marked, opened from the Inspector row's Compare Levels…, from Edit › Segments ▸ and from the Reader bar; the compare answer chooses its sides by level where it chooses readers today (`GET /api/documents/{page_id}/compare-readers` gains `levels=a,b`; the one contract addition, named); and ONE shared `shownLevel` per window drives the Reader's text, its Lines mode and the Preview's inline text, falling back to the working text where a segment lacks the level and marking the fallback faintly, never blank; the switch is a menu on the Reader bar and View › Reading Level ▸, with chords PROPOSED for the uniqueness test: ⌥⌘↑ / ⌥⌘↓ step the shown level, ⌥⇧⌘W Use as Working Text, ⌥⌘L Compare Levels… (⌥⌘L is the loupe today: the test decides and the loser moves). Acceptance: switching the shown level to Modernised re-reads the Reader and the Preview's inline text; Compare Levels on a page lays working text and translation side by side with the differing words marked; the Inspector's Shown badge follows. *Test:* `ShownLevelTests.swift` (not yet written; the shared state, the fallback mark, the menu and chords), the existing `CompareViewTests.swift` and `test_compare_readers_5900.py` extended for the level sides. *Not built 2026-11-28 (view choosers review):* no level state or switch exists in any pane, window or menu; the Reader's Lines label and the Inspector's reading rows name a reading's level, read-only (`ShownReadingLabel`, `InspectorTextSection`); the page text route and the Reader's view route take no level, so the engine cannot yet answer a page at Modernised; the app keeps which reading counts per kind and not per level (`InspectorText.counting`). Where the switch lives is question 1 of the review, and whether one level per window still stands is its question 4 (`panes.choosers.one-page-view-per-window`).
- `source.editor.mark-a-stretch-unclear-from-the-reader` — **[PARTIAL]** (#6451, the owner's second paragraph of 2026-11-08 21:19, its own issue to open; Code: the engine's `editorial.record` takes `segment_id`, `kind` (unclear, lost, restored, supplied, superfluous, deleted, added), `representation_id`, `char_start` / `char_end` in code points of that reading, `reason`, `place`, `certainty`, is audited and undoable with `editorial.withdraw` as its inverse (`api/routes/document/editorial.py`; `source.sure.editorial-facts`), and the facts are drawn as the editor's signs where the reading is shown; the ONLY app door is Inspector › Certainty and Damage › Mark (`InspectorEditorialSection`, `InspectorEditorial.record`), which spans the WHOLE counting reading, `charStart` 0 to its end; the Reader's Lines row (`ReaderLineRow`, `ReaderLineEditor.reading`) and Content lens show the counting reading and publish their text selection as UTF-16 offsets on `.readerTextSelection` (`postReaderSelection`), and the page text's line map (`page_text_cache.line_map`) gives each line's span) a person marks a STRETCH of a line from the Reader: select a word or more in a Lines row or in the Content lens and choose **Edit › Mark ▸ Unclear** (also **Lost** and **Supplied**, cheap because the action and the signs exist: Lost is a position with no span, the engine's `position_only` rule, placed at the selection's start; Supplied spans the selection), from the menu bar, the Reader's context menu or the chord; the app sends `editorial.record` with the line's segment id, the counting reading's id and the selection converted to that reading's code points (the Content lens through the line map to the line, then to code points; a selection across two lines makes one fact per line in one audit set, as Step 1.16 batches), the same request the Inspector sends with a span instead of the whole; one ⌘Z withdraws it (`editorial.withdraw`, the existing inverse), **Withdraw Mark** on a marked stretch's context menu does the same by hand; the mark is DRAWN on the stretch wherever that reading is shown, the Reader's rows, the Preview's inline text (`OCRGeometryOverlay`) and the Inspector's Text section, as the editor's signs already drawn, and the Certainty and Damage section lists it with its extent as "letters a–b" (the words it has). No new action or route. The chord: **⇧⌘U Mark Unclear** PROPOSED for `MenuShortcutUniquenessTests` (⌘U is Underline, a standard chord, untouched; ⌥⌘U is the Editing bar's Select Text tool, `PreviewMarkupToolsRow`; ⇧⌘U is in neither section 4's complete list nor the sources; the ⇧ variant of the mnemonic key is the audit's pattern), Lost and Supplied menu only; one row in the command table, Edit › Mark ▸ (Unclear, Lost, Supplied, Withdraw Mark), surfaces R, I, P (the inline text), icon `questionmark.square.dashed`. Acceptance: selecting "Cucharas" in a Lines row and pressing ⇧⌘U records one unclear fact spanning those code points, drawn in the row, the Preview's inline text and the Inspector, listed as "letters 1–8"; ⌘Z withdraws it everywhere; a selection across two lines makes two facts under one undo; the Inspector's whole-segment Mark is unchanged. *Test:* `ReaderMarkUnclearTests.swift` (to be written; the selection to code points per line, the one request per line in one set, the three kinds' spans, the chord through the uniqueness test), `test_editorial_record_a_stretch_6451.py` (to be written; a span inside the reading accepted, out of range refused in words, withdraw as the undo), the existing `test_editorial_facts.py` and `MenuShortcutUniquenessTests.swift`. *Spec change:* 2026-11-08 21:25, the owner's three amendments; `source.sure.editorial-facts` untouched. Built: the engine takes a span inside a reading for a mark and refuses one out of range (fichero-server/src/fichero_server/api/routes/document/editorial.py), and `ReaderMark.requests` turns a selection into one request per line in code points (fichero/fichero/Models/ReaderMark.swift, no caller yet). Tests: fichero-server/tests/unit/api/test_editorial_facts.py::test_a_span_is_refused_unless_it_names_a_reading_of_this_segment_and_fits_in_it, fichero/Tests/Unit/general/Models/ReaderMarkTests.swift::twoLines. Not built: Edit › Mark ▸ and ⇧⌘U, the one audit set, the signs drawn on the stretch, Withdraw Mark and the letters a–b extent, as the first-slice line below lists.
- `source.editor.mark-a-stretch-first-slice` — **[PARTIAL]** (#6454; first slice of Step 1.19, the build of `source.editor.mark-a-stretch-unclear-from-the-reader`, whose text stays as written; pinned by the existing `fichero-server/tests/unit/api/test_editorial_facts.py` (a span inside the reading, one past the end refused, ⌘Z withdraws) and `fichero/Tests/Unit/general/Models/ReaderMarkTests.swift`) the engine takes a span for Unclear, Lost and Supplied; `ReaderMark.requests` turns a selection over the shown lines into one `editorial.record` request per line, in code points, on the reading shown for that line. NOT built: Edit › Mark ▸ with ⇧⌘U (a menu item nothing publishes a selection to is permanently disabled, which `test_every_declared_focused_value_is_published` forbids, so it waits for the Reader surface that carries the selection: the Lines rows are SwiftUI Text with no selection range), sending the requests as one audit set, the signs drawn in the Lines row and the Preview's inline text, and Withdraw Mark.
- `source.editor.the-shown-reading-is-the-counting-one-and-says-so` — **[PARTIAL]** (#6451; the owner's question 2026-11-08: when a line's text is shown in the source pane, how is the reading chosen? **The rule today, read from the code** (`models/readings.py` `resolve_counting`, pure; `segment_readings.counting_readings`; `source.reading.chosen-is-worked-out`, `source.reading.chosen-follows-project-rule`, `source.reading.counts-per-level`): every surface shows the COUNTING reading of kind transcription at the working text's level (`counting_level`: the reading's own level, else as written): (1) a LIVE person's choice (`ReadingChoice`, newest first, skipped when it names a retracted or absent reading) wins in any project; (2) else a person's correction retires the reading it corrects (`derived_from_representation_id`, #5175); (3) else in a RELAXED project the newest person's reading, else the best machine's (`_best_machines_first`: a checked one, then the reader that measured better on this project, then the newest; the date only breaks ties), labelled "not yet checked"; in a STRICT project one person's reading counts, SEVERAL people's readings make NONE count (`source.reading.equal-alternatives`), and machines alone give the best machine's, labelled. The Preview's inline text (the source pane; the segment list's `text`, filled per batch by `counting_readings`), the Reader's Lines row (`ReaderLineEditor.reading`) and the Inspector's Text section (`InspectorText.Counting`, its basis words) all read that one answer; the ONE divergence: the Lines row falls back to the segment's stored `text` when nothing counts (`shownWords`), so a strict project with two people's readings shows an unlabelled text there and nothing in the Preview; and only the Inspector SAYS the basis, the Preview and the Reader show bare words) the shown reading is ALWAYS the counting answer, VISIBLY LABELLED, with a SWITCHER on the line: wherever a line's text is shown, the Preview's inline text, the Reader's Lines row, the Content lens's line and the Compare and disagreement views' line heads, the line carries ONE small label (the text budget of `ui/menus-and-commands.md` `menus.less-text-more-indicator`): "<reader or person> · <level>" and a basis glyph (a check for chosen, a person glyph for a person's reading or correction, a hollow circle for a machine's not yet checked, a dash for none counts), the basis words in the tooltip and accessibility label as `InspectorText.Counting` has them; the label is a **menu**, the switcher: every reading of the line grouped by level in the fixed order, the counting one checked, each row "<reader or person> · <level> · <when>", a pick calling `reading.choose` for THIS segment with `expected_counting_id` (`source.compare.pick`; a person only; one ⌘Z; 409 re-reads), the same rows and verb as the Inspector's Text section, the Levels section (Step 1.17) and the popover of `source.disagree.popover-lists-every-reader-and-the-lines-other-readings`, ONE row model for the four; the Lines row's fallback to the stored `text` goes: when nothing counts the row shows the newest person's reading with the dash glyph and the label "N readings, none chosen" and the switcher offers them (DECIDED by the owner 2026-11-08 21:50: the newest person's reading, so labelled; never a blank line, never an unlabelled text). Acceptance: a line read by Kraken and corrected by a person shows the correction with the person glyph and "<person> · as written"; the switcher on it lists Kraken's and the correction, picking Kraken's moves the check and the Preview's inline text, the Reader row and the Inspector change together, ⌘Z moves it back; in a strict project with two people's readings the row shows the newer with the dash and "2 readings, none chosen", never the stored text. *Test:* `ShownReadingLabelTests.swift` (to be written; the label and glyph per basis from the counting answer, the switcher's rows from the readings list, the pick's call, the fallback gone), `test_shown_text_is_the_counting_answer_6451.py` (to be written; the segment list's text equals the counting answer per rule, none-counts gives no text and the newest person's id for the label), the existing `test_counting_and_working_pass.py` and `test_reading_levels.py`. *Spec change:* 2026-11-08 21:25; `source.reading.chosen-is-worked-out` and `source.reading.chosen-follows-project-rule` untouched, restated here as the rule the surfaces obey. *Note 2026-11-11 (owner: the Inspector's segment pane says "Text", then "Transcription"; "it could be reading, no? these aren't renditions"):* the section is headed **Readings**, the engine's and these specs' word; each group under it is headed by the reading's kind (Transcription, Translation, ...). A rendition is a picture of the page, never a reading. Built: the Reader's Lines row draws the label from the counting answer and, where none counts, shows the newest person's reading with the dash and the count (fichero/fichero/Models/ShownReadingLabel.swift, fichero/fichero/Models/ReaderLines.swift); the segment list row carries the basis, level and maker (fichero-server/src/fichero_server/api/routes/document/segments.py). Tests: fichero/Tests/Unit/general/Models/ShownReadingLabelTests.swift::noneChosen, fichero-server/tests/unit/api/test_shown_text_is_the_counting_answer_6451.py::test_a_row_where_two_people_disagree_says_none_and_names_the_newest_reading. Not built: the label in the Preview, the Content lens and the compare views, and the switcher menu on the label.
- `source.editor.live-link-from-the-reader-to-the-source-pane` — **[PARTIAL]** (#6451; manager for the owner 2026-11-08 21:30; Code: the Reader already PUBLISHES its text selection on the `.readerTextSelection` seam (`postReaderSelection`, `ReaderPreviewLinking.swift`: document id, UTF-16 offsets into the displayed transcript, the selected text) and the Preview CONSUMES it to light the word boxes whose spans intersect (`wordBoxes(intersecting:)`, `OCRGeometryOverlay`); a pane's region selection is published to the window as the focused `RegionSelection` (`WindowState.focusedRegionSelection`), consumed by the Inspector, the Reader's Lines view and the artifact panel; the disagreement lens keeps its selected word PRIVATE in `ReadingDisagreementStore.selected` and publishes nothing; no mechanism joins a word to the reading it came from) clicking a word in the Reader, in a Lines row, the Content lens or the disagreement and compare lenses, shows LIVE in the source pane (the Preview) WHERE it is and WHICH READING it comes from: the Reader pane is the PUBLISHER, through the two existing seams and no new one: it posts the selection on `.readerTextSelection` (the lenses that do not post today, the disagreement and compare lenses and the Lines row, post as the Content lens does, the word's span in the line's counting reading mapped to the page text through the line map) and sets the window's focused `RegionSelection` to the line segment, and the word segment where the page has one; the Preview and the Inspector are the CONSUMERS: the Preview lights the word's box as it does for a drag and, new, pins the shown-reading label of `source.editor.the-shown-reading-is-the-counting-one-and-says-so` at the lit line, "<reader or person> · <level>" with the basis glyph, and when the click came from a compared reader's variant in the popover the label names THAT reader and its reading with a "not counting" dash until Make This Count makes it count; the Inspector follows the segment as it follows any focused selection; moving the click moves the box and the label, clearing the selection clears them, no extra step, no mode. Acceptance: clicking "Cucharas" in the disagreement lens lights its box in the Preview with "Gemini 3.1 Pro · as written ✓"; clicking the next word moves box and label; clicking the Haiku row in the popover relabels the box "Claude Haiku · as written —" and Make This Count turns the dash into the check; the Inspector shows the line. *Test:* `ReaderToSourceLiveLinkTests.swift` (to be written; each lens posts on the seam and sets the focused selection, the label follows the posted reading, clearing clears), the existing `ReaderPreviewLinkingTests.swift` and `DisagreementWiringTests.swift`. *Spec change:* 2026-11-08 21:30; the two seams are the existing ones, nothing new. Built: a click on a line in the Reader's Lines view selects that line for the whole window, so the Preview shows it and the Inspector follows (`WindowState.pickInReader`, fichero/fichero/Models/WindowState.swift, fichero/fichero/Views/Reader/Page/Lines/ReaderLinesView.swift). Tests: fichero/Tests/Unit/general/Models/LineRevealTests.swift::aReaderPickSelectsForTheWindowAndShowsTheInspector. Not built: the word-level post from the Lines row, the disagreement and compare lenses publishing, and the shown-reading label pinned at the lit line in the Preview.
- `source.editor.segment-row-carries-the-shown-reading-facts` — **[PARTIAL]** (#6455, Step 1.20 engine slice; a note on `source.editor.the-shown-reading-is-the-counting-one-and-says-so`, whose acceptance is untouched; pinned by `fichero-server/tests/unit/api/test_shown_text_is_the_counting_answer_6451.py`) each segment list row (`SegmentRead`) carries `counting_basis` (why its `text` counts, or `none`), `counting_level` and `read_by` (the reader's model, else the person), worked out by `counting_answers` from the SAME answer the page text uses, so the label needs no second request; where NONE counts the row names the newest person's reading (else the newest) with basis `none` and its `text` is left as it was, not claimed. The Swift label, switcher and live link are not yet built. *Spec change:* 2026-11-09, new bullet only. *Built 2026-11-09:* the Reader's Lines row draws the label (`ShownReadingLabel`, from the line's readings; where none counts it shows the newest person's reading with the dash and "N readings, none chosen", no longer the stored text; pinned by `ShownReadingLabelTests.swift`). *Not built:* the Preview, Content and compare surfaces, the switcher and the live link.
- `source.editor.pane-title-says-what-is-showing` — **[PARTIAL]** (#6458; owner 2026-11-08 22:05: the pane title menu shows only the lens name. Code: the pane head is `[✕ · kind ▾ lens ▾] [breadcrumb] [controls]` (`PaneHead`), the lens control's title is the lens's fixed word (`ReaderLens.title`: "Content", "Lines", "Where the Readers Disagree"), the crumbs already shorten through `ViewThatFits` and middle truncation) the Reader's lens ▾ title SAYS WHAT IS SHOWING when there is room and shortens to the lens name when there is not: three forms chosen by `ViewThatFits` as the crumbs are, the longest that fits: **full** "Content · Claude Sonnet · as written ✓" (the lens name; the page's shown reading summarised from the one row model of `source.editor.the-shown-reading-is-the-counting-one-and-says-so`: the reader or person when every line's counting reading has the same maker, else "3 readers"; the shown level, `shownLevel` of `source.editor.levels-shown-side-by-side-and-switched`, else the working text's level; the basis glyph, a check when a person chose or wrote, a hollow circle when a machine's not yet checked, a dash when none counts), **middle** "Content · Claude Sonnet", **short** "Content"; the Lines lens the same; the disagreement lens "Where the Readers Disagree · 3 readers · 82 %" shortening to "3 readers · 82 %" then the lens name; the full form is always the tooltip and the accessibility label; the text budget of `ui/menus-and-commands.md` `menus.less-text-more-indicator` holds (no sentence, the glyph says the basis). Acceptance: a wide Reader on a page read by Claude Sonnet and corrected on two lines reads "Content · 2 readers · as written ✓"; narrowed, it reads "Content · 2 readers" then "Content"; with Modernised shown it reads "· modernised"; the tooltip is the full form at every width. *Test:* `PaneTitleSaysWhatIsShowingTests.swift` (written, not yet run: the three forms, the basis symbol, the tooltip; the per-line summary rule is not built in the Reader, so no test covers it yet), the existing `PaneHeadTests.swift` if present else `ReaderToolbarTests.swift`. *Spec change:* 2026-11-08 22:10, the owner's #6458, spec first then code. **Built:** `PaneTitleForms` (three forms, the basis as an SF Symbol) and the selector's `ViewThatFits` branch, fed in the Reader with the lens and what it is pointed at ("Content · Transcription"). **Not built:** the per-line reader summary and shown level feed from the Step 1.20 row model, so the Reader title does not yet say the reader, the level or the basis symbol. *Not built 2026-11-28 (view choosers review):* the form that names the makers, the level and the basis (`PaneTitleForms.init(lens:makers:level:basis:)`) has no caller in the app; the Reader's head uses the form with the lens and what is shown only (`PaneTitleForms.showing`), and drops the second word at its narrowest.
- `source.editor.content-shows-its-tie-to-the-lines` — **[GAP]** (#6458; owner 2026-11-08 22:05: it is not clear how Content connects to Lines. Code: the Content view's text comes with SPANS back to the lines and their readings (`DerivedText.spans`: `segment_id`, `representation_id`, `start`, `end`; `views.page_line_map` for the editable web view), a page with no working pass or an edited page text has NO line map and the view is silent about it (`reader.edit.read-only-says-why`); the tie of a page reading to its lines is `checking/tie_text.py`'s (tied at the measured threshold, a doubtful stretch with a `reject` verdict, the untied remainder; `source.tie.audit-per-reader-kind`), and the glyph set for it is `source.tie.indicator-in-the-inspector`'s (no glyph read directly, a plain link tied, a yellow link doubtful, a broken link untied; `models-chains-and-projects.md` Step 3.7); the live link is `source.editor.live-link-from-the-reader-to-the-source-pane` (#6455)) the Content view SHOWS how its text ties to the lines: a **margin mark per line**, one small glyph in the left margin at each span's first line of text (the right margin in a right-to-left page), the tie glyph of Step 3.7 for that line's counting reading, so a page read line by line shows a quiet column of nothing, a page-read-then-tied page shows links, a doubtful stretch a yellow link, and the glyph's tooltip and accessibility label carry the words ("tied from Gemini's page read · 80 %"); **text that is only page-level** (the remainder, or a page with no line map at all) is shown plainly as such: the untied stretches in the Untied block of `source.tie.untied-remainder-kept-and-shown` with the broken link and the one-line state "page text, not tied to lines" in the view's head line (where `reader.edit.read-only-says-why` says why typing is refused), with Tie Automatically and Tie by Hand (#6415) there, never a wall of words with no way back; **clicking lights the line**: a click on a margin mark or in a span's text selects that line, the span's background lights in Content, the row lights in the Lines lens and the Preview's line box and label light through the live link (the Reader posts on `.readerTextSelection` and sets the focused `RegionSelection`, as #6455 specifies; nothing new), and moving the click moves it; **a shown level follows #6443's level rules** (`source.tie.level-reading-is-tied-to-the-lines`): a level reading made per segment is anchored and shows no glyph, one tied from a whole-page run shows the link, a parked one is in the Untied block at its level. Defaults, noted (no owner question): the margin shows the glyph only, no line numbers (the Lines lens is the numbered view); the marks stay at every width (one glyph); a line whose span is empty (a line with no counting reading) shows the dash. Acceptance: a page read by Kraken shows no margin marks and clicking a line lights it in Content, Lines and the Preview; a page read by Gemini whole and tied shows a link per line, two yellow where doubtful, and its remainder in the Untied block with the two verbs; a page with no line map shows "page text, not tied to lines" in the head line; Modernised shown on a page normalised per segment shows no marks, on a page normalised whole shows links. *Test:* `ContentTieMarksTests.swift` (not yet written: the margin-mark rules, the head line, the Untied block, the click publishing on the two seams and the level rules), the existing `test_tie_text_to_lines.py` for the figures the glyphs read and `DisagreementWiringTests.swift` for the seam. *Spec change:* 2026-11-08 22:10, the owner's #6458; Step 3.7's bullets and #6455's untouched, read from here. **Built:** nothing yet in the app. **Not built:** the mark rules (anchored, tied, doubtful, empty; a tie with no score is still a tie) and the head line, drawing the margin marks in the Content view's spans, the head line, the Untied block, the click on the two seams of #6455; the doubtful line 0.6 is a placeholder for the measured threshold row.
- `source.editor.page-level-reading-of-any-level-is-tied-automatically-then-by-hand` — **[PARTIAL]** (#6458; owner 2026-11-08 21:46 and 22:15: a Regularised page text in the centre column, the lines on the left, no way between them; tying must be automatic when it can be, the explicit action the fallback. Code: `checking/tie_text.after_page_reading` queues `tie-text-to-lines` only for the page's TRANSCRIPTION artifact, so a page-level reading of any other level or kind (a Normalise run on the whole page, a translation) is never tied (`source.tie.level-reading-is-tied-to-the-lines`, `models-chains-and-projects.md` Step 3.7, iterated here for the view); the tie writes one line reading per tied line through `representation.create` with `derived_from_artifact_id` and `machine_confidence`, a doubtful stretch with a `reject` verdict and the rest as remainder; `representation.retract_many` / `unretract_many` exist as one undoable pair) **a page-level reading of ANY level or kind is tied AUTOMATICALLY when it can be**, as a page reader's text is today: the tie job runs by itself after the reading is made (`after_page_reading` fires for every kind and level, not the transcription alone), aligning against the lines' counting text at the level the reading derived from (as written for a level made from as written, the working text for a translation), at the measured threshold row of its reader kind (`source.tie.thresholds-are-measured`; a "level reading" and a "translation" row); a TRANSLATION is tied to REGIONS or paragraphs, never line for line: the unit of alignment is the region (its lines' counting text joined in reading order), one derived translation reading per region, since a translation does not keep the lines' breaks; the result is SHOWN PLAINLY as states, never silently: tied, doubtful, untied and draft as the glyphs of `source.tie.indicator-in-the-inspector` on the margin marks of `source.editor.content-shows-its-tie-to-the-lines`, the Levels rows and the page's figures, with the measure in the tooltip ("tied 38 · doubtful 2 · untied 1 · 0.72"); **the explicit action is the fallback**: **Tie to Lines** and **Tie to Regions** on the page-level reading's row (the Levels section, the Untied block, the Content view's head line when the shown level is page-only), each the existing check run (`POST /api/check/runs`, `tie-text-to-lines`) with the chooser of #6415 for the model or aligner, shown with its measure when done, and **Tie by Hand** as #6415 gives it; a tie is UNDOABLE as one set: the job's writes are retracted together (`representation.retract_many` over the run's readings, the page-level row untouched) and redo un-retracts; **the data is what exists, no new store**: the tie IS the per-segment readings (segment id, `level`, `kind`, `derived_from_representation_id` the page-level row, `derived_from_artifact_id` its artifact, `machine_confidence` the line's score), the page-level row stays as history and is never what a line shows once tied, and the untied stretches are the remainder of Step 3.7; and **clicking a line selects its version in every column and the reverse**: a line's selection (the focused `RegionSelection`, #6455) lights that line's reading in every lens and column showing the page (Content at the shown level, Lines, Compare with levels as sides) and clicking a stretch in a tied page text selects its line. The levels a line can carry are the shipped five plus translation (`BUILTIN_READING_LEVELS`: graphemic, as written, expanded, regularised, modernised; kind `translation` with its language tag; the owner's words graphic, literal, regularised, modern, translation name the same rows), and the Reader's and Lines lens's switcher is the shared `shownLevel` of `source.editor.levels-shown-side-by-side-and-switched`. Acceptance: a Regularise run on a whole page writes the page-level reading and the tie job runs by itself, the Content view at Regularised shows link marks per line and clicking line 7 lights line 7 in Lines and the Preview; a translation run ties per region and Content at the translation shows one mark per region; a page whose level text did not tie shows the Untied block with Tie to Lines, which runs the check and reports "tied 38 · doubtful 2 · untied 1"; ⌘Z retracts the 40 readings as one and the block returns. *Test:* `test_any_page_level_reading_is_tied_6458.py` (to be written, red first: `after_page_reading` for every kind and level, the region unit for a translation, the set undo), `TieToLinesVerbsTests.swift` (to be written; the verbs on the row, the states shown, the selection across columns), the existing `test_tie_text_to_lines.py` and `test_level_reading_is_tied_6443.py` named on Step 3.7. *Spec change:* 2026-11-08 22:15, the owner's #6458; Step 3.7's bullets untouched, iterated here for the view and the automatic run. *Note 2026-11-11 (owner: "the engine doesn't seem to tie page to the lines; we want that to happen, and the user should see it"), the code's silent skips, to reproduce in the app:* `after_page_reading` is called from one place only (`workflows/tools/llm_base.py`, after an LLM tool saves a page reading), and returns nothing, logged nowhere, when (a) the page has no lines yet, and nothing ties it once Find Lines or a conversion gives it lines; (b) no Kraken recognition model is on this Mac (`rough_reader` is None); (c) the reading is flagged or is the lines' own text; (d) the page text came by import (`format.import`, Import Page Text), was typed, or is not a transcription. So: the tie is queued from every writer of a page-level reading AND when a page gains lines; when it cannot run, the page records why ("not tied: no lines", "not tied: no line reader installed") and the Content view's head and the Inspector show it with Tie to Lines. Built: a page read whole and then given lines is tied by itself (`tie_text.after_lines`, fichero-server/src/fichero_server/checking/tie_text.py, called from fichero-server/src/fichero_server/maintenance/project_conversion.py), so skip (a) of the 2026-11-11 note is closed for a transcription. Tests: fichero-server/tests/unit/check/test_tie_after_lines_5558.py::test_a_page_read_whole_and_then_segmented_queues_its_tie. Not built: the tie for any other level or kind, the region unit for a translation, the recorded reason when it cannot run, Tie to Lines and Tie to Regions, and the set undo.
- `source.editor.a-reading-records-who-made-it` — **[PARTIAL]** (#6458; owner 2026-11-08 22:15: a recipe step today does not give us the model. Code: a `ContentRepresentation` has `producer_model`, `producer_tool`, `producer_run_id`, `level`, `kind`, `derived_from_representation_id`, `derived_from_artifact_id`, `created_at`, `review_state`, `machine_confidence`; a step's line readings through `working_lines.write_readings` record `level`, `derived_from_*` and the run id but NOT the model, which lives on the artifact (`Artifact.model`, `provider`); the tie's readings (`tie_text`) record only `derived_from_artifact_id` and `machine_confidence`; so the reader of a line's version is found by a join (`compare_readings._reader_of`: the artifact's model, else `producer_model`, else the provider, else the tool, else "a reader")) every reading a step, a reader or the tie writes RECORDS WHO MADE IT on the row itself: `producer_model` (the model id the run chose, `llm.run_model_choice`, with its provider prefix), `producer_tool` (the step's job id, `read-a-page`, `normalise`, `tie-text-to-lines`), `producer_run_id` (the task), `level` and `kind`, `derived_from_representation_id` and `derived_from_artifact_id`, and `created_at`; the writer fills them from the run and the artifact in the one place each writes (`write_readings`, the tie's `representation.create` call), the prompt and the provider's answer stay on the artifact and the run record (not copied per reading), and the row points at them; a reading with no model (a person's, an import's) records the person or "file: <name>" in `producer_tool` as imports do today; so a line's versions are labelled "reader · model · level · when" from the row alone, which is what the switcher, the Levels section, the popover and the newest-first list of `source.editor.content-listed-newest-first-in-the-pane` print. Acceptance: after a Normalise step the line's regularised reading row carries the model id, the job id, the run id and the level; after a tie the tied line reading carries the page reader's model and `tie-text-to-lines` as its tool; the Levels row reads "Claude Sonnet · regularised · 21:46" without a second request. *Built:* `representation.create` takes `producer_model` and `producer_tool` and keeps them on a machine's reading; a tied line carries the page reader's model (provider-prefixed) and `tie-text-to-lines`; `working_lines.write_readings` records the model of the artifact it came from and a `tool` where the caller names one. *Built:* a reading a workflow step writes through `write_readings` records the step's job id (`NodeContext.tool`, the node's tool) in `producer_tool`. *Not built:* the Levels row and switcher printing the maker from the row.  *Test:* `test_a_reading_records_who_made_it_6458.py` (written for the tie, `write_readings` and a workflow step's job id), the existing `test_reading_levels.py` and `test_tie_text_to_lines.py`. *Spec change:* 2026-11-08 22:15, the owner's #6458.
- `source.editor.live-link-carries-a-set-of-lines` — **[PARTIAL]** (#6455; owner 2026-11-08 22:20: selecting several lines in the Reader must light ALL of them in the Preview and select them in the Inspector, not the first alone. Code: the seam already carries a RANGE (`postReaderSelection(range, documentId:, content:)`: UTF-16 offsets into the displayed transcript) and the Preview lights every word box whose span intersects it (`wordBoxes(intersecting:)`); the focused `RegionSelection` is a SET of segment ids (`InspectorPath.selectedSegmentIds`); the live link of `source.editor.live-link-from-the-reader-to-the-source-pane` is written for one word) the live link carries a SET: a Reader selection spanning several lines (a drag in the Content lens, ⇧-click or ⌘-click rows in Lines, a run of words in the disagreement lens) posts the whole range on `.readerTextSelection` and sets the focused `RegionSelection` to EVERY line the range touches (through the line map, the span's lines; the word segments where the page has them), so the Preview lights every box the range intersects and pins the label of `source.editor.the-shown-reading-is-the-counting-one-and-says-so` once per lit line (one label when the lines share a maker and level, "3 lines · Claude Sonnet · as written ✓"), and the Inspector shows the multi-selection as it does for any set (`inspector.multi-selection.acts-at-once`); EXTENDING or SHRINKING the selection updates all three LIVE on every change, no extra step, as the range posts today; clearing clears. Acceptance: dragging across lines 3 to 5 in Content lights the three lines' boxes in the Preview and the Inspector shows three segments; extending the drag to line 6 lights a fourth box as the drag moves; ⌘-clicking two non-adjacent rows in Lines lights both; ⌘A in the Reader (decision 3) lights every line. *Test:* `ReaderToSourceLiveLinkTests.swift` named on Step 1.20 extended (to be written; a range over several lines gives the set of lines, the boxes and labels per line, a change re-posts, a clear clears), the existing `ReaderPreviewLinkingTests.swift`. *Spec change:* 2026-11-08 22:22, the owner's #6455 comment; the one-word bullet untouched, widened here. Built: ⌘-click and ⇧-click on rows in the Reader's Lines view make a set in the window's one selection, so the Preview and the Inspector show every picked line (`ReaderLines.picked`, fichero/fichero/Models/ReaderLines.swift, fichero/fichero/Views/Reader/Page/Lines/ReaderLinesView.swift). Tests: fichero/Tests/Unit/general/Models/OrderListMenuTests.swift::plainAndCommand and ::shiftRuns. Not built: a drag in the Content lens or a run of words in the disagreement lens setting every line it touches, the label once per lit line, and ⌘A.
- `source.editor.run-a-workflow-on-content-and-on-the-latest` — **[GAP]** (#6460, #6461; owner 2026-11-08 22:25: no clear way to run a workflow on a page's content or on the most recent piece of it, "Translate the latest reading". Code: a workflow run's target is a `WorkflowSelection` of kind documents, folder, collection, group or segments with ids (`workflows/selection.py` `SelectionKind`), resolved and SAID before the run (`WorkflowRunScope.Resolution`: "Runs on N documents", #4396, #4414); Run Workflow ▸ is ONE component on every surface (`FocusedCommandButtons+RunAndChatVerbs.swift`, `menus.project.run-and-chat-one-component`), Run the Recipe on This Item is ⌥⌘R and Run Workflow on Selection… loses its chord (section 4 of `ui/menus-and-commands.md`); the prior art is `agent-work/plans/2026-07-24-context-menu-run-workflow-targets.md`; a step's reading records what made it (`source.editor.a-reading-records-who-made-it`); no target names a READING) a workflow can be run ON A PIECE OF CONTENT: the target is a READING (a `ContentRepresentation` row: a page-level reading, a line's reading at a level, a translation), as ONE contract addition, named: `SelectionKind.readings` with the reading ids, resolved and said before the run as every scope is ("Runs on 1 reading: Regularised by Claude Sonnet, 21:46"), recorded in the run record as the other kinds are; and **"the latest"** is a target the person can name without picking a row: **Run on the Latest Content** resolves AT RUN TIME to the page's newest reading of the kind the step reads (the first row of `source.editor.content-listed-newest-first-in-the-pane`, by `created_at`), says which it resolved to before running, and records the resolved id in the run record, never the word "latest"; **the step takes the chosen content as its INPUT** (#6461): a step given a reading reads THAT text, not the page's working text (Regularised → Translate to Spanish reads the regularised reading), its output is a NEW reading `derived_from_representation_id` the input, at the step's own level and kind (`source.editor.step-line-reads-and-writes-a-level`), with the model and step recorded on the row (`source.editor.a-reading-records-who-made-it`), and the new reading appears at the top of the newest-first list with its maker, so the chain Regularised → Spanish is visible as two rows that point at each other; a page-level input yields a page-level output tied by `source.editor.page-level-reading-of-any-level-is-tied-automatically-then-by-hand`. **Where it lives** (three homes, one component, the #6435 table): the Reader pane's lens ▾ title menu gains **Run Workflow ▸** on the shown reading and **Run on the Latest Content ▸**; the context menu of a reading's row (the Levels section, the Content tab's newest-first list, the popover of `source.disagree.popover-lists-every-reader-and-the-lines-other-readings`) renders the same Run Workflow ▸ on THAT reading; the Inspector's Content tab row has it too; and EVERY ARTIFACT ROW, wherever one is listed (the Inspector's Artifacts tab, `ArtifactPanel`; the sidebar's artifact rows; the newest-first content list; the Library's item list when an artifact is the item), has the same context menu, **Run Workflow on This Artifact ▸**, a submenu of the workflows that ACCEPT that artifact's kind as input (the plan's acceptance rule, `agent-work/plans/2026-07-24-context-menu-run-workflow-targets.md`; an artifact that no workflow accepts shows the item disabled with the reason), with Run on the Latest Content ▸ beside it, the target the artifact's reading where it has one (`SelectionKind.readings`) else the artifact itself as the plan's artifact target; one component, the same scope sentence; the command table gains one row, Project › Workflows ▸ Run Workflow ▸ on a reading, surfaces R and I, NO chord (the audit's rule: ⌥⌘R stays the recipe's, Run Workflow ▸ is a submenu), icon the existing workflow glyph. Acceptance: right-clicking the Regularised row and choosing Run Workflow ▸ Translate to Spanish says "Runs on 1 reading: Regularised by Claude Sonnet, 21:46", runs, and a Spanish translation row appears first in the list, derived from the regularised one, labelled with the model; Run on the Latest Content ▸ Translate on a page whose newest reading is that same row resolves to it and says so; the run record names the reading id, not "latest". *Test:* `test_workflow_runs_on_a_reading_6460.py` (not yet written, red first: the readings kind resolved and said, the latest resolved at run time and recorded by id, the step reading the input's text, the output derived_from it with model and step on the row), `RunWorkflowOnContentMenuTests.swift` (not yet written; the three homes render the one component on the reading; the scope sentence), the existing `RunAndChatMenuTests.swift` and `MenuTableTests.swift` named on `menus.one-command-table`. *Spec change:* 2026-11-08 22:26 and 22:36, the owner's #6460 and #6461.
- `source.editor.content-listed-newest-first-in-the-pane` — **[PARTIAL]** (#6460; owner 2026-11-08 22:25: content should be listed in order of extraction, newest first, visibly, not hidden in menus. Code: the artifacts route sorts non-page artifacts newest first but a page's child artifacts BY PAGE ORDER (`artifacts.py` `_sort_key`, #1271); the segment readings list (`GET /api/segments/{segment_id}/readings`) comes back in query order with no sort; the Inspector has a Content tab and an Artifacts tab (`InspectorTab.content`, `.artifacts`, `ArtifactPanel`); the Levels section lists by level, not by time) **a page's content is ONE list, newest first by `created_at`, shown in the pane**: every reading and artifact of the page (page-level readings, the lines' readings grouped as one row per run, translations, named artifacts, imports) as rows "when · reader or person · model · level · kind" with the counting mark and the tie glyph, newest at the top so the most recent is obvious; the list lives in TWO places from one row model: the Inspector's Content tab (replacing its level-first order; the Artifacts tab keeps its own list) and the Reader's Content view as a **Versions strip** under the pane head, one line by default showing the newest row and the count ("Regularised · Claude Sonnet · 21:46 · 4 versions"), expanding on click to the list, clicking a row SHOWS that reading in the view (the shared `shownLevel` follows when the row is a level, a page-level row shows that text with its tie marks), the shown row marked; the Reader's artifact lens ALREADY groups the page's artifacts by run, newest run first (`ReadingPaneView.artifactLensGroups`, 2026-09-04): the strip and the Content tab are that grouping extended to readings and levels, built on it, not beside it (`iterate-never-replace`); the engine orders both answers newest first (the readings list gains `ORDER BY created_at DESC`; the artifacts route sorts a page's children newest first too, the page-order sort kept for the document-wide list that #1271 wanted); the text budget holds (no sentence in a row). Defaults, noted (no owner question): the strip is collapsed to one line; a line's readings appear as one row per run, not one per line; "when" is the short relative time with the full date in the tooltip. Acceptance: after a Regularise run and a Translate run the Content tab lists Spanish, Regularised, As written in that order with their makers and times; the Reader's strip reads "Spanish · Claude Sonnet · 22:30 · 3 versions" and clicking it then Regularised shows the regularised text with its tie marks; the most recent reading is the first row everywhere. *Test:* `test_content_listed_newest_first_6460.py` (the readings list ordered by created_at desc; a page's artifacts and one row per run are next), `ContentVersionsStripTests.swift` (next, not built; the rows from the one model, the collapsed line, the click showing the reading, the shown mark), the existing `test_reading_levels.py`. *Spec change:* 2026-11-08 22:26, the owner's #6460. Built 2026-11-09 - engine, #6460: `GET /api/segments/{segment_id}/readings` returns the readings newest first by `created_at`, pinned by `fichero-server/tests/unit/api/test_content_listed_newest_first_6460.py`. Not built: a page's child artifacts newest first, the row model, the Versions strip and the Content tab.
- `source.editor.compare-two-to-four-readings-with-the-line-picture-and-edit-in-line` — **[PARTIAL]** (#6462; owner 2026-11-08 22:40: in Reader › Content a comparison of 2, 3 or 4 readings should show the line's image with each row and let any compared reading be edited in place. Code: the Compare component (`CompareViewModel`: Side by Side, Overlay and Wipe; `Row` with `texts` per reader, `differs`, `differingWords`, `countingReaderId`, `canPick`; `Pick` sends the segment, the reading and the one that counted; the view `CompareReadersView`) reads `GET /api/documents/{page_id}/compare-readers`, whose lines carry `picture` (a storage reference to the line's cut, `GET /api/segments/{id}/picture`) and every reader's text as written with its `representation_id` (`source.compare.readers-answer`); the Reader's split panes compare two artifacts or Content beside Translation (`ReadingPaneView.artifactLens`, `readerRepresentation`); the Lines lens's row is the in-line editor (`ReaderLineRow` over `ReaderLineEditor`: the line's picture, its counting reading in a field, Save as the Inspector's own save through `representation.create` with the stale check, Revert, one ⌘Z, `reader.lines.image-above-text`); a compared reading is read-only today (`reader.edit.not-a-reading-is-read-only` for passes); the disagreement lens tints words and its popover lists variants (`source.disagree.lens`, `source.disagree.popover-lists-every-reader-and-the-lines-other-readings`)) **a comparison in Reader › Content takes 2 to 4 readings** (readers' lines, levels as sides per `source.disagree.levels-as-sides`, a person's correction, chosen from the newest-first list of `source.editor.content-listed-newest-first-in-the-pane` through the lens title's Compare ▸ menu; a fifth is refused in one line), **shows the line's picture with each row** (the `picture` the compare answer already carries, drawn as `ReaderLineRow` draws it, one picture per line above or beside the 2 to 4 texts, in the Overlay and Wipe modes once as today), and **edits any compared reading in line**: each compared text is `ReaderLineRow`'s field, the SAME editor, not a second one (`source.textedit.no-second-path`): Save writes a NEW reading `derived_from_representation_id` the compared reading at ITS level and kind (a correction of the regularised reading stays regularised), never overwriting (readings are immutable), through the one save path with the stale check, the person recorded as the maker (`provenance_kind` human, `producer_tool` the person; a model's reading keeps its model on the row it derived from), one ⌘Z retracting it; Revert puts the words back; the edited column shows the new reading with the person glyph and the old one stays in the switcher's history. **How it sits with Where the Readers Disagree and the live link**: the disagreement lens stays the WHOLE-PAGE map (every reader, tints, the popover) and this is the per-line WORKBENCH on 2 to 4 of them, reading the same compare answer (`source.compare.readers-answer` reuses the disagreement's alignment, so the differing words tinted in a row are the map's); a click on a row's word or picture publishes on the two seams of `source.editor.live-link-from-the-reader-to-the-source-pane` (#6455), so the Preview lights the line and pins the label of the reading clicked, and the Preview's or the map's selection scrolls the comparison to that line; Make This Count on a row is the pick (`source.compare.pick`). Acceptance: Compare ▸ with Kraken, Gemini and the Regularised level shows three columns with the line's picture per line; typing in Gemini's cell on line 4 and Save writes one reading derived from Gemini's at as written with the person glyph, the Inspector lists both, ⌘Z retracts it; clicking line 4's picture lights line 4 in the Preview with Gemini's label; a fifth reading is refused in one line. *Test:* `CompareInLineEditTests.swift` (the rule and the correction are built, the view is next; 2 to 4 readings and the refusal, the picture per row, the save through the one editor with derived_from and level, the live link post), the existing `CompareViewTests.swift`, `test_compare_readers_5900.py` and `test_correct_a_line.py`. *Spec change:* 2026-11-08 22:40, the owner's #6462; `source.compare.*` and `source.disagree.*` untouched. Built 2026-11-09 - Swift model only, #6462: the 2 to 4 rule and the correction an edit writes are `CompareInLineEdit`, pinned by `fichero/Tests/Unit/general/Models/CompareInLineEditTests.swift`. Engine, #6462: `POST /api/segments/{id}/correct` takes `corrects_representation_id`, so an edit of a compared reading derives from THAT reading at its own level and kind, pinned by `test_correct_a_chosen_reading_6462.py`. Not built: the view, the picture per row and the live-link seams.
- `source.editor.parallel-text-view` — **[GAP]** (#6463; owner 2026-11-08 22:45, the flagship example: page 6_Hoja_3_Verso, its Spanish modernised and regularised text line-broken, beside a one-paragraph English translation. Code: the Compare component takes LEVELS as sides (`source.disagree.levels-as-sides`, `CompareViewModel`, the compare answer's `levels=a,b`), the Reader's split panes show Content beside Translation (`ReadingPaneView.readerRepresentation`), a translation is a reading of kind `translation` with its language tag and a page-level row when made on the whole page (`start.py`'s translate config, `source.editor.page-level-reading-of-any-level-is-tied-automatically-then-by-hand`), the shown level is one shared `shownLevel` per window (`source.editor.levels-shown-side-by-side-and-switched`), and the page's content is listed newest first (`source.editor.content-listed-newest-first-in-the-pane`)) the Reader has a **Parallel Text** view, a mode of the Compare component in Reader › Content, not a new pane kind: on the LEFT the source text at one or two levels the person picks (modernised and regularised Spanish, line-broken, each line with its margin tie mark), on the RIGHT one or more TRANSLATIONS as PROSE paragraphs (a translation keeps its own paragraphing, never the lines' breaks), each column headed by its label from the one row model ("English · Claude Sonnet · 2026-11-08" / "English · <person> · 2026-11-02"); the translations are chosen from the newest-first list through the column head's menu, **selectable** (one at a time, the head's menu switching) or **side by side** (two or three translation columns; a fourth side is refused in one line as `source.editor.compare-two-to-four-readings-with-the-line-picture-and-edit-in-line` refuses), the source side following the shared `shownLevel` and the switcher; a translation column is editable in line by the same editor as that bullet gives (a new translation reading derived from the shown one, the person recorded, one ⌘Z), and its clauses re-align by `source.editor.translation-aligned-by-clause-to-line-ranges` when saved. **Export hook** (named only, specified in `export/open-standards-profile.md`): `profile.views.levels-and-translations-have-a-place` carries the parallel text to TEI with `@corresp` on each translation `<seg>` naming the segment ids its alignment row holds, and `profile.edition.pages-facing-and-apparatus`'s text–translation facing layout places each clause against the line range it covers; **Export as Parallel Text** in the Reader's File › Export ▸ is that bundle view and nothing more here. Acceptance: on the example page Parallel Text shows modernised and regularised Spanish line by line on the left and the English paragraph on the right with its model and date; adding a second English translation from the list shows two prose columns with their labels; switching the shown level to As written changes the left side alone; a fourth column is refused in one line. *Test:* `ParallelTextViewTests.swift` (not yet written; the sides from the levels and the translations, the labels, the one-to-three rule, the shared level), the existing `CompareViewTests.swift` and `ShownLevelTests.swift` named on Step 1.17. *Spec change:* 2026-11-08 22:45, the owner's #6463, composed from #6458, #6443, #6460 and #6462.
- `source.editor.reader-shows-versions-of-a-segment-on-request` — **[GAP]** (#6463; owner 2026-11-10, needs thought before building) the segment Reader can show, when the person chooses, the other versions of what is selected beside it on the same page: a line, a word or a character with its modernised, regularised and translated readings, and related segments. The choice sits in the Reader's display menu at the bottom (the metadata icon), off by default, one switch per version kind. A version that is not tied to a line (a translation by clause, the untied remainder of `models-chains-and-projects.md` Step 3.7) is shown too, in its own place, never dropped. It reuses `source.editor.parallel-text-view` (the Compare component) rather than a second view. *Open:* the layout when the selection is a word or a character, and how an untied reading is placed; ask the owner with a sketch. *Test:* not yet written.
- `source.editor.reader-line-discloses-its-versions` — **[PARTIAL]** (#6492; owner 2026-11-10: a line read by Kraken, then Google, then modernised from Google's reading, should show that history in the line Reader with disclosure triangles) a line in the segment Reader with more than one reading carries a disclosure triangle; closed, the line shows the reading that counts, as now. Open, its readings show beneath it as a tree: a reading made FROM another reading of the line (`derived_from_representation_id`: a modernisation, a regularisation, a translation) or correcting one (`corrects_representation_id`) sits under that reading, indented; every other reading is a top-level row. Siblings run oldest first. Each row names who made it (the person, or the model and provider of the pass, `producer_model`/`producer_provider`), what it is (kind, level, language: "Transcription, modernised", "Translation, English") and when, and the reading that counts carries a check. A line with no reading shows "No reading yet" and no triangle. ⌥-click on a triangle opens or closes every line on the page, as in Finder; on iPad and iPhone a click opens the one line, since SwiftUI reports held modifier keys only on the Mac. A reading whose parent is retracted or not on this line is a top-level row, never dropped; a retracted reading is shown only under the Display menu's "Show Withdrawn Readings". Reading only: choosing which reading counts stays in the Inspector (`source.reading.chosen-is-worked-out`). Words and characters follow the same tree once a line works. *Test:* the tree is a pure function of the readings list (`ReadingTreeTests.swift`): roots, derived and corrected children, oldest-first siblings, an orphan's parent missing, a retracted reading hidden; the drawing: not run. Built: the tree and the triangle in the Reader's Lines view, ⌥-click for every line, the check on the reading that counts, withdrawn readings only under Show Withdrawn Readings (fichero/fichero/Models/ReadingTree.swift, fichero/fichero/Views/Reader/Page/Lines/ReaderLineVersions.swift, fichero/fichero/Views/Reader/Page/Lines/ReaderLinesView.swift, fichero/fichero/App/Menus/ViewMenuPaneSections.swift). Tests: fichero/Tests/Unit/general/Models/ReadingTreeTests.swift::derivedAndCorrectedNest and ::orphanIsRoot. Not built: the words "No reading yet" on a line with none and a translation's language in its row; the drawing is not yet seen in the running app.
- `source.editor.segment-row-is-the-same-in-every-lens` — **[PARTIAL]** (first slice, the Segments List lens's other readings and shown label, is `source.editor.segments-list-shows-other-readings-under-rows`; #6492, #6463; owner 2026-11-11: "in an easy to edit view, the hierarchy, plus images, then the various renditions indented", "for all the segment options") ONE segment row, built from one model (the picture, the shown reading, every reading as the tree of `source.editor.reader-line-discloses-its-versions`, the facts of `source.editor.segment-row-shows-its-facts-as-icons`), is what every surface that lists segments draws: the Reader's Lines view and Content view, the Segments pane's three lenses (List, Strip, Grid: `SegmentsPane.Lens`), the Inspector's children list and the Order list. List draws the hierarchy (region › line › word, from `SegmentsPane.outline`) with each segment's picture (`SegmentPictureService.picture`, any kind) and its readings indented beneath; Strip and Grid draw the picture as the tile with the shown reading and icons as its caption and the other readings on disclosure. Any reading shown is edited in place through the one editor (`source.editor.compare-two-to-four-readings-with-the-line-picture-and-edit-in-line`: `POST /api/segments/{id}/correct` with `corrects_representation_id`, built). A reading can also be shown beside the others on the same line (`source.editor.levels-shown-side-by-side-and-switched`). One change updates its one row in place, never the list. The Order list's label becomes the shown reading, not the raw `Segment.text`. Acceptance: a line read by Kraken and Gemini and modernised shows, in List, Strip and Grid and in the Reader, the same picture, the same shown reading and the same three readings; editing Gemini's in Grid writes one reading derived from it and every surface shows it. *Test:* `SegmentRowModelTests.swift` (to be written: one model feeds all lenses, the tree, the in-place update). Built: the Segments List lens shows the counting reading and other readers' words under a row (fichero/fichero/Models/SegmentOtherReadings.swift), the Reader's Lines view shows a line's readings as a tree (fichero/fichero/Models/ReadingTree.swift), and the engine corrects a chosen reading in place. Tests: fichero/Tests/Unit/general/Models/SegmentOtherReadingsTests.swift::rowShowsTheCountingReading. Not built: the one row model for every lens, Strip and Grid, the Inspector's children list and the Order list, editing a reading in place, and the one-row update.
- `source.editor.segments-list-shows-other-readings-under-rows` — **[PARTIAL]** (#6492; first slice of `source.editor.segment-row-is-the-same-in-every-lens`, built 2026-11-11; seen in the build, not yet in the running app. Not built: the Strip and Grid lenses, the Reader, the Inspector's children list, editing a reading in place, the shown label where no reading counts (the newest person's, as `ShownReadingLabel`), regions' readings) the Segments pane reads the page's one compare answer (`GET /api/documents/{page}/compare-readers`, `CompareReadersStore`) once per page. Its view menu has an **Other Readings** submenu listing the page's readers, each with a checkmark, saved per window by the reader's label (`@SceneStorage("segments.otherReaders")`), none ticked by default. Each ticked reader's words sit under every row it read, in caption style, labelled with the reader, in the readers' order; a reader that did not read the row adds nothing. A row's label is the counting reading's words when the answer has one, else the segment's own text (`SegmentOtherReadings.shown`, `SegmentsPane.showing`). `ReadingOrderList` only takes a `rowFooter` closure. *Test:* `SegmentOtherReadingsTests.swift`. *Correction* (read on disk 2026-11-28; owner 2026-11-28): the submenu is handed to the pane head (`extraLensMenu`, `fichero/fichero/Views/Segments/SegmentsPaneView.swift`), which draws it in View As ▸ of the pane menu at the head's far left and in the head's right-click menu. The owner's direction of 2026-11-28 puts the choice in the bottom bar's Metadata button, kept per pane, with nothing left in the head: `source.metadata.header-menu-moves-to-the-bottom-bar`, `source.metadata.choice-is-remembered-per-pane` (`segment-metadata.md`).
- `source.editor.segments-list-starts-at-the-page-with-its-orders` — **[PARTIAL]** (first slice built 2026-11-11, seen in its preview, not yet in the running app: the Segments pane's list starts with a page row (`SegmentsPageRow`: the page's name, its icon and what it holds, "19 lines, 2 regions", `SegmentsPane.pageRow`), at the page's top level only; clicking it clears the shared selection, so the Inspector shows the page, and it is lit while nothing on the page is selected. *Test:* `SegmentsFilterTests.pageRowComesFirst`. Not built: the order rows under it (the Order list's picker, with New Order, New Flow and Previous/Next, stays the one choice of order for now), the order-kind icons, the page row inside the List's own selection; #6413, #6415; owner 2026-11-11: "at the top should it also say page? so we can see all the components of the page; and then we might have various layout orders or flows that need to be shown there; and more icons of what these all are". Code: the Segments list's top level is the shown order's entries (regions, then their lines, `SegmentsPane.outline`); the page itself is no row; the page's orders and flows are only the `ReadingOrderPicker` menu ("Layout Order"); a row's only icon is its kind's (`SegmentHierarchy.Level.symbolName`)) the list's first row is the PAGE (its name, its kind's icon), selectable like any row: selected, the Inspector shows the page (its page-level text and facts) and the Source view selects nothing. Under the page sit its ORDERS, one row each, titled as the picker titles them (`source.editor.orders.say-where-they-came-from`: the pass's layout order, a named order, a flow with its flow icon, a flow continuing from another page saying so); the order the list and the Source view show is open with its regions and lines beneath, the others closed, and opening one shows it (the picker and these rows are one choice). Every row carries its kind's icon and the facts of `source.editor.segment-row-shows-its-facts-as-icons`; an order's row carries its kind (layout, named, flow) as an icon. Acceptance: page 7_Hoja_4_Recto lists "7_Hoja_4_Recto.JPG" first, then "Layout Order · working pass" open with Region 1 and Region 3 and their lines, and the other pass's layout order closed; clicking the page row shows the page in the Inspector. *Test:* `SegmentsListTreeTests.swift` (not yet written: the page row, the order rows, the open one being the shown order).
- `source.editor.segments-list-has-a-filter-bar` — **[PARTIAL]** (#6476; owner 2026-11-11: the list should filter from a bar at its bottom, which it lacked. Built 2026-11-11: `SegmentsFilterBar` at the bottom of the Segments pane with the search field, the facet menu and "N of M"; Esc clears; `ReadingOrderList` takes `SegmentsFilter.Result`, hides rows outside it, dims the ancestors that only hold a match, opens every group, and turns reordering off; the outline is pruned (`SegmentsPane.pruned`), the strip and grid keep the same rows; the facet menu offers only the page's values (`SegmentsFilter.options`); the filter clears with the page. Seen in its preview, not yet in the running app; the owner's check of "capilla" on page 7 is owed. Not built: the search matching the SHOWN reading rather than `Segment.text`.) the Segments pane has a filter bar at its BOTTOM, as the Library's lists do: a search field (the app's one filter field, `panes.bar.filter-field-like-xcode`) that matches a segment's shown reading and its label, accent- and case-blind, and the field's own filter menu, opened from its glyph, with **Kind** (Region, Line, Word, Character), **Reading** (Has a Reading, No Reading, A Person's, A Machine's), **Flagged**, **Low Confidence**, **Language**, **Script** and **Direction** (the values the page holds). A row shows when it matches; its ancestors show with it, dimmed, so a line keeps its region; the bar says "12 of 34". Filtering never changes the selection, and a selected row that no longer matches stays selected. Rows cannot be reordered while a filter is on (a drag between hidden rows has no meaning); the move keys say so. Esc in the field, or the field's clear button, ends the filter. The rule is one pure model (`SegmentsFilter`), the same for every lens. Acceptance: typing "capilla" on 7_Hoja_4_Recto leaves the lines whose reading holds it, under Region 3, and the bar reads "3 of 23"; choosing Kind ▸ Region and No Reading shows the regions with no text. *Test:* `fichero/Tests/Unit/general/Models/SegmentsFilterTests.swift`.
- `source.editor.inspector-segment-pane-is-laid-out-in-groups` — **[PARTIAL]** (first slice built 2026-11-11, seen in its preview, not yet in the running app: the segment's picture first, then titled boxes (`InspectorGroupBox`) in the order of `InspectorSegmentLayout.Group`: Readings, Details, History, Links and Rights; Details opens with ONE line, language · script · direction in words ("Spanish · Latin · Left to Right", `InspectorSegmentLayout.detailsLine`), where each came from in its tooltip; Hands and Certainty and Damage hide while they hold nothing and the head's **Add** menu (Hand…, Certainty Mark…) shows them again to use their own verbs; Links stays, without its "No links." sentence, because it carries Copy Reference; History is the Making section without its picture. *Test:* `InspectorSegmentLayoutTests.swift`. Not built: the name with its number in the head, the facts there, one box per reading, Where It Sits, Add choosing the verb itself (today it shows the section), Link and Rights Rule in Add; #6413; owner 2026-11-11: "the Inspector could also do with some UX design, maybe boxes". Code: `SegmentInspectorView` stacks its sections as plain headings, shows a section with nothing in it as a heading and a sentence ("No hand is named", "Nothing is recorded", "No links"), though its own header says an empty section is hidden; the segment's picture sits under Making at the bottom; Language, Script and Direction repeat "set by a person, for the project"; Script shows its code ("Latn"); each section names its menu differently (Attribute, Mark, Link, Set)) the segment pane is grouped boxes in the system's grouped form style (as System Settings and Xcode's inspectors draw them), labels leading and values trailing, in this order: (1) the head: the segment's picture, its kind's icon and its name with its number ("Line 13 · Region 3"), and the facts of `source.editor.segment-row-shows-its-facts-as-icons`; (2) **Readings**, one box per reading, the counting one first (`source.editor.the-shown-reading-is-the-counting-one-and-says-so`); (3) **Details**: Language · Script · Direction on one row in words ("Spanish · Latin · Left to Right"), where each came from in its tooltip, then Hands and Certainty; (4) **Where It Sits** (`source.editor.hierarchy-selectable-with-verbs`); (5) **History**; (6) Links and Rights. A group with nothing in it is hidden, and its verb is in ONE **Add** menu in the head (Hand, Certainty Mark, Link, Rights Rule), named as the row menu names it (`source.editor.segment-verbs-are-the-same-everywhere`). Acceptance: a region with no hand, mark or link shows its picture, its name, Details and Where It Sits, and the Add menu offers the rest. *Test:* `InspectorSegmentLayoutTests.swift` (not yet written: which groups show for a segment with and without each fact, the order, the Add menu's items).
- `source.editor.reading-names-come-from-one-table` — **[BROKEN]** (#6429, #6052; design review 2026-12-10, DRAFT until the owner rules: `recipe-designer.md`, "The names a person sees") a reading's kind and level are shown as their stored ids: the Reader's shown-reading label and a line's versions read "as_written" or "modernised", the Inspector's Text section reads the kind capitalised with "level modernised", and the words a person chose in Set Up ("Abbreviations expanded", "Normalised spelling") exist as a second copy in the app for Set Up and the run sheet alone. Proposed: the engine serves ONE table of reading names with the readings (kind, level and language to words: "As written", "Abbreviations expanded", "Normalised spelling", "Modernised", "Translation, English", "Transliteration"), every surface that names a reading shows that name (the shown-reading label, a line's versions, the Levels section, Compare's column heads, the Inspector's Text section, the run sheet's Read menu, Activity's made list), and the app's own copy goes. Acceptance: a line with an as-written and a modernised reading and an English translation lists "As written", "Modernised" and "Translation, English" in the Reader and in the Inspector, and no screen shows "as_written" or "level modernised". *Tests (to write):* `test_reading_names_are_served_once` in fichero-server/tests/unit/api/; `ReadingNameOnEverySurfaceTests` in fichero/Tests/Unit/general/Models/.
- `source.editor.a-reading-says-the-step-that-made-it` — **[BROKEN]** (#6492, #6052; design review 2026-12-10, DRAFT until the owner rules) where a reading or a made thing says what made it, it names the shipped workflow or its node: the Reader's Showing menu and the Inspector's Artifacts list group under the workflow's name ("Modernización (Spanish)", "Transcribe (Kraken)"), a row's second line is the node's label, and the Inspector's Text section shows the stored producing step. Proposed: each of them says the step's one name (`designer.names.one-name-per-step`), a run per target its target's ("Modernise", "Translate into English"), with the model and the date as now; the workflow's name is shown only by View Run, in Activity's Details. Acceptance: a page read, modernised and translated by a recipe lists its three groups as "Read Each Line", "Modernise" and "Translate into English" in the Showing menu and in the Inspector. *Tests (to write):* `ReadingMakerNameTests` in fichero/Tests/Unit/general/Models/.
- `source.editor.a-step-translation-is-listed-by-its-language` — **[BROKEN]** (#6463, #3325; design review 2026-12-10, DRAFT until the owner rules: `recipe-designer.md` section 6b) a translation made by the recipe's Translate step is a page reading with no language recorded and no tie to a line, so the views that name a translation by its language cannot name it: the Immersive reader's Translations section, a line's versions ("Translation, English") and Parallel Text's column heads; the Lines lens and the segment Reader read transcriptions only and show none. Proposed, once the step records the language (`designer.translate.one-reading-per-language`): every translation reading of the page is offered by its language and maker in the shown-reading chooser, in a line's versions and as a Parallel Text column, a model's carrying "not checked" until a person confirms or edits it (`designer.translate.not-checked-until-a-person-checks`); where it is shown and how it is aligned stay the lines above (`source.editor.parallel-text-view`, `source.editor.translation-aligned-by-clause-to-line-ranges`, `source.editor.reader-shows-versions-of-a-segment-on-request`). Acceptance: after a recipe translates a page into English and French, the Reader offers "Translation, English" and "Translation, French", each with its model and "not checked". *Tests (to write):* `StepTranslationListedByLanguageTests` in fichero/Tests/Unit/general/Models/; `test_page_readings_list_translations_by_language` in fichero-server/tests/unit/api/.
- `source.editor.translation-aligned-by-clause-to-line-ranges` — **[GAP]** (#6463; owner 2026-11-08 22:45: a translation is prose, not line for line; align by clause or sentence spans to the line ranges they cover, or to the region, automatic, measured, undoable, the model recorded. Code: the tie job aligns a page reading to LINES character by character against the lines' rough reads (`checking/tie_text.py`, `align`, `THRESHOLD`, `remainder`); a reading anchors to ONE `segment_id` (`ContentRepresentation.segment_id`, `source.reading.set`), so a clause covering two lines has no anchor; `MarkTarget` {segment_id, char_start, char_end} spans a stretch of a SOURCE segment's reading, not a stretch of a translation; `readings.replace_stretch` carries a stretch over to a new reading of the same text; sentence segmentation exists in the engine's NLP pass (spaCy, bundled, `nlp-layer` rulings); `source.editor.page-level-reading-of-any-level-is-tied-automatically-then-by-hand` ties a translation to REGIONS as its automatic unit) **a translation is aligned to its source by CLAUSE**, automatically and finer than the region tie: after a translation reading is made or edited (the same `after_page_reading` hook, the translation branch), the engine splits it into SENTENCES and CLAUSES (the NLP pass's sentence boundaries, clauses at its punctuation and conjunction splits; a span never crosses a paragraph) and ALIGNS each span to the LINE RANGE of the source reading it derived from (the working text's level at the time, `derived_from_representation_id`) that it translates, by the tie job's chooser (`source.read.unclear-tie-offers-auto-or-manual`: a model asked to map each span to the lines it renders, given both texts with line numbers, or a length-proportional aligner with the page's names and numbers as anchors when no model is chosen), each span SCORED (the model's stated confidence or the aligner's anchor agreement) against a threshold row "translation clause" of `source.tie.thresholds-are-measured` (`design default, TO MEASURE` until measured on the Ann sample), below it the span is doubtful and shown so, and a span the aligner cannot place falls back to the REGION the surrounding spans cover (never unanchored, never silent); **the data, named**: ONE new minimal store, `reading_alignments`, because nothing existing holds "a stretch of THIS reading covers THOSE segments" (a reading has one segment; `MarkTarget` spans the source side; per-clause derived readings would break the prose and could not span two lines): rows `{id, representation_id (the translation), char_start, char_end (code points of it), segment_ids (ordered, lines or a region), score, method (the model id or the aligner's name), producer_run_id, created_at, retracted_at}`, written by the alignment run as one audited set and UNDONE as one set (`retracted_at` on the rows, nothing erased, the translation untouched), the run record carrying the model, the provider and the prompt as every tie run does (`source.editor.a-reading-records-who-made-it` for the rows' maker); an EDITED translation (a new reading derived from the old) re-aligns automatically on save, the old rows staying with the old reading as history; after a SPLIT, MERGE or DELETE of a line the rows' `segment_ids` follow Step 3.7's rules (`source.tie.audit-per-reader-kind`: a split's two pieces replace the one id, a merge's one replaces the parts, a deleted line leaves the row with its remaining ids and a doubtful mark); **Re-align** on the translation's row is the explicit fallback, the same run with the chooser. No new route beyond the rows' read (`GET /api/content-representations/{id}/alignments`, the one addition, named; the writer is the existing check run). Acceptance: on the example page the English paragraph aligns into clauses each covering one to three Spanish lines with a score, two doubtful ones marked; editing a clause and saving re-aligns the new reading and the old rows stay on the old one; ⌘Z after an alignment run removes every row of that run as one; splitting line 5 leaves the clause covering lines 4 to 6 covering both pieces. *Test:* `test_translation_aligned_by_clause_6463.py` (not yet written, red first: the spans from the NLP pass, each span's line range and score, the region fallback, the set undo, the re-align on edit, the rows after a split), the existing `test_tie_text_to_lines.py` and `test_tie_after_segments_change_6443.py` named on Step 3.7. *Spec change:* 2026-11-08 22:45, the owner's #6463.
- `source.editor.parallel-text-lights-both-sides-and-the-preview` — **[GAP]** (#6463, #6455; Code: the live link's two seams, `.readerTextSelection` and the focused `RegionSelection` (`source.editor.live-link-from-the-reader-to-the-source-pane`, `source.editor.live-link-carries-a-set-of-lines`)) in Parallel Text a click on an English CLAUSE lights its source LINES (the alignment row's `segment_ids`) in every source column and their boxes in the Preview, with the translation's label pinned ("English · Claude Sonnet"), through the same two seams, the Reader pane publishing the clause's segment set; a click on a Spanish LINE lights every clause whose row covers it in every translation column (two translations light each their own clause) and the line in the Preview; a drag over several clauses or lines lights the union live; a doubtful clause lights in the doubtful colour of the tie glyphs; clearing clears. Acceptance: clicking "another, red" lights Spanish lines 3 and 4 in both level columns and their boxes in the Preview; clicking Spanish line 4 lights that clause in the first translation and the differing clause in the second; a drag over three clauses lights five lines. *Test:* `ParallelTextLiveLinkTests.swift` (not yet written; clause to lines, line to clauses across columns, the union, the doubtful colour), the existing `ReaderPreviewLinkingTests.swift`. *Spec change:* 2026-11-08 22:45, the owner's #6463.
- `source.editor.step-line-reads-and-writes-a-level` — **[GAP]** (#6429) every recipe step's row, in Set Up, Ready and Activity, says "reads <level>, writes <level>", from the job table (`recipes/jobs.py` takes and gives) and the step's settings (`reading_level` on a Normalise run; readers write as_written; Names, Dates and Statements read the WORKING TEXT, so their line names the level the page or project chose), and the rule is stated once in `source/readings-and-apparatus.md`'s terms: a step reads the counting reading at the working text's level unless its row names another, and writes at its own; the Inspector's Working text badge is that same level. Acceptance: a Normalise step asked for Modernised reads "reads as written, writes modernised"; after Use as Working Text on Modernised the Names step's row reads "reads modernised". *Test:* `test_step_line_reads_and_writes_6429.py` (not yet written), `StepLineLevelsTests.swift` (not yet written).
- `source.editor.order-list-edits-like-finder` — **[PARTIAL]** (#6476; owner 2026-11-09: Finder-style. Code: `ReadingOrderList` rows are plain text; Return and double-click both call `reveal`, there is no inline edit) in the Order list (the Inspector's Order tab and the Reader's list) Return on the one selected row renames it in place: a line edits its TEXT (the one correction path, `CorrectLine`, as Correct This Line), a region edits its NAME; Return commits, Esc cancels, a click away commits (Finder). Double-click reveals the row in the Preview (the existing `reveal`). A click only selects: it does not navigate and the Inspector keeps its tabs. A region has no name today (`Segment` carries none; the list shows "Region N" by place): the name is one optional field on the segment, set through `segment.update` with one ⌘Z, shown where it is set and in every list; an unnamed region keeps "Region N". Acceptance: select a line row, press Return, type, Return: the line's reading is corrected with one ⌘Z; select a region, Return, type "Inventory", Return: every list shows "Inventory"; double-click reveals. *Test:* `OrderRenameTests.swift` (written; Return on one row begins the edit, on several does nothing, the commit/cancel rules, a line goes to the correction path and a region to the name), `test_segment_name_6476.py` (still to be written). *Note 2026-11-11 (owner: "for the list of segments you have to click to the left of the name, not on the name"):* a click ANYWHERE on a row selects it, its words included. Cause: the row's content carried `.draggable`, which takes the mouse-down before the List sees it (the Library table's same fault, #6538); the ROW now drags (`View.itemProvider` with `SegmentDrag.itemProvider()`, payload `SegmentDrag.forRow`), so a click selects and a drag starts only once the pointer moves. *Test:* `fichero/Tests/Unit/general/Models/SegmentDragRowTests.swift`.
- `source.editor.order-list-selection-shows-everywhere` — **[PARTIAL]** (#6476; owner 2026-11-09. Code: `selection` is the list's own and `extend` handles Shift+arrows only) the list takes the usual multi-select (click, ⇧-click range, ⌘-click toggle, ⌥ as the platform gives it, ⌘A in the list); the selection is the shared one, so the same segments are selected in the Segments list and lit in the Preview, and a selection made there shows here (`source.editor.live-link-carries-a-set-of-lines`). When the Inspector's list is visible it shows the selection; the list never replaces the Inspector's tabs. The list's selection is a SET (today it is one id, so Shift- and ⌘-click select nothing more). Every pane that holds the shared selection draws it in the system selection colour while it has focus and in the grey inactive tone otherwise, so the focused pane is the one in colour (owner 2026-11-09 screenshot: Region 1 blue in the Segments list, Line 2 grey in the Order tab, and nothing says which the window acts on); the pane's path at the top follows the selection (page › Region 1 › Line 2, a count when several). *Test:* `OrderListSelectionTests.swift` (still to be written). *Note 2026-11-11 (owner: a row picked in the Segments list reached neither the Source view nor the Inspector):* the list wrote the pick as `onSelected?(InspectorPath.select(...))`; the Segments pane gives no `onSelected`, and an optional call with no callback never evaluates its argument, so the shared selection was never written there (the Inspector's Order tab, which passes one, worked). The double-click reveal had the same fault. The write is `InspectorPath.selectListPicks`, run before the callback; seen in the running app: a row picked in the Segments pane lights its box and the Inspector shows the line. *Test:* `fichero/Tests/Unit/general/Models/ListPicksReachTheSelectionTests.swift`. Built: the list's selection is a set (`picks`, `fichero/fichero/Views/Components/ReadingOrderList.swift`), written to the shared selection and read back from it, so Shift- and ⌘-click select more than one row; `fichero/Tests/Unit/general/Models/ListPicksReachTheSelectionTests.swift` pins the write. Not built: `OrderListSelectionTests.swift`.
- `source.editor.a-region-has-one-number-everywhere` — **[PARTIAL]** (#6476, built 2026-11-11, not yet seen in the running app; owner: "one region numbered differently". Cause: the Segments pane labelled a row by its place among the rows, so lines folded under an earlier region made the second region "Region 25", while the Order list numbered regions among the page's regions) a region is numbered among the page's regions on every list (the Segments pane, the Order list, the Inspector's Order section), and any other row by its place, through one rule (`SegmentsPane.numberingPlace`). *Test:* `SegmentsFilterTests.oneRegionNumbering`.
- `source.editor.order-list-moves-with-command-arrows` — **[GAP]** (#6476; owner 2026-11-09: ⌘↑/⌘↓ move. Code: drag, and ⌥⌘↑/⌥⌘↓ and ⌥⌘⇞/⌥⌘⇟ (to start/end) when the list has focus, all through `ReadingOrderMove` and `store.move`; plain ⌘↑/⌘↓ are not bound) ⌘↑ and ⌘↓ move the selected rows up or down one place in the order (the existing ⌥⌘ chords stay, unless the uniqueness test says one chord set is enough), each one audited move with one ⌘Z, the selection kept and scrolled into view; at an end the key does nothing. *Test:* `OrderListMoveKeysTests.swift` (not yet written; the target index as a pure function of selection and key, several rows keep their relative order).
- `source.editor.order-list-context-menu-and-menu-commands` — **[PARTIAL]** (#6476; owner 2026-11-09. Code: the row menu holds Correct This Line and Delete) the row's menu is the one item table (`SegmentMenuContent`, Step 1.9): Rename (Return), Reveal, Correct This Line, New Line / New Region, Join, Split, Move Up / Down / To Top / To Bottom, Run Next Step on Selection, Copy, Delete; every item is also a menu-bar command acting on the same selection with a chord that passes `MenuShortcutUniquenessTests`, and each disabled item says why. *Test:* `OrderListMenuTests.swift` (to be written), the existing `MenuShortcutUniquenessTests.swift`. Built: the row menu holds Correct This Line, Show in Preview, Move Into, Lift Out, Join, the run-a-step menu and Delete (`fichero/fichero/Views/Components/ReadingOrderList.swift`, `fichero/fichero/Views/Components/SegmentVerbMenu.swift`), and Page › Segments carries Show in Preview, Move, Correct and Delete, each with its reason when disabled (`fichero/fichero/App/Menus/FocusedCommands/ItemVerbs/FocusedCommandButtons+LineVerbs.swift`); Tests: `fichero/Tests/Unit/general/Models/OrderListMenuTests.swift::OrderListMenuTests`. Not built: Rename, New Line / New Region, Split, Copy and the Move items in the row menu, and one item table (`SegmentMenuContent`) serving both.
- `source.editor.preview-has-three-modes` — **[PARTIAL]** (#6482; owner 2026-11-10) the Preview has three modes, chosen by one three-way control in its toolbar, each with a chord: **Read** (the default: look, annotate, highlight, copy; what is drawn is shown, never edited), **Segments** (edit regions, lines, annotations and the order: draw, reshape, move, rename, reorder; the Order list's edits live here), **Image** (change the pixels: Enhance, Clean up the folder, crop, straighten, rotate, split, and the Edited / original toggle). Today's single "Edit" is Image. Enhance and Clean up the folder leave the always-visible bar over the picture (#6362's overlay, `SourcePaneImageControls`) and sit in Image mode; the full operation set stays as `image.ops.edit-mode-offers-every-operation` says. *Test:* a mode-to-controls table (`PreviewModeTests.swift`, to be written): Read offers no pixel or structure tool; Segments offers the shape tools and no pixel op; Image offers the pixel ops and no shape tool. Built: Read, Segments and Image are one selector in the Preview head (`fichero/fichero/Models/PreviewWorkMode.swift`, `fichero/fichero/Views/Shell/ContentView/Layout/ContentView+PreviewPaneHead.swift`) and Enhance and Clean up show only in Image (`SourcePaneImageControls`, removed by #6436); Tests: `fichero/Tests/Unit/general/Models/PreviewWorkModeToolsTests.swift::oneState`. Not built: a chord for each mode, `PreviewModeTests.swift`.
- `source.editor.toolbar-follows-the-mode` — **[PARTIAL]** (#6482, #6511, #6523; owner 2026-11-10) the tool row changes with the mode (`source.editor.preview-has-three-modes`). Read: Select Text, Select Words, Highlight, Line, Text Note, Star, Check; no box tools, and the segment boxes are drawn but not selectable. Segments: Select, Shape (region or polygon), Edit Points (add, move, remove a vertex), **Split** (a knife: draw a stroke across a region or line and it becomes two), Merge, Delete, Rename; no annotation tools. Image: crop, straighten, rotate, split page, Enhance, Clean up the folder. *Test:* the tool list per mode (`PreviewModeToolsTests.swift`, to be written). Built: the tool row shows each mode's tools from one table (`PreviewWorkMode.tools`, `fichero/fichero/Models/PreviewWorkMode.swift`, read by `fichero/fichero/Views/Shell/PaneHead/PreviewMarkupToolsRow.swift`); Tests: `fichero/Tests/Unit/general/Models/PreviewWorkModeToolsTests.swift::read`, `::segments`, `::image` (the bullet's `PreviewModeToolsTests.swift` does not exist). Not built: Edit Points and Rename as row tools. Not built (#6511): Split as a row tool; the Segments row's table holds Select, Draw Region, Shape Kind, Delete and Combine, and Split is only the menu item "Split Line at Point" (`fichero/fichero/App/Menus/FocusedCommands/SegmentMenuCommands.swift`). Not yet (#6523): `PreviewWorkModeToolsTests` is listed by #6523 as never run. Whether a Segments-bar button that cannot apply is grey (#6511, #6523) or absent (`source.editor.segment-verbs-are-the-same-everywhere`) is not stated here: the two disagree and the owner has not chosen; today the Segments row draws Delete and Join whenever the mode offers them and disables them until they can apply (`fichero/fichero/Views/Shell/PaneHead/PreviewMarkupToolsRow.swift`, comment "owner 2026-11-10: for discovery; this bar only"), while the comment in `fichero/fichero/Models/PreviewWorkMode.swift` says "never greyed".
- `source.editor.split-and-edit-points-are-audited` — **[PARTIAL]** (#6482) Split, Merge and Edit Points each send one audited action and undo as one step; a Split gives the two new segments the old one's parent and places them in its reading-order slot. Needs engine actions (`segment.split`, `segment.merge`) if none exists: a builder tell, not app logic. *Test:* to be written. Built: Split (`segment.split`, the Knife), Join (`segment.merge`) and moving, adding or removing a point each send one audited action with one undo (`fichero-server/src/fichero_server/api/routes/document/segments.py`, `fichero/fichero/Models/SegmentEdit+Tools.swift`, `fichero/fichero/Models/SegmentShapes.swift`); Tests: `fichero-server/tests/unit/api/test_segment_split_knife.py`, `fichero-server/tests/unit/api/test_segment_merge_lines.py`, `fichero-server/tests/unit/api/test_segment_every_tool_saves_and_undoes.py`, `fichero/Tests/Unit/general/Views/Source/KnifeStrokeTests.swift`. Not built: a test that the two parts of a split take the old segment's reading-order slot.
- `source.editor.renditions-sit-with-the-flip-arrows` — **[PARTIAL]** (#6482) the Renditions menu is one group with the up/down flip arrows, not apart in the pane head; it names the position ("Edited · 2 of 3") and lists the renditions in flip order, least to most processed, each with a plain label (Original, Enhanced, Deskewed, Edited, SVG). The menu lists only whole-page renditions, never segment pictures. *Test:* the menu order equals the flip order (`RenditionMenuOrderTests.swift`, not yet written). Built: the flip arrows and the renditions menu sit together in the Preview head (`fichero/fichero/Views/Shell/PaneHead/PreviewHeadControls.swift`); no test pins it. Not built: the position in the menu's title ("Edited · 2 of 3"), `RenditionMenuOrderTests.swift`.
- `source.editor.display-menu-has-order-switches` — **[PARTIAL]** (#6482; owner 2026-11-10) the Display (What to show) menu holds switches only, no help text and no mode entries: **Shade by Reading Order** (on by default; off, every line is full strength) and **Show Order Numbers** (a small number on each box, in reading order). "Edit Segments" leaves the menu: the mode control at the top owns it. The shade runs light to dark clearly enough to tell first from last (`RegionColours.lightestStrength` 0.4, was 0.7, which read as one colour across 19 lines); the Order list's swatches always use the shaded tones, whatever a Preview pane's switch says (the switch is per pane and changes only that page, #6725). *Test:* `RegionColoursTests.shadeCanBeOff` (written); the numbers: to be written. Built: Show Order Numbers and Shade by Reading Order are switches of the Display menu (`fichero/fichero/Views/Reader/ReaderToolbar.swift`), the lightest strength is 0.4 (`fichero/fichero/Models/RegionColours.swift`) and Edit Segments is not in the menu; Tests: `fichero/Tests/Unit/general/Models/RegionColoursTests.swift::shadeCanBeOff`, `::orderNumbers`, `fichero/Tests/Unit/general/Views/Shell/PreviewChromeShortcutGuardTests.swift::fiveSwitchesByName`. Not built: a menu of switches only (it also holds the transcription font menu and the Region Colours legend).
- `source.editor.selection-is-shared-without-a-preview` — **[PARTIAL]** (Reader half built 2026-11-11, not yet seen in the running app: `WindowState.pickInReader` is the Lines view's plain click and the Content view's caret: it selects into `sharedRegionSelection` (the window's own with no Preview), reveals in a focused Preview, and, when the selection changed, shows the Inspector on its Content tab (the one `.showInspectorTab` route; `SourceSectionView` there shows the Segment pane); the web Reader's `syncSelectedLines` reads `sharedRegionSelection`. *Test:* `LineRevealTests.aReaderPickSelectsForTheWindowAndShowsTheInspector`. Left: the Segments pane's own `@State picked`; #6482; owner 2026-11-10: selecting a segment in the Reader should update the Inspector) the Reader's lines, the Order lists and the Inspector share one selection whether or not a Preview is open: the window holds its own (`WindowState.windowSelection`) and a focused Preview's takes over (`sharedRegionSelection`). Selecting a segment also makes the Inspector's Content tab show that segment. *Test:* `RegionSelectionPerPaneTests.windowSelectionWithoutAPreview` (written, not yet run). *Note 2026-11-11 (owner, ux2 worker's reading of the code):* clicking a line in the Reader must take you to that line's Segment pane in the Inspector; today it only mirrors the highlight. Cause: a PLAIN click on a line calls `WindowState.revealSegments`, which returns nothing when no Preview is focused and never writes `windowSelection`, while ⌘- and ⇧-click do write it through `InspectorPath.select` (`ReaderLinesView.pick`). So: a plain click selects through `InspectorPath.select` into `sharedRegionSelection`, THEN reveals in the Preview when one is focused, and shows the Inspector (opened if hidden) on its Source tab through the one `.showInspectorTab` route, where `SourceSectionView` already shows the Segment pane for a non-empty selection. The same in the Reader's Content view (a click or the caret on a line) and the Segments pane (its own `@State picked` becomes the shared selection read back); the web Reader's `syncSelectedLines` reads `sharedRegionSelection`, not only the focused Preview's. *Test:* `RegionSelectionPerPaneTests.windowSelectionWithoutAPreview`, plus a Reader pick with no Preview writes the window selection (`ReaderLinesTests`, not yet written).
- `source.editor.top-path-names-the-selection` — **[GAP]** (#6482; owner 2026-11-10) the path at the very top of the window ends with what is selected, whatever it is: a segment ("Line 4"), several ("3 lines"), a region, a rendition ("Edited") or an artifact; the Reader pane's path already does this for segments (`SegmentCrumbs`). *Test:* `SegmentCrumbsTests` extended for region, rendition and artifact (not yet written).
- `source.editor.kind-has-its-own-icon` — **[PARTIAL]** (#6482, #6519; owner 2026-11-10: dots for regions and lines are not enough; icons for regions, lines, segments, polygons, baselines, and characters, words, glyphs, symbols) every segment row and selection mark shows an icon for its KIND in place of the plain dot, in its region's hue and reading-order shade: region `rectangle.dashed`, line `text.alignleft`, word `textformat.abc`, character `character`, glyph `a.square`, symbol `asterisk` (DRAFT: the owner confirms the set). A segment drawn as a polygon, a baseline or a point carries a second, smaller mark beside it (`pentagon`, `line.diagonal`, `smallcircle.filled.circle`); a plain box carries none. ONE table (`SegmentKindIcon`) serves the Order list, the Reader, the Inspector and the Preview's selection, so they cannot drift; an unknown kind falls back to the region's icon. *Test:* the kind-to-icon table is a pure value (`SegmentKindIconTests.swift`, not yet written); the drawing: not run.
  *Correction* (read on disk 2026-11-28): four kinds have an icon, drawn in the region's hue on the outline row (`SegmentHierarchy.Level.symbolName`, `fichero/fichero/Models/SegmentHierarchy.swift`; `fichero/fichero/Views/Components/ReadingOrder/SegmentOutlineRow.swift`). *Tests:* `fichero/Tests/Unit/general/Models/SegmentKindSymbolTests.swift`. Not built: the one table this line names, the other kinds, the second mark, the Reader, Inspector and Preview uses. The full icon table is `segment-metadata.md`. Not built (#6519, "Kind icons only in the Order list: add them to the Segments grid, Inspector rows and Reader"): the Segments grid, which this line's list of surfaces does not name, has no kind icon either; `symbolName` is read in one view, `SegmentOutlineRow.swift`. Was: "`SegmentKindIconTests.swift`, not yet written" no longer true since the test of the kind-to-symbol table is `fichero/Tests/Unit/general/Models/SegmentKindSymbolTests.swift`; #6519 lists it as never run.
- `source.editor.segment-row-shows-its-facts-as-icons` — **[PARTIAL]** (#6482; owner 2026-11-11: icons in the segment list for language, direction, script and Unicode, and where an inherited value comes from. Code before: rows showed only the kind's symbol in the nested Order list (`SegmentHierarchy.Level.symbolName`); direction laid text out and was never shown; the Inspector's `InspectorLanguage` rows give value, origin and basis as text, from the engine's `resolve_script`, `resolve_language`, `resolve_direction` with `LanguageResolution.level`. Built 2026-11-11, the first slice: `SegmentRowFactsView` after a row's words in the Segments list: the count, a direction arrow, language and script capsules dimmed when inherited with a tooltip naming where from ("from its region"), and the reading's state (a person glyph; a caution glyph with the confidence below 0.8; "no reading"); made once per list by `SegmentRowFacts.all`; a "Show in Rows" submenu in the pane's view menu picks which, saved per window (`@SceneStorage("segments.rowFacts")`); `ReadingOrderList` only takes a `rowAccessory` closure. Not built: Unicode facts, the tooltip naming the parent by its number. Seen in its preview, not yet in the running app.) every segment row (`source.editor.segment-row-is-the-same-in-every-lens`) carries small icons for what is known of the segment: kind; script (ISO 15924 code); language (BCP 47 tag); direction and line progression; the Unicode facts of its shown reading (the scripts its characters are in, characters outside the declared script, private-use or MUFI characters, the normalisation form); certainty and damage marks; whether its text is tied, doubtful or untied (`source.editor.content-shows-its-tie-to-the-lines`); ground truth (`source.reading.ground-truth-is-a-reading`). An inherited value is drawn dimmed and its tooltip names where it came from ("Latin · from the page", "right to left · from region 2"); a value set on the segment itself is drawn full. The icons come from one engine answer per page, not one call per row. Acceptance: a word in a Latin region of a Spanish page shows "la" dimmed with the tooltip naming the region. *Test:* `fichero/Tests/Unit/general/Models/SegmentsFilterTests.swift` (the first slice: `allMatchesEach`, `shownRoundTrips`, `factWords`); the icons from the engine answer are not yet tested. *First slice (owner 2026-11-11: as much as the list can show, words, characters and reading direction among it):* from what the page's segments already carry, no new call: the kind's icon; the counts (a region its lines, a line its words, a word its characters, each of its shown reading or its children); the direction as an arrow (→ ← ↓ ↑), dimmed when inherited from a parent (`SegmentStore.direction(of:)`); the language and script codes as small capsules, dimmed when inherited from a parent segment; the reading state: no reading, a person's reading (the person glyph), a machine's reading below its confidence floor (a caution glyph with the confidence), the teacher-line flag as today. A **Show in Rows** submenu of the pane's view menu switches each fact on or off for the window, all on by default except the codes. Each fact's tooltip says it in words ("7 words · 38 characters", "right to left, from region 2"). One model (`SegmentRowFacts`) computes them for every lens. *Correction* (read on disk 2026-11-28; owner 2026-11-28): every fact is on by default, the codes included (`SegmentRowFacts.Shown.decode` reads the saved "all" as every case; `fichero/Tests/Unit/general/Models/SegmentsFilterTests.swift::shownRoundTrips`), where this line says "all on by default except the codes". The Show in Rows submenu is drawn in three menus of the pane head, and one choice is saved for the window, so two Segments panes in a window share it. The owner's direction of 2026-11-28 moves the choice to the bottom bar's Metadata button, kept per pane, and widens the list of fields: `segment-metadata.md` (`source.metadata.menu-shows-and-hides-each-field`, the icon table). Not shown on a row today: the type, a confidence of 0.8 or more, part of the text or not, who made the segment, its dates, a hand, tags and notes.

### Layout and Reading: the model, the screens, the owner's questions, issues to file (2026-11-28, #6670)

Written 2026-11-28 from the owner's ruling of that day, for the `source.editor.shown.*` lines above. Read on disk with
`git grep` and the files named; no code index was reachable. The head's content controls and the always-shown
renditions and readings menus are on the owner's polish branch and not on this tree; the lines above say which tree
each fact is from. Nothing here is built.

**The model.** A page has layouts and readings.

| Thing | What it is | In the engine today |
|---|---|---|
| Layout | geometry: regions, lines, baselines and their order, from a segmentation run, an import or a person | a `SegmentPass` and its segments |
| Line reading | text on one layout's lines | the readings on that pass's segments from one artifact, run or person; no row of its own |
| Page reading | text with no geometry: a model's page transcription, a translation | a `transcription` or `translation` artifact, or the page's own content |
| Rendition | an image of the page; a layout is measured on one | a `Rendition` row |
| Promoted (the best) | the default for everyone, read by exports and the next steps | the working pass (`pass.choose_working`); per line, the reading that counts; nothing for a page's reading as a whole |
| Shown | what one window draws for one page | `SegmentStore.pickedPassByDocument`: a pass id per page for the whole library; no shown reading |

Three facts about an entry are kept apart and all three show: **when** it was made (the list's order), whether the
**last step run** made it (Latest), and whether it is the page's **best** (bold; what is promoted).

**What this changes in earlier text.** The view choosers review of 2026-11-28 gave the reading no chooser (its
section 3.3: the reading shown is always the one that counts) and proposed the choosers in the bottom bar (its
question 1). The owner's ruling of the same day gives the reading a menu and puts both menus in the Source head. The
`panes.choosers.*` lines are not reworded here; question 10 below asks which stands where.

**What the person sees.**

- **Where it opens.** The Source head, after the page count: the renditions menu where the page has more than the
  original, then Layout ▾, then Reading ▾. The Segments view's list heading and Metadata, and the Reader's head,
  name the same shown reading and layout.
- **Empty.** A page with no layout shows "No Layout Yet" and one with no reading "No Reading Yet", greyed, each with
  a tooltip saying what the thing is and which step makes one. "On these lines" with no entry reads "No reading on
  these lines yet".
- **Loading.** While the listing loads the two titles show the last names known for the page, else "Layout" and
  "Reading", and the menus open with "Loading…"; the page keeps drawing what it drew.
- **Error.** When the listing cannot be read the menus say "Layouts and readings unavailable" with the engine's
  words in the tooltip, and the page shows what is promoted. A refusal from Promote… or Align to Layout… is shown
  as the engine worded it, and nothing on screen changes.
- **Acceptance.** With Kraken's reading promoted, picking Claude's reading in the Source head changes the words in
  the Source text, the Segments rows and the Reader, each of the three places says "Claude transcription · not
  promoted" and "Promoted: Kraken lines", and Promote… then ⌘Z leaves the page as it was.

```
Source head      ‹ ›  9/110   [Enhanced ▾] [Kraken lines ▾] [Claude transcription ▾]            [▣ ▾]

Layout ▾                                        Reading ▾
  PAGE XML import                                 On these lines
    Import · page_0009.xml · Nov 28, 09:20        ✓ Claude transcription          Latest
  ✓ Kraken lines (bold)                               Read · claude · cloud · Nov 28, 09:05
    Find Lines · blla · this Mac · Nov 28, 09:00    Kraken read (bold)
  ─────────────                                       Read · kraken · this Mac · Nov 28, 09:01
  Promote…                                        Page text
                                                    Gemini page transcription
                                                      Transcribe · gemini · cloud · Nov 27, 16:40
                                                  ─────────────
                                                  Align to Layout…
                                                  Promote…

Segments heading   Reading: Claude transcription · not promoted     Promoted: Kraken read   [Promote…]
```

**Questions for the owner.** Each has a recommendation; the lines above are written to the recommendation and
change with the answer.

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: yes, one thing. **Is "best" the same thing as "promoted"?** The ruling speaks of the page's chosen default (best, bold) and of
   promoting. *Recommended: yes, one thing.* The bold entry is the promoted one, Promote… is the only way to move
   it, and the engine's `is_best` is that one fact. Two marks that differ (a best that is not what exports read)
   would be a third state to explain.
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: in the app, per window and page. **Where is the shown choice kept?** *Recommended: in the app, per window and page,* lasting while the window is
   open and saved with a workspace; the engine keeps only what is promoted and takes the shown pair as parameters
   on each read. The other way, the engine keeping a shown choice per page, makes two windows and two people follow
   each other, which is today's fault.
3. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **What does a line show when the shown reading has no text for it?** *Recommended: no text, with a faint "not
   in this reading" mark.* Showing the promoted text there would mix two readings on one page with no way to tell
   them apart.
4. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: they stay. **Do renditions stay a third choice, or fold into Layout?** *Recommended: they stay,* shown only where a page has
   more than the original, and the interim always-shown menu goes. One image carries many layouts, and the lines
   are drawn on whichever image is shown, so folding would list every layout once per image.
5. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **Do the Reader and Segments carry the two menus, or only the label?** *Recommended: the Reader's head mounts the
   same two menus* (it has the Pass menu today) *and the Segments view names the shown pair in its heading with
   Promote…,* gaining the menus only if question 10 moves them to the bottom bar.
6. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **Picking another layout: what happens to the reading shown?** *Recommended: the page shows that layout's best
   reading, else its newest, and the Reading title changes with it.* A line reading belongs to one layout and
   cannot be drawn on another without Align to Layout….
7. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: yes, the last step run or import. **Does an import count for Latest?** The ruling says the last step run. *Recommended: yes, the last step run or
   import,* so a file imported after the last run is not at the top without the tag.
8. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: the refusal is kept, never a partial fit. **Align to Layout… when the counts differ.** Today the alignment needs the same number of lines of text as lines
   on the page and declines otherwise. *Recommended: keep the refusal, in words with both counts, and never a
   partial fit;* and the aligned reading is never promoted by the alignment.
9. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **What does Promote… mean for a page reading?** No action promotes a page's reading as a whole today.
   *Recommended: a page has one promoted layout and one promoted reading, and the reading may be a page reading;*
   exports and the next steps then read the page text, and the lines keep their own readings unpromoted. Promoting a
   line reading requires its layout to be the promoted one.
10. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: the Source head, as ruled 2026-11-28; one component whichever bar holds it. **Head or bottom bar?** *Recommended: the Source head now, as ruled 2026-11-28;* if the view choosers review's
    question 1 is answered for the bottom bar, the same one component moves there and no second one is made.

**Issues to file.** The worker holds no tracker access; the pipeline files one issue per build-order step (1.33 to
1.40). Beyond those:

| # | Title | Kind | Behaviour or note |
|---|---|---|---|
| 1 | Layout ▾ and Reading ▾ replace the Pass menu; one shown reading per page per window (umbrella) | feature | every `source.editor.shown.*` line; milestone `segment-editor`; blocked on questions 1, 2 and 9 |
| 2 | Picking a reading changes the segments drawn and not the text shown | bug | `source.editor.shown.one-shown-layout-and-reading-per-page-per-window`; the owner's report of 2026-11-28 on #6670 |
| 3 | No surface says which reading, layout, rendition or flow is shown, or what is promoted | bug | `source.editor.shown.every-surface-says-what-is-shown-and-promoted` |
| 4 | The picked pass is one value for the whole library, so a second window follows it | bug | `source.editor.shown.one-shown-layout-and-reading-per-page-per-window`; the view choosers review, 2.3 |
| 5 | Engine: no route lists a page's layouts and readings, and a line reading has no identity | engine | `source.editor.shown.layouts-and-readings-are-listed` |
| 6 | Engine: the page text and segments routes cannot answer with a named reading | engine | `source.editor.shown.reads-take-the-shown-reading` |
| 7 | Engine: no action promotes one reading for a whole page | engine | `source.editor.shown.best-is-set-as-one-action`; question 9 |
| 8 | Engine: the transcript alignment is a route with no undo that picks the transcript itself, and no screen calls it | engine, app | `source.editor.shown.page-reading-aligns-onto-a-layout` |
| 9 | The Pass menu titles an entry by maker and date, not by its artifact | bug | `source.editor.shown.layout-and-reading-menus` |
| 10 | The always-shown renditions menu is empty on most pages | app | `source.editor.shown.renditions-stay-their-own-menu-shown-where-there-is-a-choice`; question 4 |
| 11 | A page reading has nowhere to be read in the Source view | app | `source.editor.shown.page-text-has-a-panel` |
| 12 | The user manual has no section on renditions, layouts and readings | docs | `source.editor.shown.manual-says-layouts-readings-renditions` |
| 13 | Comment on the view choosers umbrella: the reading now has a chooser, and it is in the head | note | question 10; `panes.choosers.chips-in-the-bottom-bar` |

### Engine facts not yet shown (audit 2026-11-11, #6551)

- `source.editor.facts-say-where-they-come-from` — **[GAP]** (#6551, #4938; Code: `Segment.language_meta`, `script_meta` and `direction_meta` carry source, status and level, and the cascade names the segment that answered (`LanguageResolution.segment_id`, 1911fa5d6); the list row only dims an inherited value) every place that shows a segment's language, script or direction says where it came from in words on hover ("set by a person on region 2", "detected from the letters", "from the page"), from the engine's own record, never re-derived in the app. *Test:* `SegmentFactSourcesTests.swift` (not yet written).
- `source.reading.doubted-letters-are-tinted` — **[PARTIAL]** (#6551, #5707; Code: a reading's `char_confidences` is kept and never read by the app) the Reader and the Inspector tint the letters of a reading its reader doubted (below its confidence floor), so a person sees where to look; a reading with no per-letter confidence draws plain. *Test:* `ReadingLetterConfidenceTests.swift` (to be written). Built: the Reader's Lines view tints each word of a reading by its confidence band, from the engine's bands on the reading (`fichero/fichero/Models/Training/ReaderConfidenceBands.swift`, `fichero/fichero/Views/Reader/Page/Lines/ReaderLinesView.swift`); Tests: `fichero/Tests/Unit/general/Models/ReaderConfidenceBandsTests.swift`. Not built: the tint letter by letter, the tint in the Inspector, `ReadingLetterConfidenceTests.swift`.
- `source.reading.why-it-counts-is-its-record` — **[PARTIAL]** (#6551; Code: `counting_basis` and `read_by` reach the app only as `ShownReadingLabel`'s one line) a reading's Inspector box shows its record: who or what read it (`read_by`), why it counts or does not (`counting_basis`), and the run that made it, linked to Activity. *Test:* `InspectorReadingRecordTests.swift` (to be written). Built: a reading's row in the Inspector says who read it and, for the one that counts, why, with View Run opening its run (`fichero/fichero/Views/Inspector/Source/Sections/InspectorTextSection.swift`, `fichero/fichero/Models/InspectorText.swift`); Tests: `fichero/Tests/Unit/general/Models/InspectorTextReadingTests.swift`, `fichero/Tests/Unit/general/Models/InspectorTextTests.swift`. Not built: why a reading does not count, `InspectorReadingRecordTests.swift`.
- `source.pass.list-shows-ground-truth-rank-and-original` — **[GAP]** (#6551, #4947; Code: `PUT /api/passes/{id}/ground-truth` has no caller in the app) the page's Making section lists every pass with its rank in the working-pass ranking, whether it is ground truth (a switch, the audited call), and its original file when it has one. *Test:* `InspectorMakingPassesTests.swift` (not yet written).
- `source.reading.chains-and-runs-are-links` — **[PARTIAL]** (#6551, #6492; Code: a reading's `derived_from` and `corrects` ids and its run id are not shown) a reading says what it was derived from and what it corrects, each a link to that reading, and its run id opens the run in Activity. *Test:* `InspectorReadingChainTests.swift` (not yet written). Built: a reading's View Run opens the run that made it, and a correction says it is one in words (`fichero/fichero/Views/Inspector/Source/Sections/InspectorTextSection.swift`); no test pins it. Not built: the links to the reading it corrects and the reading it was derived from, `InspectorReadingChainTests.swift`.
- `source.segment.alto-line-types-are-shown` — **[GAP]** (#6551; Code: an ALTO line's type survives only as `foreign["alto:tags"]`) an imported line type (heading, margin, interlinear) is the segment's type, shown as its row icon and exported back. *Test:* `test_alto_line_types_round_trip.py` (not yet written).
- `source.segment.history-says-it-was-merged-or-split` — **[GAP]** (#6551; Code: merged and split segments forward their old ids; History lists versions only) the segment's History says when it was made by joining or splitting others, naming them, and a reference to an old id says where it went. *Test:* `SegmentForwardingHistoryTests.swift` (not yet written).
- `source.segment.carried-facts-say-where-from` — **[GAP]** (#6551, #5165; Code: accepting a match carries readings and marks across; the segment does not show what came from where) a reading or mark carried from a matched segment says so on the segment, naming the match. *Test:* `CarriedFactsTests.swift` (not yet written).
- `source.reading.shows-its-own-language-and-script` — **[GAP]** (#5158, #6551; from the UX-wiring audit of 2026-09-27. Code: `InspectorText.Reading` in `fichero/fichero/Models/InspectorText.swift` has no language or script field) a reading whose own language or script differs from its segment's (a transliteration of a Latin-script line into Arabic script) says so in the Inspector's Text section, from the engine's answer for that reading (`source.lang.reading-overrides` in `languages-scripts-signs.md`). *Test:* not yet written.
- `source.lang.project-script-is-declared-on-a-screen` — **[GAP]** (#5158; from the UX-wiring audit of 2026-09-27. Code: `git grep -n -E 'LibraryScript|library_script' -- fichero/fichero` finds nothing; the engine's declaration is reached from MCP and the command line only) a person declares a script no registry has (its code, a name and an encoding) from a screen, as one audited action, and may then set it on a segment (`source.lang.project-declared` in `languages-scripts-signs.md`). Where the screen lives is not designed. *Test:* not yet written.
- `source.editor.layout-order-is-plainly-labelled` — **[PARTIAL]** (#6482) the order's name ("Layout Order") is a visible heading with its picker, not a small subtitle menu, in the Reader's Segments view and the Inspector's Order tab, at the top like the renditions and ALWAYS there: with no named order it still reads "Layout Order" and its menu offers Create Named Order (the footer sentence and button are gone; what a layout order is lives in the tooltip, never in the menu); in Segments mode the Order list and the Reader's lines are both visible together. *Test:* the heading is present when there is one order and when there are several (`ReadingOrderHeadingTests.swift`, not yet written). Built: the order's name is a headline with its menu at the top of the list, and reads "Layout Order" with Create Named Order when the page has no named order (`fichero/fichero/Views/Components/ReadingOrderPicker.swift`, `fichero/fichero/Views/Components/ReadingOrderList+Unordered.swift`); no test pins it. Not built: `ReadingOrderHeadingTests.swift`; the empty state still carries the sentence "This page has no named order yet.".
- `source.editor.empty-order-fills-the-pane` — **[PARTIAL]** (#6482) with no reading order or no segments, the "No Reading Order" state is centred in the pane's full height, the same height as a list with rows, so the pane does not jump when the first segment arrives. *Test:* not run: a UI check of the pane's frame with zero and with some rows. Built in `fichero/fichero/Views/Components/ReadingOrderList.swift` (the No Reading Order state takes the pane's full height); no test pins it.
- `source.editor.segment-verbs-are-the-same-everywhere` — **[PARTIAL]** (#6476; owner 2026-11-10) the same segment verbs are offered on a segment in the Order list, the Reader's lines, the document Inspector and the Preview, by every route: a context menu, drag and drop, the keyboard and the menu bar (Edit › Segments), from ONE table (`LineVerbsTarget`), so no surface has a verb another lacks. The verbs: **Set Kind / Direction / Mark as Text or Furniture** (the attribute menu, `segment.update_many`), **Move Into Region ▸** (a submenu of the page's regions; the drag onto a region row does the same; `segment.reparent`), **Lift Out of Region** (to the page), Merge (two or more lines; `segment.merge`), Split (`segment.split`), Delete, Correct This Line / Rename, Show in Preview, Move Up/Down/Start/End. A verb that cannot apply to the selection is absent, not greyed (the menu shows only what can be done). *Test:* the verb table per surface and selection is one pure value (`SegmentVerbsTableTests.swift`, to be written); the same verb set from the menu, the keyboard and a drop is asserted by name. Built: one menu body gives the Order list's rows and the Reader's lines the same verbs (Move Into, Lift Out, Join, the attribute menu), absent when they cannot apply (`fichero/fichero/Views/Components/SegmentVerbMenu.swift`); Tests: `fichero/Tests/Unit/general/Views/Preview/SegmentVerbMenuTests.swift`. Not built: the same table for the Preview, the Inspector and the menu bar, Split in it, `SegmentVerbsTableTests.swift`.
  *Built (2026-11-28, the owner: no Convert to Region on a segment's right-click):* the Segments pane's Strip and
  Grid pictures mount the one `SegmentVerbMenu` for their segment's page (Convert to Line / Region, Join, Move Into,
  the region verbs), as the Order list and the Reader's lines do; before, they offered only Open and Run Step. Test:
  `fichero/Tests/Unit/general/Views/Preview/SegmentVerbMenuTests.swift::pictureMenuMountsTheVerbs`.
- `source.editor.order-list-drags-out-and-into-a-workflow` — **[PARTIAL]** (#6476; owner 2026-11-09: drag to the Desktop; run a workflow on a segment or a collection) rows are draggable: a drag to the Desktop or another app gives the selection's text (a line) or a text file of the region's lines in order; a drag onto a workflow (or its Run on Selection item) runs it on those segments, the same scope rule as `source.editor.run-the-next-step-on-the-selection`; a drag inside the list is still a reorder. *Test:* `OrderListDragTests.swift` (to be written; the payload per selection, the workflow scope). Built: a row dragged out of the app gives its line's text, one item per row (`SegmentDrag`, `fichero/fichero/Models/SegmentMover.swift`); Tests: `fichero/Tests/Unit/general/Models/SegmentDragRowTests.swift`. Not built: a region's lines as one text file, the drag onto a workflow, `OrderListDragTests.swift`.
- `source.editor.order-list-drag-reorders-and-reparents` — **[PARTIAL]** (#6577, #6476; owner 2026-11-13: dragging a line into another region stopped working, a regression of the drop built 2026-11-10, to be restored with its test run against the real drop; owner 2026-11-09: "drag and drop a line to put it into a region". Code: `ReadingOrderList`'s `onMove` reorders the top level only; the nested rows (`SegmentOutlineRow`) take no drop; `segment.update` re-parents, `source.editor.regions-nest`, Step 1.12) in the nested Order list a row drags within its level (reorder, as today) and onto a region row or between a region's lines (re-parent: the line becomes that region's, placed where it dropped); a drop that cannot hold the dragged kind (a region into a line, a line onto itself) shows no drop target; one audited action (the re-parent and the place together) and one ⌘Z; the Segments list and the Preview follow. BUILT 2026-11-10 (owner confirmed a multi-line drop into Region 3 and from the segment list to the Inspector): the drop onto a region row, the whole row lit like the sidebar, through `OrderDrop.accepted` and `segment.reparent` (engine, audited, one undo; reading-order entries are not touched, so a reorder inside the list is still `reading_order.place`); what is still a GAP is the drop BETWEEN a region's lines (placing it) and a drop on the Reader. The Reader shows only lines and no region rows (`ReaderLinesView`), so there is nothing to drop onto there: its line menu carries the same verbs instead (`source.editor.segment-verbs-are-the-same-everywhere`: Move Into Region ▸, Lift Out, Join, the attribute menu, from `SegmentVerbMenu`). *Test:* `OrderListReparentDropTests.swift` (written, passes; the drop target as a pure function of the dragged kind, the row and the position; the refusal cases). *Fix 2026-11-17 (#6577), not yet seen in the running app:* the break was 4c2fafd6a (2026-11-11, #6476), which moved the row's drag from `.draggable` to `itemProvider` so a click on a row's words selects it; the List's `ForEach` also carried `.onMove`, and with the List owning the drag it took every in-list drag as an insertion between rows, so a drop ON a region row never reached `movable`'s `.dropDestination`. The `.onMove` is gone: a drop on a region row moves the lines in, a drop on another row takes its place (`reordered`), and ⌥⌘↑/↓ still move by key. No unit test can pin SwiftUI's drag routing; to check by hand: drag a line onto a region row (it lights, the line moves in, one ⌘Z), onto a line row (it takes that place), and click a row's words (it selects).
- `source.editor.order-list-indents-with-tab` — **[PARTIAL]** (#6476, built 2026-11-11, not yet seen in the running app; owner 2026-11-11 work order: "Tab/Shift-Tab indent/outdent") in the nested Order list (the Segments pane), Tab puts the selected rows into the row just above the first of them at its own level when that row can hold them (a line into the region above it: `OrderDrop.accepted`), and Shift-Tab takes them out of their parent into the parent's own parent (a line out of its region to the page); each is the one audited reparent, one ⌘Z, the same as a drop on a region (`SegmentMover.run`). Where there is nowhere to go the key is not taken, so Tab still moves the focus; with the filter on it does nothing. *Test:* `OrderListIndentTests.swift`.
- `source.editor.double-click-a-line-edits-it-in-the-inspector` — **[GAP]** (#6476; owner 2026-11-11 work order: "double-click a line in the Inspector list or the Reader opens it for editing in the Inspector". Code: a double-click on an Order-list row reveals it (`ReadingOrderList.reveal` → `WindowState.revealSegments`); from the Inspector's own Order section the Inspector holds where it was (`LineRevealTests.aRevealFromTheInspectorsOrderTabLeavesTheInspectorWhereItWas`, ruled 2026-10-04), so this changes that ruling for the double-click only; Return renames in place) a double-click on a line in any Order list (the Inspector's Order section, the Segments pane) or in the Reader's Lines view selects the line for the window (`WindowState.pickInReader`), reveals it in a focused Preview, shows its Segment pane in the Inspector, and opens its counting reading in the Inspector's editor (Edit…), the caret at the end; Esc leaves the editor, ⌘Return saves. A single click keeps today's behaviour. Design: a token request on `WindowState` (segment id + count) that `SegmentInspectorView` takes once the line's readings have loaded. *Test:* `LineRevealTests` (not yet written: a double-click asks the edit; the Inspector opens Edit… on the counting reading).
- `source.editor.correct-this-line-shows-the-ink` — **[PARTIAL]** (#6476; owner 2026-11-09: "it opens an alert; the alert should show the source image and let us zoom in". Code: `CorrectThisLineModifier` asked in a text-only alert; the line's picture is `SegmentPictureService.picture` (the Reader's row fetches it)) Correct This Line (the Reader's rows, the Preview's popover, the menu items) asks in a sheet that shows the line's picture above the words: zoomed by the pinch, the zoom buttons and ⌘+ / ⌘-, between the line's own size and six times it, scrolled when larger than the sheet; Return saves, Esc cancels. The Order list corrects in place (Return) and needs no sheet. *Test:* `CorrectLineZoomTests` (the zoom clamp), the existing `CorrectLineTests`. Built: Correct This Line asks in a sheet with the line's picture above the words, zoomed by the pinch, the buttons and ⌘+ / ⌘- between one and six times (`fichero/fichero/Views/Segments/CorrectThisLine.swift`), mounted by the Reader's lines and the Order list; Tests: `fichero/Tests/Unit/general/Models/OrderListMenuTests.swift::CorrectLineZoomTests`, `fichero/Tests/Unit/general/Views/Reader/CorrectThisLineTests.swift`. Not built: the sheet from the Preview's popover (no mount found there).
- `source.editor.preview-shades-the-order` — **[PARTIAL]** (#6476; owner 2026-11-09: "isn't the preview supposed to show our reading order with subtle variations in colour?". Checked 2026-11-09: it does, by design: `RegionColours.tones` (spec `colour.reading-order-gradient`) draws each region in its hue and its lines from the lightest to full strength (light to dark, owner 2026-11-10) down to 0.7 along the order, the Preview, the Segments list's swatches and the Reader's rules all read it. The gap: it takes an optional `readingOrder` and NO caller passes one (`SegmentDisplay.swift:167`, `ReaderRegionRules.swift:20`, `ReadingOrderList.swift`, `SegmentsPaneView.swift:54` all call `tones(of:)`), so the shade follows the boxes' own `boxIndex` order, not the order the person chose in the picker, and does not change when they pick another or reorder) the shown order's sequence (the Order list's `store.shown` entries, flattened by level) is passed as `readingOrder` to every `tones` call, so choosing a named order or moving a row re-shades the Preview and the lists; with no order chosen it stays as written. *Test:* `RegionColoursTests` (the existing gradient tests, plus a case that a given order changes the strengths), `PreviewShadesTheOrderTests.swift` (the plumbing, to be written). Built: the order a list shows is passed to the Preview's tones and numbers, so another order or a moved row re-shades it (`SegmentStore.showOrder`, `fichero/fichero/Models/SegmentDisplay.swift`); Tests: `fichero/Tests/Unit/general/Models/RegionColoursTests.swift` (the reordered case), `fichero/Tests/Unit/general/Models/PassShownIsPickedTests.swift::theOrderShownReshades`. Not built: the same order in the Segments list's swatches, the Order list's and the Reader's rules (`fichero/fichero/Views/Segments/SegmentsPaneView.swift`, `fichero/fichero/Views/Reader/Knowledge/ReaderRegionRules.swift` still call `tones(of:)` alone), `PreviewShadesTheOrderTests.swift`.
- `source.editor.rotate-a-segment-as-one-action` — **[GAP]** (#6494; owner 2026-11-10: sideways text) Rotate Right, Rotate Left, Rotate 180 and Set Angle… on a selected region or line (Edit › Segments ▸, the context menus, the Preview tool bar) write the anchor's existing `rotation` (degrees clockwise, `SourceAnchor.rotation`, engine `fichero-server/src/fichero_server/models/anchors.py`; the app already decodes it in `SourceAnchorValue` and ignores it) through ONE `segment.update` with `expected_version`, so one audit row and one ⌘Z per action, several selected segments one batch (`segment.update_many`), never a new action. Rotation turns the READING of the box, not its pixels: `rect`/`polygon` do not change. Offered only where it applies (a verb that cannot apply is absent).
- `source.editor.rotated-segment-reads-upright` — **[GAP]** (#6494) a rotated segment is shown the right way up wherever its picture is cut: the Reader's line row, Correct This Line and the compare rows crop the box and turn the crop by `rotation` so the writing is horizontal; the reader model is given the same upright crop (one shared crop function, no second path).
- `source.editor.preview-draws-the-rotated-box` — **[GAP]** (#6494) the Preview draws a rotated segment's box with a small arrow on its top edge showing which way is up; Set Angle shows the angle live while dragging, Escape cancels, release saves.

## Build order

One build order for the whole spec, written 2026-11-30 when the CRUD spec was folded in. Slice 12, the speed trial, is first because "Slice 12: the speed trial, and how it is measured" makes it a hard gate; then the store and the edit path every later step draws through; then slices 13 and 13b; then the stages cut from the CRUD spec's forty steps (written 2026-11-08 for #6413 and #6412, extended to 2026-11-28), engine before app inside each. Every behaviour tagged GAP, PARTIAL, BROKEN or MISSING is in exactly one step, the lines under "Triaged from the backlog" included; a line tagged OK or PROPOSED is in none. `Depends on` names steps of this spec only; a dependency on another spec's step is in the prose line under its stage heading.

A step cut from a CRUD step says "Was CRUD step 1.N" and carries that step's note as written. Inside those notes, and in the behaviours' own text, "Step 1.N" and a bare "1.N" mean the CRUD step; this table says where each is now. A CRUD step of more than five behaviours or of Size L is cut into several steps here, and its note sits under the first. A dependency of a CRUD step that the new order cannot keep as `Depends on` is still named in that step's "Was CRUD step" line.

| CRUD step (2026-11-08) | Now |
|---|---|
| 1.1 — N marquees, one audit row, one undo; Delete deletes the segment (#6412, #6419) | Step 2.5 |
| 1.2 — the gate goes; Edit › Segments ▸ and the same doors on every surface (#6413) | Step 5.1, Step 5.2 |
| 1.3 — Select All Segments, then one Delete, from the Inspector and the Segments pane; the Reader's half follows in 1.9 and 1.10 (#6413) | Step 5.3 |
| 1.4 — New Region, New Line, Edit Shape, and seeing them saved (#6413, #6181, #6183) | Step 5.4 |
| 1.5 — the hierarchy in the Inspector and the Segments pane: up to the page, down to the children, selectable, with the verbs (#6413, #6415) | Step 7.2, Step 3.1, Step 3.2 |
| 1.6 — Split: the tool, the item, the chord; unsplit as its undo (#6413) | Step 5.6 |
| 1.7 — two bars: the Reader bar and the Editing bar; Edit Segments becomes Edit Shape (#6413) | Step 5.7 |
| 1.8 — run the next step on this selection: the item, the chord, the same scope rule (#6413) | Step 5.5 |
| 1.9 — the Reader's line rows and text use the one item table, no second verb set (#6413) | Step 7.5 |
| 1.10 — Select All means the focused pane's things, never the sidebar's; a sidebar selection never spans libraries (#6413) | Step 7.6 |
| 1.11 — labelled shape tools on the Editing bar, and Paint that fits a line or a region to the ink (#6413) | Step 5.8, Step 5.9 |
| 1.12 — regions nest; a drawn segment takes the smallest containing region; re-parent by drag; deleting a parent asks (#6413) | Step 7.3 |
| 1.13 — reading orders say where they came from; the page order is chosen and badged, and feeds the Reader, export and next steps (#6421) | Step 8.1 |
| 1.14 — orders seen on the page three ways, combined, and edited on the overlay (#6421) | Step 8.3, Step 8.4 |
| 1.15 — select takes you there: one reveal from every surface, every pane scrolls its row, Back and Forward on the window's history (#6413) | Step 7.7 |
| 1.16 — Group / Make New From Selection and Ungroup: one audit set of existing actions, undone whole (#6413) | Step 7.4 |
| 1.17 — reading levels: the Levels section, the working text the person can change, levels side by side and switched, the step line (#6429) | Step 11.1, Step 11.2, Step 11.3 |
| 1.18 — the agreement heat map: legend and non-colour cue, one map on the Preview and the Reader, choose a reading from the popover, levels as sides (#6438) | no step of this spec: its six behaviours are `source.disagree.*`, defined in `readings-and-apparatus.md`; its note is kept under the stage on reading levels |
| 1.19 — Mark Unclear, Lost and Supplied on a stretch from the Reader, one existing action with a span, drawn everywhere, ⇧⌘U through the uniqueness test (#6451) | Step 11.4 |
| 1.20 — the shown reading is the counting one and says so: the rule stated from the code, one label and switcher on every line, the live link from the Reader to the source pane (#6451) | Step 11.5, Step 11.6 |
| 1.21 — the pane title says what is showing when there is room; the Content view shows its tie to the lines and a click lights the line (#6458) | Step 12.1, Step 12.2 |
| 1.22 — run a workflow on a piece of content and on the latest, the step reading the chosen content, the page's content listed newest first in the pane (#6460, #6461) | Step 12.3 |
| 1.23 — compare 2 to 4 readings in Reader › Content with the line's picture per row, edit any of them in line through the one editor (#6462) | Step 12.4 |
| 1.24 — parallel text: source levels line by line beside prose translations, each clause aligned to its line range, both sides and the Preview lit together (#6463) | Step 12.6, Step 12.5 |
| 1.25 — the Order list edits like Finder: rename, move, menus, drag, selection that follows (#6476) | Step 8.5, Step 8.6, Step 8.7, Step 3.3, Step 3.7, Step 7.5, Step 5.7, Step 2.6, Step 8.2, Step 4.1, Step 7.7, Step 10.8, Step 13.5, Step 12.7 |
| 1.26 — rotation of sideways text: rotate a region or line as one audited action, read and drawn upright (#6494) | Step 6.4 |
| 1.27 — one segment row in every lens: picture, hierarchy, every reading indented and editable (#6492) | Step 13.2, Step 13.4, Step 11.5 |
| 1.28 — the segment's facts as icons, inherited values saying where they came from (#6482) | Step 13.3 |
| 1.29 — the Segments pane filters: a bar at the bottom, the same rule in every lens (#6476) | Step 13.4 |
| 1.30 — the Inspector's segment pane in groups: picture first, empty groups hidden, one Add menu (#6413) | Step 14.2 |
| 1.31 — the segments stay true: list, Order tab and drawing refresh on the page's event; a drawn region is always made; the drag into a region restored (#6574, #6580, #6577) | Step 2.2, Step 2.3 |
| 1.32 — one order control on every surface, one default, near-duplicates folded, titles with source and date (#6576, #6421) | Step 8.2 |
| 1.33 — the engine lists a page's layouts and readings, newest first, with Latest and best (#6670) | Step 10.2 |
| 1.34 — the read routes answer with the shown reading; an unknown one is refused (#6670) | Step 10.3 |
| 1.35 — set the best reading, and align a page reading onto a layout, each one undoable action (#6670) | Step 10.4 |
| 1.36 — the one shown layout and reading per page per window, read by every surface (#6670) | Step 10.5 |
| 1.37 — Layout ▾ and Reading ▾ in the Source head: sections, order, Latest, the best in bold (#6670, #6741) | Step 10.6 |
| 1.38 — the labels that say what is shown and promoted; Promote…; Align to Layout… (#6670) | Step 10.7 |
| 1.39 — the page text panel; the renditions menu only where there is a choice (#6670, #6741) | Step 10.8 |
| 1.40 — seen in the running app, and the manual's section (#6670) | Step 10.9 |
| 1.42 — manage a page's orders and flows in one sheet (#7109) | Step 8.9, Step 8.10 |

The CRUD spec's order note (the review of 2026-11-08, `agent-work/status/briefs/segment-editor-review-2026-11-08.md`), as written; its step numbers are CRUD steps: 1.1 first; then 1.2 (the gate); then `source/image-preparation.md` Steps 1.4 and 1.5 (one box mapping in one place), which 1.1's marquees, 1.4's new shapes, 1.11's Paint stroke and 1.14's overlays all draw through; then 1.3, 1.5, 1.6. 1.8 rides on `ui/menus-and-commands.md` Step 1.1 (the selection-scoped start). 1.14's Flip is `source/models-chains-and-projects.md` Step 3.1 (`CompareViewModel` has Side by Side, Overlay and Wipe today; Flip is that step's). Engine-first steps run in parallel with the Swift ones: 1.12's kind table, 1.13's words, 1.11's fit. RISKY BLIND IN SWIFT, needing the Air launch check or the owner's eyes before they are called done: 1.7's chrome move, 1.9 and 1.10's ⌫ and ⌘A routing in the Reader, 1.12's drag re-parent, 1.14's draggable overlays, Paint's stroke-to-rendition-frame mapping.

### Stage 1 — The speed trial comes first (slice 12; the hard gate)

"It must stay smooth" and "Slice 12: the speed trial, and how it is measured" make the trial a hard gate before the editor's drawing work; nothing in the drawing stages (3 and 6) is called done on a drawing approach that failed it.

#### Step 1.1 — The trial measures a real run: the worst frame, five runs and their median, the machine named (#4940)
- Behaviours: `source.perf.worst-frame-not-mean`, `source.perf.five-runs-median`, `source.perf.names-its-machine`
- Tests: fichero-server/tests/unit/scripts/test_perf_trial.py
- Size: M

#### Step 1.2 — A throttled run is void, a regression past the baseline fails, memory growth is measured, and the trial may say the target is wrong (#4940)
- Behaviours: `source.perf.void-when-throttled`, `source.perf.baseline-or-fail`, `source.perf.memory-growth`, `source.perf.may-say-the-target-is-wrong`
- Tests: fichero-server/tests/unit/scripts/test_perf_trial.py
- Depends on: 1.1
- Size: M

#### Step 1.3 — Sixty frames a second with twenty thousand shapes; finer levels appear as you zoom in (#4940)
- Behaviours: `source.editor.smooth-when-dense`, `source.editor.level-of-detail`
- Tests: fichero/Tests/Unit/general/Views/Preview/ (to write: SmoothWhenDenseTests)
- Depends on: 1.2
- Size: M

### Stage 2 — The store, the page's change event, and every edit one audited action

Bug fixes and the things later stages draw through come here: the one store and overlay (#4954), the segments staying true on the page's event (CRUD steps 1.31 and 1.1), undo and redo (#4957). CRUD step 1.31 depended on 1.25 only for the drag-into-a-region regression (#6577), which stays with the Order list in Stage 8; the owner asked for these fixes first (2026-11-13).

#### Step 2.1 — Boxes over an image and a PDF page draw from the one store; a change patches only the changed segments and keeps each box's place
- Behaviours: `source.app.overlays-draw-from-the-seam`, `source.editor.one-overlay`, `source.editor.patch-keeps-box-position`
- Tests: fichero-server/tests/unit/api/test_imported_page_draws_its_boxes.py, fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift, fichero/Tests/Unit/general/Models/SegmentDisplayTests.swift
- Size: M

#### Step 2.2 — The list, the Order tab and the drawing refresh on the page's change event, during a run too; a deleted segment leaves the lists
- Behaviours: `source.editor.segments-follow-the-page-change-event`, `source.editor.order-list-follows-segment-edits`, `source.segments-pane.follows-the-working-pass`, `source.segment.live-during-a-run`
- Tests: fichero/Tests/Unit/general/Models/ReadingOrderStoreTests.swift, fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift, fichero-server/tests/unit/api/test_segments_event_per_page_7115.py, fichero/Tests/Unit/general/Models/SegmentStoreTests.swift, fichero-server/tests/unit/api/ (to write: test_a_runs_pass_raises_the_page_event), fichero/Tests/Unit/general/Views/Preview/ (to write: SegmentsFollowThePageTests), fichero/Tests/Unit/general/Views/Preview/ (to write: RegionDrawTests)
- Depends on: 2.1
- Size: M

Was CRUD step 1.31 ("the segments stay true: list, Order tab and drawing refresh on the page's event; a drawn region is always made; the drag into a region restored (#6574, #6580, #6577)", Size M, depended on 1.25). Its note, as written 2026-11-08 or later:

Bug fixes first (owner 2026-11-13): the drag-into-a-region regression (#6577, `source.editor.order-list-drag-reorders-and-reparents`, which stays in Step 1.25) is found by running the existing `OrderListReparentDropTests.swift` against the real drop; then the event refresh, then the draw.

#### Step 2.3 — A drawn region is always made, on a segment pass too
- Behaviours: `source.editor.drawing-a-region-always-makes-it`, `source.editor.add-region-on-segment-pass`
- Tests: fichero/Tests/Unit/general/Views/Preview/PreviewRegionDeleteTests.swift
- Depends on: 2.1
- Size: S

#### Step 2.4 — Every editor edit is one audited action; undo and redo go through the action path
- Behaviours: `source.editor.edits-are-actions`, `source.editor.redo-works`, `source.editor.system-undo`
- Tests: fichero/Tests/Unit/general/Models/SegmentStoreTests.swift, fichero-server/tests/unit/api/test_segment_undo_refuses_after_others_edit.py, fichero-server/tests/unit/api/test_segment_redo_of_delete_translate_simplify.py, fichero-server/tests/unit/api/test_artifact_regions_edit.py, fichero-server/tests/unit/api/test_action_undo.py
- Size: M

#### Step 2.5 — N marquees are one create batch, one audit row, one undo; Delete in the Preview deletes the segment
- Behaviours: `source.editor.n-marquees-one-audit-one-undo`, `source.editor.preview-delete-removes-segment`
- Tests: fichero/Tests/Unit/general/Views/Preview/PreviewRegionDeleteTests.swift, fichero/Tests/Unit/general/Models/BoxKeyIdentityTests.swift, fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, fichero-server/tests/unit/api/ (to write: test_n_marquees_one_audit_row_6412), fichero/Tests/Unit/general/Views/Preview/ (to write: PreviewSegmentCrudTests), fichero-server/tests/unit/api/ (to write: test_preview_delete_deletes_the_segment_6419)
- Depends on: 2.4
- Size: S

Was CRUD step 1.1 ("N marquees, one audit row, one undo; Delete deletes the segment (#6412, #6419)", Size S). Its note, as written 2026-11-08 or later:

The regions route already lands segments (`segment.convert_and_edit`); this step changes the grain: ▶ over N marquees sends ONE create batch through the existing segment path (`segment.create_many`, chosen in words over a list-taking regions route), the batch placing its rows in the as-written order as a single create does, and the Preview re-reads the store once. Red test first: on base, N adds give N audit rows. Unverified and NOT claimed: loss on a page whose shown pass has a result artifact; reproduce on a scratch library before saying so. Delete (#6419, lane-ie): the Preview's ⌫ and Delete on an artifact page go through `SegmentDeleter`, not `deleteRegions`; red test first. The Reader's Lines mode is already right; its other surfaces take the same door in Step 1.9.

- test (to write): `test_preview_delete_deletes_the_segment_6419.py` in fichero-server/tests/unit/api/ (two regions deleted from an artifact page are gone as segments, one audit row, one undo restores both)

- test (to write): `test_n_marquees_one_audit_row_6412.py` in fichero-server/tests/unit/api/ (three regions in one batch: three segment rows, one audit row, one undo removes three; a single region unchanged)

#### Step 2.6 — The same edits over MCP and the command line; Split, Merge and Edit Points each one audited action; the Segments pane defines no action of its own
- Behaviours: `source.editor.agent-parity`, `source.editor.split-and-edit-points-are-audited`, `source.segments-pane.same-actions`
- Tests: fichero-mcp/tests/test_mcp_generated.py, fichero-server/tests/unit/api/test_segment_split_knife.py, fichero-server/tests/unit/api/test_segment_merge_lines.py, fichero-server/tests/unit/api/test_segment_every_tool_saves_and_undoes.py, fichero/Tests/Unit/general/Views/Source/KnifeStrokeTests.swift
- Depends on: 2.4
- Size: M

### Stage 3 — How segments are drawn (slice 13)

#### Step 3.1 — An unselected segment is thin, regions have their own colours, selection is drawn as Preview.app draws it and keeps the region's colour
- Behaviours: `source.editor.thin-by-default`, `source.editor.regions-in-colours`, `source.editor.selection-like-preview`, `source.editor.hover-and-selection-keep-the-region-colour`
- Tests: fichero/Tests/Unit/general/Views/Preview/RegionHueSelectionTests.swift, fichero/Tests/Unit/general/Models/HoverReadoutTests.swift
- Size: M

#### Step 3.2 — The hue is the region's, by a fixed hash of its id; the shade ramps within the region along the order; nothing is random
- Behaviours: `source.editor.colour.region-hue`, `source.editor.colour.reading-order-gradient`, `source.editor.colour.never-random`, `source.editor.colour.regionless-lines-are-one-region`, `source.editor.colour-by-region-shade-within-it`
- Tests: fichero/Tests/Unit/general/Models/RegionColoursTests.swift, fichero/Tests/Unit/general/Models/BoxColourThroughTheStoreTests.swift, fichero/Tests/Unit/general/Models/ReadingOrderStoreTests.swift, fichero/Tests/Unit/general/Models/PassShownIsPickedTests.swift
- Size: M

#### Step 3.3 — The Preview shades along the chosen order, with its switches in the Display menu (the superseded page-wide ramp's line rides here until it is retired)
- Behaviours: `source.editor.preview-shades-the-order`, `source.editor.colour-by-id-shade-by-page-order`, `source.editor.display-menu-has-order-switches`
- Tests: fichero/Tests/Unit/general/Models/RegionColoursTests.swift, fichero/Tests/Unit/general/Models/PassShownIsPickedTests.swift, fichero/Tests/Unit/general/Models/BoxColourThroughTheStoreTests.swift, fichero/Tests/Unit/general/Views/Shell/PreviewChromeShortcutGuardTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: PreviewShadesTheOrderTests)
- Depends on: 3.2
- Size: M

#### Step 3.4 — A child is drawn as its parent's child; the legend, the Segments list and the Reader show the same hierarchy
- Behaviours: `source.editor.hierarchy.children-drawn-as-children`, `source.editor.hierarchy.legend`, `source.editor.hierarchy.segments-list-nests`, `source.editor.hierarchy.reader-shows-regions`, `source.editor.regions-under-lines`
- Tests: fichero/Tests/Unit/general/Models/SegmentHierarchyTests.swift, fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift, fichero/Tests/Unit/general/Models/SegmentsPaneTests.swift, fichero-server/tests/unit/api/test_reader_region_rules.py, fichero/Tests/Unit/general/Models/RegionsUnderLinesTests.swift
- Depends on: 3.2
- Size: M

#### Step 3.5 — Labels and inline text are laid out in the segment's direction and fit its box; hover picks the line
- Behaviours: `source.editor.labels-in-their-direction`, `source.editor.inline-text-in-its-direction`, `source.editor.inline-text-fits-its-box`, `source.editor.hover-picks-the-line`
- Tests: fichero-server/tests/unit/api/test_reader_directions.py, fichero/Tests/Unit/general/Models/SegmentLabelTests.swift, fichero/Tests/Unit/general/Views/Preview/PreviewVerticalPageTests.swift
- Size: M

#### Step 3.6 — The highlight sits on its box, overlays move with the image, and each layer switch hides its own layer
- Behaviours: `source.editor.highlight-on-its-box`, `source.editor.overlay-moves-with-the-image`, `source.editor.two-switches`, `source.editor.switches-hide-their-own-layer`
- Tests: fichero/Tests/Unit/general/Models/RegionSelectionPerPaneTests.swift, fichero/Tests/Unit/general/Views/Preview/DocumentBoxMappingTests.swift, fichero/Tests/Unit/general/Views/Preview/PreviewLayerSwitchesTests.swift, fichero/Tests/Unit/general/Views/Preview/ImageLayerTests.swift, fichero/Tests/Unit/general/Views/Preview/OverlaySwitchesTests.swift
- Size: M

#### Step 3.7 — Every kind of segment has its own icon (#6482)
- Behaviours: `source.editor.kind-has-its-own-icon`
- Tests: fichero/Tests/Unit/general/Models/SegmentKindSymbolTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: SegmentKindIconTests)
- Size: S

### Stage 4 — One selection on every surface

#### Step 4.1 — Selecting a segment in the Source view, the Reader, the Inspector or the Segments pane selects it in the others, with or without a Preview
- Behaviours: `source.editor.selection-shared`, `source.editor.selection-is-shared-without-a-preview`, `source.textedit.one-selection`
- Tests: fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift, fichero/Tests/Unit/general/Models/SegmentSelectionTests.swift, fichero/Tests/Unit/general/Models/LineRevealTests.swift, fichero/Tests/Unit/general/Models/RegionSelectionPerPaneTests.swift, fichero/Tests/Unit/general/Views/Reader/ReaderLinesTests.swift
- Size: M

#### Step 4.2 — The arrow keys move and extend the segment selection from every surface, and start one from nothing
- Behaviours: `source.editor.arrows-move-the-segment-selection`, `source.editor.arrows-step-from-the-inspector`, `source.editor.shift-arrows-extend-in-the-lists`, `source.editor.arrows-start-the-selection-from-nothing`
- Tests: fichero/Tests/Unit/general/Models/SegmentSelectionStepTests.swift, fichero/Tests/Unit/general/Models/SelectionStepsAcrossSurfacesTests.swift, fichero/Tests/UI/general/Reader/ReaderArrowKeysUITests.swift
- Depends on: 4.1
- Size: M

### Stage 5 — CRUD on every surface with no mode gate; the bars and the tools

From CRUD steps 1.2 to 1.4 and 1.6 to 1.11. Cross-spec, from the CRUD spec's order note: `source/image-preparation.md` Steps 1.4 and 1.5 (one box mapping in one place) come before the steps here that draw (new shapes, Paint); "Run the next step on this selection" rides on `ui/menus-and-commands.md` Step 1.1 (the selection-scoped start).

#### Step 5.1 — The gate goes: the segment verbs act on a selection with no mode first; right-click selects first, double-click edits (#6413)
- Behaviours: `source.editor.no-mode-gate-selection-is-the-edit-state`, `source.editor.verbs-need-no-mode-built`, `source.editor.right-click-selects-first-double-click-edits`
- Tests: fichero/Tests/Unit/general/Views/Preview/SegmentVerbsNeedNoModeTests.swift, fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, fichero/Tests/Unit/general/Views/Preview/SegmentEditingModeTests.swift, fichero/Tests/Unit/general/App/PageMenuTests.swift, fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: SegmentDoorsAgreeTests), fichero/Tests/Unit/general/Views/Preview/ (to write: PDFSegmentDoorsTests)
- Size: M

Was CRUD step 1.2 ("the gate goes; Edit › Segments ▸ and the same doors on every surface (#6413)", Size M, depended on 1.1). Its note, as written 2026-11-08 or later:

Swift only. Order: the guards at the sites named on the bullet go (the Fable review counts eleven `isEditingSegments` reads in `ZoomableImagePreviewMac+Regions.swift` alone; every one), the menu's reason loses its mode clause; nudge after the gate is tested; Edit Segments becomes the Edit Shape tool-bar state; right-click selects first and double-click opens the edit, the popover becoming the edit's text field; `SegmentMenuContent` moves under Edit › Segments ▸ and is rendered by the four context menus with the table's icons and the proposed shortcuts, the uniqueness test run before any chord is kept.

- test (to write): `SegmentVerbsNeedNoModeTests.swift` in fichero/Tests/Unit/general/App/ (enabled state and reason from the selection count alone; Edit Shape is a tool, not a precondition)
- test (to write): `SegmentDoorsAgreeTests.swift` in fichero/Tests/Unit/general/App/ (one item table rendered by the submenu and every context menu; icons and shortcuts equal; no chord repeats another in the app)
- test (to write): `PDFSegmentDoorsTests.swift` in fichero/Tests/Unit/general/Views/Preview/ (the PDF page renders the same table on a box; New Region, Split, Join and Delete reach the same calls; nudge works with no gate)

#### Step 5.2 — Edit › Segments ▸ and the same doors on every surface: every operation one action, a menu item and a key
- Behaviours: `source.editor.edit-segments-submenu-and-doors`, `source.editor.segments-submenu-in-edit`, `source.editor.crud-one-action-each-every-door`, `source.editor.delete-segment-on-the-standard-chord`, `source.editor.keyboard-complete`
- Tests: fichero/Tests/Unit/general/App/PageMenuTests.swift, fichero/Tests/Unit/general/App/SegmentEditMenuTests.swift, fichero/Tests/Unit/general/Views/Preview/SegmentVerbsNeedNoModeTests.swift, fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, fichero/Tests/Unit/general/Views/Preview/SegmentVerbMenuTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: SegmentDoorsAgreeTests)
- Depends on: 5.1
- Size: M

#### Step 5.3 — Select All Segments, then one Delete, from the Inspector and the Segments pane (#6413)
- Behaviours: `source.editor.select-all-then-one-delete`
- Tests: fichero/Tests/Unit/general/Models/RegionSelectionSelectAllTests.swift, fichero/Tests/Unit/general/App/SegmentEditMenuTests.swift, fichero/Tests/Unit/general/Models/SegmentDeleterTests.swift, fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: SelectAllThenDeleteTests)
- Depends on: 5.2
- Size: S

Was CRUD step 1.3 ("Select All Segments, then one Delete, from the Inspector and the Segments pane; the Reader's half follows in 1.9 and 1.10 (#6413)", Size S, depended on 1.2). Its note, as written 2026-11-08 or later:

Swift only: Select All Segments over the shared `RegionSelection` from the Inspector and the Segments pane here; the Reader's half (⌘A selecting lines, ⌫ routing) lands with Steps 1.9 and 1.10, not with this step alone; Delete through `SegmentDeleter` as today, with the count on the item.

- test (to write): `SelectAllThenDeleteTests.swift` in fichero/Tests/Unit/general/Models/ (all the page's segments selected from the Inspector; one delete plan with every id; one audit id; the refusal in words)

#### Step 5.4 — New Region, New Line, Edit Shape, and seeing them saved
- Behaviours: `source.editor.add-region-and-line-from-anywhere`, `source.editor.preview-crud`, `source.editor.make-new-in-the-preview`
- Tests: fichero/Tests/Unit/general/Views/Preview/PreviewMakeNewSegmentTests.swift, fichero-server/tests/unit/api/test_preview_added_segments_persist_6412.py, fichero/Tests/Unit/general/Views/Preview/DrawTargetTests.swift, fichero/Tests/Unit/general/Views/Preview/PreviewRegionDeleteTests.swift, fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: PreviewSegmentCrudTests)
- Depends on: 5.2, 2.5
- Size: M

Was CRUD step 1.4 ("New Region, New Line, Edit Shape, and seeing them saved (#6413, #6181, #6183)", Size M, depended on 1.1, 1.2). Its note, as written 2026-11-08 or later:

Also needs `source/image-preparation.md` Step 1.5 (the one mapping) for a shape drawn on a rendition. Swift on the engine's existing actions: New Region and New Line as items and from the Inspector, the drawn shape through the same create, the handles under Edit Shape, the saved state read from the store.

- test (to write): `PreviewMakeNewSegmentTests.swift` and `PreviewSegmentCrudTests.swift` in fichero/Tests/Unit/general/Views/Source/ (the create call built from a menu press and from a drawn shape; the new segment selected; the store re-read; one undo)

#### Step 5.5 — Run the next step on this selection: the item, the chord, the same scope rule (#6413)
- Behaviours: `source.editor.run-the-next-step-on-this-selection`
- Tests: fichero/Tests/Unit/general/App/PageMenuTests.swift, fichero/Tests/Unit/general/App/RunStepOnSegmentsTests.swift, fichero/Tests/Unit/general/App/MenuTerminologyBoundaryTests.swift, fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: RunNextStepItemTests)
- Depends on: 5.2
- Size: M

Was CRUD step 1.8 ("run the next step on this selection: the item, the chord, the same scope rule (#6413)", Size M, depended on 1.2). Its note, as written 2026-11-08 or later:

Depends across specs on `ui/menus-and-commands.md` Step 1.1 (the selection-scoped start, #6411), which lands first: the step name from the page's steps-done, the label from kind and count, Run Again ▸ from `redo_steps`, the item in Edit › Segments ▸, Project › Read › Reading ▸ and the context menus, ⌥⌘⏎ through the uniqueness test. Engine: the selection-scoped start takes the step to run, as the folder's redo already does.

- test (to write): `RunNextStepItemTests.swift` in fichero/Tests/Unit/general/App/ (the next step from steps-done; the label per kind and count; the three disabled reasons; the scope and step passed to the start)

#### Step 5.6 — Split has a door: the tool, the item, the chord, unsplit as its undo (#6413)
- Behaviours: `source.editor.split-has-a-door`
- Tests: fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, fichero/Tests/Unit/general/Views/Source/KnifeStrokeTests.swift, fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: SplitDoorTests)
- Depends on: 5.2
- Size: M

Was CRUD step 1.6 ("Split: the tool, the item, the chord; unsplit as its undo (#6413)", Size S, depended on 1.2). Its note, as written 2026-11-08 or later:

Engine none (`segment.split`, `segment.unsplit` exist). Swift: the Split tool on the Editing bar cutting at the click, Split… in the item table with `scissors`, ⌥⌘S run through the uniqueness test before it is kept.

- test (to write): `SplitDoorTests.swift` in fichero/Tests/Unit/general/Views/Source/ (the cut point to the split params for a line and a region; the item in the submenu and the four context menus; the chord unique)

#### Step 5.7 — Two bars, the Reader bar and the Editing bar; the Preview's three modes and the tool row that follows the mode
- Behaviours: `source.editor.two-bars-reader-and-editing`, `source.editor.preview-has-three-modes`, `source.editor.toolbar-follows-the-mode`
- Tests: fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, fichero/Tests/Unit/general/Models/PreviewWorkModeToolsTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: TwoBarsTests), fichero/Tests/Unit/general/Views/Preview/ (to write: PreviewModeTests), fichero/Tests/Unit/general/Views/Preview/ (to write: PreviewModeToolsTests)
- Depends on: 5.2, 5.6
- Size: M

Was CRUD step 1.7 ("two bars: the Reader bar and the Editing bar; Edit Segments becomes Edit Shape (#6413)", Size M, depended on 1.2, 1.6). Its note, as written 2026-11-08 or later:

Swift only, moving the existing controls: the head controls and the Reader toolbar's navigation, zoom and Display menu become the Reader bar; the image tools, Edit Shape with its kind, Split and the markup row become the Editing bar with its show rule; the two Edit Segments toggles go.

- test (to write): `TwoBarsTests.swift` in fichero/Tests/Unit/general/Views/Shell/ (every control's bar as a table; the Editing bar's show rule; no Edit Segments control; the accessibility names)

#### Step 5.8 — Labelled shape tools on the Editing bar (#6413)
- Behaviours: `source.editor.labelled-shape-tools`
- Tests: fichero/Tests/Unit/general/Models/ShapeDrawingEscapeTests.swift, fichero/Tests/Unit/general/Views/Preview/SegmentToolChoiceTests.swift, fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: LabelledShapeToolsTests), fichero-server/tests/unit/api/ (to write: test_paint_fits_a_shape), fichero/Tests/Unit/general/Views/Preview/ (to write: PaintToolTests)
- Depends on: 5.4, 5.7
- Size: S

Was CRUD step 1.11 ("labelled shape tools on the Editing bar, and Paint that fits a line or a region to the ink (#6413)", Size M, depended on 1.4, 1.7). Its note, as written 2026-11-08 or later:

The design look is section 7 of `agent-work/status/briefs/segment-editor-review-2026-11-08.md`; the owner reads it before this step is approved. Also needs `source/image-preparation.md` Step 1.5: a stroke painted on a rendition is mapped to the photograph's frame before the fit. Engine first: the fit as the pure runner function of the `refine-shapes` job kind, red then green on synthetic ink, then the `stroke` anchor kind on `segment.create` resolved by it at create time (no new field, no new route). Swift: the labelled tools replace the kind menu on the Editing bar, keys and cursor, the remembered tool; the Paint stroke, its width, the create call, the handles after.

- test (to write): `test_paint_fits_a_shape.py` in fichero-server/tests/unit/recipes/ (the five synthetic cases through the `refine-shapes` runner function; a `segment.create` with a `stroke` anchor stores the fitted outline and baseline as one audited row)
- test (to write): `LabelledShapeToolsTests.swift` and `PaintToolTests.swift` in fichero/Tests/Unit/general/Views/Preview/ (the tool table and keys; the remembered kind; the stroke's call and width keys; handles shown after a fit)

#### Step 5.9 — Paint fits a line or a region to the ink under the stroke (the engine's fit first, then the brush) (#6413)
- Behaviours: `source.editor.paint-fits-a-shape`
- Tests: fichero-server/tests/unit/api/test_segment_create_from_brush.py, fichero/Tests/Unit/general/Views/Source/PaintbrushToolTests.swift, fichero-server/tests/unit/api/ (to write: test_paint_fits_a_shape), fichero/Tests/Unit/general/Views/Preview/ (to write: PaintToolTests)
- Depends on: 5.8
- Size: M

#### Step 5.10 — Cut into Words or Characters and Rename in place, compiled and run in the app (#7111)
- Behaviours: `source.editor.cut-into-words-or-characters`, `source.editor.rename-in-place`
- Tests: fichero-server/tests/unit/api/test_segment_cut_into.py, fichero-server/tests/unit/api/test_segment_rename.py, fichero/Tests/Unit/general/Views/Segments/SegmentCutterTests.swift, fichero/Tests/Unit/general/Models/OrderRenameTests.swift
- Depends on: 5.4
- Size: M

#### Step 5.11 — Duplicate, Copy, Cut and Paste segments from every focus and the context menu (#7111)
- Behaviours: `source.editor.duplicate`, `source.editor.copy-cut-paste-segments`
- Tests: fichero-server/tests/unit/api/test_segment_copy.py, fichero/Tests/Unit/general/Views/Segments/SegmentClipboardTests.swift
- Depends on: 5.4
- Size: M

### Stage 6 — Shapes and attributes (slice 13b)

#### Step 6.1 — Box, polygon, point, line and baseline are drawn; points dragged, added and removed; several selected boxes move together
- Behaviours: `source.editor.draw-shapes`, `source.editor.reshape`, `source.editor.multi-selection-moves-together`, `source.editor.shapes-in-source-view`
- Tests: fichero-server/tests/unit/api/test_imported_page_draws_its_boxes.py, fichero/Tests/Unit/general/Views/Preview/DrawTargetTests.swift, fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift, fichero/Tests/Unit/general/Models/ShapeDrawingEscapeTests.swift, fichero-server/tests/unit/api/test_segment_undo_twice.py
- Size: M

#### Step 6.2 — Join in one press; lines grouped into a region and ungrouped
- Behaviours: `source.editor.join-group`, `source.editor.join-is-easy`
- Tests: fichero/Tests/Unit/general/Views/Preview/SegmentGroupLinesTests.swift, fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, fichero/Tests/Unit/general/Views/Source/SegmentJoinTests.swift
- Size: S

#### Step 6.3 — Set the selection's kind, direction, language and script, hand and campaign (#4941)
- Behaviours: `source.editor.set-kind`, `source.editor.set-direction`, `source.editor.set-language-script`, `source.editor.set-hand-campaign`
- Tests: fichero-server/tests/unit/api/test_segment_update_many.py, fichero/Tests/Unit/general/Models/SegmentEditTests.swift, fichero/Tests/Unit/general/Models/SegmentEditCommandTests.swift, fichero/Tests/Unit/general/Models/HandAssignmentTests.swift
- Size: M

#### Step 6.4 — Sideways text: a segment's text orientation, rotating it as one action, read and drawn upright
- Behaviours: `source.segment.text-orientation`, `source.editor.rotate-a-segment-as-one-action`, `source.editor.rotated-segment-reads-upright`, `source.editor.preview-draws-the-rotated-box`
- Tests: fichero-server/tests/unit/api/test_segment_orientation_7108.py, fichero-server/tests/unit/formats/test_orientation_formats_7108.py, fichero-server/tests/unit/llm/test_upright_crops_7108.py, fichero/Tests/Unit/general/Views/SegmentOrientationFormTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: SegmentRotationTests), fichero/Tests/Unit/general/Views/Preview/ (to write: UprightCropTests), fichero-server/tests/unit/api/ (to write: test_segment_rotation_6494)
- Depends on: 5.1
- Size: M

Was CRUD step 1.26 ("rotation of sideways text: rotate a region or line as one audited action, read and drawn upright (#6494)", Size M, depended on 1.2, 1.9). Its note, as written 2026-11-08 or later:

Engine first: confirm `segment.update` / `update_many` accept an anchor whose only change is `rotation` (normalised to 0 ≤ r < 360), one audit row, undo by `restore_version`; one red test. App: `SegmentRotation` (pure: right/left/180/set, normalise), the four items in the one `SegmentVerbMenu`, then the shared upright crop used by `ReaderLinesView`, `CorrectLine` and the compare rows, last the Preview box and arrow. Each its own commit. Test list for the owner after each commit: (1) rotate a line right, one ⌘Z undoes it; (2) three lines selected, one rotate, one ⌘Z; (3) the Reader row shows the writing upright; (4) the Preview box shows the up arrow.

#### Step 6.5 — The engine proposes a shape on a click; control points; a typed link by drag; a match across passes (#4941)
- Behaviours: `source.editor.propose-shape`, `source.editor.control-points`, `source.editor.draw-link`, `source.editor.match-across-passes`
- Tests: fichero-server/tests/unit/api/test_a_control_point_has_a_place_on_the_earth.py, fichero-server/tests/unit/api/test_one_control_point_is_corrected_alone.py, fichero/Tests/Unit/general/Models/InspectorLinksTests.swift, fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift, fichero-server/tests/unit/api/test_a_pages_matches_can_be_listed.py
- Size: M

### Stage 7 — The hierarchy: listed once, selectable, nested, grouped; then what waits on it

From CRUD steps 1.5, 1.12 and 1.16, then 1.9, 1.10 and 1.15, which name the hierarchy step as a dependency (the Reader's region header row, the one reveal).

#### Step 7.1 — Each segment is listed once; a seeded order nests lines under their regions
- Behaviours: `source.editor.inspector-lists-each-segment-once`, `source.editor.seeded-order-nests-lines-under-regions`
- Tests: fichero/Tests/Unit/general/Models/ReadingOrderStoreTests.swift, fichero/Tests/Unit/general/Models/SegmentHierarchyTests.swift, fichero-server/tests/unit/api/test_reading_orders.py, fichero-server/tests/unit/workflows/test_a_converted_pass_nests_lines_under_regions_6425.py, fichero/Tests/Unit/general/Views/Preview/ (to write: InspectorHierarchyTests)
- Size: S

#### Step 7.2 — The hierarchy in the Inspector and the Segments pane: up to the page, down to the children, selectable, with the verbs (#6413)
- Behaviours: `source.editor.hierarchy-selectable-with-verbs`
- Tests: fichero/Tests/Unit/general/Models/InspectorPathTests.swift, fichero/Tests/Unit/general/Models/SegmentsFilterTests.swift, fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, fichero/Tests/Unit/general/Models/ReadingOrderStoreTests.swift, fichero/Tests/Unit/general/Models/RegionColoursTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: InspectorHierarchyTests)
- Depends on: 7.1, 5.2
- Size: M

Was CRUD step 1.5 ("the hierarchy in the Inspector and the Segments pane: up to the page, down to the children, selectable, with the verbs (#6413, #6415)", Size M, depended on 1.2). Its note, as written 2026-11-08 or later:

Swift on the Segments store: the "Where it sits" section from `InspectorPath` and the children list, rows selectable into the shared selection, the item table on each row; Up in the Segments pane. First, the small fix (lane-ie): the second `ReadingOrderList` under the hierarchy and the Order mode's duplicate nesting go, the reorder verbs move onto the tree's rows, each segment listed once; reproduce in the app which of the two sources the owner saw before removing both. With #6419 (lane-ie): `RegionColours.tones` hashes the hue by the region's id and kind and ramps the shade within each region along the page order; the legend's words. The page row's Ignore is `models-chains-and-projects.md` Step 3.5's verb.

- test (to write): `InspectorHierarchyTests.swift` in fichero/Tests/Unit/general/Views/Inspector/ (the rows for a word, a line, a region and the page; a click's selection; the parent's children lit; the item table present on every row)

#### Step 7.3 — Regions nest; a drawn segment takes the smallest containing region; re-parent by drag; deleting a parent asks (#6413)
- Behaviours: `source.editor.regions-nest`, `source.editor.deleting-a-parent-asks`
- Tests: fichero-server/tests/unit/api/test_segment_reparent.py, fichero-server/tests/unit/api/test_segment_group_lines.py, fichero/Tests/Unit/general/Models/OrderListReparentDropTests.swift, fichero/Tests/Unit/general/Models/InspectorPathTests.swift, fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, fichero-server/tests/unit/api/ (to write: test_regions_nest_6413), fichero/Tests/Unit/general/Views/Preview/ (to write: HierarchyDragTests), fichero-server/tests/unit/api/ (to write: test_deleting_a_parent_asks_6413)
- Depends on: 7.2
- Size: M

Was CRUD step 1.12 ("regions nest; a drawn segment takes the smallest containing region; re-parent by drag; deleting a parent asks (#6413)", Size M, depended on 1.5). Its note, as written 2026-11-08 or later:

Engine first: the parent-kind table and the cycle check on `segment.update`, the smallest-containing-region default on create, the two delete ways as one audited batch each. Swift: the drag in Step 1.5's hierarchy, the parent set on a drawn or painted shape, the delete question. The hierarchy up to the page and down to the children is Step 1.5.

- test (to write): `test_regions_nest_6413.py` and `test_deleting_a_parent_asks_6413.py` in fichero-server/tests/unit/api/ (the kind table; the cycle refusal; the containing-region default; delete with children and lift as one undo each)
- test (to write): `HierarchyDragTests.swift` and `DeleteParentChoiceTests.swift` in fichero/Tests/Unit/general/Views/Inspector/ (the drag's update call and refusals on the row; the question's three ways and when it is not asked)

#### Step 7.4 — Group / Make New From Selection and Ungroup: one audit set of existing actions, undone whole (#6413)
- Behaviours: `source.editor.group-makes-a-parent-from-the-selection`
- Tests: fichero-server/tests/unit/api/test_segment_group_lines.py, fichero/Tests/Unit/general/Views/Preview/SegmentGroupLinesTests.swift, fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, fichero-server/tests/unit/api/ (to write: test_group_is_one_audit_set_6413), fichero/Tests/Unit/general/Views/Preview/ (to write: GroupUngroupTests)
- Depends on: 7.3
- Size: M

Was CRUD step 1.16 ("Group / Make New From Selection and Ungroup: one audit set of existing actions, undone whole (#6413)", Size M, depended on 1.12). Its note, as written 2026-11-08 or later:

Engine: `segment.update_many` takes `parent_segment_id` with the kind and cycle checks of Step 1.12 (no new action); the set undo already exists. Swift: the two items in the one table with icons and proposed chords, the two calls held as one ⌘Z step through the set undo, the hull from the selection's shapes.

- test (to write): `test_group_is_one_audit_set_6413.py` in fichero-server/tests/unit/api/ (create + update_many undone whole; update_many's parent checks; Ungroup's lift + delete)
- test (to write): `GroupUngroupTests.swift` in fichero/Tests/Unit/general/Views/Inspector/ (the enabled rule; the calls; the set as one undo step)

#### Step 7.5 — The same segment verbs on every surface from one table; the Reader's line rows and text use it, no second verb set
- Behaviours: `source.editor.reader-uses-the-one-item-table`, `source.editor.segment-verbs-are-the-same-everywhere`
- Tests: fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, fichero/Tests/Unit/general/Views/Preview/SegmentVerbMenuTests.swift, fichero/Tests/Unit/general/App/PageMenuTests.swift, fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: ReaderUsesTheOneItemTableTests), fichero/Tests/Unit/general/Views/Preview/ (to write: SegmentVerbsTableTests)
- Depends on: 5.2, 5.6, 7.2
- Size: M

Was CRUD step 1.9 ("the Reader's line rows and text use the one item table, no second verb set (#6413)", Size M, depended on 1.2, 1.5, 1.6). Its note, as written 2026-11-08 or later:

Swift only, on the one table of Step 1.2: `ReaderLineRow`'s context menu and the focused Reader selection render `SegmentMenuContent`, with Correct This Line… and Create Named Order as its last rows; `LineVerbsTarget` adapts the Reader's selection (rows, a region header, the lines a text run touches) onto the table's target; New Line, Join, Split, Edit Shape and the hierarchy header as the bullet says; ⌫ routing kept. Nothing new in the engine.

- test (to write): `ReaderUsesTheOneItemTableTests.swift` in fichero/Tests/Unit/general/Views/Reader/ (the item list on a row equals the table plus two; a text run maps to its lines; the header row's target is the region; ⌫ routes to rows only with no focused field)

#### Step 7.6 — Select All means the focused pane's things, never the sidebar's; a sidebar selection never spans libraries (#6413)
- Behaviours: `ui.select-all.focused-pane-and-its-meaning`, `sidebar.selection-never-spans-libraries`
- Tests: fichero/Tests/Unit/general/App/SelectAllRoutingPolicyTests.swift, fichero/Tests/Unit/general/App/MenuShortcutBoundaryTests.swift, fichero/Tests/Unit/general/Views/Library/SelectAllVisibleSurfaceTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: SidebarSelectionOneLibraryTests)
- Depends on: 7.5
- Size: S

Was CRUD step 1.10 ("Select All means the focused pane's things, never the sidebar's; a sidebar selection never spans libraries (#6413)", Size S, depended on 1.9). Its note, as written 2026-11-08 or later:

Swift only: the per-pane meaning as a table on `SelectAllRoutingPolicy`, the Reader's route onto the shared selection, the sidebar's refusal kept and tested again; the one-library rule on the sidebar's selection set over `CrossLibraryRoute`.

- test (to write): `SidebarSelectionOneLibraryTests.swift` in fichero/Tests/Unit/general/Views/Sidebar/ (⌘-click into another library replaces; a range stops at the library; the sidebar refuses ⌘A with and without a rename field)

#### Step 7.7 — Select takes you there: one reveal from every surface, every pane scrolls its row, Back and Forward; the top path names the selection
- Behaviours: `source.editor.select-takes-you-there-and-back`, `source.editor.top-path-names-the-selection`
- Tests: fichero/Tests/Unit/general/Models/ContentViewRestoredSelectionTests.swift, fichero/Tests/Unit/general/Models/SegmentCrumbsTests.swift, fichero/Tests/Unit/general/Models/RegionSelectionTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: RevealAndBackTests)
- Depends on: 4.1, 7.2, 7.5
- Size: M

Was CRUD step 1.15 ("select takes you there: one reveal from every surface, every pane scrolls its row, Back and Forward on the window's history (#6413)", Size S, depended on 1.5, 1.9). Its note, as written 2026-11-08 or later:

Swift only: the Segments pane's and the Inspector rows' single click call `WindowState.revealSegments`; each pane scrolls its row on `revealCount`; a reveal pushes an entry on the window's existing navigation history with the view state and selection before it; Back and Forward are the existing items. No new engine call.

- test (to write): `RevealAndBackTests.swift` in fichero/Tests/Unit/general/Models/ (the one reveal from each surface; the scroll per pane; the history entry; Back and Forward restore state and selection)

### Stage 8 — Reading orders and the Order list

From CRUD steps 1.13, 1.14, 1.25, 1.32 and 1.42. Cross-spec, from the CRUD spec's order note: the Flip way of seeing an order is `source/models-chains-and-projects.md` Step 3.1.

#### Step 8.1 — Reading orders say where they came from; the page order is chosen and badged; a secondary order can be deleted (#6421)
- Behaviours: `source.editor.orders.say-where-they-came-from`, `source.editor.orders.the-page-order-is-chosen-and-badged`, `source.editor.orders.a-secondary-order-can-be-deleted`
- Tests: fichero/Tests/Unit/general/Models/ReadingOrderPassSectionsTests.swift, fichero-server/tests/unit/api/test_reading_orders.py, fichero/Tests/Unit/general/Models/ReadingOrderStoreTests.swift, fichero-server/tests/unit/api/ (to write: test_orders_say_where_from_6421), fichero-server/tests/unit/api/ (to write: test_page_order_feeds_reader_export_next_steps_6421)
- Depends on: 5.2
- Size: M

Was CRUD step 1.13 ("reading orders say where they came from; the page order is chosen and badged, and feeds the Reader, export and next steps (#6421)", Size M, depended on 1.2). Its note, as written 2026-11-08 or later:

For lane-onboard after #5727. Engine first: the words on `ReadingOrderRead` from its pass's step, model and run; the page-order field and its choice as one audited action (the working pass's as-written by default); the rule that Reader, export, neighbours and next steps read the page order, checked against `page_export.py`, `segment_readings.py`, `compare_readings.py` and the recipe runner. Swift: the words and the badges on the picker and the list head; Delete Order on the picker, the row and its context menu with the sentence. Engine: the two refusals on `reading_order.delete`. No new route.

- test (to write): `test_orders_say_where_from_6421.py` and `test_page_order_feeds_reader_export_next_steps_6421.py` in fichero-server/tests/unit/api/ (the words per provenance; the choice as one undo; every reader of the order reads the page order)

#### Step 8.2 — One order control on every surface, one default, near-duplicates folded; the order's name a plain heading; the empty state fills the pane
- Behaviours: `source.editor.orders.one-control-on-every-surface`, `source.editor.orders.one-default-not-near-duplicates`, `source.editor.layout-order-is-plainly-labelled`, `source.editor.empty-order-fills-the-pane`
- Tests: fichero-server/tests/unit/api/ (to write: test_orders_same_as), fichero/Tests/Unit/general/Views/Preview/ (to write: ReadingOrderHeadingTests), fichero/Tests/Unit/general/Views/Preview/ (to write: OrderControlEverywhereTests)
- Depends on: 8.1, 2.2
- Size: M

Was CRUD step 1.32 ("one order control on every surface, one default, near-duplicates folded, titles with source and date (#6576, #6421)", Size M, depended on 1.13, 1.31). Its note, as written 2026-11-08 or later:

Engine first (`same_as` on the list answer; the title with source and date on `ReadingOrderRead`), then the picker on the Source bar, the Segments head and the Reader's bar. The combine of two or more orders, named and chosen, is Step 1.14 as re-scoped 2026-11-13; `ui/panes-workspaces.md`'s build order (Stage 3) orders it after this step.

#### Step 8.3 — Orders seen on the page three ways (#6421)
- Behaviours: `source.editor.orders.seen-on-the-page-three-ways`
- Tests: fichero/Tests/Unit/general/Models/CompareViewTests.swift, fichero/Tests/Unit/general/Models/RegionColoursTests.swift, fichero-server/tests/unit/api/test_reading_orders.py, fichero/Tests/Unit/general/Views/Preview/ (to write: OrdersSeenOnThePageTests), fichero-server/tests/unit/api/ (to write: test_combine_orders_6421), fichero/Tests/Unit/general/Views/Preview/ (to write: OrderOverlayEditTests)
- Depends on: 8.1, 7.2
- Size: M

Was CRUD step 1.14 ("orders seen on the page three ways, combined, and edited on the overlay (#6421)", Size M, depended on 1.5, 1.13). Its note, as written 2026-11-08 or later:

Also needs `source/models-chains-and-projects.md` Step 3.1 (the Flip mode) and `source/image-preparation.md` Step 1.5 (the mapped boxes). Engine: Combine Orders as one `reading_order.create` with its entries by the interleave or take-then rule. Swift: the numbered overlay on the mapped boxes (`prep.preview-draws-segments-on-the-selected-rendition`), the two-sided Compare component with orders as its sides in Side by Side, Overlay, Wipe and Flip, the overlay edits through the existing `reading_order.place` and `.renumber` and the one item table's segment verbs.

- test (to write): `test_combine_orders_6421.py` in fichero-server/tests/unit/api/ (interleave and take-then; sources untouched; one undo)
- test (to write): `OrdersSeenOnThePageTests.swift` and `OrderOverlayEditTests.swift` in fichero/Tests/Unit/general/Views/Preview/ (the numbered overlay; the three modes and the flip with two orders; a dragged number's place call; a renumber)

#### Step 8.4 — Orders combined and edited on the page; a flow made and followed across pages; reordering by clicking segments in turn
- Behaviours: `source.editor.orders.combined-and-edited-on-the-page`, `source.editor.orders.a-flow-is-made-and-followed-across-pages`, `source.editor.reorder`
- Tests: fichero/Tests/Unit/general/Views/Source/OrderToolTests.swift, fichero-server/tests/unit/api/test_reading_order_renumber_by_clicks.py, fichero-server/tests/unit/api/test_flows_that_could_continue_onto_a_page.py, fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift, fichero/Tests/Unit/general/Models/ReadingOrderMoveTests.swift, fichero-server/tests/unit/api/ (to write: test_combine_orders_6421), fichero/Tests/Unit/general/Views/Preview/ (to write: OrderOverlayEditTests), fichero/Tests/Unit/general/Views/Preview/ (to write: ReadingOrderFlowTests)
- Depends on: 8.3
- Size: M

#### Step 8.5 — The Order list edits like Finder: rename, a selection that shows everywhere, one number per region (#6476)
- Behaviours: `source.editor.order-list-edits-like-finder`, `source.editor.order-list-selection-shows-everywhere`, `source.editor.a-region-has-one-number-everywhere`
- Tests: fichero/Tests/Unit/general/Models/OrderRenameTests.swift, fichero/Tests/Unit/general/Models/SegmentDragRowTests.swift, fichero/Tests/Unit/general/Models/ListPicksReachTheSelectionTests.swift, fichero/Tests/Unit/general/Models/SegmentsFilterTests.swift, fichero/Tests/Unit/general/Models/ReadingOrderMoveTests.swift, fichero-server/tests/unit/api/ (to write: test_segment_name_6476), fichero/Tests/Unit/general/Views/Preview/ (to write: OrderListSelectionTests), fichero/Tests/Unit/general/Views/Preview/ (to write: OrderListMoveKeysTests)
- Depends on: 7.2, 7.5, 7.7
- Size: M

Was CRUD step 1.25 ("the Order list edits like Finder: rename, move, menus, drag, selection that follows (#6476)", Size L, depended on 1.5, 1.9, 1.15). Its note, as written 2026-11-08 or later:

Owner 2026-11-09, in order, each its own commit and test: (a) Return renames, double-click reveals, a click selects only (line text through `CorrectLine`; the region name needs the engine's optional segment name, one red test first); (b) ⌘↑/⌘↓ move; (c) the context menu from the one item table, then the menu-bar commands; (d) selection both ways with the Segments list and the Preview; (e) drag out and drag onto a workflow; (f) check the Preview's order shading. Pure functions (the edit state, the move target, the payload) carry the tests; what only the window can show is marked "not run" for the owner's check in Xcode.

#### Step 8.6 — The Order list moves rows: ⌘ arrows, Tab and Shift-Tab, drag to reorder and re-parent, in the Segments pane too
- Behaviours: `source.editor.order-list-moves-with-command-arrows`, `source.editor.order-list-indents-with-tab`, `source.editor.order-list-drag-reorders-and-reparents`, `source.segments-pane.reorders`
- Tests: fichero/Tests/Unit/general/Models/OrderListIndentTests.swift, fichero/Tests/Unit/general/Models/OrderListReparentDropTests.swift, fichero/Tests/Unit/general/Views/ReadingOrderListKeysTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: OrderListMoveKeysTests)
- Depends on: 8.5
- Size: M

#### Step 8.7 — The Order list's row menu is the one item table; rows drag out and into a workflow (#6476)
- Behaviours: `source.editor.order-list-context-menu-and-menu-commands`, `source.editor.order-list-drags-out-and-into-a-workflow`
- Tests: fichero/Tests/Unit/general/Models/OrderListMenuTests.swift, fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, fichero/Tests/Unit/general/Models/SegmentDragRowTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: OrderListDragTests)
- Depends on: 8.5
- Size: M

#### Step 8.8 — The outline reorders the Mac way: an insertion line, a lit region row, one `reading_order.move` (#7111)
- Behaviours: `source.editor.outline-reorders-the-mac-way`
- Tests: fichero/Tests/Unit/general/Models/OrderListReparentDropTests.swift (extended)
- Depends on: 8.6
- Size: M

#### Step 8.9 — The engine renames, duplicates, sets the default, reorders and refuses a delete; it lists, changes and ends a page's flow continuations (#7109)
- Behaviours: `source.editor.orders.rename-duplicate-default-reorder-are-audited`, `source.editor.orders.flows-listed-changed-and-removed`
- Tests: fichero-server/tests/unit/api/test_reading_order_manage_7109.py, fichero-server/tests/unit/api/test_flow_continuations_7109.py
- Depends on: 8.1, 8.2
- Size: M

#### Step 8.10 — The Manage Orders… sheet, the Outline's read-only rows and the Artifacts tab's groups (#7109)
- Behaviours: `source.editor.orders.managed-in-one-sheet`, `source.editor.orders.outline-lists-orders-and-flows-read-only`, `inspector.artifacts-grouped-by-kind`
- Tests: ManageOrdersModelTests.swift, ArtifactKindGroupingTests.swift, ManageOrdersUITests.swift
- Depends on: 8.9
- Size: M

Was CRUD step 1.42 ("manage a page's orders and flows in one sheet (#7109)", Size L, depended on 1.13, 1.32). Its note, as written 2026-11-28 or later:

Engine first, one action per commit with its tests (rename, duplicate, set_default, reorder, the delete refusal, the continuations route, flow_update, flow_remove), then the regenerated client, then the sheet and its model, the Outline rows, the Artifacts groups, and the one UI test.

### Stage 9 — Editing a page by its text in the Reader

The `source.textedit.*` lines (#5001, #5190, #5208). `editable-reader.md` holds the Reader's line editor as `reader.edit.*`; see Open questions for the pairs.

#### Step 9.1 — The Reader shows the working pass's lines, one per manuscript line, each in its direction
- Behaviours: `source.textedit.reader-shows-segments`, `source.textedit.a-line-per-line`, `source.textedit.every-direction`
- Tests: fichero-server/tests/unit/api/test_textedit_engine_primitives.py, fichero-server/tests/unit/api/test_textedit_reader_blocks.py, fichero-server/tests/unit/api/test_reader_directions.py, fichero-server/tests/unit/api/test_reader_line_map.py, fichero-server/tests/unit/api/test_a_line_without_letters_takes_its_pages_direction.py
- Size: M

#### Step 9.2 — Typing is a new reading; a run of keys is one action; a stale edit keeps your words (#5001)
- Behaviours: `source.textedit.typing-is-a-new-reading`, `source.textedit.a-run-of-keys-is-one-action`, `source.textedit.stale-keeps-your-words`
- Tests: fichero-server/tests/unit/api/test_textedit_engine_primitives.py, fichero-server/tests/unit/api/test_reader_typing.py, fichero-server/tests/unit/api/test_a_correction_counts.py, fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift, fichero-server/tests/unit/api/test_reader_runs_and_empty_lines.py
- Depends on: 9.1
- Size: M

#### Step 9.3 — Return splits the line, Backspace joins in reading order, whole lines move in the order; the text defines no action of its own (#5001)
- Behaviours: `source.textedit.return-splits-the-line`, `source.textedit.backspace-joins-in-reading-order`, `source.textedit.lines-move-in-the-order`, `source.textedit.no-second-path`
- Tests: fichero-server/tests/unit/api/test_textedit_engine_primitives.py, fichero-server/tests/unit/api/test_return_splits_the_line.py, fichero-server/tests/unit/api/test_reader_typing.py, fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift, fichero-server/tests/unit/api/test_segments_write_actions.py
- Depends on: 9.2
- Size: M

#### Step 9.4 — Deleting words keeps the ink; a retired word in the edit, the Inspector and the export (#5190)
- Behaviours: `source.textedit.deleting-words-keeps-ink`, `source.textedit.retiring-is-part-of-the-edit`, `source.textedit.a-retired-word-in-the-inspector`, `source.textedit.retired-words-in-the-export`
- Tests: fichero-server/tests/unit/api/test_reader_runs_and_empty_lines.py, fichero-server/tests/unit/api/test_imported_page_draws_its_boxes.py, fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift, fichero-server/tests/unit/api/test_a_word_left_out_of_its_line_is_retired.py
- Depends on: 9.2
- Size: M

#### Step 9.5 — Transcribe by line: the line's picture above its reading, Return to the next line (#4941)
- Behaviours: `source.editor.transcribe-by-line`
- Tests: fichero/Tests/Unit/general/Views/Reader/ReaderLinesTests.swift
- Depends on: 9.1
- Size: S

### Stage 10 — Layout and Reading: what a page shows

From CRUD steps 1.33 to 1.40 (#6670), engine first; "Layout and Reading" in Behaviors holds the model, the screens and the rulings.

#### Step 10.1 — The pass shown is picked (the Pass menu that Layout ▾ and Reading ▾ replace) (#6670)
- Behaviours: `source.editor.pass-shown-is-picked`
- Tests: fichero/Tests/Unit/general/Models/PassShownIsPickedTests.swift
- Size: S

#### Step 10.2 — The engine lists a page's layouts and readings, newest first, with Latest and best (#6670)
- Behaviours: `source.editor.shown.layouts-and-readings-are-listed`, `source.editor.shown.latest-and-best-are-marked`
- Tests: fichero-server/tests/unit/api/ (to write: test_page_layouts_and_readings)
- Depends on: 8.2
- Size: M

Was CRUD step 1.33 ("the engine lists a page's layouts and readings, newest first, with Latest and best (#6670)", Size M, depended on 1.32). Its note, as written 2026-11-08 or later:

Engine only. The route and its answer model; a line reading's stable id; `is_latest` from the page's last step run;
`is_best` for the layout from the working pass; the reading's `is_best` and its test case come with Step 1.35. Regenerate the
OpenAPI client with the project's generator; no hand edit.

#### Step 10.3 — The read routes answer with the shown reading; an unknown one is refused (#6670)
- Behaviours: `source.editor.shown.reads-take-the-shown-reading`
- Tests: fichero-server/tests/unit/api/ (to write: test_reads_take_the_shown_reading)
- Depends on: 10.2
- Size: M

Was CRUD step 1.34 ("the read routes answer with the shown reading; an unknown one is refused (#6670)", Size M, depended on 1.33). Its note, as written 2026-11-08 or later:

Engine only. `layout` and `reading` on the segments answer, `reading` on the page's text route, both on the Reader's
page view route; the 404 and the 409 in words; no write of any kind. List every reader of `_with_texts` and the text
route's shared cache first and run their tests. Regenerate the OpenAPI client.

#### Step 10.4 — Set the best reading, and align a page reading onto a layout, each one undoable action (#6670)
- Behaviours: `source.editor.shown.best-is-set-as-one-action`, `source.editor.shown.page-reading-aligns-onto-a-layout`
- Tests: fichero-server/tests/unit/api/ (to write: test_set_best_and_align), fichero/Tests/Unit/general/Views/Preview/ (to write: ShownReadingMenuTests)
- Depends on: 10.3
- Size: M

Was CRUD step 1.35 ("set the best reading, and align a page reading onto a layout, each one undoable action (#6670)", Size M, depended on 1.34). Its note, as written 2026-11-08 or later:

Engine only; waits for questions 1, 8 and 9. `reading.set_best` and `reading.align_to_layout` as registered actions
with their inverses and refusals; the alignment calls `align_and_build_artifact` and adds no second aligner. The
existing align-transcript route stays until its callers are counted. Regenerate the OpenAPI client.

#### Step 10.5 — The one shown layout and reading per page per window, read by every surface (#6670)
- Behaviours: `source.editor.shown.one-shown-layout-and-reading-per-page-per-window`
- Tests: fichero/Tests/Unit/general/Views/Preview/ (to write: ShownReadingSurfacesTests)
- Depends on: 10.3
- Size: M

Was CRUD step 1.36 ("the one shown layout and reading per page per window, read by every surface (#6670)", Size M, depended on 1.34). Its note, as written 2026-11-08 or later:

App; waits for questions 2, 3 and 6. `pickedPassByDocument` becomes the shown pair, keyed by window and page, in one
renaming commit; then the Segments rows, the Reader's lines, the Reader's page text and the Source's text each ask
the engine with it. The menus still list passes after this step; a pass picked changes the text too.

#### Step 10.6 — Layout ▾ and Reading ▾ in the Source head: sections, order, Latest, the best in bold (#6670)
- Behaviours: `source.editor.shown.layout-and-reading-menus`
- Tests: fichero/Tests/Unit/general/Views/Preview/ (to write: ShownReadingMenuTests)
- Depends on: 10.2, 10.5
- Size: M

Was CRUD step 1.37 ("Layout ▾ and Reading ▾ in the Source head: sections, order, Latest, the best in bold (#6670, #6741)", Size M, depended on 1.33, 1.36). Its note, as written 2026-11-08 or later:

App; waits for the owner's head work (#6741) to land and for questions 5 and 10. `PassChoice` builds both menus'
rows from the listing as a pure function (the test's subject); `PassPickerMenu` draws them; the Pass menu's two
mounts become the one component. Align to Layout… and Promote… are listed and disabled until Step 1.38.

#### Step 10.7 — The labels that say what is shown and promoted; Promote…; Align to Layout… (#6670)
- Behaviours: `source.editor.shown.every-surface-says-what-is-shown-and-promoted`
- Tests: fichero/Tests/Unit/general/Models/ShownReadingLabelTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: ShownReadingMenuTests)
- Depends on: 10.4, 10.6
- Size: M

Was CRUD step 1.38 ("the labels that say what is shown and promoted; Promote…; Align to Layout… (#6670)", Size M, depended on 1.35, 1.37). Its note, as written 2026-11-08 or later:

App. One label function for the three places; Promote… through the set-best action and the window's undo; Align to
Layout… through the align action, its refusal shown as worded. The app half of
`source.editor.shown.page-reading-aligns-onto-a-layout` is this step's; its line stays in Step 1.35.

#### Step 10.8 — The page text panel; the renditions menu only where there is a choice, one group with the flip arrows
- Behaviours: `source.editor.shown.page-text-has-a-panel`, `source.editor.shown.renditions-stay-their-own-menu-shown-where-there-is-a-choice`, `source.editor.renditions-sit-with-the-flip-arrows`
- Tests: fichero/Tests/Unit/general/Views/Preview/ (to write: ShownReadingSurfacesTests), fichero/Tests/Unit/general/Views/Preview/ (to write: RenditionsMenuShownTests), fichero/Tests/Unit/general/Views/Preview/ (to write: RenditionMenuOrderTests)
- Depends on: 10.6
- Size: M

Was CRUD step 1.39 ("the page text panel; the renditions menu only where there is a choice (#6670, #6741)", Size M, depended on 1.37). Its note, as written 2026-11-08 or later:

App; the renditions half waits for question 4. The panel beside the page and the Reader's page view read the one
shown value. The always-shown renditions menu of the owner's polish branch goes back to shown-with-a-choice.

#### Step 10.9 — Seen in the running app, and the manual's section (#6670)
- Behaviours: `source.editor.shown.seen-in-the-running-app`, `source.editor.shown.manual-says-layouts-readings-renditions`
- Tests: fichero/Tests/UI/ (to write: LayoutAndReadingUITests)
- Depends on: 10.7, 10.8
- Size: M

Was CRUD step 1.40 ("seen in the running app, and the manual's section (#6670)", Size M, depended on 1.38, 1.39). Its note, as written 2026-11-08 or later:

The window test last, on the engine harness, its three cases in the order a person does them; then the manual's
"Renditions, layouts and readings" section, written from what the test showed, and this spec's `Manual:` line naming it.

#### Step 10.10 — The What to show button is on every Source bar, loading or loaded (#6010)
- Behaviours: `source.preview.what-to-show-always-there`
- Tests: fichero/Tests/Unit/general/Views/Preview/LoadingToolbarPresenceTests.swift (extended: the stand-in bar and the loaded bar both mount `whatToShowMenu`)
- Size: S

### Stage 11 — Reading levels, marks on a stretch, the shown reading and the live link

From CRUD steps 1.17, 1.19 and 1.20 (#6429, #6451). CRUD step 1.17 was Size L with three behaviours and is three steps here.

#### Step 11.1 — Reading levels: the Levels section and the working text the person can change, read by the next step (#6429)
- Behaviours: `source.editor.levels-section-and-working-text`
- Tests: fichero-server/tests/unit/api/test_reading_levels.py, fichero-server/tests/unit/api/test_compare_readers_5900.py, fichero/Tests/Unit/general/Models/CompareViewTests.swift, fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: InspectorLevelsTests), fichero-server/tests/unit/api/ (to write: test_working_text_is_read_by_later_steps_6429), fichero/Tests/Unit/general/Views/Preview/ (to write: ShownLevelTests)
- Depends on: 7.2, 8.3
- Size: M

Was CRUD step 1.17 ("reading levels: the Levels section, the working text the person can change, levels side by side and switched, the step line (#6429)", Size L, depended on 1.5, 1.14). Its note, as written 2026-11-08 or later:

The look is this step's behaviour and Step 11.2's, with the owner's two answers (as_written the default working text the person can change; chords for the level actions through the uniqueness rule). Engine first: the working-text setting (page over project, default as_written) as one audited field read by the later steps and the page's constructed text; the compare answer's `levels` sides (the one contract addition); the step line's words from the job table and settings. Swift: the Levels section's rows, badges and verbs on the existing readings list and editor; the shared `shownLevel`, the Reader bar menu and the chords through the uniqueness test; Compare with levels as sides; Make <level>… through the selection-scoped Normalise start.

- test (to write): `InspectorLevelsTests.swift` and `ShownLevelTests.swift` in fichero/Tests/Unit/general/Views/Inspector/ (the rows and badges from a readings list; the verbs' calls; the shared level state and its fallback mark)
- test (to write): `test_working_text_is_read_by_later_steps_6429.py` and `test_step_line_reads_and_writes_6429.py` in fichero-server/tests/unit/api/ (the default and the page's choice; a Names run reading the chosen level; the step line per job and setting; the compare sides by level)

#### Step 11.2 — The levels are seen side by side and switched (#6429)
- Behaviours: `source.editor.levels-shown-side-by-side-and-switched`
- Tests: fichero/Tests/Unit/general/Models/CompareViewTests.swift, fichero-server/tests/unit/api/test_compare_readers_5900.py, fichero/Tests/Unit/general/Views/Preview/ (to write: ShownLevelTests)
- Depends on: 11.1
- Size: M

#### Step 11.3 — Every step line says the level it reads and the level it writes (#6429)
- Behaviours: `source.editor.step-line-reads-and-writes-a-level`
- Tests: fichero-server/tests/unit/api/ (to write: test_step_line_reads_and_writes_6429), fichero/Tests/Unit/general/Views/Preview/ (to write: StepLineLevelsTests)
- Depends on: 11.1
- Size: S

#### Step 11.4 — Mark Unclear, Lost and Supplied on a stretch from the Reader: one existing action with a span, drawn everywhere
- Behaviours: `source.editor.mark-a-stretch-unclear-from-the-reader`, `source.editor.mark-a-stretch-first-slice`
- Tests: fichero-server/tests/unit/api/test_editorial_facts.py, fichero/Tests/Unit/general/Views/Shell/MenuShortcutUniquenessTests.swift, fichero/Tests/Unit/general/Models/ReaderMarkTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: ReaderMarkUnclearTests), fichero-server/tests/unit/api/ (to write: test_editorial_record_a_stretch_6451)
- Depends on: 5.4, 11.1
- Size: M

Was CRUD step 1.19 ("Mark Unclear, Lost and Supplied on a stretch from the Reader, one existing action with a span, drawn everywhere, ⇧⌘U through the uniqueness test (#6451)", Size S, depended on 1.4, 1.17). Its note, as written 2026-11-08 or later:

Owner 2026-11-08 21:25: improve the spec, then update the code. Engine first: a span inside the reading accepted and out of range refused in words, withdraw as the undo (the action exists; the test pins the span). Swift: the selection to code points per line through the line map, one request per line in one audit set, the Edit › Mark ▸ row in the command table (Step 2.1 of `ui/menus-and-commands.md`), ⇧⌘U through `MenuShortcutUniquenessTests`, the signs drawn in the Lines row and the Preview's inline text as the Inspector draws them. Review note 2026-11-08 23:15: the mark's `representation_id` is the reading SHOWN where the selection was made (the shown level's counting reading, `shownLevel`), as facts are per reading; the Inspector's Certainty and Damage section lists facts per reading with the level named. Not in the dev build.

- test (to write): `ReaderMarkUnclearTests.swift` in fichero/Tests/Unit/general/Models/ (the selection to code points, one request per line, the three kinds' spans, the chord)
- test (to write): `test_editorial_record_a_stretch_6451.py` in fichero-server/tests/unit/api/ (a span inside the reading; out of range refused; withdraw undoes)

#### Step 11.5 — The shown reading is the counting one and says so: one label and switcher on every line, the row carrying its facts
- Behaviours: `source.editor.the-shown-reading-is-the-counting-one-and-says-so`, `source.editor.segment-row-carries-the-shown-reading-facts`
- Tests: fichero/Tests/Unit/general/Models/ShownReadingLabelTests.swift, fichero-server/tests/unit/api/test_shown_text_is_the_counting_answer_6451.py, fichero-server/tests/unit/models/test_counting_and_working_pass.py, fichero-server/tests/unit/api/test_reading_levels.py, fichero/Tests/Unit/general/Models/DisagreementWiringTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: ReaderToSourceLiveLinkTests)
- Depends on: 11.1
- Size: M

Was CRUD step 1.20 ("the shown reading is the counting one and says so: the rule stated from the code, one label and switcher on every line, the live link from the Reader to the source pane (#6451)", Size M, depended on 1.17, 1.18). Its note, as written 2026-11-08 or later:

Owner 2026-11-08 21:25 and the manager's addition 21:30. Engine first: the segment list's text is the counting answer under the stated rule, and carries the basis and the maker so the label needs no second request (`counting_readings` already works it out; the list row gains `counting_basis`, `counting_level` and `read_by`, the one contract addition, named here); the none-counts case names the newest person's reading for the label. Swift: ONE row model for the label, the switcher, the Inspector's Text section, the Levels section and the popover; the label and switcher on the Preview's inline text, the Lines row, the Content lens and the compare and disagreement line heads; the lenses that do not post on `.readerTextSelection` post, the disagreement store's selected word becomes the focused selection; the Preview pins the label at the lit line. None counts: the newest person's reading labelled "N readings, none chosen" (owner 2026-11-08 21:50, DECIDED). Not in the dev build.

- test (to write): `ShownReadingLabelTests.swift` and `ReaderToSourceLiveLinkTests.swift` in fichero/Tests/Unit/general/Models/ (the label per basis, the switcher's rows and pick, each lens publishing on the two seams, the label following)
- test (to write): `test_shown_text_is_the_counting_answer_6451.py` in fichero-server/tests/unit/api/ (the list's text per rule, the basis and maker on the row, none counts)

#### Step 11.6 — The live link from the Reader to the source pane carries the selection, one line or a set
- Behaviours: `source.editor.live-link-from-the-reader-to-the-source-pane`, `source.editor.live-link-carries-a-set-of-lines`
- Tests: fichero/Tests/Unit/general/Views/Preview/ReaderPreviewLinkingTests.swift, fichero/Tests/Unit/general/Models/DisagreementWiringTests.swift, fichero/Tests/Unit/general/Models/LineRevealTests.swift, fichero/Tests/Unit/general/Models/OrderListMenuTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: ReaderToSourceLiveLinkTests)
- Depends on: 11.5
- Size: M

CRUD step 1.18 ("the agreement heat map: legend and non-colour cue, one map on the Preview and the Reader, choose a reading from the popover, levels as sides (#6438)", Size M, depended on 1.4, 1.17) has no step in this spec: it listed `source.disagree.heat-map-legend-and-cue`, `source.disagree.one-map-on-preview-and-reader`, `source.disagree.choose-a-reading-from-the-popover`, `source.disagree.levels-as-sides`, `source.disagree.popover-lists-every-reader-and-the-lines-other-readings`, `source.disagree.agreement-is-character-similarity-defined-once-and-never-accuracy`, which are defined in `readings-and-apparatus.md` and belong in that spec's build order. Its note, as written, is kept here so it is not lost with the folded file:

The behaviours live in `readings-and-apparatus.md` (APPROVED, no Build order of its own), under "Where the readers disagree"; this step is their home, as 1.17 is for the levels. Owner 2026-11-08: NOT in the dev build. No engine change: the map is `GET /api/documents/{page_id}/disagreement` as built (`source.disagree.route`), the pick is the existing correction (`representation.create`) or the existing choice route, and the level sides ride Step 1.17's compare selector. Swift only: the legend and cue on `DisagreementTint`'s three states, the Preview overlay over the word-box layer from the one store, the window's Agreement flag with its three doors, the popover's two verbs, and the tint over the compare rows.

- test (to write): `test_disagreement_lists_absent_readers_6451.py` in fichero-server/tests/unit/api/ (red first: the absent list per line with its why, N from the line, agreement unchanged) and `DisagreementPopoverEveryReaderTests.swift` in fichero/Tests/Unit/general/Models/ (the rows from the two answers, one verb Make This Count); amended 2026-11-08 21:25 for #6451: the popover's rows come from the disagreement answer (compared readers and the absent list) and the segment's readings list (the other readings), engine first with the failing test; and (manager 21:35) agreement defined once as 1 − d / L per reader, the line's mean, the page's length-weighted mean, the word share kept beneath, the definition one tap away, the CER against a corrected text beside it where one exists, never accuracy (`test_agreement_is_defined_once_6451.py`, `AgreementDefinitionTests.swift`, both to write)
- test (to write): `DisagreementLegendTests.swift`, `AgreementLayerSharedStateTests.swift` and `DisagreementPopoverVerbsTests.swift` in fichero/Tests/Unit/general/Models/ (the legend's words and the cue per tint; one flag three doors, both surfaces and the selection shared; the text composed for Use This Word and the one call per verb)
- test (to write): `CompareLevelsTintTests.swift` in fichero/Tests/Unit/general/Models/ (the tint and cue from compare rows with level sides; two sides never red)

#### Step 11.7 — a reading is named from one table, says the step that made it, and a step's translation is listed by its language (#6429, #6492, #6463)
- Behaviours: `source.editor.reading-names-come-from-one-table`, `source.editor.a-reading-says-the-step-that-made-it`, `source.editor.a-step-translation-is-listed-by-its-language`
- Tests: test_reading_names_are_served_once, test_page_readings_list_translations_by_language (fichero-server/tests/unit/api/, to write); ReadingNameOnEverySurfaceTests, ReadingMakerNameTests, StepTranslationListedByLanguageTests (fichero/Tests/Unit/general/Models/, to write)
- Depends on: 11.1
- Size: M

Design review 2026-12-10; DRAFT until the owner rules. Engine first (the names table served with the readings), then
the labels. What that table holds for the readings a recipe makes is `processing-model.md`, section C. After `processing-model.md` Step 1.1 for the step names and `recipe-designer.md` Step 20.2 for the translation's language;
showing a translation beside its lines stays Steps 11.1, 12.6 and 13.2.

### Stage 12 — Content, compare and parallel text

From CRUD steps 1.21 to 1.24 (#6458, #6460 to #6463) and Compare readers (#5900). Cross-spec: the automatic tie of a page-level reading rides on `source/models-chains-and-projects.md` Step 3.7 (CRUD step 1.21 named it as a dependency).

#### Step 12.1 — The pane title says what is showing; the Content view shows its tie to the lines and a click lights the line (#6458)
- Behaviours: `source.editor.pane-title-says-what-is-showing`, `source.editor.content-shows-its-tie-to-the-lines`
- Tests: fichero/Tests/Unit/general/Models/PaneTitleSaysWhatIsShowingTests.swift, fichero-server/tests/unit/check/test_tie_text_to_lines.py, fichero/Tests/Unit/general/Models/DisagreementWiringTests.swift, fichero-server/tests/unit/check/test_a_reading_records_who_made_it_6458.py, fichero/Tests/Unit/general/Views/Preview/ (to write: PaneHeadTests), fichero/Tests/Unit/general/Views/Preview/ (to write: ReaderToolbarTests), fichero/Tests/Unit/general/Views/Preview/ (to write: ContentTieMarksTests)
- Depends on: 11.6
- Size: M

Was CRUD step 1.21 ("the pane title says what is showing when there is room; the Content view shows its tie to the lines and a click lights the line (#6458)", Size M, depended on 1.20, 3.7 of source/models-chains-and-projects.md). Its note, as written 2026-11-08 or later:

Owner 2026-11-08 22:05, 21:46 and 22:15, spec first then code. Engine first for the two tie bullets: `after_page_reading` for every kind and level, the region unit for a translation, the row fields on every writer, the set undo (red tests first). Swift for the rest: the title's three forms from the row model Step 1.20 builds and the shared `shownLevel`, through the pane head's existing `ViewThatFits`; the margin marks from the Content view's spans and the tie figures the Inspector's glyph already reads (Step 3.7), the Untied block and the head line reused, the click on the two seams of #6455. Defaults taken without a question: glyphs only in the margin, no line numbers; marks at every width. Not in the dev build.

- test (to write): `PaneTitleSaysWhatIsShowingTests.swift` and `ContentTieMarksTests.swift` in fichero/Tests/Unit/general/Models/ (the three title forms and the summary rule; the glyph per span, the page-only state, the click publishing, the level rules)

#### Step 12.2 — A page-level reading of any level is tied to the lines automatically, then by hand (Tie Page Text to Lines); a reading records who made it
- Behaviours: `source.editor.page-level-reading-of-any-level-is-tied-automatically-then-by-hand`, `source.editor.a-reading-records-who-made-it`, `segment-editor.tie-page-text-to-lines`
- Tests: fichero-server/tests/unit/check/test_tie_text_to_lines.py, fichero-server/tests/unit/check/test_tie_after_lines_5558.py, fichero-server/tests/unit/check/test_a_reading_records_who_made_it_6458.py, fichero-server/tests/unit/api/test_reading_levels.py, fichero-server/tests/unit/api/ (to write: test_any_page_level_reading_is_tied_6458), fichero/Tests/Unit/general/Views/Preview/ (to write: TieToLinesVerbsTests), fichero-server/tests/unit/api/ (to write: test_level_reading_is_tied_6443)
- Depends on: 12.1
- Size: M

#### Step 12.3 — Run a workflow on a piece of content and on the latest; the page's content listed newest first in the pane (#6460)
- Behaviours: `source.editor.run-a-workflow-on-content-and-on-the-latest`, `source.editor.content-listed-newest-first-in-the-pane`
- Tests: fichero/Tests/Unit/general/App/RunAndChatMenuTests.swift, fichero-server/tests/unit/api/test_content_listed_newest_first_6460.py, fichero-server/tests/unit/api/test_reading_levels.py, fichero-server/tests/unit/api/ (to write: test_workflow_runs_on_a_reading_6460), fichero/Tests/Unit/general/Views/Preview/ (to write: RunWorkflowOnContentMenuTests), fichero/Tests/Unit/general/Views/Preview/ (to write: MenuTableTests)
- Depends on: 12.1
- Size: M

Was CRUD step 1.22 ("run a workflow on a piece of content and on the latest, the step reading the chosen content, the page's content listed newest first in the pane (#6460, #6461)", Size M, depended on 1.20, 1.21). Its note, as written 2026-11-08 or later:

Owner 2026-11-08 22:25 and 22:36, spec first then code. Engine first: `SelectionKind.readings` (the one contract addition) resolved and said, the latest resolved at run time and recorded by id, a step reading its input reading's text and writing its output derived from it with the model and step on the row, the two lists ordered newest first (red tests first). Swift: the one Run Workflow ▸ component on the reading in its three homes and the command-table row (Step 2.1 of `ui/menus-and-commands.md`), the one row model behind the Content tab and the Versions strip. Defaults noted (strip collapsed, one row per run, relative time). Not in the dev build.

- test (to write): `test_workflow_runs_on_a_reading_6460.py` and `test_content_listed_newest_first_6460.py` in fichero-server/tests/unit/api/ (the readings target, the latest, the input and the derived output; the orders)
- test (to write): `RunWorkflowOnContentMenuTests.swift` and `ContentVersionsStripTests.swift` in fichero/Tests/Unit/general/Models/ (the three homes, the scope sentence; the strip and the list)

#### Step 12.4 — Compare 2 to 4 readings with the line's picture per row and edit in line; Compare mode in the Segments pane, its pick and its ways in
- Behaviours: `source.editor.compare-two-to-four-readings-with-the-line-picture-and-edit-in-line`, `source.compare.pick`, `source.compare.segments-mode`, `source.compare.ways-in`
- Tests: fichero/Tests/Unit/general/Models/CompareInLineEditTests.swift, fichero/Tests/Unit/general/Models/CompareViewTests.swift, fichero-server/tests/unit/api/test_compare_readers_5900.py, fichero-server/tests/unit/api/test_correct_a_line.py, fichero-server/tests/unit/api/test_correct_a_chosen_reading_6462.py
- Depends on: 12.3
- Size: M

Was CRUD step 1.23 ("compare 2 to 4 readings in Reader › Content with the line's picture per row, edit any of them in line through the one editor (#6462)", Size M, depended on 1.17, 1.18, 1.20, 1.22). Its note, as written 2026-11-08 or later:

Owner 2026-11-08 22:40, spec first then code (the Compare area, lane-onboard). Swift only: the compare answer already carries the picture and every reading's id; `ReaderLineRow` is the editor; the lens title's Compare ▸ picks from the newest-first list; the live link's two seams. No engine change. Not in the dev build.

- test: `CompareInLineEditTests.swift` in fichero/Tests/Unit/general/Models/ (the 2 to 4 rule, the picture per row, the one save path with derived_from and level, the post on the seams)

#### Step 12.5 — A translation is aligned by clause to line ranges (#6463)
- Behaviours: `source.editor.translation-aligned-by-clause-to-line-ranges`
- Tests: fichero-server/tests/unit/check/test_tie_text_to_lines.py, fichero-server/tests/unit/api/ (to write: test_translation_aligned_by_clause_6463), fichero-server/tests/unit/api/ (to write: test_tie_after_segments_change_6443)
- Depends on: 12.2
- Size: M

#### Step 12.6 — Parallel text: source levels line by line beside prose translations, both sides and the Preview lit together (#6463)
- Behaviours: `source.editor.parallel-text-view`, `source.editor.parallel-text-lights-both-sides-and-the-preview`
- Tests: fichero/Tests/Unit/general/Models/CompareViewTests.swift, fichero/Tests/Unit/general/Views/Preview/ReaderPreviewLinkingTests.swift, fichero-server/tests/unit/check/test_tie_text_to_lines.py, fichero/Tests/Unit/general/Views/Preview/ (to write: ParallelTextViewTests), fichero/Tests/Unit/general/Views/Preview/ (to write: ShownLevelTests), fichero/Tests/Unit/general/Views/Preview/ (to write: ParallelTextLiveLinkTests)
- Depends on: 12.4, 12.5
- Size: M

Was CRUD step 1.24 ("parallel text: source levels line by line beside prose translations, each clause aligned to its line range, both sides and the Preview lit together (#6463)", Size L, depended on 1.17, 1.21, 1.22, 1.23). Its note, as written 2026-11-08 or later:

Owner 2026-11-08 22:45, the flagship example; spec first then code. Engine first: the `reading_alignments` rows (the one new store, minimal) and their read route, the clause split from the NLP pass, the alignment run through the tie job's chooser with the "translation clause" threshold row, the region fallback, the set undo, re-align on edit, the rows after a segment change (red tests first on the Ann sample page). Swift: Parallel Text as a Compare mode with prose columns, the column heads from the one row model, the in-line editor reused, the two seams for both directions. Export is a hook only, specified in `export/open-standards-profile.md`. Defaults taken without a question: clauses at the NLP pass's sentence and clause boundaries; one to three translation columns; the region as the fallback anchor. Not in the dev build.

- test (to write): `test_translation_aligned_by_clause_6463.py` in fichero-server/tests/unit/check/ (the spans, the ranges and scores, the fallback, the set undo, re-align, a split)
- test (to write): `ParallelTextViewTests.swift` and `ParallelTextLiveLinkTests.swift` in fichero/Tests/Unit/general/Models/ (the sides and labels, the rule of three; clause to lines and back, the union)

#### Step 12.7 — The Reader shows a segment's other versions on request; a line discloses its versions
- Behaviours: `source.editor.reader-shows-versions-of-a-segment-on-request`, `source.editor.reader-line-discloses-its-versions`
- Tests: fichero/Tests/Unit/general/Models/ReadingTreeTests.swift
- Size: M

### Stage 13 — The Segments pane and the one segment row

From `source.segments-pane.*` (#4942) and CRUD steps 1.27 to 1.29.

#### Step 13.1 — The Segments pane lists the page's segments as a list, a strip or a grid, and shows a gathered set (#4942)
- Behaviours: `source.segments-pane.exists`, `source.segments-pane.views`, `source.segments-pane.gathers`
- Tests: fichero/Tests/Unit/general/Models/SegmentsPaneTests.swift, fichero/Tests/Unit/general/Views/SegmentsPaneHostingTests.swift, fichero/Tests/Unit/general/Models/SegmentsGatherTests.swift
- Size: M

#### Step 13.2 — One segment row in every lens: picture, hierarchy, every reading indented and editable (#6492)
- Behaviours: `source.editor.segment-row-is-the-same-in-every-lens`, `source.editor.segments-list-shows-other-readings-under-rows`
- Tests: fichero/Tests/Unit/general/Models/SegmentOtherReadingsTests.swift, fichero/Tests/Unit/general/Views/Reader/ReaderLinesTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: SegmentRowModelTests)
- Depends on: 13.1, 11.5, 12.4
- Size: M

Was CRUD step 1.27 ("one segment row in every lens: picture, hierarchy, every reading indented and editable (#6492)", Size M, depended on 1.20, 1.23). Its note, as written 2026-11-08 or later:

One `SegmentRowModel` in Models (picture, shown reading, `ReadingTree`), drawn by the Reader's Lines and Content views, the Segments pane's List, Strip and Grid, the Inspector's children and the Order list; each change updates its one row. Each surface its own commit, each seen in the running app.

#### Step 13.3 — The segment's facts as icons, an inherited value saying where it came from
- Behaviours: `source.editor.segment-row-shows-its-facts-as-icons`, `source.editor.facts-say-where-they-come-from`
- Tests: fichero/Tests/Unit/general/Models/SegmentsFilterTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: SegmentFactSourcesTests)
- Depends on: 13.2
- Size: M

Was CRUD step 1.28 ("the segment's facts as icons, inherited values saying where they came from (#6482)", Size M, depended on 1.27). Its note, as written 2026-11-08 or later:

The icons from the page's one facts answer on the row of 1.27; inherited values dimmed, their source in the tooltip. The parent-segment walk is the engine's `source.lang.cascade-walks-the-parent-segments` (#4938); until it lands the icons show the levels the engine already reports.

#### Step 13.4 — The list starts at the page with its orders, and filters from a bar at its bottom
- Behaviours: `source.editor.segments-list-starts-at-the-page-with-its-orders`, `source.editor.segments-list-has-a-filter-bar`
- Tests: fichero/Tests/Unit/general/Models/SegmentsFilterTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: SegmentsListTreeTests)
- Depends on: 13.1, 13.2
- Size: M

Was CRUD step 1.29 ("the Segments pane filters: a bar at the bottom, the same rule in every lens (#6476)", Size M, depended on 1.27). Its note, as written 2026-11-08 or later:

One pure `SegmentsFilter` (query and facets in, the matching ids and their ancestors out), then the bar under the list, then the strip and grid. The row facts it filters on are `SegmentRowFacts` (1.28).

#### Step 13.5 — Double-click a line to edit it in the Inspector; Correct This Line shows the ink (#6476)
- Behaviours: `source.editor.double-click-a-line-edits-it-in-the-inspector`, `source.editor.correct-this-line-shows-the-ink`
- Tests: fichero/Tests/Unit/general/Models/LineRevealTests.swift, fichero/Tests/Unit/general/Models/OrderListMenuTests.swift, fichero/Tests/Unit/general/Views/Reader/CorrectThisLineTests.swift
- Size: M

#### Step 13.6 — The Library lists segments as rows (#4941)
- Behaviours: `source.editor.library-lists-segments`
- Tests: fichero-server/tests/unit/api/test_scoped_segment_listing.py
- Size: M

### Stage 14 — The Inspector

From CRUD step 1.30, the audit of 2026-11-27 (#4530), "Engine facts not yet shown" (#6551) and "Triaged from the backlog".

#### Step 14.1 — A refused change is shown, a failed load is not an empty section, a selected folder never reads 404, a reveal keeps the subject
- Behaviours: `source.inspector.action-failure-is-shown`, `source.inspector.failed-load-is-not-empty`, `inspector.artifacts-never-404-for-a-selected-folder`, `inspector.reveal-does-not-change-the-subject`
- Tests: fichero/Tests/Unit/general/Views/Preview/ (to write: ActionFailureIsShownTests)
- Size: M

#### Step 14.2 — The segment pane in groups: picture first, empty groups hidden, one Add menu; the reading field fills the pane; entities as lozenges
- Behaviours: `source.editor.inspector-segment-pane-is-laid-out-in-groups`, `source.editor.reading-field-fills-the-pane`, `source.editor.reading-edit-autosaves`, `inspector.attributes.entities-as-lozenges`
- Tests: fichero/Tests/Unit/general/Models/InspectorSegmentLayoutTests.swift, fichero/Tests/Unit/general/Views/Inspector/InspectorReadingFieldHeightTests.swift, fichero/Tests/Unit/general/Views/Reader/ReaderLinesAutosaveTests.swift, fichero/Tests/Unit/general/Views/Inspector/DisplayAttributesStripDefaultsTests.swift
- Depends on: 13.3
- Size: M

Was CRUD step 1.30 ("the Inspector's segment pane in groups: picture first, empty groups hidden, one Add menu (#6413)", Size M, depended on 1.28). Its note, as written 2026-11-08 or later:

A pure `InspectorSegmentLayout` decides which groups show and in what order; the view draws them in the grouped form style. `SegmentInspectorView` is over its line cap, so the groups move out to their own files as they are touched.

#### Step 14.3 — A reading shows its record: doubted letters, why it counts, its chain and run, its own language and script (#6551)
- Behaviours: `source.reading.doubted-letters-are-tinted`, `source.reading.why-it-counts-is-its-record`, `source.reading.chains-and-runs-are-links`, `source.reading.shows-its-own-language-and-script`
- Tests: fichero/Tests/Unit/general/Models/ReaderConfidenceBandsTests.swift, fichero/Tests/Unit/general/Models/InspectorTextReadingTests.swift, fichero/Tests/Unit/general/Models/InspectorTextTests.swift, fichero/Tests/Unit/general/Views/Preview/ (to write: ReadingLetterConfidenceTests), fichero/Tests/Unit/general/Views/Preview/ (to write: InspectorReadingRecordTests), fichero/Tests/Unit/general/Views/Preview/ (to write: InspectorReadingChainTests)
- Size: M

#### Step 14.4 — The pass list with rank and ground truth; ALTO line types; merged or split in History; carried facts; the project's script on a screen
- Behaviours: `source.pass.list-shows-ground-truth-rank-and-original`, `source.segment.alto-line-types-are-shown`, `source.segment.history-says-it-was-merged-or-split`, `source.segment.carried-facts-say-where-from`, `source.lang.project-script-is-declared-on-a-screen`
- Tests: fichero/Tests/Unit/general/Views/Preview/ (to write: InspectorMakingPassesTests), fichero-server/tests/unit/api/ (to write: test_alto_line_types_round_trip), fichero/Tests/Unit/general/Views/Preview/ (to write: SegmentForwardingHistoryTests)
- Size: M

#### Step 14.5 — The About box names the build's commit (#6474)
- Behaviours: `source.about.names-the-build-commit`
- Tests: fichero/Tests/Unit/general/Views/About/AboutInfoTests.swift
- Size: S

### Stage 15 — Marks, accessibility, the Pencil and the one input seam

#### Step 15.1 — The selection can be noted, highlighted, checked and tagged (#4941)
- Behaviours: `source.editor.marks`
- Tests: fichero/Tests/Unit/general/Models/MarkTargetsTests.swift, fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift, fichero-server/tests/unit/importers/test_pdf_annotations_import.py
- Size: M

#### Step 15.2 — Each visible segment is an accessibility element with kind, reading and order (#4941)
- Behaviours: `source.editor.voiceover`
- Tests: fichero/Tests/Unit/general/Views/Preview/ (to write: VoiceoverTests)
- Size: S

#### Step 15.3 — Pointer, touch and Pencil feed one input path; the Pencil draws shapes and its traces are kept as strokes (#4941)
- Behaviours: `source.editor.one-input-seam`, `source.editor.pencil-draws`, `source.editor.pencil-traces-strokes`
- Tests: fichero/Tests/Unit/general/Views/Preview/ (to write: OneInputSeamTests)
- Size: M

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
(`reader.edit.a-removed-word-keeps-its-ink` and `reader.edit.no-second-writer` beside
`source.textedit.deleting-words-keeps-ink` and `source.textedit.no-second-path`; the three other pairs, for Return
and Backspace, one undo per run of typing and a stale edit, were made one on 2026-11-30: `editable-reader.md`
points at `source.textedit.return-splits-the-line`, `source.textedit.backspace-joins-in-reading-order`,
`source.textedit.a-run-of-keys-is-one-action` and `source.textedit.stale-keeps-your-words`).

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
- `inspector.artifacts-grouped-by-kind` — **[GAP]** (#7109; owner 2026-11-28) the Artifacts tab groups a page's artifacts by kind, in this order: **Readings and Transcriptions**, **Layout and Orders**, **Knowledge**, **Exports**, **Other**. Each group is a collapsible section whose heading carries its count; a group with nothing in it is not shown. Each artifact row names its step, its model and its date. The page's orders and its flow continuations are rows of **Layout and Orders**, and a click on one opens the Manage Orders… sheet (`source.editor.orders.managed-in-one-sheet` in this spec), the one editor. Which group a kind falls in is one table (`ArtifactKindGroup`); a kind the table does not name falls in Other. *Test:* `ArtifactKindGroupingTests.swift` (each kind's group; the group order; counts; an empty group is left out; an unknown kind is Other).
- `inspector.reveal-does-not-change-the-subject` — **[BROKEN]** (#4981) clicking a statement in the Inspector reveals its source in the Preview without replacing the Inspector's subject: selection and evidence are two things.
  The entity-focus half of a reveal is `kg.read.sentence-opens-source-highlighted` in `../kg/kg-readable-representation.md`.
- `source.editor.multi-selection-moves-together` **[GAP]** (#5236): with several boxes selected, each shows its marquee without handles, and dragging inside any of them moves the whole set together as one ⌘Z. (Handles only on a single selection landed in 18d1c3b8b.)

- `source.editor.preview-delete-removes-segment` — **[PARTIAL]** (#6419; pinned by `fichero/Tests/Unit/general/Views/Preview/PreviewRegionDeleteTests.swift`) Delete in the Preview on boxes that are all versioned segments is the audited `segment.delete` batch through `SegmentDeleter`, one Cmd-Z, even on a page that also has a result artifact; the artifact-route delete re-reads the segments afterwards so none stays behind. Lines is the only Reader surface with segment rows. Compiled and passing 2026-11-17 (`PreviewRegionDeleteTests`, `BoxKeyIdentityTests`); a selection mixing segments with boxes that have no segment still takes the artifact route for all of it. Not yet seen in the running app. Was also `source.editor.delete-deletes-the-segment` in the CRUD spec folded in on 2026-11-30 (one behaviour, so one line since then); that line read: (#6419; owner 2026-11-08, lane-ie fixing: deleting a segment in the Preview on a page whose shown pass has an artifact removes only its box from the regions artifact (`deleteSelectedRegions` → `ArtifactService.deleteRegions`, `ArtifactService+RegionCuration.swift`), the segment row stays and comes back; only an artifact-less pass takes `deleteSelectedSegments`) Delete in the Preview deletes the SEGMENT on every page: `SegmentDeleter`'s one audited `segment.delete` batch, one audit id, one ⌘Z, the same plan every other surface runs (`source.editor.select-all-then-one-delete`), converting a result-only page first as the other verbs do; the regions-artifact delete is not a door for a segment. In the Reader likewise (manager 2026-11-08): the Lines mode already deletes through `SegmentDeleter` (`ReaderLinesView.deleteLines`); every other Reader segment surface, the strip, Immersive (`Page/Immersive/*`) and `MultiSelectionReaderView`, deletes the SEGMENT through the one item table and `SegmentDeleter`, never only a reading (a reading emptied by typing stays `leftOut`, the text mode's rule, and is not a delete). Acceptance: on a page with an artifact, select two regions in the Preview and press ⌫: the two segments are gone from the Segments pane and the Inspector and stay gone after reopening; one ⌘Z brings both back; the audit shows one row. *Test:* `test_preview_delete_deletes_the_segment_6419.py` (to be written; fails on base), `PreviewSegmentCrudTests.swift` (to be written).
- `source.editor.order-list-follows-segment-edits` — **[PARTIAL]** (#6423, #6419; pinned by `aDeletedSegmentLeavesTheList`) a segment edit made on a page (delete, undo of the delete) makes the reading order list read its level again, so a deleted segment leaves the Order and Segments lists and comes back on undo. Compiled and passing 2026-11-17 (`ReadingOrderStoreTests`); every segment delete (Inspector, Preview, Reader, Segment menu) goes through `SegmentEditRunner`, which posts the change the store re-reads on. Not yet seen in the running app.
- `source.editor.patch-keeps-box-position` — **[PARTIAL]** (#6424; pinned by `testAPatchWithoutABoxIndexKeepsTheHeldRowsPosition`) a segment re-read that carries no `box_index` keeps the held row's place in the pass, so the Preview still draws every box.
- `source.editor.add-region-on-segment-pass` — **[PARTIAL]** (#6426; pinned by `PreviewRegionDeleteTests.marqueesOnASegmentPass` and `marqueeCorners`) Add Region from marquees on a page shown from a segment pass draws one polygon segment per marquee on that pass (`segment.create`, one Cmd-Z) instead of making a regions artifact, which ranked below the working pass and lost the box on the next load. Promoting one marquee on its own keeps the artifact route. Swift not compiled by tests.
- `source.segment.live-during-a-run` — **[PARTIAL]** (#7115) while a recipe runs (find regions, find lines, read), each page's segments reach an open Source pane as soon as the engine writes them, not when the run ends. *Built:* the engine's own conversion of a page (`convert_new_results`) runs its page action with the library, so the change stream carries one `segment.converted` event per page (the page's `document_ids`, the new `pass_ids`, the run's `run_id`), and `SegmentStore.apply` re-reads that one open page. *Not built:* a "working" badge on the page being processed, and the Reader showing each line's text as it is read. *Tests:* `fichero-server/tests/unit/api/test_segments_event_per_page_7115.py` (engine, one event per page); `SegmentStoreTests.testAConvertedPageEventFillsAnOpenPageWithoutAReload` (app, written and not yet compiled, the manager owns the build).
