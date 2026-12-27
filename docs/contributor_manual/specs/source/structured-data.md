# Structured data — a question set over a collection, each answer tied to its source — Design Spec (#5636)

> Milestone: structured-data
> Manual: TBD — a section, "Pulling a table out of a collection": choosing or writing the questions
> for a kind of document, running them over a folder, reading the table, checking a cell against the
> words it came from, correcting it, and exporting the table with its sources.
>
> Design-led (Testing Constitution). **Status: DRAFT — 2026-10-10.** Asked by the maintainer on
> 2026-10-09 (#5636). #5636 carries no milestone yet; this spec proposes `source-model`, where the
> table job (`source.job.extract-to-table`, #5365) and the fields on prototypes (`cataloguing.md`)
> already live. Every claim about the code was read on disk in this worktree on 2026-10-10; paths are
> relative to `fichero-server/src/fichero_server/` unless they start `fichero/`, `fichero-mcp/` or
> `scripts/`. Tags: **[OK]** built and tested · **[PARTIAL]** built in part, named · **[GAP]** not
> built. Every non-OK line cites an issue.
>
> Builds on, and does not restate: `source/models-chains-and-projects.md` (recipes, jobs, the Start
> plan, the egress gate), `source/finding-documents.md` (kinds as prototypes, proposals accepted by a
> person), `source/cataloguing.md` (fields on prototypes, proposed then confirmed),
> `source/source-model.md` (segments, readings, the anchor; attribute values that cite),
> `compute/distillation.md`, `compute/remote-compute.md`, `compute/hpc-runner-acenet.md`,
> `ai/where-models-run.md`, `export/exporter.md`, `kg/project-gazetteer-and-names.md`.
>
> **Umbrella (2026-12-15, #7819):** this spec is a child of `kg/entities-things-and-places.md`, which gives the one picture of entities,
> things and places, the Alpha build order across the child specs and the data model as RDF. This file keeps its
> lines, ids, tests and steps; the umbrella points here and restates none of them.

## Intent

A researcher has a box of military service records: attestation papers, muster rolls, casualty
cards, pension files. Thousands of pages, and twenty questions about each soldier: name, service
number, rank, unit, date and place of enlistment, place of birth, age at enlistment, height, trade,
next of kin, date and cause of discharge. The answer wanted is a table, one row per record (or per
soldier on a muster roll), one column per question, where **every cell can be opened to the page
and the words it was read from**, checked, corrected, and exported with that source still attached.

The same need appears for notarial deeds (parties, object, price, date, notary), parish registers
(baptism: child, parents, godparents, date), and ship logs (date, position, wind, events). The
questions differ; the method does not.

Fichero answers it with pieces it already has, joined up: a **prototype** declares the questions as
typed fields; a **recipe step** asks them of a chosen model, one unit at a time; each answer lands
as an **attribute value that cites its words** (a segment, a reading, a span); a person reviews a
column at keyboard speed; values are normalised (dates, places, names) without losing the words;
rows are linked to **entities** across records (one soldier in five documents); the table exports
as CSV, Parquet and W3C annotations; a run of 41,000 files runs on this Mac for a sample and on
Hugging Face Jobs or a Slurm cluster for the whole, with cost and time shown before Start; and the
reviewed rows teach a small local model that does the next box.

## Prior art

- **The factoid model** (Bradley and Short, Prosopography of the Byzantine World): a factoid is an
  assertion a source makes about a person, at a place in that source. A cell here is a factoid: a
  value, about a record, at a span. We adopt it directly; a row is the bundle of a record's factoids.
- **Record linkage in historical demography** (IPUMS, the Minnesota Population Center's linking
  rules; LINKS for Dutch civil records; Ruggles et al. on probabilistic linking by name, birthplace
  and birth year): candidates are scored, a threshold proposes, a person confirms; false links are
  worse than missed ones. We adopt the propose-then-confirm shape the knowledge graph already uses
  (`kg.entity.models-propose-merges`, `names.merge-is-a-proposal`) and the blocking keys (name,
  birthplace, birth year) as the default candidate rule for people.
- **CIDOC-CRM** for export: a record is an `E31 Document`, a soldier an `E21 Person`, an
  enlistment an `E7 Activity` at an `E53 Place` in an `E52 Time-Span`, and every value is attributed
  through `P70 documents`. We map on export; we do not model in CRM internally.
- **W3C Web Annotation and IIIF**: a cell's citation is an annotation whose body is the field and
  value and whose target is the line with `TextQuoteSelector` and `TextPositionSelector`, exactly as
  mentions and claims already export (`source.extract.exported`, `GET /api/documents/{id}/annotations.jsonld`).
- **Hugging Face `datasets`**: the export bundle loads with `load_dataset()` with no loader script
  (`export.huggingface-dataset-ready-bundle`); structured extraction with a schema and constrained
  decoding is standard practice (JSON schema → a Pydantic model → validated output), which is what
  the extraction step does.
- **Tinderbox prototypes**: a note's attributes come from its prototype; the prototype editor is the
  schema editor. Fichero's prototypes already follow this (`models/node_prototypes.py`).
- **Key-value extraction from forms in the HTR field** (Transkribus's form and table models; the
  census and civil-register projects that train field extractors from reviewed rows): field
  extraction is trained from reviewed examples, and reviewed rows are the training set. That is the
  distillation loop (`compute/distillation.md`), not a new mechanism.

## What exists today (verified 2026-10-10)

- **Typed fields on prototypes.** `models/prototype_schema.py`: `ATTRIBUTE_TYPES` = text, long_text,
  number, date, select, multi_select, checkbox, rating, url, geo, media, document_ref, entity_ref,
  claim_ref; `ATTRIBUTE_ROLES` = title, date, geo, media, subtitle; `AttributeDecl` {type, role,
  default, options, required}; unknown types raise. Inheritance root→leaf in
  `node_prototypes.resolve_prototype_attributes`. Tested by `tests/unit/models/test_prototype_schema.py`.
  There is no field for a question's wording, units, a vocabulary's mapping, or a repeating group.
- **Prototype editor.** `fichero/fichero/Views/Prototypes/PrototypeEditorSheet.swift` (+ `+Detail`):
  create, edit, delete a prototype; a parent; attribute rows with type and role pickers and
  comma-separated options. Routes: `api/routes/document/classifications.py` (create, patch, delete,
  restore as audited actions; `resolved_prototype`). No rename-with-migration, no reorder, no
  conversion when a type changes.
- **Per-value provenance.** `workflows/attribute_sources.py` (#5600): `Document.metadata.attribute_sources[key]`
  = `{"by": "person"}` or `{"by": "machine", tool, step, run_id, artifact_id, provider, model, said,
  cites}`; a person's value is never overwritten by a run; `cites` is a segment, mention or span, but
  **no writer fills it yet** (`source.extract.attributes-cite`, [PARTIAL]). The node's kind is a
  proposal a person accepts (`document.assign_prototype`, `document.reject_proposed_kind`). Tested by
  `tests/unit/workflows/test_attributes_cite.py`.
- **Query and view.** `POST /api/documents/dataset/query` (`api/routes/document/dataset.py`,
  SQL in `db/dataset_query.py`): paging, server sort, typed filters, date bins, facet counts over
  `Document.attributes` by `json_extract`; the module's docstring records a 2026-08-13 measurement
  at 100k and 1M rows and the ruling "no column promotion". Tested by `tests/unit/api/test_dataset_query.py`.
  The app's Dataset modes (`fichero/fichero/Views/Library/ViewModes/Dataset/`: Grid (Sheet), Cards,
  Timeline, Calendar, Map) read it; `DatasetGridView.swift` has an editable cell that commits on
  focus-out through the document update, which records a person source. Effective attributes:
  `GET /api/documents/{id}/effective-attributes` (`tests/unit/api/test_effective_attributes.py`).
- **Export.** The record stream (`export_service.py`, `POST /api/export/parquet`) carries each
  document's `prototype` and `attribute_values` with who set each (#5603), and mentions and claims
  with anchor columns; `GET /api/documents/{id}/annotations.jsonld` writes mentions and claims as
  W3C annotations. Tested by `tests/unit/core/test_export_reads_the_record.py`. Attribute values
  are not yet annotations, and CSV has no per-cell source column.
- **Field extraction.** The `extract` tool (`workflows/tools/extract.py`): `fields` = [{name, prompt,
  type ∈ string, array, boolean, number}], one vision call, JSON back, saved as an `extraction`
  artifact; nothing lands on attributes, nothing is cited. The **"Extract Table" workflow**
  (`workflows/tools/table_extract.py`, `resources/default_workflows/extract_table.json`) is a
  different thing: it transcribes a table drawn on the page into a `table` artifact. It is not this
  spec's job, and the name collision is noted under Requests.
- **Entries as units.** The diary tool makes child documents with `node_kind="entry"`, their own
  attributes and a region in the parent (`workflows/tools/diary_entries.py`; `source.extract.entries-are-units`
  [PARTIAL]).
- **Jobs and places.** Reading at scale on Hugging Face Jobs is built per shard with resend of failed
  shards (`compute.job.array-by-shard`, `compute.job.sparse-resubmit`); the Slurm array and dry run
  exist, live submit does not (`compute.job.live-submit` [GAP]); the Start plan carries pages and
  cost (`source.onboard.estimate-before-start` [PARTIAL]); the egress gate is one rule in intent and
  three in code (`ai.where.one-egress-gate` [BROKEN]).
- **The job id.** `source.job.extract-to-table` is declared [GAP] (#4949, #5365) in
  `models-chains-and-projects.md`; this spec is its design.

## The design

### 1. The question set is the prototype's fields

A **question set** is a prototype's declared fields, each one a question in plain words the model
is asked and the person reads. `AttributeDecl` gains:

| Addition | Meaning | Example (attestation paper) |
|---|---|---|
| `ask` | the question, as a sentence | "What is the soldier's regimental number?" |
| `label` | the column heading | Service no. |
| `unit` | for `number`: the unit, fixed or read | height in inches; "read" when the page says ft/in |
| `precision` | for `date`: allowed precision (day, month, year, range) | enlistment date: day |
| `vocabulary` | for `select`: the options, each with an optional authority mapping | rank: Private, Corporal, Sergeant… |
| `entity_type` | for `entity_ref`: person, place, organisation | place of birth → place |
| `not_found` | whether "not on this page" is an acceptable answer | next of kin: yes |
| `examples` | a few worded answers, used in the prompt and the training set | "No. 123456" → 123456 |
| `check` | a column rule: range, pattern, cross-field | discharge after enlistment |

Types are the existing fourteen. `date` keeps the words and an ISO value with precision
(`date_jdn` where the node's date role applies); `number` keeps the words, the value and the unit;
`select` keeps the words and the option; `entity_ref` keeps the words and the entity.

**Repeating groups.** A muster roll lists many soldiers on one page. A prototype may declare
`entries: <child prototype key>` (muster roll → muster entry {name, number, rank, remarks}). The
extraction step then makes one **entry node** per soldier under the page (the diary tool's pattern,
`node_kind="entry"`, with a region or the lines it covers), each with the child prototype. A row is
a node: a document, or an entry node. Nothing new is stored; the table is the dataset query over
nodes with that prototype.

**Document attribute or entity?** A field answers about *this record*: the attestation's rank,
date, height. A thing that recurs across records (the soldier, the regiment, the parish) is an
**entity** in the knowledge graph, and the row refers to it through an `entity_ref` field. Extraction
never creates the "Soldier" entity by itself; linking does (section 6), with a person's confirmation.

**Prototypes can be proposed.** A step on a sample of units (20 to 50) proposes a prototype: its
fields, types, vocabularies and example answers, as a proposal in the editor, accepted or edited by a
person. Same shape as a proposed kind (`source.extract.kinds-proposed-as-prototypes`).

**Shipped sets.** A recipe can carry its prototypes (`catalogue.recipes-ship-prototypes`); the
flagship ships `service-record`, `muster-roll` + `muster-entry`, `notarial-deed`, `baptism-entry`,
`log-entry`.

### 2. Extraction, one unit at a time, by a chosen model

The recipe step **Extract to a table** (`extract-to-table`) takes a folder or selection and a
prototype (the folder's, or chosen). For each unit (a document, or each entry the splitter found):

1. The input is the unit's **tied reading** (its lines with segment ids and that reading's id),
   when the page has a reading at or under the project's CER bar; otherwise the page image, for a
   vision model. Text is the default because it gives line anchors for free.
2. One call asks all the prototype's questions. The output schema is a Pydantic model generated
   from the prototype: per field `{value, words, status, confidence}` where `status` ∈ found,
   not_found, illegible, ambiguous, and `words` is the exact run of characters the value was read
   from. Constrained output where the runtime supports it; otherwise validated and re-asked once.
3. The engine finds `words` in the reading (exact first, then the closest real span, labelled
   `fuzzy`, as `extractors.name_spans` and `_anchor_quotation` do) and resolves it to a segment,
   the reading and a character span: a `SourceAnchor`.
4. The value lands through `attribute_sources.write_from_run` with `cites` = `{segment_id,
   representation_id, char_start, char_end, words, anchor: exact|fuzzy|none}`, `said` = the model's
   raw answer, and the status. A person's value is never overwritten.
5. **"Not found" is a value.** It is stored as status `not_found` with no value, distinct from a
   field nobody has filled (no source) and from an empty string. Counts and exports keep the three apart
   (`explore.count.missing-is-a-value`).

Every value is a claim tied to an anchor. A value whose words cannot be found on the page is kept
with `anchor: none` and a reason, and the review queue surfaces it first; it is never silently
accepted.

### 3. Confidence, and review at keyboard speed

Two confidences are kept: the model's **self-report** (stored, shown dimly, never used for
thresholds) and a **calibrated** one, which is agreement: between two readings (two models, or the
student and the teacher), between a value and its column check, and, once a column has person-checked
rows, the measured accuracy of values at that self-report level. A column shows its calibration state.

**Review.** In the table, a cell's state is visible (machine / accepted / person's / not found /
problem). Selecting a cell shows its page in the Preview with the cited words lit, and the Inspector
shows the words, the line, the model, its answer and confidence. Keys: Down moves down the column;
Return accepts; typing replaces (a person's value); X rejects (value cleared, source kept as
rejected); N marks not-found; Shift-Return accepts to the end of the column above a confidence. Each
is one audited, undoable action (`attribute.accept`, `attribute.set`, `attribute.reject`,
`attribute.not_found`; a batch accept is one action with one undo, `audit.one-operation-has-one-undo`).
Filters: low confidence, not found, unanchored, out of vocabulary, failed check, disagreeing readings.
No threshold accepts by itself until a person sets one per column after seeing a sample's accuracy.

### 4. Column checks

Each column runs its checks on write and on demand: the type parses (a date, a number); the date
is inside the prototype's or the project's range; a select value is in the vocabulary; a number is
in range and in the unit; a pattern matches (a service number); cross-field rules (discharge after
enlistment; age consistent with birth year). A failed check is a problem on the cell, counted in the
column header, filterable; it never changes the value.

### 5. Normalisation without losing the words

A value keeps three things: the **words** (as written: "Sgt.", "12th Febry 1915", "Halifax N.S."),
the **value** as read, and the **normalised** form: a date as ISO with precision; a place as a
gazetteer entry (`gazetteer.one-per-project`, with authority links proposed and confirmed); a name as
an entity in the project's name list (`names.one-per-project`, `names.preferred-form-rule`); a rank as
its vocabulary option. Normalisation is a step a person can run again with a better rule; the words
and the anchor never change. Date parsing uses the one date parser the project already has
(`histdate.py`); name and place normalisation use the knowledge graph's own proposals, never a
second mechanism (`kg.scale.normalize-names`).

### 6. Linking rows to an entity across documents

One soldier appears on an attestation paper, three muster rolls, a casualty card and a pension file.
**Link** proposes that these rows are one person: candidates blocked on normalised surname and
first initial, scored on name similarity, birthplace, birth year or age at date, service number,
unit and dates; the score and the evidence for and against are shown; a person confirms, rejects,
or splits later (`kg.entity.models-propose-merges`, `names.merge-is-a-proposal`, `entity.split`).
A confirmed link makes the row's `entity_ref` field point at the entity, and the entity's page lists
its records in date order ("a life assembled from five documents, and how",
`explore.count.linked-records-say-how`). A link is a claim with the rows as its evidence, undoable.
Service numbers and other identifiers can be declared `identifier` fields: an exact match on one is a
strong candidate, never an automatic merge.

### 7. Export

- **CSV**: one row per unit; for each field, `<field>` and `<field>_source` = `document id · page ·
  segment id · "words" · by · confidence · status`; a project switch for "confirmed values only".
- **Parquet**: the existing stream (`export.duckdb-parquet-not-pyarrow`) gains
  `attribute_values.parquet`: one row per value with the anchor columns mentions already have
  (`anchor_columns`), status, both confidences, normalised form, and the run. The Hugging Face bundle
  (`export.huggingface-dataset-ready-bundle`) is this plus a dataset card.
- **W3C annotations / IIIF**: each value is an annotation with motivation `describing`, body
  `{field, value, normalised}`, target the line with `TextQuoteSelector` + `TextPositionSelector`
  and the reading, creator the run or the person, through the one annotation writer
  (`source.extract.exported`).
- **RDF**: the CIDOC-CRM mapping above, through `GET /kg/export/rdf` (`export.rdf-multi-format-with-named-jsonld-context`).
- **EAD / Dublin Core** where a field maps (`catalogue.export-standards`).

### 8. At scale: this Mac, Hugging Face Jobs, a cluster

One run is one job in the one job model (`compute.job.one-state-machine`), its units sharded
(`compute.job.array-by-shard`), failed shards resent alone (`compute.job.sparse-resubmit`), results
landed exactly once (`compute.hpc.results-exactly-once`, `compute.land.never-overwrites`), resumable
after the app quits (`compute.job.survives-the-app-quitting`).

**Pilot first.** Before the whole, the step runs on a sample (the person chooses; 100 units by
default) on this Mac or the chosen place, and reports pages per hour, cost per unit, and the
column accuracy once the person has checked the sample. The Start sheet then states, for the whole:
units, model and place (`ai.where.estimate-names-the-place`), time, cost, and that pages or text
leave the Mac (asked once per project, `ai.where.batch-sends-ask-the-project`). Figures are marked
measured (from the pilot) or estimate.

- **This Mac**: the student or a small model through MLX, throttled, under the one lane model.
- **Hugging Face Jobs**: the worker image, vLLM offline batch per shard, text or images as the
  package (`compute.package.*`), results as Parquet shards.
- **A Slurm cluster (ACENET)**: the same shards as a throttled array under Apptainer, Globus for the
  package, `compute.hpc.*`; nothing here is cluster-specific.

**The table at 41,000 rows**: the dataset query is paged and sorted on the server; the grid fetches
pages by cursor (`library.listing.slim-rows-paged-by-cursor`); review filters are server filters.
What will be measured: query time at 41k and 100k rows with twenty attributes and sources, grid
scroll at those sizes, and the memory of the open table. No figure is claimed until measured.

### 9. Distilling the extraction

Reviewed rows are the training set: for each unit, (reading or image, the questions) → (values,
words, statuses). Only person-checked rows are ground truth; a model-checked row is labelled so
(`distill.scale.check-trust-levels`). The student is a small language model with a LoRA for
question answering with spans, or a span tagger per field where fields are short (both measured in
the first bake-off). It is measured per column on held-out person-checked rows: value accuracy, span
exactness, not-found precision; adopted per column where it clears the bar (`distill.adopt.within-bar`);
then runs first, with the teacher asked only where it is unsure (`distill.cascade.small-first`). Every
accept, correction and rejection in review is an example (`distill.scale.everyday-corrections-are-data`).
The student lives in the project and can be made global (`compute.model.lives-in-project`).

### 10. In the app, MCP and CLI

- **Library**: a folder with a prototype (or a selection) shows its table in Sheet mode: one column
  per field, state per cell, problems per column, the review filters, a column menu (accept all above
  a confidence, run checks, normalise, link). Organise ▸ Extract to a Table starts the step with the
  pilot-first sheet.
- **Inspector** of a row: a Fields section listing each value, its words, the line, who set it, the
  model and confidence, with Accept, Correct, Reject, Not found; the Preview lights the cited words
  (the claim highlighting path, `kg.entity.source.highlights-span`).
- **Prototype editor**: add, rename (rows migrate), retype (values convert or are flagged), reorder,
  options with mappings, the question wording and examples, `entries`, checks; a proposed prototype
  shown for acceptance.
- **MCP and CLI**: generated from the routes (`openapi.mcp.one-tool-per-operation`,
  `openapi.cli.one-command-per-operation`): start a run, its status, the table (the existing dataset
  query), a value's source, accept / set / reject / not-found, link proposals and answers, export.
  No hand-written tool.

### 11. From line segments to things: an inventory, worked through (owner 2026-11-30)

The need, stated generically: a historian holds auction inventories, lists of goods taken from a religious house at
its closing in the late eighteenth century and sold or leased at public auction in a Spanish American city. Two
things are wanted from the same pages: each entry as a row of a table that leaves as a spreadsheet, and a graph of
who bought, sold or leased what, when, where and for how much, every claim tied to the line or the words it came
from. The same must work for another record type (a muster roll turned into rows and people), so nothing below is
about auctions: the auction is the first worked example of sections 1 to 7.

**What the project holds at the start.** Scanned pages with line segments (a line-detection pass has run) and no
reading, no translation and no graph. A page may carry an embedded text layer that is poor or is only a holding
library's watermark; that layer is a reading like any other and is not the one that counts until a person says so
(`source.extract.entries-are-units` reads an entry's text from its lines' counting readings). So the path starts
from lines, and each step cites the step before it:

| Step | What runs | What it writes | What it cites | Built today |
|---|---|---|---|---|
| 1. Read | the recipe's reading step, line by line | a reading on each line segment | the line | built (`ContentRepresentation.segment_id`, `segment_readings.counting_texts`) |
| 2. Cut into entries | the one splitter: a model reads the pages in order and cuts them, with the page kind's rule as a hint where one is given | one entry node per item, with the ordered lines it covers, on one page or several | its lines | built for dated diary entries on one page only (`workflows/tools/diary_entries.py` `split_pages_into_entries`, `metadata.lines`) |
| 3. Fields | Extract to a table over the entry nodes | each field's value on the entry, with status and words | segment, reading, character span | built (`recipes/table.py` `units`, `extract`, `cite`) |
| 4. Things, people and places | Link: an `entity_ref` field's name as written becomes a proposal to join an entity | a link from the row to an entity, a person confirms | the row and its field's span | not built (`structured.link.rows-to-an-entity`) |
| 5. Statements | the statements step, a second reading: it is given the row's fields AND the text the row came from, with as much context as the row needs | one event with its statements (who, what, how disposed of, for how much, when, where) | the row and the lines the words stand on | not built for rows (the statements step reads pages today) |
| 6. Cards | the entity's own fields, declared by its kind, answered from the lines its rows and mentions rest on | values on the entity with status, words and maker | the lines the answer was read from | not built (`../source/attributes-and-prototypes.md`, section 7) |

No step writes a second copy: a row is an entry node, a value is an attribute with its source, a thing is an entity,
a statement is a claim, and a card is the entity's attributes.

**A model cuts the pages into entries (ruled by the owner, 2026-11-30).** The kind of document is not known in
advance, so the cut is a reading, not a rule. The one splitter (the diary tool's, made general) gives a model the
lines of a run of pages in order, with their segment ids, and asks where each entry begins and ends and which lines
are headings. It works across pages: an entry that runs over a page break, a section that continues for several
pages, and a heading on an earlier page that governs the rows after it are all cut in one pass, which is how the
entry over a page break left open by #5601 is handled. A prototype that declares `entries: <child kind>`
(`proto.kind.declared-defaults-for-beneath`) may also declare `split`, a **hint** given to the model and never a
gate: `dated-heading` (the diary's), `item-marker` (each entry opens with a word or sign the prototype lists),
`value-column` (each entry ends at a line whose last token is an amount in the margin). With no kind and no hint the
model still cuts. Every cut is a proposal a person corrects where it is drawn: join two entries, cut one at a line,
move a line to the entry above or below, each one audited action with undo; a corrected cut is kept on a re-run (the
diary splitter already matches entries on a re-run and updates them in place), and the same pages cut by the same
model with the same hint are never cut twice (`kg.names.never-twice`). An entry is one node under the page where it
starts, whose `metadata.lines` name the lines of every page it covers.

**A page's embedded text layer (ruled by the owner, 2026-11-30).** A PDF's own text layer is kept as a reading
that does not count until a person chooses it; a layer that is only a holding library's watermark (the same words
on every page) may be left out of the readings, and is never deleted from the file.

**A heading is not an entry.** Inventories are organised by room, by kind of good or by day of sale ("in the
sacristy", "books", "on the fourth day"). A heading line becomes a `group` entry with no value of its own, and the
entries beneath it inherit its fields through the value cascade (`proto.value.set-inherited-default-empty`): the
room, the day of sale and the officials present are declared `inherits` on the entry's prototype and are stated once.

**Lots and their parts.** One line may hold several things under one price ("six sheets and two tablecloths, 9
pesos") or one large thing listed with its parts (an estate with its house, its trees and its tools). The entry is
the row; the things it lists are each an entity the row points at through a list field, and a thing with parts is one
entity whose parts are entities joined to it by a `part of` link (`kg.card.parts-are-links`). A price belongs to the
row, never divided among the things by Fichero.

**Is a thing listed once an entity? A choice of the setup (ruled by the owner, 2026-11-30).** There is no fixed
rule. The setup plan proposes it from the goal the person described (a project about the things themselves: every
row's thing is an entity with a card; a project about the buyers: only things that recur or that a person picks),
the person accepts or changes it, and within that choice the model may decide item by item, saying why; each such
decision is a proposal like any other link.

**Amounts.** A valuation or a price is a `number` field with a compound unit: the words as written ("3 p 4 r"), the
value in the unit's smallest part, and the unit system the prototype names (a project table: 1 peso = 8 reales, and
any other the project adds). An amount with no unit written inherits the page's or the heading's. Sums are made only
within one unit system and only over values a person accepted or left as proposed and labelled so
(`explore.count.sums-keep-units-apart`). Valuation and sale price are two fields and are never summed together.

**How a thing left, as a value.** `disposal` is a `select` field with the options sold, leased or rented, withheld
from public sale, offered and not sold, not stated, each kept with the source's own words beside it. "Not sold" is a
value the page gives; it is not the status `not_found`, which means the page does not say. Sacred silver withheld
from sale and land let at a yearly rent are ordinary rows with different values in this field, and a lease's price
field carries its period ("per year") as part of the unit.

**People listed among goods are people.** An inventory of this period may list enslaved people beside objects,
with a valuation. A person listed in an inventory is never a thing. The row is kept as what it is, the source's
act, in the source's words; the entity it points at is a **person**, always, with a person's card and a person's
life page; the enslavement is an event the source asserts about that person (who held them, the act, the date, the
words), not a property of the person and not a category of thing; and a count or a sum of things leaves these rows
out unless a view asks for them and says so on its face. The rules, the wording and the practice they follow are
in `../kg/kg-entities-and-statements.md` (section L, "People listed among goods") and `../kg/people-and-lives.md`
("People held in slavery"). A person named only by a given name, an age or a kinship is kept
(`people.record.unnamed-people-are-kept`).

**Rows make statements through a second reading (ruled by the owner, 2026-11-30).** The entry's prototype
declares which fields are the roles of an event:
`event: {kind: sale, roles: {acquirer: buyer, thing: what, price: price, date: day_of_sale, place: place}}`. The
graph is not written from the fields alone. The statements step reads each row a second time, given two things: the
row's fields (with their states) and the original text the row came from, with as much of it as the row needs,
which may be the whole page or several pages (an entry that spans a page break; a heading on an earlier page that
names the day of sale or the room). The fields are an input, not the only source: where the text says more than the
fields hold (a buyer "leaving for Spain", a second party), the step writes that too; where the text and a field
disagree, both are kept and the row is marked for review, and neither is silently preferred. Each statement rests
on the row and on the words it was read from. Statements from proposed fields are proposals, drawn hollow and
labelled, and are never counted with accepted ones. A result is reused: the same row, the same text, the same
fields and the same model and prompt version are never read twice (`kg.names.never-twice`); a corrected cell or a
corrected line makes that row's result stale and only that row is read again.

**The worked example.** A page of kind `inventory page`, whose prototype says `entries: inventory entry`,
and gives the model the hint `split: item-marker` with the marker "Yten". Four of its lines, invented for this spec:

```
line 12   En la sacristia
line 13   Yten seis sabanas de ruan usadas, a doze reales cada una ............... 9 p
line 14   Yten un caliz de plata sobredorada que no se vendio por ser de la yglesia
line 15   Yten una historia en ytaliano, dos tomos, a don N. ..................... 3 p 4 r
line 16   Yten la hacienda de cacao con su casa, que se arrendo a don M. en ...... 200 p cada año
```

| Row (entry) | Lines | what (as written → thing) | categories | qty | price | disposal | acquirer | Statements the second reading writes |
|---|---|---|---|---|---|---|---|---|
| group "En la sacristia" | 12 | | | | | | | none; `room` inherited by the rows beneath |
| 1 | 13 | "seis sabanas de ruan" → six sheets (one entity, quantity 6) | textiles and linens › sheets (were they altar linen, liturgical objects as well) | 6 | 72 r ("9 p") | not stated | not found | one event, kind valuation, with the thing and the amount |
| 2 | 14 | "un caliz de plata sobredorada" → a chalice | religious and sacred objects › chalices | 1 | not found | withheld from public sale ("no se vendio por ser de la yglesia") | | one event, kind withheld, with the thing and the reason as written |
| 3 | 15 | "una historia en ytaliano, dos tomos" → a book | books | 2 volumes | 28 r ("3 p 4 r") | sold | "don N." → a person, proposed | one sale: acquirer, thing, price, the heading's day of sale |
| 4 | 16 | "la hacienda de cacao con su casa" → an estate, with a house as its part | land › estates | 1 | 1600 r per year ("200 p cada año") | leased or rented | "don M." → a person, proposed | one lease: acquirer, thing, yearly rent |

Every cell opens to its line with the cited words lit. The book's card then asks its own questions (author, title
as written, language as written, the work it is a copy of), the chalice's card asks what a sacred object's kind
declares, and the two people's cards collect every row that names them. The same four steps on a muster roll: the
page's kind says `entries: muster entry`, the hint `split: item-marker` on the running number, the fields are name, rank and
remarks, the `entity_ref` is the soldier, and the event is a muster with the soldier and the unit as its roles.

**Set up from a description (ruled by the owner, 2026-11-30).** Nobody should have to assemble the above by hand.
In the Recipe Designer the step "Describe what you want" takes the person's own description of the material and
the aim ("auction inventories; I want each item as a row and to see who bought what") and makes a FULL proposed
setup from it: the recipe's stages in order (read, split and by which rule, fields, link, statements, cards,
export); the kinds of entry and of entity with their fields and the question each field asks; the tree of
categories, made for this project in its own language and from its own material (a Spanish colonial inventory's
tree is not another archive's), with a small library of generic, language-neutral starter trees offered to pick
from and never imposed; the card of each kind; whether a thing listed once becomes an entity; the table's columns;
and the defaults (the unit system, the ways a thing can
leave, which model runs which stage and where). It is shown as a **plan to accept or edit before anything runs**:
every part can be changed, removed or added to, each part says what in the description it rests on or that it is a
default, and what a shipped set already covers is used and named, not rewritten. Until the person accepts, no kind,
no category, no recipe and no reading exists; accepting writes them in one audited action with one undo, as the
person's, with the model that proposed them recorded. This is the ONE stated exception to the rule of 2026-11-21 that a model proposes no classes (ruled by the owner,
2026-11-30), and the one way a model's proposal reaches a tree of categories: whole, in front of the person, before the project has it. After that the tree is the person's and no
run changes it (`../source/attributes-and-prototypes.md`, section 8).

> **Superseded in part, 2026-12-15 (R47 of `../kg/entities-things-and-places.md`).** A run may now ADD a category
> of things when nothing in the project's trees fits and the project's setting allows it (freely, by default;
> only with approval; or never). It is marked as the model's and shown as proposed until a person accepts,
> renames, merges, moves or deletes it. No run renames, moves, merges or deletes a category a person made or
> accepted (`etp.taxonomy.a-model-may-add-a-category-when-nothing-fits`).

**Ways out.** The table of entries is the catalogue table with `rows: entries` (`../ui/catalogue-table.md`); the
spreadsheet is the catalogue workbook with an entries sheet and one sheet per kind of card
(`catalogue-export.md`); counts, the cross-table, the map, the timeline and the network are the Explore set's views
over the same rows and events (`../explore/tables-and-counts.md`, `place.md`, `time.md`, `networks.md`).

## Answers to the issue's questions

1. A step creates nodes of a kind: entry nodes for repeating groups, each with the child prototype;
   a document's kind is proposed, not assigned. A fact about the record is an attribute; a thing that
   recurs across records is an entity, referred to by an `entity_ref`; the Soldier entity comes from
   linking, confirmed by a person.
2. The editor creates, edits and deletes prototypes with typed fields; missing: rename with
   migration, reorder, retype with conversion, option mappings, the question wording, examples,
   repeating groups, checks, and accepting a proposed prototype.
3. Yes, as a proposal from a sample, accepted in the editor.
4. Yes: each answer lands in the prototype's typed column with `cites` filled (segment, reading, span,
   words), status and both confidences; not-found is a status, distinct from empty and from unfilled.
5. The Sheet mode with cell states, the Preview lighting the words, keyboard review, audited
   per-cell and per-column actions, and server-side filters for low confidence and not found.
6. Column checks as above; names and places normalise through the knowledge graph's own lists and
   proposals.
7. One job, sharded, resumable, pilot first, estimate before Start, this Mac / Hugging Face / Slurm;
   query and grid paged on the server, measured before any figure is claimed.
8. CSV with a source column per field, Parquet with a values table, W3C annotations, RDF.

## Behaviors

### Schema (`structured.schema.*`)

- `structured.schema.typed-fields` — **[PARTIAL]** (#5636) a prototype declares typed fields with a
  type from one closed list, options, required and a role. *Built:* `models/prototype_schema.py`
  (`AttributeDecl`, `ATTRIBUTE_TYPES`), inheritance in `models/node_prototypes.py`; pinned by
  `fichero-server/tests/unit/models/test_prototype_schema.py`; `ask`, `label` and `examples` since
  2026-10-10 (`structured.schema.question-wording`). *Not built:* `unit`, `precision`, vocabulary
  mappings, `entity_type`, `not_found`, `check`.
- `structured.schema.question-wording` — **[OK]** each field carries the question a model is
  asked and a person reads, its label, and a few worded examples; the extraction prompt is built from
  them and nothing else. *Built 2026-10-10:* `AttributeDecl.ask`, `label`, `examples` and
  `AttributeDecl.question(key)` (the field's wording, else "What is the <label or key>?") in
  `models/prototype_schema.py`; the prompt and the answer schema in `recipes/table.py` (`prompt`,
  `answer_schema`); pinned by `fichero-server/tests/unit/recipes/test_structured_data_to_spec.py`.
  The prototype editor does not show the wording yet (`structured.schema.editor-complete`).
- `structured.schema.units-and-precision` — **[GAP]** (#5636) a number field declares its unit (fixed,
  or read from the page); a date field its allowed precision; both are kept on the value.
- `structured.schema.vocabulary-with-mapping` — **[GAP]** (#5636) a select field's options may each map
  to an authority term (Getty AAT or a project list); a value outside the vocabulary is a problem,
  not a new option.
- `structured.schema.repeating-groups` — **[GAP]** (#5636) a prototype may declare `entries` (a child
  prototype); extraction makes one entry node per entry under the page, each a row of the child
  prototype, with the lines or region it covers.
- `structured.schema.editor-complete` — **[PARTIAL]** (#5636) the prototype editor adds, renames
  (rows migrate through one audited action), retypes (values convert or are flagged), reorders and
  deletes fields, edits options with mappings, wording, examples, `entries` and checks. *Built:*
  `fichero/fichero/Views/Prototypes/PrototypeEditorSheet.swift` (+ `+Detail`) creates, edits and
  deletes prototypes with typed rows and options; the routes in
  `api/routes/document/classifications.py` are audited, pinned by
  `fichero-server/tests/unit/api/test_routes_classification_ontology_actions.py`. *Not built:* rename
  with migration, reorder, retype with conversion, mappings, wording, examples, entries, checks; the
  sheet itself has no Swift test.
- `structured.schema.proposed-from-a-sample` — **[GAP]** (#5636) a step on a sample of units proposes a
  prototype (fields, types, vocabularies, examples) as a proposal a person accepts or edits; nothing
  is created until accepted.
- `structured.schema.recipes-ship-sets` — **[GAP]** (#5636, #5365) a recipe carries its prototypes;
  the flagship ships service-record, muster-roll with muster-entry, notarial-deed, baptism-entry and
  log-entry.

### Extraction (`structured.extract.*`)

- `structured.extract.step-in-a-recipe` — **[PARTIAL]** (#5636, #4949) "Extract to a table" is a recipe
  step and an Organise verb on a folder or selection, taking a prototype; it is the design of
  `source.job.extract-to-table`. *Built 2026-10-10:* the recipe step: job `extract-to-a-table` (takes the
  reading, settings `model` and `prototype`) has a Start card, `table` (`recipes/start.py`; a step with no
  text model is skipped with "choose-model", one naming no prototype is skipped and says so), run by the
  recipe runner (`recipes/runner.py` `_run_table`) over the pages and the live entries under them whose
  kind is the prototype or one under it (`recipes/table.py` `units`); the step's account (`table`) counts
  units, asked, without text, values, not found, refused, kept, unanchored and failed, and
  `table_refusals` names each refusal; pinned by
  `fichero-server/tests/unit/recipes/test_structured_data_to_spec.py`. *Not built:* the Organise verb on
  a folder or selection; setup does not offer a prototype for the step (no model card names the job, so
  an assembled recipe's step waits for a chosen model), and a re-run asks every unit again.
- `structured.extract.text-first-then-image` — **[PARTIAL]** (#5636) the input is the unit's tied reading
  with line ids when its CER is at or under the project's bar; otherwise the image for a vision
  model; the choice is recorded on each value's source. *Built 2026-10-10:* the text: a page's derived
  text (`page_content`, re-derived once if stale, `page_text_cache.ensure_current`), an entry's text read
  from its lines; the source records `input` (which text, and `cer: null` with why). *Not built:* the
  project's CER bar (no per-project error-rate bar exists; the text is used unmeasured, ruled provisional on
  #5636) and the image route for a vision model: a unit with no text is not asked and is counted
  (`without_text`).
- `structured.extract.schema-constrained` — **[OK]** one call per unit asks every field; the
  answer is validated against a Pydantic model generated from the prototype (value, words, status,
  confidence per field), constrained where the runtime can, re-asked once otherwise, refused loudly
  after that. *Built 2026-10-10:* `recipes/table.py` (`answer_schema`, one `FieldAnswer` per field under
  its key; the call is `llm.chat_structured_with_fallback`, constrained decoding, the same model re-asked
  once, then the unit fails loudly on the step); each value is then checked against its field's type
  (`checked`: number, date, select, multi-select, checkbox, rating, url, text) and a wrong type is refused
  for that field alone, the unit's other answers landing; `geo`, `media`, `document_ref` and `claim_ref`
  fields are not asked. Pinned by `fichero-server/tests/unit/recipes/test_structured_data_to_spec.py`.
- `structured.extract.lands-on-attributes` — **[OK]** answers land as the node's typed
  attribute values through `attribute_sources.write_from_run`, never as an artifact alone; a person's
  value is never overwritten. *Built 2026-10-10:* `attribute_sources.write_answers_from_run`, the unit's
  answers in one save, through the same `machine_may_set` rule; an `entity_ref` answer is the name as
  written, `unlinked` (no entity is made, ruled provisional on #5636); pinned by
  `fichero-server/tests/unit/recipes/test_structured_data_to_spec.py`.
- `structured.extract.not-found-is-a-status` — **[PARTIAL]** (#5636) not found, illegible and ambiguous
  are statuses on the value, distinct from an empty value and from a field nobody filled; counts,
  filters and exports keep them apart. *Built 2026-10-10:* the status on the attribute's source with no
  value (a value an earlier run set is taken away), counted on the step's account; pinned by
  `fichero-server/tests/unit/recipes/test_structured_data_to_spec.py`. *Not built:* the dataset query's
  counts and filters, and the exports.

### Citation (`structured.cite.*`)

- `structured.cite.value-names-its-words` — **[PARTIAL]** (#5636, #5600) every machine value's source
  carries `cites` = segment, reading, character span and the words, found exactly or by the closest
  real span (labelled fuzzy); a value whose words are not on the page is kept with `anchor: none`
  and a reason and is reviewed first. *Built 2026-10-10:* `recipes/table.py` `cite`: the words found
  exactly, else by `extractors._fuzzy_anchor` (`anchor: fuzzy`, the model's words kept), on the line
  through `tie_text.line_spans` and `extractors.line_anchor` (segment, reading, span in the line); an
  entry's words on its page's lines, its own first; words not found keep the value with `anchor: none`
  and why; pinned by `fichero-server/tests/unit/recipes/test_structured_data_to_spec.py`. *Not built:*
  "reviewed first" (no review queue yet, `structured.review.filters`).
- `structured.cite.value-records-its-maker` — **[PARTIAL]** (#5636, #5600) each value says who set it:
  a person, or a run with its step, model and answer. *Built:* `workflows/attribute_sources.py`;
  pinned by `fichero-server/tests/unit/workflows/test_attributes_cite.py`; since 2026-10-10 a table
  value's source also carries the run, step, provider, model, method, input, status, the model's
  self-reported confidence (`confidence_said`, kept, never acted on) and the anchor, pinned by
  `fichero-server/tests/unit/recipes/test_structured_data_to_spec.py`. *Not built:* the calibrated
  confidence, and the source on the effective-attributes response.
- `structured.cite.words-lit-in-preview` — **[GAP]** (#5636) selecting a cell opens its page in the
  Preview with the cited words lit and the Inspector showing the words, line, model and confidence,
  through the one anchor path the claim inspector uses.

### Review (`structured.review.*`)

- `structured.review.two-confidences` — **[GAP]** (#5636) a value keeps the model's self-report and a
  calibrated confidence from agreement and from the column's checked rows; thresholds use only the
  calibrated one; a column says whether it is calibrated.
- `structured.review.keyboard-column` — **[GAP]** (#5636) a column is reviewed from the keyboard:
  Down, Return accepts, typing corrects, X rejects, N not-found, Shift-Return accepts above a
  confidence to the column's end.
- `structured.review.one-action-per-answer` — **[GAP]** (#5636) accept, set, reject and not-found are
  audited actions, each undone as one; a batch accept is one action with one undo; a person's value
  outranks a run's and no later run proposes over it.
- `structured.review.filters` — **[GAP]** (#5636) low confidence, not found, unanchored, out of
  vocabulary, failed check and disagreeing readings are server filters on the dataset query.
- `structured.review.no-silent-threshold` — **[GAP]** (#5636) no value is accepted by itself until a
  person sets a threshold for that column after seeing a checked sample's accuracy at that level.
- `structured.review.column-checks` — **[GAP]** (#5636) type, range, vocabulary, pattern and
  cross-field checks run on write and on demand; a failure is a counted, filterable problem on the
  cell and never changes the value.

### Normalisation and linking (`structured.normalise.*`, `structured.link.*`)

- `structured.normalise.keeps-the-words` — **[GAP]** (#5636) a value holds the words, the value and
  its normalised form; normalising again changes only the third.
- `structured.normalise.dates-places-names` — **[GAP]** (#5636, #5380) dates normalise through the one
  date parser with precision; places to the project gazetteer; names to the project name list;
  never a second mechanism.
- `structured.link.rows-to-an-entity` — **[GAP]** (#5636) Link proposes that rows across documents
  are one entity, blocked on name and scored on birthplace, birth year or age, identifiers, unit
  and dates, with evidence for and against; a person confirms, rejects or splits; a confirmed link
  fills the row's `entity_ref` and is a claim with the rows as evidence, undoable.
- `structured.link.identifiers-propose-never-merge` — **[GAP]** (#5636) an exact match on an
  identifier field is a strong candidate, never an automatic merge.
- `structured.link.entity-lists-its-records` — **[GAP]** (#5636, #5032) an entity's page lists the
  rows linked to it in date order with how each was linked.

### Export (`structured.export.*`)

- `structured.export.csv-source-per-field` — **[GAP]** (#5636) CSV has, beside each field, a source
  column with document, page, segment, words, by, confidence and status; a switch exports confirmed
  values only.
- `structured.export.parquet-values-table` — **[PARTIAL]** (#5636, #5603) Parquet carries every value
  with its anchor, status, confidences, normalised form and run. *Built:* the document rows carry
  `prototype` and `attribute_values` with who set each (`export_service.py`, `POST /api/export/parquet`);
  pinned by `fichero-server/tests/unit/core/test_export_reads_the_record.py`. *Not built:*
  `attribute_values.parquet` with anchor columns, status and confidences; the Hugging Face bundle.
- `structured.export.w3c-annotations` — **[GAP]** (#5636) each value exports as a `describing`
  annotation on its line with text selectors, through the one annotation writer; the IIIF manifest
  lists them.
- `structured.export.rdf-cidoc` — **[GAP]** (#5636) the table exports to RDF with the CIDOC-CRM
  mapping (document, person, activity, place, time-span, `P70 documents`).

### Scale (`structured.scale.*`)

- `structured.scale.pilot-first` — **[GAP]** (#5636) a run starts with a sample the person chooses;
  its measured pages per hour, cost per unit and, once checked, column accuracy feed the estimate
  for the whole.
- `structured.scale.estimate-before-start` — **[GAP]** (#5636, #4951) Start states units, model and
  place, time, cost and whether text or pages leave the Mac, each marked measured or estimate; the
  egress gate is asked once per project.
- `structured.scale.one-job-sharded` — **[GAP]** (#5636, #5240) a run is one job in the one job model,
  sharded, failed shards resent alone, landed exactly once, resumed after the app quits.
- `structured.scale.three-places` — **[GAP]** (#5636, #5642) the same step runs on this Mac (MLX,
  throttled), on Hugging Face Jobs (vLLM batch per shard) and on a Slurm cluster (array under
  Apptainer, Globus transfer); nothing is cluster-specific.
- `structured.scale.table-paged` — **[PARTIAL]** (#5636, #5260) the table and its filters are served
  paged and sorted by the engine at any size. *Built:* `api/routes/document/dataset.py`,
  `db/dataset_query.py`; pinned by `fichero-server/tests/unit/api/test_dataset_query.py`. *Not
  built:* source and status columns in the query, the review filters, cursor paging in the grid, and
  a measurement at 41k and 100k rows with twenty attributes.

### Distillation (`structured.distil.*`)

- `structured.distil.reviewed-rows-are-the-set` — **[GAP]** (#5636, #5404) person-checked rows form
  the training and held-out sets, split by document, trust level recorded; a model-checked row is
  labelled so.
- `structured.distil.student-per-column-bar` — **[GAP]** (#5636, #5337) the student is measured per
  column (value accuracy, span exactness, not-found precision) on held-out rows and adopted only for
  the columns where it clears the bar.
- `structured.distil.student-first-teacher-when-unsure` — **[GAP]** (#5636, #5338) an adopted
  student runs first; the teacher is asked only for values under the calibrated confidence.

### Surfaces (`structured.app.*`, `structured.mcp-cli.*`)

- `structured.app.sheet-over-a-folder` — **[PARTIAL]** (#5636) a folder with a prototype shows its
  table in Sheet mode, one column per field. *Built:* `fichero/fichero/Views/Library/ViewModes/Dataset/Grid/DatasetGridView.swift`
  over the dataset query; pinned by `fichero/Tests/Unit/general/Services/DatasetModeStoreFilterTests.swift`
  and `DatasetPageDecodeTests.swift`. *Not built:* cell states, problems per column, the review
  filters, the column menu, Organise ▸ Extract to a Table.
- `structured.app.inspector-fields` — **[GAP]** (#5636) a row's Inspector lists each value with its
  words, line, maker, model and confidence, and Accept, Correct, Reject, Not found.
- `structured.mcp-cli.generated` — **[GAP]** (#5636, #5453) every route of this spec (run, status,
  value source, accept / set / reject / not-found, link proposals and answers, export) is an MCP tool
  and a CLI command generated from OpenAPI; none is hand-written.

### Entries from lines, and rows that make statements (`structured.entry.*`, `structured.claims.*`; owner 2026-11-30)

- `structured.entry.model-cuts-pages-with-the-kinds-rule-as-a-hint` — **[PARTIAL]** (#5636, #5467, #5601 → #NEW-1) the
  one splitter gives a model the lines of a run of pages in order and takes back the entries (first and last line of
  each, across pages) and the heading lines; a page kind's `split` rule (`dated-heading`, `item-marker` with its
  markers, `value-column`) is passed to the model as a hint and the cut never fails for want of one; a heading line
  becomes a `group` entry whose inheriting fields reach the entries beneath it, on later pages too; each cut is a
  proposal; the same pages, model, prompt version and hint are not cut twice. *Built:* the splitter for dated diary
  entries on one page, one child node per entry with `node_kind="entry"`, a region and the entry's prototype
  (`workflows/tools/diary_entries.py` `split_pages_into_entries`), and the table step reading entries under a page
  (`recipes/table.py` `units`). *Not built:* a cut over several pages, `split` on a declaration, group entries, the
  no-rerun check. *Test (to write):* test_entries_cut_by_a_model.py (a stub model; an inventory run of three pages
  with an entry over a break and a heading on the first page, and a muster page as the second record type, each cut
  with and without a hint).
- `structured.entry.embedded-text-layer-counts-only-when-chosen` — **[GAP]** (#5636 → #NEW-1) a PDF's embedded text
  layer is imported as a reading that does not count; it counts only when a person chooses it for a page or a
  folder; a layer whose text repeats on every page of a file is offered as a watermark to leave out of the readings,
  one audited action, the file untouched; the splitter and the table step read counting readings only.
  *Test (to write):* test_embedded_text_layer.py.
- `structured.entry.cites-its-lines-in-order` — **[PARTIAL]** (#5601 → #NEW-1) an entry names the line segments it
  covers, in reading order, across a page break when it runs over one, and its text is read from those lines'
  counting readings, so a corrected line is the entry's text with no re-run; a page that has lines and no reading
  is not split and the step's account counts it as waiting for a reading. *Built:* `metadata.lines` and the text read
  from the lines (`diary_entries.with_texts_read_from_lines`), pinned by
  `fichero-server/tests/unit/workflows/test_entries_over_lines_5601.py`. *Not built:* an entry over two pages; the
  count of pages waiting for a reading.
- `structured.entry.split-is-corrected-by-hand` — **[GAP]** (#5636 → #NEW-2) joining two entries, cutting one at a
  line and moving a line to the entry above or below are each one audited action with one undo; the entry's fields
  whose cited words left it are marked for review and never silently kept; a re-run of the splitter keeps a
  person's cut. *Test (to write):* test_entry_split_corrections.py.
- `structured.schema.amount-with-compound-units` — **[GAP]** (#5636, #5546 → #NEW-3) a `number` field may name a unit
  system (a project table of units and their ratios, such as 1 peso = 8 reales); the value keeps the words as
  written, the amount in the system's smallest unit and a period where the page gives one ("per year"); an amount
  with no unit written takes the nearest heading's; an amount whose unit is not in the table is a problem on the
  cell, never a guess. Extends `structured.schema.units-and-precision`. *Test (to write):* test_amount_units.py.
- `structured.entry.disposal-is-a-value` — **[GAP]** (#5636 → #NEW-3) how a thing left the inventory (sold, leased or
  rented, withheld from public sale, offered and not sold, not stated) is a `select` value with the source's words
  beside it, distinct from the status `not_found`; the options ship with the inventory set and a project edits its
  own copy. *Test (to write):* test_disposal_is_a_value.py (a "was not sold" line gives the value and its words; a
  line that says nothing gives `not stated`; neither is `not_found`).
- `structured.schema.inventory-set-ships` — **[GAP]** (#5636, #5365 → #NEW-3) a recipe ships `inventory-page`
  (`entries: inventory-entry`, `split: item-marker`), `inventory-entry` (what, quantity, material, valuation, price,
  disposal, acquirer, day of sale, room, lot, note) and its event mapping, beside the sets of
  `structured.schema.recipes-ship-sets`; a project edits a copy (`proto.template.edit-copies-a-builtin`).
  *Test (to write):* test_shipped_inventory_set.py.
- `structured.link.entry-fields-name-cards` — **[GAP]** (#5636 → #NEW-6) an `entity_ref` field of a row (the thing,
  the acquirer, the place) holds the words as written and a link to an entity, proposed by the linking rules of
  `structured.link.rows-to-an-entity` and decided by a person; a list field holds several; the row never creates an
  entity by itself, and an unlinked name stays a name as written. Whether a thing listed once becomes an entity
  is the setup's choice (`structured.setup.described-makes-a-full-plan`), stored on the project and changeable;
  within it a model may propose item by item with its reason, and nothing it proposes counts until accepted.
  *Test (to write):* test_entry_fields_link_to_entities.py.
- `structured.claims.second-reading-takes-fields-and-text` — **[GAP]** (#5636, #5032 → #NEW-6) a prototype may declare
  an `event` mapping (the event's kind and which fields fill which roles); the statements step reads each row with
  the row's fields and their states AND the text the row came from, widened to the page or to the several pages the
  row depends on (its own lines over a break, the headings that govern it); it writes one event with its statements,
  each resting on the row and on the words read; what the text adds beyond the fields is written; a disagreement
  between the text and a field keeps both and marks the row for review; statements from proposed fields are
  proposals, hollow and labelled, in no count with accepted ones; a result for the same row, text, fields, model and
  prompt version is reused and never run again, and a corrected cell or line makes only that row stale; a rejected
  or cleared cell withdraws what rested on it in the same action. *Test (to write):* test_rows_second_reading.py
  (the four-row fixture gives a valuation, a withheld, a sale and a lease; a heading on an earlier page gives the
  day; a second run makes no model call; editing the price re-reads one row; undo restores both).
- `structured.names.transcribe-a-table` — **[GAP]** (#5636 → #NEW-17) the recipe step tool that transcribes a table
  drawn on the page into CSV is named "Transcribe a Table" everywhere a person reads it (it was "Extract Table"),
  as a Tool of a Step in the Recipe, Step, Tool words; "Extract to a Table" is this spec's step alone; the preset's
  key and saved recipes keep working. Code today: `resources/default_workflows/extract_table.json`,
  `workflows/tools/table_extract.py`. *Test (to write):* test_transcribe_a_table_name.py.

- `structured.entry.prototypes-for-sale-accounts-inventory-letter` — **[GAP]** (#8364, #5636) the shipped prototypes
  include four folder kinds: an auction record (lot, item, appraised value, buyer, price paid, date, notary,
  witnesses), an accounts entry (date, payer or payee, concept, amount, currency, folio), an inventory line (item,
  quantity, weight or measure, condition, place) and a letter (sender, recipient, date, place); the engine's
  `document_prototype` list gains the sale, the ledger and the inventory. The kind of each folder is proposed
  (find-documents does proposals) and a person accepts; a model fills the fields one row per record, read across
  pages, every cell citing its words; the person reviews a column at a time; rows link to entities. A prototype and
  record command group exists in the CLI. Found: all 543 nodes with `prototype_key` null, one node with any attribute,
  no prototype command group, so amounts, buyers and prices on the sale and accounts pages are held nowhere. *Test (to
  write):* test_folder_kind_prototypes.py (a sale folder of two pages proposes the auction kind; accepting it fills
  one row per lot with cited cells and entity links; the CLI lists the four prototypes).

### Setup from a description (`structured.setup.*`; ruled by the owner, 2026-11-30)

- `structured.setup.described-makes-a-full-plan` — **[GAP]** (#5636 → #NEW-15) one route takes a description in the
  person's words (and, where they allow it, a sample of the project's pages) and returns one proposed setup and
  writes nothing: the recipe's stages in order with the split rule; the kinds of entry and of entity, each with its
  fields, types and questions; the trees of categories, of things and where the goal needs them of people, proposed
  in the project's language from its own material, with the generic starter trees it could pick instead listed
  beside (none is applied unasked); the card fields of each kind; whether a thing listed once becomes an entity;
  the table's columns; the defaults (unit system, the options of each list, the model and place of each stage). Each part names the words
  of the description it rests on or is marked a default; a part a shipped set covers reuses that set by key and
  lists only its differences; what the description leaves open is returned as a question, never filled silently.
  The description leaves this Mac only through the one egress gate (`ai.where.one-egress-gate`). The Recipe
  Designer spec has no such step today (`recipe-designer.md`, section 4c points here).
  *Test (to write):* test_setup_plan_from_description.py (a stub model; an inventory description gives the six
  stages, two entry kinds, a tree and a card per kind; the database is unchanged after the call).
- `structured.setup.plan-is-accepted-or-edited-before-anything-runs` — **[GAP]** (#5636 → #NEW-16) the Recipe
  Designer shows the proposed setup as a plan: stages, kinds and fields, the tree, the cards and the columns, each
  editable, removable and addable in place, with what it rests on; nothing runs and nothing is created while it is
  shown; Accept writes the kinds, the tree and the recipe in one audited action with one undo, each recorded as
  accepted by the person from a proposal by the named model; Cancel leaves the project as it was; a plan can be
  asked for again with a changed description, and a project that already has a setup is shown the differences and
  never overwritten. *Test (to write):* test_setup_plan_accept.py (accept then undo restores an empty project; a
  second plan on a project with a setup changes nothing until accepted), SetupPlanViewTests.swift.

## Build order

This build order covers the path of section 11 only (owner 2026-11-30): an inventory from line segments to rows,
things, statements, cards and the views. It reuses what is built (the splitter, the table step, attribute sources,
the prototype resolvers, the dataset query, the catalogue workbook, the claim and entity records) and adds no second
store. Lines of other specs built here are cited, not copied; their text and tags stay where they are. Stage 6
places this spec's earlier behaviours (sections 1 to 10), one step per group of lines, after the path of section 11.

### Stage 1 — Rows from lines (engine)

#### Step 1.1 — A model cuts a run of pages into entries, the kind's rule a hint; an entry cites its lines in order
- Behaviours: `structured.entry.model-cuts-pages-with-the-kinds-rule-as-a-hint`, `structured.entry.cites-its-lines-in-order`, `structured.entry.embedded-text-layer-counts-only-when-chosen`, `structured.schema.repeating-groups`
- Tests: test_entries_cut_by_a_model.py, test_embedded_text_layer.py (to write), fichero-server/tests/unit/workflows/test_entries_over_lines_5601.py
- Size: M

#### Step 1.2 — A split corrected by hand: join, cut, move a line
- Behaviours: `structured.entry.split-is-corrected-by-hand`
- Tests: test_entry_split_corrections.py (to write)
- Depends on: 1.1
- Size: S

#### Step 1.3 — Amounts with compound units, how a thing left, and the shipped inventory set
- Behaviours: `structured.schema.amount-with-compound-units`, `structured.entry.disposal-is-a-value`, `structured.schema.inventory-set-ships`
- Tests: test_amount_units.py, test_disposal_is_a_value.py, test_shipped_inventory_set.py (to write)
- Depends on: 1.1
- Size: M

#### Step 1.4 — "Extract Table" is named "Transcribe a Table"
- Behaviours: `structured.names.transcribe-a-table`
- Tests: test_transcribe_a_table_name.py (to write)
- Size: S

### Stage 2 — Cards: the prototype on an entity (engine)

#### Step 2.1 — An entity carries a kind and fields through the one resolver; things and works are kinds
- Behaviours: `proto.entity.card-is-the-prototype-on-an-entity`, `proto.entity.values-and-sources-as-on-a-node`, `kg.card.kinds-reach-things-and-works`
- Tests: test_entity_card_prototype.py, test_entity_card_values_and_sources.py, test_entity_kinds_things_and_works.py (to write)
- Size: M

#### Step 2.2 — The taxonomy is a tree of kinds; a person is never under a thing
- Behaviours: `proto.taxonomy.is-the-prototype-tree`, `proto.taxonomy.edits-keep-what-rests-on-them`, `proto.taxonomy.category-is-proposed-and-a-person-accepts`, `ontology.things.categories-are-the-historians`, `kg.card.person-is-never-under-thing`
- Tests: test_taxonomy_is_the_prototype_tree.py, test_category_proposals.py, test_person_never_under_thing.py, test_taxonomy_actions.py
- Built: `models/entity_taxonomy.py` (the closed kinds, the memberships and their counts), `actions/taxonomy.py` (set kinds, propose, decide, restore: audited and undoable). Read and written at `GET /api/taxonomy/kinds`, `GET /api/taxonomy/trees/{tree}` (a tree with its accepted, beneath and proposed counts), `PUT /api/taxonomy/entities/{entity_id}/kinds`, `POST /api/taxonomy/entities/{entity_id}/memberships` and `POST /api/taxonomy/entities/{entity_id}/memberships/decision`; `GET /api/taxonomy/starter-trees` lists the shipped starter trees (`knowledge/starter_trees.py`, offered and copied only when a person asks), `POST /api/taxonomy/starter-trees/{tree_id}/import` copies one through the audited `classification.create`, and `POST /api/taxonomy/category-decision` (body: `category_key`, `accept`) accepts or rejects every proposal in a category and beneath it. Not built: a gate on a model's kinds and categories in extraction (nothing in extraction proposes a membership yet), a merge of two categories as one audited action. The trees are made and edited through `/api/classifications` (dimensions `thing_category`, `person_category`; a run's or the agent's account is refused there). The app reaches them in Step 4.1.
- Depends on: 2.1
- Size: M

#### Step 2.3 — Rows link to cards, and the second reading makes their statements
- Behaviours: `structured.link.entry-fields-name-cards`, `structured.claims.second-reading-takes-fields-and-text`, `kg.card.transaction-is-an-event-with-roles`
- Tests: test_entry_fields_link_to_entities.py, test_rows_second_reading.py (to write)
- Depends on: 1.3, 2.1
- Size: M

#### Step 2.4 — A card's questions are answered from the entity's own evidence
- Behaviours: `proto.entity.questions-answered-from-the-evidence`, `kg.confidence.card-answer`, `people.card.heads-the-life-page`
- Tests: test_card_questions_from_evidence.py, test_card_answer_confidence.py, test_life_page_carries_the_card.py (to write)
- Depends on: 2.3
- Size: M

#### Step 2.5 — Books: the copy, the work and the title as written; parts as links
- Behaviours: `kg.card.book-copy-and-work`, `kg.card.parts-are-links`
- Tests: test_book_copy_and_work.py, test_parts_are_links.py (to write)
- Depends on: 2.2
- Size: S

#### Step 2.6 — Several categories on one entity; trees about people, labelled whose; memberships as training rows; starter trees offered
- Behaviours: `proto.taxonomy.several-categories-fields-merged`, `proto.taxonomy.trees-about-people-say-whose`, `proto.taxonomy.accepted-memberships-are-training-rows`, `proto.taxonomy.starter-trees-are-offered-never-imposed`
- Tests: test_several_categories.py, test_people_categories_say_whose.py, test_membership_training_rows.py, test_starter_trees_offered.py (to write)
- Depends on: 2.2
- Size: M

#### Step 2.7 — A person held in slavery: the enslavement is an event the source asserts; person-first wording; no value summed with goods
- Behaviours: `kg.card.enslavement-is-an-event-the-source-asserts`, `kg.card.person-first-wording-in-every-view-and-export`, `people.care.a-person-held-in-slavery-keeps-their-own-life`, `people.card.label-is-the-sources-or-the-researchers`
- Tests: test_enslavement_is_an_event.py, test_person_first_wording.py, test_person_keeps_their_life.py, test_label_says_whose.py (to write)
- Depends on: 2.2, 2.3
- Size: M

#### Step 2.8 — Prototypes for the sale, accounts, inventory and letter folders (#8364)
- Behaviours: `structured.entry.prototypes-for-sale-accounts-inventory-letter`
- Tests: test_folder_kind_prototypes.py (to write)
- Depends on: 2.1
- Size: M

### Stage 3 — Tables, counts and the spreadsheet (engine)

#### Step 3.1 — Entries and cards as rows of the one table; counts by category and sums by unit
- Behaviours: `catalogue.table.rows-are-entries-or-cards`, `kg.tables.entity-columns-from-the-card`, `explore.count.by-category-rolls-up`, `explore.count.sums-keep-units-apart`
- Tests: test_dataset_query_entries_and_cards.py, test_counts_by_category.py, test_sums_by_unit.py (to write)
- Depends on: 2.2
- Size: M

#### Step 3.2 — The workbook gains an entries sheet and a sheet per kind of card, each cell with its source
- Behaviours: `catalogue.export.entries-and-card-sheets`, `structured.export.csv-source-per-field`
- Tests: test_workbook_entries_and_cards.py (to write)
- Depends on: 3.1
- Size: M

#### Step 3.3 — Questions about people as counted tables; the cross-table; words against categories
- Behaviours: `people.card.counts-are-over-answers-with-their-state`, `explore.count.cross-table-of-two-fields`, `terms.things.words-and-categories-are-shown-against-each-other`
- Tests: test_people_card_counts.py, test_cross_table.py, test_words_against_categories.py (to write)
- Depends on: 2.4, 3.1
- Size: S

### Stage 4 — The views (app, each on a route of stages 1 to 3)

#### Step 4.1 — The card in the Inspector and at the head of the life page; the taxonomy browser
- Behaviours: `kg.card.shown-and-edited-where-the-entity-is`, `proto.taxonomy.browser-is-a-table-with-counts`
- Tests: EntityCardSectionTests.swift, TaxonomyBrowserTests.swift
- What the person sees: the menu command Page and Project > Categories… opens a sheet over the Library with a table of the project's categories (a switch between things and people), each at its depth with the count in it, the count with those beneath it, and the count only proposed (`Views/Library/Taxonomy/TaxonomyBrowserView.swift`, rows from `TaxonomyTable`); a retired category carries the word "(retired)", not only a muted colour. While the rows load it shows a progress indicator; with no categories it says "No categories yet…"; if the read fails it says the categories could not be read. Not built: choosing a category to see its members, accepting or rejecting from the table, editing the tree there. Not verified: the Swift builds and tests were red on the base here, so the view has not been compiled.
- Depends on: 2.4, 3.1
- Size: M

#### Step 4.2 — The network joined by a transaction, and transactions along time
- Behaviours: `explore.network.joined-by-a-transaction`, `explore.time.transactions-along-time`
- Tests: test_network_edge_rule_transaction.py, TransactionTimelineTests.swift (to write)
- Depends on: 2.3
- Size: M

Historical maps (a place put on a historical map by hand, the historical map as a ground, two grounds with one
selection) are built in `maps-and-georeference.md`'s Build order, Stage 5, which owns every map step.

### Stage 5 — Set up from a description

#### Step 5.1 — The plan route: a full proposed setup from a description, writing nothing
- Behaviours: `structured.setup.described-makes-a-full-plan`
- Tests: test_setup_plan_from_description.py (to write)
- Depends on: 1.3, 2.2
- Size: M

#### Step 5.2 — The plan in the Recipe Designer: edit, accept as one action, or cancel
- Behaviours: `structured.setup.plan-is-accepted-or-edited-before-anything-runs`
- Tests: test_setup_plan_accept.py, SetupPlanViewTests.swift (to write)
- Depends on: 5.1
- Size: M

### Stage 6 — The earlier design (sections 1 to 10)

#### Step 6.1 — Typed fields with units, precision and a vocabulary; the schema editor complete (#5636)
- Behaviours: `structured.schema.typed-fields`, `structured.schema.units-and-precision`, `structured.schema.vocabulary-with-mapping`, `structured.schema.editor-complete`
- Tests: test_structured_data_to_spec.py (to write)
- Depends on: 1.3
- Size: M

#### Step 6.2 — A schema proposed from a sample; recipes ship sets (#5636)
- Behaviours: `structured.schema.proposed-from-a-sample`, `structured.schema.recipes-ship-sets`
- Tests: test_structured_data_to_spec.py (to write)
- Depends on: 6.1
- Size: M

#### Step 6.3 — The extraction step in a recipe: text first, then the image; not found is a status (#5636)
- Behaviours: `structured.extract.step-in-a-recipe`, `structured.extract.text-first-then-image`, `structured.extract.not-found-is-a-status`
- Tests: test_structured_data_to_spec.py (to write), test_structured_known_answer.py (to write)
- Depends on: 6.1
- Size: M

#### Step 6.4 — A value names its words and its maker; the words lit in the preview (#5636)
- Behaviours: `structured.cite.value-names-its-words`, `structured.cite.value-records-its-maker`, `structured.cite.words-lit-in-preview`
- Tests: test_structured_data_to_spec.py (to write), StructuredReviewTests.swift (to write)
- Depends on: 6.3
- Size: M

#### Step 6.5 — Review by column: two confidences, the keyboard, one action per answer (#5636)
- Behaviours: `structured.review.two-confidences`, `structured.review.keyboard-column`, `structured.review.one-action-per-answer`
- Tests: test_structured_data_to_spec.py (to write), StructuredReviewTests.swift (to write)
- Depends on: 6.4
- Size: M

#### Step 6.6 — Review filters, no silent threshold, column checks (#5636)
- Behaviours: `structured.review.filters`, `structured.review.no-silent-threshold`, `structured.review.column-checks`
- Tests: test_structured_data_to_spec.py (to write), StructuredReviewTests.swift (to write)
- Depends on: 6.5
- Size: M

#### Step 6.7 — Normalised values keep the words; rows link to an entity, proposed, never merged (#5636)
- Behaviours: `structured.normalise.keeps-the-words`, `structured.normalise.dates-places-names`, `structured.link.rows-to-an-entity`, `structured.link.identifiers-propose-never-merge`, `structured.link.entity-lists-its-records`
- Tests: test_structured_data_to_spec.py (to write)
- Depends on: 6.4, 2.3
- Size: M

#### Step 6.8 — Parquet, W3C annotations and RDF out (#5636)
- Behaviours: `structured.export.parquet-values-table`, `structured.export.w3c-annotations`, `structured.export.rdf-cidoc`
- Tests: test_structured_data_to_spec.py (to write)
- Depends on: 6.4, 3.2
- Size: M

#### Step 6.9 — Scale: a pilot first, an estimate before start, one sharded job, three places, a paged table (#5636)
- Behaviours: `structured.scale.pilot-first`, `structured.scale.estimate-before-start`, `structured.scale.one-job-sharded`, `structured.scale.three-places`, `structured.scale.table-paged`
- Tests: test_structured_table_scale.py (to write)
- Depends on: 6.3
- Size: M

#### Step 6.10 — Reviewed rows distil a student, measured per column, the teacher asked when it is unsure (#5636)
- Behaviours: `structured.distil.reviewed-rows-are-the-set`, `structured.distil.student-per-column-bar`, `structured.distil.student-first-teacher-when-unsure`
- Tests: test_structured_data_to_spec.py (to write)
- Depends on: 6.5
- Size: M

#### Step 6.11 — The sheet over a folder, the Inspector's fields, and the generated tools and commands (#5636)
- Behaviours: `structured.app.sheet-over-a-folder`, `structured.app.inspector-fields`, `structured.mcp-cli.generated`
- Tests: StructuredReviewTests.swift (to write), fichero-mcp/tests/test_mcp_generated.py
- Depends on: 6.5
- Size: M

## Test matrix

| Leg | This surface? | Pins | File |
|---|---|---|---|
| Backend (pytest) | y | schema additions; entries as nodes; one unit through the real runner with a stub model landing cited values; not-found; checks; review actions and undo; filters; CSV and Parquet with sources; annotations | to be written: `test_structured_data_to_spec.py` |
| Backend, known answer | y | a synthetic box of attestation papers and one muster roll with a known table; column accuracy and span exactness reported | to be written: `test_structured_known_answer.py` |
| Load (#4634) | y | dataset query with sources at 41k and 100k rows, twenty fields, timed | to be written: `test_structured_table_scale.py` |
| MCP / CLI | y | the generated tools and commands for run, review and export | `fichero-mcp/tests/test_mcp_generated.py`, `fichero-cli/tests/` |
| Swift unit | y | cell state, keyboard review model, column problems | to be written: `StructuredReviewTests.swift` |
| Click-around (Mac) | y | select a cell → words lit → Return accepts → undo | `fichero/Tests/UI/` |

Fixtures: a synthetic set with a known answer first; then a real box the maintainer names, broken down
by a person.

## Decisions

- undated: Decision with no spec home or a partial one: Structured data through prototypes and attributes; a first draft with new record types was rejected (deleted datasets-and-records-spec.md, b6e91e7476). Not verified that the rejection is recorded. After 1.0. (moved from the master plan of 2026-11-28, §15.1 row 10, #8514)
- 2026-12-11 manager (#7493): Entity-taxonomy holds structured-data.md Steps 2.1, 2.2, 2.5 and 2.6 early (all Fichero Server work on the resolver of attributes-and-prototypes.md Steps 1.1 to 1.3). Kept later: Stage 1 and Steps 2.3, 2.4, 2.7 (need entries cut from lines by a model run as a recipe step) and Stages 3 and 4 (need those entries and Step 2.4). (moved from the old build order, §Milestone audit (2026-12-03), #8514)
- 2026-12-15 owner: The four early steps of structured-data.md (2.1, 2.2, 2.5, 2.6) are rows 13 to 16 of the umbrella's Alpha order; all four stay early, beside the taxonomy, as the owner ruled on 2026-12-10 (#7493) and again on 2026-12-15 (R29 of that spec). No In order line moved. (moved from the old build order, §Milestone audit (2026-12-03), #8514)

## Open questions (with recommendations)

1. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: nodes with typed attributes (`source.extract.one-fact-one-home`). **Rows as nodes, or a table store of their own?** Recommendation: nodes (documents and entry nodes)
   with typed attributes. One home, the existing query, the existing export; a separate table store
   would be a second place for the same fact (`source.extract.one-fact-one-home`).
2. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **Where a muster roll's soldiers live.** Recommendation: one entry node per soldier under the page,
   with the child prototype and the lines it covers; the same unit the diary splitter makes.
3. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: never by itself. **When does extraction make an entity?** Recommendation: never by itself. A row refers to an entity
   through an `entity_ref` field; the entity exists through linking, confirmed by a person. Extraction
   that created a Soldier per row would make 41,000 entities to merge later.
4. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: yes, as a proposal. **May a model propose a prototype?** Recommendation: yes, from a sample of 20 to 50 units, as a
   proposal; nothing exists until accepted.
5. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: none by default. **Auto-accept thresholds.** Recommendation: none by default; a person sets one per column after
   seeing a checked sample's accuracy at that level. Find the Documents' 95% rule is for a calibrated
   score; a self-report is not one.
6. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **What is confidence?** Recommendation: agreement (two readings, checks, measured accuracy) is the
   confidence used for thresholds; the self-report is shown but never acted on.
7. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **Text or image by default?** Recommendation: the tied reading when its CER is under the project's
   bar; it gives line anchors. A vision model only where there is no reading good enough, with the
   anchor then found on the best reading after the fact, or `none`.
8. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **Per project or shared question sets?** Recommendation: per project, promotable to a collection
   like models and prototypes (#5539; `finding-documents.md` question 1).
9. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **Export unreviewed values?** Recommendation: yes, with their status and maker in every format, and
   one switch for confirmed only. Hiding machine values would hide most of a 41,000-row table.
10. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: the first bake-off decides. **The student's shape.** Recommendation: decide by the first bake-off between a small LM with a
    LoRA answering with spans and a per-field span tagger, on the synthetic box, then a real one.
11. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation: `source-model`. **Milestone for #5636.** Recommendation: `source-model`, beside #5365, so the job, the fields and
    the citation rule are one milestone.
12. **Ruled** (manager 2026-11-30; the owner may change it): the recommendation. **The name "Extract Table".** Recommendation: rename the existing workflow (a table drawn on the
    page) "Transcribe a Table", and keep "Extract to a Table" for this spec's step.

### Ruled by the owner, 2026-11-30 (inventories and things)

The questions asked that day are answered and removed; the text above is written to the answers.

- A **model** cuts pages into entries, across several pages where an entry or a section runs on; a page kind's rule
  is a hint to it; a person corrects. This handles the entry over a page break of #5601
  (`structured.entry.model-cuts-pages-with-the-kinds-rule-as-a-hint`).
- Rows reach the graph by a **second reading**: the statements step is given the row's fields and the original
  text with its context; the fields are an input, not the only source; an existing result for the same input and
  model is reused (`structured.claims.second-reading-takes-fields-and-text`).
- Proposed fields make proposed statements, hollow and labelled, never counted with accepted ones.
- Whether a thing listed once is an entity is a choice of the setup, proposed from the goal; the model may decide
  per item within it (`structured.link.entry-fields-name-cards`).
- An amount is the words as written plus a typed value in the smallest unit by a conversion table the project owns;
  valuation and price are two fields, never added (`structured.schema.amount-with-compound-units`).
- A PDF's embedded text layer is a reading that does not count until chosen; a watermark layer may be left out
  (`structured.entry.embedded-text-layer-counts-only-when-chosen`).
- A muster page is in the first step's fixtures as the second record type. The old "Extract Table" is named
  "Transcribe a Table", a Tool of a Step (`structured.names.transcribe-a-table`); this answers question 12.
- The Recipe Designer's "Describe what you want" step makes a full proposed setup, shown as a plan to accept or edit
  before anything runs, and is the one stated exception to the rule that a model proposes no classes
  (`structured.setup.*`). This answers question 4 for the whole setup.

Still open:

13. **What may the setup plan read besides the description?** Options: (a) the description only; (b) the
    description and a sample of pages the person picks, read on this Mac; (c) as (b), with a cloud model where the
    project allows. *Lean:* (b) by default, (c) through the egress gate. A plan made without looking at a page will
    guess at the hint for the cut.

## Requests to other specs (for the manager to route; nothing edited here)

- `source/models-chains-and-projects.md`: `source.job.extract-to-table` points here for its design;
  the job registry names it once (`extract-to-a-table` appears in `cataloguing.md`'s header and
  `extract-to-table` in the behaviour; one spelling).
- `source/cataloguing.md`: its field types (text, date or date range, number, person, place,
  controlled term, extent, condition) are not the code's fourteen (`ATTRIBUTE_TYPES`); person and
  place are `entity_ref` with an `entity_type`; extent and condition are text or number with a unit.
  One list, in `prototype_schema.py`.
- `source/source-model.md`: `source.extract.attributes-cite` gains `words`, `anchor` (exact / fuzzy /
  none), status and the two confidences on the source; `source.extract.entries-are-units` covers
  entry nodes made by this step.
- `export/exporter.md`: `attribute_values.parquet`, the CSV source column, and values as annotations.
- `explore/tables-and-counts.md`: not-found as a value and linked records on an entity's page are
  this spec's rows.
- `kg/project-gazetteer-and-names.md`: normalisation of place and name fields goes through its lists.
- `ui/library-view-modes.md`: Sheet mode gains cell states, problems and review filters; the
  "Extract Table" workflow name collides with this step (open question 12).
- `compute/remote-compute.md`, `compute/hpc-runner-acenet.md`: this step is a second job kind beside
  reading, with text or images as its package.

## Sources

- Bradley, J. and Short, H., "Texts into databases: the evolving field of new-style prosopography",
  Literary and Linguistic Computing 20 (2005) — the factoid model.
- Ruggles, S., Fitch, C. and Roberts, E., "Historical Census Record Linkage", Annual Review of
  Sociology 44 (2018).
- CIDOC Conceptual Reference Model, version 7.1 — https://cidoc-crm.org/
- W3C Web Annotation Data Model — https://www.w3.org/TR/annotation-model/
- IIIF Presentation API 3.0 — https://iiif.io/api/presentation/3.0/
- Hugging Face `datasets` documentation — https://huggingface.co/docs/datasets/

## Triaged from the datasets plan (2026-10-17)
Stages 1, 2, 4 and 6 of the older plan are the `structured.schema`, `.extract`, `.review` and `.export` entries above. Stages 3, 5 and 7 were in no issue; they are here.
- `structured.view.saved-views-on-folders` — **[GAP]** (#5743, #4575) a folder remembers its view (grid columns, filter, sort, grouping) and the person can save named views and aliases. Test: a new test_dataset_query_views.py in `fichero-server/tests/unit/core/` (to write).
- `structured.view.timeline-engine-binned` — **[PARTIAL]** (#5743) the timeline renderer is binned by the engine, not the client. *Built:* `DatasetBins` and `run_dataset_query` in `db/dataset_query.py` bin by year, month or day over the filtered scope; pinned by `fichero-server/tests/unit/core/test_dataset_query_views.py`. Left: the Swift timeline still re-derives day bins after a local edit (`DatasetPageDecodeTests`).
- `structured.view.entities-and-side-by-side` — **[GAP]** (#5743) entities render through the same views, and two library views sit side by side. Test: a new DatasetViewTests.swift in `fichero/Tests/Unit/` (to write).
