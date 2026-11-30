# Review: things (inventories as rows, cards and a graph)

Brief things-1, owner 2026-11-30. Branch `lane-spec-roadmap`. Spec changes only; no code was changed.
The code was located with `git grep` and one read-only search agent (no jcodemunch index was available in this
session), and the facts below were re-read on disk before a tag was written.

## 1. What exists

Almost every part of the ask has a home already. The work was to join them, not to add a system.

- **Kinds and fields.** A prototype is a `ClassificationValue` (dimension `document_prototype`) with a `parent_key`
  chain and typed declarations that carry the question asked (`AttributeDecl.ask`), labels per language, order,
  `inherits` and computed sources (`models/prototype_schema.py`, `models/node_prototypes.py`). A node's kind and
  values resolve through its ancestors with the origin of each value. Create, patch, delete and restore are audited
  (`api/routes/document/classifications.py`). Built and pinned; `source/attributes-and-prototypes.md` is nearly all OK.
- **A page into child records.** The diary tool cuts a page into one child node per dated entry
  (`workflows/tools/diary_entries.py`): `node_kind="entry"`, a prototype, a region, and since #5601 the ordered line
  ids it covers (`metadata.lines`), its text read from those lines. It only knows a dated heading.
- **Fields asked of a unit.** The recipe step "extract-to-a-table" (`recipes/table.py`) asks a prototype's questions
  of each page or entry, validates the answer against a schema made from the prototype, and lands each value on the
  node with status, the cited segment, reading and span (`workflows/attribute_sources.py`). "Not found" is a status.
- **Other extractors.** "Extract Table" and "Accounts → Spreadsheet (CSV)" write CSV text into a `table` artifact
  (no rows, optional line ids per row); "Regesto" writes a free-text reading; "Work Out Dates" writes document date
  columns with no model; "Extract Geo" writes points and `claim_geo`; "Extract Events (Timeline)" and the Catalogue
  chain (Extract Entities, Extract SVO, Merge / Dedup, KG Persist) write `KnowledgeEntity` and `KnowledgeClaim` rows.
- **The graph's records.** `KnowledgeEntity` (names, date and place values, `metadata`, a curation state) and
  `KnowledgeClaim` (a `SourceAnchor` with document, segment and character span; several confidence fields). Entity
  types are person, location, organization, event, concept, citation, other. An entity has no kind and no typed
  fields. A canonical verb `part_of` exists (`knowledge/_common.py`). `Reference` is a first-class bibliographic
  record. Merge, split, candidates and authority links have routes and sheets.
- **Tables and export.** The dataset query pages, sorts, filters, bins and facets document rows by their attributes
  (`db/dataset_query.py`); the Sheet grid edits them. The catalogue workbook writes XLSX or a CSV zip, one row per
  folder, from the prototype's template (`catalogue_sheet.py`). No rows that are entries or entities; no cross-table.
- **Maps, time, networks.** Two MapKit maps and two timelines exist, each for dataset rows or for one document's
  claims. The engine georeferences a map page (control points as segments, a transformation, a segment's world
  shape, GeoJSON: `api/routes/document/georeference.py`); the app only lists the passes and draws no map image.
  Graph analysis routes exist (`api/routes/kg/graph.py`); none takes a named edge rule.
- **The specs.** `kg/people-and-lives.md` already gives a life page to any entity with a history, things included
  (section I, all GAP). `kg/ontological-layer.md` keeps three lists apart (the app's kinds, the historian's types,
  the sources' categories) and rules that a model proposes no class. `explore/place.md` already has a line for a
  scanned map laid under the marks. `source/maps-and-georeference.md` owns control points and formats.
- **Older plans.** The six files under `agent-work/` (a context-menu plan, a code-organisation review, four status
  briefs) touch none of this; nothing there was folded in. `source/archival-data-model-plan.md` phase P11
  (georeference) is already mapped to the source-model set.

## 2. Measured

- Engine unit tests, run in this worktree with the worker's Python, 101 s: `test_prototype_schema.py`,
  `test_prototype_cascade_kind.py`, `test_diary_entries.py`, `test_entries_over_lines_5601.py`,
  `test_structured_data_to_spec.py`: **61 passed, 3 failed, 6 errors**. All nine failures are one cause: the
  test's scratch `.fichero` library is under this worker's temp path, which the engine refuses to open (HTTP 403,
  "outside every location this engine may open"). They are in the last two files, so the splitter over lines and the
  table step are tagged from the code and the specs' own notes, not from a green run here.
- Spec guards after the last commit: `check_spec_behaviors_are_tagged`, `check_spec_broken_has_issue` (5,513 lines,
  all cite an issue), `check_spec_citations`, `check_spec_no_archive_names`, `check_spec_no_duplicates`,
  `check_spec_acceptance`, `check_spec_milestones`, `check_spec_manual_refs`, `check_specs_have_tests`: all OK.
  `check_spec_build_order_shape` is OK and now warns (draft level) that 41 older lines of `structured-data.md` are in
  no step: that spec had no build order before, and the new one covers this path only.
- What the project holds (read by the manager through the app, not by this session): two PDF inventories of about
  27 and 26 pages, several blank; one with a garbled embedded text layer, one whose layer is only a watermark; line
  detection run on 110 pages; no reading, translation or graph. No page of it was opened here.
- Size of the change: 14 spec files, 14 spec commits, 37 new behaviour lines (34 GAP, 3 PARTIAL), one new build order
  of 14 steps, no existing acceptance text changed.

## 3. What is broken, slow or missing (ranked)

1. **An entry can only be a dated diary entry.** The one splitter has one rule. An inventory item, a muster line and
   an account line cannot become rows, so the table step (which already reads entries) has nothing to read.
2. **An entity has no fields.** Nothing can hold "what it sold for", "author as written" or "said to be from"; the
   person and place fields of the graph spec are GAP lines with no mechanism under them.
3. **A row and the graph are two extractions.** The table step and the statements step each read the page. There is
   no rule that turns a row's accepted fields into an event and its statements, so the table and the graph can
   disagree and both must be reviewed.
4. **No amount type.** A price is a bare number; pesos and reales, a yearly rent and an unwritten unit have no
   representation, so no sum is honest.
5. **No kinds of thing, and no tree of the project's categories on entities.** The prototype tree exists for nodes
   only; the entity types stop at person, place, organisation, event.
6. **Tables are rows of documents only**, the workbook is rows of folders only, and there is no cross-table.
7. **The app draws no historical map**, though the engine can tie one to the earth.
8. **A person listed among goods has no rule.** Nothing today stops such a row's entity being typed as an object.
9. **Name collision:** "Extract Table" (transcribe a drawn table to CSV) and "Extract to a Table" (this path).

## 4. Ranked fixes (each one builder step)

Steps are those of `source/structured-data.md`, "Build order".

1. **The one splitter follows the prototype's rule** [1.1]. `split` on a declaration (dated heading, item marker,
   value column), group entries for headings, an entry over two pages, the count of pages waiting for a reading.
   NEW-1. Tests: test_entries_split_by_prototype.py with an inventory page AND a muster page.
2. **Amounts, how a thing left, and the shipped inventory set** [1.3]. NEW-3. Tests: test_amount_units.py,
   test_disposal_is_a_value.py, test_shipped_inventory_set.py.
3. **An entity carries a kind and fields through the one resolver** [2.1]. `prototype_key`, `attributes` and sources
   on `KnowledgeEntity`; kinds of thing. NEW-4. Tests: test_entity_card_prototype.py,
   test_entity_card_values_and_sources.py, test_entity_kinds_things_and_works.py.
4. **Rows link to cards and make statements by rule** [2.3]. NEW-6. Tests: test_entry_fields_link_to_entities.py,
   test_rows_make_statements.py (the four-row fixture of the worked example).
5. **The taxonomy is the tree of kinds; a person is never under it** [2.2]. NEW-5. Tests:
   test_taxonomy_is_the_prototype_tree.py, test_taxonomy_edits.py, test_category_proposals.py,
   test_person_never_under_thing.py.
6. **Entries and cards as rows; counts by category; sums by unit** [3.1]. NEW-9. Tests:
   test_dataset_query_entries_and_cards.py, test_counts_by_category.py, test_sums_by_unit.py.
7. **The workbook gains entries, card and category sheets** [3.2]. NEW-10. Tests: test_workbook_entries_and_cards.py.
8. **A split corrected by hand** [1.2]. NEW-2. Tests: test_entry_split_corrections.py.
9. **A card's questions answered from the entity's own evidence** [2.4]. NEW-7. Tests:
   test_card_questions_from_evidence.py, test_card_answer_confidence.py, test_life_page_carries_the_card.py.
10. **Books: the copy, the work, the title as written; parts** [2.5]. NEW-8. Tests: test_book_copy_and_work.py,
    test_parts_are_links.py.
11. **Questions about people as counted tables; the cross-table; words against categories** [3.3]. NEW-11. Tests:
    test_people_card_counts.py, test_cross_table.py, test_words_against_categories.py.
12. **The card in the Inspector and on the life page; the taxonomy browser** [4.1]. NEW-12. Tests:
    EntityCardSectionTests.swift, TaxonomyBrowserTests.swift.
13. **The network joined by a transaction; transactions along time** [4.2]. NEW-13. Tests:
    test_network_edge_rule_transaction.py, TransactionTimelineTests.swift.
14. **A place on a historical map by hand; the historical map as a ground** [4.3]. NEW-14. Tests:
    test_place_on_a_map_image.py, HistoricalGroundTests.swift.
15. **The plan route: a full proposed setup from a description, writing nothing** [5.1]. Owner ruling 2026-11-30.
    NEW-15. Tests: test_setup_plan_from_description.py.
16. **The plan in the Recipe Designer: edit, accept as one action, or cancel** [5.2]. NEW-16. Tests:
    test_setup_plan_accept.py, SetupPlanViewTests.swift.

## 5. Issues to file

- NEW-1 The splitter cuts a page into entries by the rule its prototype names, each entry citing its lines in order (`structured.entry.split-by-the-prototype`, `structured.entry.cites-its-lines-in-order`, `structured.schema.repeating-groups`).
- NEW-2 A split is corrected by hand: join, cut at a line, move a line, each undoable (`structured.entry.split-is-corrected-by-hand`).
- NEW-3 Amounts with compound units, how a thing left as a value, and the shipped inventory set (`structured.schema.amount-with-compound-units`, `structured.entry.disposal-is-a-value`, `structured.schema.inventory-set-ships`).
- NEW-4 An entity carries a kind and typed fields with sources through the prototype resolvers; things are kinds (`proto.entity.card-is-the-prototype-on-an-entity`, `proto.entity.values-and-sources-as-on-a-node`, `kg.card.kinds-reach-things-and-works`).
- NEW-5 The project's categories of thing are the tree of kinds, edited only by a person; a person is never under a thing (`proto.taxonomy.is-the-prototype-tree`, `proto.taxonomy.edits-keep-what-rests-on-them`, `proto.taxonomy.category-is-proposed-and-a-person-accepts`, `ontology.things.categories-are-the-historians`, `kg.card.person-is-never-under-thing`).
- NEW-6 A row's fields link to entities, and the row makes an event and its statements by rule with no model call (`structured.link.entry-fields-name-cards`, `structured.claims.rows-make-statements-by-rule`, `kg.card.transaction-is-an-event-with-roles`).
- NEW-7 A card's asked fields are answered from the entity's own lines, each answer cited, with a status and a measured figure only (`proto.entity.questions-answered-from-the-evidence`, `kg.confidence.card-answer`, `people.card.heads-the-life-page`).
- NEW-8 A book in a row is a copy linked to a work in the bibliography; a part is a part-of statement (`kg.card.book-copy-and-work`, `kg.card.parts-are-links`).
- NEW-9 The dataset query serves entries and entities as rows; counts follow the tree of kinds; sums stay per unit system (`catalogue.table.rows-are-entries-or-cards`, `kg.tables.entity-columns-from-the-card`, `explore.count.by-category-rolls-up`, `explore.count.sums-keep-units-apart`).
- NEW-10 The catalogue workbook gains an entries sheet, a sheet per kind of card and a categories sheet, each cell with its source (`catalogue.export.entries-and-card-sheets`, `structured.export.csv-source-per-field`).
- NEW-11 Questions about many people are counts over one card field; a cross-table of two fields; source words against categories (`people.card.counts-are-over-answers-with-their-state`, `explore.count.cross-table-of-two-fields`, `terms.things.words-and-categories-are-shown-against-each-other`).
- NEW-12 The card is shown and edited in the Inspector and on the life page; the taxonomy browser is a table with counts (`kg.card.shown-and-edited-where-the-entity-is`, `proto.taxonomy.browser-is-a-table-with-counts`).
- NEW-13 A network joined by a transaction, and transactions along the timeline (`explore.network.joined-by-a-transaction`, `explore.time.transactions-along-time`).
- NEW-14 A place is put on a historical map by hand; a map with or without control points is a ground (`explore.place.placed-by-hand-on-a-historical-map`, `explore.place.unreferenced-map-is-a-ground-of-its-own`, `explore.place.two-grounds-one-selection`).
- NEW-15 One route makes a full proposed setup from a description and writes nothing (`structured.setup.described-makes-a-full-plan`).
- NEW-16 The Recipe Designer shows the proposed setup as a plan to edit, accept as one undoable action, or cancel (`structured.setup.plan-is-accepted-or-edited-before-anything-runs`).

## 6. Open questions for the owner

Ranked: the first eight change the design; the rest change a default. Each is written in the spec named, with its
options; the lean is given here.

1. **People listed among goods** (`kg/kg-entities-and-statements.md` q6). The entity is a person and only a person; the row is kept as the source's act; counts and sums of things leave such rows out unless a view asks and says so. Lean: yes to all three. How the table, the exports and the manual word these rows is yours to say.
2. **Where a card lives** (`source/attributes-and-prototypes.md` q5). On the entity record, a card node per entity, or free metadata. Lean: on the entity record.
3. **May a run propose which category a thing is in?** (`attributes-and-prototypes.md` q8; `kg/ontological-layer.md` q1). The ruling of 2026-11-21 says a model proposes no classes. Lean: it may propose membership in a category you made, labelled, counting for nothing until accepted; it never touches the tree.
4. **Is the taxonomy the tree of kinds, a list on a field, or a concept?** (`attributes-and-prototypes.md` q6; `explore/concepts-and-terms.md` q1). Lean: the tree of kinds, because each category has its own questions; plain descriptors stay lists; not a concept.
5. **Does the graph come from the rows by rule, or from a second reading?** (`source/structured-data.md` q14). Lean: by rule from the row's fields, no model call; the statements step only for free-text notes.
6. **How is a page of lines cut into entries?** (`structured-data.md` q13). Lean: a rule the page's kind names (item marker, value column, dated heading), a model only for lines the rule leaves over, a person correcting.
7. **A label on a person's card, such as origin** (`kg/people-and-lives.md` q1). Lean: only what a source says, in its word; your own grouping is a separate field marked as yours.
8. **What is the canonical work of a book?** (`kg-entities-and-statements.md` q8). Lean: the existing bibliographic `Reference`, with works found only in the sources marked apart from the ones you cite.
9. **The setup plan and the ruling of 2026-11-21** (`ontological-layer.md` q4). Answered on 2026-11-30: "Describe what you want" proposes a full setup, the tree included, as a plan to accept or edit. Still yours: is that the one stated exception to "no view shows a type a model named", and may the plan read a sample of pages (`structured-data.md` q21)? Lean: yes, and yes on this Mac by default.
10. **Do proposed fields make proposed statements?** (`structured-data.md` q15). Lean: yes, hollow and labelled, never counted with accepted ones.
11. **A thing listed once: an entity, or only a row?** (`structured-data.md` q17). Lean: an entity by a project rule in an inventory project; off by default elsewhere.
12. **One category for a thing, or several?** (`attributes-and-prototypes.md` q7). Lean: one, which gives the card its fields; the engine's kinds stay a set.
13. **Amounts** (`structured-data.md` q16; `kg-entities-and-statements.md` q9). Lean: the words as written plus a value in the smallest unit by a table the project owns, a typed value on a statement, never a name.
14. **Sums of money** (`explore/tables-and-counts.md`). Lean: per unit system only, with the rows left out counted beside the sum; valuation and price never added (`structured-data.md` q18).
15. **"Who is worth looking into"** (`people-and-lives.md` q2). Lean: tables sorted by a measure you pick; no list or score from Fichero.
16. **May a map with no control points be used?** (`explore/place.md` q2). Lean: yes, as a ground of its own for places put by hand, giving no coordinates.
17. **Where do historical maps belong?** (`place.md` q1). Lean: drawing and placing in `explore/place.md`; control points and formats stay in `source/maps-and-georeference.md`; no new spec.
18. **A position worked out through a georeferenced map** (`place.md` q3). Lean: offered as one more evidential place with the map as its basis, never written as the coordinate.
19. **The default ground for a project of this period** (`place.md` q4). Lean: the project's historical map when one is marked, else the plain ground that needs no network.
20. **Proposed values in the spreadsheet** (`source/catalogue-export.md` q2). The catalogue's names print confirmed only; this leans to every value with a state column and one switch for accepted only.
21. **Where a cell's source goes in the spreadsheet** (`catalogue-export.md` q1). Lean: the Notas sheet, inline source columns as an option.
22. **One table for folders, entries and cards?** (`ui/catalogue-table.md` q1; `kg/kg-tables.md`). Lean: one; the Entities table becomes it once cards have columns.
23. **A shipped starter tree of categories** (`attributes-and-prototypes.md` q10). Lean: ship the ten top categories, Spanish and English labels, copied on first change.
24. **A page's embedded text layer** (`structured-data.md` q20). Lean: kept as a reading that does not count until chosen; a watermark layer offered for leaving out.
25. **A second record type as proof, and the name "Extract Table"** (`structured-data.md` q19, q12). Lean: a muster page in the first step's fixtures; rename the old workflow "Transcribe a Table".

Not in the 25, lower: a field answer as its own kind for the trust line (`kg/kg-confidence-and-provenance.md` q6); kinds of thing staying a closed list (`ontological-layer.md` q3); outside records for books off by default (`kg-entities-and-statements.md` q10); a row with no date taking its heading's (`explore/time.md`); the default folding of an auction's network (`explore/networks.md`); a heading as a heading, not a row (`catalogue-table.md` q2); a thing's life page being a person's page (`people-and-lives.md` q3, q4).

## 7. Existing issues that gained evidence

- #5636 the table step already reads entry nodes under a page (`recipes/table.py` `units`), so an inventory needs a splitter rule and no new extraction step.
- #5601 an entry's ordered line ids are the citation an inventory row needs; an entry over a page break is not handled.
- #5546 money as a typed value is needed by the first real project: a price in pesos and reales with a yearly period.
- #5365 the prototype resolvers take a node; an entity has no `prototype_key` or `attributes` to give them.
- #1678 the closed list of kinds has no book, animal or crop; the brief's categories fit as a project tree beneath `thing`.
- #1755 the engine's georeference routes exist; the app has no view that draws a map image as a ground.
- #5380 the person and place fields of the authority sheets are per-field lines with no shared mechanism; the card is one.
- #4933 a place segment on a map page tied to an entity is the mechanism for placing by hand; no app action makes one.
