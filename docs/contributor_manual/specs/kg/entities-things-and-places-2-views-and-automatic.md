# Entities, things and places, part 2: making sense of it: views, outputs, more of the graph, the automatic run, the review queue, predictions — Design Spec (#7819)

> Milestone: entities-things-and-places
> Spec: kg/entities-things-and-places-2-views-and-automatic.md
> Manual: TBD — the same part of the manual as the index names (`kg/entities-things-and-places.md`).
>
> Design-led (Testing Constitution). **Status: DRAFT 2026-12-15.** This is **part 2 of 4** of the umbrella spec for
> entities, whose index is `kg/entities-things-and-places.md`: the index has the header, the tags, the owner's
> direction, the list of parts, the acceptance and the matrices. The parts are one spec in four files, split on
> 2026-12-15 so that no file is longer than a step may change; "here" and "this spec" in any part mean the whole
> umbrella, a section named in quotation marks is found through the index's list, and "Step N.M here" is a step
> of part 4 (`kg/entities-things-and-places-4-stages-and-steps.md`). Tags as in the index: **[OK]** · **[PARTIAL]** ·
> **[GAP]** · **[PROPOSED]**; every line that is not [OK] cites an issue.

## What the person sees (part 2)

**Where it lives.** No new window. A person adds a folder and the knowledge recipe runs by itself; the folder's
row in the sidebar shows its progress and the Activity window its stage and estimate. Selecting the folder
offers its **Overview**. **Knowledge** in the sidebar opens **Read the Graph**, **Graph Health** and **Needs
Your Eye** (the one review queue, with its count). Every view also opens from the table, chart and graph views
that exist, from a folder's Overview, and from the search field; File › Export has the outputs that leave.

**States.** Empty: a folder not yet read says "Not read yet" with Run, or "Runs automatically" when it is
queued; a view with nothing to show says what it looked for and what it left out; the review queue says
"Nothing needs you" when it is empty; a path that does not exist says "no path within these sources". Loading:
"Updating" on the Overview and on a view while its data is made again, with what was already shown left in
place. Error: the reason inline with Try Again; a run that stopped at the cap says so and what it finished.

**Acceptance.** The index's "Acceptance" (`kg/entities-things-and-places.md`): a folder added is read without
the Recipe Designer being opened, its Overview shows its calendar, index and what needs a person's eye, Graph
Health says what state the graph is in, and Read the Graph shows the network with the chosen entity's
statements, each opening its page.

## Making sense of it: views

**The owner's rule (R44).** "We also want deterministic graphs, tables, etc. Ways to visualize this information.
Make sense of data." Once statements hold events with their roles, dates, amounts and speakers, a historian
needs to see many at once. Every view here is **derived from the statement graph by a query, with no model**:
the same question the search field writes in its Ask, Keyword and Graph ways (`etp.search.compiles-to-sparql-by-one-function`),
drawn as a table, a chart, a network, a timeline or a map. The same data and the same question give the same
view. And **every cell, point, node and edge opens the statements it rests on, and their words highlighted on
the page** (`explore.source.every-mark-has-evidence`).

Most of this is designed already, in the explore specs (#5032), and some is built; this section says which
view is whose, what is in the app today, and the few lines the new shape adds. Nothing built is dropped.

| View | Whose it is | In the app today | What this spec adds |
|---|---|---|---|
| **Tables** for each kind of event, columns from its roles | `kg/kg-tables.md`; `../explore/tables-and-counts.md` (`explore.table.*`) | the Entities and Statements tables; the Dataset table | `etp.view.a-table-for-each-kind-of-event` |
| **Charts**: bars, lines and stacks over time and by category | `../explore/tables-and-counts.md` (`explore.count.chart-from-what-is-showing`, `explore.count.by-category-rolls-up`, `explore.count.sums-keep-units-apart`) | the kind chart (`EntityKindChartView`) | `etp.view.charts-count-and-sum-with-units-and-show-disagreement` |
| **Pivot**: counts across two dimensions | `explore.count.cross-table-of-two-fields` | none | `etp.view.a-pivot-counts-across-two-dimensions` |
| **Network**: entities joined through events | `../explore/networks.md` (`explore.network.*`; #5551) | the graph view; neighbourhood and Find Path | `etp.view.network-timeline-and-map-read-the-shape` |
| **Timeline**, with a date's precision drawn | `../explore/time.md` (`explore.time.*`) | `KGTimelineView`, `DatasetTimelineView` (mounted in the Reader only, #5037) | the same line |
| **Map**, with the hierarchy of places and their uncertainty | `../explore/place.md`; "Places" above | `KGMapView`, `KGScopeMapView`, `DatasetMapView` | the same line |
| **Matrix** (stratigraphy) | `etp.arch.matrix-*`, Stage 8 | none | nothing |
| **Life** of an entity, with its strands | `kg/people-and-lives.md`; `etp.life.*` | the life band, in part | nothing |
| **Disagreement**: rival statements side by side | `explore.layers.disagreement-is-findable`; `etp.search` "sources disagree" (Step 10.10) | a statement's links in the Inspector | `etp.view.disagreements-side-by-side` |
| Saving a view, the canvas, exports | the saved view (ruled 2026-10-04, #5063); `../ui/canvas-organize.md`; `explore.table.csv-and-parquet-of-what-is-showing` | saved searches; the canvas; CSV in part | `etp.view.views-are-saved-placed-on-the-canvas-and-exported-with-their-query` |

### Behaviours: views

- `etp.view.every-view-is-derived-from-statements-by-a-query` — **[PARTIAL]** (#7819; R44) a view is a query over
  statements and a way of drawing its answer; no model is called to make, summarise, label or lay out one, and
  the same data and question give the same view (a stable order; a fixed seed where a layout needs one).
  Every row, cell, bar, point, node, edge and pin carries the ids of the statements it rests on and opens them
  and their highlighted words. By default a view counts stated, affirmed statements that are not rejected and
  says in a line what it left out (proposed, reported, intended, denied, undated, unplaced), each of which a
  person can bring in. Labels (kinds of event, roles, categories, units, months) are in the reader's language
  from the project's lists, and the source's words stay as written. A view passes the same rights gate as any
  read. *Use:* a chart in a thesis can be traced to its pages by a reader who doubts it. *RDF:* a view writes
  no data; its query is SPARQL and can be exported. *Built:* (audit 2026-12-20, #8183) a graph edge carries its claim id and its span (`api/routes/kg/graph.py`; `fichero-server/tests/unit/knowledge/test_neighborhood_edge_carries_time_and_place.py`), and clustering has a fixed seed. *Not built:* the "left out" line and one rule for every view. *Test:* test_view_marks_have_evidence.py.
- `etp.view.a-table-for-each-kind-of-event` — **[GAP]** (#7819) for any kind of event the project has (a
  valuation, a sale, a baptism, a find, an interview answer) there is a table with one row an event and its
  columns from that kind's roles, with the date (normalised and as written), the place, amounts (the total in
  the smallest unit and as written, each or in all), status and condition as worded, and the source's label
  and folio; sorted, filtered and grouped by any column; with totals for each unit system kept apart, and a
  price put on a person in no total of goods; exported as CSV and XLSX with the statements' ids. A cell two
  sources fill differently shows both. *Use:* "every valuation: the thing, its material, its condition, the
  amount, the appraiser, the date, the folio", sorted by amount. *RDF:* the query that makes the table is one
  SPARQL pattern over the event's roles. *Test:* test_event_tables.py.
- `etp.screen.event-tables-open-their-statements` — **[GAP]** (#7819, #7820) the table view that exists gains a
  choice of kind of event; its columns, grouping, totals row, the line saying what was left out, and Export
  are in the app, and a cell opens its statements in the Inspector and lands on their words in the source.
  *Test:* EventTablesTests.swift.
- `etp.view.charts-count-and-sum-with-units-and-show-disagreement` — **[GAP]** (#7819) from what a table is
  showing: counts, sums and medians, over time (by year, decade or century; a date wider than a bin is drawn
  as a span and never forced into one) and by category at any level of the nested tree, as bars, lines or
  stacks. A sum or a median says its unit and never mixes two unit systems; a number under ten is said to be
  small; a value two sources give differently is drawn as its range, marked, and **never averaged**; nothing
  is smoothed, estimated or filled in. *Use:* what a college's estates were valued at, by kind of thing and
  by decade. *Test:* test_view_counts_and_pivot.py.
- `etp.view.a-pivot-counts-across-two-dimensions` — **[GAP]** (#7819; `explore.count.cross-table-of-two-fields`)
  counts, or sums with their units, across any two of: the kind of event, a category at a chosen level, a
  place at a chosen level, the year or decade, who says so, how it is said, the genre of the source, and the
  entity in any role; "not stated" is a row and a column of its own; a cell opens its statements. *Use:*
  category by place; kind of event by year. *Test:* test_view_counts_and_pivot.py.
- `etp.screen.charts-and-pivot-open-their-statements` — **[GAP]** (#7819, #7820) Chart and Pivot are forms of
  what a table is showing, drawn in the app; units are on every axis and total, nothing is told by colour
  alone, the same numbers are a table beneath for a screen reader, and a bar, a point or a cell opens its
  statements. *Test:* KGChartsAndPivotTests.swift.
- `etp.view.network-timeline-and-map-read-the-shape` — **[PARTIAL]** (#7819; #5551, #5037) the three views that
  exist read what the shape holds. **Network:** people, groups, places and things are nodes; two are joined
  when they share an event; the edge says the kind of event, weighs the number of statements, and opens them;
  it is filtered by period, by kind of event and by who says so; no edge is inferred. **Timeline:** an event is
  drawn as a span at its date's precision (a day a tick, a decade a bar), its calendar as written in its
  label, rival dates side by side, the undated counted. **Map:** a place is drawn at the level the source
  gives it within the places it lies in, an event only as precisely as it is placed, with its uncertainty as
  an area, the unplaced counted. The lines of `../explore/networks.md`, `../explore/time.md` and
  `../explore/place.md` are theirs and unchanged. *Built:* (audit 2026-12-20, #8183) the neighbourhood, the timeline and the map over subject-verb-object claims (`api/routes/kg/graph.py`, `KGTimelineView.swift`, `KGMapView.swift`; `fichero/Tests/Unit/general/Views/Library/KGTimelineMarkOpensItsStatementTests.swift`, `fichero/Tests/Unit/general/Views/Library/KGMapPlacesTests.swift`). *Not built:* events with roles as edges, a filter by kind of event, the undated and unplaced counts. *Test:* test_view_network_timeline_map.py.
- `etp.screen.network-timeline-and-map-open-their-statements` — **[PARTIAL]** (#7819, #7820) in the app the graph,
  the timeline and the map draw the above, each also as a table, and every node, edge, bar and pin opens its
  statements. *Built:* (audit 2026-12-20, #8183) graph nodes and edges open their statement and have a table form; timeline marks open theirs (`fichero/Tests/Unit/general/Views/Library/GraphAccessibleListTests.swift`, `fichero/Tests/Unit/general/Views/Library/KGTimelineMarkOpensItsStatementTests.swift`). *Not built:* what the shape adds. *Test:* KGViewsOpenStatementsTests.swift.
- `etp.view.disagreements-side-by-side` — **[PARTIAL]** (#7819) one view lists where the sources disagree: statements
  joined by a `contradicts` link (accepted, or proposed and marked so), and statements a check flagged (the
  words and the figure of a sum; lines that do not add up to their total), each disagreement a row with its
  rival statements side by side, their sources, their words and their pages. A proposed disagreement is
  accepted or dismissed there. Fichero never picks one. *Use:* a historian works through every place the
  record contradicts itself. *RDF:* the row "Two statements that disagree"; `fichero:crossCheck`. *Built:* (audit 2026-12-20, #8183) the contradictions of one claim (`api/routes/kg/claim_analysis.py`; `fichero-server/tests/unit/api/test_routes_kg_claim_analysis.py::test_contradictions_collects_both_directions_and_filters_quality`), a contradiction graph with no route (`knowledge/graph.py`; `fichero-server/tests/unit/kg/test_kg_untested_symbols.py::test_contradiction_subgraph_only_includes_contradictions`), and triage per entity in the app. *Not built:* the one view, and the failed checks of a sum. *Test:*
  test_disagreement_view.py, DisagreementViewTests.swift.
- `etp.view.views-are-saved-placed-on-the-canvas-and-exported-with-their-query` — **[PARTIAL]** (#7819; #5063) a view
  is saved as its question, its form and its settings, and runs again when opened, saying if its data has
  changed; it can be placed on the canvas as an item that redraws from its question; and it is exported as an
  image (PNG and PDF) with a caption of what it left out, as CSV with the statements' ids, and as the SPARQL
  that made it, with Fichero's own functions marked (R21). Every export passes the gate for what leaves and
  is one audit row. *Use:* a figure in a publication comes with the query that reproduces it. *Built:* (audit 2026-12-20, #8183) the SPARQL query and the RDF export (`api/routes/kg/sparql.py`), saved searches and the canvas. *Not built:* a saved view, an image with its caption, a CSV with statement ids. *Test:*
  test_view_export_carries_its_query.py, KGViewSaveAndCanvasTests.swift.

### Two built-in sets of views, for any graph

**The owner's rule (R49).** "These are views for any graph." Two sets of views are built in. They work on any
library's graph, of any age, language and corpus, with no code for any one source; they are deterministic; and
every mark opens its statement and its source. Each set is a screen, reached from Knowledge in the sidebar and
from every folder's Overview. The engine serves the data of each view from one endpoint, in one documented
shape, cached and made again when the graph changes; the Mac app draws it natively (Swift Charts and a graph
canvas, never a web view); and the same data is exported as CSV, as DOT and as an HTML report.

| Set | View | Line |
|---|---|---|
| **Read the Graph** | 1. the network, with the entity's panel (all its statements, folio, quote) | `etp.screen.read-the-graph-network-and-entity-panel`; `etp.view.a-graph-is-explored-from-one-entity` |
| | 2. who did what: entity by kind of event, the cell its roles | `etp.view.who-did-what-matrix` |
| | 3. a page and its statements side by side, the quote highlighted in the transcription | `etp.screen.read-the-graph-the-other-views` |
| | 4. the timeline of documents | `etp.view.network-timeline-and-map-read-the-shape` |
| | 5. flows: kind of agent, act, kind of object; then ownership and custody | `etp.view.flows-of-kinds-through-acts`; `etp.out.flows-of-ownership-and-custody` |
| | 6. sequence strips for each document | `etp.view.the-usual-order-of-events-and-what-breaks-it` |
| | 7. values by category | `etp.view.charts-count-and-sum-with-units-and-show-disagreement` |
| | 8. the vocabulary in use | `etp.view.the-projects-vocabulary-in-use` |
| **Graph Health** | 1. counts; 2. statements failing the generic checks; 3. entities with kind problems; 4. entities in no statement; 5. undecided same-entity proposals; 6. the old layer against the new run | `etp.view.graph-health-of-an-existing-graph`; `etp.screen.the-graph-health-page`; `etp.review.one-queue-for-what-needs-a-person` |

Graph Health and the network with its entity panel are in Alpha 1; the rest follow.

- `etp.view.built-in-views-work-on-any-graph` — **[GAP]** (#8015; R49) each built-in view has an id, a query and
  one documented, versioned shape of data, served by the engine from one endpoint for a project, a folder, a
  document or an entity, with the statements' ids on every mark; the answer is cached and made again when the
  graph in its scope changes. It works on a graph of any age (an old triple is the two-role case), in any
  language and script, with no code for one corpus and no model. The same data is exported as CSV, as DOT for a
  network or a flow, and as one self-contained HTML report of a set, each through the gate for what leaves. The
  app draws from this data natively; a web view is never the product. *Use:* the same eight views open on a
  notary's register, an excavation archive and a box of letters. *Test:* test_view_data_endpoints.py.
- `etp.view.who-did-what-matrix` — **[GAP]** (#8015; R49) a matrix of entities against kinds of event, each cell
  the roles the entity holds in events of that kind with their count, opening those statements; sorted and
  filtered by kind of entity, role and period. *Use:* who buys, who appraises, who only witnesses, at a glance.
  *Test:* test_who_did_what_matrix.py.
- `etp.view.flows-of-kinds-through-acts` — **[GAP]** (#8015; R49) a flow from kinds of agent through kinds of act
  to kinds of object (people sell objects; organisations hold land), each band a count of statements that opens
  them; it is the same shape of data as the flows of ownership and custody and becomes them where chains exist. A
  person is shown as a person in whatever position a source puts them. *Test:* test_view_data_endpoints.py.
- `etp.screen.read-the-graph-network-and-entity-panel` — **[GAP]** (#8016, #7820; R49) Knowledge › Read the
  Graph, also opened from a folder's Overview, is a screen with a choice of views; its first is the network,
  drawn natively, with a panel for the selected entity: its kinds, and every statement it is in, grouped by kind
  of event, each with its role, its folio and its quote, opening the page with the words highlighted. It has a
  table form. Identifiers `kg.read`, `kg.read.view`, `kg.read.network`, `kg.read.entity-panel`,
  `kg.read.entity-panel.statement.<id>`. *Use:* Alpha 1's way into a graph: click a name, read what the sources
  say of it. *Test:* KGReadTheGraphNetworkTests.swift.
- `etp.screen.read-the-graph-the-other-views` — **[GAP]** (#8017, #7820; R49) the same screen has the matrix; a
  page beside its statements, where choosing a statement highlights its words in the transcription and choosing
  words shows their statements; the timeline of documents; the flows; a strip for each document of its events in
  order; values by category; and the vocabulary in use as a tree with counts; each with Export. Identifiers
  `kg.read.matrix`, `kg.read.page`, `kg.read.timeline`, `kg.read.flows`, `kg.read.sequences`, `kg.read.values`,
  `kg.read.vocabulary`. *Test:* KGReadTheGraphViewsTests.swift.

### Biographies, in sentences

**The owner's rule (R50).** "Also interesting is as sentences and paragraphs. Graphics are cool. But biographies
are useful for historians." "Biography is the word." A biography is a first-class output, made from the graph with no model, for an
entity of any kind: a person, a group, a place, a thing, a building, land, an image, a spiritual being. It stands on the paragraph
renderer and its language tables (`kg/kg-paragraph-realisation.md`) and on the biography that is built in part
(`kg.read.biography`, #4750; the life page is `kg/people-and-lives.md`'s). A prototype run on reviewed pages on
2026-12-15 gave the structure below and five lessons for the shape, which are lines of part 1
(`etp.statement.gender-is-recorded-only-from-the-sources-words` and the four beside it).

An independent review of thirty-six prototype biographies the same day found them useful as a finding aid and
not yet as biographies: four were empty and most said only that the entity appears in a document. Its counts
(a wrong fact 7, something missing 28, identity 9, language 9, an unreadable quotation 14, attribution or
certainty 17, an ethical fault 4) are the baseline for the lines below and for "Render, review, repair"; its
twenty-three proposed fixes used seven of the eight operations, and one invented a kind, which the checks now
set to none.

- `etp.out.a-biography-is-made-from-the-graph` — **[PARTIAL]** (#4750; R50) a **biography** is composed for any
  entity, of any kind (a person, a group, a place, a thing, a building, land, an image, a spiritual being), from
  its statements; biography is the word for all of them, in the entity's page, the export and the engine's route,
  and for an object it is what museums call its provenance. It is composed in this order: a head (the name, the
  status as the sources write it, the number of documents and folios); the sources' forms of the name ("written
  as …"); then, document by document in order of date, one sentence for each statement, told from the role the
  subject holds in it, with a source number; attribution where someone other than the document speaks ("según X",
  "according to X"); whom they appear with, marked as appearing together and no more; the doubtful readings the
  review noted; and a numbered list of sources by archive, signature and folio. The sentences come from templates
  keyed by kind of event and role, kept as data for each language (any language: a language with no frame falls back to the broader type's frame, then to quoting the source; **`graph.biography.frames-as-data` in `kg/generic-graph.md`, #8479**). **Where no template fits, the source is quoted**, with its number; nothing is
  paraphrased without one. Grammatical gender is never guessed: the frames are impersonal ("se puso en subasta a
  <name>") unless the source's own words recorded it. A first mention is in full and later ones use the short
  form. A garbled passage is given by its stored reading, the quotation one click away. A date inherited from the
  file is said to be inherited. A generic group is not named as a party. Two statements that say the same with
  different speakers are one sentence citing both; statements that disagree are both given. A person sold is
  written of as a person. A thing or a place has its own frames, told from its side ("se tasó <thing> en 8
  pesos", "se inventarió <thing>", "se entregó <thing> a <person>", "salió a subasta <thing>: hicieron postura
  <A> y <B>"); the bids of one auction are gathered into one sentence; and its biography follows its valuations,
  custody, sales and condition through time. The same graph gives the same text. **A biography is only as good as
  the resolution of its entity**: it is built from the statements of one resolved entity, and of those a person
  merged into it, and never by searching for a name (a run by name joined a statue of a saint to estates named
  for the saint, a city to a board that sits in it, and seven different chasubles into one). A proposal that
  another entity is the same, not yet decided, adds nothing to it and is shown at its foot. A template is used
  only when the event is truly of its kind and every role it needs is filled; otherwise the source's verb is kept
  and the clause quoted. Every sentence says who asserts it and whether it is conditional, claimed or reported;
  an amount a statement has is always given; a date says where it comes from; a quotation is a whole clause; and
  an entity of which the sources say nothing but its name is given one line saying so. An institution's biography
  is of its property and its money: what belongs to it, what is owed to it and by whom, and what was seized from
  it and by whom (relation types on the project's list), with its share of a total where the source states the
  total, marked as computed. A biography opens with a sentence of its document's context where the facts make
  sense only inside it, and where accounts repeat over years it links to the table by year. *Use:* a page a
  historian can read, check line by line and cite. *RDF:* the biography writes no data; each sentence carries the
  ids of its statements. *Built:* (audit 2026-12-20, #8183) the deterministic entry of `kg/kg-readable-representation.md` (`knowledge/readable.py`, route in `api/routes/kg/render.py`; `fichero-server/tests/unit/knowledge/test_readable_representation.py`), with attribution, disputes and short names. *Not built:* the biography's order (head, the forms of the name, by document with numbered sources), and its name. *Test:* test_biography_renderer.py.
- `etp.out.a-category-summary-for-a-class-of-things` — **[GAP]** (#4750; R50) a class of things is not an entity
  and has no biography: for a headword or a category ("chasubles") there is a category summary, made from the
  graph with no model: how many things, in how many documents, the colours, materials and conditions as the
  sources word them, the range of their valuations by unit, and when they are first and last seen, each count
  opening its things. Seven chasubles are seven things with seven biographies and one summary. *Use:* "7
  chasubles in 2 inventories" is read as a class, and each chasuble still has its own line of custody. *Test:*
  test_category_summary.py.
- `etp.screen.the-biography-heads-the-entity-page` — **[PARTIAL]** (#8019, #7820; R50) the biography is at the top of
  every entity's page, under the name Biography for every kind of entity, each sentence and each source number
  opening its statement and the words on the page, a doubtful reading marked; with a switch of language, Copy
  (the text with its numbered notes), and Export as Markdown, as DOCX through the export that exists, and as TEI
  (a person with their events, each with its source). The network's entity panel shows its head and first lines.
  An entity nothing has been read about says so. Identifiers `kg.biography`, `kg.biography.language`,
  `kg.biography.sentence.<id>`, `kg.biography.copy`, `kg.biography.export`. At its foot, "Possibly the same as"
  lists the undecided proposals with their evidence, each with Merge and Not the Same, audited and undoable;
  after either the biography is drawn again. A category's page has its summary in the same place. *Use:* Alpha 1:
  open a person and read their life as the documents tell it. *Built:* (audit 2026-12-20, #8183) the readable entry in the Inspector's entity digest (`EntityDigestContent+Readable.swift`; `fichero/Tests/Unit/general/Models/ReadableEntryTests.swift`). *Not built:* the head of the entity's page, the language switch, Copy and export. *Test:* KGBiographyEntityPageTests.swift.

### Deterministic outputs

The things a historian used to make by hand from a body of sources, each made here from the same graph by a
query, with no model, each entry opening the statements and the words on the page it rests on, in any language
and script. They come in this order: the indexes, the calendar, the glossary and the quality report first; then
comparisons, price series, flows and the tagged TEI; then the rest. A run of the first four over a reviewed set
of pages on 2026-12-15 is what found the headword, the role ids, the reason codes and the cross-page proposals
written above.

| Output | Built on | Line |
|---|---|---|
| Indexes of persons, places, things and subjects | the index as a genre of reading (`kg/kg-readable-representation.md`, #4653) | `etp.out.indexes` |
| A calendar of documents (regesta) | the regest, the same spec | `etp.out.calendar-of-documents` |
| A concordance and glossary of the sources' terms | `explore.corpus.keyword-in-context`; `../explore/concepts-and-terms.md` | `etp.out.concordance-and-glossary` |
| "What needs your eye" | the checks of "The checks that hold for every source" | `etp.out.what-needs-your-eye` |
| Two records compared over time | a thing is its mentions (`kg/things-and-their-lives.md`, #7381) | `etp.out.comparison-of-two-records-over-time` |
| Price series | `etp.view.charts-count-and-sum-with-units-and-show-disagreement` | `etp.out.price-series` |
| Flows of ownership and custody | `explore.count.flows`; the chain (`kg/things-and-their-lives.md`, #7383) | `etp.out.flows-of-ownership-and-custody` |
| TEI with names, dates and measures tagged | `source.format.tei-out` (#4945, #7791) | `etp.out.tei-tagged-from-statements` |
| People by role | the event tables | `etp.out.lists-of-people-by-role` |
| A citation for each statement | `cite.record.archival-form`, `cite.record.style-is-per-project` (#7694) | `etp.out.a-citation-for-each-statement` |
| Catalogue records | `etp.ld.linked-art-profile` (Step 4.12) | `etp.out.catalogue-records` |
| A data package | `profile.bundle.is-an-ro-crate` (`../export/open-standards-profile.md`, #4946) | `etp.out.data-package` |

- `etp.out.indexes` — **[PARTIAL]** (#7985) an index of persons, of places, of things and of subjects (categories):
  one entry for each entity under its preferred form, a thing under its headword, the forms as written grouped
  beneath, a "see" entry from each variant, and the references by document and folio, each opening its mention or
  statement. People the sources do not name are entered under the source's words for them. Two entries joined
  only by a proposal are never merged: they refer to each other as "perhaps the same as". Sorting follows the
  reader's locale, for any script. *Use:* the index a historian would have made on cards. *Built:* (audit 2026-12-20, #8183) the entity list with aliases, and the documents of an entity (`api/routes/entity/entities.py`). *Not built:* the index form, "see" entries, folio references. *Test:*
  test_out_indexes.py.
- `etp.out.calendar-of-documents` — **[GAP]** (#7986) a calendar of documents: for each document, in order of
  date, its date as written and normalised, its place, its kind of writing by the project's label in the reader's
  language, who drew it up, its signature and folio, and then a sentence for each of its principal events
  composed from the event's roles by the paragraph's own phrases, every clause opening its statements. A document
  not yet read for events has its own facts and says so; an undated one comes last and is counted. No model
  writes a summary. *Use:* the regesta of a volume the day it is read. *Test:* test_out_calendar_of_documents.py.
- `etp.out.concordance-and-glossary` — **[PARTIAL]** (#7987) every term the sources use for a thing, a status, an
  occupation, a condition, a unit or a kind of writing: grouped by headword with its variants as written (a
  grouping by spelling is a proposal a person may split), each occurrence with a line of context, its document,
  folio and date, the first and last date it is seen, its count, and the category a person accepted for things so
  called, or none. A status word is quoted and never becomes a category of people by this route. A definition is
  never generated; a person may write one, kept as theirs. *Use:* what "almirez" meant in these papers, from
  every place it stands. *Built:* (audit 2026-12-20, #8183) the corpus's terms and a concordance with first and last dates (`search/terms.py`; `fichero-server/tests/unit/search/test_concordance_rows.py::test_one_row_per_occurrence_with_the_term_centred`, `fichero-server/tests/unit/search/test_vocabulary_table.py`). *Not built:* grouping by headword, the accepted category, a definition. *Test:* test_out_glossary.py.
- `etp.out.what-needs-your-eye` — **[GAP]** (#7988) one report of what a person should look at, by reason and by
  document: lines that do not add up to the document's stated total; words and figure that differ; a priced
  list's item with no price; an event of a dated kind with no date; a thing with only the sources' word; a person
  unnamed; spans a check refused; statements a review fixed or rejected; statements whose evidence changed;
  proposals by age. Each row opens its statements, carries a reason code shown in the reader's language, and
  leaves the report when its cause is resolved, never by being hidden. The report corrects nothing. *Use:* the
  clerk's slip between 3,501 in words and 3,051 in figures is at the top of the list. *Test:*
  test_out_quality_report.py.
- `etp.screen.indexes-calendar-glossary-and-report` — **[GAP]** (#7989, #7820) the four are forms of the table
  view: Index (of persons, places, things, subjects), Calendar of Documents, Glossary and What Needs Your Eye,
  each searched and filtered, each reference opening its statements and their words on the page. Identifiers
  `kg.out.index`, `kg.out.calendar`, `kg.out.glossary`, `kg.out.needs-your-eye`. *Use:* seen the day the first
  folder is read. *Test:* KGOutputsFirstFourTests.swift.
- `etp.out.comparison-of-two-records-over-time` — **[GAP]** (#8003) two records of the same things at two dates
  (an inventory and a later inventory or auction) are compared: the things in both, joined only by same-thing
  links a person accepted, with condition, number and value side by side as written and normalised; the things
  only in the earlier ("not listed later", never "lost" unless a source says so); the things only in the later;
  and the pairs only proposed as the same, apart. Every row opens both statements. *Use:* what left an estate
  between 1767 and 1779, and what was sold for less than it was valued at. *Test:*
  test_out_compare_two_records.py.
- `etp.out.price-series` — **[GAP]** (#7991) for a category at a chosen level, by year or decade: the number of
  prices, the median, the quartiles and the range, with valuations and sale prices kept apart and a price for
  each kept apart from a price for all. Within one unit system amounts are brought to one unit by the system's
  own ratios. **Between systems, or across a change in a coin, an amount is converted only by a rate the project
  declares, with its dates and its source**, and the series says which rate it used; with no rate, two systems
  are two series. Outliers are marked by a stated rule and never removed; fewer than ten prices is said. A price
  put on a person is in no series of goods. Nothing is adjusted for inflation and nothing is estimated. The same
  series gives the income of one entity by year from repeated accounts, linked from its biography. *Use:* what a
  candlestick was valued at, decade by decade, with the three that stand far out one click from their folios.
  *Test:* test_out_price_series.py.
- `etp.out.flows-of-ownership-and-custody` — **[GAP]** (#8004) for a strand (ownership, custody, or one the
  project added) and a period: the flows from holder to holder, or between groups of holders, each a count of
  things and, where priced, sums by unit; a gap is a flow to "no record"; a fork is counted in both branches and
  marked; each flow opens the statements of its links. A person is never a thing that flows. No link is inferred.
  *Use:* where a college's goods went after it was closed, as a flow diagram whose every band is documents.
  *Test:* test_out_flows.py.
- `etp.screen.comparisons-series-and-flows` — **[GAP]** (#8005, #7820) Compare Two Records is a table in three
  parts with the proposed matches apart; the price series is a line of medians with its range as a band and its
  outliers as marked points; the flows are a flow diagram with its table form. Nothing is told by colour alone.
  Identifiers `kg.out.compare`, `kg.out.prices`, `kg.out.flows`. *Test:* KGCompareSeriesFlowsTests.swift.
- `etp.out.tei-tagged-from-statements` — **[PARTIAL]** (#8000) the transcription is exported as TEI in which the
  spans of accepted statements are tagged `persName`, `placeName`, `objectName`, `date` (with its normalised
  value and calendar) and `measure` (with quantity and unit), each pointing to its entity's address and its
  statement; a true overlap of spans is written stand-off. Proposals are tagged only when asked, and marked.
  Outside the tags the transcription's characters are unchanged, in any script and direction; the file is valid
  TEI and passes the gate for what leaves. *Use:* an edition's markup comes from the reading already done.
  *Built:* (audit 2026-12-20, #8183) TEI with `persName`, `placeName`, `orgName` and `date` at their spans, the text unchanged, from mentions (`page_export.py`, `formats/tei.py`; `fichero-server/tests/unit/core/test_export_reads_the_record.py::test_tei_writes_names_and_dates_inline_at_their_spans_and_leaves_the_text_alone`). *Not built:* tags from accepted statements, `objectName`, `measure`, stand-off for overlaps. *Test:* test_out_tei_from_statements.py. **Not built 2026-12-24 (#8185):** `page_export.py`'s `page_from_library` reads its rows and their readings from `page_segments` (`source.store.one-resolver`); this behaviour is unchanged.
- `etp.out.lists-of-people-by-role` — **[GAP]** (#7992) for a role and a kind of event: the people who fill it,
  with their first and last dates, places, the count of events, the status words used of them and the documents;
  people the sources do not name are listed apart; two people of one name stay two rows unless a person merged
  them; a person sold is under "person held". *Use:* every witness of a notary's register, counted. *Test:*
  test_out_people_by_role.py.
- `etp.out.a-citation-for-each-statement` — **[PARTIAL]** (#8001) every statement has a citation of its source
  (archive, series, signature, folio or page, date; the time on a recording; the point on a model) in the
  project's style, Chicago unless the project chose another, through the citation renderer that exists, and as
  CSL data; it travels with every export of statements and is on Copy Citation. *Use:* a footnote from any fact.
  *Built:* (audit 2026-12-20, #8183) citations of a document in four styles (`citations/renderer.py`). *Not built:* a citation per statement, CSL output, Copy Citation. *Test:* test_out_statement_citations.py.
- `etp.out.catalogue-records` — **[GAP]** (#8002) a thing has a catalogue record made from the graph, as one
  Linked Art document (its names, its types from accepted categories with their vocabulary addresses, its
  materials and measurements, the provenance events that are stated, and the sources' words about it), checked by
  machine against the published shapes; a person has a record of names as written, the events they have roles in
  and their ties. What the profile cannot say is left out and counted; proposals are not in a record. *Use:* a
  museum or a repository can take the record as it is. *Test:* test_out_catalogue_records.py.
- `etp.out.data-package` — **[PARTIAL]** (#8006) a data package for deposit: the table of each saved view as CSV and
  XLSX with statement ids, the graph as Turtle and JSON-LD, the query that made each table, and a README of
  provenance: the sources cited, the models and prompt versions that proposed and reviewed, what people
  confirmed, what was withheld and why, the licence, the mapping's version. It is a layer of the open bundle,
  described as an RO-Crate by the bundle's own writer, and the same project state gives the same files byte for
  byte. *Use:* the data behind a publication, citable and re-runnable. *Built:* (audit 2026-12-20, #8183) the graph as Turtle and JSON-LD (`api/routes/kg/sparql.py`). *Not built:* the tables, the README, the package. *Test:* test_out_data_package.py.
- `etp.screen.the-exports-are-in-the-export-menu` — **[GAP]** (#8007, #7820) File › Export has TEI with Names and
  Dates, Citations, Catalogue Records and Data Package, each through the export sheet that exists, with the
  report of what is withheld first; a statement has Copy Citation. Identifiers `export.tei`, `export.citations`,
  `export.catalogue-records`, `export.data-package`. *Test:* KGOutputsExportMenuTests.swift.

### More of the graph

"Presumably we can show other stuff of the graph too" (owner, 2026-12-15). Yes; each of these is deterministic,
opens its statements and sources, and assumes no language. The network, its measures and its exports are
`../explore/networks.md`'s (`explore.network.*`, #5551), and the neighbourhood and Find Path routes are built;
what follows reads the event shape and adds the forms that are missing. Flows are above. They come after the
first wave of views; the clusters, the sequences and the small multiples are after Alpha.

- `etp.view.a-graph-is-explored-from-one-entity` — **[PARTIAL]** (#7996) starting from one entity, its neighbours
  through events and ties are shown and each can be expanded in turn, filtered by kind of entity, kind of event,
  role and period; every edge names the rule that made it (`explore.network.edge-rule-is-named`) and opens its
  statements; what was placed stays where it is as more is added. *Built:* (audit 2026-12-20, #8183) a bounded neighbourhood of up to three hops, ranked, with a truncated flag (`api/routes/kg/graph.py`; `fichero-server/tests/unit/api/test_traverse_is_bounded.py`). *Not built:* the filters by kind, role and period, and the named edge rule. *Test:*
  test_graph_explore_paths_cooccurrence.py.
- `etp.view.paths-between-two-entities` — **[PARTIAL]** (#7996) "how are these connected" gives the shortest path
  between two entities and then a stated number more, each step an edge with its statements, over accepted
  statements by default and over proposals too when asked, marked. When there is none it says "no path within
  these sources", with the length and the edges it searched; it never draws a guessed link. *Built:* (audit 2026-12-20, #8183) one shortest path (`knowledge/graph.py`; `fichero-server/tests/unit/kg/test_graph.py`, `TestShortestPath`; `fichero-server/tests/unit/api/test_routes_kg_graph.py::test_shortest_path_reports_edge_length`). *Not built:* the further paths, the statements of each step, the switch to proposals, the "no path" sentence. *Test:*
  test_graph_explore_paths_cooccurrence.py.
- `etp.view.co-occurrence-in-a-document-or-an-event` — **[PARTIAL]** (#7996) the pairs of entities named in the same
  document, or holding roles in the same event, with their counts and the documents; a co-occurrence is kept
  apart from a stated tie and is never drawn as one. *Built:* (audit 2026-12-20, #8183) pairs named in one document, weighted (`api/routes/kg/graph.py`, `api/routes/entity/entities.py`; `fichero-server/tests/unit/kg/test_graph.py`, `TestCooccurrence`). *Not built:* pairs in one event, and the documents of each pair. *Test:* test_graph_explore_paths_cooccurrence.py.
- `etp.screen.the-graph-is-explored-in-the-app` — **[PARTIAL]** (#7997, #7820) the graph view has Explore from Here,
  expansion of a node, the filters, How Are These Connected on two selected entities (the paths listed and
  drawn), and Appears With (a table marked as not a stated tie); every node and edge is also in a table.
  Identifiers `kg.graph.explore`, `kg.graph.expand.<id>`, `kg.graph.paths`, `kg.graph.cooccurrence`. *Built:* (audit 2026-12-20, #8183) the find bar with Back and Forward, and a path between two names (`KGGraphFindBar.swift`, `KGPathChain.swift`; `fichero/Tests/Unit/general/Views/Library/GraphPathBetweenTwoNamesTests.swift`). *Not built:* expand, the filters, Appears With. *Test:*
  KGGraphExplorerTests.swift.
- `etp.view.clusters-and-centrality-are-named-methods` — **[PARTIAL]** (#8008) clusters and measures of centrality
  are computed by named, deterministic methods on a stated set of edges, with the method, its parameters, the
  edges used and the nodes left out shown beside the result (`explore.network.measures-are-named`); the same
  graph gives the same answer. A measure is a count of the record and is never worded as a finding about a
  person. *Built:* (audit 2026-12-20, #8183) centrality, PageRank, Louvain and label propagation with the method as a parameter (`api/routes/kg/graph.py`; `fichero-server/tests/unit/kg/test_graph.py`, `TestCentrality`). *Not built:* the edges used and the nodes left out in the answer, and any screen. *Test:* test_graph_measures_named.py.
- `etp.view.family-trees-and-hierarchies` — **[GAP]** (#7998) a family tree is drawn from kinship as the sources
  state it, by the project's own list of relations, each link opening its statements, a reported or disputed link
  drawn as such, two candidate parents both shown and no kin inferred; the same form shows a place within a place
  with its dates, an office within an institution, and the category tree with its counts. Nothing assumes one
  culture's kinship. *Test:* test_trees_and_hierarchies.py.
- `etp.view.the-usual-order-of-events-and-what-breaks-it` — **[GAP]** (#8009) for the events about one thing,
  person, case or document: the order of their kinds; across many, the most frequent order with its count, and
  the cases that differ, with where. Undated events are left out and counted. A case is said to differ from the
  usual order and is never called an error. *Test:* test_event_sequences.py.
- `etp.view.coverage-on-the-archives-own-structure` — **[GAP]** (#7993) on the archive's own tree (fonds, series,
  folder, document, folio): what is transcribed, extracted, reviewed by a model and decided by a person, as
  counts and shares at each level. *Use:* "folios 14 to 58 are read; 31 were reviewed by a person". *Test:*
  test_coverage_provenance_gaps.py.
- `etp.view.who-proposed-changed-and-confirmed` — **[PARTIAL]** (#7993) how many statements each model and prompt
  version proposed, how many a review kept, fixed or rejected and for which reasons, and how many a person
  confirmed, changed or rejected, by folder and by period; copied as a table for a methods section. *Built:* (audit 2026-12-20, #8183) precision per maker from people's decisions (`knowledge/review_precision.py`; `fichero-server/tests/unit/knowledge/test_precision_from_review_decisions.py::test_two_makers_one_reviewed_one_not`). *Not built:* the review stage's counts, by folder and period. *Test:*
  test_coverage_provenance_gaps.py.
- `etp.view.uncertainty-and-gaps` — **[PARTIAL]** (#7993) lists of statements with no date, place or amount where
  their kind expects one; resting on one source; on a span a check flagged or a passage the transcription marks
  unclear; only reported; or disputed. None of it is a score of a source's truth. *Built:* (audit 2026-12-20, #8183) one source against several per triple (`api/routes/kg/triangulation.py`; `fichero-server/tests/unit/kg/test_triangulation.py`) and gaps in a series of numbers (`knowledge/implied_gaps.py`). *Not built:* the lists this line names. *Test:*
  test_coverage_provenance_gaps.py.
- `etp.view.the-projects-vocabulary-in-use` — **[GAP]** (#7994) the project's kinds, categories, kinds of event,
  roles, relation types, units and genres, each with how many entities or statements use it, how many of those
  are proposed, the sources' terms filed under it, and what is defined and unused; the role and event words the
  lists lacked are shown for adding. It fills the one table of `ontology.browse.is-a-table-of-what-is-used`.
  *Test:* test_vocabulary_in_use.py.
- `etp.view.small-multiples-and-two-collections-compared` — **[GAP]** (#8010) any count is repeated as small
  panels by folder, period, place or category on one scale, with the number in each; two sets (folders, periods,
  saved views, or two projects the person may read, each through its own gate) are compared side by side as
  counts and shares with the difference. Across projects a category is matched by a shared vocabulary address or
  a mapping the person makes, never by its label alone. *Test:* test_small_multiples_and_compare_collections.py.
- `etp.screen.trees-sequences-measures-and-multiples` — **[GAP]** (#8011, #7820) the tree form, the sequence
  strips, the measures panel with its method in words, and Small Multiples and Compare With on a chart, each with
  a table form. Identifiers `kg.tree`, `kg.sequence`, `kg.graph.measures`, `kg.chart.multiples`,
  `kg.chart.compare`. *Test:* KGTreesSequencesMultiplesTests.swift.
- `etp.screen.coverage-provenance-gaps-and-vocabulary` — **[GAP]** (#7995, #7820) Coverage as the archive's tree
  with a bar at each level; Provenance as a table and a stacked bar with Copy as Table; Gaps as lists; Vocabulary
  as the one table with the sources' terms under each entry; every count opens what it counts. Identifiers
  `kg.coverage`, `kg.provenance`, `kg.gaps`, `kg.vocabulary`. *Test:* KGCoverageVocabularyTests.swift.

## Automatically, and where you look

**The owner's rule (R48).** "Should we be able to do lots of this automatically in the UX?" Yes. A person adds
sources and, without designing anything, finds them read, extracted, reviewed and checked, with the results
where they already look and one list of what needs them. The Recipe Designer stays the place to see and change
the pipeline (`etp.recipe.knowledge-pipeline-is-five-stages`); nobody has to open it.

- `etp.auto.adding-sources-runs-the-knowledge-recipe` — **[PARTIAL]** (#7974; R48) adding sources queues the
  project's default knowledge recipe for them in the background: transcribe where needed, extract, review, the
  generic checks, write. A new project has a default recipe, so nothing must be designed first. It runs on a
  local model unless the project chose a cloud model, and then only under the cap (`ai.where.cloud-spend-cap`);
  the living-person check and the rights gate stand before anything is sent, and a page they hold is done locally
  or put on Waiting for You. The run is an ordinary run: it can be paused, resumed and cancelled, and what it
  finished stays. A project setting says: **run everything automatically** (the default), **extraction only**, or
  **ask first** (nothing is queued; the person is offered the run with its estimate). *Use:* a tester drops in a
  folder and comes back to statements. *Built:* (audit 2026-12-20, #8183) new material runs the project's recipe after Start, unless the project says nothing runs by itself (`recipes/runner.py`; `fichero-server/tests/unit/recipes/test_step_rerun_on_folder.py::test_new_material_runs_the_steps_by_itself_only_when_the_project_runs_automatically`). *Not built:* the knowledge recipe as the default, "extraction only" and "ask first". *Test:* test_auto_run_on_added_sources.py.
- `etp.auto.a-rerun-does-only-what-changed-and-keeps-what-was-decided` — **[PARTIAL]** (#7980; R48) a run works only
  on what changed: a new page, a corrected transcription, or a model the person chose to run again with. An
  unchanged page costs nothing. On a corrected page the evidence is re-anchored first
  (`etp.statement.evidence-is-re-anchored-when-the-transcription-changes`) and only the changed passages are read
  again; what a person decided is kept and compared, never replaced, and every replaced proposal is a revision.
  *Use:* fixing one line does not undo an afternoon's confirming. *Built:* (audit 2026-12-20, #8183) only new, changed or missed material is read again (`fichero-server/tests/unit/recipes/test_step_rerun_on_folder.py::test_unchanged_material_imported_again_is_not_read_again`, `::test_a_run_says_what_it_missed_and_running_again_reads_only_that`). *Not built:* re-anchoring, and decisions kept as revisions. *Test:* test_auto_rerun_is_incremental.py.
- `etp.screen.the-run-is-seen-set-and-announced` — **[PARTIAL]** (#7975, #7820; R48) a folder being worked shows its
  progress, and the Activity window shows the stage, the pages done, the time left, where it runs and what it has
  cost (`activity.run.where-and-estimate`), with Pause, Resume and Cancel. The setting "Knowledge runs:
  Automatically / Extraction only / Ask first" is in the project's settings. When a folder's run finishes, a
  notification, if the person allows them (`settings.general.notify-recipe-finished`), and a line in the Activity
  window give its counts and how many items need their eye, and open the folder's Overview or the review queue.
  Identifiers `kg.run.progress.<folder>`, `kg.run.pause`, `kg.run.cancel`, `settings.project.knowledge-runs`,
  `kg.run.finished.<folder>`. *Built:* (audit 2026-12-20, #8183) the run strip with pause and cancel (`ProjectRunStrip.swift`; `fichero/Tests/Unit/general/Models/ProjectRunStripTests.swift`) and a workflow notification. *Not built:* the Knowledge runs setting and the folder's counts. *Test:* KGAutoRunTests.swift.
- `etp.auto.every-folder-has-an-overview` — **[GAP]** (#7976; R48) every folder, and the project, has an overview
  made from the graph with no model: its counts (documents; pages read, extracted and reviewed; statements by
  state), its calendar of documents, index, glossary, valuations as a table and a chart, what needs your eye,
  people by role, map and timeline. Each section is the head of a view with its query; a section whose view is
  not built is absent, and one with no data says so. It is made again when a run finishes or a decision is made
  in the folder. *Use:* what is in this box, an hour after it was scanned. *Test:* test_folder_overview.py.
- `etp.screen.the-folder-overview-page` — **[GAP]** (#7977, #7820; R48) selecting a folder offers Overview beside
  its contents: the sections as cards in a fixed order, each with See All, each row, bar and pin opening its
  statements and their words on the page; "Updating" while a run is going, and "Not read yet" with Run when
  nothing has been extracted. Search finds everything the Overview shows. Identifiers `kg.overview`,
  `kg.overview.section.<name>`, `kg.overview.section.<name>.see-all`. *Use:* Alpha 1's first sight of the graph.
  *Test:* KGFolderOverviewTests.swift.
- `etp.screen.results-are-where-the-document-is` — **[PARTIAL]** (#7990, #7820; R48) a document's Inspector has a
  Knowledge section: its calendar entry as a summary line, its paragraph, its statements, and a badge with the
  number of items that need a person's eye, which opens them; a document not yet read says so, with Run. An
  entity's page shows its life, its paragraph, its history and its links (`kg/people-and-lives.md`; Alpha rows 23
  to 26). Identifiers `inspector.knowledge`, `inspector.knowledge.regest`, `inspector.knowledge.badge`. *Built:* (audit 2026-12-20, #8183) the Inspector's Knowledge tab with the document's entities and statements (`DocumentInspectorEntitiesTab.swift`). *Not built:* the calendar entry, the paragraph, the badge, Run. *Test:*
  KGInspectorResultsTests.swift.
- `etp.review.one-queue-for-what-needs-a-person` — **[PARTIAL]** (#7978; R48) everything that waits for a person is
  in one queue: failed checks, proposed categories and memberships, proposals that two mentions are one entity,
  disagreements, statements whose evidence changed, predictions, and what is held on Waiting for You. Each item
  has a kind and a reason as codes, what proposed it, and the statements it concerns. A person decides many at
  once (accept, refuse, fix), as one audited batch with one undo, through each item's own action, so a fix is a
  revision. An item leaves when it is decided or its cause is gone. The statement review queue that is built
  (`kg.claim.review-queue`, #372) is part of it. Proposals that already exist and were never decided, in a graph
  of any age, are in it from the first day, oldest first. *Use:* twenty minutes in one list leave a folder
  better. *Built:* (audit 2026-12-20, #8183) separate queues: same-entity pairs (`api/routes/kg/review.py`; `fichero-server/tests/unit/kg/test_review_queue.py::test_accept_reassigns_claims_and_folds_aliases`) and unreviewed statements (`api/routes/claim/curation.py`). *Not built:* the one queue, its kinds and reasons, decisions in bulk with one undo. *Test:* test_review_queue.py.
- `etp.screen.the-review-queue` — **[PARTIAL]** (#7979, #7820; R48) Knowledge › Needs Your Eye, with its count:
  filtered by kind of item and by folder, each row showing what is proposed, why (in the reader's language), by
  what, and the words on the page beside it; Accept, Refuse and Fix on one or many, by keyboard too; Undo undoes
  the batch. Identifiers `kg.queue`, `kg.queue.filter.kind`, `kg.queue.row.<id>`, `kg.queue.accept`,
  `kg.queue.refuse`, `kg.queue.fix`. *Built:* (audit 2026-12-20, #8183) separate sheets for statements and same-person pairs (`fichero/Tests/Unit/general/Models/StatementReviewQueueModelTests.swift`, `fichero/Tests/Unit/general/Models/SamePersonPairsModelTests.swift`). Updated #8862: the model reads the generated `QueueListResponse`, not `Data`. *Not built:* Knowledge › Needs Your Eye. *Test:* KGReviewQueueTests.swift.

### The Statements recipe, in plain words

**The owner's rule (R52).** "We can't call it that. But need good UX." The recipe a person sees is the
**Statements** recipe. "SVO" appears in no screen, help page or menu; the code may keep its names.

| Stage, as a person reads it | What it is |
|---|---|
| 1. Find statements | extraction (`etp.extract.a-model-extracts-into-the-shape`) |
| 2. Check statements (second opinion) | the review by page (`etp.extract.a-review-model-judges-each-statement-by-page`) and the generic checks |
| 3. Check the write-ups | render, review, repair (`etp.recipe.outputs-are-reviewed-and-findings-become-graph-fixes`) |
| 4. Ask me | the one review queue (`etp.review.one-queue-for-what-needs-a-person`) |

- `etp.recipe.the-statements-recipe-in-plain-words` — **[PARTIAL]** (#8024; R52) the knowledge recipe is named
  Statements wherever a person reads it, and its stages are Find statements, Check statements (second opinion),
  Check the write-ups, and Ask me. Its options, with their defaults: **what to look for** (people, places,
  things, money, dates; all); **second opinion** (off, a local model, a cloud model under the cap; local);
  **check the write-ups** (off, biographies, or biographies with paragraphs and the calendar; biographies);
  **corrections** (always ask me, or apply when the confidence is at least 0.9 and ask otherwise; always ask);
  **new categories** (freely, with my approval, never; freely); **language of the write-ups** (the source's,
  mine, both; both); **when to run** (every import, or when I ask; every import). Each option is the setting the
  engine already has under R47, R48 and R51, not a second one; "extraction only" is second opinion off with the
  write-ups off. No string a person reads says "SVO". *Use:* a historian sets up the reading of a box of papers
  by answering seven plain questions, or none. *Built:* (audit 2026-12-20, #8183) a Statements stage with a "Find statements" step (`recipes/stages.py`, `recipes/assemble.py`). *Not built:* the other stages and the seven options; "SVO" is still read in `resources/default_workflows/catalogue_stage_3_extract_svo.json` and the app's `InspectorTab.swift` and `WorkflowSuggestionPolicy.swift`. *Test:* test_no_svo_in_user_facing_strings.py.
- `etp.screen.the-statements-recipe-and-its-options` — **[GAP]** (#8024, #7820; R52) the Recipe Designer shows
  the Statements recipe as its four stages with the seven options, each with help text and its default; and every
  folder being read has a progress line, in the Activity window and on the folder, of the form "<folder>: 9 pages
  read, 134 statements, 23 corrections waiting". Identifiers `designer.statements`,
  `designer.statements.look-for.<what>`, `designer.statements.second-opinion`, `designer.statements.write-ups`,
  `designer.statements.corrections`, `designer.statements.new-categories`, `designer.statements.language`,
  `designer.statements.when`, `kg.run.line.<folder>`. *Test:* KGStatementsRecipeTests.swift.

### Render, review, repair

**The owner's rule (R51).** "Can't we do this to improve the graph?" Yes; "we can do UX for this. Or as part of
the recipe step for statements": both. What Fichero writes from the graph is the best test of the graph: a
biography that reads wrongly shows a statement with no buyer, two entities that are one, a kind that is wrong.
So the outputs are read back against their pages, and what is wrong in the graph is offered as a fix.

1. The deterministic outputs are made from the graph: the biography first, then the paragraph, the calendar and
   the index.
2. A review model reads each output beside the pages it cites.
3. Every finding whose cause is in the graph becomes a typed proposal of a fix, with a verbatim quotation as
   evidence, a reason and a confidence.
4. The proposals go to the one review queue; the project says whether to ask always (the default) or accept
   by itself above a threshold.
5. An accepted fix is a revision (#7972); the output is made again; the loop runs until a pass finds nothing new.

A finding whose cause is a template goes to a list for the renderer, never to the graph. Nothing in it knows any
one corpus.

- `etp.recipe.outputs-are-reviewed-and-findings-become-graph-fixes` — **[GAP]** (#8021; R51) the statement recipe
  has a stage, **Review against outputs**, directly after Extract statements and Review statements, and it is
  part of the default automatic run. For the entities and documents a run touched, or for one entity on demand,
  it makes the outputs, gives a review model each output's sentences with their statements beside the passages
  they cite, and takes back findings. Each finding names its cause: the **graph**, which gives one proposal of a
  fix, of one of eight kinds (`add_statement`, `change_statement`, `split_entity`, `merge_entities`,
  `change_kind`, `change_role`, `add_reading`, `add_name_part`), with a verbatim quotation, a reason as a code
  and in words, and a confidence; a **template**, which is written to a list for the renderer with the template
  and the language, and changes no data; or the **source** itself, which gives at most a proposed reading. The
  stage's settings are whether it runs, which outputs it reads (biography, paragraph, calendar), the review model
  (local by default; a cloud model only if chosen and under the cap), and whether fixes are always asked (the
  default) or accepted above a threshold the person sets. A fix accepted that way is applied by the same actions
  as a person's, is a revision marked as a model's, never counts as a person's confirmation, never overrides a
  person's decision, and can be undone in bulk; joining or splitting entities, and changing a person's kind, are
  never accepted that way. After fixes the outputs are made again and the stage may run again; it stops when a
  pass finds nothing new or after a stated number of passes, and never proposes again what a person refused. It
  records which outputs were reviewed. The review model never rewrites an output: it fixes the graph or reports
  the template. *Use:* the graph gets better by being read. *RDF:* an accepted fix is the row "An earlier version
  of a statement"; a proposal is the row "Proposed, reviewed, confirmed". *Test:* test_render_review_repair_loop.py.
- `etp.extract.a-graph-fix-proposal-is-checked-before-it-is-shown` — **[GAP]** (#8020; R51) before a proposed fix
  is stored, deterministic checks hold it to the page and to the graph: its quotation is a verbatim slice of the
  reading it names, by the grounding check; its operation is one of the eight; everything it names exists; a kind
  is on the closed list and a role on the project's list; a join is of entities of compatible kinds and a split
  names statements that belong to the entity; and one a person already refused is dropped. A proposal that fails
  is refused with a reason code and counted, and is never shown as a fix. A proposal changes nothing until it is
  accepted, and then only through the actions that exist. A proposal that names a kind outside the closed list
  has that kind set to none and is flagged; nothing adds a kind. *Test:* test_graph_fix_proposal_checks.py.
- `etp.screen.graph-fix-proposals-are-seen-and-decided` — **[GAP]** (#8022, #7820; R51) Needs Your Eye has the
  kind Graph Fixes: each says the operation in words, what would change, the quotation that opens its page, the
  sentence that prompted it, the reason, the confidence and what proposed it, with Accept, Refuse and Fix, on one
  or many; the list can be grouped by the output the proposals came from (one group for each biography) or flat;
  fixes accepted automatically are filtered and undone together. The Recipe Designer shows Review against outputs
  as one block after Review statements, with its four settings. Identifiers `kg.queue.fix-proposal.<id>`,
  `kg.queue.fix-proposal.evidence`, `designer.stage.review-outputs`, `settings.project.graph-fixes`. *Test:*
  KGGraphFixProposalsTests.swift.
- `etp.screen.a-flagged-sentence-is-fixed-where-it-is-read` — **[GAP]** (#8023, #7820; R51) a sentence of a
  biography or a paragraph that has an open finding carries a mark; clicking it shows the finding, the source's
  words and the proposed fix, with Accept and Reject, and the text is drawn again at once. Check This Biography
  on any entity's page runs the loop for that entity. The folder's Overview says how many of its outputs have
  been reviewed. Identifiers `kg.biography.sentence.<id>.mark`, `kg.finding.popover`, `kg.finding.accept`,
  `kg.finding.reject`, `kg.biography.check`, `kg.overview.outputs-reviewed`. *Use:* Alpha 1: a historian reading
  a biography fixes the graph without leaving the page. *Test:* KGOutputMarksInlineTests.swift.

### The baseline: the graph that exists

A real library's graph, made by the extractor that is shipped, was read on 2026-12-15 (a read-only copy) and
fails plain checks. It is the baseline the work of this section is measured from:

- 65 entities and 18 statements over 14 of 858 page images; the extractor was a small cloud model.
- Most statements have a date as their subject ("1770 · covers · the volume"), a slug for a verb and a whole
  clause as their object. None has an amount, a role, a reviewer, or a check that its words are on the page.
- Kinds are wrong: saints and images of the Virgin typed as person, place or event; a city as a person; a
  fabric as an organisation; the crying of a sale as an event.
- Many entities are in no statement; six proposals that two entities are the same were never decided.

Three things follow. The graph that exists is not thrown away; the checks run over it and say this, as a view;
and what was left undecided comes to the person.

- `etp.auto.an-existing-graph-is-kept-as-an-earlier-layer` — **[GAP]** (#7980; #7972) when the new recipe is run
  over a library that already has a graph, nothing that exists is deleted: every entity and statement of the
  older extractor is kept as an **earlier layer**, labelled with what made it. Where a new statement rests on the
  same passage as an old one, it supersedes it through a revision (`etp.statement.every-change-is-a-revision`),
  the old row being the earlier version; an old statement nothing supersedes stays, marked as from the earlier
  run, out of views by default and one filter away. What a person decided on an old row is carried to its
  successor, or kept and listed; what was never decided goes to the review queue. The earlier layer can be shown,
  compared with the new one and restored. *Use:* a library extracted last year is read again with a better recipe
  and loses nothing. *RDF:* `prov:wasRevisionOf` from the new statement to the old; the earlier layer is exported
  only when asked. *Test:* test_rerun_keeps_the_earlier_layer.py.
- `etp.view.graph-health-of-an-existing-graph` — **[PARTIAL]** (#8012) the deterministic checks run over any stored
  graph, whatever made it, and report its health as a view: counts of entities, statements and pages covered;
  statements whose words are not a slice of their page or that have none, whose subject is a date, a number or a
  clause, whose verb is a slug, whose object is a clause, that lack a speaker, a reviewer or an amount their
  words hold; entities with a kind outside the closed list, with a kind a plain cue contradicts (flagged, never
  changed), in no statement, or differing from another only by spelling; and proposals nobody decided, by age.
  Each flag has a reason code and opens what it concerns, by folder and by the extractor that wrote it. It
  corrects and deletes nothing, uses no model, and the same graph gives the same report. A kind is flagged by
  generic rules and, where one is set up, by the review model's reading with its reason, the two kept apart. Once
  a library has been run again, the earlier layer and the new run are compared side by side: the same counts and
  flags for each, with what was superseded, carried and left. It is the second built-in set of views (R49).
  *Use:* before re-running a library, its owner sees what state it is in, in numbers. *Built:* (audit 2026-12-20, #8183) the project's counts (`api/routes/kg/graph.py`, `/metrics`; `fichero-server/tests/unit/api/test_routes_kg_graph.py::test_metrics_counts_rows_and_claim_entity_links`); the checks run on the write path only. *Not built:* the checks over a stored graph and the flag table. *Test:*
  test_graph_health_of_existing_graph.py.
- `etp.screen.the-graph-health-page` — **[GAP]** (#8013, #7820) Knowledge › Graph Health shows the counts, each
  flag as a row with its reason in the reader's language and its number, opening its statements or entities; the
  undecided proposals with the way to the review queue; the coverage; and Run Again with the Current Recipe,
  which shows the estimate and says that what exists is kept as an earlier layer. Identifiers `kg.health`,
  `kg.health.flag.<code>`, `kg.health.undecided`, `kg.health.run-again`. *Use:* "18 statements over 14 of 858
  pages; 11 have a date as their subject; 6 proposals were never decided". *Test:* KGGraphHealthTests.swift.

### Predictions

A run over a reviewed set of pages on 2026-12-15 showed which predictions can be trusted to a rule and which
cannot. They feed the Suggested section (`etp.screen.suggested-shows-what-is-built`) and the one review queue.
The learned predictor (`kg/kg-predictions.md`; link prediction with the models that are built; Alpha rows 89
and 90) keeps its lines and feeds the same two places once a graph is large enough to train on.

- `etp.predict.structural-predictions-are-deterministic-and-reasoned` — **[PARTIAL]** (#7999) three predictions are
  made by stated rules, with no model: that two entities on different pages are the same (the same kind and
  similar names, with the words they share and the words that differ); what an unreadable unit is, from the other
  prices for each on the same page when they agree; and who a missing official is, from those who sign the same
  folio or the neighbouring acts. Each shows its evidence, its method and its score, is listed in the review
  queue and in Suggested, and counts for nothing in any view, total or export until a person accepts it; a
  refusal is remembered. *Use:* "perhaps the same estate: five of six words shared, both places" is offered, and
  the historian says yes. *RDF:* a prediction is the row "Proposed, reviewed, confirmed" with its method and score; nothing is
  exported as stated. *Built:* (audit 2026-12-20, #8183) the first of the three, the same entity across pages, with its method and reason (`knowledge/graph.py`, `api/routes/kg/review.py`; `fichero-server/tests/unit/kg/test_variant_spellings_to_spec.py::test_kg_entity_variant_spellings_proposed__the_same_name_written_differently_is_found`, `fichero-server/tests/unit/kg/test_graph.py`, `TestGraphContextMergeCandidates`). *Not built:* the unit and the missing official. *Test:* test_structural_predictions.py.
- `etp.predict.meaning-is-never-predicted-from-spelling-alone` — **[GAP]** (#7999) what an unidentified term is,
  or which category it belongs to, is never proposed from the likeness of its spelling to another word (a run
  proposed a hut for a kind of wood, and an axe for "another of the same"). A proposal of meaning comes from the
  review model reading the passage, or from a dictionary or vocabulary the project added, and says which; where
  nothing fits and the project allows it, a category may be made (R47). Words that mean "another" or "the said",
  in any language, point to the thing of the line before, or are left unresolved. *Test:*
  test_meaning_not_from_spelling.py.

### Behaviours: colonial records, review queue (cited from section M of `kg-entities-and-statements.md`)

The full behaviour, its found counts and its test are in section M of `kg/kg-entities-and-statements.md`; each line
here names the same identifier and does not restate it.

- `etp.colonial.non-entities-reviewed-out` — **[GAP]** (#8363) a model pass reviews each entity with its excerpt and
  proposes keep, retype, merge or reject, and a person accepts; the extractor skips page furniture. Full:
  `kg.review.non-entities-are-reviewed-out`. *Test (to write):* test_non_entity_review_pass.py.
- `etp.colonial.review-trail-and-precision` — **[GAP]** (#8365) every extraction run ends in the review queue, each
  entity and claim records its reviewer, what and when, and each model's precision comes from the reviewed sample.
  Full: `kg.review.review-trail-and-precision`. *Test (to write):* test_review_trail_and_precision.py.
