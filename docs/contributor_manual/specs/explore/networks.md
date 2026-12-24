# Explore: networks — people and other things joined — Design Spec (#5032)

> Milestone: explore
> Manual: TBD — a section of "Exploring a project": a person's network; what an edge is and
> what it was built from; the confidence and "who says so" controls; the network "as of" a
> year; sending a network to Gephi.
>
> **Status: DRAFT — first pass, 2026-09-20.** Foundation, words and common rules: `explore.md`.

## Intent (the design)

The knowledge graph is already a prosopography: people, places, organisations and events joined
by claims that carry dates, confidence and sources. This family lets a researcher SEE it as a
network: who is tied to whom, how strongly, on what evidence, and **as of when**. Two lessons
from the references shape it. From Six Degrees of Francis Bacon: a relationship inferred from
texts is shown as inferred, and the confidence threshold is a control the researcher slides.
From nodegoat: every relation has dates, so a network without a date is a fiction; it is always
"as of".

The cheapest honest route comes first: **export the network and open it in Gephi or Retina.**
That costs an exporter and no new renderer, and it is slice 2 of the build order. Drawing inside
the app comes after, for the sizes a researcher actually reads: a person's neighbourhood, a
folder, a diary year.

Lives in: the native graph (`Views/Library/ViewModes/Graph/Ontology/ForceDirectedGraphView.swift`)
promoted from the Reader to a Library view mode for entities and claims, and kept as a Reader
rendition for one document or one entity. The engine's graph routes
(`api/routes/kg/graph.py`, on networkx) supply the analysis.

## Prior art

CBDB (structured associations, export to Gephi, Pajek and GIS), Six Degrees of Francis Bacon
(confidence as a control; scholars correct the inference), nodegoat (time-aware traversal),
Gephi's GEXF (which has native support for nodes and edges that exist only between dates) and
GraphML, Retina for sharing, sigma.js and graphology if a web drawing is ever needed. The
factoid model already used by the knowledge graph is what makes an edge resolvable to its
sources.

## What exists

- A native force-directed graph: entities as nodes, claim co-occurrence as edges, a neighbour
  limit of 30, zoom and pan, selection drives knowledge-graph focus. Reader tab only, one
  document. No time, no confidence control, no statement of what an edge is built from.
- Engine analysis with no app surface: centrality, PageRank, communities, components,
  triangles, clustering, paths, traversal, neighbourhood, structural similarity; link
  prediction (`../kg/kg-predictions.md`, "What exists today"). None takes a time argument.
  Measured 2026-11-20 (`../kg/kg-store-and-query.md`): each of these reads the whole statements
  table per call or per change (3 to 4 s at 50,000 statements, 16 to 20 s at 500,000);
  traversal walks statement-to-statement links by the fields the link has
  (`kg.query.traverse-reads-real-links`, #6759). A network view is built on the store that spec
  describes, after its Stage 2.
- Claims carry dates, confidence, `created_by` and a source anchor. `created_by` is not yet
  truthful for machine claims (→ #4868, → #4869).
- RDF export (Turtle, JSON-LD) and a SPARQL console exist. **No GEXF or GraphML exporter.**

## What the person sees (the Drawing view, #8145)

Written for the Drawing view only; the working graph view's screens are described when its slice is specified.

- **Where it opens.** In the Library's network view mode, one control in the view's bar switches between "Graph"
  and "Drawing". On one entity, "Show as Drawing" in the entity's menu opens the same view on that entity's
  neighbourhood. "Export Drawing" is in the File menu's export group and in the view's bar.
- **What is on the sheet.** A paper-coloured sheet with the drawing, the caption block in a corner, and above it
  the controls the two views share (the set, the edge rule, the period, the confidence control) and the layout
  choice (Timeline or Radial).
- **Empty.** A set with no edge under the chosen rule, period and confidence draws an empty sheet with the caption
  block and one line saying which of the three removed the edges and how many are undated, with "Include undated"
  and "Widen the period" beside it. A set over the size limit is not empty: it says it is too large
  (`explore.network.drawing.too-large-says-so`).
- **Loading.** While the route answers and the layout runs, the sheet shows the previous drawing dimmed, or, the
  first time, the blank sheet with "Drawing N nodes and M edges". Nothing moves into place: the drawing appears
  whole. The controls stay usable and a new choice cancels the run in progress.
- **Error.** When the route fails, the sheet says so in one sentence with the engine's reason and "Try Again"; the
  last drawing is not left on the sheet as if it were current. A failed export names the file and the reason and
  leaves no partial file.
- **Acceptance.** On the demo project, a person opens one entity's network, switches to "Drawing", sees names
  beside circles and labelled arcs with a caption that says "from N documents", chooses an arc and reads its
  passage in the Source view, and exports a PDF that prints on one A4 sheet with every name readable.

## Behaviors

What a network is
- `explore.network.edge-rule-is-named` — **[GAP]** (#5032) a network is always made by a named
  rule, shown on the view: joined by a claim of chosen kinds; named in the same entry; in the
  same place on the same day. The same people give a different network under each.
- `explore.network.edge-opens-its-evidence` — **[GAP]** (#5032) choosing an edge selects the
  claims and passages it was built from; choosing a node selects the entity. The Source view,
  Reader and Inspector follow.
- `explore.network.edge-weight-is-a-count-of-evidence` — **[GAP]** (#5032) an edge's thickness
  says how much evidence stands behind it, and its drawing (solid, dashed) whether any of that
  evidence is stated in a source or all of it is inferred.
- `explore.network.of-any-set` — **[PARTIAL]** (#5032) a network can be asked for on one entity
  (its neighbourhood, to a chosen depth), a folder, a search result, or a collection of
  entities or claims, as a Library view mode. Built only for one document's entities, as a
  Reader tab.
- `explore.network.kinds-of-node` — **[GAP]** (#5032) people only, or people with places,
  organisations and events, is a control; node colour says kind (the existing entity-kind
  palette), node size a chosen measure.

Inferred, and who says so
- `explore.network.confidence-is-a-control` — **[GAP]** (#5032, depends on → #4868, → #4869) a
  minimum-confidence control adds and removes edges as it moves; a second control filters by
  who asserted the evidence (a person, a model, a rule).

Suggested links in a network (off by default, drawn dashed and hollow, labelled with their method, in no weight
or measure, accepted by a person as the person's inference) are `kg.predict.shown-in-the-network`,
`kg.predict.drawn-unlike-a-statement` and `kg.predict.accept-makes-a-persons-inference` in
`../kg/kg-predictions.md` (the line `explore.network.predicted-links-are-suggestions` was retired into them on
2026-12-09).

- `explore.network.curation-in-place` — **[GAP]** (#5032) from an edge or a node a researcher can
  reach the existing actions (confirm or reject a claim, merge or split an entity). The network
  adds no editing of its own.

As of
- `explore.network.as-of` — **[GAP]** (#5032) the network obeys the shared "as of" control: an
  edge is drawn only while its evidence says the relation held; an edge whose dates are
  uncertain is drawn as uncertain inside its possible span; an undated edge is drawn only when
  "include undated" is on, and the count of undated edges is always shown.
- `explore.network.engine-routes-take-a-time` — **[GAP]** (#5032) the engine's neighbourhood,
  centrality and community routes accept an "as of" window, so that "who was central in 1926"
  is a real question, not a filter applied after the fact.
- `explore.network.layout-stays-put-through-time` — **[GAP]** (#5032) while "as of" moves or
  plays, nodes keep their places; edges and nodes appear and fade. A layout that reshuffles on
  every tick cannot be read.

Reading a network
- `explore.network.measures-are-named` — **[GAP]** (#5032) sizing or ranking by a measure
  (degree, betweenness, PageRank) names the measure and links to a plain-words note on what it
  does and does not mean. Communities are offered as a colour, marked as a method's suggestion.
- `explore.network.as-a-table` — **[GAP]** (#5032) the same network is always available as two
  tables (nodes, edges) with the same selection; this is also its accessible form.
- `explore.network.large-networks-aggregate` — **[GAP]** (#5032) above a stated size the view
  draws communities as single marks that open, and offers "export and open in Gephi" rather
  than a hairball.
- `explore.network.layout-is-a-method` — **[GAP]** (#5032) the layout (force-directed,
  circular, by community) is a named method with a fixed, shown seed, so the same set and
  settings give the same picture.

Out
- `explore.network.gexf-and-graphml-out` — **[GAP]** (#5034) the network of any set leaves as
  GEXF (with the dates on nodes and edges, which GEXF supports natively) and as GraphML. Every
  node and edge carries its kind, dates, confidence, asserter, the rule that made it, and the
  citable references of its evidence. Rights are applied.
- `explore.network.export-is-the-first-slice` — **[GAP]** (#5034) the exporter ships BEFORE any
  new network drawing, so that Gephi and Retina are usable at once.
- `explore.network.rdf-out-carries-authorship` — **[PARTIAL]** (#5032) the existing RDF export
  is the linked-open-data form of the same network. It is built; claim authorship is absent
  from it today (`export/exporter.md`'s design note), which publishing needs.

Networks of people and things (owner 2026-11-30)
- `explore.network.joined-by-a-transaction` — **[GAP]** (#5032 → #NEW-13) one of the named edge rules
  (`explore.network.edge-rule-is-named`) is "joined by a transaction": a person and a thing are joined by each event
  in which the person acquires or disposes of the thing, drawn as two kinds of node; the same rule can be folded to
  people only (two people joined when one acquired what the other disposed of, or when both acquired at the same
  sale) and the view says which folding is on; an edge's weight is the count of events, or the sum of their amounts
  in ONE unit system named on the view, never a mix; an edge opens its rows and their lines; a person listed among
  goods is a person node and is never drawn as a thing; proposed events are drawn hollow and are left out of every
  weight. The engine's graph routes (`api/routes/kg/graph.py`) take no edge rule today.
  *Test (to write):* test_network_edge_rule_transaction.py.

A Drawing of a network (owner 2026-12-18)

A second way to see the same network, beside the working graph view: a still, monochrome drawing on a paper ground,
in the language of twentieth-century hand-drawn narrative network diagrams (small circles with names beside them, long
curved arcs, a caption in the corner). It takes the drawing language only; it reproduces no existing drawing. It reads
what the working view reads: each edge's when, where, confidence band and source span, as `../kg/kg-rendering.md`
gives them (`kg.render.when-is-on-the-statement`, `kg.render.where-is-on-the-statement`,
`kg.render.bands-come-from-the-engine`, `kg.render.date-is-never-a-node`). The working view is for finding and
correcting; the Drawing is for reading and for print.

- `explore.network.drawing.is-a-second-view` — **[GAP]** (#8145) a network has two views, "Graph" (the working
  force-directed view) and "Drawing", switched by one control in the network view mode. Both show the same set, the
  same edge rule, the same "as of" and confidence settings and the same selection; switching changes none of them.
  A Drawing covers a period (a from and a to, the shared "as of" control widened to a span) and not one moment.
  *Test (to write):* NetworkDrawingLayoutTests.swift.
- `explore.network.drawing.data-comes-from-one-route` — **[GAP]** (#8145) the engine gives a Drawing its network in
  one answer (a `drawing` route beside the neighbourhood route in `api/routes/kg/graph.py`), for one entity to a
  chosen depth or for a set, over a period. Each node has its id, name, kind and earliest date in the period. Each
  edge has its two ids, its direction (from the statement's subject to its object; none for a symmetric relation),
  its label text, its date as written and its normalised span, its `confidence_band` and `epistemic_status`, the
  count of statements behind it, their statement ids, and two fields the engine decides so the app holds no rule:
  `line` (`solid` or `dashed`) and `ended` (true or false). The answer also carries the count of distinct source
  documents, the count of undated edges, and the count of anything left out and why. A name that is a phrase and
  not a known name is never a node. The route writes nothing (`explore.action.reads-write-nothing`).
  *Test (to write):* test_network_drawing_route.py.
- `explore.network.drawing.pencil-on-paper` — **[GAP]** (#8145) a Drawing uses one ink on one ground: thin graphite
  lines and type on a warm paper colour, the same in the light and the dark appearance (it is a picture of a sheet of
  paper), and black on white under Increase Contrast. No colour carries meaning, so
  `explore.network.kinds-of-node`'s colour does not apply here: kind is told by the mark. Type is a system typeface
  (no font is bundled), names in small capitals. At least a third of the sheet is empty at the stated size limit.
  *Test (to write):* NetworkDrawingLayoutTests.swift.
- `explore.network.drawing.nodes-are-circles-with-names-beside` — **[GAP]** (#8145) a person is a small hollow
  circle; an organisation or a group is a larger hollow circle; a place or an event is a small hollow circle whose
  name is set in italics. The name is written beside the circle, never inside a box. The focus of a radial Drawing is
  a double circle; the nodes that lead a chosen measure are filled, and the caption names the measure
  (`explore.network.measures-are-named`). A name is placed at the first of four positions (right, left, below, above)
  where it overlaps no circle, arc label or other name.
  *Test (to write):* NetworkDrawingLabelTests.swift.
- `explore.network.drawing.edges-are-circular-arcs` — **[GAP]** (#8145) every edge is ONE circular arc (a centre, a
  radius, a start and an end angle), never a straight line, a polyline or a free curve, so the screen, the PDF and
  the SVG draw the same geometry. An arrowhead at the object's end, tangent to the arc, shows direction; a symmetric
  relation has none. Several edges between the same two nodes share a chord and step in radius. Line weight has two
  steps only (one statement; more than one), the Drawing's form of `explore.network.edge-weight-is-a-count-of-evidence`.
  *Test (to write):* NetworkDrawingLayoutTests.swift.
- `explore.network.drawing.line-style-says-kind` — **[GAP]** (#8145) the line says how the relation is known and
  whether it lasted, from the route's `line` and `ended` fields and nothing computed in the app. Solid: at least one
  statement behind the edge is stated in a source, and is confirmed by a person or has a medium or high band.
  Dashed: every statement behind it is inferred, or has a low band, or has no measured band. Broken (a gap at the
  middle of the arc with a short stroke across it, over a solid or a dashed line): the relation has a span and its
  end falls before the end of the Drawing's period. A statement of one day (a letter, a payment) is never "ended".
  The caption's key shows the three. Suggested links (`../kg/kg-predictions.md`) are not drawn in a Drawing: dashed
  already means an inferred statement here, and a suggestion is not a statement. The same three states are a column
  of the edges table (`explore.network.as-a-table`), so line style is never the only carrier.
  *Test (to write):* test_network_drawing_route.py, NetworkDrawingLayoutTests.swift.
- `explore.network.drawing.timeline-layout` — **[GAP]** (#8145) the "Timeline" layout, a named method under
  `explore.network.layout-is-a-method`: time runs left to right on a linear scale over the period, with year ticks
  under the baseline. Each node sits on one horizontal baseline at the date of its earliest edge in the period;
  nodes closer than the minimum spacing are spread apart in date order, ties broken by id. Each edge is a half
  circle on its two nodes, above or below the baseline. Two arcs on the same side cross exactly when their end
  points interleave, so sides are chosen to keep interleaved pairs apart: arcs are taken longest first and each goes
  to the side where it crosses fewer arcs already placed, above on a tie. When the pairs can be split with no
  crossing at all, the result has none. Undated nodes follow `explore.network.as-of`: left out and counted, or, with
  "include undated" on, set in a marked column at the right. The method has no random step; its seed is shown as
  "none".
  *Test (to write):* NetworkDrawingLayoutTests.swift.
- `explore.network.drawing.radial-layout` — **[GAP]** (#8145) the "Radial" layout, the second named method: the
  focus is at the centre and every other node is on the ring of its distance from the focus, to the chosen depth.
  On a ring, a node sits inside the angle its parent on the ring within was given, so clusters fan out; within that
  angle nodes run clockwise by earliest date, ties broken by id, and one pass per ring moves each node toward the
  mean angle of its neighbours on the ring within to reduce crossings. An edge between rings is an arc of one fixed
  bend; an edge between two nodes of the same ring bends outward, away from the centre. No random step; the seed is
  shown as "none".
  *Test (to write):* NetworkDrawingLayoutTests.swift.
- `explore.network.drawing.same-input-same-picture` — **[GAP]** (#8145) the layout is a pure function of the
  route's answer, the method, the sheet size and the type size: the same four give the same coordinates to the
  point, on every run and on Mac, iPad and iPhone. It runs off the main thread and holds no view state. While the
  period changes, a node already drawn keeps its place when its date and ring have not changed
  (`explore.network.layout-stays-put-through-time`).
  *Test (to write):* NetworkDrawingLayoutTests.swift.
- `explore.network.drawing.labels-sit-on-the-arc` — **[GAP]** (#8145) an edge's label (the relation, with its
  amount and its date in the one form of `kg.render.when-is-on-the-statement`: "letter 1767", "lent 300 pesos") is
  set along its arc, the baseline following the curve, and always reads left to right. It is tried at the middle of
  the arc, then at 35, 65, 20 and 80 percent of its length, and takes the first place where it overlaps no circle,
  name or label already placed. A label longer than its arc, or with no free place, is not drawn on the arc: the arc
  gets a small number, and the label is listed by that number under the caption. No label overlaps another mark and
  no label is dropped (`explore.source.nothing-silently-left-out`).
  *Test (to write):* NetworkDrawingLabelTests.swift.
- `explore.network.drawing.caption-block` — **[GAP]** (#8145) a caption block stands in the corner of the sheet
  with the least ink (bottom left on a tie). It says, in this order: a title (the focus's name, or the set's name);
  what joins the nodes (the edge rule, `explore.network.edge-rule-is-named`); the period; "from N documents", N
  being the route's count of distinct source documents; the counts of nodes and edges; the key to the three line
  styles and to the filled and double circles; the count of undated edges and of anything left out; the layout
  method; the project and the date made. It is the citable caption `explore.out.citable` asks for, and is part of
  the picture on screen and in every export.
  *Test (to write):* NetworkDrawingLabelTests.swift.
- `explore.network.drawing.every-mark-opens-its-sources` — **[GAP]** (#8145) a Drawing is a still picture and a
  live view: choosing an arc or its label selects the statements and passages behind it, choosing a circle or its
  name selects the entity, and the Source view, Reader and Inspector follow, exactly as
  `explore.network.edge-opens-its-evidence` requires of the working view. An arc is hit within 8 points of its line.
  "from N documents" in the caption opens the list of those documents. The nodes and edges are reachable as a list
  by keyboard and VoiceOver (`kg.render.graph-is-usable-without-a-pointer`).
  *Test (to write):* NetworkDrawingLayoutTests.swift.
- `explore.network.drawing.too-large-says-so` — **[GAP]** (#8145) above a stated size (first values: 80 nodes or
  200 edges, constants shown in the view and set again once the reference renders exist), or when names cannot be
  placed without overlap after the node spacing has been widened three times, the view draws nothing and says why,
  with two offers: narrow the set or the period, or open the working graph view
  (`explore.network.large-networks-aggregate`). It never draws a crowded sheet.
  *Test (to write):* NetworkDrawingLayoutTests.swift.
- `explore.network.drawing.pdf-and-svg-at-print-size` — **[GAP]** (#8145) "Export Drawing" writes a PDF or an SVG
  at a chosen sheet (A4, A3, US Letter, Tabloid; upright or sideways), through `explore.out.export-what-is-showing`
  and the existing export stream. Both are vector, from the same layout result the screen drew: lines and arcs as
  paths (an SVG arc is one `A` command), text as text in the system typeface, line weights and type sizes in points
  at the sheet's size, no type under 6 points and no line under 0.25 points. In the SVG each node and each edge is a
  group that carries its entity id or statement ids and a title holding the citable references of its sources. The
  export carries the caption block, obeys `explore.care.rights-apply-everywhere`, and is one audited action.
  *Test (to write):* NetworkDrawingExportTests.swift.
- `explore.network.drawing.reference-renders` — **[GAP]** (#8145) three example Drawings are kept beside this spec,
  in `explore/networks-drawings/`, as SVG and PDF: a Timeline of one person's letters over ten years, a Radial around
  one person to depth two, and a Timeline of people and things joined by a transaction. They are made by one command
  from a demo project that a script builds from synthetic data (invented people, organisations, letters and sums) or
  from public-domain sources, and never from a researcher's own library or from material under rights. The SVGs are
  the reference: the test builds the demo project, draws the three and compares them with the kept files, and
  checks that every name in a kept file is a name of the demo project.
  *Test (to write):* test_network_drawing_reference_renders.py.

## How it is drawn (decided per kind; RULED 2026-09-20)

The network is its own Library view mode, never an arrangement of the Canvas or the Space.

- **First, no drawing at all: export** (#5034) and open it in Gephi or Retina.
- **A neighbourhood, a folder, a diary year: native**, growing the existing force-directed
  view. It is already built, costs no extra process, and its selection is the app's own.
- **A whole project: HTML in the view mode** (sigma.js and graphology, bundled, never fetched)
  is the recommended route IF a whole-project network is wanted inside the app at all. This is
  where a native drawing is weakest and the WebGL libraries strongest. It costs
  about 500 MB for its WebKit process, as measured on the 16 GB M1 the app is tested on (#4999, #4997),
  and obeys `explore.panes.html-view-mode-rules`. Decide after the export route has been used
  in practice: Gephi may simply be the right tool at that size.

Added 2026-12-18 (#8145, an owner request, not part of the 2026-09-20 ruling): the native view mode has a second
view, "Drawing", for the same sizes as the native graph (`explore.network.drawing.*`). It is drawn natively, on a
SwiftUI Canvas, with the layout as a pure Swift function beside the existing native force layout.

## Test matrix (legs this family touches)

Backend (each edge rule; every edge has evidence ids; "as of" on the graph routes; GEXF and
GraphML open in a standard parser; fixed seed gives a fixed layout); pure Swift (edge drawing
rule; nodes keep their places through time); MCP and CLI (export; neighbourhood as of);
click-around (choose an edge, the Source view shows a passage); load (a project's network
aggregates, the machine stays useful).

The Drawing view (#8145): backend (the drawing route: ids, dates, bands, `line`, `ended`, counts); pure Swift (both
layouts give fixed coordinates; arcs; crossings; label and name placement without overlap; the caption; hit-testing;
the size limit; SVG and PDF output); a reference-render comparison from the demo project; click-around (choose an arc
in a Drawing, the Source view shows a passage).

## Build order

Only the Drawing view (#8145) is cut into steps here. The other behaviours of this family follow the slices in
`explore.md` ("Build order") until this spec is approved and cut whole, so the build-order guard warns on them.
Engine tests sit under fichero-server/tests/unit/knowledge/; Swift tests under
fichero/Tests/Unit/general/Views/Library/. Engine before app.

### Stage 1 — A Drawing of a network (#8145)

#### Step 1.1 — An engine route gives a network with dates, bands, line and ended (#8145)
- Behaviours: `explore.network.drawing.data-comes-from-one-route`, `explore.network.drawing.line-style-says-kind`
- Tests: `test_network_drawing_route.py` (each edge has its statement ids, date, band, `line` and `ended`; a phrase is never a node; an inferred-only edge is dashed; a span ending inside the period is ended, a one-day statement is not; the document count is of distinct documents)
- Size: M

#### Step 1.2 — The two layouts and the drawing, in a SwiftUI Canvas (#8145)
- Behaviours: `explore.network.drawing.is-a-second-view`, `explore.network.drawing.timeline-layout`, `explore.network.drawing.radial-layout`, `explore.network.drawing.edges-are-circular-arcs`, `explore.network.drawing.same-input-same-picture`
- Tests: `NetworkDrawingLayoutTests.swift` (a fixed answer gives fixed coordinates twice; x grows with date; a set whose arcs can be split has no crossing; every edge is one arc with its two nodes on it; ring equals distance from the focus; switching view keeps the set and the selection)
- Depends on: 1.1
- Size: M

#### Step 1.3 — Marks, names, labels on the arcs, the caption block, and click-through (#8145)
- Behaviours: `explore.network.drawing.pencil-on-paper`, `explore.network.drawing.nodes-are-circles-with-names-beside`, `explore.network.drawing.labels-sit-on-the-arc`, `explore.network.drawing.caption-block`, `explore.network.drawing.every-mark-opens-its-sources`
- Tests: `NetworkDrawingLabelTests.swift` (no two text boxes overlap and none overlaps a circle; a label with no free place becomes a number and a listed line; every label reads left to right; the caption holds the title, rule, period, "from N documents" and the key, in the emptiest corner; the ink and ground are the same in both appearances), `NetworkDrawingLayoutTests.swift` (a point within 8 points of an arc resolves to its statement ids and a point on a circle to its entity id)
- Depends on: 1.2
- Size: M

#### Step 1.4 — Export to PDF and SVG at print size (#8145)
- Behaviours: `explore.network.drawing.pdf-and-svg-at-print-size`
- Tests: `NetworkDrawingExportTests.swift` (the SVG parses as XML, has one `A` path per edge and one group per node and edge with its ids; the PDF has one page of the chosen size and its text can be read back; coordinates equal the screen layout's, scaled; a restricted source's name is not in the file)
- Depends on: 1.3
- Size: M

#### Step 1.5 — The demo project, three reference renders, and the size limit set from them (#8145)
- Behaviours: `explore.network.drawing.reference-renders`, `explore.network.drawing.too-large-says-so`
- Tests: `test_network_drawing_reference_renders.py` (the demo project builds from the script alone; the three SVGs drawn from it equal the kept files; every name in a kept file is a name of the demo project), `NetworkDrawingLayoutTests.swift` (one node over the limit draws nothing and gives the reason)
- Depends on: 1.4
- Size: S

## Decisions

- 2026-10-06 owner: Graph embeddings as proposals are folded into explore/networks.md. (moved from the master plan of 2026-11-28, §16, #8514)

## Open questions for the creative director

Not blocking: the default rule for a network's edges.

Taken as leaned on 2026-11-30 (the owner's answers to the things review): the network of an auction is people and
things as two kinds of node by default, the people-only folding a switch; an edge may be weighted by a count or by
a sum in one named unit system (`explore.network.joined-by-a-transaction`).

On the Drawing view (#8145), written as leaned, none blocking step 1.1: whether the layout belongs in the app (as
written, beside the native force layout) or in the engine (`explore.local.computed-on-this-machine` says every
method runs in the engine); whether "ended" should also cover a statement that says a relation was broken off, which
needs a kind of statement the graph does not have; whether suggested links should ever appear in a Drawing; the
size limit, to be set from the reference renders.
