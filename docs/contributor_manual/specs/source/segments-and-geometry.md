# Source Model — Segments and geometry — Design Spec (#TBD)

> Milestone: segments-and-geometry
> Manual: docs/contributor_manual/guide/02-the-node-model.md (the researcher-facing section authored in the user manual, tracked by this file: part of the "How Fichero represents a source" section: what a segment is, how segments nest, how they are ordered and linked, and how a page can have several images.)
>
> Design-led (Testing Constitution). The creative director owns this intent; tests enforce it;
> code makes them pass. **Status: APPROVED 2026-10-26 by the maintainer.** A slice of the source model: read `source-model.md`
> first (the rulings and the words are there). The evidence is in "Prior art / best practices" below.
> Every behaviour below is tagged **[GAP]** with its issue. Unless "What exists today" in the foundation says
> otherwise, everything here is design, not built. Tags and issues are added when the spec is
> approved and the milestone exists.

## Intent

A source is a page and the group of pages it belongs to. A segment is anything on it. This
slice says what a segment *is*: its identity, its shape, its place in the ladder, in a reading
order, in a pass, and its links to other segments. Readings, hands and certainty are in
`readings-and-apparatus.md`; language and signs in `languages-scripts-signs.md`.

## Prior art / best practices

Surveyed 2026-09-19 against primary sources; a fact marked "not verified" was not confirmed. No
existing tool edits the whole ladder; each covers a slice. We take their ideas, not their code.

| Standard or tool | What it holds | What we take | Source |
|---|---|---|---|
| **SegmOnto** | the field's vocabulary for region and line types: main zone, margin text zone, graphic zone, music zone, seal zone, stamp zone, damage zone, numbering zone; default line, interlinear line, heading line, music line. It is what Kraken and eScriptorium train on | the default list of kinds, which a project can extend (`source.segment.open-kinds`) | https://segmonto.github.io/ |
| **Arkindex / Callico** (open source) | any hierarchy of elements over a corpus; image beside text for checking (not verified in detail; its field names not verified) | the element tree as the closest published match to our ladder | the survey recorded no link |
| **VisColl** | quires and collation: one model, several views | structure above the page | https://viscoll.org/ |
| **Kitodo** (METS) | logical structure (work, chapter) kept separate from physical (volume, leaf, page) | two structures over the same pages | the survey recorded no link |
| **HyperImage / Yenda** | links from a region of one image to a region of another; authored layers; a light table | region-to-region links across sources | the survey recorded no link |

Worked examples from philology that this slice must hold without a special case (the others are
in `readings-and-apparatus.md` and `languages-scripts-signs.md`):

- **The Talmud page, the glossed Bible, glossed law.** A central text with commentaries wrapped
  around it, each quoting the words it comments on, and later commentaries on the commentaries.
  *Needs:* typed links from segment to segment, to any depth ("this comments on that", "this
  answers that").
- **The ordinary furniture of a page.** Footnotes and their markers in the text; marginal notes;
  running heads; page numbers; catchwords; quire signatures; rubrics and decorated initials;
  captions under pictures; tables. *Needs:* a type for each (PageXML, SegmOnto and TEI have them);
  a link from the marker to the note and from the caption to the picture; and a way to say "this
  is page furniture, not the text", so a reading can leave it out.
- **Pictures, seals, stamps, diagrams, maps on a page.** *Needs:* a segment that is not text, with
  a description of what it shows, that can be pulled out on its own.
- **A map.** Its place names are text segments, often written along a river or a coast. A town
  symbol is a point; a road or a border is a line; a parish is an area. *Needs:* segments that are
  points and lines, not only areas; control points with their own provenance and certainty; a
  place name linked to the place it names in the knowledge graph; text that follows a path. The
  same holds for a plan, a survey, a sea chart, a sketch map in a diary margin (see
  `maps-and-georeference.md`).
- **A claim about one word.** A knowledge-graph claim that rests on a single word or character.
  *Needs:* the claim points at a segment, and survives the page being re-segmented or
  re-transcribed.
- **Above the page.** What a palaeographer records above the page (the quire, the ruling pattern,
  the part of a codex made at one time) means the ladder must reach above the page too.

## The design

### Identity

A segment has an id that lasts, and **an id never moves**. A segment keeps its id when it is
reshaped, moved, re-read or re-typed.

When a page is segmented again (by a model, an import, another scholar), the new run arrives
as a **new pass** with new segments and new ids. Nothing existing is replaced or renumbered.
A person can then say "this new line is that old line". That writes a **match**: a small
record of its own, with who said so and how sure. Readings, marks and statements can then be
carried across the match onto the new segment, and the trail stays visible. **Carrying a reading or a mark
copies it; it never moves**: the original stays on the old segment, the copy is recorded as
carried across that match, and undoing the carry removes the copies. **A statement is never
copied**: a claim in the knowledge graph is carried by giving **the same claim** one more
place it rests on, so the graph never says a thing twice. A match can be many to many (one old line
became two); a reading is carried only across a one-to-one match, and Fichero says when it
did not carry. A machine may
*propose* matches; only a person accepts them.

When segments are **merged**, one id goes on and the others leave a **forwarding note**
("merged into X"). When one is **split**, its id stays on one part and a forwarding note says
where the rest went. When one is **deleted**, it leaves a forwarding note that says so, and
the delete can be undone. Forwarding notes are never removed. Following an old id to where
that ink is now is **one call** (the engine walks the notes), the same from the app, MCP and
the command line. Forwarding notes never form a loop: the walk raises if it passes 64 steps
(it never silently stops short), and a merge whose target already forwards to the source is
refused, with the reason. If the trail
ends at a delete, Fichero says "this was deleted, by whom, when", and never shows nothing.

**How this grows from what exists.** Today's shared anchor (`SourceAnchor`) stays the one way
to say *where*. A segment is a record with an id whose *place* is an anchor; today's
boxes-in-a-list become segments. Today that is **not** one scheme: a box in an OCR result
carries its own rectangle and does not use the anchor at all, and a note made by an agent has
a small anchor type of its own. Moving those onto the anchor is part of this work (see
`source.builds-on-the-anchor` in the foundation). A segment is also **not** a `NodeRegion`:
that type says where a whole *node* sits in its parent (a diary entry on its page); a segment
is one of many records on a page. They share the same way of writing a rectangle, and
nothing else. But the anchor as
built cannot yet say everything this design needs (read on disk, `models/anchors.py`: one
rectangle, which must have width and height; one polygon, which must be closed with three
points or more; no id; no baseline). **What the anchor must gain** (the point is built since:
#4925, `source.segment.shape-kinds`; its first user is the ground control point in
`maps-and-georeference.md`)**:** a point; an open path; a
baseline that can curve; more than one shape; a stretch of time. (It already has a text
angle: `rotation`. The rectangle's own rules stay as they are for rectangles; each new kind
of shape gets its own check.) Its
`granularity` word and a segment's **kind** are the same idea and become one list.

### A reference you can cite

Every segment has one stable reference that names the project, the source, the segment and
its pass. It can be pasted into a footnote, a note or another program; it opens the segment in
the app, and resolves over MCP and the command line. It is what W3C annotation and IIIF
export write. If the segment has been merged, split or deleted since, the reference follows
the forwarding notes.

### Shape

- A shape is a **point**, a **line** (open path), an **area** (closed polygon; a box is the
  simplest one), or a **stretch of time** in a recording (for video, an area *and* a stretch
  of time). A segment may have more than one shape when the ink really is in two places (a
  word broken across a line end is one segment with two shapes).
- A line of writing also has a **baseline**, which may curve, and may have a top line.
- The **box** around a shape is always worked out from the shape, never typed in.
- **Angles, said once.** A crooked scan is straightened by making a new, deskewed image of the
  page; that is an image, not a property of a shape. A shape's own **text angle** says the
  writing in it runs at an angle on that image (a note written sideways in a margin).
- Every shape names **the image (or recording) it was measured on**. Coordinates are fractions
  of that image, from the top-left. The image record carries its pixel size, a checksum, and,
  where known, its **physical scale** (so a letter's height can be given in millimetres).
  Today geometry names its image once for a whole result; an image has its pixel size and a
  `frame_status` (the engine's word on whether its frame can be trusted), and no checksum or
  scale. The checksum and scale are this design's additions to that one record, not a second
  record of image identity (`ui/reader-overlay-frame-identity.md` owns the frame rules).
- **The page region.** An image of a photographed or scanned page may carry a `page_region`
  attribute: the paper's outline (four corners or a box) in fractions of the upright image, the
  frame it was measured in, the method that found it (`vision`, `contour`, `yolo:<model>`,
  `person`), its confidence and the settings. It is not a segment: it says where the paper is so
  that Find Regions looks only there and Preview can draw it. An image without one reads as the
  whole image. Owned by `image-enhancement.md` (`image.enhance.page-crop`, #6187, #6188).

### Several images of one page

A page can have many images: the original, an enhanced one, a split half, ultraviolet,
raking light. A shape drawn on one can be shown on another only when Fichero knows how the
two images line up (the same frame; a crop; a recorded transform). If it does not know, it
says so and does not guess. This is today's rule (`ui/reader-overlay-frame-identity.md`),
kept.

A reading may be tied to the image it was read from: "this under-text was read from the
ultraviolet image".

**Lining two images up.** Just as control points tie a map to the earth, **alignment points**
tie one image of a page to another (this spot on the ultraviolet image is this spot on the
ordinary one). A few of them let every shape cross over. They have authors and certainty.

**When a page is scanned again.** A new scan is a new image. Shapes stay on the image they
were measured on. They cross to the new scan only through an alignment. Until then Fichero
says plainly which passes still sit on the old image.

### Sound and moving pictures

A recording is a source too. Its segments are stretches of time: an interview, a speaker's
turn, a sentence, a word. Everything else is the same: kinds, passes, reading orders, links,
readings (a transcript is a reading; so is a translation), hands become **speakers**, marks,
statements. A reading of a page can name the recording it is read aloud in, and a stretch of
a recording can link to the line of the page being read. This matters most where a language
lives mainly in speech.

Objects in the round (an inscription with several faces, a seal matrix, images made under
moving light) are **not yet designed**. Each face photographed is a page today. A later slice
will say how faces and light positions relate.

### The ladder, and two kinds of structure

```
collection  >  codex unit  >  quire  >  leaf  >  page (recto, verso)  >  region
            >  line or column  >  word  >  character  >  stroke
```

A **group of pages** is any set of pages taken together: a codex unit, a quire, a letter, a
case file. An **opening** (the two facing pages seen at once) is a group of two pages. A shape drawn
across an opening belongs to the opening and is resolved onto each page it touches.

- Every level is a segment with a **kind**. Kinds come from a standard list (SegmOnto's zones
  and lines, plus word, character, stroke, and the non-text kinds: picture, music, seal, stamp,
  table, table cell, diagram, map, mark, damage, blank). A project can add its own. When a
  model supplied the kind, the model's own label is kept beside the tidy one.
- Any level can be missing. Finer levels can be added later.
- How the ladder is SEEN (a child drawn and listed as its parent's child, in its region's hue) is
  owned by `segment-editor.md`, "Box colour and the segment hierarchy" (ruled 2026-10-04, #5426).
  How it is EDITED by hand (merge, knife, reassign, redraw from a baseline, word and character cuts)
  is `../ui/segment-editor.md`.
- **Physical structure** is the ladder: what is where on the object (codex unit, quire, leaf,
  page, region…). **Logical structure** is what the text is: a letter, a chapter, a diary
  entry, a legal case across several documents. Both are trees over the same segments, and a
  segment can sit in both. A letter that starts on one page and ends on the next is one logical
  unit over two physical pages.
- **Membership and order are the structure; links are cross-references.** "This text
  continues" is said in exactly one way for each case. A word broken at a line end is *one
  segment with two shapes*. Text running on across a column, a page turn or round a picture is
  a **flow**, which is simply a named reading order over those segments. The link type
  *continues* is kept for two *different* things (a letter continued in another document).
- **Page furniture** (running heads, page numbers, catchwords, quire signatures) is marked as
  furniture, so a reading of the text can leave it out and an export can put it where the
  format wants it.

### A worked case that already half exists: a diary with three days to a page

The maintainer's own project holds printed diaries with three dated entries on each page.
Today a workflow ("Diary Entries") already turns each page into **entry nodes**: each entry is
a child of its page, made from a prototype (`diary_entry`), with its date as a structured
attribute. Checked in the running app on 2026-09-19, read-only, on four entries: the tie back
to the page **exists when the page had measured word boxes** (one entry from the September
run carries `region_in_parent`: a rectangle that is the union of its words' boxes, marked
measured, method `diary-entry-word-union:apple`), and is **honestly absent otherwise** (two
entries from the August run, and one with no text, carry no region, and say why:
`bbox_basis` is `no_page_dimensions` or `none`). The engine has computed an entry's region
from its line boxes since commit `1db6c2922` (2026-08-22); entries made before that lack one. So today an entry is a node with structured
data and, at best, a rectangle; it has no lasting segment id, no polygon, and its lines and
words are not its children.

In this model that is one thing, not two:

- the entry is a **region segment** on the page (its third of the page, as a polygon), with a
  lasting id;
- it is also a **logical unit** of kind *diary entry*, made from the prototype, so it carries
  the prototype's structured attributes (date, weather, places), each of which can point at
  the words it came from;
- the lines and words inside it are its children, so its text is worked out from them;
- it still appears in the Library as the node it is today. **A segment that matters enough is
  a node**: a region can be promoted to a node (today's region promotion already does this),
  and a node made by a workflow is given its region.

Turning "three days on a page" into "three records with dates" is then one instance of a
general pattern: **find the parts, give each part its structure, keep each part tied to its
ink**. The same pattern turns a table into rows, a register into entries, a letter book into
letters, a page of glosses into gloss-and-word pairs.

### Tables and forms

A table is a segment; its cells are segments with a row, a column, how many rows and columns
they span, and whether they are a header. A cell's text is ordinary lines and words inside it.
A table-extraction tool already ships (`workflows/tools/table_extract.py`) and gives rows and
columns as data; in this model its output becomes cell segments, so the data and the ink are
tied. So a table on a page (an account book, a census return, a register, a palaeographer's table
of letterforms) **becomes a real table**: its rows and columns can be read out as data, sent
to a spreadsheet, searched by column, and each row can feed the knowledge graph (one row of a
census is one household's claims), with every cell still pointing at its ink.
A form's "label" and "filled-in answer" are two segments joined by a typed link. Ticks,
crosses and cancellation marks are **mark** segments with a state.

### Passes

A pass is a named set of segments on a source, with an author (a person, a model run, an
import). Examples: a model's proposed layout; a person's corrected layout; a second
scholar's competing layout; an imported PageXML file; the glosses; the pictures. Passes can be
shown, hidden and compared. They never overwrite each other. Two people disagreeing about
where a line ends is two passes, both kept: disagreement is data.

A pass has a maker (a person, a model run, an import), and **so does every segment in it**, and
they can differ: a person who draws one region on top of a machine's layout adds a human
segment to a machine's pass. A pass can be mixed. What counts as the record is therefore never
decided by a pass's maker alone (see the working-pass rule below and the morning file).

A segment belongs to **exactly one pass**. The same ink in two passes is two segments and a
match. A run over five hundred pages makes five hundred passes (a pass is for one source);
they carry the run's id and name, and are shown grouped by run.

One pass is the **working pass** for a source: the one the Reader, search and export use
unless told otherwise. What may become the working pass follows **the project's rule** (ruled
2026-09-19). In a *strict* project, which is how every new project starts, only a person
makes a pass the working pass: a machine's pass (from a chain run automatically, an import,
the synced folder) is there to look at and compare. In a *relaxed* project the newest pass
counts, and a person's always outranks a machine's. **Before anyone has chosen**, in either
kind of project, the newest pass is what is shown, plainly labelled as a machine's and
unchosen, so a new project is never blank; "the working pass" means the chosen one, or the
newest if none is chosen. Where nobody has chosen, **which pass is shown** follows the rule the app already has (ruled
2026-09-03 after a drawn region vanished behind a newer machine run): a pass that a person
made, **or that carries any segment a person made**, comes first; then a file's own text
layer; then the newest machine pass. Curation persists and constrains the machine. That
settles which pass is shown and used; it does **not** turn that pass's machine-made segments
and readings into a person's: each still says who made it, and in a strict project each is
still labelled unchosen until a person chooses. Which pass is working is worked out from recorded human choices and
the project's rule; it is never a flag stored on a pass, so changing the rule rewrites
nothing.

### One pass from several (DRAFT 2026-10-01, #5232; waiting for rulings, not built)

The maintainer, 2026-09-28: a page holds several results (regions from detect regions, lines and
words from Apple Vision, a VLM's transcription), "so we need to be able to get them all to one".
Since #5222 every result is a pass, so the question is how a person **composes** one pass from the
parts of several.

**What already exists, and is reused rather than rebuilt:** a pass never overwrites another
(`source.pass.never-overwrites`); "this segment is that one" is a match a machine may propose and a
person accepts (`source.segment.match-record`); across an accepted one-to-one match, readings and
marks are COPIED, each copy recorded against its match (`source.segment.carry-across-a-match`); a
person chooses the working pass (`source.pass.working`); Combine/Join works within one pass
(#5115); Merge Geometry joins a transcription to measured boxes at the result level, before the
page model.

**The proposal (each step one audited action, each undone on its own):**

1. **Compose: a new pass, made by the person, from LAYERS of existing passes.** The person picks,
   per kind, which pass supplies it: regions from pass A, lines (with their words) from pass B.
   The composed pass gets NEW segments copying those shapes, each recording the segment it was
   copied from (a match, accepted, made by the person, at certainty 1), so the lineage is the
   match record that already exists and nothing new is invented for it. The source passes are
   untouched. Lines go into the region that holds them (by containment, the same rule a
   detection's lines use); a line no region holds has none.
2. **Text: from a third pass, through matches.** Matching a transcription's lines to the composed
   lines is proposed by the machine (same order and overlap, or same order and similar length when
   the transcription has no shapes) and confirmed by the person, as any match is. Accepting a match
   carries its readings across (`carry-across-a-match`); the person can accept all the confident
   ones at once and review the rest. A line with no accepted match has no reading from that pass,
   and the page says how many.
3. **Working:** the composed pass is a person's pass, so it is shown first under the rule above; a
   person may also choose it explicitly.

Undo: compose undoes as a pass delete (`segment.pass_delete`), a carry as its own undo; nothing in
a source pass changes, so nothing there needs undoing.

**For ruling:**
- Q1. A NEW composed pass (the sources kept, as proposed), or the chosen layers copied INTO one of
  the source passes? Recommendation: new; it is what `never-overwrites` already says.
- Q2. Layers by KIND (regions / lines / words), or by hand-picked segments too? Recommendation:
  by kind first; picking single segments is Combine/Join's job, and later.
- Q3. Text alignment: confirm each match, or "accept every confident one" in one step, with a
  threshold the person can see? Recommendation: the one step, showing the count accepted and the
  ones left to review.
- Q4. A transcription with NO shapes (a VLM's plain text): match its lines by order alone, or
  refuse until it has shapes? Recommendation: by order, proposed and never automatic, with the
  mismatch named (n lines against m).
- Q5. What the Making section shows: the composed pass with its sources listed under it.

Behaviours, all [GAP] until ruled, in the list below: `source.pass.compose-from-layers`,
`source.pass.compose-carries-text-through-matches`, `source.pass.compose-keeps-its-sources`.

### Reading orders

The ladder itself has no order: which line comes third is never a property of a parent and its
children. **Every order is a named reading order**, and one, *as written*, is made with each
pass. An order belongs to a pass (its segments are that pass's); the same name means the same
thing across passes. Positions are fractions, so moving one segment changes one record.

A source has one or more **named reading orders**. Each is a sequence of segments with an
author and a certainty: the order as written; the order that reading-marks impose; the order
of a commentary. An order can nest (regions in order, lines in order inside each). "Next" and
"previous" are always asked *of a named order*.

### Links

Fichero already has four kinds of link, each with its own list of types: between notes
(`NoteLink`), between things on a canvas (`SpatialConnection`, and `CanvasItem` of kind link),
and between predictions (`PredictionLink`). This design does not add a fifth. There is to be
**one typed-link record**; a link between segments is one; the others converge on it; a line
drawn on a canvas is that record with a position. (`ui/library-view-modes.md`, #3085, owns the
canvas half; routed.)

A link joins one segment to another (on the same source or a different one). It has a
**type**, a direction, an author and a certainty. The standard types: *glosses*, *comments on*,
*answers*, *quotes*, *expands*, *reorders*, *marks* (a footnote marker to its note),
*captions* (a caption to its picture), *labels* (a form label to its answer), *continues*,
*translates*, *same as*, *names* (a label on a map to the place). A project can add types.
Links can chain to any depth (a comment on a comment on the text).

### Maps and plans

An image can carry **control points**: a point segment whose reading is a coordinate on the
earth. A few of them georeference the sheet. After that, any segment on it can be asked for
its place in the world, the sheet can be laid over a modern map, and a place name on it can
be linked to the place in the knowledge graph. Control points have authors, certainty and
versions like any other segment.

**Specified in full in `maps-and-georeference.md`** (#5120), which refines the three `source.geo.*`
behaviours below into its own: control points, the transform worked out from them, an explicit
CRS on input with WGS 84 stored (#5124), gazetteers, places over time, and the geo formats. The
three below are umbrellas that cite those refinements. They are not independent behaviours.

### On the canvas

The Library's canvas and spatial views (owned by `ui/library-view-modes.md`) lay nodes out in
space. The source model adds what can be laid out: a source, a group of pages, a page, or
**any segment** can be put on a canvas as a card showing its picture and chosen reading. A
gloss can sit beside the word it glosses; twenty instances of one sign can be spread out and
sorted by hand; the pages of a dispersed codex can be put back in order. Links drawn between
cards on the canvas **are** the typed links of this model, not a separate kind of line, and a
group made on the canvas can be kept as a logical unit. It is the same segments in another
view: nothing is copied.

### Two ways to point

Something can point at a segment **by its id** (the normal way), or at **a stretch of a
reading's text** (characters 14 to 22 of this reading of this line). The second is needed for
things finer than the segments that exist yet (a name inside a line that has no word
segments). When word segments are later made, the pointer can be moved onto them. The text of
a page is always worked out from its segments and a reading order; it is never the master
copy.

### Two people at once

An edit names the version of the segment it was made against. If the segment has changed
since (someone else reshaped it; an iPad was offline), the edit is refused and Fichero shows
what changed. Edits are never silently merged or silently lost. Editing while out of reach of
the engine (an iPad offline) is **not supported: ruled 2026-09-20.** A device must be connected
to the engine to edit; out of reach, the editors are read-only and say why. A queue of stale
edits refused one by one is no way to work.

### What is worked out from a segment

Some things are computed from a segment and its readings and can always be computed again:
its picture; search entries; **vectors** for finding similar images or text; the **words and
grammar** of a reading (tokens, parts of speech, lemmas), which are stretches of a reading.
They are kept with the segment and the reading they came from, with the model and version
that made them, and are absent, not faked, when they have not been made. (This is what
the first slice's spec called representations.)

**The first slice (2026-09, folded in from the first slice's spec).** That spec read a segment's
picture and text across the whole spine: backend → inspector (front end) → AI/MCP/CLI → tested →
exportable (the delivery rule, which `source-model.md` now holds). Its
`Representation.kind` ∈ { `image-crop`, `text`, `tokens`, `image-vector`, `text-vector`,
… (extensible: glyph-rep for no-Unicode scripts, layout-features) }. Its plan was to prove the
spine with the two **cheapest** representations on **existing** data:

1. **backend** `segment.read.representations` returning `image-crop` + `text` for a segment —
   read-only.
2. **inspector** `segment.inspector.shows-representations` — the crop + text, anchored.
3. **MCP + CLI** `segment.mcp.get` / `segment.cli.get` for `image+text`.
4. **tests** `rep-roundtrip` + `cross-surface` (HARD-GATE).
5. **export** to ALTO for that segment (now `source.format.*` in `formats-and-training.md`).

No new embedding models, no new schema beyond a representations read-view over what the
segmenter already persists. Vectors, tokens and versioned re-crops are the next slice. The
behaviours are under "Representations" in the Behaviors below.

### Statements

A knowledge-graph claim or entity mention points at a segment id (and, if needed, a stretch
of a reading), and **keeps a copy of its anchor beside the id** (ruled 2026-09-19), so its
evidence can still be shown if a segment is ever lost. Every claim that exists today has only
an anchor; it gains a segment id when its page converts (rules below), and until then the
anchor is its pointer. Because ids last, a claim survives the page being re-segmented or
re-transcribed. From a segment you can list what is said about it; from a statement you can
go to its ink.

### Versions

The first slice's spec had its own version behaviours
(`segment.rep.versioned`, `segment.inspector.version-visible`). They are the same records seen
at the level of a representation; they keep those ids and are under "Representations" in the
Behaviors below.

Every change to a segment (shape, kind, pass, order, links) is a new version of *that
segment*, with who, when and why. A segment's history can be read, compared and restored by
itself. Deleting a segment is a version too, and can be undone. Nothing is rewritten by batch.

### Its picture

Any segment can be asked for its picture: the image cut to its shape (not just its box), at a
chosen size, with or without a margin, from a chosen image of the page. For a line, also
straightened along its baseline, which is what a recogniser wants. Pictures are made when
asked for and may be cached; they are never the record.

### What a tool is given (ruled 2026-09-26, #5026; design, not built)

A vision tool may be given the whole page, the page with its boxes, a region, a line, a word, or a
single character; that flexibility is the requirement. It needs **no new vocabulary**: those sizes
are exactly the words `granularity` (and a segment's kind) already is. So what a tool is given is
**a set of segments**, plus a choice of whether the picture comes too. Nothing named "scope" or
"size" exists in the design: anything that can be said as an anchor can be said as a scope,
including a stretch of characters inside one reading. A table-extraction tool today receives one
downscaled image and a prompt and nothing else, even when the page already has a corrected
reading and boxes; the boxes matter most for a table, since the x positions of the numbers cluster
into columns and the y positions into rows, which a model gets wrong from pixels alone.

The text it is given is the reading the working pass says (see "Passes"), one line per segment in
reading order, marked by who made it, in a compact form such as
`L07 | 0.12 0.41 0.18 0.03 | person | Quibdó`, not SVG (the picture already carries the picture).
What it returns is anchored: each result names the segment ids it was read from, so a table cell
can light up its ink. When the page has no reading or boxes yet, the tool runs on the picture
alone and says so in the run log.

### Storage (the one big change)

Today all the boxes of a result are one block of data. This design needs **one record per
segment**, so the store can answer "the lines of this page", "this word's history", "every
segment in this hand". **How an existing project gets there was ruled again on 2026-09-20,
and the new ruling replaces the one of 2026-09-19:** a whole project is converted at once, in
the background, started by itself when the project opens, after a snapshot. The words move
onto segments FIRST (readings on segments, slice 8), and only then is the whole-project
conversion built, so that deleting a transcription keeps working. Converting one page as part
of its first edit (built as slice 6) stays as the engine's mechanism: it is the unit the
whole-project conversion runs for each page, and the way an edit gets ahead of it. Nothing of
this reaches the app until the whole programme is done.

### Converting a whole project: the rules (ruled 2026-09-20; design, not built)

- **It starts by itself when a project opens, and never holds the opening up.** The project
  opens and is fully usable at once; conversion runs behind it.
- **Only the running app's engine converts.** Never a migration at open (a migration still
  only adds empty tables and columns), never a script, never a second engine started for the
  job, never the command line acting on the file itself. One writer, the one that already has
  the project open.
- **Snapshot first, and proved restorable.** Before the first page converts, the engine takes a
  snapshot of the project through the snapshot code that already exists
  (`db/storage_snapshots.py`), and checks it can be read back (it opens, and its row counts
  equal the project's). No snapshot, or one that fails the check: no conversion, and the
  report says why. That snapshot is kept out of the ordinary "keep the last N" tidy-up until
  the conversion has finished and a person has seen the report.
- **Refused when the disk is short.** The engine works out what the snapshot and the new
  records need, with room to spare; if the disk cannot hold it, nothing starts, nothing is
  half done, the report says how much is needed, and it tries again at the next open.
- **The machine stays usable.** Background priority through the helper that already exists
  (`core/background_compute.py`), one page at a time, pauses between pages, gives way at once
  to anything a person is doing. Never a whole project in one transaction.
- **A page at a time, each page all or nothing.** Each page is one audited action (the slice
  6 action with no edit), in one transaction: all of that page's results become passes, or
  none do. A page that cannot convert is recorded with its reason and skipped; it does not stop
  the others, and it still reads, from its block, exactly as before.
- **It can be stopped and started, and running it twice changes nothing.** Quit the app in
  the middle and the next open carries on. Progress is not a counter that can be wrong: a
  result is converted when its marker says so, and a converted box's id follows from its result
  and its position, so converting again could only ever make the same records.
- **An edit gets ahead of the queue.** Editing a page the background work has not reached
  converts that page there and then, as part of the edit, with the same ids the background
  work would have given it.
- **A half-converted project reads the same as any other.** Every reader goes through the one
  seam (and `live_geometry`), which answers for each result from whichever store it is in. No
  reader, export, search, claim or workflow may be able to tell which pages are done.
- **A report for each project.** What converted, what could not and why, where the snapshot
  is, how long it took. Shown once, kept.
- **It is not undone; it is restored.** A converted page with no edit has nothing to undo.
  The way back from a conversion that went wrong is the snapshot, and restoring it discards
  whatever was done since: it is a safety net for a failed conversion, not an undo.
- **New results.** A machine run after conversion still writes a block today. It is converted
  by the same page action as soon as it is saved (default taken; in the questions file), until
  the tools write segment records themselves.
- **Building and testing it never touches a real project.** Every test runs on a temporary
  project made for the test. This rule is about the work, not the feature: the finished
  feature converts real projects by design, and only once the maintainer has tried the whole
  programme.

### Converting one page: the rules (built as slice 6; the unit of the above)

- **What counts as an edit.** Any action that changes a box's shape, kind, membership or order:
  what `artifact.regions_edit` does today. Adding a reading, a mark or a claim to a box does
  **not** convert its page. A new machine run does **not** convert the old boxes: it writes
  segment records for itself, and the old block stays as it is until someone edits it.
- **One action, one audit record.** When an edit converts its page, the conversion happens
  inside the edit's own action. (The earlier rule "never a page with converted records nobody
  asked for" went with the ruling of 2026-09-20: the background conversion converts every
  page.)
- **One page for each conversion.** No action converts more than one document's boxes, and no
  migration ever writes segment records. The whole-project conversion is this action, run for
  each page.
- **Every result with boxes becomes its own pass**, so nothing is lost and they can be compared
  (ruled 2026-09-20, confirming the default).
- **Undo undoes the edit and keeps the conversion** (ruled 2026-09-20, confirming the default). A converted page with no edit reads exactly as it did before, so
  keeping the records costs nothing a person can see, and it needs no hard delete and no test
  of "has anything depended on these since", which, when it said yes, would have left a
  person's first edit impossible to undo. (Today's inverse for a region edit restores the
  artifact and nothing else; used on a converted result it would leave records beside a
  restored block: two stores. That trap stays closed: the old region action and its restore
  are unreachable once a result is converted, and the block is never written again.) Ids are
  repeatable, so a true "unconvert" can be added later as its own action if it is wanted.
- **What pointed at the old boxes.** The converting action **reports** each reading, mark,
  support or claim whose rectangle matches a converted box exactly, and changes none of them
  (changed 2026-09-20). Pointing by id arrives with the anchor's own segment id
  (`source.point.anchor-names-its-segment`); until then a matching anchor is followed to its
  box at read time, storing nothing. Nothing is silently re-pointed.
- **The old block is marked as replaced**, and the permitted readers of it are listed in one
  place; any other reader raises.
- **It is detected properly**: a result counts as converted when it is marked as replaced by a
  pass, and that pass must exist (a mark without its pass raises); never when its block is
  missing, and never merely because some pass names it, since a pass can be made by hand. It
  is decided for each result, not each page: a machine run after conversion adds a new block,
  which the next edit converts. A second edit never converts the same result twice.

### Lines the segmenter missed: a check after Find Lines (added 2026-10-29, #6185; design, not built)

On the court-archive scans Kraken misses lines: a note in the margin, faint ink, writing close to the ruler or
the border. It also misses **words inside the reading order**: a line box that stops short of its last
words, a few words dropped from the middle of a line, a short line between two long ones. The owner's
direction (2026-10-29, paraphrased, with the second ruling of the same day): after Find Lines, a step
looks at the page image beside the lines that were found and says where there is writing with no line,
**and where a line's box does not cover all its words**; the dropped words inside the reading order
matter at least as much as the marginalia. It is a **check**, in the sense of `checking.md`: it proposes,
a person or the recipe decides, nothing is deleted.

**Asked in Set Up, per project.** The Prepare Images card asks "Check for missed lines and words?" with a
suggested answer from the five-page sample (`prep.setup.three-questions-suggested-from-a-sample`): yes
when the sample's Find Lines leaves over 3 % of the ink outside the line boxes on three of the five pages,
or when any sample line reads under 60 % of the page's characters per width; without a sample, yes for
handwriting and no for typescript. The answer is stored per folder like the others.

**Runs wherever a model can.** The checker is a recipe step like Read: its card lists the places it can
run (`source.onboard.model-search-says-where-it-runs-and-what-it-needs`: this Mac, the cloud provider
of a cloud model, a cluster, Hugging Face Jobs), the project's and the app's places cap it
(`source.onboard.places-cap-projects`), and the per-step override chooses among them
(`source.onboard.step-choice-overrides-the-pick`). Its default is the Read step's own place and, when
the Read step's model is a vision model, the same model; otherwise the local vision model. No new runner
and no new placement rule: the checker goes where the reader goes.

**Who looks.** A vision model is given the page image (the working rendition, `image.enhance.working-rendition-once`)
with the found lines drawn on it, and the same lines as a compact list with each line's reading where
there is one, and answers with two kinds of box: text that has no line, each with a word of reason
(`marginal note`, `faint ink`, `near the ruler`, `near the border`, `between lines`), and **a line whose
box or reading misses words** (`dropped words`, with the words it sees that the reading lacks and the
extent the box should have). A no-line box becomes a **proposed line segment** in a new pass named for
the checker (`source.segment.rerun-is-new-pass`), with `confidence` and `proposed: true`; a dropped-words
answer becomes a **proposed correction of the existing line**: its box widened to the extent the model
gives (the shape the existing correct-line route writes, `segments_correct_line`) and a re-read of that line queued, shown in the Check
lens beside the old reading. The person's accept or redraw is a verdict
(`source.check.verdict-recorded`) and the accepted line, or the widened line and its new reading,
enters the working pass. Where the model answers that most of the page is unlined, it proposes **a page-level read** instead
(`read-a-page`, then `tie-text-to-lines`), and the recipe offers that in one press.

**Scoped first, free, by two measures.** Before any model is called, the engine measures with no model:

1. *Ink outside the boxes* (lines missed): the page's ink mask (the dark pixels of the contrast
   rendition, or the original) minus the union of the line boxes grown by a margin, as a fraction of all
   ink. Pages over the threshold (default 3 %, set per project) are **under-segmented**.
2. *Words dropped inside a line*, two signals, each named for what it needs:
   - **ink the words do not cover**, when the Apple Vision word pass ran on the page
     (`source.words.packed-per-line`): the ink inside a line box minus the union of that line's word
     boxes grown by a margin, as a fraction of the line's ink; a line over 15 % is a **dropped-words
     candidate**. It needs the word boxes and nothing else.
   - **characters against width**, when the line has a reading: the reading's character count per
     1,000 px of box width against the page's median; a line under 60 % of the median, or a line whose
     reading ends more than one word's width short of the box's right edge (the last word's box, when
     the words ran), is a dropped-words candidate. It needs a reading, so it runs after Read on the
     sample and on every page as readings arrive, and is honest that it finds nothing on an unread page.

Pages with an under-segmented figure or any dropped-words candidate are the step's default scope; the
Set Up card shows how many pages that is, and the person can widen it to every page or narrow it to a
selection. Both figures are written on the page and the line so the Check lens can sort by them.

**Cost first.** The step is priced before it runs like every cloud step (`source.onboard.estimate-before-start`):
pages in scope times the model's listed rate for one image and a short answer; free when the model is
local. The sheet says the count, the model and the figure, and the basis.

**Never twice.** A page already checked by the same model with the same lines and the same image is
not sent again: the result is keyed by model, rendition hash and the hash of the line list, and a later
run reuses it (owner ruling 2026-10-25, #6127; `never-rerun-a-model-pass`). A changed line list is a new
input and may be checked again.

**Corrections train the segmenter.** An accepted or redrawn proposed line is a person's line in the
working pass, so it enters the Kraken training set like any other (`training/kraken_set.py`,
`formats-and-training.md`), and the pages it came from are the ones that teach the segmenter what it
missed. A rejected proposal is a verdict too and never trains.

### Finding segments across a project

"Every line in hand B", "every instance of this sign" and a search result that lands on a
segment are one more leg of the one search response (`ui/search.md` owns search; routed), not a
separate segment search.

## Behaviors (every one is **[GAP]**: designed, not built; each cites its issue on milestone `source-model`, 322)

Identity and versions
- `source.image.page-region` — **[OK]** (#6187; built 2026-10-29: document metadata `page_region`, `recipes/page_crop.py`) a page image may carry a `page_region` attribute (outline in fractions of the upright image, frame, method, confidence, settings); every shape measured inside it is still stored in the whole image's fractions, so geometry never changes shape when the region is added or redrawn. Defined in `image-enhancement.md`; test: `tests/unit/media/test_find_page.py`.
- `source.segment.check-lines.asked-in-set-up-per-project` — **[PARTIAL]** (#6185; owner 2026-10-29) the Prepare Images card asks "Check for missed lines and words?" per project and folder, suggested yes when the five-page sample's Find Lines leaves over 3 % ink outside on three of five pages or any sample line reads under 60 % of the page's characters per width, else no; the answer switches the step on in the Start plan (`prep.setup.what-runs-by-itself`).
  Was tagged GAP. Built: the question (`check_missed_lines` in `fichero-server/src/fichero_server/recipes/stages.py`) and its suggestion from ink outside the lines on three of five sample pages (`fichero-server/src/fichero_server/recipes/prepare_suggest.py`). Tests: `fichero-server/tests/unit/recipes/test_prepare_answers_per_folder.py::test_the_sample_suggests_check_missed_lines_when_three_of_five_leave_ink_outside_the_boxes`. Not built: the characters-per-width test (the suggestion's own words say so), and any step for the answer to switch on (`git grep check_missed_lines -- fichero-server/src fichero/fichero` finds those two files only).
- `source.segment.check-lines.runs-where-the-reader-runs` — **[GAP]** (#6185; owner 2026-10-29) the checker is a recipe step with the same placement as every other: its card lists this Mac, a cloud provider, a cluster and Hugging Face Jobs as `where_it_runs` does, the app's and the project's places cap it, the per-step override chooses, and the default is the Read step's place and (when that model is a vision model) its model, else the local vision model; a project capped to this Mac sends nothing out and says so.
- `source.segment.check-lines.ink-outside-measured-free` — **[PARTIAL]** (#6185) after Find Lines, with no model, each page records the fraction of its ink outside every line box (grown by a margin); pages above the project's threshold (default 3 %) are under-segmented and are the check's default scope; the count is shown in Set Up and the figure sorts the Check lens.
  Was tagged GAP. Built: the measure itself, `outside_share` in `fichero-server/src/fichero_server/recipes/prepare_suggest.py` (3 %, lines grown by a rim), worked out on the five sample pages for the Set Up suggestion. Tests: `fichero-server/tests/unit/recipes/test_prepare_answers_per_folder.py::test_ink_outside_the_line_boxes_is_the_missed_lines_figure`. Not built: recording the figure on every page after Find Lines, the check's scope, the count in Set Up and the lens sort.
- `source.segment.check-lines.dropped-words-measured-free` — **[GAP]** (#6185; owner 2026-10-29) with no model, each line records two figures where their inputs exist: the fraction of the line's ink that its Vision word boxes (grown) do not cover, when the word pass ran (`source.words.packed-per-line`); and the reading's characters per 1,000 px of box width against the page's median, plus whether the reading ends more than a word's width short of the box, when the line has a reading. A line over 15 % uncovered ink, under 60 % of the median, or ending short is a dropped-words candidate and puts its page in scope; a page with neither words nor readings records nothing and is scoped by ink-outside alone. On a fixture line whose box covers four of six words both figures flag it.
- `source.segment.check-lines.model-proposes-missing-lines` — **[GAP]** (#6185, #5404) a vision model is given the working rendition with the found lines drawn on it and the line list with readings, and answers with boxes of text that has no line, each with a reason (marginal note, faint ink, near the ruler, near the border, between lines); each box is a proposed line segment in a new pass named for the checker, with confidence; accept or redraw is a verdict and the accepted line joins the working pass; a page the model calls mostly unlined is offered a page-level read (`read-a-page`, `tie-text-to-lines`) in one press.
- `source.segment.check-lines.model-proposes-dropped-words` — **[GAP]** (#6185; owner 2026-10-29) the same answer names lines whose box or reading misses words (`dropped words`, the missing words, the extent the box should have); each becomes a proposed correction of that line (its box widened as the existing correct-line route does) with a re-read of the widened line queued on the Read step's model, shown in the Check lens beside the old reading; accept is a verdict that puts the widened line and the new reading in the working pass; reject keeps the old line and never trains. On the four-of-six fixture the proposal widens the box over the two missed words.
- `source.segment.check-lines.cost-shown-first` — **[GAP]** (#6185) the step is priced before it runs: pages in scope times the model's rate for one image and a short answer, free when local; the sheet shows the count, the model, the figure and its basis, and the scope can be widened to every page or narrowed to a selection.
- `source.segment.check-lines.never-twice` — **[GAP]** (#6185, #6127) a page already checked by the same model with the same rendition hash and the same line list is not sent again; the stored answer is reused; a changed line list is a new input.
- `source.segment.check-lines.corrections-train` — **[GAP]** (#6185, #5513; owner 2026-10-29) an accepted or redrawn proposed line, or an accepted widened line, is a person's line in the working pass and enters the Kraken training set like any other; the segmenter trains on this Mac, on Hugging Face or on a cluster through Slurm (ACENET) through the existing training places and no separate mechanism (`../compute/training-and-evaluation.md`: `training.place.compared`, `training.place.slurm`; `prep.train.runs-locally-or-on-hugging-face` is the page finder's twin); a rejected proposal is a verdict and never trains.
- `source.segment.lasting-id` — **[OK]** (#4921; pinned by `tests/unit/api/test_segments_write_actions.py::TestLastingId::test_create_read_back_engine_made_id_client_id_refused`) a segment keeps its id through move, reshape, re-read and
  re-type, and an id is never given to another segment.
- `source.segment.rerun-is-new-pass` — **[OK]** (#4921; pinned by `tests/unit/api/test_segments_write_actions.py::TestPassesNamedAuthoredNeverOverwrite::test_two_passes_keep_separate_segments_second_touches_no_row_of_first`) segmenting a page again adds a pass; nothing existing
  is replaced or renumbered.
- `source.segment.carry-across-a-match` — **[OK]** (#4922; pinned by `tests/unit/api/test_segments_matches_forwarding.py::TestCarryAcrossAMatch::test_one_to_one_carry_copies_reading_and_annotation_names_the_match`) across an accepted one-to-one match, readings and
  marks are copied (never moved) to the new segment, each copy recorded against the match; a
  statement is never copied: the same claim gains one more place it rests on;
  undoing the carry removes the copies; a match that is not one-to-one carries no reading and
  says so.
  Route: `POST /api/segments/carry`.
- `source.segment.versioned-alone` — **[OK]** (#4923; pinned by `tests/unit/api/test_segments_versions.py::TestVersionedAlone::test_three_updates_leave_three_versions_and_touch_nothing_else`) one segment's history can be read, compared and restored
  without touching others.
  Built: a segment's state comes back by one path, its `SegmentVersion` rows (each a copy of the segment as it
  was before a change). `segment.restore_version`, the undo of an update, `segment.unmerge` and `segment.unsplit`
  each write a new version equal to the old one, so a version number never goes back. An inverse carries ids and
  version numbers and takes no shape from the audit record
  (`fichero-server/tests/unit/api/test_segments_versions.py::test_a_blanked_audit_before_still_restores`). The
  `audit_id` on a version or forwarding row is the id of the audit row of the action that wrote it
  (`::test_update_writes_a_version_whose_audit_id_resolves`, `::test_merge_writes_forwarding_rows_whose_audit_id_resolves`).
  Built, app half (#5163): the Inspector's Making section at segment level lists each kept version
  with what the change after it did, and Restore sends `segment.restore_version` checked against
  the version read, with ⌘Z (`fichero/fichero/Models/SegmentHistory.swift`,
  `fichero/fichero/Views/Inspector/Source/Sections/InspectorSegmentMakingSection.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`,
  `testALinesHistoryShowsWhatEachChangeDidAndRestoreSendsTheCheckedCall`). Not built, app half
  (#5163): comparing two versions side by side.
  Route: `GET /api/segments/{segment_id}/versions`.
- `source.segment.audit-carries-no-text` — **[OK]** (#4922, #4923; pinned by `fichero-server/tests/unit/api/test_segments_matches_forwarding.py::test_no_action_audit_payload_contains_reading_text` and `fichero-server/tests/unit/api/test_segments_versions.py::test_update_and_restore_version_audit_payloads_carry_no_reading_text`) the audit record of a segment action holds ids, kinds, version
  numbers and shapes, and never the text of a reading; a typed `reason` or `note` longer than 200 characters is
  refused (`::test_a_note_over_200_characters_is_refused`). The record sits inside the tamper-evident chain, which
  a purge cannot reach; an audited record holding a researcher's own words was ruled out on 2026-09-27
  (`source-model.md`, "Slice plan").
- `source.segment.delete-is-undoable` — **[OK]** (#4923; pinned by `tests/unit/api/test_segments_versions.py::TestDeleteIsUndoable::test_delete_then_undo_restores_the_segment_and_what_pointed_at_it`) a deleted segment can be brought back with everything
  that pointed at it.
  **Its places in reading orders (2026-09-28):** a delete takes the segment's entries out of every
  order -- no row is left for export, flows, neighbours, the next/previous walk or the Reader to meet --
  and its undo writes the SAME entries back (id, position, level), so it returns to its place, a
  person's reordering included; the undo of a create and its redo go the same way
  (`test_imported_page_draws_its_boxes.py::test_a_deleted_region_leaves_the_order_and_its_undo_puts_it_back_in_its_place`,
  `::test_a_line_drawn_inside_a_region_is_that_region_s_line_in_its_order_and_one_undo_takes_both`).
  **The same for merge and split (2026-09-28):** a merge takes the absorbed segments' entries out and
  its undo (`segment.unmerge`) writes the same rows back -- the PAGE export's `<ReadingOrder>` names one
  region fewer, then the same ones again
  (`::test_a_merge_takes_the_absorbed_segment_out_of_the_order_and_its_undo_puts_the_same_row_back`);
  a split's new parts, which had NO entry, follow the line they were cut from at its level in every
  order holding it, and `segment.unsplit` takes them out with the parts
  (`::test_a_split_line_s_new_part_follows_it_in_the_order_and_its_undo_takes_the_part_out`).
  `segment.carry` retires no segment (it copies readings and annotations onto a matched one), so it
  has no entries to move.

Shape and images
- `source.segment.shape-kinds` — **[OK]** (#4925 closed; `fichero-server/tests/unit/models/test_anchor_shapes.py::TestEachKindStoresAndReadsBack`) a segment's shape is a point, a line, an area or a stretch of
  time; it may have more than one.
  Built: `SourceAnchor.shapes` (`fichero-server/src/fichero_server/models/anchors.py`, `AnchorShape`)
  is a list of shapes of five kinds: `rect`, `polygon` (closed, three points or more), `path`
  (open, two points or more), `point` (exactly one) and `time` (seconds on the recording the
  anchor's `media_ref` names; no points and no box). The kinds are a closed set and each has its
  own check; the rectangle's checks (`validate_rect`) are the ones it had. `shapes` is optional, so
  an anchor stored without it reads and means what it did. With shapes present, `rect` is the bound
  of the area shapes, worked out by the engine; a lone point gives no `rect`, and a `rect` sent
  beside shapes it disagrees with is refused. Tests: `fichero-server/tests/unit/models/test_anchor_shapes.py`
  (`TestAnAnchorSavedBeforeThisSliceMeansWhatItMeant`, `TestTheRectangleRulesDoNotLoosen`,
  `TestTheRefusals`).
- `source.segment.box-is-derived` — **[OK]** (#4921; pinned by `tests/unit/api/test_segments_write_actions.py::TestBoxIsDerived::test_bbox_columns_match_anchor_for_rect_and_polygon_supplying_them_is_refused`) the box is worked out from the shape and cannot be edited
  apart from it.
- `source.segment.curved-baseline` — **[OK]** (#4925 closed; `test_segment_pictures.py::TestATiltedLineIsLevelledOnItsBaseline`) a line's baseline can curve; direction can follow it.
  Not built: a baseline's kind (Kraken's three: baseline, topline, centerline), planned for #4925
  as `baseline_kind` on the segment; `git grep baseline_kind` finds nothing under `fichero-server/src` or `fichero/fichero`.
  Built, app half (#5163; also `source.segment.shape-kinds`): a line is drawn as its outline with
  its baseline, on an image page and on a PDF page, and the Inspector's Making section says
  "Curved baseline, N points" or Straight (`fichero/fichero/Models/SegmentShapes.swift`,
  `fichero/fichero/Views/Preview/ImageViewer/Regions/ShapeDrawing.swift`,
  `fichero/fichero/Views/Preview/PDFViewer/PDFShapeAnnotations.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`,
  `testALinesOutlineAndBaselineAreDrawnAsThemselvesAndReshapeSendsTheCheckedUpdate`,
  `testAPDFPageDrawsALinesOutlineAndBaselineAsThemselves`,
  `testReshapingABaselineSendsItAloneAndTheRefusalsHold`). Reshaping is `source.editor.reshape` in
  `segment-editor.md`.
- `source.segment.names-its-image` — **[OK]** (#4919; pinned by `tests/unit/api/test_segments_route.py::TestNamesItsImage::test_every_segment_names_the_results_rendition`) every shape names the image it was measured on; the image
  has a size and a checksum.
- `source.segment.no-guessing-across-images` — **[PARTIAL]** (#4926) a shape is shown on another image of the page
  only through a known alignment; otherwise Fichero says it cannot.
  **Partly built 2026-09-28 (#5122):** for a segment's place in the world, a shape on another image is
  carried through a recorded crop and refused with the reason otherwise
  (`fichero-server/tests/unit/api/test_gcps_on_another_image.py::test_a_label_on_a_turned_image_is_refused_not_guessed`). Drawing a shape on another image in
  the Source view is not built.
- `source.segment.picture-by-shape` — **[OK]** (#4925 closed; `test_segment_pictures.py::TestAShapeIsMaskedNotBoxed`) any segment's picture can be had, cut to its shape, from
  a chosen image, at a chosen size; a line's can be straightened.
  Built: `fichero-server/src/fichero_server/media/segment_pictures.py` (`segment_picture`), served by
  `GET /api/segments/{segment_id}/picture` with `size`, `margin`, `straighten` and `mask`
  (`fichero-server/src/fichero_server/api/routes/document/segment_pictures.py`). The engine may be
  on another machine, so the route answers with the picture and never with a local path. The
  picture is cut from the image the anchor's `rendition_id` names and is refused with
  `RegionCropUnavailable`, the region cropper's own refusal
  (`fichero-server/src/fichero_server/media/region_crops.py`), when that image is missing or is not
  the one in hand; a segment that is only a stretch of time has no picture; a size past the limit
  is refused. Tests: `fichero-server/tests/unit/api/test_segment_pictures.py::TestTheRefusals`.
  Not yet: `fichero-server/src/fichero_server/workflows/tools/economy_htr.py` (`crop_line_strips`)
  still cuts padded rectangles from Apple Vision's line boxes inside the HTR tool, before any
  segment row exists. It is replaced by `segment_picture` when that tool reads segments, not before
  (corrected 2026-09-26, #5045; its tests are `fichero-server/tests/unit/workflows/test_economy_htr.py`).
  Built, app half (#5163): the Segments pane's Strip and Grid and the Inspector show the engine's
  cut of the segment, through one service (`fichero/fichero/Services/SegmentPictureService.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`,
  `testAStripCellsPictureIsTheEnginesCutOfTheLine`).

Giving a tool a piece of a page (#5026)
- `source.tool.scope-is-a-segment-selection` — **[PARTIAL]** (#5026) what a tool is given is a set of
  segments, not a size word: a page, a page with its boxes, a region, a line, a word and a
  character stretch of one reading are all "some segments", and any anchor is expressible as a
  scope. There is no second list of sizes beside `granularity`.
  **Built 2026-09-28 (bugs lane, slice 1):** `fichero_server/tool_context.py::tool_context(db, page, segment_ids)`
  takes a page or any set of segments (a region brings the lines inside it) and gives one compact
  line per segment, `id | x y w h | maker | text`
  (`fichero-server/tests/unit/workflows/test_a_tool_is_given_the_pages_reading.py::test_the_whole_page_is_every_line_with_its_box_and_maker`,
  `::test_a_region_brings_only_the_lines_inside_it`). **Still PARTIAL:** only Extract Table uses it
  (`::test_extract_table_sends_the_lines_with_the_picture`), on the whole page; no caller passes a
  selection yet, and a character stretch as a scope is open question (2).
- `source.tool.picture-is-optional-and-separate` — **[GAP]** (#5026) whether the picture comes with
  the text is a choice made on its own, not implied by the scope. A job on one character or one
  word gets the picture cut to the shape (`segment_picture(..., mask=...)`, which already does
  this, `source.segment.picture-by-shape`), not its box.
- `source.tool.text-follows-the-working-pass` — **[PARTIAL]** (#5026) the text a tool is given comes from
  the working pass (`source.pass.working`), marked by its maker, a person's corrected line
  outranking a machine's; the builder never invents a second answer to "which reading counts".
  **Built 2026-09-28 (slice 1):** the lines are `document_text`'s own spans, so the counting reading
  of the working pass in reading order; a person's correction is what the tool reads, marked
  `person` (`fichero-server/tests/unit/workflows/test_a_tool_is_given_the_pages_reading.py::test_a_persons_correction_is_what_the_tool_reads_and_is_marked_as_a_persons`).
  The maker mark (open question 3) is `provenance_kind` written as person / agent / machine /
  file / unrecorded, from the server-set `provenance_kind`, never `created_by`
  (`::test_a_machine_reading_is_marked_machine_though_a_person_started_the_run`).
  **Slice 2 (2026-09-28):** it is the ONE page-context builder. Extract Table, Transcribe Review,
  Analyze, Describe and Convert are given it when nothing is wired in, and transcribe_review's own
  `_existing_transcription_context` is gone
  (`fichero-server/tests/unit/workflows/test_every_page_reading_tool_is_given_the_page.py`, one
  captured model call per tool). Left out on purpose: Transcribe and Handwriting (an independent
  reading must not be primed with the one it may be compared against), Detect Regions and Layout
  (they make geometry, and given the page's boxes would echo them), Classify Script (a property
  of the ink's look), and the picture tools. **Still PARTIAL:** a page with no segments is given
  its page text, else its newest transcription, as one block with no boxes -- there is no pass to
  follow there.
- `source.tool.results-name-their-segments` — **[PARTIAL]** (#5026; Extract Table in rows-as-JSON style asks for `row_segments` and keeps only ids that are segments of the page: `fichero-server/tests/unit/workflows/test_tool_results_name_their_segments_to_spec.py`; owed: the other tools and styles, a cell's own lines rather than a row's, and the table becoming cell segments) a tool's result names the segment
  ids it was read from (a table cell names its lines), so the output is anchored instead of
  free text that must be matched back; this is what `Tables and forms` means by a table becoming
  cell segments, and it changes what a tool RETURNS.
- `source.tool.budget-reports-itself` — **[PARTIAL]** (#5026) a whole page at word granularity is
  large; the builder states how much it is sending and, if it must send less, what it left out.
  It never truncates silently: a tool that quietly did a smaller job than it was asked to is worse
  than one that refused.
  **Built 2026-09-28 (slice 1), the first half:** the builder states what it sends (lines,
  characters, the pass) in the engine log and in the prompt, and a page with no reading says the tool
  works from the picture alone (`fichero-server/tests/unit/workflows/test_a_tool_is_given_the_pages_reading.py::test_a_page_with_no_reading_says_the_tool_works_from_the_picture`).
  It sends everything; there is no limit yet (open question 1), so nothing is left out.

Structure
- `source.segment.one-primitive` — **[OK]** (#4921; pinned by `tests/unit/api/test_segments_write_actions.py::TestOnePrimitiveOpenKinds::test_region_line_word_picture_all_segments_unknown_kind_roundtrips_kind_raw_kept`) every level of the ladder, and every non-text thing, is a
  segment with a kind.
- `source.segment.layout-model-kinds-mapped` — **[GAP]** (#6749; owner 2026-11-19) the regions step labels regions with SegmOnto zone types: a model trained on SegmOnto (a YALTAi YOLO model trained on the LADaS data) is offered beside `yolo-doclaynet-11n` for historical documents, and a DocLayNet-trained model's own labels (Text, Title, Section-header, Table, Picture, Page-header …) are mapped to the nearest SegmOnto zone by one table, the model's own label kept in `kind_raw`; a label with no SegmOnto counterpart stays unmapped and is shown as such, never guessed; test_layout_labels_to_segmonto.py. Region metadata (a note and free key/value fields on a region) is its own line once the owner has chosen, see the representations items under Open questions.
- `source.segment.open-kinds` — **[OK]** (#4921; pinned by `tests/unit/api/test_segments_write_actions.py::TestOnePrimitiveOpenKinds::test_region_line_word_picture_all_segments_unknown_kind_roundtrips_kind_raw_kept`) kinds come from a standard list a project can extend; a model's
  own label is kept beside the tidy kind.
  Not built: `ANCHOR_GRANULARITIES` (`fichero-server/src/fichero_server/models/anchors.py`, eighteen
  words) as the seed of the one kinds list, with SegmOnto's zone and line names added to it as data
  (planned for #4925). No code reads it: `git grep ANCHOR_GRANULARITIES` finds its definition and its
  export only. The types a region can be set to come from
  `fichero-server/src/fichero_server/llm/layout_labels.py` (DocLayNet's labels, each with its
  SegmOnto zone) and from the labels the page's segments carry.
- `source.segment.levels-optional` — **[OK]** (#4927; pinned by `fichero-server/tests/unit/api/test_segment_levels_optional_to_spec.py::test_source_segment_levels_optional__words_added_under_a_line_change_nothing_of_the_line_or_its_region`) any level may be absent; adding word segments under a
  line changes no id, shape or reading of the line or its region.
- `source.segment.physical-and-logical` — **[GAP]** (#4927) a segment can sit in the physical ladder and in a
  logical unit that crosses pages or documents.
- `source.segment.flow` — **[PARTIAL]** (→ #4930; reading straight through is **[GAP]** → #5090) text
  that continues across a column, page or picture is a named reading order and reads straight
  through. **Recorded, not read.** A flow's entries may name segments of another pass
  (`fichero-server/tests/unit/api/test_reading_orders.py::TestPlacingWritesOneRow::test_a_flow_may_cross_passes`),
  and an ordinary order correctly refuses a foreign segment
  (`::test_a_segment_of_another_pass_is_refused_outside_a_flow`) — that distinction is deliberate.
  **Continuing a flow onto a page (2026-09-28, bugs lane):** `GET /api/reading-orders/flows/onto/{page}`
  offers the live flows that end on an EARLIER page of the same source, nearest first, and those on
  a source a project shares with it (marked "same project"); a flow already reaching the page, a
  non-flow order and a deleted one are not offered; flows on pages the caller may not read are
  withheld and counted
  (`fichero-server/tests/unit/api/test_flows_that_could_continue_onto_a_page.py::test_a_flow_ending_on_an_earlier_page_is_offered_nearest_first`,
  `::test_a_flow_on_a_source_the_page_shares_a_project_with_is_offered_and_marked`,
  `::test_a_flow_on_a_page_the_caller_may_not_read_is_withheld_and_counted`). The app half (adding
  the page's segments with `reading_order.place`) is archive's.
  But `document_text` draws its rows from ONE pass and then keeps only the ordered ids it holds, so
  a cross-pass continuation is still **left out** of the derived text by the same filter that
  legitimately drops a deleted line (#5090).
  **No longer silently, from 2026-09-27**: every segment a named order names and the text does not
  contain is reported on `DerivedText.omitted` with a reason — `other_pass` (and the pass that holds
  it), `deleted`, `furniture` or `unknown` — so a shortened transcription and a complete one are
  different answers, pinned by
  `test_document_derived_text.py::TestWhatAnOrderNamesAndTheTextDoesNotHold::test_a_deleted_line_and_a_missing_continuation_no_longer_look_the_same`.
  Still `[GAP]` for the reading itself: a flow that reads its other passes needs a decision about
  what the response's `pass_id` and the `page_content` cache then mean, which #5090 sketches and
  nobody has ruled on. Silent shortening of a transcription is the worst failure this programme has,
  because nothing looks wrong; this makes it loud without guessing the ruling.
  Built, app half (#5160): the order picker makes a flow (New Flow…), Next off a page's last line
  opens the next page of the flow, and Continue a Flow Here places this page's segments at the
  flow's end as one undoable step (`fichero/fichero/Views/Components/ReadingOrderPicker.swift`,
  `fichero/fichero/Services/ReadingOrderService.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`,
  `testTheOrderPickerListsNamedOrdersAndAFlowWhoseNextOpensTheNextPage`,
  `testAFlowFromAnEarlierPageIsOfferedAndContinuingItPlacesThisPagesSegmentsAtTheEnd`). The owner
  has not tried it (`source.editor.orders.a-flow-is-made-and-followed-across-pages` in
  `segment-editor.md`).
- `source.segment.furniture` — **[OK]** (#4927; pinned by `fichero-server/tests/unit/api/test_segment_furniture_to_spec.py`, marked through `segment.update`, left out of the derived text, undoable) page furniture is marked, and a reading can leave it out.
- `source.segment.table-cells` — **[PARTIAL]** (#4928) a table's cells are segments with row, column, spans and
  header kind. **Cells are segments on import since 2026-09-27**, found by a real file: a
  Transkribus parish register's 172 `TableCell`s were being skipped, which re-parented every line
  to the table and made the page impossible to export (the schema forbids a line directly under a
  table). A cell is now read as a `region` — what PAGE 2019 says a cell is, a `TextRegion` with a
  `TableCellRole` — with `row`, `col`, `rowSpan` and `colSpan` kept in `foreign`, pinned by
  `test_transkribus_real_files.py::TestATablePageWithCells::test_the_cells_are_read_as_regions_and_keep_their_place`.
  Still owed: the model has NO fields for row, column, span or header — they ride in `foreign`
  because inventing them in a format reader would decide this behaviour for the whole model — and
  **header-ness is not captured at all**, because the 2013 files carry none.
  Built, app half (read-only, #5168): the Inspector's path and the Segments pane's rows name a cell
  by its place, counted from 1 ("Cell, Rows 3–4, Column 1"), from the cell the engine serves on the
  segment (`InspectorPath.name(of:)`, `fichero/fichero/Models/InspectorPath.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`,
  `testATableCellIsNamedByItsRowAndColumnInThePathAndTheRows`, on a real Transkribus table page).
  Not built: drawing a table or a cell (`source.table.is-a-segment`, #5168).

Tables, forms and marks — the paragraph "Tables and forms" above, tagged 2026-09-27 so the
pipeline tracks what it promises (#4928). It had one tagged behaviour and seven claims.
- `source.table.is-a-segment` — **[PARTIAL]** (#5168, #4928) a table is a segment. True on import: PAGE's
  `TableRegion` is read as a `table`-kind segment, pinned by
  `test_transkribus_real_files.py::TestATablePageWithCells::test_the_page_round_trips_and_loses_nothing`
  (the table survives a write and a re-read). No editor verb draws one yet.
- `source.table.cell-text-is-lines` — **[PARTIAL]** (#4928) a cell's text is ordinary lines and words inside it.
  True on import: every line of a real table page has a CELL as its parent, never the table,
  pinned by `test_transkribus_real_files.py::TestATablePageWithCells::test_every_line_has_a_legal_parent`.
  Partial because import is the only path that makes cells; the extractor below does not.
- `source.table.extraction-makes-cells` — **[GAP]** (#4928) the table-extraction tool's output becomes cell
  segments, so the data and the ink are tied. Today `workflows/tools/table_extract.py` returns
  rows and columns as DATA with no segment ids, so a value in its output cannot be traced to the
  ink it came from — the untied state this behaviour exists to end.
- `source.table.reads-out-as-data` — **[GAP]** (#4928) a table's rows and columns can be read out as data,
  sent to a spreadsheet and searched by column. Nothing assembles cells into rows and columns yet;
  it needs the cell fields `source.segment.table-cells` still owes.
- `source.table.row-feeds-the-graph` — **[GAP]** (#4928) each row can feed the knowledge graph (one row of
  a census is one household's claims), with every cell still pointing at its ink. The account book
  and the census return are the maintainer's named cases, and this is the behaviour that makes
  them worth having as tables rather than as text.
- `source.form.label-and-answer` — **[PARTIAL]** (#4928) a form's label and its filled-in answer are two
  segments joined by a typed link. The vocabulary already carries it — `labels` and `answers` are
  both built-in link types (slice 10) — and links between two segments are recorded and read both
  ways. What is missing is anything that recognises a form or proposes the link.
- `source.segment.mark-with-state` — **[OK]** (#4928; pinned by `tests/unit/api/test_segment_mark_state_to_spec.py::test_source_segment_mark_with_state__a_segment_starts_unmarked_takes_one_mark_and_undo_clears_it`) ticks, crosses and cancellation marks are `mark`
  segments with a state. Ruled 2026-10-17: a segment carries **one** mark, `mark_state`, one of
  `ticked`, `crossed`, `struck` or `none` (the default). It is set only through `segment.update`
  (so it is versioned, audited and undone like any other field), it is additive (a segment with no
  mark reads exactly as before), and it is exported wherever the target format has a place for it.
- `source.segment.node-has-its-region` — **[GAP]** (#4927) a node made from part of a page (a diary entry, a
  letter, a register entry) is a segment of that page with a shape, never structured data
  with no tie to its ink.
- `source.segment.structured-from-prototype` — **[GAP]** (#4927) a segment can be made from a prototype and carry
  its structured attributes; each attribute can point at the words it came from.
- `source.segment.table-as-data` — **[GAP]** (#4928) a table segment can be read out as rows and columns of data
  in which every cell still points at its segment.
- `source.segment.marks-have-state` — **[OK]** (#4928; pinned by `tests/unit/api/test_segment_mark_state_to_spec.py::test_source_segment_marks_have_state__a_value_outside_the_four_is_refused`) a tick, cross or cancellation is a segment with a state. Same field and rules as `source.segment.mark-with-state`; a value outside the four is refused.

Passes, orders, links
- `source.pass.named-authored` — **[OK]** (#4921; pinned by `tests/unit/api/test_segments_write_actions.py::TestPassesNamedAuthoredNeverOverwrite::test_two_passes_keep_separate_segments_second_touches_no_row_of_first`) segments live in named passes, each with an author; passes
  can be shown, hidden and compared.
  Built, app half (#5156, #5149): the Inspector's Making section at page level lists the page's
  passes, an imported one with its file, format and what it holds, and offers Show Original
  (`fichero/fichero/Models/InspectorMaking.swift`,
  `fichero/fichero/Views/Inspector/Source/Sections/InspectorMakingSection.swift`). Tests:
  `fichero/Tests/Unit/general/Models/InspectorMakingTests.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`
  (`testTheImportedPageSaysHowItWasMadeAndShowsItsOriginal`). Not built, app half (#5156):
  comparing two passes side by side (`git grep -n -i -E 'comparePasses|PassCompare' -- fichero/fichero`
  finds nothing). Which pass is shown is `source.editor.pass-shown-is-picked` in
  `segment-editor.md`.
  Route: `POST /api/segments/passes`.
- `source.pass.never-overwrites` — **[OK]** (#4921, #4993; pinned by `tests/unit/api/test_segments_write_actions.py::TestPassesNamedAuthoredNeverOverwrite::test_two_passes_keep_separate_segments_second_touches_no_row_of_first`) two layouts of one page are two passes, both kept.
  Built (#4993, closed; "Re-running a vision tool on a hand-edited page fails the run instead of saving a new result"): a
  rerun on a page a person has edited saves a new result and leaves the edited rows alone; the match that picks a
  result to overwrite skips converted ones (`fichero-server/src/fichero_server/workflows/tools/vision_base.py`). Tests:
  `fichero-server/tests/unit/api/test_segment_corrections_survive_a_rerun.py::TestARerunOnAnEditedPage`
  (`test_the_image_path_saves_a_new_artifact_and_leaves_the_edited_rows_alone`,
  `test_a_pdf_page_rerun_saves_a_new_artifact_and_says_nothing_failed`).
- `source.pass.a-person-deletes-a-pass` — **[OK]** (#5227, closed) a person deletes a pass they do not want from the
  app: the Inspector's Making section offers Delete Pass on a pass, it is one audited `segment.pass_delete`, and ⌘Z
  brings the pass back. A pass still read from an older result is not offered the button. Built:
  `PassDeletion` in `fichero/fichero/Models/WorkingPassChoice.swift`, called from
  `fichero/fichero/Views/Inspector/Source/Sections/InspectorMakingSection.swift`. Tests:
  `fichero/Tests/Unit/general/Models/PassDeletionTests.swift` (the request's body; which passes are offered),
  `fichero-server/tests/unit/api/test_segments_write_actions.py::TestPassDeleteAndRestore::test_pass_delete_undo_calls_pass_restore_and_brings_it_back`.
  No test drives the button in the view. A delete that fails is `affordances.failure.delete-order-alerts` in
  `../ui/affordances-and-commands.md`.
- `source.pass.compose-from-layers` — **[GAP]** (#5232, DRAFT for ruling) a person composes a new pass
  from layers of existing passes (regions from one, lines and words from another); its segments
  are new copies, each matched to the segment it came from, and lines sit in the regions that hold
  them. See "One pass from several".
- `source.pass.compose-carries-text-through-matches` — **[GAP]** (#5232, DRAFT) a transcription's
  text reaches the composed lines only across matches a person accepted, never by position alone;
  the lines left without a reading are counted.
- `source.pass.compose-keeps-its-sources` — **[GAP]** (#5232, DRAFT) composing changes nothing in a
  source pass; undoing it removes the composed pass and nothing else.
- `source.pass.working-follows-project-rule` — **[OK]** (#4929; pinned by `tests/unit/models/test_counting_and_working_pass.py::TestTheWorkingPass::test_untouched_machine_passes_fall_back_to_the_newest`) in a strict project a machine's pass never
  becomes the working pass until a person makes it so; in a relaxed project the newest pass
  counts and a person's outranks a machine's; a new project is strict.
- `source.pass.working` — **[PARTIAL]** (#4929; pinned by `tests/unit/models/test_counting_and_working_pass.py::TestTheWorkingPass::test_a_machine_pass_carrying_one_human_segment_outranks_a_newer_machine_pass`) the working pass is
  the one a person chose, or the newest, labelled unchosen, if nobody has; it is worked out, never a
  stored flag. The order: a person's live choice; then a pass a person made or touched; then the newest
  of the rest. **An import has no rank of its own (ruled 2026-10-04, #5443):** it is just the first
  pass, ranked by date among the passes nobody touched, and says what made it where the file does.
  **Built 2026-10-04 (#5443, #5425):** `resolve_working_pass` lost its "imported" tier (on the notebook corpus it
  had made a geometry-free TEI import of a Qwen-VL draft the working pass of 358 of 374 pages, over
  the Gemini reading of Kraken's lines), so a run's newly landed pass is working with no promote; a
  person's choice beats it; an outside edit from a synced folder still never wins until chosen; and
  the app draws the engine's working pass first rather than its own copy of the ladder. The Order tab
  lists the working pass's own `as-written` order: the engine lists it first (#5450; before, any pass's
  order could come first, and on test page 30 the tab showed Apple Vision's lines). Pinned by
  `fichero-server/tests/unit/api/test_an_import_has_no_rank_of_its_own.py` and
  `fichero/Tests/Unit/general/Models/WorkingPassRankingTests.swift` (the same cases). **One place
  (#5467, engine half built 2026-10-04):** the engine picks a page's working pass in ONE function,
  `resolve_working_pass`, read through `working_pass`, by the segments route, the page's text, the
  Order list, the text cache and export alike. An unconverted result (a run's boxes not yet made a
  pass) counts only if a person corrected it or the page has no pass at all; that rule lived in the
  segments route alone, so the canvas and the text could name different passes (a corrected result
  beside real passes; a page with only an unconverted result; a filtered segments read). Where its
  working pass is an unconverted result the text is empty and names it, the stored page text stands,
  and export refuses. Pinned by `fichero-server/tests/unit/api/test_one_working_pass.py`. **The engine serves
  the drawn pass too (#5467, built 2026-10-05):** `resolve_working_pass` is the head of `rank_passes`, the
  one ranking, and `resolve_drawn_pass` walks that same ranking to the first pass with shapes (a segment
  with a sized box and no `shape: unstated`); each `PassRead` carries `drawn` (exactly one when any pass
  has shapes) and `rank` (its place, 0 for the working pass). Pinned by
  `fichero-server/tests/unit/api/test_the_engine_serves_the_drawn_pass.py`. **App half built 2026-10-05
  (#5467):** the app ranks no pass. It reads the engine's working mark (`SegmentStore.workingPass`), the
  Segments list takes the one pass-filtered read (`SegmentStore.workingSegments`), and Preview draws by
  the engine's `drawn` and `rank` (`SegmentDisplay.drawingOrder`). **A noisy read never wins by default
  (#5654 item 2, built 2026-10-10):** among the machine passes nobody touched, when a page has more than
  one, a read that is longer than a page can hold (`PAGE_TEXT_BOUND`, 100,000 characters, about twice
  a broadsheet newspaper page) or whose letters are mostly of a script the project does not name (its
  setup's scripts and its languages' usual scripts; no test when it names none, or a script letters
  cannot tell, such as `Jpan`) ranks after every sound machine read (`doubtful_read`, judged from the
  pass's source result's text). Newest still wins among the sound reads; a page with one read keeps it;
  a person's choice and a person's work win as before. On the demo a test page image's Apple Vision
  regions read (250,355 characters, Cyrillic) was the working text over its Kraken read. Pinned by
  `fichero-server/tests/unit/api/test_a_noisy_read_is_not_the_working_pass.py`. Not built: preferring the
  recipe's own read step's pass by its model (the rule judges the noise, not the reader). The app's copy of the ladder
  (`OCRGeometrySelection`) and the artifact path's own ranking are deleted. The Inspector's focused
  artifact still goes first on Preview (ruled 2026-08-27; whether the list and the text should follow it
  is an open question in `segment-editor.md`). On the diary page with
  two passes, Preview, the Segments list and a line the Reader names are the same pass, and a newer pass
  the engine did not mark does not take Preview. Pinned by
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`
  (`testPreviewTheSegmentsListAndTheReaderNameTheSamePassOnAPageWithTwoPasses`,
  `testANewerPassDoesNotTakeThePreviewButAFocusedArtifactDoes`). Residue, not
  ruled here: a pass read from a PDF's own text layer still ranks above the newest. **The ENGINE half is proven by the citation above. The claim that "the Reader, search
  and export use one pass" is NOT.** Downgraded from [OK] 2026-09-26: the citation proves the
  ranking function and says nothing about which surfaces consult it, and the Reader is known NOT to
  — it reads `Document.page_content`, and the app contains no reference to the derived-text route at
  all (#5077). Search and export are unverified in either direction. A behaviour naming three
  surfaces needs evidence from those surfaces; a passing engine test is not it.
  Was: "the Reader is known NOT to -- it reads `Document.page_content`" as a defect, no longer true since
  `Document.page_content` is a cache of the working pass's derived text with one writer, refreshed by a correction
  and by choosing another working pass (`fichero-server/src/fichero_server/actions/page_text_cache.py`;
  `fichero-server/tests/unit/api/test_page_content_is_a_cache.py::TestAReadingChangeRefreshesTheCache::test_a_correction_reaches_page_content`,
  `::TestAChangeOnAPassNobodyReadsDoesNotDerive::test_choosing_that_pass_as_the_working_pass_does_refresh`). The behaviour's
  own line is `source.reading.a-correction-reaches-the-page-text` in `readings-and-apparatus.md`. Not checked: search
  and export.
- `source.order.named-multiple` — **[OK]** (→ #4930) a source can have several named reading orders,
  each with an author and certainty (`ReadingOrder.certainty`, where `None` means nobody said and
  NOT certainty 0). Two orders hold different sequences over the same segments, deleting one leaves
  the other, and a deleted order restores with its entries
  (`fichero-server/tests/unit/api/test_reading_orders.py::TestSeveralOrdersOverOnePage`). `as-written`
  arrives with the pass rather than being invented later, and a pass made before this slice is NOT
  given one silently (`::TestAsWrittenArrivesWithThePage`) — which is the honest half: a missing
  order is left missing rather than back-filled with a guess at what somebody meant.
  Built (slice 10): `as-written` is PAGE order, never creation order or uuid order. It is seeded by
  `api/routes/document/segment_readings.py::_segment_order_key`: a converted box's `metadata.box_index` or
  an imported segment's `metadata.file_position` first, then top, left, id (ruled 2026-09-26: a line
  drawn last but placed second was written second;
  `fichero-server/tests/unit/api/test_reading_orders.py::TestSeveralOrdersOverOnePage::test_a_line_drawn_last_but_placed_second_reads_second`,
  `::TestTheOrderIsNeverSortedByUuid`). An import follows the file's own order of blocks, lines and
  words (#5137; `fichero-server/tests/unit/api/test_page_text_follows_the_file.py`,
  `fichero-server/tests/unit/api/test_library_keeps_what_the_file_said.py::test_the_as_written_order_walks_the_page_exactly_as_file_position_does`),
  and a PAGE file whose `<ReadingOrder>` names only some regions has it merged with the regions' own
  `custom` indexes (#5145; `fichero-server/tests/unit/api/test_page_reading_order_merges_custom_indexes.py`).
  A page imported before `file_position` was recorded (2026-09-27) has none and keeps box order until
  it is imported again; nothing fills it in. A position is a fraction: placing an entry between two
  others writes one row
  (`fichero-server/tests/unit/api/test_reading_orders.py::TestPlacingWritesOneRow::test_inserting_between_two_entries_touches_one_row`);
  when two neighbours are closer than `models/reading_orders.py::POSITION_GAP_FLOOR` the place is refused
  with `OrderNeedsRenumbering`, and the audited `reading_order.renumber` rewrites that one order's
  positions and keeps the sequence
  (`fichero-server/tests/unit/api/test_reading_orders.py::TestPositions`, `::TestRenumberingIsOrderPreserving`).
  Route: `POST /api/reading-orders`.
- `source.order.next-previous` — **[OK]** (→ #4930) next and previous are always asked of a named
  order — there is deliberately NO next-segment call without one
  (`fichero-server/tests/unit/api/test_reading_orders.py::TestNeighbours::test_there_is_no_next_segment_call_without_an_order`),
  because "the next segment" is meaningless until somebody says in which order. Neighbours differ
  between two orders for the same segment, and the ends report null rather than wrapping.
  Built: the read is two lookups, one either side of the segment's own position
  (`db/__init__.py::reading_order_neighbours`, over the index on `readingorderentrys(order_id, position)`
  declared in `db/migrations/schema.py`), so it does not read the whole order; no test pins that cost.
  Built, app half (#5160; also `source.order.named-multiple`): the order picker at the head of the
  Order list (the Inspector and the Segments pane) picks As Written, a named order or a flow, makes
  a new order as a copy to rearrange, and steps Previous and Next from the selected segment in the
  order shown (`fichero/fichero/Views/Components/ReadingOrderPicker.swift`,
  `ReadingOrderService.neighbours` in `fichero/fichero/Services/ReadingOrderService.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`,
  `testTheOrderPickerListsNamedOrdersAndAFlowWhoseNextOpensTheNextPage`). What the owner asked of
  the order control since is `source.editor.orders.*` in `segment-editor.md`.
  Route: `GET /api/reading-orders/{order_id}/neighbours`.
- `source.link.typed` — **[PARTIAL]** (→ #4931; the convergence is **[GAP]** → #5091) a link between
  segments has a type, direction, author and certainty; types come from an extendable list; it is
  the one typed-link record that the existing note, canvas and prediction links converge on, not a
  further kind. **The record is built and the convergence has not started.** `TypedLink` carries all
  four facts, `directed` is false for a symmetric relation so a reader is never shown a direction
  that says nothing, and the MAKER is the engine's answer and not the caller's
  (`fichero-server/tests/unit/api/test_typed_links.py::TestLinkingSegments`), and it joins segments of any
  GRANULARITY — a word to a word, a region to a region — which this behaviour owns and
  `source.link.any-depth` does NOT (`::test_links_join_segments_of_any_granularity`; the test
  cited the wrong behaviour until 2026-09-27, and so did this spec). The vocabulary reuses the KG's
  words rather than respelling them, refuses near-misses by inflection or underscore, and reports
  its one alias so no client keeps a list of its own
  (`::TestTheVocabularyHasNoNearMisses`, `::TestTheAlias`). But `NoteLink`,
  `SpatialConnection`, `PredictionLink` and `KnowledgeClaimLink` all still exist —
  `::TestTheOtherFourRecordsAreNotMoved` asserts it deliberately — so there are FIVE link records
  where this says one, and this record is for now the further kind it says it must not be (#5091).
  Built: a link from a thing to itself is refused (`models/typed_links.py::LinkNeedsTwoEnds`;
  `fichero-server/tests/unit/api/test_typed_links.py::TestLinkingSegments::test_a_link_to_itself_is_refused`), as are an unknown type (the list is named)
  and a provisional id (`::test_an_unknown_type_is_refused_and_the_list_is_named`,
  `::test_a_provisional_id_is_refused`). A read answers with the label for the end that was asked
  about and `inverse_label` for the other end (`LibraryLinkType`), so a surface shows the label and
  never the stored `link_type` key. Not built: a guard that fails when a new link record is added
  beside these five (the build note for slice 10 asked for one; #5091).
  Built, app half (#5164; also `source.link.both-ways`): the Inspector's Links section reads each
  link as a sentence from this end, links two selected segments with a type from the engine's list
  (the Link menu, exactly two segments, first to second), withdraws one, and copies the segment's
  reference (`fichero/fichero/Models/InspectorLinks.swift`, `fichero/fichero/Services/LinkService.swift`,
  `fichero/fichero/Views/Inspector/Source/Sections/InspectorLinksSection.swift`). Tests:
  `fichero/Tests/Unit/general/Models/InspectorLinksTests.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`
  (`testTheLinksSectionReadsALinkFromThisEndLinksTwoLinesAndCopiesTheReference`). Not built:
  drawing a link on the page (`source.editor.draw-link` in `segment-editor.md`).
  Route: `POST /api/links`, `GET /api/links/types`.
- `source.link.end-is-entity` — **[GAP]** (#4931, → #5123) a link end can be a knowledge-graph
  **entity**, so a segment that names a place can name the place entity itself. Asked by
  `maps-and-georeference.md`. `LinkEndKind` today is `segment`, `note`, `document`, `claim` and
  `canvas_item`, with no `entity`.
- `source.link.any-depth` — **[GAP]** (#4931) links chain (a comment on a comment), and can cross sources.
  **The tag is right, and checked 2026-09-27 rather than assumed**: rule (i) flagged it because
  `test_typed_links.py` mentioned the id, and reading the test showed the citation was wrong, not the
  tag. What is built is that a link joins segments of any GRANULARITY (a word to a word, a region to
  a region) — `source.link.typed`'s business. **Chaining is genuinely absent**: an end's kind is one
  of `segment`, `note`, `document`, `claim`, `canvas_item`, and there is no `link`, so nothing can
  comment on a comment. Crossing sources is untested, which is not the same as absent — the create
  action checks each end exists and never checks they share a document, so it may already work and
  nobody has said so.
  Not built: a read that walks links to a depth. `GET /api/links/of/{end_id}`
  (`api/routes/document/typed_links.py`) reads one step. The design in the build note for slice 10
  was a `depth` of at most 8, a visited set so a ring of links ends, and `truncated: true` with the
  frontier ids when it stops short.
- `source.link.both-ways` — **[OK]** (→ #4931) from either end of a link you can reach the other
  (`fichero-server/tests/unit/api/test_typed_links.py::TestLinkingSegments::test_a_link_is_reachable_from_either_end`),
  a symmetric relation reads the same from both ends, and a withdrawn link disappears from both
  ends while staying auditable (`::TestWithdrawingALink`) — reachable both ways has to mean
  UNreachable both ways too, or a withdrawal leaves half a link behind.

Maps
- `source.geo.control-points` — **[PARTIAL]** (#4933, → #5122) a point on an image can be tied to a coordinate on the earth,
  with author and certainty. Umbrella: refined as `source.geo.gcp-is-a-segment` in
  `maps-and-georeference.md`.
- `source.geo.segment-to-world` — **[PARTIAL]** (#4933, → #5122) on a georeferenced image, any segment can give its place in
  the world. Umbrella: refined as `source.geo.world-shape` in `maps-and-georeference.md`.
- `source.geo.names-a-place` — **[PARTIAL]** (#4933, → #5123) a label on a map can be linked to the place entity it names.
  Umbrella: refined as `source.geo.place-segment-names-entity` in `maps-and-georeference.md`, which
  needs `source.link.end-is-entity` below.

Canvas
- `source.canvas.segment-as-card` — **[GAP]** (#4931) any source, page or segment can be placed on a canvas as a
  card with its picture and chosen reading, without being copied.
- `source.canvas.links-are-links` — **[GAP]** (#4931) a link drawn between cards on a canvas is a typed link of
  the source model.

Pointing and statements
- `source.point.by-id-or-span` — **[OK]** (→ #4932; pinned by `tests/unit/api/test_readings_across_split_and_merge.py::TestTheAnchorCanNameWhatItPointsAt::test_a_stretch_names_the_exact_reading_it_was_measured_on`) a thing points at a segment by id, or at a stretch of one of
  its readings.
- `source.point.text-is-derived` — **[OK]** (→ #4932; pinned by `tests/unit/api/test_document_derived_text.py::TestTheDerivedText::test_the_page_text_is_the_join_of_its_lines_readings_in_order`) a page's text is worked out from segments and a reading
  order; it is never the master.
- `source.statement.on-segment` — **[PARTIAL]** (#4932) a claim or mention points at a segment id, keeps a copy of
  its anchor beside it, and survives re-segmentation and re-transcription; a claim on an
  unconverted page points by its anchor alone.
  Was `[GAP]`. Built: `GET /api/segments/{id}/statements` answers the claims and mentions whose
  anchor names the segment and no others, and refuses a provisional or unknown segment by name
  (`fichero-server/tests/unit/api/test_segment_statements.py`); the anchor's `segment_id` is
  `source.point.anchor-names-its-segment`. App: the Inspector lists what is said about the selected
  segment (`fichero/fichero/Services/StatementService.swift`,
  `fichero/fichero/Models/InspectorStatements.swift`;
  `fichero/Tests/Unit/general/Models/InspectorStatementsTests.swift`). No test was found for a
  claim surviving re-segmentation or re-transcription, which is why this is in part.
- `source.point.anchor-names-its-segment` — **[OK]** (→ #4932; pinned by `tests/unit/api/test_readings_across_split_and_merge.py::TestTheAnchorCanNameWhatItPointsAt::test_all_four_carriers_gain_the_lasting_id_with_no_new_column`) the one anchor every reading, mark and claim
  carries (three stored kinds), and every supporting source embedded in a claim or an entity,
  gains an optional lasting segment id; the id is the pointer and the
  stored shape is the record of where the ink was; one resolver answers with the live
  segment's current shape, or the stored shape when the segment was deleted. One shape for
  all four, no new column on any of them; an old record reads as having none.
- `source.point.unpointed-anchor-follows-its-box` — **[PARTIAL]** (#4932) an anchor with no segment id, whose
  rectangle equals a box of a converted result, is resolved through that box's segment at
  read time, storing nothing, so a mark drawn before conversion follows its box when it moves.
  The match is made against the result's kept block, whose boxes never move, so it can still
  be found after the box has moved. The read carries the resolved shape beside the stored
  one, and the app's one accessor for a mark's rectangle uses it (today every mark is drawn
  from its stored rectangle and stays behind when its box moves, before or after conversion).
  Was [GAP]. Built for marks: `resolve_anchor`
  (`fichero-server/src/fichero_server/api/routes/document/segment_conversion.py`) answers at read time and writes
  nothing; a mark's read and its list carry `resolved_anchor` beside the stored one, the crop is cut from the
  resolved place, a mark drawn free stays where it was drawn, and a mark on a deleted line keeps its place and
  says the line is gone (`fichero-server/tests/unit/api/test_anchor_resolution.py::TestAMarkFollowsItsLine`,
  `::TestAMarkDrawnFreeStaysWhereItWasDrawn`, `::TestAMarkOnADeletedLine`, `::TestTheCropIsCutFromWhereTheLineIs`;
  after the result's block is gone,
  `fichero-server/tests/unit/maintenance/test_converted_box_origins.py::test_a_mark_drawn_before_conversion_follows_its_box_without_the_block`).
  The app's one accessor for a mark's rectangle uses the resolved one
  (`fichero/Tests/Unit/general/Services/AnnotationWireMappingTests.swift`, `aMovedLineTakesItsMarkWithIt`).
  Not built: a claim's read carries no resolved anchor (`::TestAClaimIsNotWiredYetAndThatIsDeliberate` in
  `test_anchor_resolution.py`), so a claim saved with a rectangle still draws at the old place after its box
  moves; a claim that points by character span follows the move
  (`fichero-server/tests/unit/api/test_segment_conversion_action.py::test_a_record_that_finds_its_pixels_by_char_span_follows_the_move`).
- `source.statement.old-segment-field-left-alone` — **[OK]** (→ #4932) the claim field
  `source_segment_id`, which predates this model and names an entry in a segmentation artifact,
  keeps its meaning and its data, is described as such in the contract, and is never given a
  segment record's id. Two of the three clauses were already pinned
  (`tests/unit/api/test_segment_conversion_action.py::TestSliceSixRepointsNothing::test_the_legacy_claim_column_is_left_exactly_as_it_was`
  and `::test_a_pre_existing_legacy_value_is_not_overwritten`). **The contract clause was not,
  and was not true** until 2026-09-27: the reasoning lived in a thirteen-line comment in
  `segment_conversion.py` while every published model carried the field bare. A client author —
  the app, the CLI, a researcher's script — reads the contract, not our comments, and
  `source_segment_id` on a claim reads as "the segment this claim is about", which is exactly the
  meaning-merge the comment exists to prevent. All three publishing models now describe it, and
  the description says what it is, what it is NOT, and what to use instead
  (`::TestTheLegacyClaimFieldSaysWhatItIsInTheContract`, four tests, one of them asserting it
  reaches `app.openapi()` rather than only the Python model).

> **"No new column on any of them" — what it does and does not forbid (clarified
> 2026-09-26).** `source.point.anchor-names-its-segment` above says the lasting id
> goes in the one shared anchor, "no new column on any of them". Two of the four
> carriers DO have a segment-id column, and both are correct — a reader who finds
> them will otherwise think the behaviour is violated. Found by writing a test
> that asserted the blanket rule, watching it fail, and working out that the
> assertion was over-strict rather than the code wrong.
>
> The rule is about **pointing**, and these two columns are not pointing:
>
> * `ContentRepresentation.segment_id` is **ownership** — which segment this is a
>   reading *of*. Required by slice 8's own field table, indexed, and read once
>   per line by `document_text`. It is not a second answer to the anchor's
>   question, because a reading of a LINE may carry an anchor pointing at a WORD
>   inside it: the column says what the reading is of, the anchor says what its
>   span points at. They can legitimately differ, and when they do, neither is
>   wrong.
> * `KnowledgeClaim.source_segment_id` predates this model and is **mandated** by
>   `source.statement.old-segment-field-left-alone` below, which says it keeps its
>   meaning and must never be given a segment record's id. Its existence is the
>   spec working, not an oversight.
>
> Where a second answer WOULD be created is on a record that has no such column
> today: `Annotation` and `SourceSupport` take the lasting id from the shared
> anchor and must keep doing so. That is the half the guard test now pins
> (`test_all_four_carriers_gain_the_lasting_id_with_no_new_column`), and it is
> the half worth guarding.

- `source.statement.both-ways` — **[PARTIAL]** (#4932) from a segment, what is said about it; from a statement, its
  ink.
  Was `[GAP]`. Built, from a segment: the Inspector's statements list the claims anchored on the
  selected segment and the entities mentioned on it, each opening its claim or entity in the
  knowledge views, hidden on a segment nothing is said about
  (`fichero/fichero/Views/Inspector/Source/Sections/InspectorStatementsSection.swift`). Tests:
  `fichero/Tests/Unit/general/Models/InspectorStatementsTests.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`
  (`testWhatIsSaidAboutALineListsItsClaimAndMentionAndOpensEach`). From a statement to its ink is
  the reveal owned by `kg.read.sentence-opens-source-highlighted` in
  `../kg/kg-readable-representation.md`, which is tagged broken there.

Identity, continued
- `source.segment.match-record` — **[OK]** (#4922; pinned by `tests/unit/api/test_segments_matches_forwarding.py::TestMatchRecord::test_propose_as_tool_accept_as_person_tool_accept_refused`) "this new segment is that old one" is a record of its own
  with an author and certainty; ids do not move; a machine may propose, a person accepts.
  Built: a match between segments of two different documents is refused
  (`fichero-server/tests/unit/api/test_segments_multiuser_access.py::test_match_propose_refuses_segments_on_different_documents`).
  Not yet: withdrawing a proposal (`segment.match_withdraw`, the undo of a propose) removes the match row
  outright, so a redone proposal has a new id (`source.editor.redo-works` in `segment-editor.md`, #4957).
  Built, app half (#5165): the Segments pane's head shows the count of proposed matches when some
  wait, and lists each with what it was, who proposed it and how sure, with Accept and Reject as
  audited actions (`SegmentService.proposedMatches`, `fichero/fichero/Models/SegmentsGather.swift`,
  `fichero/fichero/Views/Segments/SegmentsGatheredList.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`,
  `testAPagesProposedMatchesAreListedAndAcceptAndRejectSendTheirVerbs`). Carrying across from that
  list is `source.segment.carry-from-the-review` below (#5165).
- `source.segment.forwarding-notes` — **[OK]** (#4922; pinned by `tests/unit/api/test_segments_matches_forwarding.py::TestForwardingNotes::test_merge_split_delete_chain_resolves_in_one_call`) a merged, split or deleted segment leaves a permanent
  forwarding note; following an old id is one call; the walk raises past 64 steps; a merge
  into a segment that already forwards to the source is refused; a trail ending in a delete
  says so.
  Built: only live segments take part. Merge, split and carry refuse a segment that was deleted or merged
  away, and a `keep_id` that is not live (`SegmentNotLive`), so a delete never turns into a merge
  (`fichero-server/tests/unit/api/test_segments_matches_forwarding.py::test_merge_refuses_a_not_live_participant`,
  `::test_merge_refuses_a_not_live_keep_id`, `::test_split_refuses_a_not_live_segment`,
  `::test_carry_refuses_a_not_live_end`). A diamond is not a loop: when a line is split and its parts are
  merged again, the walk skips an id it has already reached and lists each live id once
  (`::test_the_diamond_split_into_two_then_both_merged_into_a_third`). After a split the answer lists every
  live part and names the primary one: the part that kept the id, else the first part listed when the split
  was made (`::test_primary_live_id_after_a_split_is_the_requested_id_itself`,
  `::test_primary_live_id_is_the_first_part_listed_when_the_split_was_made`). Undoing a split soft-deletes its
  parts and leaves a note for each, so no segment row is ever removed
  (`fichero-server/tests/unit/api/test_segments_versions.py::test_unsplit_writes_a_forwarding_row_whose_audit_id_resolves`).
- `source.segment.citable` — **[OK]** (#4922; pinned by `tests/unit/api/test_segments_matches_forwarding.py::TestCitableReference::test_reference_resolves_through_locations_resolve`) a segment has one stable reference that opens it in the app and
  resolves over MCP and the command line, following forwarding notes. Scope checked 2026-09-26:
  the citation pins the HTTP route only. The `fichero_segment_reference` MCP tool and the CLI's
  `reference` command both EXIST, so the claim is plausible on all three surfaces — but neither is
  pinned by a test, and this line names them. Kept [OK] rather than downgraded because the
  capability is present, unlike `source.pass.working`, where the Reader demonstrably does not use
  what its sentence claimed.
  Built, app half (#5164, macOS): Copy Reference in the Inspector's Links section copies
  `fichero:segment/…`, and the app's URL handler parses such a link, resolves it and opens its page
  with the segment selected, following a merge (`fichero/fichero/Models/SegmentReference.swift`,
  handled in `fichero/fichero/FicheroApp.swift`). Tests:
  `fichero/Tests/Unit/general/Models/SegmentReferenceTests.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`
  (`testASegmentReferenceURLResolvesToItsPageAndFollowsAMerge`). iOS and saying why a link did not
  open are `source.segment.reference-opens-on-every-device` below (#5164).
- `source.segment.time-span` — **[PARTIAL]** (#4933) a segment of a recording is a stretch of time (with an area,
  for video) and behaves as any other segment.
  Was [GAP]. Built: a segment's anchor can hold a `time` shape (`source.segment.shape-kinds`), and a
  segment that is only a stretch of time is refused a picture. Tests:
  `fichero-server/tests/unit/models/test_anchor_shapes.py`,
  `fichero-server/tests/unit/api/test_segment_pictures.py::test_a_time_only_segment_has_no_picture`.
  Not built: nothing makes, plays or reads a segment of a recording; no test puts a time segment
  through the write actions, a reading or an order.
- `source.segment.opening` — **[GAP]** (#4927) a shape drawn across two facing pages belongs to the opening and
  resolves onto each page.
- `source.image.alignment-points` — **[GAP]** (#4926) two images of one page can be tied by points so shapes
  cross between them.
- `source.image.rescan-strands-nothing-silently` — **[GAP]** (#4926) after a rescan, shapes stay on their image
  and Fichero says which passes have not crossed over.
- `source.image.physical-scale` — **[GAP]** (#4926) an image can carry a scale so a segment's size can be given
  in millimetres.
- `source.edit.stale-is-refused` — **[OK]** (#4923; pinned by `tests/unit/api/test_segments_versions.py::TestStaleIsRefused::test_two_updates_against_version_one_the_second_is_refused`) an edit made against an old version of a segment is
  refused, with what changed.
  Built: the version is compared inside the action's own transaction (`SegmentStale`, 409, naming the expected
  and current versions and the fields that differ), so of two edits racing on one version exactly one lands
  (`fichero-server/tests/unit/api/test_segments_versions.py::test_two_threads_racing_the_same_expected_version_exactly_one_wins`).
  An undo names the version its action left, so undoing a change that is no longer the latest is refused the same
  way (`::test_update_update_undo_the_first_is_refused_as_stale`). Merge, split and carry, and their inverses,
  take the expected version of every segment they touch
  (`fichero-server/tests/unit/api/test_segment_undo_refuses_after_others_edit.py`). Undelete, unmerge and unsplit
  refuse when the segment's pass or parent is no longer live (`::test_undelete_refuses_into_a_deleted_pass`,
  `::test_undelete_refuses_under_a_deleted_parent`, `::test_unmerge_refuses_into_a_deleted_pass`,
  `::test_unsplit_refuses_into_a_deleted_pass` in `test_segments_versions.py`).
- `source.derived.recomputable` — **[PARTIAL]** (#4925 closed; → #5547, #5597; `test_segment_pictures.py::TestAPictureIsWorkedOutNeverARecord`) pictures, search entries, vectors and word-level analysis
  name the segment, reading, model and version they came from, and are absent when not made.
  Was [OK]. Built and pinned for pictures only. Not built for the other three (2026-11-30): a vector
  names no segment (`db/embeddings.py` embeds passages of a document's text), a search entry names
  segments only for a scoped search on a name (`source.search.hit-names-its-segments` in
  `source-model.md`), and no word-level analysis is kept
  (`source.analysis.word-level-on-a-reading` in `source-model.md`).

The read seam and events
- `source.seam.read-either-store` — **[OK]** (#4919; pinned by `tests/unit/api/test_segments_route.py::TestReadEitherStore::test_one_provisional_segment_per_box_rect_for_rect`) one engine call returns a source's segments whether they
  live in a block of boxes or in segment records; its answer has the same shape either way.
  Built (slice 1b, #4919): each segment carries its `page_index`, so a multi-page PDF shows each page only its
  own boxes; a pass carries the result's own `text`, which a segment's `char_start` and `char_end` count into
  and which is never rebuilt by joining box texts; a pass's `provider` is the result's provider, not its type
  (`fichero-server/tests/unit/api/test_segments_route.py::test_each_segment_carries_its_page_index_and_filtering_isolates_pages`,
  `::test_pass_text_indexes_correctly_and_is_never_a_join_of_box_texts`,
  `::test_pass_provider_is_the_artifacts_provider_not_its_type`).
- `source.seam.maker-for-each-segment` — **[OK]** (#4919; pinned by `tests/unit/api/test_segments_route.py::TestSegmentProvenanceKind::test_artifact_with_provider_user_is_human_throughout`) every segment read through the seam says
  who made it, in the one maker vocabulary, set by the engine: a person when the box itself
  proves a person drew it, otherwise its pass's maker; never supplied by a caller, never
  defaulting to a person; a pass may hold segments by different makers.
- `source.seam.area-applies-to-either-store` — **[OK]** (→ #4985) asking for a page's segments by area narrows
  them the same way whether they come from segment records or from a result's block of boxes:
  each box is tested on the rectangle it would have as a row (`_converted_box_columns`). Fixed
  2026-10-01; the block branch had ignored `area` (found by the slice 6 recon, 2026-09-20).
  Pinned by `fichero-server/tests/unit/api/test_area_applies_to_either_store.py` (the same area
  before and after conversion).
- `source.seam.provisional-ids-refused` — **[OK]** (#4919; pinned by `tests/unit/api/test_segment_readings.py::TestRefusals::test_a_provisional_segment_id_is_refused_on_a_write`) an id read from a block of boxes is marked
  provisional, and every write path refuses one with a typed error.
  Tests: one parametrized test sends a `legacy:` id in every id field of every segment write route and expects a
  422, never a 500
  (`fichero-server/tests/unit/api/test_segments_matches_forwarding.py::test_a_legacy_id_is_refused_with_422_on_every_write_route_field`).
- `source.events.segment-ids` — **[OK]** (#4920; pinned by `tests/unit/api/test_change_stream_segment_ids.py::TestChangeSpecReachesSubscriber::test_changespec_segment_and_pass_ids_reach_the_subscriber`) a change event names the segments and passes that changed, so a
  window updates those and nothing else.
  Built: the id lists an event carries are declared once, `CHANGE_ID_LISTS` in
  `fichero-server/src/fichero_server/api/change_stream.py`; the action registry's emit and the activity stream's
  fold (which feeds remote windows) both loop over it, so a list added there reaches both paths with no further
  edit. `emit_change` removes duplicates from every id list and keeps the order given (it does not sort); an event
  with only `segment_ids` does not fill `document_ids`. Tests:
  `fichero-server/tests/unit/api/test_change_stream_segment_ids.py::TestChangeIdListsTuple`,
  `::TestRoundTripEveryDeclaredKindBothPaths`, `::TestDeduplicationKeepsOrder`,
  `::TestSegmentIdsAloneDoNotPopulateDocumentIds`. The app cannot read the engine's tuple, so a committed fixture
  of one event carrying every declared list is compared (never written) by `::TestCrossLanguageContractFixture`
  and decoded by `fichero/Tests/Unit/general/Transport/ChangeEventIdListsContractTests.swift`; a list added in the
  engine and not in the app fails there.

Storage
- `source.store.one-page-per-conversion` — **[OK]** (→ #4924) no action converts more than one
  document's boxes; a whole project is converted by running that action once for each page.
  Tested by `fichero-server/tests/unit/api/test_segment_conversion_action.py::TestOnePagePerConversion`. The
  restraint is the point: one page per action is what makes the whole-project runner resumable and
  its half-done state readable, rather than one enormous transaction.
- `source.store.undo-first-edit-keeps-conversion` — **[OK]** (→ #4924; tested by
  `fichero-server/tests/unit/api/test_first_edit_conversion.py::TestUndoOfAFirstEditKeepsTheConversion`)
  undoing the first edit undoes the edit
  and keeps the page's segment records; the old block is never restored over them, and the old
  region action is unreachable on a converted result. (Replaces
  `source.store.conversion-undo-leaves-nothing`, 2026-09-20; default taken, in the morning file.)
- `source.store.conversion-changes-nothing-seen` — **[OK]** (→ #4924) a page read just before and
  just after conversion is the same in every field but the ids: kinds, shapes, order, words, page
  numbers and who made each box. Pinned TWICE, deliberately: in its pure form over the rows
  (`fichero-server/tests/unit/models/test_segment_conversion_rows.py::TestConversionChangesNothingYouCanSee`)
  and through the real seam the app reads
  (`fichero-server/tests/unit/api/test_segments_seam_after_conversion.py`). A row-level equality can hold
  while the seam that assembles them reorders or drops one, which is why one test was not enough.
- `source.store.conversion-ids-repeatable` — **[OK]** (→ #4924) a converted box's id follows from its
  result and its position, so converting the same page again, eagerly or on first edit, gives the
  same ids; a provisional id resolves to the real one on reads and is still refused on writes.
  Tested by
  `fichero-server/tests/unit/models/test_segment_conversion_rows.py::TestTheNamespaceAndTheIds::test_the_same_box_gets_the_same_id_every_time`.
  This is what lets the eager runner and a first edit race without either undoing the other:
  they arrive at the same ids, so the second is a no-op rather than a duplicate.
  Built: a converted segment is a new row at version 1; conversion writes no version row and no forwarding note
  (a provisional id named a position and was never a lasting id)
  (`fichero-server/tests/unit/api/test_segment_conversion_action.py::test_no_version_rows_are_written_at_conversion`).
  The conversion's audit record holds counts and the results' ids, not one id for each segment, and stays under
  10 kB on a dense page (`::test_the_payload_carries_counts_and_ids_never_twenty_thousand_ids`). Saving a row
  whose id exists overwrites it, so the guard against converting twice is a look for the result's pass inside the
  transaction, not the primary key (`::test_a_pass_already_there_stops_the_conversion_even_if_the_marker_is_not`,
  `::test_the_winners_moved_box_is_still_moved`, `::test_two_threads_racing_one_page_convert_it_once`). Only a
  converted box has a repeatable id: a box a person adds afterwards takes an ordinary new id.
- `source.store.converted-boxes-keep-their-maker` — **[OK]** (→ #4924) converted boxes are stored as
  their maker's (machine, the person who drew them, or unknown), never as the person whose edit
  caused the conversion; only the edited segment becomes that person's. Tested by
  `fichero-server/tests/unit/models/test_segment_conversion_rows.py::TestConvertedBoxesKeepTheirMaker` and,
  through the real edit, `fichero-server/tests/unit/api/test_first_edit_conversion.py`. The defect it
  prevents is the one that matters most in this programme: an edit that makes a machine's 200 boxes
  look like a historian's work, which would be the engine inventing provenance (the shape of → #4869).
- `source.store.old-app-still-works` — **[OK]** (→ #4924) until the app draws from segments, a
  converted result is served with its boxes filled from the segment records in one order, and an
  edit by position lands on the box shown at that position. Tested by
  `fichero-server/tests/unit/api/test_first_edit_conversion.py::TestTheAppsPositionsKeepMeaningWhatItWasGiven`
  and `fichero-server/tests/unit/api/test_live_geometry_projection.py`. "One order" is load-bearing and is
  not the same order as the derived text's — see the three orderings named in
  `segment_readings.py::_segment_order_key`; a fourth would break exactly this behaviour.
  Built: the older regions route (`PUT /api/artifacts/{artifact_id}/regions`) always runs
  `segment.convert_and_edit`, one audit row and one undo step for each edit. A position the app sends is a place
  in the list of live rows in that one order, never a stored box index, and a position past the end is a 422
  (`fichero-server/tests/unit/api/test_first_edit_conversion.py::test_an_index_past_the_end_is_a_typed_422`). A
  combined box keeps the id and the slot of its lowest member, and its undo takes back both the merge and the
  reshape (`::test_a_combined_box_lands_in_the_lowest_members_slot`,
  `::test_undo_then_redo_of_a_combine_round_trips_through_the_seam`). An added box sorts after every converted
  box. A moved box's polygon is mapped from the old rectangle onto the new one (`carried` in
  `fichero-server/src/fichero_server/api/routes/document/segment_conversion.py`; no test names it, and
  several shapes or a rotation are not mapped). The stored block is read raw only by the callers
  `scripts/check_raw_geometry_readers.py` lists
  (`fichero-server/tests/unit/scripts/test_check_raw_geometry_readers.py`); every other reader goes through
  `live_geometry`. The block's `curation_log` stops at a page's first edit: from then on the history is the
  segment's versions, its forwarding notes and the audit record, and no second log is kept.
- `source.store.conversion-reports-exact-matches` — **[OK]** (#4924; pinned by `fichero-server/tests/unit/api/test_segment_conversion_action.py::TestSliceSixRepointsNothing::test_all_four_anchored_kinds_are_found_and_reported`, with `test_no_record_is_written_to_at_all` and `test_a_record_that_only_nearly_matches_is_not_reported` in the same class) the converting action lists each reading,
  mark, support and claim whose rectangle matches a converted box exactly, with the segment id
  it would take, and changes none of them. (Replaces `…conversion-repoints-exact-matches`,
  2026-09-20: there is nowhere lawful to write the id until `source.point.anchor-names-its-segment`.)
- `source.store.edit-converts-its-page-first` — **[OK]** (#4924; reading converts nothing, the edit is one audited action with name-based ids, undo keeps the records: `fichero-server/tests/unit/api/test_store_edit_converts_its_page_first_to_spec.py`; was owed and is built: ids equal to the whole-project conversion's, `fichero-server/tests/unit/maintenance/test_project_conversion_resume.py::TestAnEditGetsAheadOfTheQueue`, with `source.store.conversion-ids-repeatable`) reading a page never converts it; editing a page
  that is not yet converted converts it as part of that edit, one audited action, with the
  same ids the whole-project conversion would give it; undo takes back the edit and keeps the
  records. (Replaces `source.store.ids-on-first-edit`: by the ruling of 2026-09-20 this is no
  longer how a project is converted, it is how an edit gets ahead of the conversion.)
  Built: the refusals of the converting action. The result named must belong to the page named, else a 422 and
  nothing written; the permission check reads the two ids separately, so without this a person allowed two pages
  could convert one with the other's result
  (`fichero-server/tests/unit/api/test_conversion_undo_and_refusals.py::test_an_artifact_from_another_document_is_a_422_through_the_route`).
  The same check stands on `segment.pass_create` for the result a pass names (#4958;
  `fichero-server/tests/unit/api/test_segments_multiuser_access.py::test_pass_create_refuses_an_artifact_from_a_different_document`,
  `::test_pass_create_refuses_a_nonexistent_artifact`), because the seam fills a pass's words from that result.
  A viewer's first edit is refused before anything converts: no segment row, no marker
  (`fichero-server/tests/unit/api/test_segment_conversion_multiuser.py::test_a_viewers_first_edit_is_refused_and_writes_nothing`).
  A failure on any result rolls the whole page back and leaves no audit row
  (`fichero-server/tests/unit/api/test_segment_conversion_action.py::test_a_failure_on_the_third_artifact_rolls_back_the_first_two`,
  `::test_a_failed_conversion_leaves_no_audit_row`). Undo of a conversion that carried no edit is refused
  (`::test_a_conversion_that_carried_no_edit_has_no_inverse`). A tool that would write boxes onto a converted
  result is refused (`assert_geometry_writable`). An added box that carries typed text is refused
  (`TextNeedsReadings`, 422;
  `fichero-server/tests/unit/api/test_artifact_regions_edit.py::test_an_add_carrying_typed_text_is_refused_until_readings_exist`);
  the refusal is still in the code although readings are on segments since slice 8.
- `source.store.bounded-reads` — **[OK]** (#4921; pinned by `tests/unit/api/test_segments_write_actions.py::TestRecordPerSegment::test_lines_of_this_pass_and_children_of_this_region_are_single_filtered_queries`) a page's segments come back by kind and by area, never "all
  of a project"; one page at one kind returns in under 200 ms with 200,000 segment records in
  the source (threshold in the morning file).
  Built: the bound is on the route's answer as a client receives it, not on the SQL alone. Reading by area takes
  a rectangle, `area=x,y,w,h` in fractions of the image, and returns every segment whose box intersects it: a wide
  segment centred outside the area, and a small one whose box crosses in from the next tile, both come back, and
  one wholly outside does not
  (`fichero-server/tests/unit/api/test_segments_write_actions.py::test_area_returns_a_wide_segment_centred_outside_it_but_not_one_wholly_outside`,
  `::test_area_returns_a_small_segment_straddling_the_tile_edge_into_the_area`). The tile grid a segment is filed
  under is the engine's own detail and no route parameter names it. A read with no document id is refused
  (`::test_a_read_with_no_document_id_is_refused`). Measured: one page at one kind with 200,000 segments in the
  source, under 200 ms (`::test_one_page_one_kind_at_200k_segments_in_the_source_returns_in_under_200ms`); a
  dense page (20,000 segments on one page) by kind and by area, under 300 ms
  (`::test_dense_page_by_kind_and_by_area_returns_in_under_300ms`; raised from 200 ms on 2026-10-30 after it
  measured 215 to 220 ms both before and after the change under suspicion). A whole dense page in one read is
  `source.store.dense-page-reads-whole-in-bound` below.
- `source.store.record-per-segment` — **[OK]** (#4921; pinned by `tests/unit/api/test_segments_write_actions.py::TestRecordPerSegment::test_lines_of_this_pass_and_children_of_this_region_are_single_filtered_queries`) the store can answer questions about single segments
  (the lines of a page; a word's history; all segments in a hand).
  Built: writing many segments at once (`segment.create_many`) is one audited action, all or nothing: when its
  audit write fails no segment row remains
  (`fichero-server/tests/unit/api/test_segments_write_actions.py::test_create_many_is_one_atomic_action_a_failed_audit_write_leaves_no_rows`).
  The bulk save joins the caller's transaction and takes the transaction gate before the connection lock, the
  order every other write uses, so an importer's batch does not deadlock against a person's open edit
  (`fichero-server/tests/unit/db/test_db_batch_and_compaction.py::test_save_many_does_not_deadlock_against_an_ambient_transaction_on_another_thread`).
- `source.store.read-seam-short-reasons-one-edge-tolerance` — **[OK]** (#4955) the follow-ups to the read-only
  segments seam: a geometry the read rejects gives a short reason, one edge tolerance serves every shape, and a
  deleted result's boxes are not read. Built: `geometry_problem` carries each error's own first line, not the echoed
  input (`fichero-server/src/fichero_server/models/segments.py`); a polygon point gets the same edge tolerance as a
  rectangle (`fichero-server/src/fichero_server/models/anchors.py`); a result has no soft delete, so a deleted one
  has no row to read. Tests:
  `fichero-server/tests/unit/api/test_segments_route.py::TestOneBadBoxNeverFailsThePage::test_geometry_problem_is_short_no_echoed_input_no_help_url`,
  `fichero-server/tests/unit/models/test_anchors.py::TestPolygon::test_polygon_point_within_edge_tolerance_accepted`,
  `fichero-server/tests/unit/api/test_segments_route.py::TestReadEitherStore::test_deleted_artifact_boxes_are_excluded`.
  The issue's fourth item, a pass with no usable shapes, is `source.pass.nothing-drawable-never-covers`, which is what
  keeps #4955 open.
- `source.store.space-is-reported` — **[GAP]** (#5395) the CLI can say what a library database's space is: today the
  database grows about 4 MB for each photo transcribed and nothing in the CLI can say what the space is. Not built:
  no command in `fichero-cli/` reports a database's size or what takes it. The growth itself is
  `source.words.packed-per-line`.
- `source.store.never-converted-by-a-migration` — **[OK]** (#4924; pinned by `fichero-server/tests/unit/models/test_store_never_converted_by_a_migration_to_spec.py`) no migration, script, second engine or
  command-line process ever writes a segment record into an existing project; opening a
  project adds empty tables and columns and nothing else. (Replaces
  `source.store.no-batch-rewrite`, overturned 2026-09-20: a whole project IS converted, but
  only by the running app's engine, a page at a time.)
  Tests: a library file made before the segment tables existed is opened twice; the tables and indexes appear,
  no segment row is written and no earlier row changes
  (`fichero-server/tests/unit/db/test_segment_migration.py::test_opening_an_old_library_twice_adds_the_tables_and_indexes_touches_no_row`,
  `::test_opening_a_real_library_twice_touches_no_pre_existing_row`). Not built: a read-only way of opening a
  library; if one is added it must skip making tables, and the seam must read a missing table as no rows.

Converting a whole project (ruled 2026-09-20; built after readings are on segments)

> **Reachable since 2026-09-28 (#5222, #5088).** The running engine starts the conversion when a
> library opens (`maintenance/conversion_on_open.py`, called from `DatabaseManager.get_database`
> after the open-time migrations), and the app reads it at `GET /api/conversion/status`. Before
> that date nothing called `convert_project`, and every page curated before the page model stayed
> one rerun away from losing its correction (#5075).
- `source.convert.results-live-as-passes` — **[OK]** (→ #5222) results always live as passes: old
  ones convert when their library opens (the behaviours below), and every tool that finds boxes
  writes its result as its own pass (the next three behaviours, built 2026-09-30).
- `source.convert.a-new-result-is-a-pass-at-once` — **[OK]** (→ #5222 part 2; ruled 2026-09-28: "bring
  them over when they're generated from now on") a result with boxes becomes its own pass in the
  same run that made it, not at the next open: Apple Vision OCR, a VLM's layout or transcription, a
  PDF's text layer at import, detect regions, Kraken, merged geometry, and a transcript aligned to
  baselines (`artifact.create` takes no boxes, so it has none to convert). It goes through the SAME
  page action the background
  runner and a person's first edit use (`segment.convert_and_edit` with the page alone, as the
  engine's own actor), so a pass made at once and a pass made at the next open are the same pass.
  It is the machine's work (`source.convert.converting-is-not-a-persons-work`): the page's chosen
  working pass, a person's boxes and readings, and the page's text rules are unchanged, and a
  rerun on a page a person corrected adds a pass beside theirs rather than replacing it. Measured
  2026-09-30 on the Air under load: 0.22 s for a page of 50 boxes, 0.66 s for 400, which a
  born-digital PDF's import now pays per page. One seam,
  `maintenance/project_conversion.py::convert_new_results`, called after `save_artifact` (every
  vision and LLM tool), a split PDF's per-page results, Merge Geometry, both alignment paths and the
  importer's text layer. Pinned by `fichero-server/tests/unit/workflows/test_a_new_result_is_a_pass_at_once.py`
  (`::test_a_tools_result_with_boxes_is_its_own_pass_when_the_run_saves_it`, a rerun adds a pass
  beside the first, no boxes make no pass, the aligned transcript) and
  `test_merge_geometry_tool.py::TestMergeGeometry::test_the_merged_result_becomes_its_pass_in_this_run`. Every outcome is one engine-log line naming the page ("A new result on page P: converted|skipped|failed"), so a page that shows text with no boxes can be answered from the log (test: `fichero-server/tests/unit/maintenance/test_new_result_outcome_is_logged_2026_10_19.py`).
- `source.convert.a-result-that-cannot-convert-is-kept` — **[OK]** (→ #5222) when the new result's
  conversion fails, the result is still saved and the run still succeeds: the page reads it from
  its stored boxes exactly as before this was built, the failure is logged as an error naming the
  page and the reason, and the result counts as waiting in `GET /api/conversion/status`, so the
  next open converts it or reports why not. Converting is never a reason to lose a result.
  (`fichero-server/tests/unit/workflows/test_a_new_result_is_a_pass_at_once.py::test_a_conversion_that_fails_keeps_the_result_and_the_run`)
- `source.convert.no-producer-writes-boxes-alone` — **[OK]** (→ #5222: "a guard that fails if a tool
  emits geometry without a pass") a guard reads the engine's code and fails on any place that saves
  a result with boxes without handing it to the conversion, naming the file and line; a place that
  legitimately does not (the conversion's own undo, a person's edit through the older regions
  route) is listed with its reason (`fichero-server/tests/unit/workflows/test_a_new_result_is_a_pass_at_once.py::test_no_producer_saves_boxes_without_converting_them`,
  with fixtures proving it catches one). Per function: a builder that returns an unsaved result is
  not followed to its caller.
- `source.convert.starts-when-a-project-opens` — **[OK]** (→ #5222, #4998, #5088) conversion starts by
  itself after a project opens -- after its migrations, on a background thread -- and never
  delays the opening; pages not yet converted read through from their stored geometry; closing
  the library stops it at a page boundary and the next open finishes it; a second open with
  nothing left writes nothing. Automatic on every open with work, announced only through the
  status route (ruled 2026-09-20; #5088 decided 2026-09-28). A bare `Database()` open -- a
  migration, a script, the CLI's own process -- still converts nothing
  (`::TestOpeningIsNotHeldUp` below). Pinned by
  `fichero-server/tests/unit/maintenance/test_conversion_starts_on_open.py::test_opening_converts_every_page_in_the_background`,
  `::test_the_open_returns_before_the_conversion_does`, `::test_a_second_open_writes_nothing`,
  `::test_closing_mid_run_stops_at_a_page_boundary_and_the_next_open_finishes`, and
  `::test_when_the_snapshot_cannot_be_made_nothing_converts_and_it_says_why`. Every stored shape
  of an older result, one fixture per producer and era (Apple Vision lines and words, VLM boxes, a
  PDF's text layer, regions, Kraken's pixel polygons, Kraken HTR, merged geometry, aligned
  transcripts, a box set measured on a crop), converts: `test_every_legacy_shape_converts.py`.
  Opening the real engine converts nothing in the test suite (`FICHERO_SKIP_PROJECT_CONVERSION`).
  **A close or shutdown before the conversion has begun is a stop, not a start** (→ #5562): a
  stop that arrives during the open-time steps (box origins, line readings) takes no snapshot and
  writes nothing; the next open starts it. It used to fall through to the snapshot anyway, so
  The refusal of one diary project was logged at engine SHUTDOWN, snapshotting a project whose jobs were being
  stopped and whose connection was about to close. It still runs at open (20 s after, in the
  background); a run that has reached `convert_project` stops at a page boundary as before.
  Pinned by `test_conversion_snapshot_reads_back.py::test_closing_during_the_open_time_steps_takes_no_snapshot`.
- `source.convert.converting-is-not-a-persons-work` — **[OK]** (→ #5222, #5081) a page the ENGINE
  converted is still the machine's to write: a later tool run still writes its text into the page's
  stored text (search, embeddings, the Reader), exactly as before the conversion. Only a person's
  mark on the page model -- a working pass chosen, a box drawn or moved, a reading written or
  corrected, a line deleted -- makes the page's text derived and stops a machine run writing it.
  (#5081 took "any result converted" as that sign, which was true while only a person's first edit
  converted; with whole-library conversion it would have frozen every page on first open.) Pinned
  by `fichero-server/tests/unit/workflows/test_curation_guard.py::TestConvertedByTheEngineIsNotAPersonsWork`
  (four tests) and, through real reruns, `fichero-server/tests/unit/api/test_segment_corrections_survive_a_rerun.py`.
  Not seen: a person's move in a reading order, which records no maker on any row.
- `source.convert.only-the-running-engine` — **[OK]** (→ #4998) the only thing that converts a
  project is the engine of the running app that has it open. A lock, and a lock that can be
  RECOVERED: a second opening is refused while one runs, being refused is not mistaken for
  nothing-to-do, a finished run and a refusal verdict are not locks, and an abandoned run is taken
  over rather than obeyed forever
  (`fichero-server/tests/unit/maintenance/test_project_conversion_resume.py::TestTheLock`, six tests).
- `source.convert.snapshot-first-and-proved` — **[OK]** (→ #4998) no page converts until a snapshot
  of the project exists and has been read back and checked; that snapshot is kept out of the
  ordinary tidy-up until the conversion is finished and its report has been seen. Proved against
  the RESTORE SOURCE rather than a derivative, so a proof cannot pass on a copy a restore would
  not use; a project reporting no tables is treated as blindness and not as cleanliness
  (`fichero-server/tests/unit/maintenance/test_project_conversion_preflight.py::TestIsThereAWayBack`, and
  `::TestTheReport::test_the_snapshot_stays_pinned_until_the_run_is_finished_and_seen`).
  Built: the pin is the existing `LibrarySnapshot.is_pinned` flag, which the snapshot retention
  already skips; the runner sets it (`maintenance/project_conversion.py::_pin`) and adds no second
  mechanism. A snapshot that is proved but could not be pinned does not refuse the run; the report
  carries the snapshot's id either way.
  **The copy is checked against the project AS IT WAS AT THE COPY** (→ #5562): every table's
  rows are counted under the same locks as the copy, once before its checkpoint and once after,
  and the copy is retried (bounded, then refused as busy) when a connection outside the engine's
  locks -- the activity store, the workflow checkpointer -- committed in between. Before #5562 the
  project was counted after the snapshot's exports and vector copy, and on clones of that diary project the
  rows written meanwhile (one dates artifact per page, live job, run and activity rows) read as a
  snapshot that "does not read back": no project in use could convert. The check is exactly as
  strict -- every table, exact counts -- and a copy missing rows the project had at the copy is
  still refused. Pinned on a project with dates artifacts on every page by
  `fichero-server/tests/unit/maintenance/test_conversion_snapshot_reads_back.py` (clean end to end;
  rows written while the snapshot finishes; a lossy copy still refused; an outside writer across
  the checkpoint waited out; one that never stops refused by name).
- `source.convert.refused-when-disk-is-short` — **[OK]** (→ #4998) with too little free disk nothing
  starts and nothing is half done; the report says how much is needed; it tries again at the next
  open. The margin is applied, the estimate grows with the work, and an unreadable disk RAISES
  rather than assuming room
  (`fichero-server/tests/unit/maintenance/test_project_conversion_preflight.py::TestWillItFit`) — that last
  one is the difference between a gate and a gate that opens when it cannot see.
- `source.convert.the-machine-stays-usable` — **[OK]** (→ #4998) it runs at background priority, a
  page at a time, and gives way to a person's work; measured, not assumed — and the test MEASURES
  it: a person's read AND edit both finish while a conversion runs, and the runner yields between
  every page
  (`fichero-server/tests/unit/maintenance/test_project_conversion_measured.py::TestTheMachineStaysUsable`).
- `source.convert.a-page-is-all-or-nothing` — **[OK]** (→ #5222, #4998) each page converts in one transaction or not at
  all; a page that cannot convert is recorded with its reason, skipped, and still reads from
  its block as before; the rest carry on. A fault raised INSIDE a page's transaction, after its
  pass and segments were written, leaves that page with none of them
  (`fichero-server/tests/unit/maintenance/test_conversion_starts_on_open.py::test_a_fault_inside_a_pages_transaction_leaves_that_page_untouched`);
  a stored box a later validator refuses is named against its page and the rest convert
  (`test_every_legacy_shape_converts.py::test_a_stored_box_a_later_validator_refuses_is_named_and_the_rest_convert`).
- `source.convert.stops-starts-and-repeats-safely` — **[OK]** (→ #4998) quitting part-way loses
  nothing; the next open carries on; running it again over a converted project writes nothing. A
  resumed run ends EXACTLY where an uninterrupted one would, a third run writes nothing and files
  no report, and progress survives a close and reopen
  (`fichero-server/tests/unit/maintenance/test_project_conversion_resume.py::TestStoppingAndResuming`).
  Built: no cursor is stored. What is left is asked of the database each time (results with boxes
  and no conversion marker), so a quit, a crash or a second run cannot make it wrong
  (`maintenance/project_conversion.py`).
- `source.convert.half-done-reads-the-same` — **[BROKEN]** (#5268, closed but red again on integration on 2026-12-15: a converted page's segments in `GET /api/segments/document/{doc_id}` carry `counting_basis` and `read_by` (set by `_with_texts` in `api/routes/document/segments.py`, #6451) and an `updated_at`, where the same lines on an unconverted page answer `null`, so the halfway answer differs from the one before; #5986: the CHECKPOINT refused after the first converted page met a transaction no Database recorded, a one-row read's result left open on an idle connection; every result is now read to the end, `fetch_one`, #6236; → #4998) at every moment of a conversion,
  every reader gets the same answer for every page as before it started, but for the ids. Pinned
  across surfaces rather than one: the page text at every point, a claim anchored by rectangle
  still revealing after its page converts, and the artifact still reporting its own boxes
  (`fichero-server/tests/unit/maintenance/test_project_conversion_invisible.py::TestAHalfConvertedProjectReadsTheSame`).
- `source.convert.report` — **[OK]** (→ #5222, #4998) each project has a kept report: what converted, what could not and
  why, where the snapshot is, how long it took. The kept `ConversionRun` of each run, read at
  `GET /api/conversion/status` (running, verdict, pages converted and skipped, each page not
  converted with its reason, pages and results still waiting asked of the database now, the
  snapshot, the disk a refusal needed, and results left as they were -- the old `segmentation`
  artifact, which no engine producer wrote); `POST /api/conversion/{run_id}/seen` records that a
  person saw it, which is what releases the snapshot. Pinned by
  `fichero-server/tests/unit/maintenance/test_conversion_starts_on_open.py::test_the_status_route_reports_the_run_what_is_left_and_what_was_not_converted`.
  Built: the report is its own table in the LIBRARY's database (`models/conversion.py::ConversionRun`),
  not an activity record (ruled 2026-09-26, recorded in that file): activities are deleted by age
  (`workflows/activity_store.py::delete_old`) and live in another database file, while this report must
  be kept, must travel with the library, and has a field that changes later (`seen_at`).
- `source.convert.words-move-with-the-boxes` — **[PARTIAL]** (#4998, #5066) once readings are on segments, converting a page
  also gives each segment its words as a reading with its maker, so the old block is no longer
  the only home of the text and a converted result can be deleted again. The words half is built
  (slice 8b, `segment_conversion._readings_from_conversion`; pinned by
  `fichero-server/tests/unit/workflows/test_a_new_result_is_a_pass_at_once.py::test_each_converted_box_gets_its_words_as_a_reading_with_the_machines_maker`).
  Deleting a converted result is NOT: its kept block is also the rectangle-to-position table
  `resolve_anchor` needs (#5066, ruled: move that table out of the artifact).
- `source.convert.box-origins-are-their-own-record` — **[OK]** (→ #5066, ruled 2026-09-26: "promote the
  table out of the artifact") where each converted box WAS -- its rectangle, the picture it was
  measured on, the result and its position in it -- is written at conversion as a small record of
  its own, one per segment, keyed by the segment's id (`ConvertedBoxOrigin`). The fact is not new:
  the archive keeps it today inside the result's block, which is the thing a person will want to
  delete. `resolve_anchor` matches an unpointed anchor against these records, never the block. A
  library converted before this gains them once, at its first open after the change: only results
  converted and not yet recorded are read, so a later open reads none. Recording repeats safely.
  Until a result is recorded its block still answers, so the reads are the same throughout. Pinned
  by `fichero-server/tests/unit/maintenance/test_converted_box_origins.py` (written at conversion; a
  mark follows its box with the result's row gone; a library converted before reads the same, then
  gains the records once; the recording stops between results when the library closes).
- `source.convert.a-converted-result-can-be-deleted` — **[PARTIAL]** (→ #5066) a converted result can be
  deleted once every box has its origin recorded and its words are a reading on its segment
  (`source.convert.words-move-with-the-boxes`). Its passes, segments and readings stay; a mark drawn
  before conversion still follows its box after the delete; the delete is undone like any other,
  bringing the result back exactly as it was. Until both hold for a result, the delete is refused
  with the reason, as today. What the page's working-pass choice reads from the result -- that it is
  a PDF's own text layer, and that a person made, reviewed or corrected it (the SACRED signals,
  #5222) -- is kept on its pass when the result goes, so the page's text and its working pass are
  the same after the delete as before it (found auditing the delete, 2026-09-30: the ranking read
  both from the result, so deleting a person's corrected result would have demoted their pass).
  Built 2026-09-30 in the engine: the guard refuses only while a segment has no origin or a box's
  words no reading, naming which; the pass keeps `source_artifact_type` and
  `source_holds_a_persons_work`; it also refuses while a person's correction made before
  conversion still names the result as what it corrects (`derived_from_artifact_id`); a deleted
  result comes back only with the boxes its origins
  record (a single undo refuses others; a bulk restore brings it back without them). Pinned by
  `fichero-server/tests/unit/maintenance/test_converted_box_origins.py` (the page keeps its words,
  boxes, label, working pass and marks; a person's corrected result keeps its rank; undo brings it
  back exactly; a forged snapshot is refused; no origins, no delete) and
  `tests/unit/api/test_conversion_undo_and_refusals.py` (no readings, no delete, and the refusal
  says why). Not yet: the pass's own `text` reads null once its result is gone (its segments carry
  the words), and no app surface offers the delete.
- `source.convert.nests-by-containment` — **[PARTIAL]** (#5489) a converted result nests by containment (word in line
  in region), keeps the regions a model found, and has a letter level where the model gives letters. Built: the lines
  Kraken finds keep its regions as their parents (`parent_box_index`, stored as `parent_segment_id`;
  `fichero-server/src/fichero_server/llm/kraken_runtime.py`, `fichero-server/src/fichero_server/models/segments.py`),
  and an imported file's segments nest as the file nests them
  (`fichero-server/src/fichero_server/api/routes/document/format_import.py`). Tests:
  `fichero-server/tests/unit/workflows/test_one_line_pass_read_many.py::test_finding_lines_keeps_krakens_regions_as_the_lines_parents`.
  Not built: nesting for Apple Vision's and a vision model's boxes, which convert flat, and a letter level. The table
  of producers is in `source-model.md` ("Every output comes into the page").

Representations (from segment-representations.md)

Held elsewhere and not repeated here: listing a page's segments (was `segment.read.list`, #4762) is
`source.seam.read-either-store` above; a representation that was not made reading as absent (was
`segment.rep.honest-absence`) is `source.derived.recomputable` above; a segment's readings, each with
its language, script, kind, level and versions (was `segment.read.transcriptions`, #4764, and
`segment.test.transcription-language`), are `source.reading.set`, `source.reading.kinds`,
`source.reading.level-recorded` and `source.reading.corrections-are-new` in
`readings-and-apparatus.md` and `source.lang.reading-overrides` in `languages-scripts-signs.md`; a
segment's reading written to ALTO or PAGE XML with its shape (was `segment.export.map`, → #4640) is
`source.format.first-four` and `source.format.export-validated` in `formats-and-training.md`.
What the first slice built for those four (#4762, #4763, #4764): the list is
`GET /api/segments/document/{doc_id}` (`fichero-server/tests/unit/api/test_segment_representations_read.py::test_a_pages_segments_are_listed_with_their_place_and_defaults`);
a kind asked for and not given comes back `available: false` with its reason, and a kind outside the
list is refused (422) naming the kinds (`fichero-server/tests/unit/api/test_segment_representations_read.py::test_what_cannot_be_given_is_absent_with_its_reason`,
`fichero-server/tests/unit/api/test_segment_representations_read.py::test_a_kind_nobody_knows_is_refused_naming_the_known_ones`);
`GET /api/segments/{segment_id}/readings?kind=transcription` lists a segment's transcriptions newest
first, each with its own language, script, kind, level and maker, and names the one that counts
(`fichero-server/tests/unit/api/test_segment_transcriptions_read.py::test_two_transcriptions_keep_their_own_language_and_script_newest_first`). Not built: a version
number on each reading in that list (see the open questions below).
- `segment.read.representations` — **[OK]** (#4763) for one segment, return its available
  representations (kind + version + provenance), lazily producing the cheap ones
  (`image-crop` via existing `_segment_image`; `text` from its transcription).
  Was [MISSING]. Built: the picture is `GET /api/segments/{segment_id}/picture`
  (`fichero-server/src/fichero_server/api/routes/document/segment_pictures.py`;
  `fichero-server/tests/unit/api/test_segment_pictures.py`) and the text is the segment's readings,
  `GET /api/segments/{segment_id}/readings`
  (`fichero-server/src/fichero_server/api/routes/document/segment_readings.py`;
  `fichero-server/tests/unit/api/test_segment_readings.py`).
  Built: on the segment read, `GET /api/segments/{segment_id}?representations=image-crop,text`. The
  picture is cut by the segment picture cutter (`media/segment_pictures.py`), and its version is the
  segment's version it was cut at; the text's version is its reading's place, oldest first, among the
  segment's transcriptions at its level. Tests:
  `fichero-server/tests/unit/api/test_segment_representations_read.py::test_the_picture_and_the_text_come_back_with_version_and_maker`,
  `fichero-server/tests/unit/api/test_segment_representations_read.py::test_a_later_reading_is_a_later_version_of_the_text`.
- `segment.rep.versioned` — **[GAP]** (#4890) a new crop / new embedding is a NEW version; prior versions
  are never overwritten (provenance/version slot at finest grain).
  Not built: no representation is stored, so there is nothing to version: a picture is cut when it
  is asked for (`source.segment.picture-by-shape`) and no vector names a segment
  (`source.derived.recomputable`). A reading's versions are `source.reading.corrections-are-new` in
  `readings-and-apparatus.md`.
- `segment.inspector.shows-representations` — **[PARTIAL]** (#4765) selecting a segment in the
  inspector shows its representations (the crop image, the text, which vectors exist) and
  its transcriptions (with language/script/edition badges).
  Was [MISSING]. Built: the Inspector and the Segments pane show the engine's cut of the selected
  segment (`fichero/fichero/Services/SegmentPictureService.swift`;
  `fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift`,
  `testAStripCellsPictureIsTheEnginesCutOfTheLine`). Not built: a list of which vectors exist (none
  is kept for a segment). Not checked here: the language, script and level badges on a segment's
  readings, which belong to `readings-and-apparatus.md`.
- `segment.inspector.source-anchor` — **[PARTIAL]** (#4890) the crop and text resolve to the same on-page
  anchor as everything else (reuse the F5 `ClaimSourceRequest` invariant seam).
  Was [GAP]. Built in `fichero-server/src/fichero_server/media/segment_pictures.py` (the picture is
  cut from the segment's own anchor); no test pins the crop and the text resolving to one anchor
  through the `ClaimSourceRequest` seam.
- `segment.provenance.derived-from-split-page` — **[GAP]** (#1647) when a scanned page is
  split into two logical pages (a left/right facing-page split), each resulting page's
  segments must trace `derived_from` back to the ORIGINAL scan, not just to the split
  half — so a segment's anchor/provenance chain survives a page-split the same way it
  survives any other derived representation. Includes map-region support (a segment whose
  source is a map, not running text, still anchors to a region of the original scan).
- `segment.inspector.version-visible` — **[GAP]** (#4890) when a representation has multiple versions, the
  inspector shows which version is current and that older ones exist.
- `segment.overlay.recognized-text-regions` — **[PARTIAL]** (#4418, redirected from the legacy
  "Preview - Image Editing" milestone while folding `preview-image-editing.md`'s pass 2) the
  Preview should overlay recognized text regions on BOTH images and PDFs, toggleable and off
  by default. A PDF with a text layer needs no recognition model at all — PyMuPDF's
  `get_text()` already returns per-word/block bounding rectangles "for free," and the loader
  today discards them, keeping only the flat string. Every region must be stored NORMALIZED
  and page-relative (never in one rendition's raw pixels, since a page has several
  renditions — original, enhanced, deskewed, split) and must record its OWN provenance (PDF
  text layer, a model, or a human correction) — this spec's own segment/representation model,
  not a new one. Selecting a region selects its text and vice versa, through the SAME cursor
  `reader-overlay-frame-identity.md` and `kg-entity-inspector.md`'s `ClaimSourceRequest` seam
  already use — explicitly not a third addressing scheme. Not verified as built.
  Was [GAP]. Built: a PDF page's text layer becomes a pass of region, line and word segments with
  no model run, at import (`source.convert.a-new-result-is-a-pass-at-once` above) and on request
  (`POST /api/segments/document/{doc_id}/text-layer`,
  `segment-editor.pdf.segments-from-the-text-layer` in `../ui/segment-editor.md`;
  `fichero-server/tests/unit/api/test_pdf_text_layer_segments.py`). Not built: no test pins the
  overlay being off by default, or a region and its text selecting each other on a PDF
  (`git grep -l -i textlayer -- fichero/Tests` finds nothing).
- `segment.overlay.refreshes-when-segmentation-finishes` — **[BROKEN]** (#4890) seen live
  2026-09-19: the maintainer ran Kraken; it produced bounding boxes, but they did not appear on
  screen until he clicked the item — the overlay does not refresh on its own when segmentation
  finishes. **Cause, VERIFIED at the tree (not a hypothesis):** saving an artifact emitted NO
  change event; the run's only event fired on a document STATUS transition and never named an
  artifact. **THE THIRD CLAUSE OF THAT CAUSE WAS WRONG** — see the correction below; the app's
  subscriber existed the whole time. **The engine half is committed,
  193ce62ef**: one `artifact.updated` event per finished run, naming `artifact_ids` and
  `document_ids`, fired whether or not a document's status changed — covers every
  `process_vision` tool. **`align_transcript` is now covered too (2026-09-27), both ways it can
  run**: the on-demand route `POST /api/artifacts/{id}/align-transcript` emits `artifact.updated`
  itself, because no run boundary can cover it — there is no run — and the workflow tool now
  reports its aligned ids under `artifacts`, the one key `collect_created_artifact_ids` reads.
  It had been returning each `artifact_id` inside `documents`, under a name the collector does
  not look at, so the artifacts landed silently. Pinned by
  `test_align_transcript_announces_itself.py` (both ids, fires with no status change, the
  broadcast comes AFTER the save, and a declined alignment broadcasts nothing) and
  `test_align_transcript_reports_its_artifacts.py`.
  **THE APP'S SUBSCRIBER EXISTS AND ALWAYS DID, audited 2026-09-27.** This entry said twice that
  it did not, and that sent every reader looking on the wrong side of the wire.
  `ArtifactEntityStore` conforms to `ChangeEventConsumer` with `changeDomains = ["artifact"]`,
  is registered at `LibraryManager.swift:263`, and bumps a per-document revision for every id in
  `event.documentIds` — deliberately NOT gated on whether it holds a bundle for that document
  (ruling of 2026-09-19, quoted in its own comment: a Preview pane showing document X with no
  Inspector bundle for X would otherwise never refresh). Both overlays observe it through an
  `artifactEntityRevision` folded into their geometry `.task(id:)` — `ZoomableImagePreviewMac`
  for images, `PDFPageWithToolbar` for PDF pages — alongside `FocusedArtifact.shared.id`, so
  either signal re-fires the load.

  **Why the wrong clause looked true for eight days.** The revision path could not fire for
  Kraken, because `align_transcript` reported its ids under a key the collector never read, so
  the event carried none. The CLICK path (`FocusedArtifact`) was the only one that could ever
  work — which is precisely the reported symptom. From outside, "the only thing that refreshes
  the overlay is clicking the item" is indistinguishable from "there is no subscriber". The
  diagnosis was right about the symptom and wrong about which side of the wire held the cause,
  and being wrong in that direction cost more than being vague would have.

  **Tag stays BROKEN**: this was seen fail on a screen, and it is not claimed until the
  maintainer runs Kraken again and the boxes
  appear on their own.
- `segment.kraken.segments-a-pdf-page` — **[PARTIAL]** (#4892) seen live 2026-09-19: the
  maintainer ran Kraken segmentation on one page of a PDF and it failed, while Apple Vision on
  the same page worked. Cause, verified in source: the Kraken branch of the shared vision
  pipeline (`workflows/tools/vision_base.py`) raises "split the PDF into page images first"
  for any file path ending in `.pdf`, and a PDF's page child resolves to the parent PDF's
  file, so every PDF page is refused. The Apple Vision and LLM branches render the page
  themselves. Expected: Kraken segments a PDF page by rendering that page through the SAME
  page-render seam the other vision modes use and segmenting the render; the geometry is
  recorded against the page, and its provenance names the render (page index, resolution).

  **THE ENGINE HALF IS BUILT AND PINNED** (audited 2026-09-27): `vision_base.py` has
  `_render_pdf_page_to_temp_png` and `_KRAKEN_PDF_RENDER_DPI = 300` (matching Apple Vision's,
  so Kraken is not the lower-fidelity render), and
  `test_kraken_segments_pdf_page.py` pins every clause of
  that expectation rather than the happy path alone: the PDF path is never handed to the
  segmenter, the temp render is cleaned up, the artifact lands on the page AND a separate
  assertion proves it does not land on the parent PDF, the geometry is normalised and so
  independent of the render's pixel size and DPI, and the provenance names the render
  (`metadata["pdf_page_render"] == {"page_index": 0, "dpi": 300}`).

  **[PARTIAL] and not [OK] because this was seen fail on a SCREEN.** A passing engine test is
  not that evidence, and the behaviour is not claimed until the maintainer runs Kraken on a PDF
  page in the app and the boxes appear. If they are produced and appear only after clicking the
  item, that is the overlay behaviour above (#4890) and not this one — two defects on one
  screen.
  No manual split step. Not yet checked: whether the refusal reaches the run log as a
  readable message or only as a failed run.
- `segment.overlay.artifact-event-covers-every-write-tool` — **[OK]** (→ #4890) every tool that
  writes an artifact announces it, so an overlay subscriber is not correct for some tools and
  silently stale for others.
  **There are TWO ways to be covered, and this entry's list was wrong twice for not saying so.**
  A tool either reports its ids under the `artifacts` key, which the run boundary's
  `collect_created_artifact_ids` reads and broadcasts, **or** it emits mid-run itself through
  `emit_workflow_artifact_changes`. Both are real coverage; the entry had been written from which
  TOOL the original fix was tested against (`process_vision`), so it named as gaps first three
  tools that report the key (`merge_geometry`, `similarity`, `catalogue`) and then three more that
  emit directly (`extract_all`, `extractors`, `import_artifacts`).
  **Two were genuinely uncovered and were fixed on 2026-09-27**, each needing more than a key
  because neither captured an artifact id at all:
  `date_extract` — which already announced the DOCUMENTS whose date columns moved and said nothing
  about the `dates` artifacts beside them — now records both save sites' ids and emits separately,
  deliberately not folded into the document emit, because a page whose columns did not move still
  gets a new artifact and folding them would rebuild this defect's own cause in a new place; and
  `cleanup`, whose `<key>_clean` replacement now announces itself from inside `_replace_artifact`,
  the one helper both call sites use, and stays silent when the save failed. Pinned by
  `test_date_and_cleanup_artifacts_announce_themselves.py`.
  **`artifact.created` and `artifact.updated` are ONE signal**, which is why the two mechanisms
  can use different names: dispatch is by DOMAIN — `ChangeEvent.domain` is the prefix before the
  dot, `LibraryChangeStream` delivers on that, and `ArtifactEntityStore.apply` guards on
  `event.domain == "artifact"` with no verb filter. The run boundary and the alignment route emit
  `updated`; the six mid-run emitters default to `created`.
  **That equivalence is now PINNED** — it holds because dispatch is by domain, and a tidy-up
  narrowing that guard to one verb would silence six emitters while every other test still passed.
  `fichero/Tests/Unit/general/Models/ArtifactEntityStoreTests.swift::testArtifactCreatedBumpsTheRevisionToo`,
  `::testCreatedAndUpdatedAreTheSameSignalForTheSameDocument` (one of each on the same document,
  asserted as a PAIR because the claim is their equivalence and not either alone) and
  `::testAnotherDomainsCreatedEventStillBumpsNothing` (the guard that must not be widened while
  doing the other two — `document.created` is a real event name and the likeliest near miss).

  The sentence this replaces said the equivalence was pinned by nothing and that the cases were
  owed. Replaced rather than deleted, as it asked to be: a spec that records what it is missing
  should be able to record that it stopped missing it, in the same place, so the reason the tests
  exist stays attached to them.
  The engine half is pinned here: `test_align_transcript_announces_itself.py` and
  `test_date_and_cleanup_artifacts_announce_themselves.py`, plus
  `test_align_transcript_reports_its_artifacts.py` for the run-boundary key.
- `segment.mcp.get` — **[OK]** (#4766) an MCP tool returns a segment with requested
  representations (`image+text`, or `vector`, or `text`→for-export). An AI can be *given*
  "these segments with their images" in one call.
  Was [MISSING]. Built in `fichero-mcp/src/fichero_mcp/openapi_tools_generated.py` as three separate
  tools (`fichero_segments_get`, `fichero_segments_get_picture`, `fichero_segments_list_readings`).
  Built: `fichero_segments_get` is generated from the segment read and returns the representations
  asked for; the picture comes back as its `href`, which `fichero_segments_get_picture` answers as an
  image. A vector is answered as not available until one is produced. Tests:
  `fichero-server/tests/unit/api/test_segment_representations_read.py::test_the_route_the_mcp_tool_and_the_command_give_the_same_segment`.
- `segment.cli.get` — **[OK]** (#4767) the same over the CLI (never curl/DuckDB direct).
  Was [MISSING]. Built in `fichero-cli/src/fichero_cli/openapi_surface_generated.py` (the generated
  commands for `GET /api/segments/{segment_id}`, its `/picture` and its `/readings`).
  Built: `fichero segments get <id> --representations image-crop,text`, generated from the same route.
  Tests: `fichero-server/tests/unit/api/test_segment_representations_read.py::test_the_route_the_mcp_tool_and_the_command_give_the_same_segment`.
- `segment.access.consumer-chooses` — **[OK]** (#4766) the consumer names which representations it wants;
  the server produces/returns only those (an index wants vectors, an agent wants
  image+text, an exporter wants text).
  Tests: `fichero-server/tests/unit/api/test_segment_representations_read.py::test_only_what_was_asked_for_is_produced`.
- `segment.test.rep-roundtrip` — **[GAP]** (#4890) produce → store → read back a representation; version
  bump retains the prior; absent kind reads as absent.
- `segment.test.cross-surface` **[OK]** (#4767) (HARD-GATE) — the same segment yields the same anchor +
  same text from backend, MCP, and CLI (the invariant the constitution requires).
  Tests: `fichero-server/tests/unit/api/test_segment_representations_read.py::test_the_route_the_mcp_tool_and_the_command_give_the_same_segment`.
- `segment.test.resource-safety` — **[GAP]** (#4890) vector/crop production is bounded and does not peg the
  machine (Article 4 resource-safety).

## Build order

Written 2026-11-30 from the tags above. Every behaviour tagged GAP, PARTIAL or BROKEN is in one
step; a behaviour tagged OK is in none.

### Stage 1 — What was seen wrong, and what the rest stands on

#### Step 1.1 — Boxes appear by themselves when segmentation finishes, on an image and on a PDF page
- Behaviours: `segment.overlay.refreshes-when-segmentation-finishes`, `segment.kraken.segments-a-pdf-page`
- Tests: fichero-server/tests/unit/workflows/test_segmentation_change_event_real_shape.py (extended), fichero-server/tests/unit/workflows/test_kraken_segments_pdf_page.py (extended), fichero/Tests/Unit/general/Models/ArtifactEntityStoreTests.swift (extended)
- Size: S

#### Step 1.2 — Every surface reads the one working pass, and a pass with no shapes says so
- Behaviours: `source.pass.working`, `source.pass.nothing-drawable-never-covers`
- Tests: fichero-server/tests/unit/api/test_one_working_pass.py (extended), fichero-server/tests/unit/api/test_pass_nothing_drawable_never_covers_to_spec.py (extended), fichero/Tests/Unit/general/Models/WorkingPassRankingTests.swift (extended)
- Depends on: 1.1
- Size: M

#### Step 1.3 — A dense page reads whole inside its bound (#4956)
- Behaviours: `source.store.dense-page-reads-whole-in-bound`
- Tests: fichero-server/tests/perf/test_dense_page_whole_read_perf.py (extended)
- Size: M

#### Step 1.4 — A converted result can be deleted and the page reads the same (#5066)
- Behaviours: `source.convert.words-move-with-the-boxes`, `source.convert.a-converted-result-can-be-deleted`
- Tests: fichero-server/tests/unit/maintenance/test_converted_box_origins.py (extended), fichero-server/tests/unit/api/test_conversion_undo_and_refusals.py (extended)
- Size: M

#### Step 1.5 — A pass keeps its own whole text (#5067)
- Behaviours: `source.pass.keeps-its-own-text`
- Tests: fichero-server/tests/unit/api/ (to write: test_a_pass_keeps_its_own_text)
- Depends on: 1.2
- Size: M

#### Step 1.6 — A line's words are one packed row (#5395)
- Behaviours: `source.words.packed-per-line`
- Tests: fichero-server/tests/unit/api/ (to write: test_words_are_packed_per_line)
- Size: M

#### Step 1.7 — The CLI says what a library database's space is (#5395)
- Behaviours: `source.store.space-is-reported`
- Tests: fichero-cli/tests/ (to write: test_cli_says_what_the_space_is)
- Size: S

#### Step 1.8 — A converted result nests word in line in region, and has a letter level (#5489)
- Behaviours: `source.convert.nests-by-containment`
- Tests: fichero-server/tests/unit/workflows/test_one_line_pass_read_many.py (extended), fichero-server/tests/unit/api/ (to write: test_conversion_nests_by_containment)
- Size: M

#### Step 1.9 — A half-converted project reads the same again (#5268)
- Behaviours: `source.convert.half-done-reads-the-same`
- Tests: fichero-server/tests/unit/maintenance/test_project_conversion_invisible.py (extended)
- Size: S

### Stage 2 — Pointing and statements

#### Step 2.1 — A claim names its segment, follows its box and survives a new segmentation
- Behaviours: `source.statement.on-segment`, `source.point.unpointed-anchor-follows-its-box`, `segments.claims-carry-box-anchor`
- Tests: fichero-server/tests/unit/api/test_anchor_resolution.py (extended), fichero-server/tests/unit/api/test_segment_statements.py (extended)
- Size: M

#### Step 2.2 — From a statement to its ink (#4932)
- Behaviours: `source.statement.both-ways`
- Tests: fichero/Tests/Unit/general/Models/InspectorStatementsTests.swift (extended)
- Depends on: 2.1
- Size: S

#### Step 2.3 — The review result's word boxes sit on their ink (#4615)
- Behaviours: `geometry.review-word-boxes-on-ink`
- Tests: fichero-server/tests/unit/workflows/ (to write: test_review_word_boxes_sit_on_their_ink)
- Size: S

### Stage 3 — What a tool is given

#### Step 3.1 — A tool is given a chosen set of segments, with a stated budget and an optional picture (#5026)
- Behaviours: `source.tool.scope-is-a-segment-selection`, `source.tool.text-follows-the-working-pass`, `source.tool.budget-reports-itself`, `source.tool.picture-is-optional-and-separate`
- Tests: fichero-server/tests/unit/workflows/test_a_tool_is_given_the_pages_reading.py (extended), fichero-server/tests/unit/workflows/test_every_page_reading_tool_is_given_the_page.py (extended)
- Depends on: 1.2
- Size: M

#### Step 3.2 — Every tool's result names its segments, one call for each model (#5026)
- Behaviours: `source.tool.results-name-their-segments`, `source.tool.each-model-gets-its-own-call`
- Tests: fichero-server/tests/unit/workflows/test_tool_results_name_their_segments_to_spec.py (extended)
- Depends on: 3.1
- Size: M

#### Step 3.3 — Run on Selection runs a tool on the selected segments only (#5230)
- Behaviours: `source.tool.run-on-selection`
- Tests: fichero-server/tests/unit/workflows/ (to write: test_run_on_selection), fichero/Tests/Unit/general/Models/ (to write: RunOnSelectionTests)
- Depends on: 3.1
- Size: M

### Stage 4 — Representations (the first slice)

#### Step 4.1 — A segment's representations keep their versions, and producing them is bounded (#4890)
- Behaviours: `segment.rep.versioned`, `segment.test.rep-roundtrip`, `segment.test.resource-safety`
- Tests: fichero-server/tests/unit/api/test_segment_representations_read.py (extended)
- Size: M

#### Step 4.3 — The Inspector shows a segment's representations and their versions (#4765)
- Behaviours: `segment.inspector.shows-representations`, `segment.inspector.source-anchor`, `segment.inspector.version-visible`
- Tests: fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift (extended)
- Depends on: 4.1
- Size: M

#### Step 4.4 — Vectors, search entries and word-level analysis name their segment (#5547)
- Behaviours: `source.derived.recomputable`
- Tests: fichero-server/tests/unit/api/test_segment_pictures.py (extended), fichero-server/tests/unit/db/ (to write: test_derived_things_name_their_segment)
- Depends on: 4.1
- Size: M

#### Step 4.5 — Recognised text regions are drawn on images and PDFs, off until asked for (#4418)
- Behaviours: `segment.overlay.recognized-text-regions`
- Tests: fichero-server/tests/unit/api/test_pdf_text_layer_segments.py (extended), fichero/Tests/Unit/general/Models/ (to write: TextRegionOverlayTests)
- Depends on: 1.1
- Size: M

#### Step 4.6 — A split page's segments trace back to the original scan (#1647)
- Behaviours: `segment.provenance.derived-from-split-page`
- Tests: fichero-server/tests/unit/api/ (to write: test_split_page_segments_trace_the_scan)
- Size: M

### Stage 5 — Tables and forms

#### Step 5.1 — A cell has its row, column, spans and header kind as fields (#4928)
- Behaviours: `source.segment.table-cells`, `source.table.cell-text-is-lines`
- Tests: fichero-server/tests/unit/formats/test_transkribus_real_files.py (extended), fichero-server/tests/unit/api/ (to write: test_table_cells_are_segments)
- Size: M

#### Step 5.2 — Table extraction makes cell segments, and a table reads out as data (#4928)
- Behaviours: `source.table.extraction-makes-cells`, `source.table.reads-out-as-data`, `source.segment.table-as-data`
- Tests: fichero-server/tests/unit/workflows/test_tool_results_name_their_segments_to_spec.py (extended), fichero-server/tests/unit/api/ (to write: test_a_table_reads_out_as_data)
- Depends on: 5.1, 3.2
- Size: M

#### Step 5.3 — A row of a table feeds the knowledge graph (#4928)
- Behaviours: `source.table.row-feeds-the-graph`
- Tests: fichero-server/tests/unit/api/ (to write: test_a_table_row_feeds_the_graph)
- Depends on: 5.2
- Size: M

#### Step 5.4 — A table and its cells are drawn in the app
- Behaviours: `source.table.is-a-segment`
- Tests: fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift (extended)
- Depends on: 5.1
- Size: M

#### Step 5.5 — A form's label and its answer are proposed as a typed link (#4928)
- Behaviours: `source.form.label-and-answer`
- Tests: fichero-server/tests/unit/api/test_typed_links.py (extended)
- Size: S

### Stage 6 — Links, flows and the canvas

#### Step 6.1 — The other link records converge on the one typed link
- Behaviours: `source.link.typed`
- Tests: fichero-server/tests/unit/api/test_typed_links.py (extended)
- Size: M

#### Step 6.2 — A link end can be an entity, and links chain to a depth (#4931)
- Behaviours: `source.link.end-is-entity`, `source.link.any-depth`
- Tests: fichero-server/tests/unit/api/test_typed_links.py (extended), fichero/Tests/Unit/general/Models/InspectorLinksTests.swift (extended)
- Depends on: 6.1
- Size: M

#### Step 6.3 — A segment is a card on a canvas, and a link drawn there is a typed link (#4931)
- Behaviours: `source.canvas.segment-as-card`, `source.canvas.links-are-links`
- Tests: fichero-server/tests/unit/api/ (to write: test_a_segment_is_a_card_on_a_canvas)
- Depends on: 6.1
- Size: M

#### Step 6.4 — A flow that crosses passes reads straight through
- Behaviours: `source.segment.flow`
- Tests: fichero-server/tests/unit/api/test_document_derived_text.py (extended), fichero-server/tests/unit/api/test_reading_orders.py (extended)
- Depends on: 1.2
- Size: M

#### Step 6.5 — A segment link opens on iOS, and says why when it cannot (#5164)
- Behaviours: `source.segment.reference-opens-on-every-device`
- Tests: fichero/Tests/Unit/general/Models/SegmentReferenceTests.swift (extended)
- Size: S

#### Step 6.6 — Readings and marks are carried across from the match review (#5165)
- Behaviours: `source.segment.carry-from-the-review`
- Tests: fichero/Tests/Unit/general/Models/ImportedPageDrawsItsBoxesTests.swift (extended)
- Size: S

### Stage 7 — Structure beyond the page's ladder

#### Step 7.1 — A segment sits in a logical unit across pages, and a shape can span an opening (#4927)
- Behaviours: `source.segment.physical-and-logical`, `source.segment.opening`
- Tests: fichero-server/tests/unit/api/ (to write: test_logical_units_and_openings)
- Size: M

#### Step 7.2 — A node made from part of a page is a segment with a shape (#4927)
- Behaviours: `source.segment.node-has-its-region`, `source.segment.structured-from-prototype`
- Tests: fichero-server/tests/unit/api/ (to write: test_a_node_has_its_region)
- Depends on: 7.1
- Size: M

#### Step 7.3 — A layout model's region labels are mapped to SegmOnto zones (#6749)
- Behaviours: `source.segment.layout-model-kinds-mapped`
- Tests: fichero-server/tests/unit/workflows/ (to write: test_layout_labels_to_segmonto)
- Size: M

### Stage 8 — Several images, recordings and maps

#### Step 8.1 — Two images of a page are tied by points, and a shape crosses only through them (#4926)
- Behaviours: `source.image.alignment-points`, `source.segment.no-guessing-across-images`
- Tests: fichero-server/tests/unit/api/test_gcps_on_another_image.py (extended), fichero-server/tests/unit/api/ (to write: test_image_alignment_points)
- Size: M

#### Step 8.2 — A rescan strands nothing unsaid, and an image can carry a scale (#4926)
- Behaviours: `source.image.rescan-strands-nothing-silently`, `source.image.physical-scale`
- Tests: fichero-server/tests/unit/api/ (to write: test_a_rescan_says_what_did_not_cross)
- Depends on: 8.1
- Size: M

#### Step 8.3 — A stretch of a recording is a segment like any other (#4933)
- Behaviours: `source.segment.time-span`
- Tests: fichero-server/tests/unit/models/test_anchor_shapes.py (extended), fichero-server/tests/unit/api/test_segments_write_actions.py (extended)
- Size: M

#### Step 8.4 — Control points, a segment's place in the world and the place it names (#4933)
- Behaviours: `source.geo.control-points`, `source.geo.segment-to-world`, `source.geo.names-a-place`
- Tests: fichero-server/tests/unit/api/test_gcps_on_another_image.py (extended)
- Depends on: 6.2
- Size: M

### Stage 9 — One pass from several

#### Step 9.1 — A person composes a pass from layers of other passes (#5232)
- Behaviours: `source.pass.compose-from-layers`, `source.pass.compose-carries-text-through-matches`, `source.pass.compose-keeps-its-sources`
- Tests: fichero-server/tests/unit/api/ (to write: test_a_pass_is_composed_from_layers)
- Depends on: 1.2
- Size: M

### Stage 10 — Lines the segmenter missed

#### Step 10.1 — The two free measures are recorded on every page and line (#6185)
- Behaviours: `source.segment.check-lines.ink-outside-measured-free`, `source.segment.check-lines.dropped-words-measured-free`
- Tests: fichero-server/tests/unit/recipes/test_prepare_answers_per_folder.py (extended), fichero-server/tests/unit/recipes/ (to write: test_check_lines_free_measures)
- Size: M

#### Step 10.2 — The check is asked in Set Up, placed like any step and priced first (#6185)
- Behaviours: `source.segment.check-lines.asked-in-set-up-per-project`, `source.segment.check-lines.runs-where-the-reader-runs`, `source.segment.check-lines.cost-shown-first`
- Tests: fichero-server/tests/unit/recipes/test_prepare_answers_per_folder.py (extended), fichero-server/tests/unit/recipes/ (to write: test_check_lines_step)
- Depends on: 10.1
- Size: M

#### Step 10.3 — A model proposes missing lines and dropped words, once for each page (#6185)
- Behaviours: `source.segment.check-lines.model-proposes-missing-lines`, `source.segment.check-lines.model-proposes-dropped-words`, `source.segment.check-lines.never-twice`
- Tests: fichero-server/tests/unit/recipes/ (to write: test_check_lines_proposals)
- Depends on: 10.2
- Size: M

#### Step 10.4 — An accepted proposal trains the segmenter (#6185)
- Behaviours: `source.segment.check-lines.corrections-train`
- Tests: fichero-server/tests/unit/recipes/ (to write: test_check_lines_corrections_train)
- Depends on: 10.3
- Size: S

## Test matrix

To be filled at approval. The hard gate will be: the same segment gives the same id, shape,
image and picture from the engine, MCP, the command line and the app.

## Rulings

- **2026-10-04 (#5395):** Apple Vision's word boxes are kept (they are worth showing later), and the
  word pass keeps running, but they are stored compactly: one packed row per line holding that line's
  words with integer coordinates, not one row per word (about 2 MB a photo is too much). See
  `source.words.packed-per-line`.
- **2026-11-30 (history):** `build-notes-shapes-and-anchor.md` (slice 7, shapes beyond the rectangle,
  #4925) and the vocabulary, tools and worked examples of `source-survey.md` (survey of 2026-09-19)
  that this slice rests on were folded into this spec and removed.
- **Ruled 2026-10-04 (design lead, applying the spec's own lean):** a representation is both a
  file payload (like the existing `_segment_image` derivatives) and a metadata row. `Transcription`
  is already first-class: the passes and their readings on segments are the transcription record (`source-model.md`).
  (From the first slice's spec, folded in 2026-11-30.)
- **Answered by what is built (2026-10-04):** ALTO and PAGE XML both export today
  (`fichero_server/api/routes/document/page_export.py`; `formats/alto.py`, `formats/pagexml.py`).
  The first slice's question of which standard to export first was answered by
  `source-model.md`, Rulings 2026-09-19 item 19: PageXML, TEI and ALTO all first.

## Open questions

Most were ruled on 2026-09-19: see "Rulings of 2026-09-19" and "Still open" in
`source-model.md`.

Still open, from #5026 ("What a tool is given"): (1) the **budget**: how many tokens or segments a
tool may be sent, who sets it (the tool, the model, the project), and what is left out first when
it is exceeded; nothing rules this yet. (2) how a **character stretch** inside one reading is
addressed as a scope, and whether it needs the anchor's text-position form or a segment of its
own. (3) how the **maker mark** is written into the compact line, and how a project's own working-pass
rule shows up there when the page holds several readings. (4) whether **more than one model**
receiving the same scope is one call or several. Settled and not reopened here: the trust order
(a person's line outranks a machine's), the compact text form rather than SVG, and cutting the
picture to the shape.
- **Answered** (design lead 2026-10-04, applying the spec's lean): (2) A character stretch inside one reading is addressed by the anchor's text-position form, with no new segment.
- **Answered** (design lead 2026-10-04, by the existing design): (3) A tool is given only the working pass's reading (ruled 2026-09-26, "What a tool is given"), and the maker tag is built as `provenance_kind`.
- **Answered** (design lead 2026-10-04, applying the spec's lean): (4) Sending the same scope to more than one model is several calls, one per model, fanned out.

- **Ruled 2026-10-29 (owner, paraphrased), check the lines:** asked per project in Set Up with a suggested default; runs wherever a model can run, through the same placement as the other steps; must catch words dropped inside the reading order, not only marginalia, so a second free measure (uncovered ink inside the line, or characters against width) scopes it beside the ink-outside measure. The default model is the Read step's when it is a vision model, else the local vision model; 3 % ink outside, 15 % uncovered ink and 60 % of the characters-per-width median are the thresholds, each per project. Nothing is open.

Still open, the representations slice (from the first slice's 'For the owner' list, 2026-12-01, #6749):
- #4890 is cited on eight representations lines (rep.versioned, honest-absence, source-anchor, version-visible, consumer-chooses and four tests) that are not about the Kraken overlay; options: give them issues of their own (lean: one per Step of Stage 4) or leave the citation.
- The representations slice is DRAFT and awaits approval before any code: approve as it stands (lean: slice-0 is small and built on existing data) or change the slice order.
- Resource safety and segment export are in no step: export belongs to the Exporter Manager epic (#4640), resource safety waits for vectors; lean: leave both out of this slice.
- #4764: a reading in the readings list has no version number. The `text` representation reports its reading's place, oldest first, among the segment's transcriptions at its level; options: the readings list reports the same place (lean: nothing new is stored) or a stored number per reading.
- #6749 region metadata (note, free fields) is a product choice: free key/value fields on the segment (lean: one place, exported in each format's own slot) or a fixed set of fields.

## History

- **2026-11-30:** the build notes for slices 2 to 6 (the identity and storage build notes: the change stream's
  segment ids, the segment and pass records, matches and forwarding notes, versions, first-edit conversion) were
  folded into the behaviours above as `Built` notes, and the file was removed. The app's first slice went to
  `segment-editor.md` (`source.app.*`), and the two library-name behaviours to `source-model.md`.
- **2026-11-30:** the build note for slices 8 to 10 (readings, the cascade, orders and links) and the
  acceptance run of 2026-09-27 were folded in and their files removed. Slice 8b (whole-project
  conversion) is held by `source.convert.*`, slice 10 by `source.order.named-multiple`,
  `source.order.next-previous`, `source.segment.flow` and `source.link.*`; the acceptance run's
  order findings are on `source.order.named-multiple` and its list timings on
  `source.store.dense-page-reads-whole-in-bound`.
- **2026-11-30:** the UX-wiring audit of 2026-09-27 (where the app reaches what the engine does) and
  the Inspector build note of the same day were folded into the owner specs and removed. Held here
  as `Built, app half` notes: `source.segment.versioned-alone`, `source.segment.curved-baseline`,
  `source.segment.picture-by-shape`, `source.segment.flow`, `source.segment.table-cells`,
  `source.pass.named-authored`, `source.order.next-previous`, `source.link.typed`,
  `source.statement.on-segment`, `source.statement.both-ways`, `source.segment.match-record` and
  `source.segment.citable`. The Inspector's rulings are in `segment-editor.md`.
- **2026-11-30:** the first slice's spec (segment representations, #4635, epic #4639: reading a
  segment's picture and text across the engine, the Inspector, MCP, the CLI and export) was folded
  in and its file removed. Its behaviours keep their `segment.*` ids under "Representations" in the
  Behaviors, re-tagged against the code; five were already held by another behaviour and were not
  repeated (`segment.read.list`, `segment.rep.honest-absence`, `segment.read.transcriptions`,
  `segment.test.transcription-language`, `segment.export.map`; the paragraph at the head of
  "Representations" names where each is held). Every behaviour that was not built got a step in
  the build order on the same day.

## Triaged from the backlog (2026-10-04)
- `source.tool.each-model-gets-its-own-call` **[GAP]** (#5026): when the same scope goes to more than one model, each model gets its own call, fanned out, never one combined call.
- `segments.claims-carry-box-anchor` — **[GAP]** (#970) a claim extracted from transcribed text carries the box/segment it was read from
- `segment.test.artifact-type-contract-clean` — **[OK]** (#4910) check_artifact_type_contract passes: entity_merge_proposals is produced and queried by name.
  Was tagged GAP (triaged in the first slice's spec). Built: `scripts/check_artifact_type_contract.py` passes on the tree of 2026-11-30 ("every artifact type the client queries is written by some server path"). Tests: `fichero-server/tests/unit/scripts/test_check_artifact_type_contract.py` (the guard can fail, and on the right thing).
- `geometry.review-word-boxes-on-ink` — **[GAP]** (#4615) word boxes in the Transcription Review artifact sit over the right ink (data-side defect on one test page).
- `source.pass.nothing-drawable-never-covers` **[PARTIAL]** (#4955; the covering half: `test_the_engine_serves_the_drawn_pass.py`; the page saying so, served as `PassRead.shapeless` on the working pass when another pass is drawn: `fichero-server/tests/unit/api/test_pass_nothing_drawable_never_covers_to_spec.py`, written 2026-10-17 and not yet run; owed: the OpenAPI/Swift regen and the app's note): a result whose shapes are all unusable (zero width or height) never hides a lower-ranked result that has boxes to draw, and the page says the chosen result had no usable shapes. (Items 1-3 and the audit-id fix landed in cb304e65a.)
- `source.store.dense-page-reads-whole-in-bound` **[PARTIAL]** (#4956; the read half: `fichero-server/tests/perf/test_dense_page_whole_read_perf.py`): a dense page (20,000 segments) reads whole, with no filter and cold, in **500 ms, a TARGET** (ruled 2026-10-17; never a measured fact: it is measured by that named perf test on the M4, idle, and the test asserts it only then). One unmeasured run on the busy Pro M1 took 7.2 s, so the read does not meet the target yet and needs work; and moving one box on an already converted page does not re-read every result on that page. Was measured on a real page on 2026-09-27 (the acceptance run; MacBookPro17,1, M1, macOS 27.0, engine from source, median of 5 runs after one discarded cold run, 1-minute load about 15, so void by the trial's rule): listing the segments of the densest test-corpus page (4,525 segments) took 381 ms (max 797 ms), a 20-segment page 20 ms, the library-scoped list paged by 1,000 over 6,739 segments 583 ms, and one line's readings 4.3 ms.
- `source.pass.keeps-its-own-text` **[GAP]** (#5067): a pass holds its own whole text, even with no lines or with lines that come later, a source may carry several text passes and the person chooses the canonical one, and workflows write their text as a pass, including when they run on lines. (Ruled by the maintainer 2026-10-01.)
- `source.segment.reference-opens-on-every-device` **[GAP]** (#5164): a fichero:segment link opens its page with the segment selected on iOS as on the Mac, and a link that cannot be resolved says why instead of only beeping. (Links section 13494cbb7 and the macOS handler e041b2882 landed; `source.link.any-depth` and `source.form.label-and-answer` stay owed.)
  Route: `GET /api/segments/{segment_id}/reference`.
- `source.segment.carry-from-the-review` **[GAP]** (#5165): after accepting a proposed match in the Segments pane, the person can carry its readings and marks across from the same list, and the head's count updates as soon as a match is reviewed. (Review itself landed in fca401334.)
- `source.tool.run-on-selection` **[GAP]** (#5230): one Run on Selection… (Segment menu, right-click, the Inspector for one segment) runs a segment-scoped tool on just the selected lines, words or regions: transcribe (VLM, Kraken, Apple Vision) writes a machine reading on each, word segmentation and line detection write child segments under each. One ⌘Z per run, a pre-run estimate for the selection, and never over a person's reading.
- `source.words.packed-per-line` **[GAP]** (#5395): Apple Vision's word boxes are kept and the word pass keeps running, but a line's words are stored as one packed row per line with integer coordinates, not one row per word, so a photo's words no longer cost about 2 MB; the words still read back with their boxes for showing later. (Ruled 2026-10-04.)
