# Source Model — how a source is represented — Design Spec (#TBD)

> Milestone: source-model
> Manual: docs/contributor_manual/guide/02-the-node-model.md (the model a source sits in; the researcher-facing
> "How Fichero represents a source" section is authored in the user manual and is tracked by the slice files).
>
> Design-led (Testing Constitution). The creative director owns this intent; tests enforce it;
> code makes them pass. **Status: APPROVED 2026-10-26 by the maintainer.**
> This approves the FOUNDATION only: the intent, the rulings, the words, the map of the other files and its own three
> behaviours of that day (under "Behaviors"; the source model review, #8185, added the three store contracts, so the
> foundation now has six). The slice files hold the rest of the behaviour ids, each tagged [GAP] with its issue
> on milestone 322, and are approved one at a time.
> Tags (when behaviours arrive): **[OK]** built and tested · **[PARTIAL]** built, partly proven
> · **[GAP]** intended, never built · **[BROKEN]** code contradicts the rule.
>
> The name "source model" follows the maintainer's wording (the source is the page; a segment
> is everything on it). **One milestone for the whole set** (ruled 2026-09-19): every file in
> this folder's new set declares `Milestone: source-model` (GitHub milestone 322). That is
> deliberate; do not "fix" it to one milestone for each file.
> Under "The design", what the maintainer has ruled is listed first ("Ruled"); the rest is
> PROPOSED until ruled.

## Intent (the design)

Everything Fichero knows comes from somewhere on a source. A transcription, a translation, a
note, a workflow result, a knowledge-graph claim or entity: each one must be able to point at
the exact place it came from. Not just "this page", and not just "this run of characters in a
text editor", but the ink itself, as finely as the work needs.

This is more fundamental than the knowledge graph. The knowledge graph, transcription,
workflows, search and export all stand on it. So it gets its own spec area, and one model.
Every claim in the knowledge graph points at a segment.

The goal is to represent a page properly, once, so that Fichero is truly useful for:

- **under-resourced languages and scripts**, including ones with poor or no model support, no
  settled script, or no place in Unicode;
- **writing in any direction**: left-to-right, right-to-left, vertical, mixed on one page or in
  one line, and writing that follows a curve;
- **annotation**: glosses, interlinear notes, marginalia, commentary that answers commentary,
  by several authors over several centuries on the same page.

The maintainer does not want to decide, case by case, what a palaeographer of tenth-century
Spain needs versus one of early Arabic or of Aramaic. The model must be general enough that
each of them finds what they need already there. The worked examples in the prior-art sections
of `readings-and-apparatus.md`, `languages-scripts-signs.md` and `segments-and-geometry.md`
are the test.

## Prior art / best practices

We adopt; we do not invent. The field was surveyed on 2026-09-19 against primary sources; a fact
marked "not verified" was not confirmed, and web facts go stale. Each slice holds the part of the
survey its design rests on, with the source links: the standards and training data in
`formats-and-training.md`; SegmOnto, the tools that hold structure and links, and the worked
examples for links, furniture, pictures and maps in `segments-and-geometry.md`; the worked
examples for readings, hands and campaigns, the transcription levels and the letterform model in
`readings-and-apparatus.md`; the registries, sign lists and the worked examples for direction in
`languages-scripts-signs.md`; the editors in `segment-editor.md`. This file holds what the model
as a whole takes from other document models.

| Model | Ideas worth taking | What it gets wrong for manuscripts | Source |
|---|---|---|---|
| **Docling** (IBM) | a tree whose items point to each other by reference; body versus page furniture; captions, footnotes and references as lists on the figure they belong to; pictures carrying classifications and descriptions with their own provenance; forms as a small graph of keys and values; table cells that point at a text item | boxes only; no baselines, direction, script, competing readings, hands or glyphs | https://docling-project.github.io/docling/concepts/docling_document/ |
| **hOCR** | polygon and box; baseline; text angle; character cuts and per-character confidence on a line without making character records; a flow id for text that continues across columns or pages; scan resolution and an image checksum | one reading | https://github.com/kba/hocr-spec/blob/master/1.2/spec.md |
| **Azure / AWS / Google document AI** | polygons everywhere; paragraph roles (header, footnote, page number); spans into one text stream as a second way to point; selection marks with a state; table cells with spans and header kind; a handwriting flag | the flat text stream is treated as the truth; reading order is implied | https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/prebuilt/layout |
| **Surya** | keeps the model's own label beside the tidy one; an explicit reading-order number | boxes; one reading | https://github.com/datalab-to/surya |
| **DocLayNet** | pages annotated two or three times on purpose: disagreement is data | boxes | https://huggingface.co/datasets/ds4sd/DocLayNet |

Ten things these models get wrong, which ours must not:

1. Rectangles as the geometry. Ours: a shape, with the box worked out from it, never typed in.
2. One reading for each region. Ours: a set of readings.
3. Reading order left implicit. Ours: named orders, stored.
4. Language and direction once for a page. Ours: at any level, inherited downward.
5. A flat text stream as the truth. Ours: the stream is worked out from the segments.
6. Normalisation baked into the text. Ours: every reading says how normalised it is.
7. Skipped levels with no warning. Ours: an export says what it could not carry.
8. No record of which image, at what size. Ours: every shape names its image, and the image has a
   size and a checksum, so shapes do not rot when a page is rescanned.
9. One number called "confidence". Ours: three different things: how sure the machine was, how
   sure the scholar is, and how damaged the page is.
10. Unicode assumed. Ours: a sign list can be the identity, with no code point at all.

## The files

| File | What it holds |
|---|---|
| `source-model.md` | this file: intent, rulings, the words, what exists today, the rulings of 2026-09-19 and what is still open |
| `segments-and-geometry.md` | identity, shape, images, the ladder, passes, reading orders, links, maps, versions, storage |
| `readings-and-apparatus.md` | readings, written and read, hands, campaigns, the three kinds of "sure", letterforms, the researcher's marks |
| `readings-and-runs.md` | what a run makes, the one name for each thing a run made, the working reading and its reason, the lists in every view, comparing two readings (#9543) |
| `languages-scripts-signs.md` | language, script, encoding, the cascade, direction, declared signs, sign lists, fonts, input |
| `segment-editor.md` | the native editor in the Source view, the Segments pane, the Pencil, the performance trial, accessibility |
| `formats-and-training.md` | every format in and out, validation, loss reports, the training loop, measuring a model |
| `models-chains-and-projects.md` | one card for every model, jobs with typed inputs and outputs, chains as workflows, how a result was made, projects and onboarding, finding models, the synced folder |
| `synced-folder.md` | a project tied to a folder: outputs kept current (the exporter's continuous export), files taken in (a trigger for the one import path), conflicts shown |
| `rights-and-access.md` | rights, consent, community labels, restriction, redaction, removal (in the set by ruling; how it meets the permissions that already exist is blocked on the maintainer) |

**How to read the set.** This file first: it gives the whole shape. Then, for depth, in this
order: Segments and geometry; Readings and apparatus; Languages, scripts and signs; The
segment editor; Formats and training; Models, chains and projects; Rights and access. The
survey of the field is the evidence, and it is in each file's "Prior art / best practices". The two older files in this folder
(`segment-representations.md`, `historical-text-normalization.md`) are the earlier work; where
they differ from this set, this set wins. (A third, the staged plan `archival-data-model-plan.md`,
was converted into behaviours and build-order steps on 2026-11-30 and removed: see "Where the
staged plan's phases live" below.)

## The design

### Ruled (maintainer, 2026-09-19)

- **All of it, done properly, from the start.** The whole scholar's apparatus is in the model
  from the beginning: hands, campaigns, certainty and damage, written-versus-read, named
  reading orders, typed links, declared signs. Not a core now and the rest later.
- **Engine and app together.** Everything the model can hold can be got into Fichero, seen in
  Fichero, and edited in Fichero. A thing stored but not visible is not done.
- **Fichero has its own model**, richer than any one standard. The standards are ways in and
  out, not the model.
- **Every format goes both ways.** The XML formats, the columnar format, Kraken's formats and
  YOLO's are all import *and* export.
- **Open to what we do not know yet.** An Indigenous script nobody has encoded, an ancient
  language with no glyphs in any font, a practice no standard describes: the model must be
  able to hold it and the app must be able to show it, without waiting for a new version of
  Fichero.

- **Build on what is there, and go deep.** The existing anchor, readings, images-per-page and
  region editing are the base; this design develops and expands them. It does not start again.
  The purpose of this spec is to describe the whole thing properly first. The order of
  building is decided afterwards, from the finished spec.
- **Two known shortfalls the design must close.** The Source view's editor cannot yet handle what
  this model describes. And Fichero cannot yet hand out, or take in, the picture of one
  segment (a sign, a word, a line) the way Kraken training needs.
- **A researcher's own marks go on any segment.** Notes, highlights, stars and tags, and a
  segment's place in a reading order, work at every level of the ladder, the same way they
  work on a whole document.

- **The words.** The **source** is the page (and the group of pages it belongs to). A
  **segment** is everything on it: every region, line, word, character, stroke, picture, note
  and gloss. Things in Fichero point at segments; segments belong to a source.
- **The editor is native.** Segments are edited in a SwiftUI editor in the Source view, so that one
  editor works on the Mac, the iPad and the iPhone, feels like a Mac app, and takes the Apple
  Pencil. SVG is an export format, and a web editor is not the plan. The field's web tools are
  surveyed for their ideas, not their code.

- **It reaches the rest of Fichero.** Embeddings, the knowledge graph, content, the Reader and
  workflows all work on segments (see "What stands on segments"). The Reader must be able to
  show any script, language and reading direction.
- **Models are described one way.** Every model Fichero can use (vision-language models, Apple
  Vision, Kraken's baseline and reading models, layout detectors, spaCy pipelines, embedding
  models) is described in one consistent way, the same in the app, over MCP and on the command
  line: what it does, what it takes in, what it gives out, which languages, scripts and
  periods it suits. Fichero can also look for good models where the field keeps them.
- **Steps chain, and the chain is visible.** One model's output feeds the next (Kraken finds
  the baselines; Apple Vision or a local model reads each line; another corrects it). How any
  reading or pass came to be, step by step, can always be seen, and the chain is offered
  through workflows and the workflow bar.
- **A project sets itself up.** A **project** is what Fichero has called a library (the new
  name is decided; the app has not been renamed yet). Language and models have been one
  setting for the whole app. Now each project (palaeography here, twenty-first-century notes
  there) has its own settings window and its own onboarding, with a default chain and best
  practice chosen from its languages, scripts and period.
- **The Preview becomes the Source view.** Also decided, also not yet carried through the app.
  This set uses the new names. Code paths and older specs still say Library and Preview.
- **A synced folder.** A project can be tied to a folder. Its outputs (the XML and the rest)
  are written there and kept up to date as the work goes on.

(Models, chains and projects are specified in `models-chains-and-projects.md`; the synced
folder in `synced-folder.md`; the Source view's editor in `segment-editor.md`.)

### Open to what we do not know yet

How the "open to what we do not know yet" ruling is met:

- **Every vocabulary is open.** Segment kinds, link types, reading kinds, directions, ink
  passes, damage reasons: each ships with a standard default list and a project can add its
  own terms. A term is data, not code.
- **A sign is never required to be a character.** A declared sign needs only a name and a
  picture cut from a real page. A whole script can be built up this way, sign by sign, from
  the sources themselves, and transcribed, searched, compared and exported.
- **Nothing unrecognised is thrown away.** An import that meets something the model has no
  field for keeps it, attached to the segment, labelled with where it came from, and writes it
  back on export.
- **What can be stored can be shown.** A reading made of declared signs shows their pictures
  in line. A direction the Reader cannot lay out as text is shown on the image, in place.

### The model in one page (proposed until ruled; detail in the slices)

```
collection  >  codex unit  >  quire  >  leaf  >  page (recto, verso)  >  region
            >  line or column  >  word  >  character  >  stroke
```

A **group of pages** is any set of pages taken together: a codex unit, a quire, an **opening**
(two facing pages), a letter, a case file. (The same ladder, with its detail, is in
`segments-and-geometry.md`.)

Every level, and every picture, seal, table, mark and map symbol, is a **segment**: one
primitive with a kind. A segment has:

- a **lasting id**: the one thing Fichero lacks today, and what everything else hangs from;
- a **shape** (point, line or area; a curved baseline for writing) on a **named image** of the
  page;
- a place in the **ladder**, in a **logical unit** (a letter, an entry), in a **pass**, and in
  one or more **named reading orders**;
- **typed links** to other segments, to any depth;
- **language, script and direction**, inherited from above unless set;
- a set of **readings**, each of a kind and, for a transcription, a level, in a language and a
  script, each with its author; one chosen per kind and level (the kinds and levels are
  `readings-and-apparatus.md`'s; which step makes which is `processing-model.md`, section C);
- a **hand** and a **campaign**; the **state of the page** there; the scholar's
  **certainty**; the machine's **confidence**: three separate things;
- **signs** that need not be characters;
- the researcher's **notes, highlights, stars and tags**;
- the **statements** of the knowledge graph that rest on it;
- its own **versions**;
- its **picture**, cut to its shape, on request.

### The words (one meaning each)

| Word | Means | Replaces |
|---|---|---|
| **project** | one research undertaking with its own file, settings and onboarding | "library" (the Library pane's own name is an open question) |
| **Source view** | the pane that shows a source's image and, with a segment focus, edits its segments | "Preview" |
| **source** | the page, the group of pages it belongs to, or a recording | |
| **segment** | anything on a source, at any level, with a lasting id | the older "a segment is one anchor" |
| **pass** | one authored set of segments over a source: a model run, a person's layout, an import. The **working pass** is the one the Reader, search and export use; in a strict project only a person makes a pass the working pass | "layer", in its first sense |
| **campaign** | one campaign of writing on the page: main ink, rubric, later vowels, under-text | "ink layer" |
| **reading** | what someone or something says a segment reads: text, translation, description | the older plan's "transcription", and its "edition" (now a reading's **kind** and **level**) |
| **mark set** | one researcher's notes, highlights, stars and tags | |
| **worked-out things** | pictures, vectors, search entries, word-level analysis, made from segments and readings | the older spec's "representations" |
| **profile** | a named, shareable set-up for a kind of project ("Spanish palaeography"): languages, scripts, chain, models, guideline | the older plan's per-document "Profile" hinge is retired: a project's profile, plus overrides lower in the cascade, does its job |
| **job** | a step's kind in the code; on screen it is a Step (`processing-model.md`, sections A and B) | |
| **chain** | steps in order; on screen it is a Recipe (`processing-model.md`, section A) | |
| **recipe** | the plan for a project, its steps in order; defined in `processing-model.md`, section A; the file is `models-chains-and-projects.md`'s | |
| **sign** | the unit of a script; a **declared sign** is one with no Unicode character | "declared glyph" |
| **flow** | a named reading order over text that continues across a column, page or picture | |
| **projection** | a cut-down copy made for one purpose (an export, a training set, the synced folder) that can always be made again from the project | |
| **match**, **forwarding note** | how identity is followed between passes, and after merge, split or delete | |

The word **layer** is retired for sets of segments and for ink. It keeps its ordinary meaning
elsewhere (the audited action layer; a PDF's text layer; PageXML's own z-layers).

Behaviour ids in this set begin `source.`. The ids beginning `segment.` belong to the first
slice (`segment-representations.md`) and stay as they are.

### What stands on segments

The point of doing this properly is that everything else in Fichero gets better footing:

- **Content and the Reader.** A page's text is worked out from its segments, a reading order
  and the chosen readings. The Reader shows it in the right direction, with glosses and notes
  in their places, and every word can lead back to its ink.
- **Search and embeddings.** A search result lands on a **segment**, not just a page. Text
  vectors are made from readings; picture vectors from segment pictures. So "find this word",
  "find passages like this one", "find signs that look like this one" and "find pages laid
  out like this" are all the same kind of question at different levels. Every vector names
  the segment, reading, model and version it came from. Background work stays throttled.
- **The knowledge graph.** A mention, a claim and an entity's evidence point at segments.
  Extraction runs over segments, so it knows each passage's language and script, can leave
  out page furniture, and can treat a gloss as a gloss. Clicking a sentence in the readable
  paragraph shows the very words on the page. A place named on a map ties to the place
  entity. A hand can be an entity (a scribe is a person). Merging or re-transcribing does not
  break a claim's evidence.
- **Workflows.** A tool takes segments in and gives passes and readings out. "Run on the
  selection" can mean these three lines. Machine output always arrives as a new pass or a new
  reading, never over a person's work.
- **Language tools.** Normalising, dating, name-matching, translating and transliterating
  (`historical-text-normalization.md`) work on a reading of a segment and produce another
  reading, with the language and script known from the cascade.
- **Export and training.** See `formats-and-training.md`.

How embeddings and workflows store their results today is summarised in
`models-chains-and-projects.md`; how extraction does has not been read, and must be before
those behaviours are tagged.

### One store, many uses

The same stored segments serve every use. No use gets its own copy:

- the **Source view** draws and edits them;
- the **Reader** shows their readings, in the right direction, order and font;
- the **Inspector** shows one segment: readings, versions, hand, links, statements;
- an **agent** (MCP) and the **command line** read and write them;
- **training** takes them out as crops plus readings;
- **export** writes them as standard files.

Moving around is the same everywhere: up to the parent, down to the children, next and
previous in a reading order, across a link.

### Every output comes into the page (ruled 2026-10-05, #5467; proposal below awaits the maintainer)

What a page holds once a recipe has run on it, step by step, is `processing-model.md`, section E.

**The ruling.** A page has one canonical model: its segments (region, line, word, letter, each
the child of the one above) and what stands on them. Every artifact and output is brought into
that model and tied back to its segments; none stays a loose file the page cannot use. The Source
view, the Segments list and the Reader read that one page; focusing an artifact shows that
artifact's pass within it, and all three follow together.

**What each producer writes today (audit, read on disk 2026-10-05).** Five kinds of result:
(1) a pass of segments, (2) readings on existing segments, (3) statements or names anchored to
the page, (4) a loose artifact, (5) nothing kept.

| Producer | Writes | Gap | Issue |
|---|---|---|---|
| File import (PAGE, ALTO, hOCR, TEI, plain, YOLO, IIIF) | 1 + 2, full hierarchy, letters from PAGE Glyph | TEI names do not become names | — |
| Line finding (Kraken, Apple, VLM boxes) | 1; Kraken's lines nested in its regions (#5487, 2026-10-06), the others flat | no nesting for Apple and VLM boxes | #5489 |
| Reading lines (Kraken reader, line reader) | 2, readings on the working pass's lines (#5487, 2026-10-06); 1 + 2 only on a page with no lines | none | — |
| Reading a page (LLM Transcribe) | 4, page text; tied onto the lines by the `tie-text-to-lines` job, queued after every page reading on a page with lines (#5444, #5558, 2026-10-06) | the cluster reader drops Kraken's regions; older tie passes stay | #5558 |
| Correcting (Review the Reading) | 4, page text, AND readings on the working pass's lines (`source.job.correct-onto-lines`, #5654) | the page text is still overwritten by the last round | #5486 |
| Checking | 2, verdicts and corrections on segments | none: the model for the rest | — |
| Names | 3, tied to the document only | spans discarded; no mention on a segment | #5488 |
| Statements | 3, page text offsets and an optional rect | no segment anchor | #4932 |
| Conversion of results (#5222) | 1 + 2, flat | no `parent_segment_id`; no letter level | #5489 |
| Translation, dates, places, catalogue, tables, speech | 4 (no recipe card for 17 jobs) | loose artifacts | #5490 |
| DOCX, Markdown, slip box, Fichero 1.0 | 4, page text | no pass | #5222 |

**The proposal (for the maintainer to rule).**
- *Text comes in on lines.* Any page-level text (an LLM reading, a correction, a DOCX draft, a
  legacy transcription) is tied to the working pass's lines by one converter (`checking/tie_text.py`),
  run automatically after the step that made it, and written as readings on those lines. The page
  text is then derived from the lines, never stored beside them.
- *One line pass per page, read many times.* Finding lines makes the pass; reading, correcting and
  checking add readings to its segments; they never make a second line pass.
- *Nesting at conversion.* A converted result nests by containment (word in line in region), keeps
  the regions a model found, and has a letter level where the model gives letters.
- *Names and statements stand on segments.* A name found is a mention: a segment and a stretch of
  its reading (character offsets). A statement rests on the mentions it joins.
- *Every other output names its anchor before it is built.* Translation is a reading of kind
  translation on a line; a date or a place is a mention; a table row is its cells' segments; speech
  is a time segment. A kind of output with no anchor is not built until it has one.

Not built: every row with an issue above. The order proposed: #5487 and #5444 (one line pass,
text onto lines; built 2026-10-06 for the readers and the tie, see `source.model.one-line-pass`), then
#5486, then #5489, then #5488 and #4932, then #5490.

### Extracted data, integrated (review 2026-10-07)

**What the maintainer saw (paraphrased).** What Fichero pulls out of a source (a diary's entries and
their dates, names of people, places and things, statements, quotations, tables, catalogue fields,
the attributes of a judgment such as its court, judge, parties, date and ruling, and the kinds and
groups Find the Documents proposes) does not yet belong to the archive model, the page model or the
Preview. It sits beside them. The ruling above (#5467) already says where it must go: into the one
page, tied to its segments, so a person can see it where it came from, correct it there and cite it.
He widened the review the same day to every output of every shipped workflow, and to the question of
what level of the archive a workflow can run on.

Read on disk 2026-10-07 in the `harden` worktree (paths under `fichero-server/src/fichero_server/`
unless they start `fichero/`). The overlay inventory in `ui/layers-on-the-source.md` ("What each
layer is anchored to today") is the companion of this table and is not repeated.

#### Each kind of extracted data today

Columns: **stored as** (the record); **tied to** (the finest place it points at); **Preview** (drawn on
the page as a layer); **Inspector** (shown with its source); **corrected** (by a person, audited and
undoable, in place); **exported** (in the record stream, PAGE/ALTO/TEI, IIIF/W3C); **searched**;
**views** (timeline, table, map).

| Data | Stored as | Tied to | Preview | Inspector | Corrected | Exported | Searched | Views |
|---|---|---|---|---|---|---|---|---|
| Page date (Work Out Dates) | `Document.date_original/date_jdn/date_jdn_end/date_meta` (`workflows/tools/date_extract.py:457-461`) **and** a `dates` artifact with the same record (`:502-510`) | the document; the heading's words are kept in `date_meta["heading"]` (`histdate.py:969`), not its line | no | Info tab, from the columns | yes, `document.set_date` (audited; `api/routes/document/documents.py:3156`), and a later run records a conflict, not an overwrite (`date_extract.py:386-456`) | **no**: the record stream's document row has no date (`export_service.py:139-156`) | filter and sort by `date_jdn` (`api/routes/search/core.py:765`) | dataset grid; time view |
| Diary entry and its date | a child `Document` with `node_kind="entry"`, its own **copy** of the text (`page_content=body`), `attributes={"date": iso}`, `metadata.date_text`, a rectangle `region_in_parent` (`workflows/tools/diary_entries.py:580-604`) | a rectangle unioned from the page's boxes, `bbox_basis` noted; not the lines it covers; no `date_jdn` on the entry | the region, as a box | as a node | name, text and region as a node; the date only as a raw attribute | as a document, without the date | as a document | the entry's date is not on the time view's axis (it reads `date_jdn`) |
| Dated line items on account pages (#5559) | nothing: the page is ruled not an entry and left undated (`histdate.py:1296`) | — | — | — | — | — | — | — |
| Names (people, places, organisations, events, keywords) | `KnowledgeEntity` with `source_document_ids` (`models/knowledge.py:866`) **and** per-section artifacts (`people`, `places`, `rivers`… `workflows/tools/extractors.py:1212`, `:1255`, `:1520`, `:1541`) | the document, and a mention (a supporting source on the entity) at each place the page text writes the name, with its line and reading when the page is tied (#5488) | no (#1659) | entity inspector, "appears in" pages; the per-segment read lists the names on the line (`GET /api/segments/{id}/statements`) | `entity.update` (audited) on the entity; the artifact copy is untouched | entities as rows with document ids only (`export_service.py:161-181`); not as `persName`/`placeName` in TEI | `people:X` / `places:X` / `organizations:X` / `events:X` read the entity and its mentions (#5597; `api/routes/search/core.py` `_entity_scope_results`); `keywords:`, `dates:` and the unscoped bridge still read artifact JSON | networks, from entities |
| Places with coordinates | a `geo` artifact **and** `metadata["geo_points"]` on the document (`workflows/tools/geo_extract.py:41-46`) **and**, separately, `place_values` on entities and claims (`workflows/tools/_entity_writer.py:1050-1068`) | the document | no | as an artifact | `artifact.update` on the artifact only | no | no | map reads `geo_points` |
| Statements (claims) | `KnowledgeClaim`, character offsets into the page text the extractor saw and an optional rectangle with an unstated space (`workflows/tools/extractors.py:2728-2757`, `:2735-2746`) | a page-text span and, when the page is tied, the line its words start on with that line's reading (#4932, #5488) | no | statements section on a segment (`fichero/fichero/Views/Inspector/Source/Sections/InspectorStatementsSection.swift`), for claims on a tied page; the claim inspector shows the excerpt | `claim.patch`, `claim.transition` (audited) | record stream without offsets, anchor or time (`export_service.py:198-214`); site export as text; no W3C annotation (`api/routes/ingest/iiif.py:158-209` serves annotations only) | yes, as claims | readable paragraph; time view from `time_start` |
| Quotations | a claim (speaker, "said", the quote as object) **and** a `quotes` artifact (`workflows/tools/extractors.py:420-449`) | the quoted words' offsets in the page text, and the line they start on with its reading when the page is tied (#5598); the speaker a mention on the name's span | no | as a claim | as a claim | as a claim | as a claim | — |
| Catalogue fields (Archival Summary) | `catalogue.narrative`, `catalogue.timeline`, `catalogue.keywords`, `catalogue.chunk` artifacts on a folder chosen by a heuristic (`workflows/tools/catalogue.py:289-348`, `:786-804`), and the narrative **written into the folder's `page_content`** (`:829`); the fields are rebuilt from claims each run (`:1028-1148`) | the folder; no field cites a page | no | as artifacts | `artifact.update`; a corrected artifact survives a re-run (`:713-751`) | site export prints artifacts as text (`export_service.py:938-944`) | artifact search | the catalogue timeline is a markdown artifact, not the time view |
| Tables (Extract Table, Extract Accounts) | a `table` artifact (`workflows/tools/table_extract.py:33`) | the document; no cell names its line or region (#5490) | no | as an artifact | `artifact.update` | as text | artifact search | not the table view |
| Translation, modernisation, regest | `translation` artifacts (`workflows/tools/text_translate.py:54`, `translate.py:25`); the historical presets (`paleo_translate_english`, `paleo_modernizacion`, `paleo_regesto`) run `analyze` and land as an **`analysis`** artifact plus `metadata["analysis"]` (`workflows/tools/analyze.py:31-36`) | the document; a line can hold a translation reading but no tool writes one (#3325) | the document translation in the immersive view only (`layers.translation.document-artifacts-still-shown`) | as artifacts | `artifact.update` | as text | translation artifacts searched | — |
| Kinds and attributes (Find the Documents, prototypes) | `Document.prototype_key` and `attributes`, a plain dictionary (`models/__init__.py:308`, `:323-329`); only the diary tool sets them (`diary_entries.py:591-592`); `classify` writes a `classification` artifact and never a prototype (`workflows/tools/classify.py:32`) | the node; an attribute value cites nothing | no | effective attributes (`documents.py:1250-1281`) | through the node's attributes | **no**: the record stream omits `attributes` and `prototype_key` | no | dataset grid columns |
| Groups of documents (Find the Documents, Group Same Documents) | group nodes (#5303); proposals are not stored yet (#5550) | pages, by membership | canvas | as nodes | Group / Ungroup (audited) | as the tree | as nodes | canvas |

**Every other shipped output.** The 58 default workflows (`resources/default_workflows/`) and their
tools reach the page model in one of five ways:

| Reaches the page as | Workflows (tool) |
|---|---|
| a pass of segments, readings on lines | Detect Regions (Kraken, VLM, Apple), Read Lines Kraken + Vision, Transcribe Kraken / HTR, Backfill Text Geometry (`detect_regions`, `merge_geometry`), Recombine Segments |
| page text, then tied to lines (#5444) | every Transcribe preset, Capture–OCR–Transcribe, Transcribe Auto-detect (`transcribe`, `update_page_content=True`, `workflows/tools/transcribe.py:42`) |
| page text over the top, never tied | Review the Reading, Review Pipeline, Economy HTR (`transcribe_review`, `economy_htr`; #5486) |
| nodes (children of the page or folder) | Split Diary Entries (entry nodes), Split Pages, Split Images, Split Chapters, Segment Images, Group Same Documents |
| document fields | Work Out Dates (date columns), Extract Geo (`geo_points`) |
| KG rows tied to the document | Catalogue stages 2–5, NER per page, Extract Events Timeline |
| a document-level artifact only | Archival Summary, Extract Table, Extract Accounts CSV, Translate / DeepL / Translate Review, Translate Reviewed Transcription, Translate to English (Historical), Modernización, Regesto, Clean Up Text, Describe Visual, Convert to Markdown / HTML / SVG, Transcribe Auto-detect's script class |
| image renditions (correctly: an image is the output) | Prepare / Enhance / Fuzzy-clean / Remove Background / Rotate images |

So the onboarding operator's remark holds: outside reading and line finding, results land as
artifacts on a document, not on the page.

**What level a workflow can run on.** A run takes a typed selection of three kinds only, `documents`,
`folder` and `collection` (`workflows/selection.py:31-45`, `api/routes/workflow_execution/schemas.py:60`).
A region promoted to a node (a diary entry, a drawn crop) runs as a document and gets its own pixels
(`media/region_crops.py:1-15`). Nothing else does: no selection of segments (these three lines, a word,
a sign), no group of documents as a case (it runs as a folder), no character. Inside a run, a node is
given a page image or a region node's crop (`files`), or the page's text (`text`, `page_content`); only
the line readers take each line's crop (`llm/working_lines.py`). No node is given a segment's reading,
and an artifact can only name a document (`Artifact.document_id`, `models/__init__.py:800`), so a
result cannot attach below the document even when it was made from a line.

#### The problems, ranked

1. **A fact has several homes, and they disagree after a correction.** A page's date is in the
   document's columns, in a `dates` artifact, and for a diary also in the entry's `attributes.date`
   and `metadata.date_text`, the catalogue's `dates` section and its `catalogue.timeline` artifact
   (`date_extract.py:457-510`, `diary_entries.py:592-597`, `catalogue.py:1110-1119`, `:1478-1531`).
   A name is an entity and a row in a `people` artifact (`extractors.py:1212` and `:3052`); a place is
   an entity's `place_values`, a `geo` artifact and `metadata.geo_points`. Correcting the entity leaves
   the artifact; and search's `people:` scope reads the artifact (`search/core.py:611-634`), so a
   corrected name is still found under its old spelling.
2. **Names and statements float free of the page.** Names keep only the document
   (`extract_entities_only.py:423-425`); statements keep offsets into page text that a later reading
   changes (`extractors.py:2752-2757`); the per-segment read exists and finds nothing because no writer
   names a segment (`segment_readings.py:1730-1772`). Quotations are anchored by their surrounding
   sentence, not the quoted words.
3. **Text-shaped outputs are not readings.** A translation, a modernisation and a regest are
   artifacts; the three historical presets even file a translation as `analysis` (`analyze.py:32`), so
   nothing that looks for a translation finds it. #3325 has the reading kind and no writer.
4. **Attributes cite nothing.** `Document.attributes` is a plain dictionary; a judgment's judge,
   parties and date (a court archive) or a catalogue field could be filled, but not tied to the words that say
   so, and the catalogue writes its narrative over the folder's own text (`catalogue.py:829`).
5. **Nothing extracted is drawn on the page.** The Preview draws boxes, regions, marks and inline text
   (`layers.preview.draws-today`); names, statements, dates, entries' headings and table cells have no
   layer (#1659, #5418), so the Inspector cannot lead from a fact to its ink or back.
6. **Export drops what was extracted.** The record stream's document row has no date, attributes or
   prototype; claims leave without offsets, anchor or time; entities without mentions
   (`export_service.py:139-214`). TEI does not write `persName`, `placeName` or `date` in the lines;
   W3C annotations are made for a person's marks only.
7. **Diary entries copy the page.** An entry holds its own copy of the text and a rectangle; it is not
   the set of lines it covers, so a corrected line does not reach the entry and the entry's date is
   not on the timeline (`diary_entries.py:580-604`). Account pages' dated items are dropped (#5559).
8. **A run cannot be aimed below the document, and its output cannot attach there.** Three selection
   kinds (`selection.py:31-45`); `Artifact` names a document only.
9. **Machine writes to document fields are plain saves.** Work Out Dates saves the columns with
   `db.save` (`date_extract.py:490`), so the date a run set is undone only by a person's own edit,
   not by taking the run back (`safety/undo-trash-rollback.md`).

#### The target

Every extracted fact is **one typed record**, tied to the **segment span** it came from (a segment
and a stretch of one of its readings, or a set of segments), **shown as a layer** on the page,
**corrected in place** through one audited, undoable action, and **read by every view and export**
from that one record. Anything else (a document's date column, an entry's date, a catalogue's
people list, a map point, a grid cell) is worked out from it, never stored beside it. The record
kinds are the ones the model already has: a **reading** (text about a segment: transcription,
translation, normalisation, regest), a **mention** (a name or a date at a span), a **statement**
(resting on mentions), a **logical unit** (an entry, a document inside a document, a table row: a
named set of segments), and an **attribute value** (a field of a prototype, whose value cites a
mention or a span). A run can be aimed at any level of the ladder, and its output attaches at the
level it was made for.

#### Behaviours

- `source.extract.one-fact-one-home` — **[BROKEN]** (#5467; #5597) a fact is stored once; a
  document's date, an entry's date, a catalogue's lists, map points and per-section artifacts are
  read from the mentions, statements and attribute values, never written beside them. Today a date has
  up to six homes and a name two (problem 1).
- `source.extract.names-as-mentions` — **[PARTIAL]** (#5488, #4932) a name found is a mention: a segment,
  a reading and a character span, joined to its entity; a spaCy span is kept, a model's name is found
  in the reading and tied the same way, and an unfound name is kept as unanchored and says so.
  *Built (#5488): each place the page text writes the name is a supporting source on the entity with
  its span (`extractors.write_mentions`); through the tie seam (`tie_text.line_spans`, `line_anchor`)
  it names the line it is on and the reading the tie gave that line, and is read as a mention by
  `GET /api/segments/{id}/statements`. A page with no tie whose lines carry their own words (Kraken read
  them line by line, or a PAGE/ALTO file gave them) is found the same way through its derived text
  (`tie_text.own_line_spans`, #5654 item 4: on the demo every spaCy name on a Kraken page had a null
  anchor); a statement written through `_write_kg_rows` rests on its line by the same helper. spaCy's spans are kept, every occurrence (`EntitySpan.occurrences`,
  cut to the name where a person's span ran on into a descriptor) and its aliases'; a language model's
  name and aliases are found as written, whole words, exactly (`extractors.name_spans`), never loosely.
  A page with no lines keeps the span with no line, and a rerun after the tie names the line in place of a
  second mention. A name not written on the page is kept unanchored with `mention_unanchored_reason`.
  Writers: Extract Entities (`extract_entities_only`, spaCy and model paths), the NLP draft at import
  (`importers/nlp_draft.py`, which passes the whole page as grounding text since 2026-10-10) and every
  writer through `_write_kg_rows` (the section extractors, Extract All, Extract Statements, KG Writer).
  Pinned by `fichero-server/tests/unit/workflows/test_names_as_mentions.py` (8 tests; the line-by-line
  page by `test_a_name_rests_on_the_line_that_carries_its_own_words`, the page with no lines by
  `test_a_name_on_no_line_keeps_its_span_and_no_anchor`).*
  Not yet: a spaCy draft name's span is the whole page text, not the name (#8633; `test_names_as_mentions.py::test_spacys_statements_rest_on_their_lines` is red; Step 1.10).
- `source.extract.statements-on-segments` — **[PARTIAL]** (#4932) *Built: the read from a segment
  (`GET /api/segments/{id}/statements`) and the Inspector section; every claim written through
  `_write_kg_rows` whose words are found on the page (exactly or by the closest real span) fills
  `segment_id`, `representation_id` and the span within that reading on its anchor, the line its words
  start on, when the page is tied (#5488; pinned by `test_names_as_mentions.py::
  test_a_statement_rests_on_the_line_its_words_start_on`). Not built: a statement spanning several
  lines names only the first; a statement resting on the mentions it joins (no link from claim to
  mention rows).* A statement rests on the mentions it joins and on the segment span of its evidence.
- `source.extract.quotes-on-their-words` — **[OK]** (#5598) a quotation is a span on the
  quoted words themselves, with its speaker as a mention; the surrounding sentence is context, not
  the anchor. *Built (#5598): the quotes writer (`extractors._anchor_quotation`, the quotes section of
  Extract Quotes and Extract All) anchors the claim on the quoted words' span in the page text (the
  sentence first, then the page, then the closest real span, labelled `quote_anchor: fuzzy`); words
  not on the page leave the quotation unanchored with `quote_unanchored_reason`, never on the
  sentence, which is kept as `quote_context`. Through the tie seam (`tie_text.line_spans`) the anchor
  names the line the words start on and the reading measured, with every line covered in
  `quote_lines`. The speaker is the model's name only (no "X said" guess); where the attributing
  sentence writes it, it is a supporting source on the entity on its span and line, read as a mention
  by `GET /api/segments/{id}/statements`. Pinned by `fichero-server/tests/unit/workflows/test_quotes_on_their_words.py::test_a_quotation_is_anchored_on_its_words_on_its_line_and_its_speaker_is_a_mention`, `::test_an_unattributed_quotation_has_no_speaker_and_none_is_guessed`, `::test_words_not_on_the_page_are_not_anchored_on_the_sentence`, `::test_a_page_not_tied_to_lines_keeps_the_words_span_with_no_line`. The `quotes` artifact beside the claim is
  `one-fact-one-home`'s (#5597).*
- `source.extract.date-on-its-heading` — **[PARTIAL]** (#5518, #5557) *Built: a page's date is read
  from its heading, recorded with its status and conflicts. Not built: the heading as a date mention
  on its line.* The page's date is a date mention on the heading's line, and the document's date
  columns are worked out from it.
- `source.extract.date-run-taken-back` — **[OK]** (#5597) a run's writes to a document's date
  are recorded under the run and undone when the run is taken back, as its readings are. *Built:
  Work Out Dates writes a page's four date columns only through the audited, undoable
  `document.write_extracted_date` action under the run's id (`date_extract._write_date`); undoing
  those rows (`POST /api/actions/audit/{id}/undo`, newest first) puts each page's previous date
  back, an empty one included. A person's date wins: the run never changes its columns (a
  disagreement is recorded beside it, and taken back with the run), a machine write that would
  replace it is kept and says so, and a date a person (or a later run) set after the run is kept
  when the run is taken back. Redo puts the run's date back. Tests:
  `fichero-server/tests/unit/workflows/test_date_run_taken_back_5597.py` (the shipped preset through
  the real runner; the person's date and the take-back through the routes). Left, now
  `source.extract.date-run-artifacts-taken-back`: the run's `dates`
  artifacts are still saved bare and stay after a take-back; taking a whole run back as one step
  is #5245.*
- `source.extract.date-run-artifacts-taken-back` — **[GAP]** (#5597) split from
  `source.extract.date-run-taken-back` (manager 2026-11-27 retag); what that line left: the run's `dates`
  artifacts are still saved bare and stay after a take-back; taking a whole run back as one step is #5245.
- `source.extract.entries-are-units` — **[PARTIAL]** (#5467; #5601) *Built: entry nodes with a
  date, a region and a prototype. Built (#5601): on a page tied to its lines, the one splitter
  (`diary_entries.split_pages_into_entries`) records the lines each entry covers, in order
  (`metadata.lines`, the tied lines under the entry's span of the tied page reading), and the
  documents routes (`GET /api/documents/{id}` and `/children`) read the entry's text from those lines'
  counting readings, so a correction on a line is the entry's text without a re-run; a page whose lines
  carry their own words (a PAGE or ALTO file gave them, or Kraken read them line by line) is on its lines
  without a tie, its text being its lines' readings (`tie_text.own_line_spans`, #5654 item 4), so a split
  puts its entries on them at once; a page whose text is only a whole-page reading not yet tied keeps the
  copied text and the entry says it is not on lines (`metadata.text_from`); a re-run matches the entries
  and updates their lines. Pinned by `fichero-server/tests/unit/workflows/test_entries_over_lines_5601.py`
  (3 tests). Not built: the date as the mention on the heading, the
  entry as its own unit row (it is still a child node with a stored text snapshot that search and
  export read), a line shared by two entries split at the heading, and entries split before the tie
  (they gain lines only when re-run).* An entry is a logical unit over the lines it covers; its text is
  read from those lines, its date is the mention on its heading, and it sits on the timeline.
- `source.extract.account-lines-are-rows` — **[GAP]** (#5559, #5490) the dated items of an account
  page become table rows on their lines, each date a mention.
- `source.extract.tables-on-cells` — **[GAP]** (#5490) a table is a logical unit; each row and cell
  names its segments; the table view and the CSV are read from it.
- `source.extract.text-outputs-are-readings` — **[PARTIAL]** (#3325, #5490; #5599 for the
  `analysis` presets) *Built (#5599): a tool's save config names the kind of reading its output is
  (`LLMToolConfig.reading_kind`), and the one artifact save writes that reading on the node it was
  made from (`representation.create`, derived from the run's artifact, under the run). Translate,
  Translate Text and Translate Review write a `translation` reading; the three historical presets name
  theirs on the Analyze step (`translation`, a transcription at level `modernised` -- its artifact typed
  `modernised`, `source.reading.normalized-text-is-a-level` -- and a new seeded kind `regest`), file
  their artifact under that kind instead of `analysis`, and no longer copy it into
  `metadata["analysis"]`. The same seam for the other text tools: Describe and Caption write a
  `description` reading of the page; Summarize, Summarize File, Summarize Folder and Summarize
  Collection a `description` reading of what they summarise; Clean Up Text a correction of the
  transcription as written (a transcription at level `as_written`); Rewrite a `paraphrase` reading (a new seeded kind), or a `translation` when it names a
  target language; AI Convert a `markdown`, `html` or `svg` reading (LaTeX and CSV have no kind and
  stay the artifact). A read the read guard flags writes no reading. Pinned by
  `fichero-server/tests/unit/workflows/test_text_outputs_are_readings.py` (each preset and each tool
  through the real runner, read back through `GET /api/content-representations/document/{id}`). Not
  built: the reading on the page's lines rather than on the page (#3325); the run's artifact is still
  saved beside it as its record. Not readings, left in the guard's baseline with their reason: Scene
  (a classification, an attribute), Diagram (a parsed structure), Questions (generated questions), and
  Import Artifacts (it copies the page's own imported text, which is already the page's text).* A
  translation, modernisation or regest is a reading of its kind on the lines (or on the page when it
  has no lines), never an artifact; the historical presets stop filing a translation as `analysis`.
- `source.extract.places-one-home` — **[BROKEN]** (#5597) a place's coordinates live on its
  entity; a document's map points are worked out from its place mentions; the `geo` artifact and
  `metadata.geo_points` are retired.
- `source.extract.attributes-cite` — **[PARTIAL]** (#5365, #5550; #5600) a prototype attribute's
  value (a judgment's judge, parties, date, ruling; a catalogue field) is a typed value that cites
  the mention or span it was read from; a person's value cites nothing and outranks a machine's.
  *Built (#5600): each attribute key (and the node's kind, key `prototype`) records who set it in
  `Document.metadata.attribute_sources` (`workflows/attribute_sources.py`): a person's `{"by":
  "person"}`, set by `PUT /api/documents/{id}` for every attribute it adds, changes or removes and
  by `PUT /api/documents/{id}/prototype`; a run's `{"by": "machine", "tool", "step", "run_id",
  "artifact_id", "provider", "model", "said", "cites"}`. A run writes a key only when a machine set
  it or it is empty and unclaimed, so a person's value (or one from before) is never overwritten.
  Scene writes its answer as page attributes (`scene`, `scene_<field>`) citing its run, through the
  tool seam `LLMToolConfig.attribute_key`. Pinned by `fichero-server/tests/unit/workflows/
  test_attributes_cite.py` (the real runner, read back through `GET /api/documents/{id}` and
  `/effective-attributes`). Not built: no writer yet cites a mention, segment or span (`cites` is
  empty: Extract, a judgment's fields, the catalogue's fields, keywords, sentiment, tags), the sources
  are not on the effective-attributes response or the Inspector, and the other page judgments
  (quality, style, safety, colours, language) still write only their artifact.*
- `source.extract.kinds-proposed-as-prototypes` — **[PARTIAL]** (#5550; #5600) a document's kind,
  whether from Find the Documents or `classify`, is a proposed prototype on the node, accepted by a
  person, not a `classification` artifact. **Ruled by the maintainer 2026-10-08: a run's kind is
  proposed for the person to accept, not assigned.** *Built (#5600): `classify` records its answer
  as a proposed kind on the node (`metadata.proposed_attributes.prototype`, shown by `GET
  /api/documents/{id}`: the prototype key, the model's label, `state: proposed`, and its evidence —
  the run, its record (artifact) and what the model said); nothing is assigned and no prototype is
  made until a person answers. `POST /api/documents/{id}/proposed-kind/accept` assigns it through
  the audited `document.assign_prototype` (the prototype made through `classification.create` when
  the project has none of that name), its source the run with `accepted_by` the person, so no later
  run proposes over it; `POST /api/documents/{id}/proposed-kind/reject` (the audited
  `document.reject_proposed_kind`) keeps it marked `rejected`, and the same kind is not proposed
  again. Each answer is undone as one (`/api/actions/audit/{id}/undo` puts the proposal back). A
  later run's proposal replaces one nobody answered, never a kind a person chose; a person choosing
  another kind sets the proposal aside. The artifact stays as the run's record. Pinned by
  `fichero-server/tests/unit/workflows/test_attributes_cite.py` (the real classify run with a stub
  model, and the routes). *Built 2026-10-08 (app, #5600), not yet seen:* the Inspector's Class
  section shows a waiting kind (`ProposedKind`, read from the node's `metadata`): the kind the model
  named, what it said and which run (its tool and model), with Accept and Reject
  (`EntityService.acceptProposedKind` / `rejectProposedKind`); after either the node is read again
  into `DocumentStore` in place (`refreshDocumentsByIds`), so its kind and proposal change where they
  are shown; pinned by `fichero/Tests/Unit/general/Models/ProposedKindTests.swift`. Not built: Find the Documents'
  kinds keep their own proposal (`finddocs.*`); `classify_text` and `classify_script` still write
  only their artifact.*
- `source.extract.catalogue-never-overwrites-text` — **[OK]** (#5365; #5599) the catalogue's
  narrative is a reading of kind description on the folder, and, written by the recipe's Catalogue STAGE only (#6131, owner 2026-10-25; the Catalogue workflow still never writes `page_content`), also the folder's content when it has none, or has the stage's own earlier description (the open migration skips such a folder, `catalogue_content_from`): a person's own content, or one they edited, is never overwritten (`catalogue_step.put_in_content`).
  *Built (#5599): `catalogue.py` writes the narrative through the one reading writer, derived from
  the `catalogue.narrative` artifact; a re-run retracts the machine description it replaces, so the
  folder is described once. Pinned by `fichero-server/tests/unit/workflows/test_text_outputs_are_readings.py::test_the_catalogue_narrative_is_a_description_reading_of_the_folder`, `::test_a_rerun_describes_the_folder_once_not_once_per_run` (the shipped Catalogue preset through the real runner).*
  A project whose documents an earlier Catalogue run wrote over is moved once when it opens (ruled
  2026-10-08): a document whose text is exactly (whitespace-trimmed) one of its own
  `catalogue.narrative` artifacts gains that narrative as a machine description reading (under the
  catalogue's run, or the migration's when the artifact names none), unless a live description
  already holds it; a folder or group's text is then cleared (what it held before cannot be
  recovered); a file's text is left, because it is its own transcription, and the file is reported.
  A text that differs from the artifact, or that a person saved, is never touched. A second open
  changes nothing. The engine log says at open how many texts moved and which were left and why;
  the run is recorded with each change in the mutation log, so it can be rolled back.
  *Built: `MigrationRunner.move_catalogue_narratives_to_descriptions`, run from
  `DatabaseManager.get_database`. Pinned by `fichero-server/tests/unit/db/test_catalogue_narrative_migration.py::test_an_overwritten_folder_gets_a_description_reading_its_text_cleared_and_logged` (folder moved), `::test_a_person_edited_folder_is_never_touched`, `::test_a_file_target_is_described_but_its_text_left_and_reported` (file left and reported), `::test_running_twice_changes_nothing_the_second_time`, `::test_a_library_opened_on_new_code_migrates_once_through_the_real_open` (the real open migrates once).*
- `source.extract.shown-as-layers` — **[GAP]** (#1659, #5418) names, statements, quotations, dates,
  entries and table cells each have a layer in the Preview, drawn on their segments, with the empty
  case said.
- `source.extract.inspector-leads-to-ink` — **[PARTIAL]** (#4932) *Built: the statements section on
  a segment.* Selecting any extracted fact shows its source span and selects it on the page; selecting
  a segment lists every fact resting on it.
- `source.extract.corrected-in-place` — **[PARTIAL]** (#4834; #5602) *Built: `claim.patch`,
  `entity.update`, `document.set_date`, `artifact.update` are audited. The engine half from a mark
  (#5602): `GET /api/segments/{id}/statements` gives each mention its span on the line and in the page
  text and says whether a person placed it, and each statement its span on the line; a name is
  re-pointed to another entity (`mention.repoint`, `POST /api/entities/{id}/mentions/repoint`) or its
  words fixed (`mention.respan`, `.../mentions/respan`), each one audited action undone through the
  audit (`mention.restore`); the corrected mention carries `mention_corrected_by` and the span taken
  away is refused on the entity it left (`metadata.mentions_refused`), and `write_mentions` writes no
  span overlapping either, so a re-run of Extract Entities keeps the person's correction. A statement's
  date (`claim.patch`) and its rejection (`claim.transition`) survive a re-run of its extractor, which
  matches the corrected row. Pinned by `fichero-server/tests/unit/workflows/test_corrected_in_place.py`
  (on a tied page, through the routes: re-point, fix a span, date and reject a statement, undo each, a
  re-run keeps each). The Inspector half (#5602): the statements section on a segment offers each
  mention "Not this person… (choose another)" (the claim editor's entity search, then `mention.repoint`)
  and "Fix the words" (select the words on the line's counted text, sent as page offsets to
  `mention.respan`; not offered when the line's text does not hold the mark), each statement "Change
  date" and "Not true (reject)", re-reads that segment's statements after each, and marks a person's
  mention "corrected by you" (`StatementService`, `InspectorStatementsSection`; pinned by
  `StatementCorrectionTests`, `InspectorStatementsTests`). Not yet: the Preview layer that calls these
  (#1659, #5418); the app's Undo for these corrections (undone through the audit only); taking
  a mention away altogether ("not a name"); a page date is corrected by `document.set_date`, not from
  its heading's mark.* A person corrects a fact from
  its mark on the page or from the Inspector, through the one action for its record, and every view
  shows the correction at once because none holds a copy.
- `source.extract.search-reads-the-record` — **[PARTIAL]** (#5597) *Built: `people:`, `places:`,
  `organizations:` and `events:` read the entities (name and aliases, accent-blind; a merged-away entity
  is its survivor; a rejected or suppressed entity is not found) and reach the documents through the
  entity's mentions and source documents, each hit naming the entity (`metadata.entity_id`) and the
  segments its mentions sit on (`metadata.segment_ids`); the artifact copy is not read for these scopes
  (`api/routes/search/core.py` `_entity_scope_results`; tests
  `tests/unit/search/test_search_reads_the_record.py`). Not yet: `dates:` and `keywords:` still read
  their artifacts (no entity home until `one-fact-one-home`); the unscoped name bridge and "did you
  mean" still read artifacts; a hit is a document with its segments, not a segment result.* A scoped
  search (`people:`, `places:`…) reads entities and mentions and lands on the segment, not on artifact
  JSON and a page.
- `source.extract.exported` — **[PARTIAL]** (#5490; #5603) the record stream carries dates,
  prototypes, attributes with their citations, mentions with their spans, and claims with their
  anchors; TEI writes names and dates inline in the lines; W3C/IIIF writes mentions and statements as
  annotations with segment and text selectors. *Built (#5603): one reader per record in
  `export_service` (`record_mentions`, `claim_record_columns`, `document_record_columns`,
  `anchor_columns`) that the stream, TEI and the annotation page all use. The stream (JSON Lines and
  Parquet, now with `mentions.parquet`) gives each document its date columns (`date_original`,
  `date_jdn`/`_end`, status, display, precision, source), its `prototype`, `attribute_values` with who set
  each (`metadata.attribute_sources`: by, tool, run, model, cites) and its own readings by kind (not a
  line's); each mention its entity, span in the page text, line (`segment_id`), reading (`reading_id`),
  span in that reading, unanchored reason and the run that found it; each claim the same anchor columns,
  its date (`date_text`, `date_normalized`, time scope), quotation kind, speaker, provider and model.
  TEI (`page_export._record_on_lines`, `formats/tei.RECORD_MARKS`) writes a mention as
  `persName`/`placeName`/`orgName` (other types `rs type`) with `@ref="fichero:entity:<id>"`, and a date
  claim's words as `<date when>` inside its statement's span, only on the reading the span was measured
  on (or one with the same words there); a line written as words or rival readings says so in the loss
  report. `GET /api/documents/{id}/annotations.jsonld` adds each anchored mention (`identifying`, body the
  entity) and each claim on the page (`describing`, its date as a `tagging` body), the target the line
  with `TextPositionSelector` + `TextQuoteSelector` (and the reading), else the page with the words, the
  `creator` the run's model (`Software`, `fichero:run:<id>`). Pinned by
  `fichero-server/tests/unit/core/test_export_reads_the_record.py` (4 tests, through
  `POST /api/export/parquet`, `GET /api/documents/{id}/export/tei` and the annotation page). Not built:
  the IIIF manifest's own annotation lists, entity records naming their mentions in RDF, names on a line
  held as words, attribute values citing a span (no writer cites one yet, `attributes-cite`), and dates
  as mentions (`date-on-its-heading`): a document's date is exported from its columns.*
- `source.extract.views-read-the-record` — **[PARTIAL]** (#5603) the time view, the map, the
  table view and the dataset grid read the same records (date mentions, place entities, logical units,
  attribute values); the catalogue's markdown timeline is retired into the time view. *Not changed by
  #5603's first slice: the time view already reads the document's date columns (the one place a
  document's date lives today), and the map reads `metadata.geo_points`, a copy; moving it onto place
  entities is `places-one-home` (#5597), not a few lines.*
- `source.extract.run-on-any-level` — **[PARTIAL]** (#4949; #5604) *Built: documents, a folder,
  a collection, a region node with its own crop; a `group` selection (its member documents in the
  group's own order); and a `segments` selection at any level, each segment resolved by the files
  source (`sources.segment_work_units`) to its picture cut by the one cutter
  (`media/segment_pictures.py`) and its counting reading. Only the readers wired to a segment
  (`tool_outputs.SEGMENT_READERS`: Transcribe, Handwriting, Caption, Describe) run on one; any other
  step is refused before the run in words ("Classify runs on pages, not on a line"), never run on the
  whole page. A `documents` selection in which no id is something a run can process is refused before it is
  queued (#8615): `/execute` answers 400 with `{message, reason}`, the reason one of `not-a-document` ("this is
  an entity, not a page"), `by-reference-no-file` ("this page links to a IIIF image Fichero hasn't fetched yet;
  fetch it first") or `missing` ("this item no longer exists; the list was refreshed"); a selection with at least
  one processable id still runs (`workflows/selection.py`, `refuse_unfit_selection`; the app shows `detail.message`;
  the context-menu half is not built). Pinned by `fichero-server/tests/unit/workflows/test_run_on_any_level_5604.py`
  and `test_selection_refused_with_a_typed_reason_8615.py`. Not built:
  a logical unit as a selection; text steps (translate, clean) on a segment's reading; the segment's
  outline mask and straightening for a reader.* A run's selection can also be a set of segments
  at any level (regions, lines, words, signs), a group of documents (a case), or a logical unit; the
  server resolves it, and each node is given what it needs for that level: the segment's picture cut
  to its shape, its chosen reading, or both (`source.chain.segments-to-any-reader`).
- `source.extract.outputs-attach-at-their-level` — **[PARTIAL]** (#5490; #5604) *Built: a reader
  run on a segment writes what it read as a reading ON that segment (a transcription, or the step's
  reading kind such as a description), never the page's text; the run's artifact stays on the page as
  `segment.<type>` with no boxes, so nothing that takes a page's transcription from its artifacts
  takes a line's (`llm_base._write_segment_reading`; pinned by
  `fichero-server/tests/unit/workflows/test_run_on_any_level_5604.py`). Not built: mentions and
  statements found on a segment run (the extractors are not wired to a segment).* A
  result made from a
  segment attaches to that segment (a reading, a mention); one made from a document or group attaches
  there (an attribute value, a description reading); `Artifact` is kept as the record of a run, not as
  the home of what it found.
- `source.extract.every-output-declares-its-anchor` — **[PARTIAL]** (#5490; #5596) *Built: every
  registered tool (144) declares what it writes and where it attaches in
  `workflows/tool_outputs.py`, stamped on `ToolDef` and served read-only as `writes` / `anchors_at`
  on `GET /api/workflows/tools`; `scripts/check_tool_outputs_declared.py` fails an undeclared tool
  and an artifact-only tool missing from its baseline (34 known gaps after #5599, each naming its slice), pinned
  by `fichero-server/tests/unit/scripts/test_check_tool_outputs_declared.py`. Not built: the
  table above generated from the declarations.* Every registered tool declares which record kinds
  it writes (pass, reading, mention, statement, unit, attribute, node, rendition); a guard fails a
  tool that writes only a document artifact without a recorded reason, and the table above is
  generated from the declarations.

#### Build order (slices, ranked)

1. **Declare every output** (`every-output-declares-its-anchor`): registry metadata and the guard,
   with today's artifact-only tools listed as known gaps. Cheap, and it turns this review into a
   checked list.
2. **Names and statements on segments** (`names-as-mentions`, `statements-on-segments`,
   `quotes-on-their-words`; #5488, #4932): keep spans, resolve them through the page's working lines
   (the tie seam, `checking/tie_text.py`), write segment and reading on each anchor.
3. **One home for each fact** (`one-fact-one-home`, `search-reads-the-record`, `places-one-home`,
   `date-on-its-heading`, `date-run-taken-back`): date mentions on headings with the columns derived;
   per-section artifacts and `geo_points` derived or retired; scoped search on entities.
4. **Text outputs as readings** (`text-outputs-are-readings`, `catalogue-never-overwrites-text`;
   #3325): translation, modernisation, regest and catalogue narrative become readings; the `analysis`
   misfiling ends.
5. **Layers and the Inspector** (`shown-as-layers`, `inspector-leads-to-ink`, `corrected-in-place`;
   #1659, #5418): needs 2 and 3.
6. **Attributes that cite** (`attributes-cite`, `kinds-proposed-as-prototypes`; #5365, #5550): the
   judgment's fields for a court archive, the catalogue's fields, Find the Documents' kinds.
7. **Units over segments** (`entries-are-units`, `account-lines-are-rows`, `tables-on-cells`; #5559,
   #5490): entries, inserted documents (`finddocs.inserts-are-ranges`) and table rows as logical units.
8. **Run on any level, attach at that level** (`run-on-any-level`, `outputs-attach-at-their-level`;
   #4949): a `segments` and a `group` selection kind, node inputs by level.
9. **Export and views** (`exported`, `views-read-the-record`; #5490): the record stream, TEI inline
   names and dates, W3C annotations, the time view and map on the one record.

## What exists today (read on disk 2026-09-19; corrected the same night after an independent check of every claim against the code)

Citations are to `fichero-server/src/fichero_server/` (engine) and `fichero/fichero/` (app).

**The bases this design grows from.**

- **The audited action layer.** Every write goes through one registry
  (`actions/registry.py`): typed, audited, undoable (an action has an `invert`), with a
  tamper-evident audit chain (`actions/audit_chain.py`). Every segment, reading and rights
  write in this set is an action there. It is the base, not something this set adds.
- **The change stream** (`api/change_stream.py`) tells open windows what changed, by typed
  lists of ids (entities, claims, documents, artifacts…). **It has no segment ids.** Until it
  does, a segment edit could only arrive as "this whole page changed", which the rule against
  re-rendering a whole list forbids. Adding them is an early slice of its own.
- **Four ways of saying "where" exist today, not one**: `SourceAnchor` and `NodeRegion`
  (`models/anchors.py`), `OCRGeometryBox` (`media/ocr_geometry.py`) and
  `AgentNoteSourceAnchor` (`models/__init__.py`). `SourceAnchor` is used by annotations, entity
  mentions, claim evidence and readings; it has a rectangle, a polygon, the image it was
  measured on, a character span, a granularity word, nesting, and a **rotation** (a text
  angle). Six older box fields were retired into it. **OCR geometry does not use it**: a box
  carries its own `bbox`. So "segments are addressed through the one shared anchor" is a
  **retirement** of the other three, and it is the largest migration in this programme, not
  today's state.
- **`NodeRegion`** is how a node carries its place in its parent (a diary entry, a promoted
  region). "A segment that matters enough is a node" is this type. A segment must not become
  a parallel of it.
- **Readings with provenance**: `ContentRepresentation` (`models/__init__.py`) is an immutable,
  anchored transcription, translation, transliteration, or SVG, with language, script,
  producing tool and model, a review state, and a revisions table for human edits. **But
  nothing in the engine creates one today**: every transcription and translation a workflow
  makes is an `Artifact` row with its text in `content`. The record is the right shape and the
  data is elsewhere, so readings are reached through one read seam over both, and writers move
  one at a time (see `source.reading.set` in `readings-and-apparatus.md`).
- **Several images per page**: `Rendition` records the alternative images of one node, with
  pixel size and a `frame_status`; a geometry result names the image it was measured on (once
  for the whole result, not for each box). The overlay refuses to draw boxes over an image
  they were not measured on. An image has no checksum or physical scale yet.
- **Kraken already returns a baseline and a polygon for each line**
  (`llm/kraken_runtime.py`), carried today in a box's free `metadata`. Box records refuse
  unknown *fields* but that `metadata` is the working precedent for "nothing unrecognised is
  thrown away".
- **The Source view already edits regions a little**: select, move, draw and name a new
  region, rate lines (`Views/Preview/ImageViewer/Regions/RegionInteractionLayer.swift`, Mac
  only), delete (`ZoomableImagePreviewMac+Regions.swift`), and promote a region to a node.
- **A claim's pointer is already fine-grained**: a character span or a region, resolved through
  one seam (`Models/ClaimSourceRequest.swift`), which refuses to draw a guess.
- **Permissions below the project exist.** Owner, editor and viewer, plus grant-and-deny
  overrides on a target and everything under it, enforced on every audited write and in
  search (`security/authz.py`). They stop at a document, not a word.
- **Language machinery exists**: the known / unknown / never-determined distinction
  (`llm/language_policy.py`); a four-tier measure of how well a model covers a script, with an
  honest "cannot tell" (`llm/script_coverage.py`, `llm/language_coverage.py`, served as
  language fit); model recommendation (`llm/model_recommendations.py`).
- **Prototype inheritance** (`models/node_prototypes.py`): parent to child, child overrides,
  raises on a cycle. Profiles and structured segments use this one system.
- **Pieces of the formats work ship already**: Parquet, IIIF, W3C annotation and RDF export
  through one record stream (`export_service.py`); a IIIF and W3C-annotation importer
  (`importers/iiif_import.py`), and IIIF by reference from a manifest or collection link
  (`importers/iiif_source.py`; the one IIIF spec is `iiif.md`); a Convert-to-SVG tool (a vision model redraws; it is not made
  from geometry); a table-extraction tool (`workflows/tools/table_extract.py`).
- **A generated command line.** The CLI is generated from the OpenAPI contract (about 700
  commands), so a new route gets its command for nothing. Nobody hand-writes segment commands.
- **Honest absence has four spellings already** (`RegionConfidence`, the geometry status keys,
  `language_meta`, `frame_status`). This set reuses them; it does not invent a fifth.

**What is missing.**

- **No segment has a lasting identity.** A box has no id; boxes are addressed by position in
  a list, or by character offsets. A re-run makes a whole new list.
- **Geometry is one block of JSON for each result** (`Artifact.ocr_geometry`), not one record
  for each segment. Every reader of that block is a place the migration must reach.
- **Polygons are carried but not used**: crops are always rectangles; there is no mask.
- **Versions exist at two levels that do not meet** (a whole result; a reading's revisions).
  Neither is per segment. This design joins them; it does not add a third.
- **No direction anywhere**; language is recorded for a document only, script only on a
  reading; the detector knows English and Spanish.
- **No merge or split** in the Source view; no segment editing on the iPad or iPhone.
- **No PageXML, ALTO, TEI, MEI, hOCR or YOLO** in or out. The Parquet export carries no
  geometry.
- **Kraken is inference only**, and is not yet run automatically at import (#4822).
- **No hands, campaigns, certainty or damage, typed links between segments, named reading
  orders, or declared signs.**
- **A second chaining mechanism ships** beside workflows (`execution/chaining.py`, with its own
  routes), so "a chain is a workflow" is also a migration.

An earlier ruling stands and fits: language and other attributes are to **cascade**, with an
override at any level. The one list of levels, used everywhere in this set:

```
app  >  project  >  folder  >  document (a group of pages)  >  page  >  region  >  line
     >  word  >  character
```

Language, script, direction, and hand inherit down app > project > folder > document > page > region > line > word > glyph > stroke, allowing multiple expected scripts per node on multilingual items.

## How the existing specs fit under this one

This spec is the one home for the shared ideas. The others keep their own work and point
here. (They moved into this folder from `specs/kg/` on 2026-09-19; milestones and behaviour ids
are unchanged.)

- `archival-data-model-plan.md` — the staged plan (2026-09-08), removed 2026-11-30. Its
  primitive (the segment), its four slots and its delivery rule are here; its phases are
  behaviours and build-order steps in the specs named under "Where the staged plan's phases
  live" below.
- `segment-representations.md` — the first slice: read a segment's crop and text, in the
  Inspector, over MCP and CLI, exported.
- `processing-model.md` — how a source is processed: recipe, step and tool, what each step makes
  (kind, level, language, script), how that meets names and statements, how each is named, and
  what a source holds when its recipe is done (its section E, "The finished source").
- `../reading/hallucination-trust.md` — text a model wrote that is not on the page: the trust record beside a
  model-written reading, the checks that fill it, and what the app, statements, search and exports do with a
  flagged line (DRAFT, #8305). It adds a record beside the reading defined here and changes no reading.
- `historical-text-normalization.md` — the text side: normalisation, dates, name variants
  across scripts, language detection, translation, transliteration.
- `ui/reader-overlay-frame-identity.md` and `ui/preview-surface.md` — already own "a box is
  only valid against the image it was measured on", and the Source view / Reader / Inspector split.

### Where the staged plan's phases live

The staged plan had twelve phases, P0 to P11. Each is now behaviours in the spec that owns it,
and that spec's build order (where it has one) holds the steps. A phase's part that no spec
held became a behaviour of this file on 2026-11-30 ("Behaviors", "From the staged plan").

| Phase (the plan's words) | Owner spec | Behaviours | Build-order steps |
|---|---|---|---|
| P0 read a segment's picture and text | `segment-representations.md`; `segments-and-geometry.md` | `segment.read.list`, `segment.read.representations`, `segment.mcp.get`, `segment.cli.get`, `segment.test.cross-surface`, `segment.export.map`; `source.seam.read-either-store`, `source.one-store` | Step 1.1 here; the first slice's own list ("The first slice") |
| P1 editing a segment on the Preview | `segment-editor.md` | `source.editor.draw-shapes`, `source.editor.reshape`, `source.editor.edits-are-actions`, `source.editor.system-undo`, `source.editor.redo-works` | slices 12 and 13 of the Slice plan |
| P2 transcriptions as a versioned set, editions | `readings-and-apparatus.md`; `segment-editor-crud.md` | `source.reading.set`, `source.reading.kinds`, `source.reading.levels`, `source.reading.equal-alternatives`, `source.reading.corrections-are-new`, `source.reading.chosen-is-worked-out`; `source.editor.levels-shown-side-by-side-and-switched` | slice 8 of the Slice plan |
| P3 vectors for a segment | this file; `segments-and-geometry.md`; `ui/search.md` | `source.search.hit-names-its-segments`, `source.vector.made-from-readings-and-pictures`; `source.derived.recomputable`; `search.embedding.change-is-a-re-embed-run` | Step 2.1 here |
| P4 provenance, versions, reasons | `segments-and-geometry.md`; `readings-and-apparatus.md`; `kg/kg-tables.md`; `compute/distillation.md`; this file | `source.segment.versioned-alone`, `source.seam.maker-for-each-segment`; `source.reading.author-and-guideline`, `source.reading.maker-set-by-engine`; `kg.tables.provenance.author-mark`, `kg.tables.provenance.modification-chain`; `distill.set.keeps-reasons`; `source.reading.keeps-its-reasons` | slice 5 of the Slice plan; Step 2.3 here |
| P5 zones and relationships | `ui/canvas-organize.md`; `segments-and-geometry.md` | `canvas-organize.link.archival-types`, `canvas-organize.link.document-ends`, `canvas-organize.set.record`, `canvas-organize.order.items`, `canvas-organize.export`, `canvas-organize.mcp-cli`; `source.segment.physical-and-logical`, `source.link.typed` | `ui/canvas-organize.md`, "Build order"; slice 10 of the Slice plan |
| P6 linguistic annotation, tags | this file; `readings-and-apparatus.md`; `segment-metadata.md` | `source.analysis.word-level-on-a-reading`; `source.mark.any-level`, `source.mark.authored-sets`; `source.metadata.tags-and-notes-ride-on-annotations` | Step 2.2 here; `segment-metadata.md`, "Build order" |
| P7 language and script coverage, no-Unicode | `languages-scripts-signs.md`; `models-chains-and-projects.md` | `source.lang.three-facts`, `source.lang.registries`, `source.lang.cascade`, `source.sign.declared`, `source.sign.shown-as-picture`, `source.font.find-and-add`; `source.model.coverage-two-ways` | slices 9 and 14 of the Slice plan |
| P8 authority linking, the web of data | `kg/kg-enrichment.md` | `kg.jsonld.export`, `kg.rdf-export-visible`, `kg.enrich.sources.settings`, `kg.enrich.provenance`, `kg.enrich.ontology-layer`; `source.segment.citable` (entity cards: another lane specifies them; see `kg/kg-entity-inspector.md`) | none yet (`kg/kg-enrichment.md` has no build order) |
| P9 one exporter, folder sync, contribute | `export/exporter.md`; `synced-folder.md`; `formats-and-training.md`; `export/open-standards-profile.md` | `export.one-stream-feeds-every-record-emitter`, `export.exporter-manager-continuous-sync`, `export.huggingface-dataset-ready-bundle`; `source.sync.out-is-the-exporters`, `source.sync.four-ways-in`; `source.train.set-from-selection` | `export/exporter.md` and `export/open-standards-profile.md`, "Build order"; slice 11 of the Slice plan |
| P10 a distilled palaeography model | `compute/distillation.md` | `distill.set.keeps-reasons`, `distill.reasoning.traces-in-the-ledger`, `distill.reasoning.two-arms`, `distill.reasoning.ab-decides` | that file's own |
| P11 georeference | `maps-and-georeference.md` | `source.geo.gcp-is-a-segment`, `source.geo.transform-is-derived`, `source.geo.crs-explicit`, `source.geo.iiif-georef-out`, `source.geo.map-view-georeference-overlay` | slice 15 of the Slice plan |

What changed between the plan and the set: the plan's per-document Profile hinge is retired (see
"The words"); its granularity ladder is replaced by this set's (no separate "glyph" or
"page-part" level, and it reaches above the page); a "layer" of segments is a pass; a
"transcription" in an "edition" is a reading with a kind and a level; "representations" are
readings plus worked-out things; a geographic place is not an anchor kind
(`maps-and-georeference.md`). Structured data (rows and fields read from a page) is specified in
`structured-data.md`, not here.

**The manual.** The plan asked for a user-manual section, "How Fichero stores what it reads":
what a segment is, how a page's regions, lines and words relate, and why that shape lets a claim
point back at the exact ink it came from, written for a researcher and not a developer. That
section is still owed; it is the same need as the "How Fichero represents a source" section
named in this file's header.

## The delivery rule (stated once, here; a gate, not a behaviour)

A capability is done only across the whole spine: **engine → app → agent (MCP) and command
line → tested → exportable.** Anything less is not done.

## Slice plan (2026-09-19; engine before app; each slice builds, tests and commits alone)

Rules for every slice: one typed, audited, undoable action for every write; pydantic models;
routes in the OpenAPI contract (the command line is generated from it, and the Swift client
too: no hand-written URLs); a change event for every write; stores update one item in place;
tests pin behaviour ids; **temporary libraries only**. How an existing library reaches the
new model: the **schema** arrives when a library opens (new empty tables and columns, added
idempotently, safe to run twice, nothing rewritten); the **data** is converted a whole project
at once, in the background, by the running app's engine, after a snapshot, a page at a time
(ruled 2026-09-20, replacing "on each page's first edit"; an edit to a page not yet reached
converts that page there and then); every existing artifact, claim and highlight
stays resolvable; each slice that changes stored shape has a test that opens a library made
before the change.

### Slice 1 — one way to read a source's segments (engine only; writes nothing)

One engine call returns the segments of a source, whether they still live in today's block
of boxes or, later, in segment records. The caller cannot tell which. Because it writes
nothing, it cannot harm a library.

- **Behaviours:** `source.seam.read-either-store`, `source.seam.provisional-ids-refused`,
  `source.segment.names-its-image`, the "opening writes nothing" half of
  `source.store.edit-converts-its-page-first` (was `…ids-on-first-edit`), and the engine half of
  `source.one-store`.
- **Route:** `GET /api/segments/document/{doc_id}` (a new router registered at `/api/segments`,
  in `api/routes/document/segments.py`, following `content_representations.py`). Query:
  `artifact_id` (optional: one result's boxes), `pass_id` (optional), `kind` (optional: region,
  line, word…). Response model `SegmentListResponse`.
- **Models** (new file `models/segments.py`, exported from `models/__init__.py`; read shapes
  only in this slice, nothing is saved):
  - `SegmentRead`: `id: str`; `provisional: bool`; `document_id: str`; `pass_id: str`;
    `kind: str` (the anchor's granularity words: region, line, word…); `kind_raw: str | None`;
    `anchor: SourceAnchor` (rect, polygon where the box's metadata carries one, `rendition_id`
    copied from the result onto every segment, `char_start` / `char_end`, `rotation`);
    `baseline: list[list[float]] | None` (normalised to the same image); `text: str | None`
    (the box's own text, as the result gave it); `confidence: float | None`;
    `source_artifact_id: str | None`; `box_index: int | None`.
  - `PassRead`: `id: str`; `provisional: bool`; `document_id: str`; `name: str`;
    `provenance_kind` (the existing `ProvenanceKind`, set by the engine); `provider: str |
    None`; `model: str | None`; `run_id: str | None`; `created_at`.
  - `SegmentListResponse`: `document_id`, `passes: list[PassRead]`, `segments:
    list[SegmentRead]`.
- **Ids from the old block are provisional.** A segment read from `Artifact.ocr_geometry` gets
  `legacy:<artifact_id>:<box_index>` and `provisional: true`; its pass gets
  `legacy:<artifact_id>`. One helper (`assert_not_provisional`) raises a typed error, and every
  later write path calls it, so a provisional id can never be stored in a claim, a mark or a
  reading.
- **Who made each segment.** `SegmentRead` carries `provenance_kind` (the existing
  `ProvenanceKind`, the one claims use; → #4868, → #4869), **set by the engine**: `human` when the
  box's own provider or source proves a person drew it (a person's marquee is written into
  whatever machine result is showing, so this is known box by box), otherwise the pass's kind.
  It is never supplied by a caller and never defaults to `human`. There is no separate
  "hand-drawn" flag: one vocabulary for who made a thing, at every level. **A pass can therefore
  be mixed**: a machine's layout with a person's segments in it. Test: a machine result with
  one hand-drawn box returns that segment as `human` and the rest as the pass's kind.
- **One bad box never fails the page.** Today's boxes may have zero width or height, and a
  stored polygon may run off its image or have too few points; the anchor refuses all of
  these. Such a box is **still returned as a segment**, with the rect (or the polygon) left
  unset and the reason in `metadata["geometry_problem"]`. Nothing is clamped or invented.
  The same holds for a **baseline** (it must be two points or more, every number finite and
  inside the image, or it is left unset and reported) and for a polygon or baseline that is
  present but **cannot be read at all** (no usable pixel frame; values that are not numbers):
  it is reported, never dropped in silence. A bad rectangle never costs a good polygon, and a
  bad polygon never costs a good rectangle. No number that is not a number ever reaches the
  response.
- **Read shapes that last.** `SegmentRead` also has `metadata: dict` (raw pixel values from a
  tool go here, never into the anchor). `PassRead` also has `source_artifact_id` and
  `artifact_type` (the app ranks passes by them), and its `created_at` is a date and time or
  nothing, never an empty string. Passes come back ordered by `(created_at, id)`, segments in
  box order within a pass.
- **Kraken's polygon and baseline** ride in a box's `metadata` today, in pixels. The seam
  returns them normalised to the named image. A box with no polygon returns none (never a
  polygon invented from its rectangle).
- **Tests** (pytest marker `source_model`, added to `pyproject.toml`): a page with boxes
  returns one provisional segment for each box, rect for rect; every segment names the
  result's image; reading twice writes nothing (row counts and the artifact's `updated_at`
  unchanged; no `segments` table appears); a Kraken line's polygon and baseline come back
  normalised; `assert_not_provisional` refuses a `legacy:` id; a document with no geometry
  returns an empty list, not an error; **the same ids and rects come back from the route, the
  MCP tool and the generated command** (the hard gate).
- **Who may read.** The route takes a document id, so it uses today's per-target access check
  as it stands (a deny on a document or a folder above it refuses the read). The known gap in
  that check (→ #4917: a document's deny does not reach ids that are not documents) does not
  touch this route, because it never takes a bare segment id. Tests include **a viewer who is
  denied the document being refused**.
- **MCP:** one tool, `fichero_segments`, wrapping the route. **CLI:** generated.

Slices 2 to 6 are built. What each one built, and the tests that pin it, is recorded on the
behaviours it serves in `segments-and-geometry.md` (the `Built` notes under "Behaviors"; the build
notes file for these slices was folded in and removed on 2026-11-30, see "History" there).

### Slice 2 — the change stream learns segment ids

`emit_change` and `ChangeSpec` gain `segment_ids` (and `pass_ids`), beside the id lists they
already carry; the Swift `ChangeEvent` decodes them. Nothing emits them yet. Behaviour:
`source.events.segment-ids`. Without this every later segment edit would refresh a whole page.

### Slice 3 — the schema: `Segment` and `Pass` records

Pydantic models saved through the ordinary store (a table appears on first save; columns are
added on open). A segment belongs to **exactly one pass**. Indexes are written by hand in
`db/migrations/schema.py` and must serve 200,000 rows for one source: by document and pass;
by document, pass and kind; by parent; and a coarse tile key for reads by area. The box
around a shape is stored in four columns the engine alone writes. Behaviours:
`source.store.record-per-segment`, `source.store.bounded-reads`, `source.pass.named-authored`,
`source.pass.never-overwrites`, `source.segment.one-primitive`, `source.segment.open-kinds`,
`source.segment.lasting-id`, `source.segment.box-is-derived`. Tests include opening a library
made before the change, twice.

### Slice 4 — identity: matches, forwarding notes, a citable reference

`SegmentMatch` and forwarding records; one call that follows an old id to where that ink is
now. Forwarding is a graph with no loops: following it walks step by step, **raises** past a
depth of 64 (never truncates), and a merge whose target already forwards to the source is
refused with the reason. Behaviours: `source.segment.match-record`,
`source.segment.forwarding-notes`, `source.segment.carry-across-a-match`,
`source.segment.citable` (the reference resolves through the existing location resolver,
`/api/locations/resolve`, which gains a segment id; no second resolver).

### Slice 5 — versions for each segment, and refusing a stale edit

A version column; compare-and-set inside the transaction; a typed refusal that says what
changed. Behaviours: `source.segment.versioned-alone`, `source.segment.delete-is-undoable`,
`source.edit.stale-is-refused`.

### Slice 6 — converting one page (built; the unit of the whole-project conversion)

One action converts one page's boxes into segment records, with or without an edit; undo takes
back the edit and keeps the records. By the ruling of 2026-09-20 this is no longer how a
project is converted; it **survives** as two things: the action the whole-project conversion
runs once for each page, and the way an edit to a page not yet reached converts it at once.
Nothing built for it is thrown away. The rules are in `segments-and-geometry.md` ("Converting
one page: the rules"). Behaviours: `source.store.edit-converts-its-page-first`,
`source.store.never-converted-by-a-migration`, `source.store.one-page-per-conversion`,
`source.store.undo-first-edit-keeps-conversion` (and four more added 2026-09-20; see the
`source.store.*` behaviours under "Storage" in `segments-and-geometry.md`).

### Then, in dependency order

7. Shapes beyond the rectangle on `SourceAnchor` (point, open path, several shapes, curved
   baseline), the derived box, polygon crops and straightened line pictures.
8. Readings on segments: `ContentRepresentation` gains a segment id; the list of kinds opens;
   "which counts" is worked out, never stored as a flag. **Ruled 2026-09-20 to come before any
   whole-project conversion**, so that a page's words live on its segments and deleting a
   transcription keeps working.
8b. **Converting a whole project** (ruled 2026-09-20): started by itself when a project opens,
   in the background, by the running app's engine, after a snapshot that has been read back
   and checked; a page at a time with slice 6's action; safe to stop, start and repeat; refused
   when the disk is short; a report for each project. Rules and behaviours
   (`source.convert.*`) in `segments-and-geometry.md`, which also holds what was built (the build
   note for slices 8 to 10 was folded in on 2026-11-30 and removed). **Nothing of slices 6 to 8b reaches the app until
   the whole programme is done.**
9. The cascade (language, script, direction), extending `language_policy.resolve_language`,
   answering with where each value came from.
10. Reading orders, flows and typed links.
11. The format model and its harness (validate, loss report, round trip); then PageXML; then
    ALTO; then YOLO labels. TEI after those, with its own reader and writer.
12. The editor's performance trial: a hard gate. The numbers were ruled and the METHOD was
    not, which is how a gate becomes an argument; `segment-editor.md`'s "Slice 12: the speed
    trial, and how it is measured" now states the fixture, the machines, the run count, what
    counts as idle and what the result is compared with (`source.perf.*`).
13. The editor: one overlay, one input seam, every edit an action.
13b. Editing a page by its text (direction given 2026-09-20; design in `segment-editor.md`,
    `source.textedit.*`): the lines' readings as editable text beside a linked Source view;
    Return splits, Backspace joins, typing is a new reading, whole lines move in the reading
    order. Needs 8, 10, 12 and 13. Recommended home: the Reader; the choice is open.
14. Hands, campaigns, certainty and damage, letterforms, declared signs: independent of each
    other, any order, after 8.
15. Recordings; maps and control points; the canvas: self-contained, any time after 7.

**Ruled 2026-09-27** on the four items that had waited on the maintainer:
- **Rights records: go ahead.** They sit beside the permissions that already exist, and belong with
  slice 14.
- **A Segments pane: go ahead.** It sits beside the ruling that there is no browser pane kind, and
  belongs with slice 13 (the editor), after the speed trial (12).
- **Recipes beside the shipped default workflows: go ahead.** They belong to the workflow system,
  not this programme, so they are noted here and not built in it.
- **An action's audited record holding a researcher's own words: NOT approved, and ruled out.** The
  record sits inside the tamper-evident chain, which a purge could not then reach. A researcher's
  words live in readings and notes, which can be withdrawn and purged, and never in an audit row.

**Slice order after 11 and #5132** (ruled 2026-09-27): **12** (the speed trial, a hard gate on the
editor's UI) → **13** → **13b** → **14** → **15** (maps) → **8b** (whole-project conversion), and
8b only after the maintainer has tested.

**Build milestones proposed** (the spec set stays on `source-model`, 322): *source-model:
identity and storage* (slices 1 to 6); *source-model: shapes and readings* (7 to 10, 14);
*source-model: formats* (11), with *TEI* apart; *source-model: the segment editor* (12, 13);
*models, chains and projects*; *the synced folder*; *training and measuring*; *recordings*;
*rights and access*.

## Behaviors

The foundation has six of its own: the one store and its three store contracts, the anchor, and the one line
pass. Everything else is in the slices.

- `source.one-store` — **[PARTIAL]** (#4919; engine half pinned by `tests/unit/api/test_segments_route.py::TestReadEitherStore::test_one_provisional_segment_per_box_rect_for_rect`, app half by `fichero/Tests/Unit/general/Models/SegmentMappingTests.swift` (52 passing)) only one engine call returns a segment's shape, and only one returns
  its picture; the Source view, Reader, Inspector, agents, training and export all use them,
  and the app keeps no second store of segments. Not yet: (#8185, source model review 2026-12-19) the cited tests prove that provisional boxes map to segments and that the app's mapping keeps their values; neither shows that every consumer reads the one store, and `segment-editor.md` still keeps an artifact fallback. Its parts are `source.store.authoritative-record` (where a segment is kept), `source.store.one-resolver` (the engine's one way to reach it) and `source.store.read-through-one-resolver` (every consumer, the app's included, reaching it that way and no other).
- `source.builds-on-the-anchor` — **[PARTIAL]** (#4925 closed; `test_readings_across_split_and_merge.py::TestTheAnchorCanNameWhatItPointsAt`) a segment's place is a `SourceAnchor`, and the other three
  ways of saying "where" (`OCRGeometryBox`'s own box, `AgentNoteSourceAnchor`, and any new
  one) are retired onto it, slice by slice; no new addressing scheme is introduced. This is a
  migration, the largest in the programme, and each slice that retires one says so. Not yet: (#8185, source model review 2026-12-19) the cited test builds an anchor that names a reading; the type exists. It does not show `OCRGeometryBox`'s own box or `AgentNoteSourceAnchor` retired, and the migration is that retirement.
  Acceptance of the migration (#8185, source-ready edits 2026-12-20; manager ruling 2026-12-24): a library holding a
  box addressed by `OCRGeometryBox`'s own box and an agent note addressed by `AgentNoteSourceAnchor` is migrated;
  afterwards each is addressed by a `SourceAnchor` naming the same segment and the same span, no live record is
  addressed by a box (the artifact's kept block stays, as history and as the source of the pass's text), the
  migration run a second time changes nothing, and a reopened library answers the same. *Test:*
  `fichero-server/tests/unit/api/test_anchor_migration_8185.py`.
  **Built 2026-12-24 (#8185), the box half:** conversion is the retirement. After the open-time conversion
  (`convert_project`) each box of a reader's result is a segment whose `SourceAnchor` holds the box's rectangle, its
  words are a stored reading on that segment, no `legacy:` (box-addressed) segment is served, a second run finds
  nothing to convert and a reopened library answers the same (`TestABoxIsRetiredByConversion`). **Not yet:** the
  agent-note half (`AgentNoteSourceAnchor` onto `SourceAnchor`).
- `source.store.authoritative-record` — **[OK]** (#8185, #4919; source model review 2026-12-19: "one store" read as two promises, kept as
  two lines) a segment's shape, kind, parent, order and readings are kept in the engine's segment records and nowhere
  else. A reader's page artifact is an input: converting the page turns its boxes into segments, and once a page is
  converted no code reads its segments from the artifact. A conversion that fails leaves the page unconverted, says
  why, and writes no part of it. Acceptance: a page whose conversion is made to fail has no segment records and its
  artifact unchanged; the same page converted has segment records and nothing reads the artifact's boxes for it.
  *Test:* `fichero-server/tests/unit/api/test_one_store_authoritative_record_8185.py`.
  **Built 2026-12-23:** a page whose conversion fails at its last write (the box origins) has no pass or segment
  records, its artifact is unchanged, the run names the page and the reason, and the page reads as before from its
  result. The segments route no longer reads a converted row's words from the artifact's boxes: they are its
  readings, so a converted line with no reading shows no words, and changing the artifact's boxes under a converted
  page changes nothing the route serves. Rows converted before the conversion wrote readings get their words as a
  reading once, when the running engine opens the library (`maintenance/converted_readings.py`,
  `record_missing_readings`, a combined row its members' words joined; marked done in `librarysettings`); the
  conversion and that backfill build the reading with one helper (`converted_reading`). A combined segment shows the
  merge's joined reading. The pass's own text (the result's string its char spans index into) is still read from
  the artifact; that is not its boxes. (Ruled by the manager 2026-12-23: one source of truth.)
- `source.store.one-resolver` — **[PARTIAL]** (#8185, #4919; source model review 2026-12-19; split from
  `source.store.read-through-one-resolver` by the source-ready edits 2026-12-20) the engine has one resolver that
  returns a page's segments: their ids, geometry, kinds, parents, order and chosen readings. A page not yet converted
  is served its provisional segments, a page whose conversion failed its provisional segments and the reason, and a
  page whose artifact is older than its segments its segment records. The engine's own consumers (the routes the
  Inspector and the Reader call, agents, the page export and the training set) read through it and nowhere else.
  Acceptance: on a truth-eligible fixture page (one whose every line has a human-chosen reading, so the training set
  admits it), edit a shape, change the working pass, undo and reopen the library; every segment record that the
  segments route, the page export and the training set each return is matched by id, and for each id the geometry and
  the chosen reading are the same in every one of them. The training set may hold fewer records, never other values.
  The same holds for a page whose conversion was made to fail and a page whose artifact is older than its segments.
  *Test:* `fichero-server/tests/unit/api/test_one_resolver_engine_8185.py`.
  **Built 2026-12-24:** on an imported page whose every line a person corrected, the segments route, the page export
  and the training set return the same line records, matched by id, with the same geometry and chosen reading, before
  an edit, after it and after its undo. The training set's line text was every reading under the line run together
  (the chosen one, then the others and its words' text); it is now the line's first `TextEquiv`, the chosen reading
  (`training/line_pairs.py`, `_line_text`). With a second pass made the working one, the route and the export read it
  alike; after that choice is undone and the library reopened, the three agree again on the corrected pass.
  A page whose conversion failed is served its provisional segments, and its provisional pass says why
  (`PassRead.conversion_problem`: the reason the newest conversion run gave for the page).
  A converted page whose lines a person corrected, reshaped and gave baselines after conversion (its artifact older
  than its segments) is served its segment records, the edited shape and not the artifact's box, and the three agree.
  The one resolver is `segment_resolver.page_segments(db, doc_id, pass_id)` (beside `segment_readings.py`, which is
  at its size cap): a pass's live rows in
  `segment_order_key` order (box order, then down and across the page), each with its readings and the one that
  counts (`counting_by_kind`). The segments route (per pass) and `page_from_library` (so the export and the
  training set) read through it; the route's creation-order key `_segment_row_sort_key` is deleted, and
  `live_rows_in_order` (the app's box positions) uses `segment_order_key` too (manager ruling 2026-12-24). A pass's
  lines drawn from the foot of the page up are listed down the page, as exported
  (`TestOneOrderEverywhere`). The scoped list (`GET /api/segments`) and the one-segment read count a row through
  `counting_answers`, the same `counting_by_kind`; they read rows, not a page.
  **Not yet:** the app's evidence (a Swift test and what the person sees), which is
  `source.store.read-through-one-resolver` (Step 7.1); the engine half is built.
- `source.store.read-through-one-resolver` — **[GAP]** (#8185, #4919; source model review 2026-12-19) every consumer in
  the app (the Source view, the Reader and the Inspector) gets a page's segments from `source.store.one-resolver`
  and keeps no fallback of its own; the artifact fallback `segment-editor.md` describes is removed. Acceptance: on the
  fixture of `source.store.one-resolver`, after the same edit, pass change, undo and reopen, the records the app's
  Source view draws, the Reader lists and the Inspector shows are matched by id to the engine's export, and for each id
  the geometry and the chosen reading are the same; no app code path reads an artifact's boxes. *Test (to write):*
  `test_one_resolver_every_consumer_8185.py`.

- `source.model.one-line-pass` — **[PARTIAL]** (#5487, #5444; ruled 2026-10-05, #5467) *Built
  (2026-10-06): a reader of lines (`read-a-line`: a Kraken reader, or a vision model reading line by line)
  reads the lines of the page's working pass (`llm/working_lines.py`: the first pass in the working-pass
  ranking with shapes and live lines), on their own outlines and baselines (a line with none is read
  along three quarters of its box), and writes each line's words as a reading on that line
  (`representation.create` under the run, `workflow`, derived from the reader's page artifact, which
  keeps the page text and no geometry, marked `read_onto_pass`); lines are found only on a page with
  none. Kraken's regions are kept: its lines carry their region (`parent_box_index`) and conversion
  nests them (`parent_segment_id`). The tie (`source.job.tie-text-to-lines`) writes onto the same lines.
  A recipe's read step counts as done on a page whose lines carry its model's readings, and the
  training set finds a teacher's readings on those lines. Pinned by
  `fichero-server/tests/unit/workflows/test_one_line_pass_read_many.py`. Not built: the other producers in the table; nesting for Apple and VLM boxes (#5489); the cluster reader
  (`remote_read/runner.py`) still drops Kraken's regions.* Finding lines makes the page's one line pass;
  every reading after it adds readings to those lines and never makes a second line pass, and a model's
  regions stay the parents of the lines found in them.

From the staged plan (added 2026-11-30; the parts of its phases P3, P4 and P6 that no slice file
held; see "Where the staged plan's phases live"):

- `source.search.hit-names-its-segments` — **[PARTIAL]** (#5597; the plan's P3) a search result names the
  segments its match sits on, so opening a hit lands on those words on the page and not only on the page.
  *Built for a scoped search on a name (`people:`, `places:`): each hit carries the segments the entity's
  mentions are on when the page is tied (`metadata["segment_ids"]`, `api/routes/search/core.py`), pinned by
  `fichero-server/tests/unit/search/test_search_reads_the_record.py::test_results_carry_the_documents_and_lines_where_the_name_is_written`.
  Not built: a full-text hit and a vector hit name only the document.*
- `source.vector.made-from-readings-and-pictures` — **[GAP]** (#5547; the plan's P3) a text vector is made
  from a segment's reading and a picture vector from a segment's picture; each is a new version when the
  embedding model changes (`search.embedding.change-is-a-re-embed-run` in `ui/search.md`), names what it
  came from (`source.derived.recomputable` in `segments-and-geometry.md`) and is made by throttled
  background work. *Not built: `db/embeddings.py` embeds passages of a document's text and names no
  segment; there is no picture vector.*
- `source.analysis.word-level-on-a-reading` — **[GAP]** (#5547; the plan's P6, its design issue #4637)
  word-level analysis (tokens, part of speech, lemma, morphology, dependency) is kept as stretches of one
  reading of a segment, naming the model and version that made it, shown in the Inspector, returned over
  MCP and the command line, and exported as CoNLL-U. *Not built: spaCy's tokens and lemmas are used inside
  the finding of names and statements (`knowledge/spacy_svo.py`) and are not kept.*
- `source.reading.keeps-its-reasons` — **[GAP]** (#4636; the plan's P4) a reading can carry the reasons for
  it: a model's reasoning as the model returned it, or a person's rationale as they typed it. The reasons
  are shown beside the reading in the Inspector, a person can edit their own, and rival readings of one
  segment show their reasons side by side. *Not built: `ContentRepresentation` has no field for it. A
  teacher model's reasons are kept for training only (`distill.set.keeps-reasons` in
  `compute/distillation.md`), and the rationale of a statement's date or place is the knowledge graph's (`EvidentialDateRange.rationale`,
  `EvidentialPlace.rationale` in `models/knowledge.py`).*

Where the promises in "What stands on segments" are pinned: search landing on a segment and
vectors, `source.derived.recomputable` (segments) with `source.search.hit-names-its-segments` and
`source.vector.made-from-readings-and-pictures` (here); claims resting on segments,
`source.statement.on-segment` and `source.statement.both-ways` (segments); workflows taking
segments and giving passes, `source.chain.segments-to-any-reader` and
`source.chain.output-never-overwrites` (models); open lists, `source.segment.open-kinds`,
`source.reading.kinds`, `source.date.open-calendars`, `source.link.typed`.

Every behaviour in the set is tagged **[GAP]** and cites one of 35 grouped issues on milestone
`source-model` (322), filed 2026-09-19: one issue for each coherent piece of work, not one for
each behaviour. Four of them are marked BLOCKED on the maintainer.
- `source.unit.four-answers-and-words` **[GAP]** (#8321, #8335) — the units, characters, words and audit lines of `languages-scripts-signs.md` (`source.unit.*`) hold for the segment model here: every segment carries language, script and direction with their origin and confidence, and its characters. Test (to write): test_segments_carry_the_four_answers_8321.
- `source.reading.every-pass-on-one-line-set` **[GAP]** (#8389, #8387) — every reading pass is stored and shown line by line against one line set (the page's chosen lines), so line N of every pass is the same line on the image; clicking a line on the image or in any pane takes every pane to it. Owner report 2026-12-21: on a page with seven passes the readings did not tie back to the lines. Test (to write): test_line_level_and_page_level_pass_both_show_n_lines_and_click_syncs_panes_8389.
- `source.reading.page-level-text-aligned-to-lines` **[PARTIAL]** (#8389, #8382) — the text of a page-level reader is aligned onto the lines when saved (the alignment that exists for word boxes, Backfill Text Geometry), with a confidence per line; a line that cannot be aligned is marked, never guessed, and nothing falls back silently. Built (slice): a count mismatch is placed by text length against line width (`align_transcript_by_extent`), each line with a confidence, an unplaced baseline marked `alignment_state=unaligned`, an unplaced text line listed. Test path: fichero-server/tests/unit/media/test_transcript_alignment.py::test_page_level_text_aligns_with_line_confidence_and_marks_the_unaligned_8389.
- `source.reading.derived-pass-links-to-source-lines` **[GAP]** (#8389) — a derived pass (modernised, expanded, translation) keeps a link to the source lines each of its lines came from, so a translation line highlights its lines on the page. Test (to write): test_translation_line_maps_to_its_source_lines_8389.
- `source.reading.line-set-edit-realigns` **[GAP]** (#8389) — fixing the line set (a stamp read as lines, margin fragments, a reading order that jumps) re-aligns the passes rather than orphaning them. Test (to write): test_editing_the_line_set_realigns_passes_8389.

## Build order

### The lane's plan (sm-ready, #5906, 2026-12-21)

The order the long-context source-model lane builds in, one day a line. It is the Stages below read top to bottom,
with each step's open behaviours (every id not yet [OK]) dealt one a day for Stage 0 and the steps the source model
review (#8185) added, two a day elsewhere, and the slice files' own steps that carry that review's fixes placed where
they unblock the next ones: human-only ground truth after Stage 0 (`ground-truth.md` Steps 1.1 and 1.2: a model can
still mark a whole pass, `segment.pass_ground_truth` lacks the region action's check), one left-out predicate after
the anchors (`segment-metadata.md` Step 1.2), and the input reading and the execution history after tools on segments
(`segment-actions.md` Steps 1.3 and 1.8). Engine paths are under `fichero-server/src/fichero_server/`, app paths under
`fichero/fichero/`; a test with no path is one the day writes first. Audited against integration on 2026-12-21: Step
0.1 is built (both lines [OK]) and is not in the list; the [OK] lines a step still names are left out of its days.
The source model review's defects were re-read in the code that day and are still there: `models/anchors.py` accepts
a span with no reading or one end (Step 3.2), `models/readings.py::replace_stretch` counts with `str.count` and no
action calls it (Step 4.3), `formats/alto.py` divides by a zero page width and drops an odd last coordinate (Step 6.2).

1. Step 0.2: `source.store.duckdb-spill-survives-a-query` · `core/duckdb_session.py`, `api/routes/document/documents.py` · test: test_duckdb_spill_survives_a_query_6272.py · #6272
2. Step 0.3: `source.words.packed-per-line` · `models/segments.py`, `workflows/tools/apple_vision_worker.py`, `media/ocr_geometry.py` · test: test_words_packed_per_line_5395.py · #5395
3. Step 0.4: `engine.silent.originals-access-restored-after-update` · `api/routes/auth/sandbox_access.py`, `export_service.py`; app `Services/FolderAccessManager.swift` · test: LaunchLoadOrderTests.swift, test_display_404_names_why_unreachable_original.py, test_export_service.py, test_export_unreadable_image_5966.py · #6307, #6308, #6306, #5966
4. Step 0.4: `engine.silent.originals-reason-is-one-of-three` · `api/routes/auth/sandbox_access.py`, `export_service.py`; app `Services/FolderAccessManager.swift` · test: LaunchLoadOrderTests.swift, test_display_404_names_why_unreachable_original.py, test_export_service.py, test_export_unreadable_image_5966.py · #6307, #6308, #6306, #5966
5. Step 0.4: `engine.silent.originals-unreachable-shows-thumbnail` · `api/routes/auth/sandbox_access.py`, `export_service.py`; app `Services/FolderAccessManager.swift` · test: LaunchLoadOrderTests.swift, test_display_404_names_why_unreachable_original.py, test_export_service.py, test_export_unreadable_image_5966.py · #6307, #6308, #6306, #5966
6. Step 0.4: `source.export.unreadable-image-fails-only-its-page` · `api/routes/auth/sandbox_access.py`, `export_service.py`; app `Services/FolderAccessManager.swift` · test: LaunchLoadOrderTests.swift, test_display_404_names_why_unreachable_original.py, test_export_service.py, test_export_unreadable_image_5966.py · #6307, #6308, #6306, #5966
7. Step 0.4: `engine.silent.originals-one-press-reconnect` · `api/routes/auth/sandbox_access.py`, `export_service.py`; app `Services/FolderAccessManager.swift` · test: LaunchLoadOrderTests.swift, test_display_404_names_why_unreachable_original.py, test_export_service.py, test_export_unreadable_image_5966.py · #6307, #6308, #6306, #5966
8. `ground-truth.md` Step 1.1: its Behaviours line · `api/routes/document/segments.py`, `api/routes/document/segment_readings.py` · test: its Tests line · #4947
9. `ground-truth.md` Step 1.2: its Behaviours line · `api/routes/document/segments.py` (`segment.pass_ground_truth` gets the region action's person check) · test: its Tests line · #4947, #5404
10. Step 1.1: `source.one-store` · `models/segments.py`, `api/routes/document/segments.py` · test: SegmentMappingTests.swift, test_one_resolver_engine_8185.py, test_one_store_authoritative_record_8185.py, test_segments_route.py · needs an issue (#8185 tracks it)
11. Step 1.1: `source.store.authoritative-record` · `models/segments.py`, `api/routes/document/segments.py` · test: SegmentMappingTests.swift, test_one_resolver_engine_8185.py, test_one_store_authoritative_record_8185.py, test_segments_route.py · needs an issue (#8185 tracks it)
12. Step 1.1: `source.store.one-resolver` · `models/segments.py`, `api/routes/document/segments.py` · test: SegmentMappingTests.swift, test_one_resolver_engine_8185.py, test_one_store_authoritative_record_8185.py, test_segments_route.py · needs an issue (#8185 tracks it)
13. Step 1.2: `source.builds-on-the-anchor` · `models/anchors.py`, a migration in `db/` · test: test_anchor_migration_8185.py, test_readings_across_split_and_merge.py · needs an issue (#8185 tracks it)
14. Step 1.3: `source.model.one-line-pass`, `source.extract.statements-on-segments` · `llm/working_lines.py`, `workflows/tool_outputs.py`, `models/segments.py` · test: test_names_as_mentions.py, test_one_line_pass_read_many.py · #5489, #5488, #4932, #5490
15. Step 1.3: `source.statement.on-segment`, `source.extract.account-lines-are-rows` · `llm/working_lines.py`, `workflows/tool_outputs.py`, `models/segments.py` · test: test_names_as_mentions.py, test_one_line_pass_read_many.py · #5489, #5488, #4932, #5490
16. Step 1.3: `kg.prov.every-row-rests-on-a-stretch` · `llm/working_lines.py`, `workflows/tool_outputs.py`, `models/segments.py` · test: test_names_as_mentions.py, test_one_line_pass_read_many.py · #5489, #5488, #4932, #5490
17. Step 1.4: `source.extract.every-output-declares-its-anchor`, `source.extract.one-fact-one-home` · `workflows/tool_outputs.py` · test: test_check_tool_outputs_declared.py · #5596, #5597
18. Step 1.4: `source.extract.date-run-artifacts-taken-back`, `source.extract.places-one-home` · `workflows/tool_outputs.py` · test: test_check_tool_outputs_declared.py · #5596, #5597
19. `segment-metadata.md` Step 1.2: its Behaviours line · `api/routes/document/segments.py`, `api/routes/document/content_representations.py` · test: its Tests line · needs an issue
20. Step 1.5: `source.extract.corrected-in-place` · app `Services/StatementService.swift`, `Views/Inspector/Source/Sections/InspectorStatementsSection.swift` · test: test_corrected_in_place.py · #5602
21. Step 1.6: `proto.entity.values-and-sources-as-on-a-node`, `source.format.names-in-every-tei` · `workflows/attribute_sources.py`, `export_service.py`, `formats/tei.py` · test: test_attributes_cite.py, test_dataset_query_views.py, test_entity_card_values_and_sources.py, test_export_reads_the_record.py · #5600, #5603, #5743
22. Step 1.6: `structured.view.saved-views-on-folders`, `source.extract.attributes-cite` · `workflows/attribute_sources.py`, `export_service.py`, `formats/tei.py` · test: test_attributes_cite.py, test_dataset_query_views.py, test_entity_card_values_and_sources.py, test_export_reads_the_record.py · #5600, #5603, #5743
23. Step 1.6: `source.extract.exported` · `workflows/attribute_sources.py`, `export_service.py`, `formats/tei.py` · test: test_attributes_cite.py, test_dataset_query_views.py, test_entity_card_values_and_sources.py, test_export_reads_the_record.py · #5600, #5603, #5743
24. Step 1.7: `source.extract.run-on-any-level`, `source.tool.run-on-selection` · `tool_context.py`, `media/segment_pictures.py` · test: test_a_tool_is_given_the_pages_reading.py, test_run_on_any_level_5604.py · #5604, #5230, #5026
25. Step 1.7: `source.tool.scope-is-a-segment-selection`, `source.extract.outputs-attach-at-their-level` · `tool_context.py`, `media/segment_pictures.py` · test: test_a_tool_is_given_the_pages_reading.py, test_run_on_any_level_5604.py · #5604, #5230, #5026
26. Step 1.7: `source.tool.picture-is-optional-and-separate` · `tool_context.py`, `media/segment_pictures.py` · test: test_a_tool_is_given_the_pages_reading.py, test_run_on_any_level_5604.py · #5604, #5230, #5026
27. `segment-actions.md` Step 1.3: its Behaviours line · `api/routes/system/recipes.py` · test: its Tests line · #7112
28. `segment-actions.md` Step 1.8: its Behaviours line · `api/routes/system/recipes.py` (`_project_setup_view`) · test: its Tests line · #8116, #7327
29. Step 1.8: `source.read.a-failed-page-says-why-in-words`, `source.read.line-with-no-writing-is-read` · `recipes/start.py`, `api/routes/document/renditions.py`, `media/image_chain.py` · test: test_a_failed_page_says_why_in_words.py, test_candidates_fallback_chain.py, test_next_reader_for_a_hand_5758.py, test_unread_lines_not_read_5758.py · #5745, #5758, #5696, #6303
30. Step 1.8: `prep.a-mirrored-page-is-not-clear`, `prep.page.passed-over-renditions-are-shown` · `recipes/start.py`, `api/routes/document/renditions.py`, `media/image_chain.py` · test: test_a_failed_page_says_why_in_words.py, test_candidates_fallback_chain.py, test_next_reader_for_a_hand_5758.py, test_unread_lines_not_read_5758.py · #5745, #5758, #5696, #6303
31. Step 1.8: `source.recipe.candidates-fallback-chain` · `recipes/start.py`, `api/routes/document/renditions.py`, `media/image_chain.py` · test: test_a_failed_page_says_why_in_words.py, test_candidates_fallback_chain.py, test_next_reader_for_a_hand_5758.py, test_unread_lines_not_read_5758.py · #5745, #5758, #5696, #6303
32. Step 1.9: `source.read.vision-tools-reuse-a-saved-result`, `source.read.vision-empty-line-says-so` · `core/cores.py`, `workflows/circuit_breaker.py` · test: test_kraken_batch_bounded_5758.py, test_kraken_two_pages_at_once.py, test_threads_fit_the_machine_5953.py, test_vision_empty_line_says_so_5901.py · #6330, #5901, #5854, #5931, #6127
33. Step 1.9: `source.read.threads-fit-the-machine`, `source.recipe.hosted-read-failure-fails-the-page` · `core/cores.py`, `workflows/circuit_breaker.py` · test: test_kraken_batch_bounded_5758.py, test_kraken_two_pages_at_once.py, test_threads_fit_the_machine_5953.py, test_vision_empty_line_says_so_5901.py · #6330, #5901, #5854, #5931, #6127
34. Step 2.1: `source.pass.nothing-drawable-never-covers`, `source.store.dense-page-reads-whole-in-bound` · `api/routes/document/segments.py`, `api/routes/document/segment_conversion.py` · test: test_dense_page_whole_read_perf.py, test_pass_nothing_drawable_never_covers_to_spec.py, test_store_edit_converts_its_page_first_to_spec.py, test_the_engine_serves_the_drawn_pass.py · #4955, #4956, #4924
35. Step 2.1: `source.store.edit-converts-its-page-first` · `api/routes/document/segments.py`, `api/routes/document/segment_conversion.py` · test: test_dense_page_whole_read_perf.py, test_pass_nothing_drawable_never_covers_to_spec.py, test_store_edit_converts_its_page_first_to_spec.py, test_the_engine_serves_the_drawn_pass.py · #4955, #4956, #4924
36. Step 2.2: `source.convert.words-move-with-the-boxes`, `source.convert.a-converted-result-can-be-deleted` · `maintenance/project_conversion.py`, `api/routes/document/segment_conversion.py` · test: CarriedFactsTests.swift, test_a_new_result_is_a_pass_at_once.py, test_conversion_undo_and_refusals.py, test_converted_box_origins.py · #4998, #5066, #5165
37. Step 2.2: `source.segment.carried-facts-say-where-from`, `source.segment.carry-from-the-review` · `maintenance/project_conversion.py`, `api/routes/document/segment_conversion.py` · test: CarriedFactsTests.swift, test_a_new_result_is_a_pass_at_once.py, test_conversion_undo_and_refusals.py, test_converted_box_origins.py · #4998, #5066, #5165
38. Step 2.3: `source.pass.working`, `ui.preview.draws-a-pass-with-shapes` · `api/routes/document/segment_readings.py`, `models/reading_orders.py`; app `Models/SegmentStore.swift` · test: WorkingPassRankingTests.swift, test_an_import_has_no_rank_of_its_own.py, test_counting_and_working_pass.py, test_one_working_pass.py · #5077, #5425, #5450, #5232
39. Step 2.3: `source.editor.orders.say-where-they-came-from`, `source.pass.compose-from-layers` · `api/routes/document/segment_readings.py`, `models/reading_orders.py`; app `Models/SegmentStore.swift` · test: WorkingPassRankingTests.swift, test_an_import_has_no_rank_of_its_own.py, test_counting_and_working_pass.py, test_one_working_pass.py · #5077, #5425, #5450, #5232
40. Step 2.3: `reader.content-always-present` · `api/routes/document/segment_readings.py`, `models/reading_orders.py`; app `Models/SegmentStore.swift` · test: WorkingPassRankingTests.swift, test_an_import_has_no_rank_of_its_own.py, test_counting_and_working_pass.py, test_one_working_pass.py · #5077, #5425, #5450, #5232
41. Step 3.1: `source.segment.no-guessing-across-images`, `source.segment.physical-and-logical` · `models/segments.py`, `api/routes/document/georeference.py`, `formats/pagexml.py` · test: SegmentCheckMarkTests.swift, test_gcps_on_another_image.py, test_transkribus_real_files.py · #4926, #4927, #4928, #5168, #4615
42. Step 3.1: `source.metadata.check-mark-is-shown-or-retired`, `source.table.is-a-segment` · `models/segments.py`, `api/routes/document/georeference.py`, `formats/pagexml.py` · test: SegmentCheckMarkTests.swift, test_gcps_on_another_image.py, test_transkribus_real_files.py · #4926, #4927, #4928, #5168, #4615
43. Step 3.1: `geometry.review-word-boxes-on-ink` · `models/segments.py`, `api/routes/document/georeference.py`, `formats/pagexml.py` · test: SegmentCheckMarkTests.swift, test_gcps_on_another_image.py, test_transkribus_real_files.py · #4926, #4927, #4928, #5168, #4615
44. Step 3.2: `source.point.by-id-or-span` · `models/anchors.py`, `core/utf16_offsets.py` · test: TextOffsetUnitTests.swift, test_offsets_are_utf16_8185.py, test_reading_span_is_checked_8185.py, test_readings_across_split_and_merge.py · needs an issue (#8185 tracks it)
45. Step 3.2: `source.point.anchor-names-its-segment` · `models/anchors.py`, `core/utf16_offsets.py` · test: TextOffsetUnitTests.swift, test_offsets_are_utf16_8185.py, test_reading_span_is_checked_8185.py, test_readings_across_split_and_merge.py · needs an issue (#8185 tracks it)
46. Step 3.2: `source.point.span-is-checked` · `models/anchors.py`, `core/utf16_offsets.py` · test: TextOffsetUnitTests.swift, test_offsets_are_utf16_8185.py, test_reading_span_is_checked_8185.py, test_readings_across_split_and_merge.py · needs an issue (#8185 tracks it)
47. Step 3.2: `source.point.offsets-are-utf16` · `models/anchors.py`, `core/utf16_offsets.py` · test: TextOffsetUnitTests.swift, test_offsets_are_utf16_8185.py, test_reading_span_is_checked_8185.py, test_readings_across_split_and_merge.py · needs an issue (#8185 tracks it)
48. Step 3.3: `source.link.typed` · `models/typed_links.py`, `api/routes/document/typed_links.py` · test: test_typed_links.py · #4931, #5091
49. Step 3.4: `source.segment.flow`, `source.segment.reference-opens-on-every-device` · `api/routes/document/reading_orders.py`; app `Services/LinkService.swift`, `Models/SegmentReference.swift` · test: test_document_derived_text.py, test_flows_that_could_continue_onto_a_page.py, test_reading_orders.py · #4930, #5090, #5164
50. Step 3.4: `source.editor.draw-shapes` · `api/routes/document/reading_orders.py`; app `Services/LinkService.swift`, `Models/SegmentReference.swift` · test: test_document_derived_text.py, test_flows_that_could_continue_onto_a_page.py, test_reading_orders.py · #4930, #5090, #5164
51. Step 4.1: `source.hand.attributed`, `source.date.on-segment` · `models/hands.py`, `api/routes/document/hands.py`, `api/routes/document/annotations.py`, `models/editorial.py` · test: test_hands.py · #4935, #4936, #4937, #5097
52. Step 4.1: `source.certainty.damage-and-certainty-model`, `source.hand.not-provenance` · `models/hands.py`, `api/routes/document/hands.py`, `api/routes/document/annotations.py`, `models/editorial.py` · test: test_hands.py · #4935, #4936, #4937, #5097
53. Step 4.2: `source.hand.assign-from-every-surface`, `source.reading.chains-and-runs-are-links` · `api/routes/document/hands.py`; app Inspector sections · test: HandAssignmentTests.swift, test_hands.py, test_inspector_batch_actions_6082.py · #5161, #6492
54. Step 4.2: `source.hand.mixed-selection-shows-mixed`, `source.metadata.other-readings-are-counted` · `api/routes/document/hands.py`; app Inspector sections · test: HandAssignmentTests.swift, test_hands.py, test_inspector_batch_actions_6082.py · #5161, #6492
55. Step 4.3: `source.reading.stretch-names-its-reading` · `models/readings.py`, `api/routes/document/segment_readings.py` · test: test_correction_moves_its_stretches_8185.py, test_document_derived_text.py · needs an issue (#8185 tracks it)
56. Step 4.3: `source.reading.correction-moves-its-stretches` · `models/readings.py`, `api/routes/document/segment_readings.py` · test: test_correction_moves_its_stretches_8185.py, test_document_derived_text.py · needs an issue (#8185 tracks it)
57. Step 5.1: `source.lang.cascade` · `llm/language_policy.py` · test: test_language_cascade_levels.py, test_project_declared_scripts.py, test_unknown_stops_its_own_fact_8185.py · #4938, #5517
58. Step 5.1: `source.lang.cascade-walks-the-parent-segments` · `llm/language_policy.py` · test: test_language_cascade_levels.py, test_project_declared_scripts.py, test_unknown_stops_its_own_fact_8185.py · #4938, #5517
59. Step 5.1: `source.lang.unknown-stops-its-own-fact` · `llm/language_policy.py` · test: test_language_cascade_levels.py, test_project_declared_scripts.py, test_unknown_stops_its_own_fact_8185.py · #4938, #5517
60. Step 5.1: `proto.value.one-resolver-with-language` · `llm/language_policy.py` · test: test_language_cascade_levels.py, test_project_declared_scripts.py, test_unknown_stops_its_own_fact_8185.py · #4938, #5517
60b. Step 5.1b: `source.lang.one-chooser-everywhere`, `source.lang.one-route-resolves-and-puts`, `source.lang.a-persons-value-beats-detection` · `api/routes/document/source_settings.py` · test: test_source_settings_put_inherits_8401.py, test_a_persons_value_beats_detection_8401.py · #8401, #8352, #8392
61. Step 5.2: `source.dir.per-segment`, `source.dir.ttb-lr` · `llm/language_policy.py` · test: test_a_line_without_letters_takes_its_pages_direction.py, test_direction_cascade.py, test_direction_ttb_lr_5173.py, test_many_languages_per_page.py, test_pagexml_read.py · #5087, #5173, #5006
62. Step 5.2: `source.dir.above-the-line`, `source.dir.logical-order-stored` · `llm/language_policy.py` · test: test_a_line_without_letters_takes_its_pages_direction.py, test_direction_cascade.py, test_direction_ttb_lr_5173.py, test_many_languages_per_page.py, test_pagexml_read.py · #5087, #5173, #5006
63. Step 5.3: `source.dir.order-follows-the-resolved-direction` · `api/routes/document/segment_readings.py`, `llm/language_policy.py` · test: test_a_line_reads_from_its_words.py, test_composed_keeps_the_separators_8185.py, test_order_follows_the_resolved_direction_8185.py · #5433
64. Step 5.3: `source.reading.line-from-its-words` · `api/routes/document/segment_readings.py`, `llm/language_policy.py` · test: test_a_line_reads_from_its_words.py, test_composed_keeps_the_separators_8185.py, test_order_follows_the_resolved_direction_8185.py · #5433
65. Step 5.3: `source.reading.composed-keeps-the-separators` · `api/routes/document/segment_readings.py`, `llm/language_policy.py` · test: test_a_line_reads_from_its_words.py, test_composed_keeps_the_separators_8185.py, test_order_follows_the_resolved_direction_8185.py · #5433
66. Step 5.4: `source.lang.registries` · `llm/language_policy.py`, the importers in `formats/` · test: test_language_cascade_levels.py · #4938
67. Step 5.5: `source.sign.declared`, `source.sign.list-authority` · `models/signs.py`, `api/routes/document/signs.py` · test: test_declared_signs.py · #4939
68. Step 5.5: `source.sign.project-list` · `models/signs.py`, `api/routes/document/signs.py` · test: test_declared_signs.py · #4939
69. Step 5.6: `source.lang.project-language-first`, `storage.mojibake-surface-only` · `recipes/names.py`, `llm/language_policy.py` · test: test_names_read_in_the_projects_language_5708.py · #5708, #3077
70. Step 5.7: `source.fonts.per-script`, `source.fonts.chosen-at-three-levels` · `api/routes/system/fonts.py`; app `Models/TranscriptionFontStore.swift` · test: test_font_resolves_source_recipe_project.py, test_transcription_font_from_script_and_period.py · #5210
71. Step 5.7: `source.fonts.every-script-of-the-project` · `api/routes/system/fonts.py`; app `Models/TranscriptionFontStore.swift` · test: test_font_resolves_source_recipe_project.py, test_transcription_font_from_script_and_period.py · #5210
72. Step 5.8: `source.fonts.set-in-set-up-recipe-and-inspector`, `source.fonts.pane-keeps-size-only` · app `Models/TranscriptionFontStore.swift`, `Views/Shell/PaneHead/PaneChromeMenu.swift`, `Views/Inspector/Source/InspectorReadingEditor.swift` · test: FontChoiceSurfacesTests, PaneMenuOrderTests.swift, ReadingFontEverywhereTests, TranscriptionFontWiringShapeTests.swift · #5210
73. Step 5.8: `source.fonts.drawn-the-same-everywhere` · app `Models/TranscriptionFontStore.swift`, `Views/Shell/PaneHead/PaneChromeMenu.swift`, `Views/Inspector/Source/InspectorReadingEditor.swift` · test: FontChoiceSurfacesTests, PaneMenuOrderTests.swift, ReadingFontEverywhereTests, TranscriptionFontWiringShapeTests.swift · #5210
74. Step 6.1: `source.format.reuses-the-one-stream`, `source.format.corpus-fills-the-missing-shapes` · `export_service.py`, `api/routes/ingest/export.py` · test: test_formats_reuse_the_one_stream_4943.py · #4943, #5248, #4498
75. Step 6.1: `survey.box-libraries-commentary` · `export_service.py`, `api/routes/ingest/export.py` · test: test_formats_reuse_the_one_stream_4943.py · #4943, #5248, #4498
76. Step 6.2: `source.format.alto-in` · `formats/alto.py`, `api/routes/document/format_import.py` · test: test_alto.py, test_alto_malformed_geometry_8185.py · #4944
77. Step 6.2: `source.format.round-trip-alto` · `formats/alto.py`, `api/routes/document/format_import.py` · test: test_alto.py, test_alto_malformed_geometry_8185.py · #4944
78. Step 6.2: `source.format.alto-refuses-malformed-geometry` · `formats/alto.py`, `api/routes/document/format_import.py` · test: test_alto.py, test_alto_malformed_geometry_8185.py · #4944
79. Step 6.3: `source.format.keeps-unrecognised` · `formats/alto.py`, `formats/pagexml.py`, `formats/hocr.py`, `formats/harness.py` · test: test_escriptorium.py, test_every_construct_is_classified_8185.py, test_hocr_and_yolo.py, test_import_into_library.py · needs an issue (#8185 tracks it)
80. Step 6.3: `source.format.every-construct-is-classified` · `formats/alto.py`, `formats/pagexml.py`, `formats/hocr.py`, `formats/harness.py` · test: test_escriptorium.py, test_every_construct_is_classified_8185.py, test_hocr_and_yolo.py, test_import_into_library.py · needs an issue (#8185 tracks it)
81. Step 6.5: `source.format.package-folder` · `importers/ingest.py`, `importers/interchange_pairing.py` · test: test_folder_of_images_and_layout.py, test_loose_files_dropped_together_pair.py, test_pairing_ignores_case.py · #5132
82. Step 6.6: `source.format.round-trip-columnar` · `export_service.py`, `api/routes/ingest/export.py` · test: test_round_trip_columnar_4946.py · #4946
83. Step 6.7: `source.format.w3c-in` · `formats/w3c_annotation.py` · test: test_w3c_in_4946.py · #4946
84. Step 6.8: `source.format.geo-in`, `source.geo.iiif-georef-in` · `formats/iiif_georef.py`, `api/routes/document/georeference.py` · test: test_a_georeferencing_file_imports_as_a_pass.py, test_iiif_georef.py · #5125, #5126
85. Step 6.9: `source.format.export-page-as-offers-every-choice` · `api/routes/ingest/export.py`; app the File menu's export command · test: test_export_page_as_offers_every_choice_5162.py · #5162
86. Step 7.1: `source.editor.smooth-when-dense` · app `Views/Preview/ImageViewer/OCRGeometryOverlay.swift`, `Models/SegmentStore.swift`, `Services/SegmentService.swift` · test: DocumentBoxMappingTests.swift, test_one_resolver_every_consumer_8185.py, test_segment_redo_of_delete_translate_simplify.py, test_segment_undo_refuses_after_others_edit.py · #4940, #5142, #4954, #4957
87. Step 7.1: `source.editor.overlay-moves-with-the-image` · app `Views/Preview/ImageViewer/OCRGeometryOverlay.swift`, `Models/SegmentStore.swift`, `Services/SegmentService.swift` · test: DocumentBoxMappingTests.swift, test_one_resolver_every_consumer_8185.py, test_segment_redo_of_delete_translate_simplify.py, test_segment_undo_refuses_after_others_edit.py · #4940, #5142, #4954, #4957
88. Step 7.1: `source.app.overlays-draw-from-the-seam` · app `Views/Preview/ImageViewer/OCRGeometryOverlay.swift`, `Models/SegmentStore.swift`, `Services/SegmentService.swift` · test: DocumentBoxMappingTests.swift, test_one_resolver_every_consumer_8185.py, test_segment_redo_of_delete_translate_simplify.py, test_segment_undo_refuses_after_others_edit.py · #4940, #5142, #4954, #4957
89. Step 7.1: `source.editor.redo-works` · app `Views/Preview/ImageViewer/OCRGeometryOverlay.swift`, `Models/SegmentStore.swift`, `Services/SegmentService.swift` · test: DocumentBoxMappingTests.swift, test_one_resolver_every_consumer_8185.py, test_segment_redo_of_delete_translate_simplify.py, test_segment_undo_refuses_after_others_edit.py · #4940, #5142, #4954, #4957
90. Step 7.1: `source.store.read-through-one-resolver` · app `Views/Preview/ImageViewer/OCRGeometryOverlay.swift`, `Models/SegmentStore.swift`, `Services/SegmentService.swift` · test: DocumentBoxMappingTests.swift, test_one_resolver_every_consumer_8185.py, test_segment_redo_of_delete_translate_simplify.py, test_segment_undo_refuses_after_others_edit.py · #4940, #5142, #4954, #4957
91. Step 7.2: `source.editor.library-lists-segments`, `source.editor.selection-like-preview` · app `Views/Preview/ImageViewer/Regions/DocumentOverlay.swift` · test: test_scoped_segment_listing.py · #4941, #5215, #5207, #5236, #5288
92. Step 7.2: `source.editor.thin-by-default`, `source.editor.multi-selection-moves-together` · app `Views/Preview/ImageViewer/Regions/DocumentOverlay.swift` · test: test_scoped_segment_listing.py · #4941, #5215, #5207, #5236, #5288
93. Step 7.2: `layers.boxes.visible-with-order-numbers` · app `Views/Preview/ImageViewer/Regions/DocumentOverlay.swift` · test: test_scoped_segment_listing.py · #4941, #5215, #5207, #5236, #5288
94. Step 7.3: `source.editor.join-group`, `source.editor.rotate-a-segment-as-one-action` · app `Models/SegmentEditRunner.swift`; `api/routes/document/segments.py` · test: PaintToolTests.swift, test_paint_fits_a_shape.py, test_segment_name.py · #5159, #6494, #5200, #6512, #6513
95. Step 7.3: `source.editor.regions-in-colours`, `source.metadata.a-segment-has-a-name` · app `Models/SegmentEditRunner.swift`; `api/routes/document/segments.py` · test: PaintToolTests.swift, test_paint_fits_a_shape.py, test_segment_name.py · #5159, #6494, #5200, #6512, #6513
96. Step 7.3: `source.editor.paint-fits-a-shape` · app `Models/SegmentEditRunner.swift`; `api/routes/document/segments.py` · test: PaintToolTests.swift, test_paint_fits_a_shape.py, test_segment_name.py · #5159, #6494, #5200, #6512, #6513
97. Step 7.4: `source.editor.orders.a-secondary-order-can-be-deleted`, `source.compare.pick` · app `Views/Segments/SegmentsPaneView.swift`; `models/reading_orders.py` · test: ReadingOrderStoreTests.swift, SegmentsPaneHostingTests.swift, SegmentsPaneTests.swift, test_reading_orders.py · #4942, #5160, #5900
98. Step 7.4: `source.compare.segments-mode` · app `Views/Segments/SegmentsPaneView.swift`; `models/reading_orders.py` · test: ReadingOrderStoreTests.swift, SegmentsPaneHostingTests.swift, SegmentsPaneTests.swift, test_reading_orders.py · #4942, #5160, #5900
99. Step 7.5: `source.display.bounding-box-switch-works-on-a-pdf-page`, `source.select.one-selection-at-every-level` · app `Views/Preview/ImageViewer/Regions/DocumentOverlay.swift`, `Models/SegmentHierarchy.swift`, `Views/Components/ReadingOrder/SegmentOutlineRow.swift` · test: BoxKeyIdentityTests.swift, RegionSelectionPerPaneTests.swift, SegmentKindIconTests.swift, SegmentKindSymbolTests.swift · #6520, #6516, #6510, #6519, #5020
100. Step 7.5: `source.display.preview-path-ends-with-the-artefact`, `source.editor.kind-has-its-own-icon` · app `Views/Preview/ImageViewer/Regions/DocumentOverlay.swift`, `Models/SegmentHierarchy.swift`, `Views/Components/ReadingOrder/SegmentOutlineRow.swift` · test: BoxKeyIdentityTests.swift, RegionSelectionPerPaneTests.swift, SegmentKindIconTests.swift, SegmentKindSymbolTests.swift · #6520, #6516, #6510, #6519, #5020
101. Step 7.5: `source.editor.highlight-on-its-box` · app `Views/Preview/ImageViewer/Regions/DocumentOverlay.swift`, `Models/SegmentHierarchy.swift`, `Views/Components/ReadingOrder/SegmentOutlineRow.swift` · test: BoxKeyIdentityTests.swift, RegionSelectionPerPaneTests.swift, SegmentKindIconTests.swift, SegmentKindSymbolTests.swift · #6520, #6516, #6510, #6519, #5020
102. Step 7.6: `source.bar.every-verb-shown-grey-when-it-cannot-apply`, `source.display.the-pair-reads-alike` · app the Segments bar and `Views/Preview/ImageViewer/Regions/DocumentOverlay.swift` · test: PreviewBoxesOnRenditionTests.swift, PreviewWorkModeToolsTests.swift, ReadingTreeTests.swift, SegmentPartOfTextMenuTests.swift · #6511, #6522, #6514, #6523, #6509
103. Step 7.6: `source.bar.new-buttons-and-switches-have-unique-shortcuts`, `source.display.withdrawn-readings-are-shown-on-request` · app the Segments bar and `Views/Preview/ImageViewer/Regions/DocumentOverlay.swift` · test: PreviewBoxesOnRenditionTests.swift, PreviewWorkModeToolsTests.swift, ReadingTreeTests.swift, SegmentPartOfTextMenuTests.swift · #6511, #6522, #6514, #6523, #6509
104. Step 7.6: `prep.preview-draws-segments-on-the-selected-rendition` · app the Segments bar and `Views/Preview/ImageViewer/Regions/DocumentOverlay.swift` · test: PreviewBoxesOnRenditionTests.swift, PreviewWorkModeToolsTests.swift, ReadingTreeTests.swift, SegmentPartOfTextMenuTests.swift · #6511, #6522, #6514, #6523, #6509
105. Step 7.7: `reader.edit.content-is-editable-by-line`, `segment-editor.char-positions-on-the-reading-model` · app `Models/SegmentEditRunner.swift`, `Views/Reader/Knowledge/ReaderTextEditRunner.swift` · test: test_a_line_without_letters_takes_its_pages_direction.py, test_reader_directions.py, test_vertical_pages_read_top_to_bottom.py · #5001, #5154, #5190, #5212, #5147
106. Step 7.7: `reader.edit.an-unchanged-word-keeps-its-box`, `reader.edit.an-added-word-is-estimated` · app `Models/SegmentEditRunner.swift`, `Views/Reader/Knowledge/ReaderTextEditRunner.swift` · test: test_a_line_without_letters_takes_its_pages_direction.py, test_reader_directions.py, test_vertical_pages_read_top_to_bottom.py · #5001, #5154, #5190, #5212, #5147
107. Step 7.7: `source.textedit.every-direction` · app `Models/SegmentEditRunner.swift`, `Views/Reader/Knowledge/ReaderTextEditRunner.swift` · test: test_a_line_without_letters_takes_its_pages_direction.py, test_reader_directions.py, test_vertical_pages_read_top_to_bottom.py · #5001, #5154, #5190, #5212, #5147
108. Step 7.8: `source.lineeditor.one-path`, `source.lineeditor.on-the-image` · app `Views/Reader/Knowledge/ReaderTextEditRunner.swift`, `Views/Segments/CorrectThisLine.swift` · test: to write first · #5209, #5211, #5210
109. Step 7.8: `source.fonts.bundled`, `source.lineeditor.strip` · app `Views/Reader/Knowledge/ReaderTextEditRunner.swift`, `Views/Segments/CorrectThisLine.swift` · test: to write first · #5209, #5211, #5210
110. Step 8.1: `source.geo.gcp-is-a-segment`, `source.geo.crs-stored-as-wgs84` · `api/routes/document/georeference.py`, `formats/iiif_georef.py`, `formats/qgis_points.py` · test: test_a_control_point_has_a_place_on_the_earth.py, test_a_georeference_exports_from_the_library.py, test_a_georeferencing_file_imports_as_a_pass.py, test_iiif_georef.py · #4933, #5124, #5122, #5123
111. Step 8.1: `source.geo.iiif-georef-out`, `source.geo.names-a-place` · `api/routes/document/georeference.py`, `formats/iiif_georef.py`, `formats/qgis_points.py` · test: test_a_control_point_has_a_place_on_the_earth.py, test_a_georeference_exports_from_the_library.py, test_a_georeferencing_file_imports_as_a_pass.py, test_iiif_georef.py · #4933, #5124, #5122, #5123
112. Step 8.1: `source.geo.gcp-corrected-alone` · `api/routes/document/georeference.py`, `formats/iiif_georef.py`, `formats/qgis_points.py` · test: test_a_control_point_has_a_place_on_the_earth.py, test_a_georeference_exports_from_the_library.py, test_a_georeferencing_file_imports_as_a_pass.py, test_iiif_georef.py · #4933, #5124, #5122, #5123
113. Step 8.2: `source.geo.names-over-time`, `source.geo.gazetteer-candidates` · `api/routes/document/georeference.py`; app `Views/Library/ViewModes/Dataset/Map/DatasetMapView.swift` · test: MapOverlayTests.swift, test_external_authority_reconciliation.py, test_gazetteer_candidates.py, test_places_over_time.py · #5120, #5127, #5169, #1755
114. Step 8.2: `source.geo.overlay-drawn-over-the-contemporary-map`, `source.geo.geometry-over-time` · `api/routes/document/georeference.py`; app `Views/Library/ViewModes/Dataset/Map/DatasetMapView.swift` · test: MapOverlayTests.swift, test_external_authority_reconciliation.py, test_gazetteer_candidates.py, test_places_over_time.py · #5120, #5127, #5169, #1755
115. Step 8.2: `source.geo.map-view-georeference-overlay` · `api/routes/document/georeference.py`; app `Views/Library/ViewModes/Dataset/Map/DatasetMapView.swift` · test: MapOverlayTests.swift, test_external_authority_reconciliation.py, test_gazetteer_candidates.py, test_places_over_time.py · #5120, #5127, #5169, #1755
116. Step 9.1: `source.rights.one-check`, `source.rights.every-id-in-a-request-is-checked` · `models/rights.py`, `api/routes/document/rights.py` · test: test_holds_close_6320.py, test_rights_enforcement.py, test_rights_records.py · #4953, #4958, #5182
117. Step 9.1: `source.rights.claims-with-only-denied-evidence-are-hidden`, `source.rights.who-acts` · `models/rights.py`, `api/routes/document/rights.py` · test: test_holds_close_6320.py, test_rights_enforcement.py, test_rights_records.py · #4953, #4958, #5182
118. Step 10.1: `source.train.cost-before-training`, `source.model.partial-download-is-not-installed` · `recipes/discovery.py`, `recipes/assemble.py` · test: DecodeErrorWordsTests.swift, test_partial_download_is_not_installed_5857.py, test_saved_recipe_decodes_as_the_app_does_2026_10_19.py, test_start_offers_a_partial_reader_5857.py · #5692, #5857, #5838, #5830, #5885
119. Step 10.1: `source.find.step-names-who-can-do-it`, `source.onboard.reader-machine` · `recipes/discovery.py`, `recipes/assemble.py` · test: DecodeErrorWordsTests.swift, test_partial_download_is_not_installed_5857.py, test_saved_recipe_decodes_as_the_app_does_2026_10_19.py, test_start_offers_a_partial_reader_5857.py · #5692, #5857, #5838, #5830, #5885
120. Step 10.1: `source.project.setup-reads-back-whole` · `recipes/discovery.py`, `recipes/assemble.py` · test: DecodeErrorWordsTests.swift, test_partial_download_is_not_installed_5857.py, test_saved_recipe_decodes_as_the_app_does_2026_10_19.py, test_start_offers_a_partial_reader_5857.py · #5692, #5857, #5838, #5830, #5885
121. Step 10.2: `source.onboard.stages.mixed-writing-per-region`, `source.onboard.stages.layout-forms` · `recipes/sorting.py`, `recipes/start.py` · test: IntoWhatRunsTests.swift, test_a_chosen_reader_replaces_the_reader_set_6121.py, test_layout_forms_mixed_writing_model_links_5802.py, test_reader_per_material_to_spec.py · #5802, #5829, #6121
122. Step 10.2: `source.onboard.stages.step-names-its-model`, `source.onboard.auto.reader-per-material` · `recipes/sorting.py`, `recipes/start.py` · test: IntoWhatRunsTests.swift, test_a_chosen_reader_replaces_the_reader_set_6121.py, test_layout_forms_mixed_writing_model_links_5802.py, test_reader_per_material_to_spec.py · #5802, #5829, #6121
123. Step 10.3: `source.try.compare-in-setup-works`, `source.onboard.stages.try-waiting-says-why` · `recipes/discovery.py`, `recipes/start.py` · test: StageTryProgressTests.swift, test_compare_in_setup_works_5727.py, test_step_choices_on_the_plan.py, test_try_progress_in_place_5855.py · #5727, #5837, #5855, #5856, #5808
124. Step 10.3: `source.onboard.stages.try-progress-in-place`, `source.onboard.stages.compare-results-per-model` · `recipes/discovery.py`, `recipes/start.py` · test: StageTryProgressTests.swift, test_compare_in_setup_works_5727.py, test_step_choices_on_the_plan.py, test_try_progress_in_place_5855.py · #5727, #5837, #5855, #5856, #5808
125. Step 10.4: `source.onboard.stages.kinds-are-open-ended`, `source.onboard.your-material-waits` · `recipes/names.py`, `recipes/hands.py`, `recipes/assemble.py` · test: test_hands_are_hands_5836.py, test_no_material_refused_5813.py, test_open_ended_stage_questions_5805.py, test_setup_samples_5668.py · #5805, #5813, #5834, #5836, #5887
126. Step 10.4: `source.onboard.list-sources-shown`, `source.onboard.material.which-hand` · `recipes/names.py`, `recipes/hands.py`, `recipes/assemble.py` · test: test_hands_are_hands_5836.py, test_no_material_refused_5813.py, test_open_ended_stage_questions_5805.py, test_setup_samples_5668.py · #5805, #5813, #5834, #5836, #5887
127. Step 10.4: `source.onboard.stages.shapes-overlap-needs-shapes` · `recipes/names.py`, `recipes/hands.py`, `recipes/assemble.py` · test: test_hands_are_hands_5836.py, test_no_material_refused_5813.py, test_open_ended_stage_questions_5805.py, test_setup_samples_5668.py · #5805, #5813, #5834, #5836, #5887
128. Step 10.5: `source.onboard.first-launch-three-screens`, `source.onboard.ready-speaks-plainly` · `recipes/assemble.py`; app `Views/Onboarding/RecipeReadyFields.swift` · test: FirstRunStepSelectionTests.swift, SetUpSheetEnvironmentTests.swift, test_ready_speaks_plainly_5801.py · #5828, #5801, #5840, #5886, #6260
129. Step 10.5: `source.onboard.ready.grouped-sections`, `source.onboard.setup-sheet-has-the-projects-services` · `recipes/assemble.py`; app `Views/Onboarding/RecipeReadyFields.swift` · test: FirstRunStepSelectionTests.swift, SetUpSheetEnvironmentTests.swift, test_ready_speaks_plainly_5801.py · #5828, #5801, #5840, #5886, #6260
130. Step 10.5: `source.onboard.estimate-rows-are-per-step` · `recipes/assemble.py`; app `Views/Onboarding/RecipeReadyFields.swift` · test: FirstRunStepSelectionTests.swift, SetUpSheetEnvironmentTests.swift, test_ready_speaks_plainly_5801.py · #5828, #5801, #5840, #5886, #6260
131. Step 10.6: `source.onboard.credits.link-source-and-licence`, `source.recipe.train-offered-once-ready` · `recipes/examples.py`; app `Views/Onboarding/` · test: ModelRowWordsTests.swift, StageShowcaseTests.swift, test_credits_and_examples_5803.py, test_model_row_words_5812.py · #5803, #5804, #5812, #6095
132. Step 10.6: `source.find.model-row-words`, `source.items.icon-filmstrip-holds-through-a-pinch` · `recipes/examples.py`; app `Views/Onboarding/` · test: ModelRowWordsTests.swift, StageShowcaseTests.swift, test_credits_and_examples_5803.py, test_model_row_words_5812.py · #5803, #5804, #5812, #6095
133. Step 11.1: `catalogue.model-entry-is-concise`, `catalogue.folder-description-fields` · `llm/catalogue_lint.py`, `recipes/catalogue_step.py` · test: test_catalogue_counts_its_folders_when_it_starts_6275.py, test_catalogue_lint_5968.py, test_catalogue_stage_6087.py, test_folder_description_marker_language.py · #5968, #6169, #6277, #6275
134. Step 11.1: `catalogue.no-ai-analysis` · `llm/catalogue_lint.py`, `recipes/catalogue_step.py` · test: test_catalogue_counts_its_folders_when_it_starts_6275.py, test_catalogue_lint_5968.py, test_catalogue_stage_6087.py, test_folder_description_marker_language.py · #5968, #6169, #6277, #6275
135. Step 11.2: `catalogue.export.access-points-typed-by-the-graph`, `catalogue.fields-parse-risk` · `api/routes/document/documents.py` (`promote_catalogue`), `api/routes/ingest/export.py` · test: CatalogueExportCommandTests.swift, test_catalogue_access_points_typed.py, test_catalogue_date_edit_group.py, test_catalogue_stage_optional_fields.py · #6282, #6267, #6270
136. Step 11.2: `catalogue.table.date-edit-keeps-the-group`, `catalogue.export.new-optional-fields` · `api/routes/document/documents.py` (`promote_catalogue`), `api/routes/ingest/export.py` · test: CatalogueExportCommandTests.swift, test_catalogue_access_points_typed.py, test_catalogue_date_edit_group.py, test_catalogue_stage_optional_fields.py · #6282, #6267, #6270
137. Step 11.2: `catalogue.export.app-doors` · `api/routes/document/documents.py` (`promote_catalogue`), `api/routes/ingest/export.py` · test: CatalogueExportCommandTests.swift, test_catalogue_access_points_typed.py, test_catalogue_date_edit_group.py, test_catalogue_stage_optional_fields.py · #6282, #6267, #6270
138. Step 12.1: `decipher.mark.before-sign`, `decipher.list.several` · `models/signs.py`, `api/routes/document/signs.py` · test: to write first · #5329, #5330, #5331
139. Step 12.1: `decipher.parts.distribution-test`, `decipher.ident.is-a-judgement` · `models/signs.py`, `api/routes/document/signs.py` · test: to write first · #5329, #5330, #5331
140. Step 12.1: `decipher.list.versioned` · `models/signs.py`, `api/routes/document/signs.py` · test: to write first · #5329, #5330, #5331
141. Step 12.2: `decipher.model.detect`, `decipher.seq.counts` · `models/signs.py`, a new analysis module beside it · test: to write first · #5332, #5333, #5334
142. Step 12.2: `decipher.known.values`, `decipher.model.classify` · `models/signs.py`, a new analysis module beside it · test: to write first · #5332, #5333, #5334
143. Step 12.2: `decipher.seq.ngrams` · `models/signs.py`, a new analysis module beside it · test: to write first · #5332, #5333, #5334
144. Step 12.3: `decipher.see.correct-in-any-view`, `decipher.share.package` · `models/signs.py`; app a sign view · test: to write first · #5339, #5335, #5366
145. Step 12.3: `decipher.source.3d-and-rti`, `decipher.see.instance-sheet` · `models/signs.py`; app a sign view · test: to write first · #5339, #5335, #5366
146. Step 12.3: `decipher.share.publish` · `models/signs.py`; app a sign view · test: to write first · #5339, #5335, #5366

Needs an issue (the manager files these; each step's own behaviour ids are its scope, and #8185 only tracks the review):

- Step 1.1, the authoritative record and its one resolver (`source.store.authoritative-record`, `source.store.one-resolver`, `source.one-store`).
- Step 1.2, the anchor migration (`source.builds-on-the-anchor`).
- Step 3.2, the span checked and offsets in UTF-16 (`source.point.span-is-checked`, `source.point.offsets-are-utf16`, with `source.point.by-id-or-span` and `source.point.anchor-names-its-segment`).
- Step 4.3, a correction moves its stretches (`source.reading.correction-moves-its-stretches`, `source.reading.stretch-names-its-reading`).
- Step 6.3, every construct classified (`source.format.every-construct-is-classified`, `source.format.keeps-unrecognised`).
- `segment-metadata.md` Step 1.2, left out as one predicate following the parent (`source.metadata.left-out-one-predicate`, `source.metadata.left-out-follows-the-parent`).

Every open issue of the milestone has its step here, so `builder milestone source-model` places it (written out
2026-12-05 from the Slice plan above, the slice files' behaviour lines and the list of the milestone's open issues of
that day). How to read it:

- **The order is the order of building**: the stages follow the Slice plan, foundation first, and inside a stage the
  engine's steps come before the app's. Stage 0 is first by the owner's answer of 2026-12-01 (#5906 first). The new
  steps carry no `Depends on` line: the queue takes them top to bottom.
- **A step is its issues.** Its heading names three to five open issues of one area, and the step builds every
  behaviour line those issues are cited on. Its `Behaviours` line names at most five of them (the build-order guard's
  cap), the first line of each issue first; `Lines in` names the files that hold the rest. No step adds a behaviour:
  each id is a line of the file named.
- **#8185 is a tracking reference, not a scope.** It is the source model review, cited on Steps 1.1, 1.2, 3.2, 4.3,
  5.1, 5.3, 6.2, 6.3 and 7.1. For those steps the behaviour ids on the `Behaviours` line are the step: a step citing
  #8185 builds those ids and nothing else that cites #8185, and it is complete when they are.
- **`Tests`** are the files those lines name; where they name none the step writes the test first.
- **Size** is M throughout: the steps were not sized one by one. The steps split or added on 2026-12-19 from the
  source model review (#8185) are Size S, one day each.
- A slice file with a Build order of its own (`segment-metadata.md`, `segment-actions.md`, `ground-truth.md`,
  `segments-bar-and-display.md`, `segment-editor-crud.md`) keeps it for the detail inside one of these steps.
- The open issues with no step are under "For the owner" and "To the manager" at the end of this file.

### Stage 0 — Risk to data, first (question 34 of the retired questions list: #5906 comes first)

#### Step 0.1 — Copy into a project leaves its source alone (#5906)
- Behaviours: `source.copy.source-is-read-only`, `source.copy.copy-into-project-is-not-a-copy-between-projects`
- Tests: fichero-server/tests/unit/transfer/test_a_copy_leaves_the_source_alone_5906.py
- Lines in: `models-chains-and-projects.md`
- Size: S

#### Step 0.2 — The store survives a spilled query (#6272)
- Behaviours: `source.store.duckdb-spill-survives-a-query`
- Tests: fichero-server/tests/unit/db/test_duckdb_spill_survives_a_query_6272.py
- Lines in: `source-model.md`
- Size: S

#### Step 0.3 — The store stays small: words packed per line (#5395)
- Behaviours: `source.words.packed-per-line`
- Tests: fichero-server/tests/unit/models/test_words_packed_per_line_5395.py, test_counting_a_pass_does_not_unpack_words_8631.py (to write, in fichero-server/tests/unit/models/)
- Lines in: `segments-and-geometry.md`
- Files: `fichero-server/src/fichero_server/models/packed_words.py`
- Done when: the packed-words test stays green; counting a pass's words reads the packed count and does not unpack any line's words (#8631, first half; the query scoping is Step 13.2)
- Size: S

#### Step 0.4 — Linked originals stay reachable after a restart, and say why when they are not (#6307, #6308, #6306, #5966)
- Behaviours: `engine.silent.originals-access-restored-after-update`, `engine.silent.originals-reason-is-one-of-three`, `engine.silent.originals-unreachable-shows-thumbnail`, `source.export.unreadable-image-fails-only-its-page`, `engine.silent.originals-one-press-reconnect`
- Tests: tests/unit/api/test_display_404_names_why_unreachable_original.py, fichero-server/tests/unit/core/test_export_unreadable_image_5966.py, LaunchLoadOrderTests.swift, OriginalsGrantSweepTests.swift, OriginalUnreachableTests.swift, OriginalsReconnectTests.swift, LostFolderGrantTests.swift, SmallCopyBadgeTests.swift, test_export_service.py
- Lines in: `engine-silent-failures.md`, `models-chains-and-projects.md`
- Size: M

#### Step 0.5 — Splitting a page keeps a person's correction: copied readings remap their references (#8624)
- Behaviours: `source.split.carries-readings-over`
- Tests: fichero-server/tests/unit/api/test_readings_across_split_and_merge.py, test_split_remaps_reading_references_8624.py (to write, in fichero-server/tests/unit/api/)
- Lines in: `models-chains-and-projects.md`
- Files: `fichero-server/src/fichero_server/split_carry.py`
- Done when: after a page split every reading reference (`corrects_representation_id`) inside a carried line points at the copied ids; a strict project keeps the person's corrected text
- Size: S

#### Step 0.6 — Segment edits stay valid: merge refuses a repeated id, update refuses a bad parent (#8628, #8629)
- Behaviours: `source.editor.crud-one-action-each-every-door`, `source.editor.edits-are-actions`
- Tests: test_segment_edit_refusals_8628.py (to write, in fichero-server/tests/unit/api/), tests/unit/api/test_segments_route.py
- Lines in: `segment-editor.md`
- Files: `segment_parent_checks.py` (new, in the same folder as segments.py), `fichero-server/src/fichero_server/api/routes/document/segments.py`
- Done when: merge [A,B,B] is refused (422) and changes nothing; update refuses a parent that is the segment itself, its descendant or deleted, as reparent does; the parent checks shared with reparent live in segment_parent_checks.py and segments.py (at its size cap) gains no line
- Size: S

### Stage 1 — The foundation

#### Step 1.1 — One store: the authoritative record, read through one resolver (#8185)
- Behaviours: `source.one-store`, `source.store.authoritative-record`, `source.store.one-resolver`
- Tests: fichero-server/tests/unit/api/test_one_store_authoritative_record_8185.py, fichero-server/tests/unit/api/test_one_resolver_engine_8185.py, fichero-server/tests/unit/api/test_segments_route.py, fichero/Tests/Unit/general/Models/SegmentMappingTests.swift
- Lines in: `source-model.md` (the engine's persistence and its one resolver; the app's fallback removal and the cross-surface acceptance are Step 7.1)
- Size: S

#### Step 1.2 — The anchor migration: every reading and fact anchored to its segment (#8185)
- Behaviours: `source.builds-on-the-anchor`
- Tests: fichero-server/tests/unit/api/test_readings_across_split_and_merge.py, fichero-server/tests/unit/api/test_anchor_migration_8185.py
- Lines in: `source-model.md`
- Depends on: 1.1
- Size: S

#### Step 1.3 — One line pass, and every output comes into the page (#5489, #5488, #4932, #5490)
- Behaviours: `source.model.one-line-pass`, `source.extract.statements-on-segments`, `source.statement.on-segment`, `source.extract.account-lines-are-rows`, `kg.prov.every-row-rests-on-a-stretch`
- Tests: fichero-server/tests/unit/workflows/test_one_line_pass_read_many.py, test_names_as_mentions.py
- Lines in: `source-model.md`, `segments-and-geometry.md`, `kg/kg-confidence-and-provenance.md`
- Depends on: 1.2
- Size: M

#### Step 1.4 — Extracted data: every output declares its anchor, each fact has one home (#5596, #5597)
- Behaviours: `source.extract.every-output-declares-its-anchor`, `source.extract.one-fact-one-home`, `source.extract.date-run-artifacts-taken-back`, `source.extract.places-one-home`
- Tests: fichero-server/tests/unit/scripts/test_check_tool_outputs_declared.py
- Lines in: `source-model.md`
- Size: M

#### Step 1.5 — Extracted data: a fact is corrected on the page (#5602)
- Behaviours: `source.extract.corrected-in-place`
- Tests: fichero-server/tests/unit/workflows/test_corrected_in_place.py
- Lines in: `source-model.md`
- Depends on: 1.4
- Size: S

#### Step 1.6 — Extracted data: a value cites its words; export and views read the one record (#5600, #5603, #5743)
- Behaviours: `proto.entity.values-and-sources-as-on-a-node`, `source.format.names-in-every-tei`, `structured.view.saved-views-on-folders`, `source.extract.attributes-cite`, `source.extract.exported`
- Tests: fichero-server/tests/unit/core/test_export_reads_the_record.py, test_entity_card_values_and_sources.py, test_dataset_query_views.py, test_attributes_cite.py
- Lines in: `attributes-and-prototypes.md`, `formats-and-training.md`, `structured-data.md`, `source-model.md`
- Size: M

#### Step 1.7 — Tools run on segments, at any level (#5604, #5230, #5026)
- Behaviours: `source.extract.run-on-any-level`, `source.tool.run-on-selection`, `source.tool.scope-is-a-segment-selection`, `source.extract.outputs-attach-at-their-level`, `source.tool.picture-is-optional-and-separate`
- Tests: fichero-server/tests/unit/workflows/test_run_on_any_level_5604.py, fichero-server/tests/unit/workflows/test_a_tool_is_given_the_pages_reading.py
- Lines in: `source-model.md`, `segments-and-geometry.md`
- Files: `fichero-server/src/fichero_server/api/routes/search/core.py`, `fichero-server/src/fichero_server/db/embeddings.py`
- Done when: a full-text and a vector hit name the segments their match sits on, and a segment has a text vector that names what it was made from
- Size: M

#### Step 1.8 — A page that failed, has no lines or was passed over says so (#5745, #5758, #5696, #6303)
- Behaviours: `source.read.a-failed-page-says-why-in-words`, `source.read.line-with-no-writing-is-read`, `prep.a-mirrored-page-is-not-clear`, `prep.page.passed-over-renditions-are-shown`, `source.recipe.candidates-fallback-chain`
- Tests: tests/unit/recipes/test_unread_lines_not_read_5758.py, fichero-server/tests/unit/recipes/test_candidates_fallback_chain.py, fichero-server/tests/unit/recipes/test_next_reader_for_a_hand_5758.py, test_a_failed_page_says_why_in_words.py
- Lines in: `source-model.md`, `models-chains-and-projects.md`, `image-preparation.md`
- Size: M

#### Step 1.9 — Readers reuse a saved result, give the same answer twice and run as fast as the machine allows (#6330, #5901, #5854, #5931, #6127)
- Behaviours: `source.read.vision-tools-reuse-a-saved-result`, `source.read.vision-empty-line-says-so`, `source.read.batch-of-one`, `source.read.threads-fit-the-machine`, `source.recipe.hosted-read-failure-fails-the-page`
- Tests: fichero-server/tests/unit/llm/test_vision_empty_line_says_so_5901.py, fichero-server/tests/unit/llm/test_kraken_batch_bounded_5758.py, fichero-server/tests/unit/core/test_threads_fit_the_machine_5953.py, fichero-server/tests/unit/llm/test_kraken_two_pages_at_once.py
- Lines in: `source-model.md`, `models-chains-and-projects.md`
- Size: M

#### Step 1.10 — A spaCy name keeps its span (#8633)
- Behaviours: `source.extract.names-as-mentions`
- Tests: fichero-server/tests/unit/workflows/test_names_as_mentions.py
- Lines in: `source-model.md`
- Files: `fichero-server/src/fichero_server/importers/nlp_draft.py`, `fichero-server/src/fichero_server/workflows/tools/extractors.py`
- Done when: test_spacys_statements_rest_on_their_lines is green with the test unweakened: a spaCy name claim's span is the name ("Ruiz"), not the page text; the names-as-mentions tag goes back to [OK] only then
- Depends on: 1.3
- Size: S

### Stage 2 — Identity and storage (slices 1 to 6 and 8b)

#### Step 2.1 — The segment seam's follow-ups, the lean read path and first-edit conversion (#4955, #4956, #4924)
- Behaviours: `source.pass.nothing-drawable-never-covers`, `source.store.dense-page-reads-whole-in-bound`, `source.store.edit-converts-its-page-first`
- Tests: fichero-server/tests/unit/api/test_pass_nothing_drawable_never_covers_to_spec.py, fichero-server/tests/perf/test_dense_page_whole_read_perf.py, fichero-server/tests/unit/api/test_store_edit_converts_its_page_first_to_spec.py, test_the_engine_serves_the_drawn_pass.py
- Lines in: `segments-and-geometry.md`
- Size: M

#### Step 2.2 — Whole-project conversion, deleting a converted result, carrying facts across a match (#4998, #5066, #5165)
- Behaviours: `source.convert.words-move-with-the-boxes`, `source.convert.a-converted-result-can-be-deleted`, `source.segment.carried-facts-say-where-from`, `source.segment.carry-from-the-review`
- Tests: fichero-server/tests/unit/workflows/test_a_new_result_is_a_pass_at_once.py, fichero-server/tests/unit/maintenance/test_converted_box_origins.py, tests/unit/api/test_conversion_undo_and_refusals.py, CarriedFactsTests.swift
- Lines in: `segments-and-geometry.md`, `segment-editor-crud.md`
- Size: M

#### Step 2.3 — The working pass is what every surface shows; one pass composed from several (#5077, #5425, #5450, #5232)
- Behaviours: `source.pass.working`, `ui.preview.draws-a-pass-with-shapes`, `source.editor.orders.say-where-they-came-from`, `source.pass.compose-from-layers`, `reader.content-always-present`
- Tests: tests/unit/models/test_counting_and_working_pass.py, fichero-server/tests/unit/api/test_an_import_has_no_rank_of_its_own.py, fichero/Tests/Unit/general/Models/WorkingPassRankingTests.swift, fichero-server/tests/unit/api/test_one_working_pass.py
- Lines in: `segments-and-geometry.md`, `ui/preview-surface.md`, `segment-editor-crud.md`, `ui/reader-view.md`
- Size: M

### Stage 3 — Shapes, structure and links (slices 7 and 10)

#### Step 3.1 — Several images of a page, the ladder and its structure, tables and forms as segments (#4926, #4927, #4928, #5168, #4615)
- Behaviours: `source.segment.no-guessing-across-images`, `source.segment.physical-and-logical`, `source.metadata.check-mark-is-shown-or-retired`, `source.table.is-a-segment`, `geometry.review-word-boxes-on-ink`
- Tests: fichero-server/tests/unit/api/test_gcps_on_another_image.py, SegmentCheckMarkTests.swift, test_transkribus_real_files.py
- Lines in: `segments-and-geometry.md`, `segment-metadata.md`
- Size: M

#### Step 3.2 — A point by id or span: the span checked, offsets in UTF-16 (#8185)
- Behaviours: `source.point.by-id-or-span`, `source.point.anchor-names-its-segment`, `source.point.span-is-checked`, `source.point.offsets-are-utf16`
- Tests: test_reading_span_is_checked_8185.py (to write), test_offsets_are_utf16_8185.py (to write), TextOffsetUnitTests.swift (to write), fichero-server/tests/unit/api/test_readings_across_split_and_merge.py
- Lines in: `segments-and-geometry.md`
- Size: S

#### Step 3.3 — One typed link, its end an entity (#4931, #5091)
- Behaviours: `source.link.typed`, `source.link.end-is-entity`
- Tests: fichero-server/tests/unit/api/test_typed_links.py
- Lines in: `segments-and-geometry.md`
- Size: S

#### Step 3.4 — Flows across passes, a segment reference that opens everywhere, shapes drawn (#4930, #5090, #5164)
- Behaviours: `source.segment.flow`, `source.segment.reference-opens-on-every-device`, `source.editor.draw-shapes`
- Tests: fichero-server/tests/unit/api/test_reading_orders.py, fichero-server/tests/unit/api/test_flows_that_could_continue_onto_a_page.py, test_document_derived_text.py
- Lines in: `segments-and-geometry.md`, `segment-editor.md`
- Depends on: 3.3
- Size: M

### Stage 4 — Readings and the apparatus (slices 8 and 14)

#### Step 4.1 — Hands, campaigns and certainty; dates in any calendar; a researcher's marks (#4935, #4936, #4937, #5097)
- Behaviours: `source.hand.attributed`, `source.date.on-segment`, `source.mark.any-level`, `source.certainty.damage-and-certainty-model`, `source.hand.not-provenance`
- Tests: test_hands.py
- Lines in: `readings-and-apparatus.md`, `source-model.md`
- Size: M

#### Step 4.2 — Readings shown: hands in the Inspector, a line's versions as a tree (#5161, #6492)
- Behaviours: `source.hand.assign-from-every-surface`, `source.reading.chains-and-runs-are-links`, `source.hand.mixed-selection-shows-mixed`, `source.metadata.other-readings-are-counted`
- Tests: fichero-server/tests/unit/api/test_inspector_batch_actions_6082.py, fichero/Tests/Unit/general/Models/HandAssignmentTests.swift, test_hands.py
- Lines in: `formats-and-training.md`, `readings-and-apparatus.md`, `segment-editor-crud.md`, `segment-metadata.md`
- Size: M

#### Step 4.3 — A stretch names its reading; a correction moves its stretches (#8185)
- Behaviours: `source.reading.stretch-names-its-reading`, `source.reading.correction-moves-its-stretches`
- Tests: fichero-server/tests/unit/api/test_document_derived_text.py, test_correction_moves_its_stretches_8185.py (to write)
- Lines in: `readings-and-apparatus.md`
- Size: S

#### Step 4.4 — A search hit names its segments; a segment's vectors (#5597, #5547)
- Behaviours: `source.search.hit-names-its-segments`, `source.vector.made-from-readings-and-pictures`
- Tests: fichero-server/tests/unit/search/test_search_reads_the_record.py, test_segment_vectors_5547.py (to write)
- Lines in: `source-model.md`, `segments-and-geometry.md`
- Size: M

#### Step 4.5 — A reading keeps its reasons; word-level analysis on a reading (#4636, #5547, #4637)
- Behaviours: `source.reading.keeps-its-reasons`, `source.analysis.word-level-on-a-reading`
- Tests: test_reading_reasons_4636.py (to write), test_word_level_analysis_4637.py (to write)
- Lines in: `source-model.md`, `readings-and-apparatus.md`
- Files: `fichero-server/src/fichero_server/models/`, `fichero-server/src/fichero_server/knowledge/spacy_svo.py`
- Done when: a reading keeps a model's or a person's reasons and shows them in the Inspector, and word-level analysis is kept as stretches of a reading and exports as CoNLL-U
- After: 4.3
- Size: M

### Stage 5 — Language, script and direction (slice 9)

#### Step 5.1 — One language resolver: the cascade walks the parent segments; unknown stops its own fact (#4938, #5517, #8185)
- Behaviours: `source.lang.cascade`, `source.lang.cascade-walks-the-parent-segments`, `source.lang.unknown-stops-its-own-fact`, `proto.value.one-resolver-with-language`
- Tests: fichero-server/tests/unit/llm/test_language_cascade_levels.py, test_unknown_stops_its_own_fact_8185.py (to write), tests/unit/models/test_project_declared_scripts.py
- Lines in: `languages-scripts-signs.md`, `attributes-and-prototypes.md`
- Size: S

#### Step 5.1b — One language-and-script chooser, one route, a person's value beats detection (#8401, #8352, #8392)
- Behaviours: `source.lang.one-chooser-everywhere`, `source.lang.one-route-resolves-and-puts`, `source.lang.a-persons-value-beats-detection`
- Tests: test_source_settings_put_inherits_8401.py (to write), test_a_persons_value_beats_detection_8401.py (to write), LanguageScriptChooserUsageTests.swift (to write), LanguageScriptChooserTests.swift (to write)
- Lines in: `languages-scripts-signs.md`
- Size: M

#### Step 5.1c — Every source-model field is exposed on every surface (#8401)
- Behaviours: `source.lang.every-source-field-is-exposed`
- Tests: fichero-server/tests/unit/scripts/test_source_model_exposure_8401.py
- Lines in: `languages-scripts-signs.md`
- Size: S

#### Step 5.2 — Direction: per segment, top-to-bottom, above the line, logical order stored (#5087, #5173, #5006)
- Behaviours: `source.dir.per-segment`, `source.dir.ttb-lr`, `source.dir.above-the-line`, `source.dir.logical-order-stored`
- Tests: tests/unit/llm/test_direction_cascade.py, tests/unit/api/test_many_languages_per_page.py, fichero-server/tests/unit/api/test_a_line_without_letters_takes_its_pages_direction.py, fichero-server/tests/unit/llm/test_direction_ttb_lr_5173.py, tests/unit/formats/test_pagexml_read.py
- Lines in: `languages-scripts-signs.md`
- Files: `fichero-server/src/fichero_server/llm/language_policy.py`, `segment_direction.py` (new, in the same folder as segments.py), `fichero-server/tests/unit/api/test_a_line_without_letters_takes_its_pages_direction.py`
- Done when: Inspector, Reader and composer report the same direction for a line under an rtl region (#8626; the ancestors are passed by one helper in segment_direction.py, segment_readings.py at its size cap gains no line); the stale assertion at test_a_line_without_letters_takes_its_pages_direction.py:140 expects the folder-naming basis (`recorded on the folder "..."`) as pinned by #8352, value and level assertions unchanged (#8633; a spec-cited test correction, not a weakening)
- Depends on: 5.1
- Size: S

#### Step 5.3 — Composing a line: order follows the resolved direction, words compose the line, separators kept (#5433, #8185)
- Behaviours: `source.dir.order-follows-the-resolved-direction`, `source.reading.line-from-its-words`, `source.reading.composed-keeps-the-separators`
- Tests: test_order_follows_the_resolved_direction_8185.py (to write), fichero-server/tests/unit/formats/test_a_line_reads_from_its_words.py, test_composed_keeps_the_separators_8185.py (to write), test_composition_uses_the_script_separator_8625.py (to write, in fichero-server/tests/unit/formats/)
- Lines in: `languages-scripts-signs.md`, `formats-and-training.md`
- Files: `line_composition.py` (new, in the same folder as segments.py)
- Done when: a line composed from its words uses the script's separator, so a CJK or Thai line composes with no spaces (#8625); the composition code lives in line_composition.py and segment_readings.py (at its size cap, 2373 lines) gains no line; test_composition_uses_the_script_separator_8625.py (to write, fichero-server/tests/unit/formats/) is green
- Depends on: 5.2
- Size: S

#### Step 5.4 — Languages kept on import: the registries (#4938)
- Behaviours: `source.lang.registries`
- Tests: tests/unit/llm/test_language_cascade_levels.py
- Lines in: `languages-scripts-signs.md`
- Size: S

#### Step 5.5 — Declared signs and sign lists (#4939)
- Behaviours: `source.sign.declared`, `source.sign.list-authority`, `source.sign.project-list`
- Tests: fichero-server/tests/unit/api/test_declared_signs.py
- Lines in: `languages-scripts-signs.md`
- Size: S

#### Step 5.6 — The project's language first; mojibake repair (#5708, #3077)
- Behaviours: `source.lang.project-language-first`, `storage.mojibake-surface-only`
- Tests: fichero-server/tests/unit/workflows/test_names_read_in_the_projects_language_5708.py
- Lines in: `languages-scripts-signs.md`, `build-notes-identity-and-storage.md`
- Size: S

#### Step 5.7 — The font of each script, resolved from the source, the recipe and the project (#5210)
- Behaviours: `source.fonts.per-script`, `source.fonts.chosen-at-three-levels`, `source.fonts.every-script-of-the-project`
- Tests: test_font_resolves_source_recipe_project.py (to write), fichero-server/tests/unit/recipes/test_transcription_font_from_script_and_period.py
- Lines in: `languages-scripts-signs.md` ("Fonts": the engine half; owner 2026-12-13)
- Size: M

#### Step 5.8 — The font set in Set Up, in the recipe and in the Inspector; no pane chooses one; every surface draws it (#5210)
- Behaviours: `source.fonts.set-in-set-up-recipe-and-inspector`, `source.fonts.pane-keeps-size-only`, `source.fonts.drawn-the-same-everywhere`
- Tests: FontChoiceSurfacesTests, ReadingFontEverywhereTests (fichero/Tests/Unit/general/Models/, to write); fichero/Tests/Unit/general/Views/Shell/PaneMenuOrderTests.swift, fichero/Tests/Unit/general/Models/TranscriptionFontWiringShapeTests.swift (changed)
- Lines in: `languages-scripts-signs.md` ("Fonts": the app half, after Step 5.7's resolver)
- Size: M

#### Step 5.9 — Every unit answers language, script, direction and characters (#8321, #8335)
- Behaviours: `source.unit.four-answers-and-words`
- Tests: test_segments_carry_the_four_answers_8321.py (to write)
- Lines in: `languages-scripts-signs.md` ("Every unit answers four questions": `source.unit.*`)
- Size: M

#### Step 5.10 — Every reading pass ties to one line set (#8389)
- Behaviours: `source.reading.every-pass-on-one-line-set`, `source.reading.page-level-text-aligned-to-lines`, `source.reading.derived-pass-links-to-source-lines`, `source.reading.line-set-edit-realigns`
- Tests: test_every_pass_on_one_line_set_8389.py (to write)
- Lines in: `source-model.md`
- Size: M

### Stage 6 — Formats (slice 11)

#### Step 6.1 — The format harness on the one stream; the test corpus and the survey's uncovered libraries (#4943, #5248, #4498)
- Behaviours: `source.format.reuses-the-one-stream`, `source.format.corpus-fills-the-missing-shapes`, `survey.box-libraries-commentary`
- Tests: test_formats_reuse_the_one_stream_4943.py (to write)
- Lines in: `formats-and-training.md`, `source-survey.md`
- Size: S

#### Step 6.2 — ALTO in and round trip; malformed geometry refused (#4944, #8185)
- Behaviours: `source.format.alto-in`, `source.format.round-trip-alto`, `source.format.alto-refuses-malformed-geometry`
- Tests: tests/unit/formats/test_alto.py, test_alto_malformed_geometry_8185.py (to write, in fichero-server/tests/unit/formats/)
- Lines in: `formats-and-training.md`
- Files: `fichero-server/src/fichero_server/formats/alto.py`
- Done when: a zero-width page, an odd POINTS list and NaN are each reported with a reason per element and the rest of the file imports (#8627, #8185)
- Depends on: 6.1
- Size: S

#### Step 6.3 — Every construct classified; the unrecognised kept (#8185)
- Behaviours: `source.format.keeps-unrecognised`, `source.format.every-construct-is-classified`
- Tests: test_every_construct_is_classified_8185.py (to write), test_escriptorium.py, test_hocr_and_yolo.py, test_import_into_library.py
- Lines in: `formats-and-training.md`
- Depends on: 6.1
- Size: S

#### Step 6.4 — TEI and MEI round trip (#4945)
- Behaviours: `source.format.round-trip-tei`
- Tests: test_round_trip_tei_4945.py (to write)
- Lines in: `formats-and-training.md`
- Depends on: 6.1
- Size: S

#### Step 6.5 — A folder of pages with their PAGE or ALTO files (#5132)
- Behaviours: `source.format.package-folder`
- Tests: fichero-server/tests/unit/importers/test_pairing_ignores_case.py, fichero-server/tests/unit/importers/test_loose_files_dropped_together_pair.py, fichero-server/tests/unit/importers/test_folder_of_images_and_layout.py
- Lines in: `formats-and-training.md`
- Depends on: 6.2
- Size: S

#### Step 6.6 — Columnar formats round trip (#4946)
- Behaviours: `source.format.round-trip-columnar`
- Tests: test_round_trip_columnar_4946.py (to write)
- Lines in: `formats-and-training.md`
- Depends on: 6.1
- Size: S

#### Step 6.7 — W3C annotations in (#4946)
- Behaviours: `source.format.w3c-in`
- Tests: test_w3c_in_4946.py (to write)
- Lines in: `formats-and-training.md`
- Depends on: 6.1
- Size: S

#### Step 6.8 — Geographic formats and IIIF georeferencing in (#5125, #5126)
- Behaviours: `source.format.geo-in`, `source.geo.iiif-georef-in`
- Tests: fichero-server/tests/unit/formats/test_iiif_georef.py, fichero-server/tests/unit/api/test_a_georeferencing_file_imports_as_a_pass.py
- Lines in: `formats-and-training.md`, `maps-and-georeference.md`
- Depends on: 6.1
- Size: S

#### Step 6.9 — Export Page As offers every choice (#5162)
- Behaviours: `source.format.export-page-as-offers-every-choice`
- Tests: test_export_page_as_offers_every_choice_5162.py (to write)
- Lines in: `formats-and-training.md`
- Depends on: 6.2, 6.4, 6.6
- Size: S

### Stage 7 — The segment editor (slices 12, 13 and 13b)

#### Step 7.1 — The speed trial (a hard gate), the app's one store of segments, redo (#4940, #5142, #4954, #4957, #8185)
- Behaviours: `source.editor.smooth-when-dense`, `source.editor.overlay-moves-with-the-image`, `source.app.overlays-draw-from-the-seam`, `source.editor.redo-works`, `source.store.read-through-one-resolver`
- Tests: fichero/Tests/Unit/general/Views/Preview/DocumentBoxMappingTests.swift, fichero-server/tests/unit/api/test_segment_undo_refuses_after_others_edit.py, fichero-server/tests/unit/api/test_segment_redo_of_delete_translate_simplify.py, test_one_resolver_every_consumer_8185.py (to write)
- Lines in: `segment-editor.md`, `source-model.md` (the app's fallback removal and the cross-surface acceptance; `source.editor.highlight-on-its-box` moved to Step 7.5 to keep five)
- Size: M

#### Step 7.2 — The editor in the Source view: one overlay, selection and handles, what is drawn at rest (#4941, #5215, #5207, #5236, #5288)
- Behaviours: `source.editor.library-lists-segments`, `source.editor.selection-like-preview`, `source.editor.thin-by-default`, `source.editor.multi-selection-moves-together`, `layers.boxes.visible-with-order-numbers`
- Tests: fichero-server/tests/unit/api/test_scoped_segment_listing.py, test_scoped_segment_listing.py
- Lines in: `segment-editor.md`, `ui/layers-on-the-source.md`
- Size: M

#### Step 7.3 — Editor verbs: group and ungroup, rotate, a region's colour, a segment's name, paint (#5159, #6494, #5200, #6512, #6513)
- Behaviours: `source.editor.join-group`, `source.editor.rotate-a-segment-as-one-action`, `source.editor.regions-in-colours`, `source.metadata.a-segment-has-a-name`, `source.editor.paint-fits-a-shape`
- Tests: test_segment_name.py, test_paint_fits_a_shape.py, PaintToolTests.swift
- Lines in: `segment-editor.md`, `segment-editor-crud.md`, `segment-metadata.md`
- Size: M

#### Step 7.4 — The Segments pane, named reading orders, the Compare view (#4942, #5160, #5900)
- Behaviours: `source.segments-pane.exists`, `source.editor.orders.a-secondary-order-can-be-deleted`, `source.compare.pick`, `source.segments-pane.selection-shared`, `source.compare.segments-mode`
- Tests: fichero/Tests/Unit/general/Models/SegmentsPaneTests.swift, fichero/Tests/Unit/general/Views/SegmentsPaneHostingTests.swift, test_reading_orders.py, ReadingOrderStoreTests.swift
- Lines in: `segment-editor.md`, `segment-editor-crud.md`
- Size: M

#### Step 7.5 — What the Preview shows: the PDF page, one selection at every level, the path, kind icons, the highlight on its box (#6520, #6516, #6510, #6519, #5020)
- Behaviours: `source.display.bounding-box-switch-works-on-a-pdf-page`, `source.select.one-selection-at-every-level`, `source.display.preview-path-ends-with-the-artefact`, `source.editor.kind-has-its-own-icon`, `source.editor.highlight-on-its-box`
- Tests: fichero/Tests/Unit/general/Models/RegionSelectionPerPaneTests.swift, fichero/Tests/Unit/general/Models/BoxKeyIdentityTests.swift, fichero/Tests/Unit/general/Models/SegmentKindSymbolTests.swift, SegmentKindIconTests.swift
- Lines in: `segments-bar-and-display.md`, `segment-editor-crud.md`, `segment-editor.md`
- Size: M

#### Step 7.6 — The Segments bar: every verb shown, the pair, the shortcuts, regions on another rendition (#6511, #6522, #6514, #6523, #6509)
- Behaviours: `source.bar.every-verb-shown-grey-when-it-cannot-apply`, `source.display.the-pair-reads-alike`, `source.bar.new-buttons-and-switches-have-unique-shortcuts`, `source.display.withdrawn-readings-are-shown-on-request`, `prep.preview-draws-segments-on-the-selected-rendition`
- Tests: fichero/Tests/Unit/general/Models/PreviewWorkModeToolsTests.swift, fichero/Tests/Unit/general/Models/ReadingTreeTests.swift, SegmentPartOfTextMenuTests.swift, PreviewBoxesOnRenditionTests.swift
- Lines in: `segments-bar-and-display.md`, `image-preparation.md`
- Size: M

#### Step 7.7 — Editing a page by its text (slice 13b): retired and estimated words, every direction (#5001, #5154, #5190, #5212, #5147)
- Behaviours: `reader.edit.content-is-editable-by-line`, `segment-editor.char-positions-on-the-reading-model`, `reader.edit.an-unchanged-word-keeps-its-box`, `reader.edit.an-added-word-is-estimated`, `source.textedit.every-direction`
- Tests: fichero-server/tests/unit/api/test_reader_directions.py, fichero-server/tests/unit/api/test_a_line_without_letters_takes_its_pages_direction.py, fichero-server/tests/unit/api/test_vertical_pages_read_top_to_bottom.py
- Lines in: `editable-reader.md`, `ui/segment-editor.md`, `segment-editor.md`
- Size: M

#### Step 7.8 — The line editor on the Segments strip and on the image; the bundled fonts on every surface (#5209, #5211, #5210)
- Behaviours: `source.lineeditor.one-path`, `source.lineeditor.on-the-image`, `source.fonts.bundled`, `source.lineeditor.strip` (where a font is chosen and how it cascades is Steps 5.3 and 5.4)
- Tests: to write (these lines name no test file yet)
- Lines in: `line-editor.md`, `languages-scripts-signs.md`
- Size: M

### Stage 8 — Maps and recordings (slice 15)

#### Step 8.1 — Recordings and control points; any CRS to WGS 84; Mapwarper exchange; gazetteer authorities (#4933, #5124, #5122, #5123)
- Behaviours: `source.geo.gcp-is-a-segment`, `source.geo.crs-stored-as-wgs84`, `source.geo.iiif-georef-out`, `source.geo.names-a-place`, `source.geo.gcp-corrected-alone`
- Tests: fichero-server/tests/unit/api/test_a_control_point_has_a_place_on_the_earth.py, fichero-server/tests/unit/api/test_a_georeferencing_file_imports_as_a_pass.py, fichero-server/tests/unit/formats/test_iiif_georef.py, fichero-server/tests/unit/api/test_a_georeference_exports_from_the_library.py
- Lines in: `maps-and-georeference.md`, `segments-and-geometry.md`
- Size: M

#### Step 8.2 — The map view, places over time, georeferencing in the app (#5120, #5127, #5169, #1755)
- Behaviours: `source.geo.names-over-time`, `source.geo.gazetteer-candidates`, `source.geo.overlay-drawn-over-the-contemporary-map`, `source.geo.geometry-over-time`, `source.geo.map-view-georeference-overlay`
- Tests: fichero-server/tests/unit/api/test_places_over_time.py, fichero-server/tests/unit/security/test_external_authority_reconciliation.py, fichero-server/tests/unit/api/test_gazetteer_candidates.py, MapOverlayTests.swift
- Lines in: `maps-and-georeference.md`
- Size: M

### Stage 9 — Rights and access

#### Step 9.1 — Rights, consent and access beside the permissions that exist; every id in a request is checked (#4953, #4958, #5182)
- Behaviours: `source.rights.one-check`, `source.rights.every-id-in-a-request-is-checked`, `source.rights.claims-with-only-denied-evidence-are-hidden`, `source.rights.record`, `source.rights.who-acts`
- Tests: fichero-server/tests/unit/security/test_rights_enforcement.py, fichero-server/tests/unit/security/test_holds_close_6320.py, fichero-server/tests/unit/api/test_rights_records.py
- Lines in: `rights-and-access.md`
- Size: M

### Stage 10 — Models, chains and projects

#### Step 10.1 — Models and training in the engine: training's gaps, a whole download, who can find lines, a reader on another server, Set Up read back whole (#5692, #5857, #5838, #5830, #5885)
- Behaviours: `source.train.cost-before-training`, `source.model.partial-download-is-not-installed`, `source.find.step-names-who-can-do-it`, `source.onboard.reader-machine`, `source.project.setup-reads-back-whole`
- Tests: fichero-server/tests/unit/llm/test_partial_download_is_not_installed_5857.py, fichero-server/tests/unit/recipes/test_start_offers_a_partial_reader_5857.py, fichero-server/tests/unit/recipes/test_saved_recipe_decodes_as_the_app_does_2026_10_19.py, fichero/fichero-api-client/Tests/FicheroAPIClientTests/DecodeErrorWordsTests.swift
- Lines in: `models-chains-and-projects.md`
- Size: M

#### Step 10.2 — Each region read by the reader that fits it; the readers a person chose (#5802, #5829, #6121)
- Behaviours: `source.onboard.stages.mixed-writing-per-region`, `source.onboard.stages.layout-forms`, `source.recipe.ready-names-each-reader`, `source.onboard.stages.step-names-its-model`, `source.onboard.auto.reader-per-material`
- Tests: fichero-server/tests/unit/recipes/test_layout_forms_mixed_writing_model_links_5802.py, fichero/Tests/Unit/general/Models/IntoWhatRunsTests.swift, fichero-server/tests/unit/recipes/test_reader_per_material_to_spec.py, fichero-server/tests/unit/recipes/test_a_chosen_reader_replaces_the_reader_set_6121.py
- Lines in: `models-chains-and-projects.md`
- Size: M

#### Step 10.3 — Set Up's compares and tries work and show their progress (#5727, #5837, #5855, #5856, #5808)
- Behaviours: `source.try.compare-in-setup-works`, `source.onboard.stages.try-waiting-says-why`, `source.onboard.stages.try-progress-in-place`, `source.onboard.stages.compare-results-per-model`, `source.find.one-candidate-source`
- Tests: fichero-server/tests/unit/recipes/test_compare_in_setup_works_5727.py, fichero-server/tests/unit/recipes/test_try_progress_in_place_5855.py, fichero/Tests/Unit/general/Models/StageTryProgressTests.swift, fichero-server/tests/unit/recipes/test_step_choices_on_the_plan.py
- Lines in: `models-chains-and-projects.md`
- Size: M

#### Step 10.4 — Set Up's questions and Your Material (#5805, #5813, #5834, #5836, #5887)
- Behaviours: `source.onboard.stages.kinds-are-open-ended`, `source.onboard.your-material-waits`, `source.onboard.list-sources-shown`, `source.onboard.material.which-hand`, `source.onboard.stages.shapes-overlap-needs-shapes`
- Tests: fichero-server/tests/unit/recipes/test_open_ended_stage_questions_5805.py, fichero-server/tests/unit/recipes/test_no_material_refused_5813.py, fichero-server/tests/unit/recipes/test_hands_are_hands_5836.py, fichero-server/tests/unit/recipes/test_setup_samples_5668.py
- Lines in: `models-chains-and-projects.md`
- Size: M

#### Step 10.5 — First launch, the Ready page and the estimate (#5828, #5801, #5840, #5886, #6260)
- Behaviours: `source.onboard.first-launch-three-screens`, `source.onboard.ready-speaks-plainly`, `source.onboard.ready.grouped-sections`, `source.onboard.setup-sheet-has-the-projects-services`, `source.onboard.estimate-rows-are-per-step`
- Tests: fichero-server/tests/unit/recipes/test_ready_speaks_plainly_5801.py, fichero/Tests/Unit/general/Views/Onboarding/FirstRunStepSelectionTests.swift, fichero/Tests/Unit/general/Views/Onboarding/SetUpSheetEnvironmentTests.swift
- Lines in: `models-chains-and-projects.md`
- Size: M

#### Step 10.6 — Credits and training offered in Models, model rows, the filmstrip through a pinch (#5803, #5804, #5812, #6095)
- Behaviours: `source.onboard.credits.link-source-and-licence`, `source.recipe.train-offered-once-ready`, `source.find.model-row-words`, `source.items.icon-filmstrip-holds-through-a-pinch`, `source.onboard.examples.one-document`
- Tests: fichero-server/tests/unit/recipes/test_credits_and_examples_5803.py, fichero/Tests/Unit/general/Models/StageShowcaseTests.swift, fichero-server/tests/unit/recipes/test_model_row_words_5812.py, fichero/Tests/Unit/general/Models/ModelRowWordsTests.swift
- Lines in: `models-chains-and-projects.md`
- Size: M

### Stage 11 — The catalogue

#### Step 11.1 — Catalogue entries: concise, in their own language, priced before reading (#5968, #6169, #6277, #6275)
- Behaviours: `catalogue.model-entry-is-concise`, `catalogue.folder-description-fields`, `catalogue.description-marker-is-in-its-own-language`, `source.recipe.catalogue-follows-new-material`, `catalogue.no-ai-analysis`
- Tests: fichero-server/tests/unit/llm/test_catalogue_lint_5968.py, tests/unit/recipes/test_catalogue_stage_6087.py, tests/unit/recipes/test_catalogue_counts_its_folders_when_it_starts_6275.py, tests/unit/recipes/test_folder_description_marker_language.py
- Lines in: `cataloguing.md`
- Size: M

#### Step 11.2 — Catalogue export in the archive's own template (#6282, #6267, #6270)
- Behaviours: `catalogue.export.access-points-typed-by-the-graph`, `catalogue.fields-parse-risk`, `catalogue.table.date-edit-keeps-the-group`, `catalogue.export.new-optional-fields`, `catalogue.export.app-doors`
- Tests: test_catalogue_access_points_typed.py (to write), test_catalogue_date_edit_group.py (to write), test_catalogue_stage_optional_fields.py (to write), CatalogueExportCommandTests.swift (to write)
- Lines in: `catalogue-export.md`, `cataloguing.md`, `ui/catalogue-table.md`
- Size: M

### Stage 12 — Undeciphered scripts

#### Step 12.1 — Marks and rival identifications, versioned sign lists, sign parts (#5329, #5330, #5331)
- Behaviours: `decipher.mark.before-sign`, `decipher.list.several`, `decipher.parts.distribution-test`, `decipher.ident.is-a-judgement`, `decipher.list.versioned`
- Tests: to write (these lines name no test file yet)
- Lines in: `undeciphered-scripts.md`
- Size: M

#### Step 12.2 — Models that propose, sign-sequence analysis, known values and hypotheses (#5332, #5333, #5334)
- Behaviours: `decipher.model.detect`, `decipher.seq.counts`, `decipher.known.values`, `decipher.model.classify`, `decipher.seq.ngrams`
- Tests: to write (these lines name no test file yet)
- Lines in: `undeciphered-scripts.md`
- Size: M

#### Step 12.3 — Seeing and correcting signs, a citable package, vector glyphs and 3D sources (#5339, #5335, #5366)
- Behaviours: `decipher.see.correct-in-any-view`, `decipher.share.package`, `decipher.source.3d-and-rti`, `decipher.see.instance-sheet`, `decipher.share.publish`
- Tests: to write (these lines name no test file yet)
- Lines in: `undeciphered-scripts.md`
- Size: M

### Stage 13 — Defects found by the macro review of 2026-12-25 and the manager's log review of 2026-12-27 (wave 13)

Each step cites behaviour ids that already exist; none adds a behaviour. The defects that lose data went to Stage 0 (Steps 0.5, 0.6); the ones that share a behaviour with an open step went into that step (#8625 into 5.3, #8626 and the direction test of #8633 into 5.2, #8627 into 6.2, the packed-words half of #8631 into 0.3, the name span of #8633 into 1.10). What no step owned is here. Steps 13.1, 13.2 and 13.4 touch different files and run together; 13.3 follows Step 0.5 (both change split_carry.py).

#### Step 13.1 — PAGE export: a reading order's name is exported as a caption, not an id (#8630)
- Behaviours: `source.format.round-trip-pagexml`, `source.format.pagexml-out`
- Tests: test_pagexml_reading_order_name_8630.py (to write, in fichero-server/tests/unit/formats/)
- Lines in: `formats-and-training.md`
- Files: `fichero-server/src/fichero_server/formats/pagexml.py`
- Done when: a reading order named with spaces exports (no 422) and re-imports with its name; `pagexml-out` goes back to [OK]
- Size: S

#### Step 13.2 — Speed: a segment query is scoped to its document or pass (#8631, second half)
- Behaviours: `source.words.packed-per-line`
- Tests: test_segment_reads_are_batched_8631.py (to write, in fichero-server/tests/unit/api/)
- Lines in: `segments-and-geometry.md`
- Files: `fichero-server/src/fichero_server/api/routes/document/word_readings.py`
- Done when: a parent_segment_id query touches only its own document's lines, and a query-count test stays flat as the library grows
- After: 0.3
- Depends on: 0.3
- Size: S

#### Step 13.3 — Speed: resolve-many, page export and split carry read once, not per segment (#8632)
- Behaviours: `source.store.authoritative-record`
- Tests: test_resolve_many_reads_once_8632.py (to write, in fichero-server/tests/unit/api/)
- Lines in: `source-model.md`
- Files: `fichero-server/src/fichero_server/api/routes/document/source_settings.py`, `fichero-server/src/fichero_server/export_service.py`, `fichero-server/src/fichero_server/split_carry.py`
- Done when: query-count tests stay flat as the pass or the library grows: resolve-many does not walk the whole pass per segment, page export does not read every entity in the library per page, split carry batches its reads
- After: 0.5
- Depends on: 0.5
- Size: M

#### Step 13.4 — Document view page: GET /view/document/{id} no longer returns 500 (#8642)
- Behaviours: `source.extract.views-read-the-record` (the nearest view behaviour; none says the document view answers for a page with several renditions, so this is a defect fix and adds none)
- Tests: test_document_view_page_8642.py (to write, in fichero-server/tests/unit/api/)
- Lines in: `source-model.md`
- Files: `fichero-server/src/fichero_server/api/routes/system/views.py`
- Done when: fetching /view/document/{id} for a page of an imported PDF returns 200; the unpack error is found and covered; more than one row for the id is logged with the id and the count, never a 500
- Size: S

### Stage 14 — Born-digital PDFs: words tied to their boxes (#9386)

The importer half is `importer/importer.md` Steps 12.1 and 12.2; the Reader half is in `ui/reader-view.md`.

- `source.words.a-statement-cites-its-word-span` — **[GAP]** (#9386; owner 2026-12-31; Fichero Server) a claim, citation,
  note or knowledge-graph statement made from a born-digital PDF cites the word span it rests on (the page and the word
  boxes of `importer.pdf.text-layer-as-words-with-boxes`), so the statement can be checked against the page; an edit that
  keeps the word keeps its boxes (`source/editable-reader.md`). Acceptance: a statement's span resolves to its words and
  their boxes, and a span whose words were removed is reported, not dropped.

#### Step 14.1 — Statements cite a word span; the Reader shows an article as flowing text (#9386)
- Behaviours: `source.words.a-statement-cites-its-word-span`, `reader.content.flowing-text-in-reading-order`, `reader.content.selection-and-page-agree`
- Tests: test_word_span_citation.py (to write, in fichero-server/tests/unit/api/), ReaderFlowingTextTests (to write)
- Lines in: `source-model.md`, `../ui/reader-view.md`
- Files: the engine's source model reads and the Reader's content view.
- Done when: test_word_span_citation.py and ReaderFlowingTextTests pass.
- Size: M

### Stage 15 — Runs, readings and their names (#9543)

The behaviours are in `readings-and-runs.md`. Steps 15.1 to 15.3 are app work on fields the app already holds; the rest
wait on the engine step named in `After:`.

#### Step 15.1 — Dates and times, never relative, in the readings, artifacts and history views (#9545)
- Behaviours: `runs.name.dates-are-absolute`
- Tests: RunNameDateTests (to write)
- Lines in: `readings-and-runs.md`
- Files: fichero/fichero/Views/Inspector/Artifacts/ArtifactListView.swift, fichero/fichero/Views/Inspector/Source/Sections/InspectorTextSection.swift, fichero/fichero/Views/Reader/Page/Lines/ReaderLineVersions.swift, fichero/fichero/Views/Inspector/Source/Info/DocumentInspectorInfoTab+Workflow.swift, fichero/fichero/Views/Reader/Page/Lenses/ReadingPaneView+ArtifactLens.swift
- Done when: RunNameDateTests passes (today, this year, last year; each view's row builder returns the formatter's text).
- Size: S

#### Step 15.2 — One name builder in the app, no raw ids, one wording for the working reading (#9546)
- Behaviours: `runs.name.one-renderer-in-the-app`, `runs.name.no-raw-ids`, `runs.working.one-wording`, `runs.list.history-names-and-order`, `runs.list.line-reading-names-its-run`
- Tests: RunNameTests (to write)
- Lines in: `readings-and-runs.md`
- Files: fichero/fichero/Models/Segments/PassChoice.swift, fichero/fichero/Models/ReadingOrderChoice+Passes.swift, fichero/fichero/Models/InspectorMaking.swift, fichero/fichero/Models/ShownReadingLabel.swift, fichero/fichero/Models/InspectorText.swift, fichero/fichero/Views/Shell/Toolbar/WorkflowBarPolicy+ScopeMenu.swift, fichero/fichero/Views/Inspector/Source/Sections/InspectorMakingSection.swift
- After: Step 15.1
- Done when: RunNameTests passes (one name per reading across the row models; no raw kind, tool id or pass name; equal working words; History's order).
- Size: M

#### Step 15.3 — The Segments list and the editor say which reading and order they edit (#9547)
- Behaviours: `runs.orders.editor-says-what-it-edits`, `runs.orders.named-by-their-reading`
- Tests: SegmentsHeadReadingTests (to write)
- Lines in: `readings-and-runs.md`, `../ui/segment-editor.md`
- Files: fichero/fichero/Views/Segments/SegmentsPaneView.swift, fichero/fichero/Models/ReadingOrderChoice.swift, fichero/fichero/Views/Components/ReadingOrder/ReadingOrderMenu.swift
- After: Step 15.2
- Done when: SegmentsHeadReadingTests passes (the head's name and working mark; two same-day orders titled apart; the notice).
- Size: S

#### Step 15.4 — An import is one run, and one reader in the compare answers (#9548)
- Behaviours: `runs.model.import-is-one-run`, `runs.compare.reader-is-a-run`
- Tests: test_import_is_one_run.py (to write, in fichero-server/tests/unit/api/)
- Lines in: `readings-and-runs.md`
- Files: fichero-server/src/fichero_server/api/routes/document/format_import.py, fichero-server/src/fichero_server/api/routes/document/compare_readings.py, fichero-server/src/fichero_server/maintenance/converted_readings.py
- Done when: test_import_is_one_run.py passes (35 lines, one reader; old import readings, one reader after open).
- Size: M

#### Step 15.5 — Other Readings lists runs by name and keeps ticks by id (#9549)
- Behaviours: `runs.compare.other-readings-by-id`
- Tests: OtherReadingsByIdTests (to write)
- Lines in: `readings-and-runs.md`
- Files: fichero/fichero/Views/Segments/SegmentsOtherReadingsMenu.swift
- After: Step 15.4
- Done when: OtherReadingsByIdTests passes.
- Size: S

#### Step 15.6 — The engine's one name on every pass and artifact (#9550)
- Behaviours: `runs.name.one-rule`, `runs.name.engine-gives-the-parts`, `runs.name.same-names-told-apart`, `runs.name.cli-and-mcp-say-the-same`
- Tests: test_run_names.py (to write, in fichero-server/tests/unit/api/)
- Lines in: `readings-and-runs.md`
- Files: fichero-server/src/fichero_server/models/segments.py, fichero-server/src/fichero_server/api/routes/document/segments.py, fichero-server/src/fichero_server/api/routes/document/artifacts.py, the generated contract and clients
- After: #9539, #9482
- Done when: test_run_names.py passes, and the contract test shows equal titles through the API, the command line and the MCP.
- Size: M

#### Step 15.7 — Line readings, orders and compare readers carry the same name (#9551)
- Behaviours: `runs.name.readings-and-orders-carry-it`
- Tests: test_run_names_on_readings_and_orders.py (to write, in fichero-server/tests/unit/api/)
- Lines in: `readings-and-runs.md`
- Files: fichero-server/src/fichero_server/api/routes/document/segment_readings.py, fichero-server/src/fichero_server/api/routes/document/reading_orders.py, fichero-server/src/fichero_server/api/routes/document/compare_readings.py
- After: Step 15.6, Step 15.4
- Done when: test_run_names_on_readings_and_orders.py passes (one run's title equal through four routes).
- Size: M

#### Step 15.8 — Every run is recorded and has its own name (#9552, first half)
- Behaviours: `runs.model.a-run-makes-everything`, `runs.model.run-has-a-name`
- Tests: test_run_records_and_names.py (to write, in fichero-server/tests/unit/api/)
- Lines in: `readings-and-runs.md`
- Files: the engine's run model, fichero-server/src/fichero_server/api/routes/document/format_import.py, the audited rename action, the generated contract and clients
- After: Step 15.6
- Done when: test_run_records_and_names.py passes (a recipe run, an import and a hand edit give three runs; rename and undo).
- Size: M

#### Step 15.9 — A page's runs come as one tree (#9552, second half)
- Behaviours: `runs.model.page-tree-answer`
- Tests: test_page_run_tree.py (to write, in fichero-server/tests/unit/api/)
- Lines in: `readings-and-runs.md`
- Files: a new page run-tree route beside fichero-server/src/fichero_server/api/routes/document/artifacts.py, the command line and MCP commands, the generated contract and clients
- After: Step 15.8
- Done when: test_page_run_tree.py passes (three runs and their children; one request, timed, for 20 runs).
- Size: M

#### Step 15.10 — One readings menu in the Reader, the Source pane and Showing (#9553)
- Behaviours: `runs.list.one-readings-menu`, `runs.list.same-order-everywhere`
- Tests: ReadingsMenuTests (to write)
- Lines in: `readings-and-runs.md`, `../ui/reader-view.md`
- Files: fichero/fichero/Views/Components/Menus/PassPickerMenu.swift, fichero/fichero/Views/Reader/Page/Lenses/ReaderArtifactMenu.swift, fichero/fichero/Models/Segments/PassChoice.swift
- After: Step 15.6, Step 15.9, Step 15.2
- Done when: ReadingsMenuTests passes, and a click-around test picks a reading in the Reader's head and the Source pane shows it.
- Size: M

#### Step 15.11 — The Artifacts tab as a tree by run (#9554)
- Behaviours: `runs.list.artifacts-by-run`
- Tests: ArtifactsByRunTests (to write)
- Lines in: `readings-and-runs.md`, `build-notes-inspector.md`
- Files: fichero/fichero/Views/Inspector/Artifacts/ArtifactListView.swift, fichero/fichero/Views/Inspector/Artifacts/ArtifactRunGrouping.swift, fichero/fichero/Views/Inspector/Artifacts/ArtifactKindGroup.swift
- After: Step 15.9, Step 15.1
- Done when: ArtifactsByRunTests passes, and a click-around test finds an import's row in the tab.
- Size: M

#### Step 15.12 — Every reading's rank and reason, and who chose the working one (#9555)
- Behaviours: `runs.working.rank-and-reason-for-each`, `runs.working.who-chose`, `runs.working.named-and-why`, `runs.working.not-on-the-image`, `runs.working.import-does-not-take-over`
- Tests: test_pass_rank_reasons.py (to write, in fichero-server/tests/unit/api/)
- Lines in: `readings-and-runs.md`
- Files: fichero-server/src/fichero_server/models/readings.py, fichero-server/src/fichero_server/api/routes/document/segments.py
- After: Step 15.6
- Done when: test_pass_rank_reasons.py passes; the app half is #9534, the choice by an agent #9542, the import #9535.
- Size: M

#### Step 15.13 — Compare any two readings, also across passes: pairing the lines (#9556, first half)
- Behaviours: `runs.compare.any-two-across-readings`
- Tests: test_compare_across_readings.py (to write, in fichero-server/tests/unit/api/)
- Lines in: `readings-and-runs.md`
- Files: fichero-server/src/fichero_server/api/routes/document/compare_readings.py
- After: Step 15.7
- Done when: test_compare_across_readings.py passes (shared boxes, overlapping boxes, text alignment; one unpaired line; timed on 60 lines).
- Size: M

#### Step 15.14 — Compare: agreed, differing and unpaired, with the differing words (#9556, second half)
- Behaviours: `runs.compare.agreed-and-differing`, `runs.words.compare-is-by-line-words-by-diff`
- Tests: test_compare_differences.py (to write, in fichero-server/tests/unit/api/)
- Lines in: `readings-and-runs.md`
- Files: fichero-server/src/fichero_server/api/routes/document/compare_readings.py
- After: Step 15.13
- Done when: test_compare_differences.py passes (one changed word marked; the three counts; a word box named where the line has them).
- Size: M

#### Step 15.15 — Compare With…, from any list of readings (#9557)
- Behaviours: `runs.compare.compare-with-from-any-list`, `runs.compare.agreed-and-differing`
- Tests: CompareWithTests (to write)
- Lines in: `readings-and-runs.md`, `../ui/panes-workspaces.md`
- Files: the Compare view and its view model, fichero/fichero/Views/Components/Menus/PassPickerMenu.swift, fichero/fichero/Views/Inspector/Artifacts/ArtifactListView.swift
- After: Step 15.14, Step 15.10, Step 15.11
- Done when: CompareWithTests passes, and a click-around test opens two named columns from the Artifacts tree.
- Size: M

#### Step 15.16 — Agent-made folders and documents: the agent's name, apart behind a toggle, where the work was carried (#9599)
- Behaviours: `runs.agent-items.maker-recorded-at-creation`, `runs.agent-items.badge-with-the-agents-name`, `runs.agent-items.grouped-apart-behind-a-toggle`, `runs.agent-items.where-the-work-was-carried`
- Tests: test_agent_made_items_name_their_agent.py, test_carried_to_is_recorded.py (to write, in fichero-server/tests/unit/api/), AgentMadeItemsTests (to write)
- Lines in: `readings-and-runs.md`
- Files: the engine's document model and its create and read routes, the carry action, the app's sidebar row model and the Inspector's document section.
- Done when: the two engine tests and AgentMadeItemsTests pass, and a click-around test hides and shows Agent Work.
- Size: M

## Behaviour tests

| Behaviour | Test |
|---|---|
| `source.one-store` | fichero-server/tests/unit/api/test_segments_route.py (engine); fichero/Tests/Unit/general/Models/SegmentMappingTests.swift (app) |
| `source.builds-on-the-anchor` | fichero-server/tests/unit/api/test_readings_across_split_and_merge.py |
| `source.model.one-line-pass` | fichero-server/tests/unit/workflows/test_one_line_pass_read_many.py |
| `source.store.authoritative-record` | fichero-server/tests/unit/api/test_one_store_authoritative_record_8185.py |
| `source.store.one-resolver` | fichero-server/tests/unit/api/test_one_resolver_engine_8185.py |
| `source.store.read-through-one-resolver` | test_one_resolver_every_consumer_8185.py (to write) |

## Decisions

- 2027-01-01 owner (#9543): a page's readings are named, ordered and marked the same in every view; an import is one run; dates are dates (Stage 15, `readings-and-runs.md`).
- 2026-12-31 owner (#9386): words imported from a born-digital PDF stay tied to their boxes, and claims, citations, notes and statements cite the word span (Stage 14).
- 2026-12-01 owner: q.34 #5906: where does it go in source-model? Answer: First in source-model. (moved from the questions list, #8514)
- 2026-12-01 owner: q.40 #5078: how is a language stored and shown? Answer: Stored as a BCP 47 code, shown as a name. (moved from the questions list, #8514)
- 2026-12-01 owner (#4830): The NLP draft is off until the purge UI exists. (moved from the master plan of 2026-11-28, §0.1 (Q48), #8514)
- 2026-12-27 manager (engineering, #9045; Fable review applied): the defect issues of the macro review (#8624 to #8633) and #8642 were on the milestone with no step. The data-loss ones are Steps 0.5 (#8624) and 0.6 (#8628, #8629), wave 0, no dependency; the rest were folded into the open step that owns the behaviour (5.2, 5.3, 6.2, 0.3) or kept in Stage 13 (13.1 to 13.4) or Step 1.10. Each defect issue is a sub-issue of its step issue. Steps that add code to segments.py or segment_readings.py (both at the size-ratchet cap) put it in a helper module, net zero lines in the capped file.
- 2026-12-27 manager (#8633, engineering): the red direction test is stale, not the code. The basis wording `recorded on the folder "..."` is deliberate (`language_policy._source_owner`, #8352, pinned by test_folder_settings_are_inherited_8352.py), so Step 5.2 updates the one assertion at test_a_line_without_letters_takes_its_pages_direction.py:140 to that wording, citing #8352 and `source.lang.one-route-resolves-and-puts`; value and level assertions stay. A spec-cited test correction, not a weakening. The second red test (a spaCy name span) is Step 1.10.
- 2026-12-27 manager: tags checked against the test run (run from the main checkout's venv, because this worktree's own .venv has no pytest): the Step 5.2 test files pass (80 of 81) except the direction-basis test, so `source.dir.per-segment` stays [PARTIAL]. Lowered: `source.extract.names-as-mentions` to [PARTIAL] (test_spacys_statements_rest_on_their_lines is red) and `source.format.pagexml-out` to [PARTIAL] (#8630: export answers 422 for a reading order named with a space); each goes back to [OK] when its step lands. The tag count in the first report (16 OK, 21 PARTIAL, 14 GAP) was wrong; the file holds 12 OK, 21 PARTIAL, 13 GAP and 4 BROKEN in bold tags.
- 2026-12-27 manager (owner rulings of 12-26 apply): delete goes to the Trash; 'project' everywhere; no Dossier or Investigation renames; a merge asks which copy is kept; Remove from Recents. Synced folder: a mounted network share is the first storage backend, an S3-compatible store only when a project asks.
- 2026-12-27 manager: open milestone issues with no step. Moved to their spec's milestone: #5323 (iiif), #5156 (segment-editor), #6012 (read-any-hand). Made sub-issues of the step that owns them: #7116 (Step 0.4), #5627 (Step 10.5). Left here because their spec has no milestone yet, to be assigned by that spec's gate: #7182, #6438, #6141, #5723, #5710, #5709, #5675, #5665, #5482, #5365, #5364, #5328, #5217, #4949, #4947.

## Test matrix

The foundation's own six behaviours; the legs of every other behaviour are in its slice file's matrix.

| Behaviour | Unit | Click-around | Notes |
| --- | --- | --- | --- |
| `source.one-store` | `test_segments_route.py` (engine), `SegmentMappingTests.swift` (app) | not needed | A second store is a source-level fact, not a screen one. |
| `source.builds-on-the-anchor` | `test_readings_across_split_and_merge.py` | not needed | The anchor is an engine fact; screens only draw from it. |
| `source.model.one-line-pass` | `test_one_line_pass_read_many.py` | needed | Only a page shows that a second reader adds readings to the same lines and never a second line pass. |
| `source.store.authoritative-record` | `fichero-server/tests/unit/api/test_one_store_authoritative_record_8185.py` | not needed | Where a segment is kept is an engine fact. |
| `source.store.one-resolver` | `fichero-server/tests/unit/api/test_one_resolver_engine_8185.py` | not needed | The engine's consumers compared by segment id on a truth-eligible fixture. |
| `source.store.read-through-one-resolver` | `test_one_resolver_every_consumer_8185.py` (to write) | needed | The Source view, the Reader and the Inspector are screens; only they show the app keeps no fallback. |

## Plain-word glossary

- **Allograph** — a recognised way of writing a letter (two-storey *a*, single-storey *a*).
- **Ductus** — the order and direction of the strokes that make a letter.
- **Ketiv / qere** — in the Hebrew Bible, the word as written and the word to be read aloud.
- **Palimpsest** — a page scraped and written over; the older text often shows only under
  special light.
- **Bidirectional** — text that runs both ways in one line (Arabic with numerals).
- **BCP 47, ISO 15924, Glottolog** — the standard lists of language tags, script codes, and
  the world's languages and dialects.
- **SegmOnto** — the field's shared list of names for kinds of region and line.
- **HTR** — handwritten text recognition. **HTR-United** — a shared catalogue of training
  sets and a standard way to describe one.
- **Arrow / Parquet, "columnar"** — table-shaped data files that training tools read quickly.
- **Projection** — a cut-down copy made for one purpose, which can always be made again.
- **Quire, leaf, recto, verso** — a quire is a gathering of folded sheets sewn together; a leaf
  is one of its sheets; recto and verso are a leaf's front and back.
- **Rubric** — a heading or instruction written in red.
- **Ground truth** — pages a person has fully corrected, trusted enough to teach or to test a
  model. **Character error rate** — how many characters in a hundred a model gets wrong.
- **Model card** — the one description Fichero keeps of a model. **Licence class** — open,
  non-commercial, gated, or special terms. **Role default** — a stand-in name such as "small
  model" that a project fills in.
- **Prototype** — a pattern a thing can be made from and inherit its settings from (as in
  Tinderbox). A project profile is one.
- **Julian Day Number** — one running count of days, used to put dates from any calendar on
  one timeline. **EDTF** — a standard way to write uncertain and approximate dates.
  **PeriodO** — a shared list of named periods with their date ranges.
- **CARE** — principles for Indigenous data (collective benefit, authority to control,
  responsibility, ethics). **TK labels** — Traditional Knowledge labels a community applies
  to say how its material may be used.

## Rulings of 2026-09-19 (second round), and what is still open

The maintainer answered the set's open questions one by one on 2026-09-19. Paraphrased:

1. **Identity.** An id never moves. "This new line is that old line" is a separate match
   record. Merge, split and delete leave forwarding notes.
2. **Existing projects.** Opening a page writes nothing. The first edit writes that page's
   segments once, undoably. **Replaced on 2026-09-20** (see below): a whole project is
   converted at once in the background; the first-edit path stays as the unit and as the way
   an edit gets ahead.
3. **The words.** *Pass* and *campaign* replace the two kinds of "layer". *Profile* has one
   meaning. What the Library pane is called once a library is a project is **left for the
   app-wide rename spec**.
4. **What counts as the record is a project's own rule.** A project is either *strict* (only a
   person chooses the reading that counts and makes a pass the working pass; machine work is
   labelled until then) or *relaxed* (the newest reading counts, and a person's always
   outranks a machine's). **A new project starts strict.** A profile can set either.
5. **Rights and access are in this set.** Owners and editors can restrict and redact. Only the
   owner can purge.
6. **No list of what was exported** is kept. Following up a removal outside Fichero is the
   researcher's own job.
7. **Recordings are in this set**: segments can be stretches of time.
8. **Several named reading orders, plus typed links** kept for cross-references.
9. **Automatic work is allowed after a first yes** for each project. What it makes follows the
   project's rule in 4.
10. **A folder inside a project can carry its own settings**, through the cascade, set in the
    Inspector. No second settings window. **Ruled in direction 2026-09-20, detail open:** a
    project settings window holds the project-wide defaults; the Inspector edits the values of
    a project, a document and anything below; and every value shows where it came from. One
    resolver underneath both (the cascade's), so the two places can never disagree.
11. **Levels of normalisation.** Three sensible defaults (as written, expanded, normalised),
    and the list is open: a project can define its own.
12. **A sign with no character is a declared sign** (a name and a picture from a real page,
    optionally a number in a sign list, a private-use code, a font).
13. **Languages.** Glottolog is the source the maintainer had in mind, beside standard language
    tags. Native Land Digital and FirstVoices are wanted too, and the list of sources is open.
14. **Fonts.** Fichero ships a few and a project can add its own; and there should be **a good,
    easy way to find fonts for a script and add them**, as there is for models.
15. **Openings and millimetres:** yes to both.
16. **Onboarding starts with sample pages.** Fichero proposes what the project is; then a
    profile, or the questions, or both, to correct it.
17. **Models from outside.** Kraken's repository and Hugging Face at first, the list open.
    Copyleft models are downloaded on request, not bundled.
18. **A Segments pane.** The Library gets you to a page. Getting to the segments themselves, to
    move, edit and reorder them, with their readings beside them, wants a surface of its own.
    There may be more than one such view. **Its design is open** (see below).
19. **Formats.** PageXML, TEI and ALTO are all built first, with YOLO's text labels. They sit
    on **one general mapping system** that makes adding another format easy, and **every
    export is validated**.
20. **Recipes are files of their own.** A best-practice chain is a shareable file that makes a
    workflow when it is applied. What runs is still a workflow: one way of running, two ways
    of arriving at it.
21. **Settled by the spec writer, and the maintainer can overturn any of them:** the area is
    the "source model"; one milestone for the whole set, with the guardrail exception
    recorded; a claim keeps a copy of its anchor beside the segment id; Parquet through the
    existing export path; fine-tuning inside Fichero becomes its own later spec (Kraken
    training); the synced folder has a fixed layout that Fichero chooses; "smooth" in the
    editor trial means sixty frames a second with twenty thousand shapes on the oldest
    supported iPhone.

### Rulings of 2026-09-20

Paraphrased; each replaces or confirms what the set said before.

1. **How an existing project is converted: all at once, by itself, when it opens, after a
   snapshot.** This replaces ruling 2 of 2026-09-19 as the behaviour people will meet. The
   order is ruled too: readings on segments first (slice 8), then the whole-project
   conversion (8b), so deleting a transcription never stops working. Converting on first edit
   stays as the engine's mechanism meanwhile. None of it reaches the app until the programme
   is done; it is to be built steadily, not hurried.
2. **Every result with boxes becomes its own pass.** Confirmed.
3. **Undoing a page's first edit undoes the edit and keeps the records.** Confirmed.
4. **Deleting a converted result stays refused until readings are on segments.** Confirmed;
   the refusal ends with slice 8 (`source.convert.words-move-with-the-boxes`).
5. **Each audit record is split in two**: a chained part (who, what, when, ids, version
   numbers, a keyed fingerprint of any content) and a content part outside the chain that a
   purge can blank, leaving the chain checkable. The fingerprint is keyed with a random value
   kept in the content part and blanked with it (this set's condition, accepted). This answers
   the set's questions 8, 17 and 23, and removes one of the two blocks on purge in
   `rights-and-access.md`. The parked safety set proposed the same split; it stays parked.
6. **A deleted pass goes to the Trash; a single deleted segment does not** (it is undone, or
   restored from its own history).

### Rulings of 2026-10-04, carried from the staged plan

Recorded in the staged plan (`archival-data-model-plan.md`, removed 2026-11-30) and quoted from it.

1. **Profile detection** (maintainer, 2026-10-04): "A page's archival profile is detected from the
   page and its recipe, shown to the person, and editable; a change can cascade to the folder."
   (The plan's per-document Profile had been retired on 2026-09-19, see "The words"; how this
   ruling reads against a project's profile is item 5 of "Still open".)
2. **Where a representation lives** (design lead, 2026-10-04, "applying the spec's own lean"): "a
   representation is both a file payload and a metadata row. Transcription is already first-class:
   text lives as readings on segments, in passes (`source-model.md`, rulings of 2026-09-20), so no
   separate transcription table is owed here." (Also recorded in `segment-representations.md`,
   "Rulings".)
3. **Which store owns what** (design lead, 2026-10-04, "applying the spec's lean"): "DuckDB is the
   record; LanceDB and the graph are derived from it and rebuilt from it."
4. **The first export target, answered by what is built** (2026-10-04): "ALTO and PAGE XML both
   export today, one page at a time (`fichero_server/api/routes/document/page_export.py`, "Export
   one page as PAGE XML, ALTO or TEI"; writers in `fichero_server/formats/alto.py` and
   `pagexml.py`), so neither is "first"." (Ruling 19 of 2026-09-19 had already said the three are
   built together.)

### Agreed with the safety set, 2026-09-20 (undo, Trash, the record; branch `spec/undo-trash`, not merged; since PARKED)

Answers to that set's requests. Each is this set's position; where it is the maintainer's to
rule it says so, and the manager carries any difference to the maintainer as one list.

- **One rule for redo in the shared undo route** (a step is reversed through its own inverse
  when it has one): **agreed.** It is what `source.editor.redo-works` needs, and ids never
  moving makes "restore" the right redo of a delete. The rule is theirs to specify; segments
  are one user of it. Condition: each action moved onto the rule gets a do, undo, redo, undo
  test on rows, not status codes.
- **The version store is one shape**: **agreed on the rule, not on sharing a table.** The rule
  (a preimage saved for each version, numbers only go up, a restore writes a new version, a
  write names the version it expects) is the one to follow for notes, statements, entities and
  workflow definitions. `SegmentVersion` itself is typed to a segment's fields and is not a
  general table. Version rows are outside the record's chain, so a purge can reach them.
- **A deleted segment is "undo only", not a Trash item**: **agreed.** It is soft-deleted, still
  resolves through its forwarding note, and comes back by undo or from its own history in the
  editor. A deleted **pass** is a body of work a person might go looking for: **ruled
  2026-09-20, it goes to the Trash.**
- **Words in the record** (this set's questions 8, 17 and 23): the joint proposal, a chained
  part (who, what, when, ids, version numbers, a fingerprint) and a content part outside the
  hash that a purge can blank, was agreed as the proposal and **ruled 2026-09-20: adopted**, with
  this set's condition.
  It would unblock purge in `rights-and-access.md`. One condition from this set: the
  fingerprint must be keyed with a random value kept in the content part and blanked with it.
  A plain fingerprint of a short reason or a single word can be found by trying every likely
  word, so the chain would still give the words away.
- **Merge, split and carry take the expected version**: **agreed**, and so do their inverses.
  Built since: see `source.edit.stale-is-refused` in `segments-and-geometry.md`.

### Still open

**No longer blocked on the maintainer: ruled 2026-09-27** (see the build order above). Rights
records and a Segments pane go ahead, and recipes go ahead in the workflow system. An audited
action record holding a researcher's words is ruled out.

1. **The Segments pane.** What it shows and does: a list, a strip or a grid of segment
   pictures with their readings; reordering by dragging; moving segments between regions and
   passes; editing a reading in place or in the Reader beside it. How it stays one code path
   with the Library's listing and the Source view's editor. **Approved 2026-09-27; built with
   slice 13.** Its design is part of that slice, and new shapes are escalated rather than
   assumed.
2. **Answered** (naming ruling 2026-10-03): Library becomes Project. **The Library pane's name** once a library is a project (for the rename spec).
3. **Answered** (maintainer 2026-10-04: rights = permissions enforce): Rights records are enforced through permissions. **Who may see restricted material among editors**: every editor, or only those a rights
   record names?
4. **The order of building.** Decided after the spec is whole (ruled). What depends on what:
   segment records with ids and passes; the anchor's new shapes; matches and forwarding
   notes; versions for each segment; readings on segments; the cascade and direction; rights;
   citation; structure and links; the editor (after its trial) and the Segments pane; the
   apparatus; the general format mapping, then PageXML, ALTO, TEI and YOLO on it; training and
   measuring; models, chains, recipes and projects alongside; recordings from early on. The
   smallest honest first slice: one real page, its existing Kraken lines read as segments
   without writing; reshape one line and split one line as undoable actions; the same segment
   identical from engine, MCP, command line and app; PageXML out and back in as a second
   pass with a loss report; corrected lines out as straightened line pictures with readings.
5. **What "a page's archival profile" is now** (from the staged plan, 2026-11-30). The ruling of
   2026-10-04 says a page's archival profile is detected, shown and editable, and that a change can
   cascade to the folder. The per-document Profile it was written against was retired on 2026-09-19
   in favour of a project's profile plus overrides lower in the cascade. Is the detected thing the
   project's profile proposed from sample pages (`source.onboard.samples-first`), a prototype on the
   page or folder (`attributes-and-prototypes.md`), or something else?
6. **Named roles for who did what** (from the staged plan's P4, 2026-11-30). The plan asked for
   extensible actor roles (extractor, editor, reviewer, end-user) on every version. The set records
   a maker (person or machine, set by the engine) and an author; the knowledge graph has a fixed
   list of roles for a statement (`AttributionRole` in `models/knowledge.py`). Are named roles
   still wanted on segments and readings, and is the list open?

## History

- **2026-11-30:** the staged plan `archival-data-model-plan.md` (2026-09-08, twelve phases) was
  converted into behaviours and build-order steps and the file removed. Its phases are mapped to
  their owner specs under "Where the staged plan's phases live"; the four parts no spec held are
  behaviours here (Stage 2 of "Build order"); its rulings of 2026-10-04 are under "Rulings"; its
  standards map went to `formats-and-training.md`, `iiif.md` and `../export/open-standards-profile.md`.

- **2026-11-30:** `source-survey.md` (survey of the field, 2026-09-19) was folded into the
  "Prior art / best practices" sections of this file and of the slices named there, and removed.
  `build-notes-shapes-and-anchor.md` (slice 7, #4925) was folded into `segments-and-geometry.md`
  and into `source.builds-on-the-anchor` here, and removed.

## Future (ideas, not scheduled)
- (#4175) Audit whether the library DB reaches LanceDB through the DuckDB Lance extension and migrate if stable; structural, needs migration discipline.
- (#3311) Strategy seed (diplomatic vs normalized fields, historical dates); already folded as background into historical-text-normalization.md, remaining open questions are Future
- (#4637) Design-first brief for language/script/character-coverage tiers (loove, CLDR/Glottolog); owned by source/languages-scripts-signs.md (the staged plan's P7; see "Where the staged plan's phases live"), further work is Future
- (#4638) Design-first brief for edition kinds/methodologies/export formats; edition picker is `source.editor.levels-shown-side-by-side-and-switched` in segment-editor-crud.md (the staged plan's P2), full methodology model is Future

## Triaged from the backlog (2026-10-04)
- `source.store.every-model-registered` — **[OK]** (#5055) every persisted model is in `Database._all_schema_models`, so a library open creates every table and index. *Built (under #5178): a guard reads the engine's code for every model it saves, gets or queries and fails on one that is not declared. Test:* `fichero-server/tests/unit/db/test_every_used_model_is_declared.py::test_every_model_the_engine_stores_is_declared`.
- `source.store.saved-is-found-after-a-crash` — **[OK]** (#5644) what a run saved is found after the engine was killed mid-work: a page's segment pass and its lines are listed, its run's activity is found, and a library damaged before the fix opens repaired, once. DuckDB 1.4–1.5.6 writes stale secondary indexes at the first checkpoint after replaying a WAL (`scripts/repro_duckdb_wal_index.py`); the first open of a file after a crash rebuilds them in `core/duckdb_session.py::connect_utc`, whoever opens it. Pinned by `fichero-server/tests/unit/db/test_saved_is_found_after_a_crash.py::test_a_pages_segments_are_listed_after_the_engine_was_killed`, `::test_the_activity_store_opening_first_finds_a_crashed_runs_rows`, `::test_a_library_damaged_before_the_fix_is_repaired_once` (a real engine process killed mid-write).
- `source.store.one-managed-database` — **[PARTIAL]** (#5645) a library's stores keep their rows as registered
  models through the library's one managed `Database` (one connection, one lock, opened through `connect_utc`), not
  through connections and hand-made tables of their own. A library made before a store was folded opens with every
  row it had: at open, after the schema is made, the old table's rows the model's table lacks are copied (by their
  old key, so an interrupted copy finishes next time), the copy is checked key by key, and only then is the fold
  recorded on the library (so a row the store later deletes is never copied back). The old table is kept, untouched,
  until a later step removes it. A failed check is a migration failure on `/api/health` and is tried again at the
  next open. Downgrading is not supported: rows an older Fichero writes to the old tables after the fold are not
  copied (a key the new tables lack may be a row deleted since, and an older engine also changes rows the new
  tables hold), but they are said, how many, in the log and among `/api/health`'s migration failures
  (one fold for every store, `Database._fold_old_store`; the store reaches the library's Database through
  `db.manager.database_for_file`). **Built:** `BatchManager` (`batches`, `batch_items` → `BatchRecord`,
  `BatchItemRecord`), tested in `fichero-server/tests/unit/db/test_batch_store_folded_5645.py`; `FileWatcherManager`
  (`file_triggers`, `trigger_executions` → `FileTriggerRecord`, `TriggerExecutionRecord`; a trigger is now read by
  its fields: reading the old table by position took its `events` from its `recursive` column, and a kept trigger
  could not be loaded), tested in `fichero-server/tests/unit/db/test_watcher_store_folded_5645.py`;
  `WorkflowScheduler` (`schedules`, `schedule_runs` → `ScheduleRecord`, `ScheduleRunRecord`; a schedule's start and
  end dates now come back as UTC instants, the old store gave them naive), tested in
  `fichero-server/tests/unit/db/test_scheduler_store_folded_5645.py`; `ActivityStore` (`activities`,
  `workflow_runs` → `ActivityEventRecord`, `WorkflowRunRecord`; its ordered, paged and one-column SQL in
  `db.activity_records`, on the managed connection; folded `Database.ACTIVITY_FOLD_CHUNK` rows to a transaction, so a
  big history is never held at once; Activity's list reads a light row, no code, log, snapshot, node map or diagram;
  a run's node-boundary flush replaces its log once per process and then appends only the new lines, so a flush does
  not grow with the run; the old `activities` table is no longer made at every open; #1362's hand-rolled rebuild of
  `workflow_runs` is retired, #5644's repair at connect covering its cause), tested in
  `fichero-server/tests/unit/db/test_activity_store_folded_5645.py` and
  `fichero-server/tests/unit/workflows/test_workflow_runs_index_corruption.py`; parity measured by
  `scripts/perf_activity_store_5645.py`. **A run's log is its lines (#5711):** one `WorkflowRunLogLine` row per line
  (its run, its place, its text); a flush inserts only its new lines, so what a flush writes, and the write-ahead log
  it grows, follow the new lines, not the log's size (an append to one growing value rewrote the whole value: a
  checkpoint every few flushes of a 2 MB log, on the run's own path). A run's log reads as it always did (the lines
  joined, `get_workflow_run` unchanged). A library's logs from before are never moved at open (a big history took
  tens of seconds there): a run whose log is still a value reads that value, then its lines; a run written again
  moves its own value into lines first, in the same transaction; and the rest move in the background, as
  housekeeping ("Tidy the run history", `workflows.run_log_tidy`, the database lane at background QoS): 50 runs to a
  transaction, each run's lines checked against its value before the value is cleared (a chunk that does not read
  back rolls back, the values kept), stepping aside whenever the throttle holds background work or a person is
  waiting and taken up again later, and marking the library done only once no value is left. Opening a library
  reads one setting, or one run, and queues the job when it is needed. Tested in
  `fichero-server/tests/unit/db/test_run_log_lines_5711.py`. *Not built:* the LangGraph checkpointer (to be ruled separate or folded;
  the plan is on #5645).
- `source.store.close-waits-then-closes-everything` — **[OK]** (#6238, #6247; 9b6887753, e8d7c3b28) closing a
  library waits for the statement in flight on its own connection and on its embedding worker's (the close takes each
  one's lock), then closes both: a Set Up cancelled while pages import no longer closes DuckDB under a running
  statement (a native crash inside the app's engine), and the worker `_embed_worker` opened is never left open behind
  the manager. An embed that carries on after the close fails cleanly on its next statement. Closing twice is
  harmless. `db_manager.close_database` takes the library out under its lock and closes it outside. *Test:*
  `fichero-server/tests/unit/db/test_close_closes_the_embed_worker_6238.py::test_closing_a_library_closes_the_embed_worker_it_opened`, `::test_a_close_while_the_library_is_mid_statement_waits_for_it`.
- `source.store.duckdb-spill-survives-a-query` — **[OK]** (#6272) a query that spills to DuckDB's temp directory keeps its spill
  file until the query ends: GET children of a large folder must not return 500 "Could not read enough bytes". Not reproduced or built.
  Built: reproduced; every instance spilled into the one `fichero-duckdb-spill` folder, and DuckDB names its spill files the
  same in each (`duckdb_temp_storage_DEFAULT-0.tmp`), so a second library that spilled and closed overwrote and then
  deleted the first one's files mid-query. Each instance now spills into a folder of its own under it
  (`duckdb_session.instance_spill_directory`: the process id, a hash of the file and the folder's name), which DuckDB
  makes and removes at close. *Test:* `fichero-server/tests/unit/db/test_duckdb_spill_survives_a_query_6272.py::test_a_spilled_query_reads_to_the_end_while_another_library_spills_and_closes`.
- `source.store.a-closed-database-stays-closed` — **[OK]** (#6238) a `Database` that was closed refuses every later
  statement with DuckDB's closed-connection error and never reopens: DuckDB reads "closed" as "invalidated", and the
  reconnect that answers an invalidated connection refuses one the library closed. A store outlives a close and reopen
  of its library, so the activity, batch, file-watcher and schedule stores look their `db` up (`database_for_file`)
  once per use, and bind it to a local for a block of several statements or a transaction: a close mid-block fails the
  next statement and cannot open a second `Database` on the file for it to write through outside the transaction.
  `close_all` takes each `Database` out of the manager's table before it closes it, as `close_database` does. Tests:
  `fichero-server/tests/unit/db/test_a_closed_database_stays_closed_6238.py::test_a_statement_after_close_is_refused_and_opens_nothing`, `::test_a_library_closed_inside_a_transaction_opens_no_second_database`.
- `source.store.fresh-open-invariant` — **[OK]** (#5056) a guard opens a real library and asserts every registered model's table and declared index exists. *Built: the guard reads the catalog of a freshly opened library. Tests:* `fichero-server/tests/unit/db/test_fresh_open_invariant.py::test_no_registered_model_is_missing_its_table`, `::test_nothing_declared_is_missing`, `::test_opening_twice_keeps_every_declared_index`.
- `storage.library-name-nfc` — **[OK]** (#2385; `nfc_path` in `fichero-server/src/fichero_server/db/library_paths.py:9`, applied at `api/routes/library/core.py:63,93,112` and `api/library_header.py:19`; tests `fichero-server/tests/unit/api/test_nfc_path_boundaries.py`, `test_unicode_library_collision_detector.py`; read, not run in this worktree: no Python test environment) Library names are NFC-normalized so accented names never create mojibake duplicate packages. (Moved here 2026-11-30 from the removed build notes for slices 2 to 6.)
- `storage.mojibake-surface-only` — **[PARTIAL]** (#3077) Mojibake-variant library names are detected and surfaced for the user, never auto-merged. Note: the built detector (`_detect_unicode_library_collisions`, `api/routes/library/registry.py`) finds NFC/NFD spelling collisions, not mojibake (mis-decoded bytes), so this line stays open. *Built:* 2026-12-20 the detector also compares names with mis-decoded bytes read back (`ftfy.fix_encoding`), so the note before this one no longer holds: "ChocÃ³.fichero" beside "Chocó.fichero" is reported as `case_c_mojibake` with both spellings as they are on disk, among the registry's libraries and the packages beside them; it writes nothing, and nothing merges without the explicit call. `GET /api/registry/unicode-collisions` carries it to the CLI and the MCP tool. *Test:* `fichero-server/tests/unit/api/test_unicode_library_collision_detector.py`. *Not built:* no screen shows the collision report, and the route's description still names only normalisation collisions.
- `source.certainty.damage-and-certainty-model` — **[GAP]** (#5097) slice 14's certainty and damage get behaviours: a scholar's certainty about a reading and physical damage on the page are two separate records.

## Spec audit of the milestone's open issues (2026-12-01)

The 202 open issues on the source-model milestone were read against the specs. 177 are named by a behaviour line already (or are the issue of a spec itself: #5323 `iiif.md`, #5328 `undeciphered-scripts.md`); 7 from the UX window session of 2026-11-10 have their lines in the new DRAFT `segments-bar-and-display.md`; 6 got a line in the spec that owns the behaviour (`image-preparation.md` #5696, `cataloguing.md` #6277, `historical-text-normalization.md` #5543, `compute/distillation.md` #5554, and the two below); 12 are for the owner, below and in `segments-bar-and-display.md`.

- `source.read.a-failed-page-says-why-in-words` — **[GAP]** (#5745) engine. A page a reading step fails on gives its reason as a sentence a person can act on (what could not be opened or read, and the step), never a bare function or exception name, and the run summary shows that sentence. Found on a five-page print PDF whose first page failed in `read-a-line` with the reason `CGImageGetWidth` and was left with no lines while the run ended Done. The step's state for lost pages is `activity.run.step-honest-about-lost-pages` (`ui/activity-pane.md`); this line is the wording of the reason. Not reproduced or built. *Test:* `test_a_failed_page_says_why_in_words.py` (to write): a page whose image cannot be opened fails with a reason that names the page and the cause in words and holds no bare symbol name.
- `source.read.vision-tools-reuse-a-saved-result` — **[BROKEN]** (#6330) engine. A vision tool run again on the same input with the same model reuses its saved result and sends nothing (the rule of `compute.recipe.done-is-landed`, #6127, `compute/recipe-steps-at-scale.md`), unless the person asked to redo it. Five do not: `classify_script` and `handwriting` send every time (`force_ocr`), and `analyze`, `table_extract` and `convert` force a send or turn the skip off (read from the callers of `process_vision`, not probed). Each either reuses, or its reason to send every time is written beside it and shown in the Start plan's price. *Test:* `test_vision_tools_reuse_a_saved_result.py` (to write): each of the five, run twice on one page with one model, makes one model call.

### For the owner

Each line: the question, the options, the pick. Lines 1 to 5 of the same kind, for #6518, #6509, #6514, #6522 and #6523, are at the end of `segments-bar-and-display.md`.

1. **#6246 and #6282 are one piece of work.** Both are the catalogue workbook of `catalogue-export.md`, which cites only #6282. Options: (a) close #6246 as a duplicate of #6282; (b) keep #6246 as the build issue and #6282 as the spec issue. Pick: (a).
2. **#5547 is six unrelated items under one number.** Image-patch vectors, federated SPARQL toponyms, apparatus and collation, prose about networks, lemmatisation and crowd transcription each have a different home spec and no behaviour line; `SPEC-PLAN.md` item 14 lists them. Options: (a) split into six issues, each with a line in its home spec; (b) leave it parked as item 14 and take it off this milestone; (c) close. Pick: (b); none is asked for by a slice of the source model.
3. **Seven UX-gap issues look built.** `build-notes-ux-wiring.md` records commits and a test for #5149, #5152, #5153, #5156, #5157, #5158 and #5163, and each is item 2 to 8 or 21 of its own checklist for the running app. Options: (a) close each once its checklist item is seen in the running app; (b) close now on the recorded tests; (c) keep open. Pick: (a).
4. **#5201 looks built.** `line-editor.md` says the Inspector's Edit… on the reading that counts is built (`InspectorReadingEdit`, with `InspectorEditReadingTests`). Options: (a) close after one look in the running app; (b) keep open. Pick: (a).
5. **Issues whose titles still ask for a ruling.** #5067, #5078, #5090, #5097 and #5115 ask for a ruling, #4942 and #4953 say they are blocked on the maintainer, #3077 is held for confirmation, and #5232 opens with "Rule on". A spec line names each; this audit did not read whether each has since been answered. Options: (a) the manager brings them four at a time; (b) leave them until their slice is reached. Pick: (a) for #5078, #5067 and #5115, which other open issues build on; (b) for the rest.
6. **Risk to data, already specified.** #5906 (copy into a project repoints the source pages; `source.copy.source-is-read-only`, [OK] since its test ran, Step 0.1), #5181 and #5182 (stores and knowledge-graph reads a page deny does not reach; `rights-and-access.md`) and #4498 (four cloud-backed libraries never surveyed for commentary; `survey.box-libraries-commentary`) each have a line and no build step ahead of feature work. Options: (a) move them ahead of the milestone's feature issues; (b) leave the order as it is. Pick: (a) for #5906, (b) for the others until the claims question of #4953 is answered.

### For the owner, from the Build order of 2026-12-05

The milestone had 199 open issues on 2026-12-05. 162 are in a step of the Build order, 20 are under "To the manager"
below, and these 17 have no step until the line is answered. Each line: the question, the options, the pick.

7. **Lines 1, 3 and 4 above are still open, so their issues have no step.** #6246 (line 1: a duplicate of #6282);
   #5149, #5152, #5153, #5156, #5157, #5158 and #5163 (line 3: recorded as built, not yet seen in the running app);
   #5201 (line 4, the same). Options and picks are on those lines.
8. **Three issues ask for a ruling and nothing can be built before it** (line 5, pick (a)). #5067: does a pass keep a
   reading of its own (`source.pass.keeps-its-own-text`)? #5078: the engine's language fact is a name, so the BCP 47
   clause of `source.lang.registries` cannot be met. #5115: the Inspector has a Combine button and the spec says the
   Inspector does not edit. Options: (a) the manager brings the three with their options; (b) each waits for its
   slice. Pick: (a). The other issues of line 5 (#5090, #5097, #5232, #4942, #4953, #3077) are in the step of their
   slice, as line 5 picked.
9. **#6518, two regions can share a hue.** The question, its options and the pick are line 1 of "For the owner" in
   `segments-bar-and-display.md`; it changes Decision 6 of `segment-editor-crud.md`, so it has no step until answered.
10. **#5328 is the issue of a DRAFT spec (`undeciphered-scripts.md`), not of a behaviour.** Options: (a) close it when
    the spec is approved, its work being #5329 to #5339 and #5366 (Stage 12); (b) close it now, the spec being
    written. Pick: (a).
11. **Three issues belong to specs whose milestone is not on GitHub.** #5381 (a public research site;
    `export/public-site.md`, milestone `public-site`), #5380 (the project gazetteer and name list;
    `kg/project-gazetteer-and-names.md`, milestone `project-gazetteer-and-names`) and #5107 (merge proposals nobody is
    offered; `kg/kg-entities-and-statements.md`, milestone `kg-entities-and-statements`). No line of this set names
    them. Options: (a) make each milestone and move the issue there; (b) move #5381 to `export-pipeline` and #5380
    and #5107 to `kg-enrichment`; (c) leave them here with no step. Pick: (a).

### To the manager (2026-12-05)

The worker that wrote the Build order had no GitHub access. These are the changes to issues it could not make.

**Move off this milestone** (20). Each issue's open behaviour lines are all in a spec that declares another
milestone, and that milestone is on GitHub; none has a step here.

| To milestone | Issues | The spec that holds their lines |
|---|---|---|
| `iiif` | #5323, #5324, #5325, #5326, #5327, #5671, #3177 | `iiif.md` (#5323 is the spec's own issue) |
| `remote-compute` | #5554, #5556, #5971, #5710 | `compute/distillation.md`, `compute/training-and-evaluation.md`, `compute/jobs-and-fine-tuning.md` |
| `ai-settings` | #5641 | `ai/local-runtimes.md` |
| `historical-text-normalization` | #5543 | `historical-text-normalization.md` |
| `recipe-designer` | #6284, #6294, #5806 | `recipe-designer.md`, `wide-onboarding.md` |
| `reader-view` | #5290, #5155 | `ui/reader-view.md` |
| `Library View` | #5675, #5709 | `finding-documents.md` |

**Close, once the owner has answered** (not before): #6246 as a duplicate of #6282 (line 1); #5149, #5152, #5153,
#5156, #5157, #5158, #5163 and #5201 once each is seen in the running app (lines 3 and 4).

**`builder milestone` reads at most 200 issues** (`milestone.list_issues`, `--limit 200`); the milestone had 199
open. Past 200 the rest are not read and get neither a step nor a question.
